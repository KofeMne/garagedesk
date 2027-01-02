"""What Langfuse gets, with the real SDK writing to memory instead of the network. Run with:  uv run pytest"""
import uuid
from types import SimpleNamespace

import pytest
from langfuse import Langfuse
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

import config
from garagedesk import agent, llm, store, tools, tracing

REAL_CLIENT = tracing.client      # before conftest.py replaces it for each test

NAME, PHONE = "Zeferina Quaresma", "+351912345678"
PRIVATE = ("Zeferina", "Quaresma", "912345678", "912 345 678")


class ApiError(Exception):
    status_code = 503


@pytest.fixture
def sent(monkeypatch):
    """sent() gives the spans that would have gone to Langfuse, by name."""
    exporter = InMemorySpanExporter()
    langfuse = Langfuse(public_key=f"pk-{uuid.uuid4()}", secret_key="sk-test", base_url="http://127.0.0.1:9",
                        tracer_provider=TracerProvider(), span_exporter=exporter)
    monkeypatch.setattr(tracing, "client", lambda: langfuse)

    def spans():
        langfuse.flush()
        return exporter.get_finished_spans()
    yield spans
    langfuse.shutdown()


@pytest.fixture
def gemini(monkeypatch):
    """gemini(answer, ...) scripts the API below llm.py, so that llm.ask itself runs. An exception is raised."""
    def script(*answers):
        queue = list(answers)

        def create(**request):
            answer = queue.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        monkeypatch.setattr(llm, "client", lambda: SimpleNamespace(interactions=SimpleNamespace(create=create)))
    return script


def interaction(text="", *calls):
    usage = SimpleNamespace(total_input_tokens=100, total_output_tokens=20, total_thought_tokens=5, total_tokens=125)
    return SimpleNamespace(id="r1", steps=list(calls), output_text=text, usage=usage,
                           status="requires_action" if calls else "completed")


def call(name, **arguments):
    return SimpleNamespace(type="function_call", id="c1", name=name, arguments=arguments)


def everything(spans):
    return " ".join(span.to_json() for span in spans)


def test_one_answer_is_one_trace_with_the_model_and_tool_calls_inside(sent, gemini):
    gemini(interaction("", call("get_service_price")), interaction("It costs 70 EUR."))
    agent.reply("How much is it?")
    spans = sent()
    assert sorted(span.name for span in spans) == ["agent.reply", "get_service_price", "llm.ask", "llm.ask"]
    assert len({span.context.trace_id for span in spans}) == 1
    root = next(span for span in spans if span.name == "agent.reply")
    assert root.parent is None
    assert all(span.parent.span_id == root.context.span_id for span in spans if span is not root)


def test_a_model_call_has_its_model_tokens_and_time(sent, gemini):
    gemini(interaction("Hello!"))
    agent.reply("Hi")
    span = next(span for span in sent() if span.name == "llm.ask")
    text = span.to_json()
    assert config.MODEL in text
    for tokens in ('\\"input\\": 100', '\\"output\\": 25', '\\"total\\": 125'):
        assert tokens in text
    assert span.end_time >= span.start_time


def test_names_and_phones_never_reach_langfuse(sent, gemini, monkeypatch):
    booking = {"reference": "GD-0001", "customer_name": NAME, "phone": PHONE, "status": "pending"}
    monkeypatch.setattr(store, "find_booking", lambda reference: booking)
    gemini(interaction("", call("find_booking", reference="GD-0001", phone=PHONE)),
           interaction("", call("book_slot", customer_name=NAME, phone=PHONE)),     # wrong arguments
           interaction("", call(f"call {NAME} {PHONE}")),                           # a made-up tool name
           interaction(f"Hello {NAME}, your number is {PHONE}."))
    answer, _, tool_log, _ = agent.reply(f"I am {NAME}, 912 345 678", note=f"{NAME} pressed Confirm")
    assert NAME in answer and tool_log[0]["result"]["booking"]["phone"] == PHONE     # the app itself had them
    text = everything(sent())
    assert "find_booking" in text and "book_slot" in text and "unknown" in text
    for private in PRIVATE:
        assert private not in text


def test_a_failed_model_call_is_recorded_without_its_text(sent, gemini):
    gemini(ApiError(f"cannot read: {NAME} {PHONE}"))
    with pytest.raises(ApiError):
        agent.reply("Hi")
    text = everything(sent())
    assert "error=ApiError status=503" in text and "ERROR" in text
    for private in PRIVATE:
        assert private not in text


def test_a_crashed_tool_is_an_error_without_its_text(sent, monkeypatch):
    def crash():
        raise RuntimeError(NAME)
    monkeypatch.setattr(store, "load_shop", crash)
    assert "error" in tools.run_tool("get_service_price", {})
    text = everything(sent())
    assert "ERROR" in text and "Zeferina" not in text


def test_without_keys_there_is_no_client_and_the_answer_is_the_same(gemini, monkeypatch):
    monkeypatch.setattr(config, "LANGFUSE_PUBLIC_KEY", None)
    monkeypatch.setattr(config, "LANGFUSE_SECRET_KEY", None)
    monkeypatch.setattr(tracing, "_client", None)
    monkeypatch.setattr(tracing, "_started", False)
    monkeypatch.setattr(tracing, "client", REAL_CLIENT)
    gemini(interaction("Hello!"))
    assert agent.reply("Hi")[0] == "Hello!"
    assert tracing.client() is None


def test_a_langfuse_that_cannot_start_changes_nothing(gemini, monkeypatch):
    def broken(**settings):
        raise RuntimeError("down")
    monkeypatch.setattr(tracing, "Langfuse", broken)
    monkeypatch.setattr(config, "LANGFUSE_PUBLIC_KEY", "pk-test")
    monkeypatch.setattr(config, "LANGFUSE_SECRET_KEY", "sk-test")
    monkeypatch.setattr(tracing, "_client", None)
    monkeypatch.setattr(tracing, "_started", False)
    monkeypatch.setattr(tracing, "client", REAL_CLIENT)
    gemini(interaction("Hello!"))
    assert agent.reply("Hi")[0] == "Hello!"


@pytest.mark.parametrize("step", ["open", "update", "close"])
def test_a_langfuse_that_breaks_midway_changes_nothing(step, gemini, monkeypatch):
    def fail_at(name):
        if step == name:
            raise RuntimeError("down")

    class Broken:
        def start_as_current_observation(self, **values):
            fail_at("open")
            return self

        def __enter__(self):
            return self

        def update(self, **values):
            fail_at("update")

        def __exit__(self, *error):
            fail_at("close")

    monkeypatch.setattr(tracing, "client", Broken)
    gemini(interaction("", call("get_service_price")), interaction("It costs 70 EUR."))
    assert agent.reply("How much?")[0] == "It costs 70 EUR."
