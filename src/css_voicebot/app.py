"""Browser demo (phone-first): speak, type, photograph or upload a document; get an infographic + answer.

Run locally:              uv run css-voicebot ui
Public link + QR code:    uv run css-voicebot ui --share
Behind your own tunnel:   uv run css-voicebot ui --public-url https://xyz.trycloudflare.com
"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

from .config import ROOT, settings

_asr_lock = threading.Lock()  # one transcription at a time on the (small) GPU
_ocr_lock = threading.Lock()  # one OCR at a time (CPU-heavy)
_pool = ThreadPoolExecutor(max_workers=8)  # infographic design runs next to the streamed text

EXAMPLES = [
    "Was ist der Unterschied zwischen Franchise und Selbstbehalt?",
    "Meine Franchise ist 300 Franken und ich habe eine Rechnung über 1000 Franken. Wie viel zahle ich?",
    "Welche Franchise würden Sie mir empfehlen?",
    "Gibt es eine Obergrenze für den Selbstbehalt pro Jahr?",
    "La quote-part s'applique-t-elle à toute la facture ou seulement après la franchise ?",
]

DISCLAIMER = (
    "Allgemeine Informationen zur Schweizer Grundversicherung, mit Quellen. **Keine persönliche Beratung, "
    "keine medizinische Beratung.** Bitte keine Versichertennummer, Gesundheits- oder Personendaten nennen. "
    "**Fotos und PDFs: bitte nur die synthetischen Beispielrechnungen** (oder selbst erfundene Beispiele). "
    "Dokumente werden lokal gelesen; Namen, Nummern und Adressen werden entfernt, bevor Apertus den Text sieht. "
    "Nichts wird gespeichert; Dateien werden nach wenigen Minuten gelöscht. Apertus v1.5 kann Fehler machen."
)

CSS = """
.gradio-container {max-width: 860px !important; margin: auto;}
.visual svg {width: 100%; height: auto; display: block; border-radius: 22px; box-shadow: 0 4px 18px #0001;}
.visual .dl {display: inline-block; margin: 6px 4px 0; font-size: 13px; color: #2563eb; text-decoration: none;}
.skeleton {height: 220px; border-radius: 22px; background: linear-gradient(90deg,#f3f4f6,#e5e7eb,#f3f4f6);
  background-size: 200% 100%; animation: shimmer 1.4s infinite; display: flex; align-items: center;
  justify-content: center; color: #6b7280; font-size: 17px;}
@keyframes shimmer {0% {background-position: 200% 0} 100% {background-position: -200% 0}}
.pulse {animation: pulse 1.2s infinite;} @keyframes pulse {50% {opacity: .45}}
.card {border: 1px solid #e5e7eb; border-radius: 22px; padding: 18px 20px; background: #fff;
  box-shadow: 0 2px 12px #0000000d; font-size: 16px; line-height: 1.55; color: #1f2937;}
.badges {display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 10px;}
.badge {padding: 4px 12px; border-radius: 999px; font-size: 13px; font-weight: 700;}
.badge.blue {background: #dbeafe; color: #1e40af;} .badge.green {background: #dcfce7; color: #166534;}
.badge.amber {background: #fef3c7; color: #92400e;} .badge.violet {background: #ede9fe; color: #5b21b6;}
.badge.slate {background: #e2e8f0; color: #334155;} .badge.red {background: #fee2e2; color: #991b1b;}
.badge.lang {background: #f3f4f6; color: #4b5563;}
.answer p {margin: 0 0 10px;} .answer ul {margin: 0 0 10px 18px;}
.cite {display: inline-block; min-width: 18px; padding: 0 5px; margin-left: 2px; border-radius: 9px;
  background: #2563eb; color: #fff !important; font-size: 11px; text-align: center; text-decoration: none;
  vertical-align: super;}
.split {margin: 16px 0 6px;} .split-head {display: flex; gap: 10px; align-items: baseline; flex-wrap: wrap;}
.split-head .big {font-size: 26px; font-weight: 800;}
.muted {color: #6b7280; font-size: 14px;}
.bar {display: flex; height: 34px; border-radius: 12px; overflow: hidden; margin: 8px 0; background: #f3f4f6;}
.bar.thin {height: 10px; margin: 0; border-radius: 6px; min-width: 70px;}
.seg {display: flex; align-items: center; justify-content: center; color: #fff; font-weight: 700;
  font-size: 13px; white-space: nowrap; transition: width .5s ease;}
.seg.franchise, .dot.franchise {background: #f59e0b;} .seg.sb, .dot.sb {background: #ef4444;}
.seg.insurer, .dot.insurer {background: #10b981;}
.legend {display: flex; gap: 14px; flex-wrap: wrap; font-size: 14px;}
.dot {display: inline-block; width: 11px; height: 11px; border-radius: 50%; margin-right: 5px;}
.steps {margin: 14px 0;} .steps-title {font-weight: 800; margin: 14px 0 8px;}
.step {display: flex; gap: 10px; align-items: flex-start; padding: 8px 10px; margin: 6px 0;
  background: #f8fafc; border-radius: 12px;}
.step .num {flex: none; width: 26px; height: 26px; border-radius: 50%; background: #2563eb; color: #fff;
  display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 14px;}
.meter {margin: 10px 0;} .track {height: 12px; background: #f3f4f6; border-radius: 8px; overflow: hidden;}
.fill {height: 100%; background: linear-gradient(90deg,#fca5a5,#ef4444); transition: width .5s ease;}
.billview table {width: 100%; border-collapse: collapse; font-size: 14px;}
.billview th, .billview td {padding: 6px 6px; border-bottom: 1px solid #f1f5f9; text-align: left;}
.billview .r {text-align: right; white-space: nowrap;} .billview .tot td {font-weight: 800;}
.tablewrap {overflow-x: auto;}
.check {margin-top: 8px; padding: 8px 12px; border-radius: 12px; font-weight: 700; font-size: 14px;}
.check.ok {background: #dcfce7; color: #166534;} .check.bad {background: #fee2e2; color: #991b1b;}
.check.none {background: #f3f4f6; color: #374151;}
.docnote {font-size: 13px; color: #4b5563; background: #f8fafc; border-radius: 10px; padding: 6px 10px;
  margin-bottom: 8px;}
.sources {margin-top: 6px;}
.src {display: flex; gap: 8px; align-items: center; padding: 8px 10px; margin: 6px 0; border-radius: 12px;
  border: 1px solid #e5e7eb; text-decoration: none; color: #1f2937; font-size: 14px;}
.src:hover {background: #f8fafc;}
.srcn {flex: none; width: 22px; height: 22px; border-radius: 50%; background: #2563eb; color: #fff;
  display: flex; align-items: center; justify-content: center; font-size: 12px; font-weight: 800;}
.srct {flex: 1;} .card .src, .card .src span {text-align: left !important; justify-content: flex-start;} .kind {flex: none; font-size: 11px; font-weight: 800; padding: 2px 8px; border-radius: 999px;}
.kind.law {background: #ede9fe; color: #5b21b6;} .kind.federal {background: #fee2e2; color: #991b1b;}
.kind.insurer {background: #dbeafe; color: #1e40af;} .kind.curated {background: #dcfce7; color: #166534;}
.kind.example {background: #fef3c7; color: #92400e;} .kind.ombud {background: #e2e8f0; color: #334155;}
.foot {margin-top: 12px; font-size: 12px; color: #9ca3af;}
.followups button {border-radius: 999px !important; text-align: left !important;}
"""


def _visual_html(a, future=None) -> str:
    from .infographic import placeholder, svg_block, to_svg

    if a.visual:
        return svg_block(to_svg(a.visual))
    if future is not None and future.done():
        return svg_block(to_svg(future.result()))
    return placeholder()


def _buttons(suggestions: list[str]):
    import gradio as gr

    s = (suggestions or [])[:3]
    return [gr.update(value=s[i], visible=True) if i < len(s) else gr.update(visible=False) for i in range(3)]


def _message(text: str) -> str:
    return f'<div class="card"><p>{text}</p></div>'


def respond(audio_path: str | None, typed: str, image_path: str | None, file_obj):
    """Generator for the UI: transcript, infographic, answer card, 3 follow-up buttons, cleared inputs."""
    import gradio as gr

    from .pipeline import answer_stream, make_visual
    from .render import answer_card

    clear = [gr.update(value=None)] * 3  # audio, image, file: never kept after a turn
    hidden = [gr.update(visible=False)] * 3
    question, note = (typed or "").strip(), ""
    doc_path = (getattr(file_obj, "name", None) or file_obj) if file_obj else image_path

    if audio_path:
        from .asr import transcribe

        yield ["…", '<div class="visual skeleton"><div class="pulse">🎤 Ich höre zu…</div></div>', "", *hidden,
               *clear]
        with _asr_lock:
            t = transcribe(audio_path)
        question, note = t.text, f"{t.language}"

    doc = None
    if doc_path:
        from .documents import read_document

        yield [question or "📄", '<div class="visual skeleton"><div class="pulse">📄 Dokument wird gelesen…</div></div>',
               "", *hidden, *clear]
        try:
            with _ocr_lock:
                doc = read_document(doc_path)
        except Exception as e:  # unreadable file: tell the user, keep going without it
            yield [question, "", _message(f"Das Dokument konnte nicht gelesen werden ({type(e).__name__}). "
                                          "Bitte ein PDF oder ein Foto (JPG/PNG) verwenden."), *hidden, *clear]
            return

    if not question and not doc:
        yield ["", "", _message("Bitte eine Frage sprechen, eintippen oder ein Dokument hochladen."), *hidden, *clear]
        return

    future, a = None, None
    for a in answer_stream(question, doc=doc):
        if future is None and not a.visual:
            future = _pool.submit(make_visual, a)  # Apertus designs the picture while the text streams
        yield [a.question, _visual_html(a, future) if (a.visual or future) else "", answer_card(a, streaming=True),
               *hidden, *clear]
    if future is not None:
        try:
            future.result(timeout=30)
        except Exception:
            pass
    if a is not None and not a.visual:
        make_visual(a)  # fallback picture if the design call failed or timed out
    yield [a.question + (f"  ·  🎤 {note}" if note else ""), _visual_html(a), answer_card(a), *_buttons(a.suggestions),
           *clear]


def calculator_view(franchise, bill, used, child):
    """Interactive 'what if' calculator: picture + bar + steps, recomputed on every change (no LLM)."""
    from .calculator import split_bill
    from .infographic import svg_block, to_svg, visual_for_split
    from .render import cap_meter, cost_bar, steps

    franchise = float(franchise or 0)
    s = split_bill(float(bill or 0), franchise, min(float(used or 0), franchise), 0.0, "child" if child else "adult")
    card = '<div class="card">' + cost_bar(s) + steps(s) + cap_meter(s) + "</div>"
    return svg_block(to_svg(visual_for_split(s, "de")), "rechnung.svg"), card


def build():
    import gradio as gr

    asr_note = (" Die Spracherkennung läuft über ElevenLabs (externer Dienst)."
                if settings.asr_backend == "elevenlabs" else " Die Spracherkennung läuft lokal (Whisper).")
    with gr.Blocks(title="Krankenversicherung einfach erklärt", delete_cache=(300, 600)) as demo:
        gr.Markdown("## 🩺 Krankenversicherung einfach erklärt\nFragen Sie per Stimme, Text, Foto oder PDF.")
        with gr.Accordion("ℹ️ Hinweise & Datenschutz", open=False):
            gr.Markdown(DISCLAIMER + asr_note)

        typed = gr.Textbox(label="Ihre Frage", lines=2,
                           placeholder="z. B. Was ist der Selbstbehalt?  ·  Frage zum hochgeladenen Dokument")
        with gr.Tabs():
            with gr.Tab("🎤 Sprechen"):
                audio = gr.Audio(sources=["microphone", "upload"], type="filepath", label="Frage sprechen")
            with gr.Tab("📷 Foto"):
                image = gr.Image(sources=["webcam", "upload"], type="filepath",
                                 label="Beispielrechnung fotografieren oder Bild wählen")
            with gr.Tab("📄 PDF / Bild"):
                file = gr.File(label="PDF oder Bild hochladen", file_types=[".pdf", "image"], type="filepath")
        btn = gr.Button("Fragen", variant="primary", size="lg")

        transcript = gr.Textbox(label="Beantwortete Frage (erkannt / gestellt)", interactive=False)
        visual = gr.HTML()
        card = gr.HTML()
        gr.Markdown("**💬 Das könnte Sie auch interessieren**")
        with gr.Column(elem_classes="followups"):
            follow = [gr.Button(visible=False, size="sm", variant="secondary") for _ in range(3)]

        with gr.Accordion("🧮 Selbst rechnen: Was zahle ich bei …?", open=False):
            with gr.Row():
                f_dd = gr.Dropdown([0, 100, 200, 300, 400, 500, 600, 1000, 1500, 2000, 2500], value=300,
                                   label="Franchise (CHF)")
                child = gr.Checkbox(label="Kind (Selbstbehalt max. CHF 350)")
            bill_s = gr.Slider(0, 10000, value=1000, step=50, label="Rechnungsbetrag (CHF)")
            used_s = gr.Slider(0, 2500, value=0, step=50, label="Franchise dieses Jahr schon bezahlt (CHF)")
            calc_visual = gr.HTML()
            calc_card = gr.HTML()
        gr.Examples(EXAMPLES, inputs=typed, label="Beispiele")

        outputs = [transcript, visual, card, *follow, audio, image, file]
        inputs = [audio, typed, image, file]
        btn.click(respond, inputs, outputs)
        typed.submit(respond, inputs, outputs)
        for b in follow:  # a follow-up question is asked right away
            b.click(lambda q: q, b, typed).then(respond, inputs, outputs)
        for c in (f_dd, bill_s, used_s, child):
            c.change(calculator_view, [f_dd, bill_s, used_s, child], [calc_visual, calc_card])
        demo.load(calculator_view, [f_dd, bill_s, used_s, child], [calc_visual, calc_card])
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
        server_name=settings.host, server_port=settings.port, share=share, prevent_thread_lock=True, css=CSS
    )
    url = public_url or share_url or local_url
    print(f"\nDemo URL: {url}")
    if public_url or share_url:
        make_qr(url, ROOT / "demo_qr.png")
    else:
        print("Local only. Use --share (or a tunnel + --public-url) to reach it from phones.")
    demo.block_thread()
