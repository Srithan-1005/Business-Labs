from typing import Optional
from sqlalchemy.orm import Session
from app.core.ai_client import call_claude_structured
from app.core.config import get_settings
from app.prompts.meeting_prompts import (
    PROPOSAL_AGENT_SYSTEM,
    PROPOSAL_AGENT_VERSION,
    SOW_AGENT_SYSTEM,
    SOW_AGENT_VERSION,
)
from app.schemas.meeting import (
    EstimateDocument,
    FeasibilityOutput,
    ProposalDocument,
    SOWDocument,
    TaskEstimate,
    TranscriptAnalysisOutput,
)


def generate_sow(
    db: Session,
    project_title: str,
    analysis: TranscriptAnalysisOutput,
    feasibility: FeasibilityOutput,
    model_override: Optional[str] = None,
) -> SOWDocument:
    feas_map = {f.requirement_id: f for f in feasibility.items}

    def _demo_sow() -> dict:
        in_scope = []
        deliverables = []
        risks = []
        for req in analysis.requirements:
            f = feas_map.get(req.requirement_id)
            approach = f.classification if f else "needs_investigation"
            in_scope.append(
                {
                    "requirement_id": req.requirement_id,
                    "title": req.title,
                    "approach": approach,
                    "description": req.description,
                }
            )
            deliverables.append(f"[{req.requirement_id}] {req.title} ({approach.replace('_', ' ')})")
            if approach == "needs_investigation":
                risks.append(f"{req.requirement_id} ({req.title}) requires technical spike before fixed commitment.")

        return SOWDocument(
            project_title=project_title,
            objectives=analysis.business_goals,
            in_scope=in_scope,
            out_of_scope=[
                "Third-party licensing fees (Stripe, Zapier, Okta, hosting)",
                "Unrequested mobile native apps or post-launch content entry",
            ],
            deliverables=deliverables,
            assumptions=[
                "Client will provide admin credentials, DNS access, and API keys prior to sprint start.",
                "Estimates assume single-language English directory unless specified.",
            ],
            dependencies=analysis.dependencies,
            acceptance_criteria=[
                "All in-scope requirements pass staging UAT sign-off.",
                "Payment and webhook flows verified with test transactions.",
            ],
            client_responsibilities=[
                "Designate a single product owner for UAT and weekly sign-offs.",
                "Provide timely feedback within 3 business days.",
            ],
            open_questions=analysis.open_questions,
            risks=risks or ["Timeline depends on timely third-party credential provisioning."],
        ).model_dump()

    user_prompt = (
        f"Project: {project_title}\n"
        f"Analysis:\n{analysis.model_dump_json()}\n\n"
        f"Feasibility:\n{feasibility.model_dump_json()}"
    )
    parsed, _ = call_claude_structured(
        db=db,
        workflow_step="sow_generation",
        system_prompt=SOW_AGENT_SYSTEM,
        user_prompt=user_prompt,
        schema=SOWDocument,
        prompt_version=SOW_AGENT_VERSION,
        tier="primary",
        demo_fallback_fn=_demo_sow,
        model_override=model_override,
    )
    return parsed


