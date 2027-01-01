"""Shared by every test: no test may reach Gemini, even on a laptop with a real key in .env."""
import pytest

from garagedesk import llm


@pytest.fixture(autouse=True)
def no_gemini(monkeypatch):
    def refuse():
        raise RuntimeError("a test tried to call Gemini")
    monkeypatch.setattr(llm, "client", refuse)
