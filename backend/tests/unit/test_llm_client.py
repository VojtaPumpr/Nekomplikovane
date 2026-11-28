import json

from cdc_harness.extract.llm_call import call_validated
from cdc_harness.llm_client import CallContext, FakeLLMClient, extract_json_text, structured_output_kwargs
from cdc_harness.models import ExtractionOutput


def test_retry_then_success(tmp_path):
    d = tmp_path / "X"
    d.mkdir()
    (d / "extract_1.json").write_text(
        json.dumps({"_synthetic": True, "attempts": [{"raw": "oops"}, {"response": {"complications": []}}]}),
        encoding="utf-8",
    )
    client = FakeLLMClient(tmp_path)
    out = call_validated(client, [{"role": "user", "content": "x"}], ExtractionOutput, CallContext("X", "extract"), 0.0, 2)
    assert out.output is not None and out.attempts == 2
    # the retry message carries the validation error
    assert "není validní JSON" in client.calls[-1][1][-1]["content"]


def test_invalid_after_retries(fake_llm):
    out = call_validated(fake_llm, [{"role": "user", "content": "x"}], ExtractionOutput, CallContext("SYN-0001", "extract", 7), 0.0, 2)
    assert out.output is None and out.error.startswith("INVALID_LLM_OUTPUT") and out.attempts == 3


def test_json_extraction_and_adapter():
    assert extract_json_text('```json\n{"a": 1}\n```') == '{"a": 1}'
    assert extract_json_text('Tady: {"a": 1} hotovo') == '{"a": 1}'
    schema = {"type": "object"}
    assert structured_output_kwargs("vllm", schema)["response_format"]["type"] == "json_schema"
    assert "extra_body" in structured_output_kwargs("ollama", schema)
    assert structured_output_kwargs("llamacpp", schema)["response_format"]["schema"] == schema
    assert structured_output_kwargs("json_mode", schema) == {"response_format": {"type": "json_object"}}


def test_lenient_day_parsing():
    out = ExtractionOutput.model_validate(
        {"complications": [{"description": "x", "onset_day": "D+5", "evidence": [{"segment_id": "D1:L1", "quote": "q"}]}]}
    )
    assert out.complications[0].onset_day == 5


def test_real_client_log_with_context(tmp_path):
    # regression: CallContext has slots=True (no __dict__); logging crashed every real LLM call
    from cdc_harness.llm_client import OpenAICompatClient

    client = object.__new__(OpenAICompatClient)
    client.model = "m"
    client._log_path = tmp_path / "calls.jsonl"
    import threading

    client._lock = threading.Lock()
    client._log([{"role": "user", "content": "x"}], "y", {}, 0.1, CallContext("SYN-0001", "extract", 2), None)
    rec = json.loads(client._log_path.read_text(encoding="utf-8"))
    assert rec["context"] == {"case_id": "SYN-0001", "step": "extract", "run": 2, "attempt": 1}


def test_anthropic_server_type_omits_temperature_and_response_format(monkeypatch):
    """Claude's OpenAI-compatible endpoint: no json_object/temperature<1 (400) -> prompt-only JSON."""
    import sys
    import types

    from cdc_harness.config import load_config
    from cdc_harness.llm_client import OpenAICompatClient

    sent: dict = {}

    class _Completions:
        def create(self, **kwargs):
            sent.update(kwargs)
            msg = types.SimpleNamespace(content='{"complications": []}')
            usage = types.SimpleNamespace(prompt_tokens=1, completion_tokens=1)
            return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)], usage=usage)

    class _OpenAI:
        def __init__(self, **kwargs):
            self.chat = types.SimpleNamespace(completions=_Completions())

    monkeypatch.setitem(sys.modules, "openai", types.SimpleNamespace(OpenAI=_OpenAI))
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_SERVER_TYPE", "anthropic")
    monkeypatch.setenv("LLM_MAX_TOKENS", "16000")
    cfg = load_config()
    cfg["llm"]["log_dir"] = None
    client = OpenAICompatClient(cfg)
    assert structured_output_kwargs("anthropic", {"type": "object"}) == {}
    out = client.complete([{"role": "user", "content": "x"}], json_schema={"type": "object"}, temperature=0.7, seed=3)
    assert out.text == '{"complications": []}'
    assert "temperature" not in sent and "seed" not in sent and "response_format" not in sent
    assert sent["max_tokens"] == 16000
