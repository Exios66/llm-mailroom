import httpx
import pytest


class TestVendoredProviderSeam:
    """hub#42: the vendored LangChain sorter/contracts agents build their own
    ChatOpenAI — they must resolve through the SHARED provider seam so
    DEFAULT_PROVIDER=vllm / VLLM_BASE_URL take effect and the champion id is
    remapped via taxonomy vllm_model_map.

    These tests opt out of the suite-wide FakeLangChainLLM autouse mock
    (marker no_langchain_mock) and exercise the real llm() construction path.
    """

    def _capture_chat_openai(self, monkeypatch):
        captured = {}

        class _CaptureChatOpenAI:
            def __init__(self, **kwargs):
                captured.update(kwargs)
                self.extra_body = None

        from langchain_agents import base_agent as lc_base

        monkeypatch.setattr(lc_base, "ChatOpenAI", _CaptureChatOpenAI)
        # Provider configs are built once from the environment; an earlier test in the same
        # process may have cached them, so rebuild them from the env these tests set.
        from llm import providers

        monkeypatch.setattr(providers, "_providers_cache", None)
        return captured

    @pytest.mark.no_langchain_mock
    def test_vllm_provider_routes_vendored_sorter(self, monkeypatch):
        # vLLM cutover must reach the vendored sorter: VLLM_BASE_URL lands on
        # the client and qwen/qwen3.7-flash is remapped to the served id.
        from agents.sorter import SorterAgent

        captured = self._capture_chat_openai(monkeypatch)
        monkeypatch.setenv("DEFAULT_PROVIDER", "vllm")
        monkeypatch.setenv("VLLM_BASE_URL", "http://vllm-test:8000/v1")
        monkeypatch.delenv("VLLM_API_KEY", raising=False)
        agent = SorterAgent()
        agent.llm()
        assert captured["base_url"] == "http://vllm-test:8000/v1"
        assert captured["model"] == "Qwen/Qwen3-8B"  # vllm_model_map remap

    @pytest.mark.no_langchain_mock
    def test_vllm_provider_routes_vendored_contracts(self, monkeypatch):
        from agents.contracts_specialist import ContractsSpecialist

        captured = self._capture_chat_openai(monkeypatch)
        monkeypatch.setenv("DEFAULT_PROVIDER", "vllm")
        monkeypatch.setenv("VLLM_BASE_URL", "http://vllm-test:8000/v1")
        monkeypatch.delenv("VLLM_API_KEY", raising=False)
        agent = ContractsSpecialist()
        agent.llm()
        assert captured["base_url"] == "http://vllm-test:8000/v1"
        assert captured["model"] == "Qwen/Qwen3-8B"

    @pytest.mark.no_langchain_mock
    def test_openrouter_default_unmapped(self, monkeypatch):
        # DEFAULT_PROVIDER unset: openrouter base + the taxonomy champion id
        # passes through untouched (no remap).
        from agents.sorter import SorterAgent

        captured = self._capture_chat_openai(monkeypatch)
        monkeypatch.delenv("DEFAULT_PROVIDER", raising=False)
        monkeypatch.delenv("VLLM_BASE_URL", raising=False)
        monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-not-real")
        agent = SorterAgent()
        agent.llm()
        assert captured["base_url"] == "https://openrouter.ai/api/v1"
        assert captured["model"] == "qwen/qwen3.7-flash"

    def test_openrouter_base_url_resolves_lazily(self, monkeypatch):
        # The vendored seam must not read OPENROUTER_BASE_URL at import time:
        # an env var set AFTER the module is imported must still take effect.
        import importlib

        from langchain_agents import openrouter_utils as ou

        monkeypatch.delenv("OPENROUTER_BASE_URL", raising=False)
        importlib.reload(ou)  # import-time value = default
        monkeypatch.setenv("OPENROUTER_BASE_URL", "http://custom:9999/v1")
        assert ou.openrouter_base_url() == "http://custom:9999/v1"


class TestStructuredCallJsonInvariant:
    """The `json_object` response format requires the literal token `json` in
    the messages for some providers (Qwen via Alibaba rejects with HTTP 400
    otherwise). Every `_call_structured` request on the mailroom's own base
    (agents/base.py) must carry it regardless of the document content.

    NOTE: the LangChain sorter/contracts specialist no longer use this base —
    they use with_structured_output (JSON-schema method) via the vendored
    langchain_agents stack and are exempt from this invariant.
    """

    def test_messages_contain_literal_json_token(self, sample_corporate_text, mock_openai_client):
        mock_openai_client.chat.completions.create.return_value.choices[0].message.content = (
            '{"entity_name": "ACME", "record_type": "bylaws", "confidence": 0.9}'
        )
        from agents.corporate_records_specialist import CorporateRecordsSpecialist
        agent = CorporateRecordsSpecialist()
        agent.client = mock_openai_client
        agent.model = "test-model"
        agent.extract(sample_corporate_text[:1000])

        kwargs = mock_openai_client.chat.completions.create.call_args.kwargs
        messages = kwargs["messages"]
        assert messages, "expected messages in call kwargs"

        user_content = messages[-1]["content"]
        assert "json" in user_content.lower(), (
            "user message must contain the literal token 'json' so providers "
            "accept response_format json_object"
        )

    def test_response_format_is_json_object(self, sample_corporate_text, mock_openai_client):
        mock_openai_client.chat.completions.create.return_value.choices[0].message.content = (
            '{"entity_name": "ACME", "record_type": "bylaws", "confidence": 0.9}'
        )
        from agents.corporate_records_specialist import CorporateRecordsSpecialist
        agent = CorporateRecordsSpecialist()
        agent.client = mock_openai_client
        agent.model = "test-model"
        agent.extract(sample_corporate_text[:1000])

        kwargs = mock_openai_client.chat.completions.create.call_args.kwargs
        assert kwargs.get("response_format") == {"type": "json_object"}

    def test_invariant_holds_even_when_doc_has_no_json_word(self, mock_openai_client):
        text = "This document contains absolutely no structured-data keywords at all."
        assert "json" not in text.lower()
        mock_openai_client.chat.completions.create.return_value.choices[0].message.content = (
            '{"entity_name": "ACME", "record_type": "bylaws", "confidence": 0.5}'
        )
        from agents.corporate_records_specialist import CorporateRecordsSpecialist
        agent = CorporateRecordsSpecialist()
        agent.client = mock_openai_client
        agent.model = "test-model"
        agent.extract(text)

        kwargs = mock_openai_client.chat.completions.create.call_args.kwargs
        messages = kwargs["messages"]
        assert "json" in messages[-1]["content"].lower()