def generate_estimate(
    analysis: TranscriptAnalysisOutput,
    feasibility: FeasibilityOutput,
) -> EstimateDocument:
    """
    Agent 4: Estimation Agent.
    Uses deterministic Python arithmetic for all hour totals and optional configured hourly rate.
    """
    settings = get_settings()
    feas_map = {f.requirement_id: f for f in feasibility.items}
    tasks: list[TaskEstimate] = []

    for idx, req in enumerate(analysis.requirements, start=1):
        f = feas_map.get(req.requirement_id)
        cls_type = f.classification if f else "needs_investigation"

        if cls_type == "native_configuration":
            low, likely, high = 2.0, 4.0, 6.0
            impl_type = "configuration"
            uncertainty = "low"
            assump = "Native Brilliant Directories setting confirmed in Knowledge Brain."
        elif cls_type == "custom_development":
            low, likely, high = 12.0, 20.0, 32.0
            impl_type = "custom_dev"
            uncertainty = "high"
            assump = "Requires custom API/middleware code and staging QA."
        else:
            low, likely, high = 4.0, 8.0, 14.0
            impl_type = "investigation"
            uncertainty = "medium"
            assump = "Includes technical discovery spike due to unverified KB coverage."

        tasks.append(
            TaskEstimate(
                task_id=f"TASK-{idx:03d}",
                requirement_id=req.requirement_id,
                task_name=req.title,
                implementation_type=impl_type,
                low_hours=low,
                likely_hours=likely,
                high_hours=high,
                assumptions=assump,
                uncertainty=uncertainty,
            )
        )

    # Always include integration & QA effort
    tasks.append(
        TaskEstimate(
            task_id=f"TASK-{len(tasks) + 1:03d}",
            requirement_id="QA-ALL",
            task_name="End-to-End Integration Testing & UAT Support",
            implementation_type="integration_testing",
            low_hours=4.0,
            likely_hours=6.0,
            high_hours=10.0,
            assumptions="Covers staging validation, regression checks, and launch checklist.",
            uncertainty="low",
        )
    )

    # Deterministic totals
    total_low = round(sum(t.low_hours for t in tasks), 2)
    total_likely = round(sum(t.likely_hours for t in tasks), 2)
    total_high = round(sum(t.high_hours for t in tasks), 2)

    rate = settings.HOURLY_RATE_USD
    if rate is not None and rate > 0:
        c_low = round(total_low * rate, 2)
        c_likely = round(total_likely * rate, 2)
        c_high = round(total_high * rate, 2)
        pricing_note = f"Calculated using configured rate of ${rate:.2f}/{settings.CURRENCY} per hour."
    else:
        c_low = c_likely = c_high = None
        pricing_note = "Hourly rate not configured (HOURLY_RATE_USD unset). Price to be configured by Finance."

    return EstimateDocument(
        tasks=tasks,
        total_low_hours=total_low,
        total_likely_hours=total_likely,
        total_high_hours=total_high,
        hourly_rate_usd=rate,
        estimated_cost_low_usd=c_low,
        estimated_cost_likely_usd=c_likely,
        estimated_cost_high_usd=c_high,
        pricing_note=pricing_note,
    )


def generate_proposal(
    db: Session,
    client_name: str,
    analysis: TranscriptAnalysisOutput,
    sow: SOWDocument,
    estimate: EstimateDocument,
    model_override: Optional[str] = None,
) -> ProposalDocument:
    def _demo_proposal() -> dict:
        if estimate.hourly_rate_usd and estimate.estimated_cost_likely_usd is not None:
            cost_summary = (
                f"Estimated effort: {estimate.total_low_hours}-{estimate.total_high_hours} hours "
                f"(likely {estimate.total_likely_hours}h). Estimated investment at ${estimate.hourly_rate_usd:.2f}/hr: "
                f"${estimate.estimated_cost_low_usd:,.2f} - ${estimate.estimated_cost_high_usd:,.2f} "
                f"(likely ${estimate.estimated_cost_likely_usd:,.2f})."
            )
        else:
            cost_summary = (
                f"Estimated effort: {estimate.total_low_hours}-{estimate.total_high_hours} hours "
                f"(likely {estimate.total_likely_hours}h). Commercial price: [TO BE CONFIGURED - Hourly rate not set]."
            )

        unconfirmed = list(analysis.open_questions)
        if estimate.hourly_rate_usd is None:
            unconfirmed.append("Hourly rate / commercial pricing not configured.")
        if analysis.explicit_budget is None:
            unconfirmed.append("Client budget not explicitly stated in transcript.")

        return ProposalDocument(
            executive_summary=f"Proposal for {client_name}: {sow.project_title}. Covers {len(sow.in_scope)} scoped requirements leveraging native Brilliant Directories capabilities where verified.",
            business_problem="; ".join(analysis.pain_points),
            recommended_solution="Phased configuration-first implementation using verified Brilliant Directories features, isolating custom development to confirmed gaps.",
            deliverables_summary=sow.deliverables,
            timeline_assumptions=analysis.deadlines + sow.assumptions,
            cost_summary=cost_summary,
            exclusions=sow.out_of_scope,
            commercial_terms="Subject to human approval. Payment schedule to be confirmed upon SOW sign-off.",
            unconfirmed_items=unconfirmed,
        ).model_dump()

    user_prompt = (
        f"Client: {client_name}\nSOW:\n{sow.model_dump_json()}\n\nEstimate:\n{estimate.model_dump_json()}"
    )
    parsed, _ = call_claude_structured(
        db=db,
        workflow_step="proposal_generation",
        system_prompt=PROPOSAL_AGENT_SYSTEM,
        user_prompt=user_prompt,
        schema=ProposalDocument,
        prompt_version=PROPOSAL_AGENT_VERSION,
        tier="primary",
        demo_fallback_fn=_demo_proposal,
        model_override=model_override,
    )
    return parsed
