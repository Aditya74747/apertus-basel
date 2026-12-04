from dataclasses import replace

import pytest

from css_voicebot import guardrails, llm, pipeline


@pytest.fixture(autouse=True)
def disable_live_llm(monkeypatch):
    for module in (guardrails, llm, pipeline):
        monkeypatch.setattr(module, "settings", replace(module.settings, llm_api_key=""))
