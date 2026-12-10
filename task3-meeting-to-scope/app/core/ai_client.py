import json
import time
from typing import Any, Dict, Optional, Type, TypeVar
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.models.db_models import ModelRun

T = TypeVar("T", bound=BaseModel)

PRICING = {
    "claude-sonnet-4-20250514": {"input": 3.0, "output": 15.0},
    "claude-haiku-4-20250514": {"input": 0.8, "output": 4.0},
}


def _calc_cost(model_id: str, in_tok: int, out_tok: int) -> float:
    rates = PRICING.get(model_id, {"input": 3.0, "output": 15.0})
    return round((in_tok / 1_000_000) * rates["input"] + (out_tok / 1_000_000) * rates["output"], 6)


def _strip_fences(raw: str) -> str:
    s = raw.strip()
    if s.startswith("```"):
        lines = s.splitlines()[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return s


def call_claude_structured(
    db: Optional[Session],
    workflow_step: str,
    system_prompt: str,
    user_prompt: str,
    schema: Type[T],
    prompt_version: str,
    tier: str = "primary",
    demo_fallback_fn=None,
    model_override: Optional[str] = None,
) -> tuple[T, Dict[str, Any]]:
    settings = get_settings()
    model_id = model_override or (settings.CLAUDE_MODEL_FAST if tier == "fast" else settings.CLAUDE_MODEL_PRIMARY)
    start = time.perf_counter()

    if settings.is_demo_mode:
        parsed = schema.model_validate(demo_fallback_fn())
        latency_ms = int((time.perf_counter() - start) * 1000)
        if db is not None:
            db.add(
                ModelRun(
                    workflow_step=workflow_step,
                    model_id=model_id,
                    prompt_version=prompt_version,
                    latency_ms=latency_ms,
                    success=True,
                    validation_outcome="passed_demo",
                    mode="demo",
                )
            )
            db.commit()
        return parsed, {"model_id": model_id, "prompt_version": prompt_version, "mode": "demo", "latency_ms": latency_ms}

    from anthropic import Anthropic

    client = Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    total_in = 0
    total_out = 0
    last_err = ""
    messages = [{"role": "user", "content": user_prompt}]

    for attempt in range(2):
        try:
            resp = client.messages.create(
                model=model_id,
                max_tokens=3000,
                temperature=0.1,
                system=system_prompt,
                messages=messages,
            )
            total_in += getattr(resp.usage, "input_tokens", 0)
            total_out += getattr(resp.usage, "output_tokens", 0)
            raw_text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
            parsed = schema.model_validate_json(_strip_fences(raw_text))
            latency_ms = int((time.perf_counter() - start) * 1000)
            cost = _calc_cost(model_id, total_in, total_out)
            if db is not None:
                db.add(
                    ModelRun(
                        workflow_step=workflow_step,
                        model_id=model_id,
                        prompt_version=prompt_version,
                        input_tokens=total_in,
                        output_tokens=total_out,
                        latency_ms=latency_ms,
                        estimated_cost_usd=cost,
                        success=True,
                        validation_outcome="passed" if attempt == 0 else "repaired",
                        mode="live",
                    )
                )
                db.commit()
            return parsed, {"model_id": model_id, "prompt_version": prompt_version, "mode": "live", "latency_ms": latency_ms}
        except (ValidationError, json.JSONDecodeError, Exception) as exc:
            last_err = str(exc)
            if attempt == 0:
                messages.append(
                    {
                        "role": "user",
                        "content": f"Previous JSON failed validation: {last_err}. Return ONLY valid JSON matching the schema.",
                    }
                )

    latency_ms = int((time.perf_counter() - start) * 1000)
    if db is not None:
        db.add(
            ModelRun(
                workflow_step=workflow_step,
                model_id=model_id,
                prompt_version=prompt_version,
                input_tokens=total_in,
                output_tokens=total_out,
                latency_ms=latency_ms,
                estimated_cost_usd=_calc_cost(model_id, total_in, total_out),
                success=False,
                validation_outcome="failed",
                error_message=last_err,
                mode="live",
            )
        )
        db.commit()
    raise RuntimeError(f"Claude call failed for {workflow_step}: {last_err}")
