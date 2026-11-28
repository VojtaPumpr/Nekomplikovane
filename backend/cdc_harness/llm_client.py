"""The ONLY place that talks to an LLM (tech. spec chap. 13).

Everything goes through an OpenAI-compatible ``/chat/completions`` endpoint, so moving
from the development gateway to a hospital-local server (vLLM, Ollama, llama.cpp) is a
configuration change. ``FakeLLMClient`` replays fixture files for tests.
"""

from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Protocol

from .config import Config


@dataclass(slots=True)
class CallContext:
    """Metadata of a call (used for logging and by the fake/recording clients)."""

    case_id: str
    step: str  # extract | medication | baseline | day_summary | rationale
    run: int = 1
    attempt: int = 1


@dataclass(slots=True)
class LLMResponse:
    text: str
    usage: dict[str, int] = field(default_factory=dict)
    latency_s: float = 0.0
    model: str = ""


class LLMError(RuntimeError):
    pass


class LLMClient(Protocol):
    model: str

    def complete(
        self,
        messages: list[dict[str, str]],
        json_schema: dict | None = None,
        temperature: float = 0.0,
        seed: int | None = None,
        context: CallContext | None = None,
    ) -> LLMResponse: ...


# ---------------------------------------------------------------- structured output adapter


def structured_output_kwargs(server_type: str, json_schema: dict | None, name: str = "output") -> dict:
    """How to request JSON for the given server type (chap. 13.2)."""
    if json_schema is None:
        return {}
    if server_type in ("openai", "vllm", "litellm"):
        return {
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": name, "schema": json_schema, "strict": False},
            }
        }
    if server_type == "ollama":
        # Ollama's OpenAI-compatible endpoint accepts json_schema too; ``format`` for native API.
        return {
            "response_format": {"type": "json_schema", "json_schema": {"name": name, "schema": json_schema}},
            "extra_body": {"format": json_schema},
        }
    if server_type == "llamacpp":
        return {"response_format": {"type": "json_object", "schema": json_schema}}
    if server_type == "anthropic":
        # Claude's OpenAI-compatible endpoint accepts only strict json_schema (with its own
        # schema limitations) and rejects json_object -> rely on the prompt + JSON extraction
        # and the validation retries instead.
        return {}
    return {"response_format": {"type": "json_object"}}  # json_mode fallback


def extract_json_text(text: str) -> str:
    """Strip markdown fences / leading prose around a JSON object."""
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else t
        if t.rstrip().endswith("```"):
            t = t.rstrip()[:-3]
    start = t.find("{")
    end = t.rfind("}")
    if start >= 0 and end > start:
        return t[start : end + 1]
    return t


# ---------------------------------------------------------------- real client


class OpenAICompatClient:
    def __init__(self, cfg: Config):
        llm = cfg.section("llm")
        self.server_type = cfg.llm_server_type
        self.model = cfg.llm_model
        self.base_url = cfg.llm_base_url
        self.timeout_s = float(llm.get("timeout_s", 120))
        self.network_retries = int(llm.get("network_retries", 3))
        self.max_tokens = os.environ.get(llm.get("max_tokens_env", "LLM_MAX_TOKENS")) or llm.get("max_tokens")
        api_key = os.environ.get(llm.get("api_key_env", "LLM_API_KEY"))
        if not api_key:
            raise LLMError(
                f"Missing API key: set environment variable {llm.get('api_key_env', 'LLM_API_KEY')} (see .env.example)"
            )
        from openai import OpenAI  # imported lazily: tests never construct this client

        self._client = OpenAI(base_url=self.base_url, api_key=api_key, timeout=self.timeout_s, max_retries=0)
        log_dir = llm.get("log_dir")
        self._log_path = cfg.path(log_dir) / "calls.jsonl" if log_dir else None
        self._lock = threading.Lock()

    def complete(self, messages, json_schema=None, temperature=0.0, seed=None, context=None) -> LLMResponse:
        kwargs: dict[str, Any] = dict(model=self.model, messages=messages)
        if self.server_type != "anthropic":
            # Claude 4.7+/5 reject temperature < 1 on the compatible endpoint (default is used)
            kwargs["temperature"] = temperature
            if seed is not None:
                kwargs["seed"] = seed
        if self.max_tokens:
            kwargs["max_tokens"] = int(self.max_tokens)
        kwargs.update(structured_output_kwargs(self.server_type, json_schema, name=(context.step if context else "output")))
        last_exc: Exception | None = None
        for attempt in range(self.network_retries + 1):
            t0 = time.monotonic()
            try:
                resp = self._client.chat.completions.create(**kwargs)
                latency = time.monotonic() - t0
                text = resp.choices[0].message.content or ""
                usage = {
                    "prompt_tokens": getattr(resp.usage, "prompt_tokens", 0) or 0,
                    "completion_tokens": getattr(resp.usage, "completion_tokens", 0) or 0,
                }
                self._log(messages, text, usage, latency, context, None)
                return LLMResponse(text=text, usage=usage, latency_s=latency, model=self.model)
            except Exception as exc:  # network / server errors -> retry with backoff
                last_exc = exc
                status = getattr(exc, "status_code", None)
                if status is not None and 400 <= status < 500 and status not in (408, 409, 429):
                    break
                time.sleep(min(2**attempt, 20))
        self._log(messages, None, {}, 0.0, context, repr(last_exc))
        raise LLMError(f"LLM call failed: {last_exc!r}")

    def _log(self, messages, text, usage, latency, context, error):
        if self._log_path is None:
            return
        rec = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "model": self.model,
            "context": asdict(context) if context else None,
            "usage": usage,
            "latency_s": round(latency, 3),
            "messages": messages,
            "response": text,
            "error": error,
        }
        with self._lock:
            self._log_path.parent.mkdir(parents=True, exist_ok=True)
            with self._log_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- fake client (tests)


