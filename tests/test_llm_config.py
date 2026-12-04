from dataclasses import replace
from types import SimpleNamespace

import pytest

from css_voicebot import llm
from css_voicebot.config import Settings


def test_optional_model_overrides_default_to_main_model(monkeypatch):
    monkeypatch.setenv("LLM_NAME", "local/apertus-main")
    monkeypatch.delenv("GUARD_MODEL", raising=False)
    monkeypatch.delenv("VISUAL_MODEL", raising=False)

    settings = Settings()

    assert settings.guard_model == settings.llm_name == "local/apertus-main"
    assert settings.visual_model == settings.llm_name


def test_blank_model_overrides_default_to_main_model(monkeypatch):
    monkeypatch.setenv("LLM_NAME", "provider/apertus-main")
    monkeypatch.setenv("GUARD_MODEL", "")
    monkeypatch.setenv("VISUAL_MODEL", "")

    settings = Settings()

    assert settings.guard_model == settings.llm_name == "provider/apertus-main"
    assert settings.visual_model == settings.llm_name


def test_validate_models_reports_unserved_ids_without_blocking_startup(monkeypatch, caplog):
    settings = replace(
        llm.settings, llm_api_key="synthetic-key", llm_name="served-main",
        guard_model="missing-guard", visual_model="missing-visual",
    )
    monkeypatch.setattr(llm, "settings", settings)

    class Client:
        def with_options(self, **kwargs):
            assert kwargs == {"timeout": 5.0}
            return self

        class Models:
            @staticmethod
            def list():
                return SimpleNamespace(data=[SimpleNamespace(id="served-main")])

        models = Models()

    monkeypatch.setattr(llm, "_client", lambda: Client())

    assert llm.validate_models() == ("GUARD_MODEL", "VISUAL_MODEL")
    assert "missing-guard" in caplog.text and "missing-visual" in caplog.text
    assert "synthetic-key" not in caplog.text


def test_validate_models_continues_when_endpoint_has_no_model_listing(monkeypatch, caplog):
    monkeypatch.setattr(llm, "settings", replace(llm.settings, llm_api_key="synthetic-key"))

    class Client:
        def with_options(self, **kwargs):
            return self

        class Models:
            @staticmethod
            def list():
                raise RuntimeError("synthetic-token must not be logged")

        models = Models()

    monkeypatch.setattr(llm, "_client", lambda: Client())

    assert llm.validate_models() == ()
    assert "RuntimeError" in caplog.text
    assert "synthetic-token" not in caplog.text


def test_validate_models_skips_when_llm_is_unconfigured(monkeypatch):
    monkeypatch.setattr(llm, "settings", replace(llm.settings, llm_api_key=""))
    monkeypatch.setattr(llm, "_client", lambda: pytest.fail("unconfigured client must not be created"))

    assert llm.validate_models() == ()


def test_display_endpoint_omits_url_credentials_and_query():
    assert llm._display_endpoint("https://user:pass@example.test/v1?token=synthetic-secret") == (
        "https://example.test/v1"
    )
