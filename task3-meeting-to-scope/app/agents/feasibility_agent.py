import httpx
from app.core.config import get_settings
from app.schemas.meeting import FeasibilityItem, FeasibilityOutput, RequirementItem


def check_product_feasibility(
    requirements: list[RequirementItem],
    task1_url_override: str | None = None,
) -> FeasibilityOutput:
    """
    Agent 2: Product Feasibility Agent.
    Calls Task 1 Knowledge Brain HTTP API for each requirement.
    Never classifies a feature as impossible merely because the Knowledge Brain has no answer.
    """
    settings = get_settings()
    base_url = (task1_url_override or settings.TASK1_API_URL).rstrip("/")
    items: list[FeasibilityItem] = []
    kb_reachable = True

    with httpx.Client(timeout=8.0) as client:
        for req in requirements:
            query_text = f"Can Brilliant Directories do this natively: {req.title}. {req.description}"
            try:
                resp = client.post(
                    f"{base_url}/api/v1/knowledge/query",
                    json={"question": query_text, "top_k": 3, "include_images": True},
                )
                if resp.status_code != 200:
                    kb_reachable = False
                    items.append(
                        FeasibilityItem(
                            requirement_id=req.requirement_id,
                            requirement_title=req.title,
                            classification="needs_investigation",
                            kb_available=False,
                            kb_confidence=0.0,
                            citations=[],
                            rationale=f"Knowledge Brain returned HTTP {resp.status_code}; marked for engineering investigation.",
                        )
                    )
                    continue

                data = resp.json()
                conf = float(data.get("confidence", 0.0))
                needs_review = bool(data.get("needs_human_review", True))
                citations = data.get("citations", [])

                if not needs_review and conf >= 0.45 and citations:
                    classification = "native_configuration"
                    rationale = (
                        f"Supported via existing product configuration per Knowledge Brain "
                        f"(confidence={conf:.2f}, primary source: {citations[0].get('article_title')})."
                    )
                elif any(
                    kw in f"{req.title} {req.description}".lower()
                    for kw in ["custom", "erp", "netsuite", "okta", "saml", "react native", "dashboard", "bidirectional"]
                ):
                    classification = "custom_development"
                    rationale = (
                        "No native turn-key configuration found in Knowledge Brain; "
                        "scoped as custom integration/development (requires technical design review)."
                    )
                else:
                    classification = "needs_investigation"
                    rationale = (
                        "Knowledge Brain did not return high-confidence coverage; flagged for "
                        "specialist investigation rather than assuming impossible."
                    )

                items.append(
                    FeasibilityItem(
                        requirement_id=req.requirement_id,
                        requirement_title=req.title,
                        classification=classification,
                        kb_available=True,
                        kb_confidence=conf,
                        citations=citations,
                        rationale=rationale,
                    )
                )
            except Exception as exc:
                kb_reachable = False
                items.append(
                    FeasibilityItem(
                        requirement_id=req.requirement_id,
                        requirement_title=req.title,
                        classification="needs_investigation",
                        kb_available=False,
                        kb_confidence=0.0,
                        citations=[],
                        rationale=f"Knowledge Brain unreachable ({exc}); flagged for manual feasibility review.",
                    )
                )

    return FeasibilityOutput(items=items, kb_reachable=kb_reachable)
