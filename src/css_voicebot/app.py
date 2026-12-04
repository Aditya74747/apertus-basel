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
    "Ich habe eine Rechnung bekommen. Muss ich die selber bezahlen?",
    "La quote-part s'applique-t-elle à toute la facture ou seulement après la franchise ?",
]

DISCLAIMER = (
    "Allgemeine Informationen zu Franchise und Selbstbehalt, mit Quellen. **Keine persönliche Beratung.** "
    "Bitte nennen Sie keine Versichertennummer, keine Gesundheits- oder Personendaten. "
    "Aufnahmen werden nur zur Transkription verwendet und nach wenigen Minuten gelöscht. "
    "Prototyp der Hack Apertus Basel, Antworten von Apertus v1.5 können Fehler enthalten."
)


def _respond(audio_path: str | None, typed: str, conv, chat: list):
    """One chat turn. `conv` is this browser session's Conversation (gr.State): it lives only in memory
    and disappears with the tab or the "Neues Gespräch" button."""
    from .conversation import Conversation, respond_stream

    conv = conv or Conversation()
    chat = list(chat or [])
    question, note = (typed or "").strip(), ""
    if audio_path:
        from .asr import transcribe

        yield conv, chat + [{"role": "assistant", "content": "_Ich höre zu und transkribiere…_"}], "", ""
        with _asr_lock:
            t = transcribe(audio_path)
        question, note = t.text, f"erkannt: {t.language} ({t.language_probability:.0%})"
    if not question:
        yield conv, chat, "", "Bitte eine Frage sprechen oder eintippen."
        return

    chat.append({"role": "user", "content": question})
    yield conv, chat + [{"role": "assistant", "content": "_Suche in den Quellen…_"}], "", ""
    meta, a = "", None
    for a in respond_stream(conv, question):
        if not meta:
            src = "\n".join(f"**[Q{s['n']}]** [{s['title']}]({s['url']})" for s in a.sources)
            meta = f"Typ: `{a.intent}` · Sprache: `{a.lang + ('+' + a.lang2 if a.lang2 else '')}`" + (f" · {note}" if note else "")
            meta += "\n\n" + _slots_line(conv)
            meta += ("\n\n**Quellen**\n\n" + src) if src else ""
        yield conv, chat + [{"role": "assistant", "content": a.text}], "", meta
    if a is not None and a.intent == "refer_personal_data":
        chat[-1] = {"role": "user", "content": "(Angaben entfernt)"}  # do not keep personal data on screen
        yield conv, chat + [{"role": "assistant", "content": a.text}], "", meta


def _slots_line(conv) -> str:
    """What the bot remembers in this conversation, shown so the user can correct it."""
    from .calculator import chf

    s = conv.slots
    def fmt(v):
        return "–" if v is None else ("ausgeschöpft" if v == float("inf") else f"CHF {chf(v)}")
    return (f"**Gemerkt in diesem Gespräch:** Rechnung {fmt(s.bill)} · Franchise {fmt(s.franchise)} · "
            f"dieses Jahr schon bezahlt {fmt(s.franchise_used_before)}" + (" · Kind" if s.person == "child" else ""))


def _reset():
    from .conversation import Conversation

    return Conversation(), [], "", ""


def build():
    import gradio as gr

    with gr.Blocks(title="Krankenversicherung einfach erklärt", delete_cache=(300, 600)) as demo:
        gr.Markdown("## 🩺 Krankenversicherung einfach erklärt")
        gr.Markdown(DISCLAIMER + (
            " Die Spracherkennung läuft über ElevenLabs (externer Dienst)."
            if settings.asr_backend == "elevenlabs" else " Die Spracherkennung läuft lokal (Whisper)."
        ) + " Das Gespräch wird nur in diesem Browser-Tab gehalten und nicht gespeichert.")
        conv = gr.State(None)
        chat = gr.Chatbot(label="Gespräch", height=420)
        audio = gr.Audio(sources=["microphone", "upload"], type="filepath", label="🎤 Frage sprechen")
        typed = gr.Textbox(label="…oder eintippen", lines=2, placeholder="z. B. Was ist der Selbstbehalt?")
        with gr.Row():
            btn = gr.Button("Fragen", variant="primary", size="lg")
            new = gr.Button("Neues Gespräch", size="lg")
        src = gr.Markdown()
        gr.Examples(EXAMPLES, inputs=typed, label="Beispiele")
        btn.click(_respond, [audio, typed, conv, chat], [conv, chat, typed, src])
        typed.submit(_respond, [audio, typed, conv, chat], [conv, chat, typed, src])
        new.click(_reset, None, [conv, chat, typed, src])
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
