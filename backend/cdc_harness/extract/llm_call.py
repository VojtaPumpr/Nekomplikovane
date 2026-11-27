"""Validated LLM call with retry (tech. spec 6.2)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Generic, TypeVar

from pydantic import BaseModel, ValidationError

from ..llm_client import CallContext, LLMClient, LLMError, extract_json_text
from ..models import Usage

T = TypeVar("T", bound=BaseModel)


@dataclass(slots=True)
class CallOutcome(Generic[T]):
    output: T | None
    error: str | None = None
    attempts: int = 0
    usage: Usage = field(default_factory=Usage)


def call_validated(
    client: LLMClient,
    messages: list[dict[str, str]],
    model_cls: type[T],
    context: CallContext,
    temperature: float,
    max_retries: int,
    seed: int | None = None,
    send_schema: bool = True,
) -> CallOutcome[T]:
    """Call the LLM and validate the JSON against ``model_cls``.

    On invalid output the model is asked again (with the validation error appended),
    at most ``max_retries`` times. Network errors are not retried here (the client
    already retries them); they make the outcome invalid.
    """
    schema = model_cls.model_json_schema() if send_schema else None
    usage = Usage()
    msgs = list(messages)
    last_error: str | None = None
    for attempt in range(1, max_retries + 2):
        context.attempt = attempt
        try:
            resp = client.complete(msgs, json_schema=schema, temperature=temperature, seed=seed, context=context)
        except LLMError as exc:
            return CallOutcome(None, f"LLM_ERROR: {exc}", attempt, usage)
        usage.calls += 1
        usage.prompt_tokens += resp.usage.get("prompt_tokens", 0)
        usage.completion_tokens += resp.usage.get("completion_tokens", 0)
        usage.latency_s += resp.latency_s
        try:
            data = json.loads(extract_json_text(resp.text))
            return CallOutcome(model_cls.model_validate(data), None, attempt, usage)
        except (json.JSONDecodeError, ValidationError) as exc:
            last_error = f"{type(exc).__name__}: {str(exc)[:500]}"
            msgs = list(messages) + [
                {"role": "assistant", "content": resp.text[:4000]},
                {
                    "role": "user",
                    "content": "Odpověď není validní JSON podle schématu. Chyba: "
                    + last_error
                    + "\nVrať znovu celou odpověď jako jediný validní JSON objekt podle schématu, bez dalšího textu.",
                },
            ]
    return CallOutcome(None, f"INVALID_LLM_OUTPUT: {last_error}", max_retries + 1, usage)
