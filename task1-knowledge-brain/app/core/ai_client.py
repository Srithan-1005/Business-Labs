import json
import time
from typing import Any, Dict, Optional, Type, TypeVar
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.models.db_models import ModelRun

T = TypeVar("T", bound=BaseModel)

# Approximate pricing per 1M tokens (USD) for cost estimation
MODEL_PRICING_USD_PER_1M = {
    "claude-sonnet-4-20250514": {"input": 3.0, "output": 15.0},
    "claude-haiku-4-20250514": {"input": 0.80, "output": 4.0},
}


def estimate_cost(model_id: str, input_tokens: int, output_tokens: int) -> float:
    rates = MODEL_PRICING_USD_PER_1M.get(model_id, {"input": 3.0, "output": 15.0})
    return round((input_tokens / 1_000_000) * rates["input"] + (output_tokens / 1_000_000) * rates["output"], 6)


def select_model(tier: str = "primary") -> str:
    settings = get_settings()
    if tier == "fast":
        return settings.CLAUDE_MODEL_FAST
    if tier == "vision":
        return settings.CLAUDE_MODEL_VISION
    return settings.CLAUDE_MODEL_PRIMARY


def _extract_json_block(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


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
    """Call Claude with structured Pydantic validation, bounded repair, and model_runs logging."""
    settings = get_settings()
    model_id = model_override or select_model(tier)
    start = time.perf_counter()

    if settings.is_demo_mode:
        if demo_fallback_fn is None:
            raise RuntimeError(f"Demo mode active for {workflow_step} but no demo_fallback_fn provided")
        result_dict = demo_fallback_fn()
        parsed = schema.model_validate(result_dict)
        latency_ms = int((time.perf_counter() - start) * 1000)
        if db is not None:
            db.add(
                ModelRun(
                    task_name="task1_knowledge_brain",
                    workflow_step=workflow_step,
                    model_id=model_id,
                    prompt_version=prompt_version,
                    input_tokens=0,
                    output_tokens=0,
                    latency_ms=latency_ms,
                    estimated_cost_usd=0.0,
                    success=True,
                    validation_outcome="passed_demo",
                    mode="demo",
                )
            )
            db.commit()
        return parsed, {
            "model_id": model_id,
            "prompt_version": prompt_version,
            "mode": "demo",
            "latency_ms": latency_ms,
            "input_tokens": 0,
            "output_tokens": 0,
            "estimated_cost_usd": 0.0,
        }

    from anthropic import Anthropic

    client = Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    total_in = 0
    total_out = 0
    last_error = None

    messages = [{"role": "user", "content": user_prompt}]
    for attempt in range(2):  # 1 primary attempt + 1 bounded repair
        try:
            resp = client.messages.create(
                model=model_id,
                max_tokens=1500,
                temperature=0.1,
                system=system_prompt,
                messages=messages,
            )
            total_in += getattr(resp.usage, "input_tokens", 0)
            total_out += getattr(resp.usage, "output_tokens", 0)
            raw_text = "".join(
                block.text for block in resp.content if getattr(block, "type", "") == "text"
            )
            cleaned = _extract_json_block(raw_text)
            parsed = schema.model_validate_json(cleaned)
            latency_ms = int((time.perf_counter() - start) * 1000)
            cost = estimate_cost(model_id, total_in, total_out)
            if db is not None:
                db.add(
                    ModelRun(
                        task_name="task1_knowledge_brain",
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
            return parsed, {
                "model_id": model_id,
                "prompt_version": prompt_version,
                "mode": "live",
                "latency_ms": latency_ms,
                "input_tokens": total_in,
                "output_tokens": total_out,
                "estimated_cost_usd": cost,
            }
        except (ValidationError, json.JSONDecodeError, Exception) as exc:
            last_error = str(exc)
            if attempt == 0:
                messages.append(
                    {
                        "role": "user",
                        "content": f"Your previous output failed JSON schema validation: {last_error}. Return ONLY valid JSON matching the schema.",
                    }
                )

    latency_ms = int((time.perf_counter() - start) * 1000)
    cost = estimate_cost(model_id, total_in, total_out)
    if db is not None:
        db.add(
            ModelRun(
                task_name="task1_knowledge_brain",
                workflow_step=workflow_step,
                model_id=model_id,
                prompt_version=prompt_version,
                input_tokens=total_in,
                output_tokens=total_out,
                latency_ms=latency_ms,
                estimated_cost_usd=cost,
                success=False,
                validation_outcome="failed",
                error_message=last_error,
                mode="live",
            )
        )
        db.commit()
    raise RuntimeError(f"Claude structured call failed after repair: {last_error}")
