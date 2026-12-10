import re
from typing import List
from sqlalchemy.orm import Session
from app.core.ai_client import call_claude_structured
from app.prompts.meeting_prompts import TRANSCRIPT_ANALYST_SYSTEM, TRANSCRIPT_ANALYST_VERSION
from app.schemas.meeting import RequirementItem, TranscriptAnalysisOutput


def chunk_long_transcript(text: str, max_chars: int = 12000) -> List[str]:
    """Split long transcripts cleanly on speaker turns or paragraph boundaries."""
    if len(text) <= max_chars:
        return [text]
    chunks: List[str] = []
    current = ""
    for para in text.splitlines():
        candidate = f"{current}\n{para}".strip() if current else para
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = para
    if current:
        chunks.append(current)
    return chunks


def _demo_extract_transcript(transcript_text: str) -> dict:
    lines = [ln.strip() for ln in transcript_text.splitlines() if ln.strip()]
    reqs: List[dict] = []
    goals: List[str] = []
    pain_points: List[str] = []
    decisions: List[str] = []
    deadlines: List[str] = []
    open_questions: List[str] = []
    contradictions: List[str] = []
    explicit_budget = None

    req_idx = 1
    seen_titles = set()

    for ln in lines:
        low = ln.lower()
        if any(k in low for k in ["budget", "$", "usd"]) and re.search(r"\$\s?\d+", ln):
            explicit_budget = ln[:160]
        if any(k in low for k in ["deadline", "launch by", "go-live", "target date", "by q", "by next"]):
            deadlines.append(ln[:160])
        if "?" in ln and any(k in low for k in ["not sure", "tbd", "confirm", "whether", "?", "clarify"]):
            open_questions.append(ln[:180])
        if any(k in low for k in ["however", "actually wait", "contradict", "instead of", "changed our mind"]):
            contradictions.append(ln[:180])
        if any(k in low for k in ["pain", "problem", "manual", "slow", "struggling", "currently taking"]):
            pain_points.append(ln[:180])
        if any(k in low for k in ["decided", "agreed", "confirmed", "we will go with"]):
            decisions.append(ln[:180])
        if any(k in low for k in ["goal", "objective", "want to increase", "launch our directory"]):
            goals.append(ln[:180])

        # Requirement detection
        if any(
            k in low
            for k in [
                "need ",
                "require",
                "must ",
                "should ",
                "stripe",
                "membership",
                "csv",
                "import",
                "ssl",
                "domain",
                "webhook",
                "zapier",
                "sso",
                "okta",
                "dashboard",
                "reporting",
                "api",
                "remove ",
                "drop ",
                "no longer",
            ]
        ):
            # Ignore short greetings
            if len(ln) < 25:
                continue
            clean = re.sub(r"^[A-Za-z0-9 _.-]+:\s*", "", ln).strip()
            title = clean[:75].rstrip(".,;:")
            if title.lower() in seen_titles:
                continue
            seen_titles.add(title.lower())

            status = "open_question" if "?" in ln or "maybe" in low else "confirmed"
            cat = "constraint" if any(k in low for k in ["must not", "gdpr", "hipaa", "deadline", "compliance"]) else "functional"
            reqs.append(
                RequirementItem(
                    requirement_id=f"REQ-{req_idx:03d}",
                    title=title,
                    description=clean[:300],
                    category=cat,
                    priority="must_have",
                    status=status,
                    evidence_excerpt=ln[:240],
                ).model_dump()
            )
            req_idx += 1

    if not reqs:
        reqs.append(
            RequirementItem(
                requirement_id="REQ-001",
                title="Core Directory Platform Setup",
                description="Configure core directory platform based on discovery call.",
                category="functional",
                priority="must_have",
                status="assumption",
                evidence_excerpt=lines[0][:200] if lines else "Transcript summary",
            ).model_dump()
        )

    return TranscriptAnalysisOutput(
        business_goals=goals[:5] or ["Launch and scale a reliable online directory platform"],
        pain_points=pain_points[:5] or ["Manual operational overhead in current workflow"],
        requirements=reqs[:15],
        decisions=decisions[:5],
        dependencies=["Client DNS and payment gateway credentials"],
        deadlines=deadlines[:4] or ["Target launch timeline to be confirmed"],
        explicit_budget=explicit_budget,
        open_questions=open_questions[:6],
        contradictions=contradictions[:4],
    ).model_dump()


def analyze_transcript(
    db: Session, transcript_text: str, model_override: str | None = None
) -> TranscriptAnalysisOutput:
    chunks = chunk_long_transcript(transcript_text)
    if len(chunks) == 1:
        parsed, _ = call_claude_structured(
            db=db,
            workflow_step="transcript_analysis",
            system_prompt=TRANSCRIPT_ANALYST_SYSTEM,
            user_prompt=f"Analyze this meeting transcript:\n\n{chunks[0]}",
            schema=TranscriptAnalysisOutput,
            prompt_version=TRANSCRIPT_ANALYST_VERSION,
            tier="primary",
            demo_fallback_fn=lambda: _demo_extract_transcript(chunks[0]),
            model_override=model_override,
        )
        return parsed

    # Long transcript map-reduce: analyze chunks then merge with stable REQ IDs
    merged_reqs: List[RequirementItem] = []
    goals, pains, decisions, deps, deadlines, questions, contradictions = [], [], [], [], [], [], []
    budget = None
    req_counter = 1

    for idx, ch in enumerate(chunks, start=1):
        part, _ = call_claude_structured(
            db=db,
            workflow_step=f"transcript_analysis_chunk_{idx}",
            system_prompt=TRANSCRIPT_ANALYST_SYSTEM,
            user_prompt=f"Analyze transcript chunk {idx}/{len(chunks)}:\n\n{ch}",
            schema=TranscriptAnalysisOutput,
            prompt_version=TRANSCRIPT_ANALYST_VERSION,
            tier="fast",
            demo_fallback_fn=lambda c=ch: _demo_extract_transcript(c),
            model_override=model_override,
        )
        goals.extend(part.business_goals)
        pains.extend(part.pain_points)
        decisions.extend(part.decisions)
        deps.extend(part.dependencies)
        deadlines.extend(part.deadlines)
        questions.extend(part.open_questions)
        contradictions.extend(part.contradictions)
        if part.explicit_budget and not budget:
            budget = part.explicit_budget
        for r in part.requirements:
            r.requirement_id = f"REQ-{req_counter:03d}"
            merged_reqs.append(r)
            req_counter += 1

    return TranscriptAnalysisOutput(
        business_goals=list(dict.fromkeys(goals)),
        pain_points=list(dict.fromkeys(pains)),
        requirements=merged_reqs,
        decisions=list(dict.fromkeys(decisions)),
        dependencies=list(dict.fromkeys(deps)),
        deadlines=list(dict.fromkeys(deadlines)),
        explicit_budget=budget,
        open_questions=list(dict.fromkeys(questions)),
        contradictions=list(dict.fromkeys(contradictions)),
    )
