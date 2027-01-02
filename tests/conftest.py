"""Shared by every test: no test may reach Gemini or Langfuse, even on a laptop with real keys in .env."""
import pytest

from garagedesk import llm, tracing


@pytest.fixture(autouse=True)
def no_gemini(monkeypatch):
    def refuse():
        raise RuntimeError("a test tried to call Gemini")
    monkeypatch.setattr(llm, "client", refuse)


@pytest.fixture(autouse=True)
def no_langfuse(monkeypatch):
    monkeypatch.setattr(tracing, "client", lambda: None)
