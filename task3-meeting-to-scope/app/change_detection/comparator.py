import re
from typing import Dict, List
from app.schemas.meeting import RequirementItem, ScopeChangeItem


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2}


def _jaccard(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def compare_scope_versions(
    baseline_reqs: List[RequirementItem],
    followup_reqs: List[RequirementItem],
    baseline_tasks_by_req: Dict[str, Dict[str, float]] | None = None,
) -> List[ScopeChangeItem]:
    """
    Compare follow-up meeting requirements against an approved baseline.
    Detects UNCHANGED, MODIFIED, ADDED, REMOVED, OUT_OF_SCOPE, and AMBIGUOUS changes.
    """
    changes: List[ScopeChangeItem] = []
    matched_baseline_ids = set()
    baseline_hours = baseline_tasks_by_req or {}
    next_id_num = len(baseline_reqs) + 1

    for f_req in followup_reqs:
        f_low = f"{f_req.title} {f_req.description}".lower()

        # Check explicit removal language
        is_removal = any(k in f_low for k in ["remove ", "drop ", "no longer need", "cancel "])

        best_match: RequirementItem | None = None
        best_sim = 0.0
        for b_req in baseline_reqs:
            sim = _jaccard(f"{b_req.title} {b_req.description}", f"{f_req.title} {f_req.description}")
            if sim > best_sim:
                best_sim = sim
                best_match = b_req

        if best_match and best_sim >= 0.28:
            matched_baseline_ids.add(best_match.requirement_id)
            if is_removal:
                prev_h = baseline_hours.get(best_match.requirement_id, {"low": 4.0, "likely": 8.0, "high": 12.0})
                changes.append(
                    ScopeChangeItem(
                        change_type="REMOVED",
                        requirement_id=best_match.requirement_id,
                        description=f"Removed: {best_match.title}",
                        previous_value=best_match.description,
                        new_value=None,
                        scope_impact="IN_SCOPE",
                        estimated_hours_delta={
                            "low": -prev_h["low"],
                            "likely": -prev_h["likely"],
                            "high": -prev_h["high"],
                        },
                        evidence=f_req.evidence_excerpt,
                        reason="Follow-up transcript explicitly requested removing this baseline requirement.",
                    )
                )
            elif best_sim >= 0.72:
                changes.append(
                    ScopeChangeItem(
                        change_type="UNCHANGED",
                        requirement_id=best_match.requirement_id,
                        description=best_match.title,
                        previous_value=best_match.description,
                        new_value=f_req.description,
                        scope_impact="NONE",
                        estimated_hours_delta={"low": 0.0, "likely": 0.0, "high": 0.0},
                        evidence=f_req.evidence_excerpt,
                        reason="Requirement matches approved baseline.",
                    )
                )
            else:
                changes.append(
                    ScopeChangeItem(
                        change_type="MODIFIED",
                        requirement_id=best_match.requirement_id,
                        description=f"Modified: {f_req.title}",
                        previous_value=best_match.description,
                        new_value=f_req.description,
                        scope_impact="IN_SCOPE",
                        estimated_hours_delta={"low": 4.0, "likely": 8.0, "high": 12.0},
                        evidence=f_req.evidence_excerpt,
                        reason="Requirement scope expanded or altered compared to approved baseline.",
                    )
                )
        else:
            new_id = f"REQ-{next_id_num:03d}"
            next_id_num += 1
            is_ambiguous = f_req.status == "open_question" or "maybe" in f_low or "?" in f_req.description
            is_oos = any(k in f_low for k in ["dashboard", "reporting", "mobile app", "analytics", "phase 2", "out of scope"])

            if is_ambiguous:
                ctype = "AMBIGUOUS"
                impact = "NEEDS_CLARIFICATION"
                delta = {"low": 2.0, "likely": 6.0, "high": 12.0}
                reason = "New item raised as an open or unconfirmed question in follow-up meeting."
            elif is_oos:
                ctype = "OUT_OF_SCOPE"
                impact = "OUT_OF_SCOPE"
                delta = {"low": 8.0, "likely": 12.0, "high": 18.0}
                reason = "New capability requested beyond approved baseline scope; requires change order."
            else:
                ctype = "ADDED"
                impact = "IN_SCOPE"
                delta = {"low": 4.0, "likely": 8.0, "high": 12.0}
                reason = "Newly added requirement identified in follow-up meeting."

            changes.append(
                ScopeChangeItem(
                    change_type=ctype,
                    requirement_id=new_id,
                    description=f_req.title,
                    previous_value=None,
                    new_value=f_req.description,
                    scope_impact=impact,
                    estimated_hours_delta=delta,
                    evidence=f_req.evidence_excerpt,
                    reason=reason,
                )
            )

    return changes
