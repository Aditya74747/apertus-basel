"""Browser demo: speak (or type) a question, get a sourced text answer.

Run:  uv sync --extra ui --extra voice  &&  uv run css-voicebot ui
"""

from __future__ import annotations


def _respond(audio_path: str | None, typed: str):
    from .pipeline import answer

    question, note = (typed or "").strip(), ""
    if audio_path:
        from .asr import transcribe

        t = transcribe(audio_path)
        question, note = t.text, f"Erkannte Sprache: {t.language} ({t.language_probability:.0%})"
    if not question:
        return "", "Bitte eine Frage sprechen oder eintippen.", ""
    a = answer(question)
    sources = "\n".join(f"**[Q{s['n']}]** [{s['title']}]({s['url']})" for s in a.sources)
    meta = f"Intent: `{a.intent}` · Sprache: `{a.lang}`" + (f" · {note}" if note else "")
    return question, a.text, f"{meta}\n\n{sources}"


def launch(share: bool = False) -> None:
    try:
        import gradio as gr
    except ImportError as e:
        raise RuntimeError("The demo UI needs the 'ui' extra: uv sync --extra ui") from e

    with gr.Blocks(title="Krankenversicherung einfach erklärt") as demo:
        gr.Markdown(
            "## Krankenversicherung einfach erklärt\n"
            "Allgemeine Informationen zu Franchise und Selbstbehalt, mit Quellen. "
            "Keine persönliche Beratung. Bitte keine Versichertennummer oder persönlichen Daten nennen."
        )
        with gr.Row():
            audio = gr.Audio(sources=["microphone", "upload"], type="filepath", label="Frage sprechen")
            typed = gr.Textbox(label="…oder eintippen", lines=3)
        btn = gr.Button("Fragen", variant="primary")
        transcript = gr.Textbox(label="Ihre Frage", interactive=False)
        out = gr.Markdown(label="Antwort")
        src = gr.Markdown()
        btn.click(_respond, [audio, typed], [transcript, out, src])
    demo.launch(share=share)
