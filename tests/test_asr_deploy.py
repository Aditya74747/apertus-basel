import dataclasses
import importlib.util
from pathlib import Path

import pytest

from css_voicebot import asr

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("hf_space", ROOT / "deploy" / "hf_space.py")


def _space():
    pytest.importorskip("dotenv")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_incomplete_model_folder_is_refused(tmp_path, monkeypatch):
    (tmp_path / "config.json").write_text("{}")
    monkeypatch.setattr(asr, "settings", dataclasses.replace(asr.settings, asr_model=str(tmp_path)))
    with pytest.raises(RuntimeError, match="model.bin"):
        asr.resolve_model()


def test_whisper_space_settings():
    m = _space()
    v = m.variables("whisper", "swiss", 3, gpu=False, microphone=False)
    assert v["ASR_BACKEND"] == "whisper" and v["ASR_LOCAL_ONLY"] == "1" and v["ASR_SUBFOLDER"] == "ct2"
    assert v["DEMO_MICROPHONE"] == "0" and "ELEVENLABS_API_KEY" not in m.SECRETS
    assert m.preload_yaml().count("  - ") == 2


def test_generated_space_files(monkeypatch, tmp_path):
    pytest.importorskip("gradio")
    m = _space()
    monkeypatch.setattr(m, "STAGE", tmp_path / "space")
    out = m.build("whisper", gpu=True)
    req = (out / "requirements.txt").read_text()
    assert "faster-whisper==1.2.1" in req and "nvidia-cudnn-cu12" in req
    readme = (out / "README.md").read_text()
    assert "preload_from_hub:" in readme.split("---")[1] and "ElevenLabs" not in readme
    compile((out / "app.py").read_text(), "app.py", "exec")


def test_preloaded_cache_resolves_offline(monkeypatch, tmp_path):
    hub = pytest.importorskip("huggingface_hub")
    rev = "a" * 40
    folder = tmp_path / "models--org--model" / "snapshots" / rev / "ct2"
    folder.mkdir(parents=True)
    for f in (*asr.MODEL_FILES, "vocabulary.json"):
        (folder / f).write_text("x")
    real = hub.snapshot_download
    monkeypatch.setattr(hub, "snapshot_download", lambda *a, **k: real(*a, cache_dir=tmp_path, **k))
    monkeypatch.setattr(asr, "settings", dataclasses.replace(
        asr.settings, asr_model="org/model", asr_revision=rev, asr_subfolder="ct2", asr_local_only=True))
    assert Path(asr.resolve_model()) == folder


def test_gpu_runtime_error_falls_back_to_cpu(monkeypatch):
    from types import SimpleNamespace

    class Fake:
        def __init__(self, cpu):
            self.model = SimpleNamespace(device="cpu" if cpu else "cuda", compute_type="int8" if cpu else "float16")

        def transcribe(self, samples, **kw):
            if self.model.device == "cuda":
                raise RuntimeError("libcublas.so.12 not found")
            return [SimpleNamespace(text=" ok ")], SimpleNamespace(language="de", language_probability=1.0)

    monkeypatch.setattr(asr, "_cpu_only", False)
    monkeypatch.setattr(asr, "_model", lambda cpu=False: Fake(cpu))
    assert asr._run([0.0], "de")[0] == "ok" and asr.effective_device() == "cpu int8"
