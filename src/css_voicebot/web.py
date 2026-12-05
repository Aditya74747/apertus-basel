"""Embeddable web assistant: a help launcher for a customer portal (e.g. myCSS) that opens the voicebot.

How it fits into a portal: the portal adds ONE script tag,

    <script src="https://<bot-host>/widget.js" defer></script>

which puts an "assistance" launcher at the bottom right. Its help menu lists the existing contact
channels plus the voice assistant; the assistant opens as a panel (an iframe of /assistant), or full
screen on phones. The bot is a *redirect bot*: it explains general rules with sources, and sends
anything personal (own bills, insurance numbers) to the logged-in portal or a human advisor.

Run:  uv run css-voicebot web      ->  http://localhost:7860/  (demo portal page with the widget)

Endpoints
    GET  /                 demo portal page (a neutral mockup, not the real myCSS)
    GET  /assistant        the assistant panel (what the widget's iframe loads)
    GET  /widget.js        the embed script
    GET  /api/config       what the UI needs to know (ASR mode, hand-over links)
    POST /api/chat         {"session", "text"} -> NDJSON stream: meta, delta*, done
    POST /api/transcribe   multipart "audio" (+ "lang" hint) -> {"text", "language"}  (the user edits it before sending)
    POST /api/speak        {"text", "lang", "pal"} -> {"audio": base64 mp3, "ends": [seconds]}
                           ElevenLabs voice (Claris female, Claus male) plus sentence end times
    POST /api/reset        {"session"}

Privacy: conversations are kept in memory per browser tab (random session id), expire after
SESSION_TTL seconds, and are never written to disk. Uploaded audio is deleted right after transcription.
"""

from __future__ import annotations

import json
import os
import secrets
import tempfile
import threading
import time
from pathlib import Path

from pydantic import BaseModel, Field  # installed with openai

try:  # module level: with postponed annotations FastAPI resolves these by name in this module
    from fastapi import Request, UploadFile
except ImportError:  # the web extra is optional; create_app() raises a clear error then
    Request = UploadFile = None

from .config import settings

STATIC = Path(__file__).parent / "web"
SESSION_TTL = 30 * 60
MAX_SESSIONS = 500
MAX_TEXT = 1000          # characters per question
MAX_AUDIO = 15 * 2**20   # bytes per recording

# Where the redirect bot sends people. Configurable, because the portal decides its own URLs.
LINKS = {
    "portal": os.getenv("PORTAL_URL", "https://www.css.ch/de/privatkunden/schnell-erledigt/mycss-kundenportal.html"),
    "contact": os.getenv("CONTACT_URL", "https://www.css.ch/de/privatkunden/schnell-erledigt/hilfe-erhalten.html"),
    "priminfo": "https://www.priminfo.admin.ch/",
}

_sessions: dict[str, tuple[object, float]] = {}


# Request bodies (module level: FastAPI resolves the annotations by name).
class ChatIn(BaseModel):
    session: str = Field(min_length=8, max_length=64)
    text: str = Field(min_length=1, max_length=MAX_TEXT)
    # Optional, from the first-run card: whose insurance the question is about.
    person: str | None = Field(default=None, pattern="^(adult|child)$")
    lang: str | None = Field(default=None, pattern="^(de|fr|it|en)$")  # language picked in the chat window
    pal: str | None = Field(default=None, pattern="^(claris|claus)$")  # the penguin shown on the sketchnote
    kids: bool = False  # kid mode: simpler, playful wording (same rules)


class SummaryIn(BaseModel):
    session: str = Field(min_length=8, max_length=64)
    lang: str | None = Field(default=None, pattern="^(de|fr|it|en)$")
    pal: str | None = Field(default=None, pattern="^(claris|claus)$")


class ResetIn(BaseModel):
    session: str = Field(min_length=8, max_length=64)


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=2500)
    lang: str = Field(default="de", pattern="^(de|fr|it|en)$")
    pal: str = Field(default="claris", pattern="^(claris|claus)$")  # Claris female, Claus male
    kids: bool = False  # kid mode: a brighter, livelier delivery

_lock = threading.Lock()


ASR_LANGS = {"de": "de", "deu": "de", "ger": "de", "gsw": "de", "fr": "fr", "fra": "fr", "fre": "fr",
             "it": "it", "ita": "it", "en": "en", "eng": "en"}


def _asr_lang(code: str | None) -> str | None:
    """de/fr/it/en from the speech recogniser's code (Whisper: 'de', ElevenLabs: 'deu'); None otherwise."""
    return ASR_LANGS.get((code or "").lower().split("-")[0].split("_")[0])


