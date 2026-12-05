"""Tests for settings (config.setting). Run with:  uv run pytest"""
import config


def test_a_setting_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("GARAGEDESK_TEST_SETTING", "from-env")
    assert config.setting("GARAGEDESK_TEST_SETTING") == "from-env"


def test_a_missing_setting_gives_the_default(monkeypatch):
    monkeypatch.delenv("GARAGEDESK_TEST_SETTING", raising=False)
    assert config.setting("GARAGEDESK_TEST_SETTING", "default") == "default"
    assert config.setting("GARAGEDESK_TEST_SETTING") is None


def test_no_secret_is_in_the_repository():
    ignored = (config.ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".env*" in ignored and ".streamlit/secrets.toml" in ignored