class TestVendoredRetryContract:
    """L-16/L-17: vendored agents route invokes through the shared retry
    contract — SDK max_retries=0, retryable-only filtering, deadline checks."""

    def test_sdk_max_retries_disabled(self):
        # conftest mocks ChatOpenAI + BaseAgent.llm, so assert the CONTRACT at
        # the source file: the ChatOpenAI(...) constructor uses max_retries=0
        # (single retry layer — L-16/L-17).
        import inspect
        import langchain_agents.base_agent as ba

        src = inspect.getsource(ba)
        assert "max_retries=0" in src
        # The constructor call itself must not enable SDK retries.
        call = src[src.index("ChatOpenAI("):src.index("if self._reasoning_effort:")]
        assert "max_retries=0" in call

    @staticmethod
    def _record_sleeps(monkeypatch) -> list[float]:
        """Replace the backoff sleep with a recorder. ``_invoke_with_retry`` does
        ``import time as _time`` and calls ``_time.sleep(delay)``, i.e. the module
        attribute ``time.sleep``, so patching it keeps the real backoff delays (which
        add up to several seconds) out of the test run while still capturing them."""
        import time

        delays: list[float] = []
        monkeypatch.setattr(time, "sleep", delays.append)
        return delays

    def test_retryable_error_is_retried(self, monkeypatch):
        """A transient connection error is retried until it succeeds, backing off once per failed attempt."""
        from langchain_agents.base_agent import BaseAgent

        class A(BaseAgent):
            agent_name = "t"

            def system_prompt(self) -> str:
                return "p"

        agent = A(model="qwen/qwen3.7-flash")
        calls = {"n": 0}

        def flaky():
            calls["n"] += 1
            if calls["n"] < 3:
                import openai

                raise openai.APIConnectionError(request=httpx.Request("POST", "http://provider.invalid"))
            return "ok"

        monkeypatch.setattr(agent, "_check_deadline", lambda: None)
        delays = self._record_sleeps(monkeypatch)
        result = agent._invoke_with_retry(flaky)
        assert result == "ok"
        assert calls["n"] == 3
        assert len(delays) == 2 and all(d > 0 for d in delays), delays  # one backoff per failed attempt

    def test_non_retryable_error_not_retried(self, monkeypatch):
        """A 400 is raised on the first attempt, with no retry and no backoff."""
        from langchain_agents.base_agent import BaseAgent

        class A(BaseAgent):
            agent_name = "t"

            def system_prompt(self) -> str:
                return "p"

        agent = A(model="qwen/qwen3.7-flash")
        calls = {"n": 0}

        import openai
        import httpx

        def bad_request():
            calls["n"] += 1
            resp = httpx.Response(400, request=httpx.Request("POST", "http://x"))
            raise openai.BadRequestError("400 json marker", response=resp, body=None)

        monkeypatch.setattr(agent, "_check_deadline", lambda: None)
        delays = self._record_sleeps(monkeypatch)
        with pytest.raises(openai.BadRequestError):
            agent._invoke_with_retry(bad_request)
        assert calls["n"] == 1  # never retried
        assert delays == []  # and never backed off

    def test_exhausted_attempts_raise(self, monkeypatch):
        """After the configured attempts the last error is raised, with no sleep after the final one."""
        from langchain_agents.base_agent import BaseAgent

        class A(BaseAgent):
            agent_name = "t"

            def system_prompt(self) -> str:
                return "p"

        agent = A(model="qwen/qwen3.7-flash")
        calls = {"n": 0}

        import openai

        def always_fail():
            calls["n"] += 1
            raise openai.APIConnectionError(request=httpx.Request("POST", "http://provider.invalid"))

        monkeypatch.setattr(agent, "_check_deadline", lambda: None)
        delays = self._record_sleeps(monkeypatch)
        with pytest.raises(openai.APIConnectionError):
            agent._invoke_with_retry(always_fail)
        assert calls["n"] == 5  # max_attempts from taxonomy llm_retry
        assert len(delays) == 4 and all(d > 0 for d in delays), delays  # no sleep after the last attempt


class TestStructuredCallNonObjectJson:
    """`_call_structured` callers do `result.get(...)`; valid JSON that is not
    an object (list, string, number, null) must come back as the same
    parse-error dict a JSONDecodeError produces, not leak a non-dict."""

    @pytest.mark.parametrize("raw", ['[{"a": 1}]', '"text"', "42", "null"])
    def test_non_object_json_reported_as_parse_error(self, monkeypatch, raw):
        from agents.corporate_records_specialist import CorporateRecordsSpecialist

        agent = CorporateRecordsSpecialist()
        monkeypatch.setattr(agent, "_call_llm", lambda *a, **kw: raw)
        result = agent._call_structured("extract json", json_schema={"type": "object"})
        assert result == {"_raw": raw, "_parse_error": True}