def _transcript(conv):
    from .summary import Transcript

    if not hasattr(conv, "transcript"):
        conv.transcript = Transcript()
    return conv.transcript


def _conversation(session: str):
    """The Conversation of one browser tab (created on first use, dropped after SESSION_TTL)."""
    from .conversation import Conversation

    now = time.time()
    with _lock:
        for key in [k for k, (_, t) in _sessions.items() if now - t > SESSION_TTL]:
            del _sessions[key]
        if session not in _sessions and len(_sessions) >= MAX_SESSIONS:
            oldest = min(_sessions, key=lambda k: _sessions[k][1])
            del _sessions[oldest]
        conv = _sessions.get(session, (None, 0))[0] or Conversation()
        _sessions[session] = (conv, now)
        return conv


def _calc_json(calc) -> dict | None:
    if calc is None:
        return None
    return {
        "bill": calc.bill, "franchise": calc.franchise, "franchise_used_before": calc.franchise_used_before,
        "franchise_part": calc.franchise_part, "selbstbehalt_part": calc.selbstbehalt_part,
        "patient_total": calc.patient_total, "insurer_total": calc.insurer_total, "cap": calc.cap,
        "steps": calc.steps(),
    }


def _slots_json(conv) -> dict:
    s = conv.slots
    used = s.franchise_used_before
    return {"bill": s.bill, "franchise": s.franchise, "person": s.person,
            "franchise_used_before": "exhausted" if used == float("inf") else used, "pending": conv.pending}


# Buttons under an answer: the "redirect" part of the bot.
OFFLINE = {
    "calculate": {"de": "Demo-Modus ohne Sprachmodell. So teilt sich die Rechnung auf:",
                  "fr": "Mode démo sans modèle de langue. Voici la répartition de la facture :",
                  "it": "Modalità demo senza modello linguistico. Ecco come si divide la fattura:",
                  "en": "Demo mode without a language model. This is how the bill splits:"},
    "explain": {"de": "Demo-Modus ohne Sprachmodell. Diese offiziellen Quellen beantworten Ihre Frage:",
                "fr": "Mode démo sans modèle de langue. Ces sources officielles répondent à votre question :",
                "it": "Modalità demo senza modello linguistico. Queste fonti ufficiali rispondono alla sua domanda:",
                "en": "Demo mode without a language model. These official sources answer your question:"},
    "clarify": {"de": "Damit ich rechnen kann, brauche ich noch eine Angabe.",
                "fr": "Pour calculer, il me manque encore une information.",
                "it": "Per poter calcolare mi manca ancora un dato.",
                "en": "To calculate this, I need one more detail."},
}


def _display_text(a, turn_ask: str | None) -> str:
    """Without an LLM key the pipeline returns a debug text; the web UI shows a short, honest version
    (the calculation and sources are rendered as their own blocks)."""
    if a.used_llm or a.intent not in OFFLINE:
        return a.text
    lead = OFFLINE[a.intent].get(a.lang, OFFLINE[a.intent]["de"])
    return f"{lead}\n\n**{turn_ask}**" if a.intent == "clarify" and turn_ask else lead


ACTION_LABELS = {
    "portal": {"de": "In myCSS ansehen", "fr": "Ouvrir myCSS", "it": "Apri myCSS", "en": "Open myCSS"},
    "contact": {"de": "Kundencenter kontaktieren", "fr": "Contacter le service clientèle",
                "it": "Contattare il servizio clienti", "en": "Contact customer service"},
    "priminfo": {"de": "Prämienrechner des BAG", "fr": "Calculateur de primes (OFSP)",
                 "it": "Calcolatore dei premi (UFSP)", "en": "Premium calculator (FOPH)"},
    "advice": {"de": "Persönliche Beratung", "fr": "Conseil personnel", "it": "Consulenza personale",
               "en": "Personal advice"},
}


def _actions(intent: str, lang: str) -> list[dict]:
    def btn(key: str, link: str) -> dict:
        return {"label": ACTION_LABELS[key].get(lang, ACTION_LABELS[key]["de"]), "url": LINKS[link]}

    if intent == "refer_personal_data":
        return [btn("portal", "portal"), btn("contact", "contact")]
    if intent == "guardrail_recommendation":
        return [btn("priminfo", "priminfo"), btn("advice", "contact")]
    return []