class FakeLLMClient:
    """Replays ``<fixtures_dir>/<case_id>/<step>_<run>.json``.

    Fixture format::

        {"_synthetic": true, "response": {...}}          # JSON object returned as text
        {"_synthetic": true, "raw": "not json"}          # raw text (invalid output tests)
        {"_synthetic": true, "attempts": [<item>, ...]}  # one item per (re)try attempt

    Matching is by case, step and run – never by prompt hash – so prompt edits do not
    break tests. Without a fixture, ``default`` (if given) is returned, else an error.
    """

    def __init__(self, fixtures_dir: str | Path | list, default: dict | None = None, model: str = "fake-llm"):
        dirs = fixtures_dir if isinstance(fixtures_dir, (list, tuple)) else [fixtures_dir]
        self.fixtures_dirs = [Path(d) for d in dirs]
        self.fixtures_dir = self.fixtures_dirs[0]
        self.default = default
        self.model = model
        self.calls: list[tuple[CallContext, list[dict]]] = []

    def _item_text(self, item: dict) -> str:
        if "raw" in item:
            return item["raw"]
        return json.dumps(item.get("response", {}), ensure_ascii=False)

    def complete(self, messages, json_schema=None, temperature=0.0, seed=None, context=None) -> LLMResponse:
        if context is None:
            raise LLMError("FakeLLMClient requires a CallContext")
        self.calls.append((context, messages))
        name = f"{context.step}_{context.run}.json"
        path = next(
            (d / context.case_id / name for d in self.fixtures_dirs if (d / context.case_id / name).exists()),
            self.fixtures_dir / context.case_id / name,
        )
        if not path.exists():
            # the same response for every run when only <step>_1 exists? No: be explicit.
            if self.default is not None:
                return LLMResponse(text=json.dumps(self.default, ensure_ascii=False), usage={}, model=self.model)
            raise LLMError(f"no fixture {path}")
        data = json.loads(path.read_text(encoding="utf-8"))
        if "attempts" in data:
            items = data["attempts"]
            item = items[min(context.attempt, len(items)) - 1]
        else:
            item = data
        text = self._item_text(item)
        usage = {"prompt_tokens": sum(len(m["content"]) for m in messages) // 3, "completion_tokens": len(text) // 3}
        return LLMResponse(text=text, usage=usage, latency_s=0.0, model=self.model)


class RecordingLLMClient:
    """Wraps a real client and stores every response as a fixture (``cdc record-fixtures``)."""

    def __init__(self, inner: LLMClient, out_dir: str | Path):
        self.inner = inner
        self.model = inner.model
        self.out_dir = Path(out_dir)

    def complete(self, messages, json_schema=None, temperature=0.0, seed=None, context=None) -> LLMResponse:
        resp = self.inner.complete(messages, json_schema, temperature, seed, context)
        if context is not None:
            path = self.out_dir / context.case_id / f"{context.step}_{context.run}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() and context.attempt > 1 else None
            item: dict[str, Any]
            try:
                item = {"response": json.loads(extract_json_text(resp.text))}
            except json.JSONDecodeError:
                item = {"raw": resp.text}
            record = {"_synthetic": False, "_recorded_model": self.model}
            if existing is not None:
                attempts = existing.get("attempts") or [{k: v for k, v in existing.items() if k in ("response", "raw")}]
                record["attempts"] = attempts + [item]
            else:
                record.update(item)
            path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        return resp


def make_client(cfg: Config) -> LLMClient:
    return OpenAICompatClient(cfg)
