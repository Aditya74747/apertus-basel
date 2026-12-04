"""Browser demo (works on phones): speak or type a question, get a sourced answer streamed from Apertus.

Run locally:              uv run css-voicebot ui
Public link + QR code:    uv run css-voicebot ui --share
Behind your own tunnel:   uv run css-voicebot ui --public-url https://xyz.trycloudflare.com
"""

from __future__ import annotations

import threading

from .config import ROOT, settings

_asr_lock = threading.Lock()  # one transcription at a time on the (small) GPU

EXAMPLES = [
    "Was ist der Unterschied zwischen Franchise und Selbstbehalt?",
    "Meine Franchise ist 300 Franken und ich habe eine Rechnung über 1000 Franken. Wie viel zahle ich?",
    "Welche Franchise würden Sie mir empfehlen?",
    "Gibt es eine Obergrenze für den Selbstbehalt pro Jahr?",
    "La quote-part s'applique-t-elle à toute la facture ou seulement après la franchise ?",
]

DISCLAIMER = (
    "Allgemeine Informationen zu Franchise und Selbstbehalt, mit Quellen. **Keine persönliche Beratung.** "
    "Bitte nennen Sie keine Versichertennummer, keine Gesundheits- oder Personendaten. "
    "Aufnahmen werden nur zur Transkription verwendet und nach wenigen Minuten gelöscht. "
    "Prototyp der Hack Apertus Basel, Antworten von Apertus v1.5 können Fehler enthalten."
)


def _respond(audio_path: str | None, typed: str):
    from .pipeline import answer_stream

    question, note = (typed or "").strip(), ""
    if audio_path:
        from .asr import transcribe

        yield "…", "_Ich höre zu und transkribiere…_", ""
        with _asr_lock:
            t = transcribe(audio_path)
        question, note = t.text, f"erkannt: {t.language} ({t.language_probability:.0%})"
    if not question:
        yield "", "Bitte eine Frage sprechen oder eintippen.", ""
        return

    yield question, "_Suche in den Quellen…_", ""
    meta = ""
    for a in answer_stream(question):
        if not meta:
            src = "\n".join(f"**[Q{s['n']}]** [{s['title']}]({s['url']})" for s in a.sources)
            meta = f"Typ: `{a.intent}` · Sprache: `{a.lang + ('+' + a.lang2 if a.lang2 else '')}`" + (f" · {note}" if note else "")
            meta += ("\n\n**Quellen**\n\n" + src) if src else ""
        yield question, a.text, meta


def build():
    import gradio as gr

    with gr.Blocks(title="Krankenversicherung einfach erklärt", delete_cache=(300, 600)) as demo:
        gr.Markdown("## 🩺 Krankenversicherung einfach erklärt")
        gr.Markdown(DISCLAIMER + (
            " Die Spracherkennung läuft über ElevenLabs (externer Dienst)."
            if settings.asr_backend == "elevenlabs" else " Die Spracherkennung läuft lokal (Whisper)."
        ))
        audio = gr.Audio(sources=["microphone", "upload"], type="filepath", label="🎤 Frage sprechen")
        typed = gr.Textbox(label="…oder eintippen", lines=2, placeholder="z. B. Was ist der Selbstbehalt?")
        btn = gr.Button("Fragen", variant="primary", size="lg")
        transcript = gr.Textbox(label="Ihre Frage", interactive=False)
        out = gr.Markdown()
        src = gr.Markdown()
        gr.Examples(EXAMPLES, inputs=typed, label="Beispiele")
        btn.click(_respond, [audio, typed], [transcript, out, src])
        typed.submit(_respond, [audio, typed], [transcript, out, src])
    return demo


def launch(share: bool = False, public_url: str | None = None) -> None:
    try:
        import gradio  # noqa: F401
    except ImportError as e:
        raise RuntimeError("The demo UI needs the 'ui' extra: uv sync --extra ui --extra voice") from e
    from .pipeline import index
    from .qr import make_qr

    index()  # load the corpus now, not on the first visitor's request
    demo = build()
    demo.queue(default_concurrency_limit=settings.concurrency, max_size=64)
    _, local_url, share_url = demo.launch(
        server_name=settings.host, server_port=settings.port, share=share, prevent_thread_lock=True
    )
    url = public_url or share_url or local_url
    print(f"\nDemo URL: {url}")
    if public_url or share_url:
        make_qr(url, ROOT / "demo_qr.png")
    else:
        print("Local only. Use --share (or a tunnel + --public-url) to reach it from phones.")
    demo.block_thread()