def create_app():
    from fastapi import FastAPI, File, Form, HTTPException, UploadFile
    from fastapi.responses import FileResponse, JSONResponse, StreamingResponse

    from fastapi.middleware.gzip import GZipMiddleware

    app = FastAPI(title="CSS voicebot web assistant", docs_url=None, redoc_url=None)
    app.add_middleware(GZipMiddleware, minimum_size=1000)  # penguin3d.js: 535 kB -> ~140 kB

    @app.get("/")
    def entry():
        return FileResponse(STATIC / "entry.html")

    # Local presentation only: a screenshot of the real portal as backdrop (the real pages forbid foreign
    # scripts and frames via CSP). The image lives in the git-ignored local/ folder and is served to this
    # computer only, never through a share link or tunnel.
    LOCAL = Path(__file__).resolve().parents[2] / "local"

    def _is_local(request) -> bool:
        host = request.client.host if request.client else ""
        return host in ("127.0.0.1", "::1", "localhost") and not request.headers.get("x-forwarded-for")

    def _local_only(request):
        if not _is_local(request):
            raise HTTPException(404)

    @app.get("/backdrop")
    def backdrop(request: Request):
        _local_only(request)
        return FileResponse(STATIC / "backdrop.html")

    @app.get("/local/backdrop.png")
    def backdrop_image(request: Request):
        _local_only(request)
        path = LOCAL / "backdrop.png"
        if not path.is_file():
            raise HTTPException(404, "Put a screenshot at local/backdrop.png")
        return FileResponse(path)

    @app.get("/bookmarklet")
    def bookmarklet():
        return FileResponse(STATIC / "bookmarklet.html")

    @app.get("/portal")
    def portal():
        return FileResponse(STATIC / "portal.html")

    @app.get("/assistant")
    def assistant():
        return FileResponse(STATIC / "assistant.html")

    @app.get("/favicon.ico")
    def favicon():
        from fastapi import Response

        return Response(status_code=204)

    @app.get("/widget.js")
    def widget():
        return FileResponse(STATIC / "widget.js", media_type="text/javascript")

    @app.get("/static/{name}")
    def static(name: str):
        path = (STATIC / name).resolve()
        if path.parent != STATIC.resolve() or not path.is_file():
            raise HTTPException(404)
        # The widget runs on the portal's origin and imports the 3D mascot from here.
        return FileResponse(path, headers={"Access-Control-Allow-Origin": "*"})

    @app.get("/api/config")
    def config():
        return {
            "asr_backend": settings.asr_backend,
            "external_asr": settings.asr_backend == "elevenlabs",
            "llm": settings.llm_name if settings.llm_configured else None,
            "links": LINKS,
            "session": secrets.token_urlsafe(16),
        }

    @app.post("/api/chat")
    def chat(body: ChatIn, request: Request):
        from .conversation import respond_stream
        from .infographic import logo_uri

        # The partner logo is only drawn for the local demo on this computer, never through a share link.
        logo = logo_uri(LOCAL) if _is_local(request) else None

        conv = _conversation(body.session)
        conv.kids = body.kids
        if body.person and not conv.history:  # first turn only; later text can change it
            conv.slots.person = body.person
            conv.slots.person_known = True

        def events():
            sent_meta = False
            last = a = None
            try:
                for a in respond_stream(conv, body.text, ui_lang=body.lang):
                    if not sent_meta:
                        sent_meta = True
                        yield json.dumps({
                            "type": "meta", "intent": a.intent, "lang": a.lang, "lang2": a.lang2,
                            "sources": a.sources, "calc": _calc_json(a.calculation),
                            "actions": _actions(a.intent, a.lang), "llm": a.used_llm,
                            "text": _display_text(a, conv.last_ask),
                            "suggestions": list(getattr(a, "suggestions", None) or []),
                        }, ensure_ascii=False) + "\n"
                    elif a.used_llm:
                        yield json.dumps({"type": "delta", "text": a.text[len(last):]}, ensure_ascii=False) + "\n"
                    last = a.text
                # Slots after the turn: what the bot now remembers (shown so the user can correct it).
                final = _display_text(a, conv.last_ask) if a is not None else ""
                yield json.dumps({"type": "done", "text": final, "slots": _slots_json(conv),
                                  "outro": getattr(a, "outro", None) if a is not None else None},
                                 ensure_ascii=False) + "\n"
                # Kept for the one summary picture at the end (see /api/summary); nothing personal is kept.
                if a is not None and a.retain_in_summary:
                    _transcript(conv).add(body.text, final, a.intent, a.lang, a.calculation)
            except Exception as e:  # endpoint down, timeout ...: say so instead of a broken stream
                yield json.dumps({"type": "error", "message": f"{type(e).__name__}: {e}"[:300]}) + "\n"

        return StreamingResponse(events(), media_type="application/x-ndjson")

    @app.post("/api/summary")
    def summary(body: SummaryIn, request: Request):
        """One picture for the whole conversation, when the user finishes (Apertus condenses it)."""
        from .infographic import logo_uri, to_svg
        from .pipeline import _output_allowed
        from .summary import report, summarize

        conv = _conversation(body.session)
        chat_fn = None
        if settings.llm_configured:
            from . import llm

            chat_fn = lambda m: llm.chat(m, temperature=0.2, max_tokens=500, model=settings.visual_model)
        lang = body.lang or getattr(conv, "lang", None) or "de"
        validate = (lambda raw: _output_allowed(raw, [])) if chat_fn is not None else None
        v = summarize(_transcript(conv), lang, chat_fn, validate=validate)
        if v is None:
            return JSONResponse({"error": "nothing to summarise yet"}, status_code=404)
        logo = logo_uri(LOCAL) if _is_local(request) else None
        return {"svg": to_svg(v, lang=lang, pal=body.pal, logo=logo), "questions": len(_transcript(conv).turns),
                "report": report(_transcript(conv), lang)}

    @app.post("/api/reset")
    def reset(body: ResetIn):
        with _lock:
            _sessions.pop(body.session, None)
        return {"ok": True}

    @app.post("/api/transcribe")
    async def transcribe(audio: UploadFile = File(...), lang: str | None = Form(None)):
        data = bytearray()
        while True:
            chunk = await audio.read(min(64 * 1024, MAX_AUDIO + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > MAX_AUDIO:
                raise HTTPException(413, "Recording missing or too long.")
        if not data:
            raise HTTPException(413, "Recording missing or too long.")
        suffix = Path(audio.filename or "rec.webm").suffix or ".webm"
        fd, tmp = tempfile.mkstemp(suffix=suffix)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            from .asr import transcribe as run_asr

            from starlette.concurrency import run_in_threadpool

            try:
                # In a worker thread: Whisper can take seconds (or minutes on first use, when the model is
                # downloaded). Called directly it blocked the whole server, so every page stayed blank.
                # Recognise the language first: forcing the picked language made a German question in
                # English mode come out as English gibberish. Only if detection is unsure or finds a language
                # we don't serve is the picked language (de/fr/it/en) used as the hint.
                hint = lang if lang in ("de", "fr", "it", "en") else None
                t = await run_in_threadpool(run_asr, tmp, None)
                found = _asr_lang(t.language)
                if hint and (not t.text.strip() or found is None or (t.language_probability or 0) < 0.5):
                    t = await run_in_threadpool(run_asr, tmp, hint)
                    found = _asr_lang(t.language) or hint
            except Exception as e:
                return JSONResponse({"error": f"Spracherkennung nicht verfügbar: {e}"[:300]}, status_code=503)
            from .asr import tidy

            return {"text": tidy(t.text), "language": found or t.language}
        finally:
            os.unlink(tmp)  # never keep recordings

    @app.get("/api/whatif")
    def whatif(cost: float = 0, franchise: float = 300, person: str = "adult"):
        """What-if year slider: the split of a year's medical costs, computed by calculator.py (no LLM, nothing
        stored). Costs only: premiums are not part of it, so it never says which franchise is better."""
        from .calculator import split_bill

        person = "child" if person == "child" else "adult"
        allowed = (0, 100, 200, 300, 400, 500, 600) if person == "child" else (300, 500, 1000, 1500, 2000, 2500)
        if franchise not in allowed or not 0 <= cost <= 100000:
            return JSONResponse({"error": "invalid"}, status_code=400)
        c = split_bill(cost, franchise, person=person)
        return {"cost": cost, "franchise": franchise, "person": person, "patient_total": c.patient_total,
                "insurer_total": c.insurer_total, "franchise_part": c.franchise_part,
                "selbstbehalt_part": c.selbstbehalt_part, "cap": c.cap}

    @app.post("/api/speak")
    async def speak(body: SpeakIn):
        from starlette.concurrency import run_in_threadpool

        from .tts import synthesize_timed

        try:
            audio, ends = await run_in_threadpool(synthesize_timed, body.text, body.lang, body.pal, body.kids)
        except Exception as e:
            return JSONResponse({"error": f"Vorlesen nicht verfügbar: {e}"[:300]}, status_code=503)
        import base64

        return {"audio": base64.b64encode(audio).decode("ascii"), "ends": ends}

    return app


def launch(host: str | None = None, port: int | None = None) -> None:
    try:
        import uvicorn
    except ImportError as e:
        raise RuntimeError("The web assistant needs the 'ui' extra: uv sync --extra ui --extra voice") from e
    from .pipeline import index

    index()  # load the corpus before the first visitor
    host, port = host or settings.host, port or settings.port
    print(f"Demo portal with the assistant: http://localhost:{port}/   (assistant alone: /assistant)")
    uvicorn.run(create_app(), host=host, port=port, log_level="warning")
