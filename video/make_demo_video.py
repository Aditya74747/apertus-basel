"""Make the ~2-minute 1080p demo video for CS twins (Claris & Claus).

The storyboard:
  1. "CSS" in white on the CSS blue (= the penguins' colour)
  2. the SS light up and hop like twins; one S jumps away and "twin" bounces in: "CS twin"
  3. the penguins: "Hey, I'm Claris" / "Hey, I'm Claus"
  4. "We are CS twins. We are here to help you and make sure you feel great.
     Ask us anything about your health insurance."
  4b. "We understand your dialect": a real Basel German question with its live transcript
  5. product demo, chat, in a phone frame: the persona Max (24, studies in Basel, works on the side,
     a bit stressed) asks about his own bill
  6. product demo, call (voice mode), in a phone frame
  7. the end: Max's own cost picture from the chat in the phone, next to his bill as one card
  8. outro

Steps 5-7 are the REAL app, recorded in headless Microsoft Edge (Playwright + the Chrome DevTools
screencast). The mic is fed with a synthetic ElevenLabs recording, so the whole stack runs for real:
speech-to-text, guardrails, calculator, retrieval, Apertus, spoken answer, summary picture.
Model waits are shortened in the edit; nothing in the answers is staged.

Run (from the repo root, with the app running in another terminal):

    uv run css-voicebot web --port 7871
    uv run --with playwright python video/make_demo_video.py --base http://localhost:7871

    # re-edit without recording again:
    uv run --with playwright python video/make_demo_video.py --skip-capture

Needs: ffmpeg on PATH, Microsoft Edge (or pass --channel chrome), .env with LLM_API_KEY and
ELEVENLABS_API_KEY (the voice-over and the spoken answers use the team's ElevenLabs voices).
Output: video/out/CStwins_demo_1080p.mp4 (git-ignored), intermediate files in video/build/.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "video" / "build"
OUT = ROOT / "video" / "out"
sys.path.insert(0, str(ROOT / "src"))

W, H, FPS = 1920, 1080, 30
# Colours of css.ch (read from the live page's computed styles): navy #00327D is the brand colour,
# #00A4E0 the cyan of the header, #0078BB the link blue, #4D70A4 the secondary blue, #F2F2ED the sand.
BG = (0, 165, 223)           # CSS blue = Claris & Claus (penguin3d.js BLUE 0x00a5df): the background
NAVY = (0, 50, 125)          # CSS navy: highlights
BLUE = NAVY                  # backdrop the penguins are recorded on (must differ from their body colour)
BLUE_DARK = (0, 26, 70)
WHITE = (255, 255, 255)
ACCENT = NAVY
SOFT = (232, 246, 253)       # secondary text on the blue
LINK = (0, 120, 187)
MID = (77, 112, 164)
SAND = (242, 242, 237)

# The call-demo question: Swiss German, synthetic voice (ElevenLabs), from data/.
CALL_AUDIO = ROOT / "data" / "elevenlabs synthetic data" / "ElevenLabs_audio_elevenlabs-v4_Mini Franchise _2026-12-05T08_14_05.mp3"
# The persona: Max, 24, studies in Basel and works on the side; his own numbers and his own mood.
PERSONA = "Max"
CHAT_Q1 = ("Hoi, ich bin Max, 24, ich studiere in Basel und arbeite nebenbei. Franchise 1500, dieses Jahr schon "
           "1200 Franken bezahlt. Jetzt kam eine Rechnung über 900 Franken und ich bin etwas gestresst. Was zahle ich noch?")
CHAT_CASE = {"bill": 900.0, "franchise": 1500.0, "paid": 1200.0}   # the numbers in CHAT_Q1
# Max says his question while it is typed (ElevenLabs premade voice "Josh"; override with VIDEO_MAX_VOICE).
MAX_VOICE = os.getenv("VIDEO_MAX_VOICE", "TxGEqnHWrfWFTfGW9XjX")
# The dialect card: a real recording from the organisers' test set (speaker consent on file, data/*.txt).
DIALECT_AUDIO = ROOT / "data" / "01_basel_frage01.mp3"
DIALECTS = ["Basel German", "Bern German", "Valais German", "Central Swiss German", "French", "Italian", "English"]
CHAT_Q2 = "Welche Franchise empfehlen Sie mir?"
VO_LINES = [  # (key, penguin, text): English voice-over for the title cards
    ("hey_claris", "claris", "Hey, I'm Claris!"),
    ("hey_claus", "claus", "Hey, I'm Claus!"),
    ("we_are", "claris", "We are the CS twins."),
    ("help", "claus", "We are here to help you, and make sure you feel great."),
    ("ask", "claris", "Ask us anything about your health insurance."),
]


# --------------------------------------------------------------------------------------------- fonts

FONT_DIR = Path("C:/Windows/Fonts")


def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    names = {"black": ["seguibl.ttf", "arialbd.ttf"], "bold": ["segoeuib.ttf", "arialbd.ttf"],
             "semi": ["seguisb.ttf", "arialbd.ttf"], "regular": ["segoeui.ttf", "arial.ttf"],
             "light": ["segoeuil.ttf", "arial.ttf"]}[weight]
    for n in names:
        for d in (FONT_DIR, Path("/usr/share/fonts/truetype/dejavu"), Path("/Library/Fonts")):
            if (d / n).exists():
                return ImageFont.truetype(str(d / n), size)
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf" if weight in ("black", "bold") else "DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default()


# ------------------------------------------------------------------------------------------ capture

INIT_JS = r"""
(() => {
  const log = (o) => { try { window.__vlog(JSON.stringify(o)); } catch (e) {} };
  // Every played audio clip (penguin voice) is reported with its bytes and play/pause times, so the
  // edit can put the real spoken answers on the soundtrack at the right moment.
  const _play = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function () {
    const el = this;
    if (!el.__vid) {
      el.__vid = Math.random().toString(36).slice(2);
      el.addEventListener("pause", () => log({ ev: "pause", id: el.__vid, t: Date.now() / 1000, cur: el.currentTime }));
      fetch(el.src).then(r => r.arrayBuffer()).then(b => {
        const u = new Uint8Array(b); let s = "";
        for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000));
        log({ ev: "data", id: el.__vid, b64: btoa(s) });
      }).catch(() => {});
    }
    log({ ev: "play", id: el.__vid, t: Date.now() / 1000, cur: el.currentTime });
    return _play.apply(this, arguments);
  };
  // When the (fake) microphone opens, the question recording starts playing into it.
  if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
    const _gum = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    navigator.mediaDevices.getUserMedia = async (c) => { const s = await _gum(c); log({ ev: "mic", t: Date.now() / 1000 }); return s; };
  }
})();
"""

MIC_LEAD = 1.5   # silence before the question in the fake-mic file (the app learns the room noise)


def ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        sys.exit("ffmpeg not found on PATH")
    return exe


def audio_seconds(path: Path) -> float:
    probe = shutil.which("ffprobe") or ffmpeg().replace("ffmpeg", "ffprobe")
    out = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def make_mic_wav() -> Path:
    """Question audio as 48 kHz mono WAV with silence before and a long pause after (ends the turn)."""
    wav = BUILD / "mic_question.wav"
    subprocess.run([ffmpeg(), "-y", "-loglevel", "error", "-i", str(CALL_AUDIO),
                    "-af", f"adelay={int(MIC_LEAD * 1000)},apad=pad_dur=14", "-ac", "1", "-ar", "48000",
                    "-sample_fmt", "s16", str(wav)], check=True)
    return wav


def make_voiceover() -> None:
    from css_voicebot.tts import synthesize

    for key, pal, text in VO_LINES:
        path = BUILD / "vo" / f"{key}.mp3"
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(synthesize(text, "en", pal))
        print("  voice-over:", key)


def elevenlabs_tts(text: str, voice: str, path: Path) -> None:
    import httpx

    from css_voicebot.config import settings

    r = httpx.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
                   headers={"xi-api-key": settings.elevenlabs_api_key, "accept": "audio/mpeg"},
                   json={"text": text, "model_id": "eleven_multilingual_v2",
                         "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.25,
                                            "use_speaker_boost": True, "speed": 1.12}}, timeout=90)
    r.raise_for_status()
    path.write_bytes(r.content)


def make_max_voice() -> Path:
    path = BUILD / "vo" / "max_q.mp3"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        elevenlabs_tts(CHAT_Q1, MAX_VOICE, path)
        print("  voice-over: max_q")
    return path


def make_dialect() -> dict:
    """Excerpt of a real Basel German question, cut at the end of a sentence, with Scribe's word timings."""
    meta = BUILD / "dialect.json"
    if meta.exists():
        return json.loads(meta.read_text(encoding="utf-8"))
    import httpx

    from css_voicebot.config import settings

    with open(DIALECT_AUDIO, "rb") as f:
        r = httpx.post("https://api.elevenlabs.io/v1/speech-to-text", headers={"xi-api-key": settings.elevenlabs_api_key},
                       data={"model_id": settings.elevenlabs_stt_model, "tag_audio_events": "false"},
                       files={"file": (DIALECT_AUDIO.name, f)}, timeout=120)
    r.raise_for_status()
    words = [w for w in r.json().get("words", []) if w.get("type") == "word"]
    ends = [w["end"] for w in words if w["end"] <= 9.5 and w["text"].rstrip()[-1:] in ".?!,"]
    cut = (max(ends) if ends else 8.0) + 0.35
    words = [{"text": w["text"], "start": w["start"], "end": w["end"]} for w in words if w["start"] < cut]
    clip = BUILD / "dialect.mp3"
    subprocess.run([ffmpeg(), "-y", "-loglevel", "error", "-i", str(DIALECT_AUDIO), "-t", f"{cut:.2f}",
                    "-af", f"afade=t=out:st={max(0, cut - 0.3):.2f}:d=0.3", str(clip)], check=True)
    pcm = subprocess.run([ffmpeg(), "-loglevel", "error", "-i", str(clip), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
    hop = 16000 // FPS
    env = [float(np.sqrt(np.mean(x[i:i + hop] ** 2))) for i in range(0, len(x), hop)]
    peak = max(env) or 1.0
    data = {"cut": cut, "words": words, "env": [e / peak for e in env]}
    meta.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print("  dialect excerpt:", f"{cut:.1f}s,", " ".join(w["text"] for w in words))
    return data


async def capture(base: str, channel: str) -> None:
    from playwright.async_api import async_playwright

    frames_dir = BUILD / "frames"
    shutil.rmtree(frames_dir, ignore_errors=True)
    frames_dir.mkdir(parents=True)
    (BUILD / "audio").mkdir(exist_ok=True)
    mic = make_mic_wav()

    frames: list[tuple[float, str]] = []
    marks: dict[str, float] = {}
    events: list[dict] = []
    answers: list[str] = []   # the chat answers as shown, saved for checking

    def mark(name: str) -> None:
        marks[name] = time.time()
        print(f"  [{name}]")

    args = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
            f"--use-file-for-fake-audio-capture={mic}", "--autoplay-policy=no-user-gesture-required",
            "--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--hide-scrollbars"]
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel=channel, headless=True, args=args)
        ctx = await browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                        locale="de-CH", permissions=["microphone"], has_touch=False)

        page = await ctx.new_page()

        def on_log(raw: str) -> None:
            ev = json.loads(raw)
            if ev["ev"] == "data":
                (BUILD / "audio" / f"{ev['id']}.mp3").write_bytes(base64.b64decode(ev["b64"]))
            else:
                events.append(ev)

        await page.expose_function("__vlog", on_log)
        await page.add_init_script(INIT_JS)
        cdp = await ctx.new_cdp_session(page)

        def on_frame(params: dict) -> None:
            n = len(frames)
            path = frames_dir / f"{n:05d}.jpg"
            path.write_bytes(base64.b64decode(params["data"]))
            frames.append((params["metadata"]["timestamp"], path.name))
            asyncio.ensure_future(cdp.send("Page.screencastFrameAck", {"sessionId": params["sessionId"]}))

        cdp.on("Page.screencastFrame", on_frame)
        await page.goto(f"{base}/assistant?pause=1.5", wait_until="networkidle")
        await page.wait_for_timeout(1500)
        await cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 88, "maxWidth": 780, "maxHeight": 1688})

        async def idle(timeout: float = 240) -> None:
            await page.wait_for_function("() => !busy", timeout=timeout * 1000, polling=200)

        async def glide_to_answer_top(ms: int) -> None:
            """Scroll the chat smoothly (eased) until the last answer starts at the top: no jumps."""
            await page.evaluate("""async (ms) => {
                const b = [...document.querySelectorAll('#log .bot')].pop();
                log.style.scrollBehavior = 'auto';
                const start = log.scrollTop;
                const target = start + b.getBoundingClientRect().top - log.getBoundingClientRect().top - 8;
                const t0 = performance.now();
                await new Promise(done => { const step = now => {
                    const u = Math.min(1, (now - t0) / ms), e = u < .5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2;
                    log.scrollTop = start + (target - start) * e;
                    if (u < 1) requestAnimationFrame(step); else done(); }; requestAnimationFrame(step); });
            }""", ms)

        def last_answer() -> str:
            return "() => [...document.querySelectorAll('#log .bot')].pop().innerText"

        async def bot_text_shown() -> None:
            await page.wait_for_function("() => !document.querySelector('#log .typing')", timeout=240000, polling=100)

        # ---- intro card: name, Claris, German
        mark("intro")
        await page.wait_for_timeout(2200)
        await page.click("#nick")
        await page.keyboard.type(PERSONA, delay=140)
        await page.wait_for_timeout(500)
        await page.click("input[name=pal][value=claris] + span")
        await page.wait_for_timeout(500)
        await page.click("#langs button[data-l=de]")
        await page.wait_for_timeout(900)
        await page.click("#go")
        mark("chat")
        await page.wait_for_timeout(3500)

        # ---- chat question 1: a bill calculation
        await page.click("#q")
        mark("type1")
        speak = audio_seconds(BUILD / "vo" / "max_q.mp3")       # type at the pace Max speaks
        await page.keyboard.type(CHAT_Q1, delay=max(12, int((speak * 1000 - 300) / len(CHAT_Q1)) - 8))
        await page.wait_for_timeout(500)
        await page.keyboard.press("Enter")
        mark("ask1")
        await page.wait_for_timeout(1200)
        mark("wait1")
        await bot_text_shown()
        mark("ans1")
        await idle()
        answers.append(await page.evaluate(last_answer()))
        # The answer arrives at the bottom with the coin picture; let the coins land, then glide up to the
        # start of the text while Claris reads it.
        await page.wait_for_timeout(3200)
        await glide_to_answer_top(2200)
        await page.wait_for_timeout(9000)
        mark("q2")

        # ---- chat question 2: a request for a recommendation (the bot stays neutral)
        await page.click("#q")
        await page.keyboard.type(CHAT_Q2, delay=45)
        await page.wait_for_timeout(400)
        await page.keyboard.press("Enter")
        mark("ask2")
        await page.wait_for_timeout(1200)
        mark("wait2")
        await bot_text_shown()
        mark("ans2")
        await idle()
        await page.wait_for_timeout(600)
        answers.append(await page.evaluate(last_answer()))
        await page.wait_for_timeout(800)
        await glide_to_answer_top(1600)
        await page.wait_for_timeout(8000)
        mark("chat_end")

        # ---- call: voice mode with Claus, question spoken into the (fake) microphone
        await page.click("#more")
        await page.wait_for_timeout(700)
        await page.click("#voiceItem")
        mark("picker")
        await page.wait_for_timeout(3200)
        await page.click(".pal[data-pal=claus]")
        mark("call")
        await page.wait_for_timeout(1500)
        await page.wait_for_function("() => !speakingNow()", timeout=20000, polling=200)
        await page.wait_for_timeout(700)
        await page.click("#vmic")
        mark("mic")
        # Recording ends by itself after the pause; then transcription and the question go out.
        await page.wait_for_function("() => busy", timeout=60000, polling=100)
        await page.evaluate("() => { handsFree = false; }")   # one turn only: don't listen again
        mark("asked_call")
        await page.wait_for_function("() => !busy", timeout=240000, polling=200)
        mark("ans_call")
        answers.append(await page.evaluate("""() => { const c = document.getElementById('caption').cloneNode(true);
            const y = c.querySelector('.you'); if (y) y.remove(); return c.innerText; }"""))
        try:   # the spoken answer is fetched first, then plays; wait for it to start and to finish
            await page.wait_for_function("() => speakingNow()", timeout=45000, polling=100)
        except Exception:
            print("  (the call answer was not read aloud)")
        await page.wait_for_function("() => !speakingNow()", timeout=120000, polling=200)
        await page.wait_for_timeout(800)
        mark("call_end")

        # ---- end the call: the summary picture of the conversation
        await page.click("#endVoice")
        mark("summary")
        await page.wait_for_selector("#sumBoard svg", timeout=240000)
        mark("sum_shown")
        await page.wait_for_timeout(3500)
        for _ in range(20):
            await page.evaluate("() => { document.getElementById('sum').scrollTop += 18; }")
            await page.wait_for_timeout(110)
        await page.wait_for_timeout(2500)
        mark("end")
        await cdp.send("Page.stopScreencast")
        await page.wait_for_timeout(300)

        # The summary picture itself, large, for the closing scene.
        await page.evaluate("() => { document.getElementById('sum').scrollTop = 0; }")
        await page.locator("#sumBoard").screenshot(path=str(BUILD / "summary.png"))
        await browser.close()

    (BUILD / "capture.json").write_text(json.dumps({"frames": frames, "marks": marks, "events": events, "answers": answers}, indent=1))
    print(f"  {len(frames)} frames, {len(events)} audio events")


def title_timeline() -> dict:
    """Times of the penguin and tagline cards, from the lengths of the voice-over clips."""
    vlen = {k: audio_seconds(BUILD / "vo" / f"{k}.mp3") for k, _, _ in VO_LINES}
    claris = 0.5
    claus = claris + vlen["hey_claris"] + 0.8
    pen = claus + vlen["hey_claus"] + 1.6
    cues, c = [], 0.5
    for k in ("we_are", "help", "ask"):
        cues.append(c)
        c += vlen[k] + 0.35
    return {"vlen": vlen, "claris": claris, "claus": claus, "pen": pen, "cues": cues, "tag": c + 1.0}


# The penguins are recorded live (the app's own 3D penguins) on exactly the title-card blue, as a
# lossless PNG screencast, so they sit on the cards without any cut-out edges.
PEN_VIEW = (1920, 640)
PEN_DIVS = {"claris": 640, "claus": 1280}   # x centres, 600 px boxes


async def capture_penguins(base: str, channel: str) -> None:
    from playwright.async_api import async_playwright

    tl = title_timeline()
    pdir = BUILD / "pen"
    shutil.rmtree(pdir, ignore_errors=True)
    pdir.mkdir(parents=True)
    rgb = "rgb(%d,%d,%d)" % BLUE
    boxes = "".join(f'<div id="{k}" style="position:absolute;left:{x - 300}px;top:20px;width:600px;height:600px"></div>'
                    for k, x in PEN_DIVS.items())
    html = (f'<html><body style="margin:0;background:{rgb};overflow:hidden">{boxes}<script type="module">'
            'import {mountPenguin} from "/static/penguin3d.js";'
            'window.pens = {claris: mountPenguin(document.getElementById("claris"), {variant:"claris", interactive:false}),'
            ' claus: mountPenguin(document.getElementById("claus"), {variant:"claus", interactive:false})};'
            'window.show = (steps) => steps.forEach(([ms, who, act]) => setTimeout(() => {'
            '  const p = window.pens[who]; if (act === "wave") p.wave(); else p.setMood(act); }, ms));'
            '</script></body></html>')
    v, steps = tl["vlen"], []
    for who, start, key in (("claris", tl["claris"], "hey_claris"), ("claus", tl["claus"], "hey_claus")):
        steps += [(start, who, "wave"), (start + 0.1, who, "talking"), (start + v[key] + 0.2, who, "idle")]
    for (who, key), cue in zip((("claris", "we_are"), ("claus", "help"), ("claris", "ask")), tl["cues"]):
        t = tl["pen"] + cue
        steps += [(t, who, "talking"), (t + v[key] + 0.1, who, "idle")]
    end = tl["pen"] + tl["tag"]
    steps += [(end - 1.6, "claris", "wave"), (end - 1.5, "claus", "wave")]
    steps = [(int(ms * 1000), who, act) for ms, who, act in steps]

    frames: list[tuple[float, str]] = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel=channel, headless=True,
                                          args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--hide-scrollbars"])
        page = await browser.new_page(viewport={"width": PEN_VIEW[0], "height": PEN_VIEW[1]})
        await page.route(base + "/__penguins.html", lambda r: r.fulfill(body=html, content_type="text/html"))
        await page.goto(base + "/__penguins.html")
        await page.wait_for_function("() => window.pens && window.pens.claris && window.pens.claus", timeout=30000)
        await page.wait_for_timeout(1500)
        cdp = await page.context.new_cdp_session(page)

        def on_frame(params: dict) -> None:
            name = f"{len(frames):05d}.png"
            (pdir / name).write_bytes(base64.b64decode(params["data"]))
            frames.append((params["metadata"]["timestamp"], name))
            asyncio.ensure_future(cdp.send("Page.screencastFrameAck", {"sessionId": params["sessionId"]}))

        cdp.on("Page.screencastFrame", on_frame)
        await cdp.send("Page.startScreencast", {"format": "png"})
        await page.wait_for_timeout(600)
        t0 = time.time()
        await page.evaluate("(s) => window.show(s)", steps)
        await page.wait_for_timeout(int(end * 1000) + 500)
        await cdp.send("Page.stopScreencast")
        await browser.close()
    (BUILD / "pen.json").write_text(json.dumps({"t0": t0, "frames": frames}))
    print(f"  penguins: {len(frames)} frames in {end:.1f}s")


# ---------------------------------------------------------------------------------------- drawing
# Everything is drawn on numpy frames (H x W x 3, uint8). The background is a slow "aurora": soft blue
# and cyan lights drifting over deep blue, computed small and scaled up, so every scene feels alive.

def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def clamp01(t: float) -> float:
    return min(1.0, max(0.0, t))


def ease(t: float) -> float:
    return 1 - (1 - clamp01(t)) ** 3


def ease_back(t: float, s: float = 1.7) -> float:
    """Ease out with a little overshoot (pops)."""
    t = clamp01(t) - 1
    return 1 + t * t * ((s + 1) * t + s)


_FLAT = np.full((H, W, 3), BG, np.uint8)


def aurora(t: float, calm: float = 1.0) -> np.ndarray:
    """The background: the exact CSS / penguin blue, flat."""
    return _FLAT.copy()


def blend(base: np.ndarray, rgba: np.ndarray, x: int, y: int, alpha: float = 1.0) -> np.ndarray:
    """Alpha-composite an RGBA array onto the frame at (x, y), clipped to the frame."""
    if alpha <= 0.003:
        return base
    h, w = rgba.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x0 >= x1 or y0 >= y1:
        return base
    src = rgba[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32)
    a = src[..., 3:4] / 255.0 * alpha
    dst = base[y0:y1, x0:x1].astype(np.float32)
    base[y0:y1, x0:x1] = (dst * (1 - a) + src[..., :3] * a).astype(np.uint8)
    return base


def to_rgba(img: Image.Image) -> np.ndarray:
    return np.array(img.convert("RGBA"))


_TEXT: dict = {}


def text_layer(s: str, weight: str, size: int, fill=WHITE) -> Image.Image:
    """RGBA image of a text: advance width x line height (same baseline for every text of a font),
    with room around it for blur and glow. Centring it centres the text on its advance and line."""
    key = (s, weight, size, tuple(fill))
    if key not in _TEXT:
        f = font(weight, size)
        ascent, descent = f.getmetrics()
        pad = 60
        img = Image.new("RGBA", (int(f.getlength(s)) + 2 * pad, ascent + descent + 2 * pad), (0, 0, 0, 0))
        ImageDraw.Draw(img).text((pad, pad + ascent), s, font=f, fill=tuple(fill) + (255,), anchor="ls")
        _TEXT[key] = img
    return _TEXT[key]


def put(base: np.ndarray, layer: Image.Image, cx: float, cy: float, alpha: float = 1.0, blur: float = 0.0,
        scale: float = 1.0, glow: tuple | None = None, rotate: float = 0.0) -> np.ndarray:
    """Paste a layer centred at (cx, cy), with optional blur, scale, rotation and a soft glow behind it."""
    if alpha <= 0.003:
        return base
    im = layer
    if abs(scale - 1) > 0.002:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS)
    if abs(rotate) > 0.2:
        im = im.rotate(rotate, resample=Image.BICUBIC, expand=True)
    if glow:
        g = Image.new("RGBA", im.size, tuple(glow[0]) + (0,))
        g.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(glow[2])).point(lambda v: int(v * glow[1])))
        blend(base, to_rgba(g), int(cx - im.width / 2), int(cy - im.height / 2), alpha)
    if blur > 0.4:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    return blend(base, to_rgba(im), int(cx - im.width / 2), int(cy - im.height / 2), alpha)


def text_w(draw: ImageDraw.ImageDraw, s: str, f: ImageFont.FreeTypeFont) -> float:
    return draw.textlength(s, font=f)


def wrap(draw, s: str, f, width: int) -> list[str]:
    words, lines, cur = s.split(), [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if text_w(draw, t, f) <= width or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w_
    return lines + ([cur] if cur else [])


class Track:
    """A recorded screencast: the frame shown at a given time since its start."""

    def __init__(self, folder: Path, frames: list, t0: float):
        self.folder, self.names = folder, [f[1] for f in frames]
        self.times = np.array([f[0] for f in frames]) - t0
        self._cache: dict[str, Image.Image] = {}

    def name_at(self, t: float) -> str:
        return self.names[max(0, int(np.searchsorted(self.times, t, side="right")) - 1)]

    def at(self, t: float) -> Image.Image:
        name = self.name_at(t)
        if name not in self._cache:
            if len(self._cache) > 6:
                self._cache.clear()
            self._cache[name] = Image.open(self.folder / name).convert("RGB")
        return self._cache[name]


_MATTE: dict = {}


def penguin_cutout(pen: Track, t: float, pal: str) -> Image.Image:
    """One penguin from the recording, cut out of its flat blue backdrop (RGBA)."""
    key = (pen.name_at(t), pal)
    if key not in _MATTE:
        if len(_MATTE) > 12:
            _MATTE.clear()
        x = PEN_DIVS[pal]
        arr = np.asarray(pen.at(t).crop((x - 300, 0, x + 300, PEN_VIEW[1]))).astype(np.float32)
        blue = np.array(BLUE, np.float32)   # the recording backdrop
        a = np.clip((np.abs(arr - blue).sum(-1) - 14) / 70, 0, 1)[..., None]
        rgb = np.clip((arr - (1 - a) * blue) / np.maximum(a, 1e-3), 0, 255)   # remove the blue fringe
        _MATTE[key] = Image.fromarray(np.dstack([rgb, a * 255]).astype(np.uint8), "RGBA")
    return _MATTE[key]


# ------------------------------------------------------------------------------------ title scenes

CS_SIZE = 290


def scene_cs(t: float, base: np.ndarray) -> np.ndarray:
    """'CSS' rises in. The SS turn navy and hop like twins; the second S jumps off with a spin and 'twin'
    bounces in: 'CS twin'."""
    fb, fl = font("black", CS_SIZE), font("light", CS_SIZE)
    w_c, w_s = fb.getlength("C"), fb.getlength("S")
    w_t = [fl.getlength(c) for c in "twin"]
    gap, cy = 64, H / 2 - 20
    shadow = (NAVY, 0.35, 22)
    k_away = ease((t - 4.4) / 0.9)                  # second S leaves
    k_twin = ease((t - 4.7) / 0.9)                  # room for "twin"
    k_out = ease((t - 9.35) / 0.65)
    alpha_all, blur_all, dy_all = 1 - k_out, 14 * k_out, -40 * k_out
    width = w_c + w_s + w_s * (1 - k_away) + (gap + sum(w_t)) * k_twin
    x = W / 2 - width / 2

    def hop(start: float, height: float = 60) -> float:      # one little jump
        u = (t - start) / 0.42
        return -height * math.sin(math.pi * u) if 0 <= u <= 1 else 0.0

    def navy(start: float, end: float) -> float:              # highlight in, then (optionally) out
        return ease((t - start) / 0.35) * (1 - ease((t - end) / 0.4))

    # C
    k = ease((t - 0.25) / 0.95)
    put(base, text_layer("C", "black", CS_SIZE), x + w_c / 2 - (1 - k) * 110, cy + (1 - k) * 130 + dy_all,
        alpha=k * alpha_all, blur=(1 - k) * 22 + blur_all, glow=shadow)
    # first S: highlighted, hops, tilts towards its twin, turns white again when it becomes "CS"
    k = ease((t - 0.43) / 0.95)
    s1x = x + w_c + w_s / 2
    s1y = cy + (1 - k) * 130 + dy_all + hop(2.4) + hop(3.25, 40) + hop(3.8, 30)
    tilt1 = -8 * math.sin(math.pi * clamp01((t - 3.8) / 0.5))
    n1 = navy(2.2, 5.0)
    put(base, text_layer("S", "black", CS_SIZE), s1x, s1y, alpha=k * alpha_all * (1 - n1),
        blur=(1 - k) * 22 + blur_all, glow=shadow, rotate=tilt1)
    put(base, text_layer("S", "black", CS_SIZE, NAVY), s1x, s1y, alpha=k * alpha_all * n1, blur=blur_all,
        glow=((255, 255, 255), 0.45, 24), rotate=tilt1)
    # second S: highlighted, hops, then jumps away up and to the right with a spin
    k = ease((t - 0.61) / 0.95)
    s2x = x + w_c + w_s + w_s / 2 + (1 - k) * 110 + k_away * 520
    s2y = cy + (1 - k) * 130 + dy_all + hop(2.65) + hop(3.45, 40) + hop(3.8, 30) - 300 * math.sin(math.pi * k_away * 0.6)
    tilt2 = 8 * math.sin(math.pi * clamp01((t - 3.8) / 0.5)) - 360 * k_away
    if k_away < 0.98:
        n2 = navy(2.45, 99)
        a2 = k * alpha_all * (1 - k_away)
        put(base, text_layer("S", "black", CS_SIZE), s2x, s2y, alpha=a2 * (1 - n2), blur=(1 - k) * 22 + blur_all,
            glow=shadow, rotate=tilt2, scale=1 - 0.6 * k_away)
        put(base, text_layer("S", "black", CS_SIZE, NAVY), s2x, s2y, alpha=a2 * n2, glow=((255, 255, 255), 0.45, 24),
            rotate=tilt2, scale=1 - 0.6 * k_away)
    # "twin": letters drop in one by one with a bounce, in CSS navy
    tx = x + w_c + w_s + w_s * (1 - k_away) + gap
    for i, (c, w_) in enumerate(zip("twin", w_t)):
        k = ease_back((t - 4.9 - 0.13 * i) / 0.55, 2.2)
        settle = hop(6.4 + 0.12 * i, 22)
        put(base, text_layer(c, "light", CS_SIZE, NAVY), tx + w_ / 2, cy - (1 - k) * 160 + dy_all + settle,
            alpha=clamp01(k * 2) * alpha_all, blur=blur_all, glow=((255, 255, 255), 0.35, 20))
        tx += w_
    return base


def bubble(base: np.ndarray, cx: float, y: float, s: str, k: float) -> None:
    """Speech bubble that pops in (k from 0 to 1, with overshoot)."""
    if k <= 0.01:
        return
    f = font("bold", 56)
    tw_ = f.getlength(s)
    bw, bh = int(tw_ + 90), 116
    img = Image.new("RGBA", (bw + 80, bh + 110), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((40, 30, 40 + bw, 30 + bh), radius=58, fill=(0, 10, 40, 110))
    shadow = img.filter(ImageFilter.GaussianBlur(14))
    img = Image.new("RGBA", img.size, (0, 0, 0, 0))
    img.alpha_composite(shadow, (0, 14))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((40, 30, 40 + bw, 30 + bh), radius=58, fill=(255, 255, 255, 248))
    cx_ = 40 + bw / 2
    d.polygon([(cx_ - 20, 30 + bh - 2), (cx_ + 20, 30 + bh - 2), (cx_, 30 + bh + 30)], fill=(255, 255, 255, 248))
    d.text((cx_, 30 + bh / 2), s, font=f, fill=BLUE_DARK + (255,), anchor="mm")
    put(base, img, cx, y + (1 - min(k, 1)) * 30, alpha=clamp01(k * 2), scale=max(0.05, 0.6 + 0.4 * k))


PEN_Y = 330   # top of the penguin recording on the penguin card
_HALO: dict = {}


def halo(size: int) -> Image.Image:
    """Soft white disc: lifts the blue penguins off the blue background."""
    if size not in _HALO:
        im = Image.new("RGBA", (size + 200, size + 200), (255, 255, 255, 0))
        ImageDraw.Draw(im).ellipse((100, 100, 100 + size, 100 + size), fill=(255, 255, 255, 150))
        _HALO[size] = im.filter(ImageFilter.GaussianBlur(40))
    return _HALO[size]


def scene_penguins(t: float, base: np.ndarray, pen: Track, tl: dict) -> np.ndarray:
    for pal, start in (("claris", tl["claris"]), ("claus", tl["claus"])):
        k = ease_back((t - start + 0.45) / 0.6)
        if k <= 0.01:
            continue
        cut = penguin_cutout(pen, t, pal)
        put(base, halo(520), PEN_DIVS[pal], PEN_Y + cut.height / 2 + 20, alpha=clamp01(k * 1.5) * 0.55, scale=0.7 + 0.3 * k)
        put(base, cut, PEN_DIVS[pal], PEN_Y + cut.height / 2 + (1 - min(k, 1)) * 80, alpha=clamp01(k * 1.5),
            scale=0.7 + 0.3 * k)
    bubble(base, PEN_DIVS["claris"], 250, "Hey, I'm Claris", ease_back((t - tl["claris"]) / 0.45))
    bubble(base, PEN_DIVS["claus"], 250, "Hey, I'm Claus", ease_back((t - tl["claus"]) / 0.45))
    return base


TAGLINE = ["We are CS twins.", "We are here to help you and make sure you feel great.",
           "Ask us anything about your health insurance."]
HIGHLIGHT = {"CS", "twins.", "feel", "great.", "health", "insurance."}


def penguin_pair(base: np.ndarray, pen: Track, t: float, cy: float, scale: float, alpha: float = 1.0) -> None:
    for pal, dx in (("claris", -1), ("claus", 1)):
        cut = penguin_cutout(pen, t, pal)
        put(base, halo(520), W / 2 + dx * cut.width * scale * 0.52, cy + 20 * scale, alpha=alpha * 0.5, scale=scale)
        put(base, cut, W / 2 + dx * cut.width * scale * 0.52, cy, alpha=alpha, scale=scale)


def scene_tagline(t: float, base: np.ndarray, pen: Track, tl: dict) -> np.ndarray:
    penguin_pair(base, pen, tl["pen"] + t, 250, 0.62)
    y = 520
    for i, (start, line, key) in enumerate(zip(tl["cues"], TAGLINE, ("we_are", "help", "ask"))):
        size, weight = (92, "black") if i == 0 else (60, "semi")
        f = font(weight, size)
        words = line.split()
        space = f.getlength(" ")
        widths = [f.getlength(w_) for w_ in words]
        x = W / 2 - (sum(widths) + space * (len(words) - 1)) / 2
        per = tl["vlen"][key] * 0.8 / len(words)
        for j, (w_, ww) in enumerate(zip(words, widths)):
            k = ease((t - start - j * per) / 0.4)
            colour = NAVY if w_ in HIGHLIGHT else WHITE
            layer = text_layer(w_, weight, size, colour)
            # centre of the ink box: the layer is padded, so place it by its own centre
            put(base, layer, x + ww / 2, y + size * 0.55 + (1 - k) * 28, alpha=k, blur=(1 - k) * 8)
            x += ww + space
        y += int(size * 1.45) + (20 if i == 0 else 4)
    return base


def chf_text(x: float) -> str:
    return f"{x:,.0f}".replace(",", "\u2019")


GREY = (90, 104, 128)
LIGHT = (214, 238, 249)


def info_panel(t: float) -> np.ndarray:
    """Left of the phone at the end: Max's bill on one clean card (numbers from calculator.py)."""
    from css_voicebot.calculator import split_bill

    c = split_bill(CHAT_CASE["bill"], CHAT_CASE["franchise"], CHAT_CASE["paid"])
    x0, y0, x1, y1 = 110, 130, 880, 950
    card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x0, y0 + 16, x1, y1 + 16), radius=36, fill=NAVY + (90,))
    card.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22)))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((x0, y0, x1, y1), radius=36, fill=(255, 255, 255, 255))
    px = x0 + 56
    a = lambda delay: ease((t - delay) / 0.5)
    d.text((px, y0 + 52), "MAX\u2019S BILL, IN ONE PICTURE", font=font("bold", 26), fill=ACCENT_TEXT)
    d.text((px, y0 + 100), f"Franchise CHF {chf_text(c.franchise)}  \u00b7  already paid CHF {chf_text(c.franchise_used_before)}",
           font=font("regular", 30), fill=GREY)
    d.text((px, y0 + 146), f"New bill  CHF {chf_text(c.bill)}", font=font("semi", 34), fill=NAVY)
    d.text((px, y0 + 230), "Max pays", font=font("regular", 32), fill=GREY)
    d.text((px, y0 + 270), f"CHF {chf_text(c.patient_total * ease((t - 0.3) / 1.0))}", font=font("black", 112), fill=NAVY)
    bx0, bx1, by = px, x1 - 56, y0 + 440
    d.rounded_rectangle((bx0, by, bx1, by + 48), radius=24, fill=(238, 243, 248))
    parts = [("Rest of the franchise", c.franchise_part, NAVY), ("Selbstbehalt 10 %", c.selbstbehalt_part, MID),
             ("CSS pays", c.insurer_total, BG)]
    pos = bx0
    for i, (label, amount, col) in enumerate(parts):
        full = (bx1 - bx0) * amount / c.bill
        w_ = full * ease((t - 0.5 - 0.3 * i) / 0.6)
        if w_ > 2:
            d.rounded_rectangle((pos, by, pos + w_, by + 48), radius=10, fill=col)
        pos += full
        ly = by + 92 + i * 58
        k = a(0.7 + 0.3 * i)
        d.ellipse((bx0, ly + 6, bx0 + 22, ly + 28), fill=col + (int(255 * k),))
        d.text((bx0 + 40, ly + 17), label, font=font("regular", 32), fill=(40, 52, 74, int(255 * k)), anchor="lm")
        d.text((bx1, ly + 17), f"CHF {chf_text(amount)}", font=font("semi", 32), fill=NAVY + (int(255 * k),), anchor="rm")
    d.line((px, y1 - 92, x1 - 56, y1 - 92), fill=(226, 232, 240), width=2)
    d.text((px, y1 - 50), "Calculated in code  \u00b7  explained by Apertus v1.5",
           font=font("regular", 26), fill=GREY + (int(255 * a(1.4)),), anchor="lm")
    arr = np.array(card)
    k = ease(t / 0.5)
    arr[..., 3] = (arr[..., 3] * k).astype(np.uint8)
    if k < 1:
        arr = np.roll(arr, int((1 - k) * 40), axis=0)
    return arr


ACCENT_TEXT = (0, 120, 187)

END_SHOT_AT = 2.85              # seconds after Max's answer: the coins have landed, the page has not scrolled yet
JAR_BOX = (172, 376, 190, 401)  # where the app draws the Selbstbehalt jar (390 x 844 recording)


def end_screen(cap: dict) -> np.ndarray:
    """The phone at the end: Max's own cost picture from the chat (penguin bank, CHF 300 / 60 / 540, you pay 360),
    the same split as the card next to it. Windows 10 has no glyph for the jar emoji, so the jar is drawn here."""
    times = [f[0] for f in cap["frames"]]
    i = max(0, int(np.searchsorted(times, cap["marks"]["ans1"] + END_SHOT_AT, side="right")) - 1)
    rec = Image.open(BUILD / "frames" / cap["frames"][i][1]).convert("RGB")
    sx = SCREEN_W / rec.width
    img = rec.resize((SCREEN_W, PHONE_H), Image.LANCZOS)
    x0, y0, x1, y1 = JAR_BOX
    box = np.asarray(rec.convert("L"))[y0:y1, x0:x1]
    if (box < 140).mean() > 0.05:                       # an empty box (missing glyph): paint the jar over it
        d = ImageDraw.Draw(img)
        bg = rec.getpixel((x0 - 6, (y0 + y1) // 2))
        d.rectangle(((x0 - 3) * sx, (y0 - 3) * sx, (x1 + 3) * sx, (y1 + 3) * sx), fill=bg)
        cx, top, s = (x0 + x1) / 2 * sx, y0 * sx, sx
        d.rounded_rectangle((cx - 7 * s, top, cx + 7 * s, top + 5 * s), radius=2 * s, fill=NAVY)        # lid
        d.rounded_rectangle((cx - 10 * s, top + 4 * s, cx + 10 * s, top + 25 * s), radius=6 * s,
                            fill=(214, 238, 249), outline=MID, width=max(2, round(1.4 * s)))             # glass
        for dx, dy in ((-4, 19), (3, 17), (-1, 13)):                                                       # coins
            d.ellipse((cx + (dx - 4) * s, top + (dy - 2.4) * s, cx + (dx + 4) * s, top + (dy + 2.4) * s),
                      fill=(244, 190, 40), outline=(196, 140, 20), width=max(1, round(0.8 * s)))
    return np.asarray(img)


def badge_layer() -> np.ndarray:
    """Small permanent note in the corner: who writes the answers."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((110, 1001, 122, 1013), fill=WHITE + (255,))
    d.text((134, 1007), "Powered by Apertus v1.5", font=font("semi", 26), fill=WHITE + (235,), anchor="lm")
    return np.array(img)


_THINK: dict = {}


def think_layer(t: float) -> np.ndarray:
    """'Apertus is writing …' pill while the model works (the edit shortens these waits)."""
    n = int(t * 3) % 4
    if n not in _THINK:
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        f = font("semi", 32)
        label = "Apertus 70B is writing the answer" + "." * n
        wdt = f.getlength("Apertus 70B is writing the answer...") + 110
        d.rounded_rectangle((110, 860, 110 + wdt, 924), radius=32, fill=WHITE + (255,))
        d.ellipse((132, 878, 160, 906), fill=BG)
        d.ellipse((140, 886, 152, 898), fill=WHITE)
        d.text((176, 892), label, font=f, fill=NAVY + (255,), anchor="lm")
        _THINK[n] = np.array(img)
    return _THINK[n]


def scene_dialect(t: float, base: np.ndarray, dia: dict, start_audio: float) -> np.ndarray:
    """A real Basel German question plays; its words appear as they are heard; the dialects light up."""
    put(base, text_layer("We understand your dialect", "black", 78), W / 2, 190, alpha=ease(t / 0.5), blur=(1 - ease(t / 0.5)) * 8)
    put(base, text_layer("Claris & Claus are adapted to Swiss German dialects, plus French, Italian and English.",
                         "regular", 36, SOFT), W / 2, 285, alpha=ease((t - 0.3) / 0.5))
    # the card
    x0, y0, x1, y1 = 250, 360, 1670, 840
    k = ease_back((t - 0.2) / 0.6, 1.0)
    card = Image.new("RGBA", (x1 - x0 + 120, y1 - y0 + 140), (0, 0, 0, 0))
    ImageDraw.Draw(card).rounded_rectangle((60, 76, x1 - x0 + 60, y1 - y0 + 76), radius=36, fill=NAVY + (90,))
    card = card.filter(ImageFilter.GaussianBlur(22))
    ImageDraw.Draw(card).rounded_rectangle((60, 60, x1 - x0 + 60, y1 - y0 + 60), radius=36, fill=WHITE + (255,))
    put(base, card, (x0 + x1) / 2, (y0 + y1) / 2 + 8, alpha=clamp01(k * 2), scale=0.94 + 0.06 * k)
    if k < 0.6:
        return base
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    u = t - start_audio                                   # time in the recording
    # mic badge + label
    d.ellipse((x0 + 50, y0 + 44, x0 + 130, y0 + 124), fill=BG)
    d.rounded_rectangle((x0 + 79, y0 + 60, x0 + 101, y0 + 96), radius=11, fill=WHITE)
    d.arc((x0 + 70, y0 + 72, x0 + 110, y0 + 108), 0, 180, fill=WHITE, width=4)
    d.line((x0 + 90, y0 + 108, x0 + 90, y0 + 114), fill=WHITE, width=4)
    d.text((x0 + 156, y0 + 66), "BASEL GERMAN", font=font("bold", 30), fill=NAVY)
    d.text((x0 + 156, y0 + 104), "real recording from the challenge test set, transcribed live",
           font=font("regular", 26), fill=GREY)
    # waveform
    env = dia["env"]
    n_bars, bx0, bx1, wy = 84, x0 + 60, x1 - 60, y0 + 205
    step = (bx1 - bx0) / n_bars
    i_now = int(u * FPS)
    for b in range(n_bars):
        j = i_now - (n_bars - 1 - b)
        e = env[j] if 0 <= j < len(env) else 0.0
        hgt = 6 + 70 * e ** 0.8
        col = BG if 0 <= j < len(env) else (226, 232, 240)
        d.rounded_rectangle((bx0 + b * step + 2, wy - hgt / 2, bx0 + b * step + step - 4, wy + hgt / 2), radius=4, fill=col)
    # words, as they are heard
    f = font("semi", 40)
    x, y, space = x0 + 60, y0 + 270, f.getlength(" ")
    for w_ in dia["words"]:
        ww = f.getlength(w_["text"])
        if x + ww > x1 - 60:
            x, y = x0 + 60, y + 56
        kk = ease((u - w_["start"]) / 0.25)
        if kk > 0:
            d.text((x, y + (1 - kk) * 10), w_["text"], font=f, fill=NAVY + (int(255 * kk),))
        x += ww + space
    blend(base, np.array(layer), 0, 0)
    # dialect chips
    f = font("semi", 30)
    widths = [f.getlength(c_) + 52 for c_ in DIALECTS]
    gap = 16
    cx = W / 2 - (sum(widths) + gap * (len(widths) - 1)) / 2
    for i, (name, wdt) in enumerate(zip(DIALECTS, widths)):
        kk = ease_back((t - 0.8 - 0.12 * i) / 0.45)
        chip = Image.new("RGBA", (int(wdt) + 20, 76), (0, 0, 0, 0))
        dd = ImageDraw.Draw(chip)
        on = i == 0
        dd.rounded_rectangle((10, 10, wdt + 10, 66), radius=28, fill=(NAVY if on else WHITE) + (255 if on else 60,),
                             outline=None if on else WHITE + (200,), width=2)
        dd.text((10 + wdt / 2, 38), name, font=f, fill=WHITE + (255,), anchor="mm")
        put(base, chip, cx + wdt / 2, 930, alpha=clamp01(kk * 2), scale=0.6 + 0.4 * kk)
        cx += wdt + gap
    return base


def scene_outro(t: float, base: np.ndarray, length: float, pen: Track, tl: dict) -> np.ndarray:
    k = ease_back(t / 0.8, 1.0)
    penguin_pair(base, pen, tl["pen"] + tl["tag"] - 1.8 + min(t, 1.7), 250, 0.62 * (0.8 + 0.2 * k), alpha=clamp01(t / 0.5))
    a = lambda delay: ease((t - delay) / 0.6)
    cs, tw_ = text_layer("CS", "black", 150), text_layer("twins", "light", 150, NAVY)
    fb, fl = font("black", 150), font("light", 150)
    w1, w2, gap = fb.getlength("CS"), fl.getlength("twins"), 40
    x0 = W / 2 - (w1 + gap + w2) / 2
    put(base, cs, x0 + w1 / 2, 590, alpha=a(0.1), blur=(1 - a(0.1)) * 12, glow=(NAVY, 0.3, 22))
    put(base, tw_, x0 + w1 + gap + w2 / 2, 590, alpha=a(0.3), blur=(1 - a(0.3)) * 12)
    put(base, text_layer("Claris & Claus  \u00b7  your health insurance, explained", "semi", 46), W / 2, 745, alpha=a(0.6))
    pill = Image.new("RGBA", (1000, 90), (0, 0, 0, 0))
    ImageDraw.Draw(pill).rounded_rectangle((0, 8, 999, 82), radius=37, fill=NAVY + (255,))
    ImageDraw.Draw(pill).text((500, 45), "Powered by Apertus v1.5  \u00b7  the Swiss open language model",
                              font=font("semi", 34), fill=WHITE + (255,), anchor="mm")
    put(base, pill, W / 2, 850, alpha=a(0.9), scale=0.9 + 0.1 * a(0.9))
    put(base, text_layer("Prototype  \u00b7  Hack Apertus Basel 2026", "regular", 28, SOFT), W / 2, 935, alpha=a(1.2))
    fade = ease((t - (length - 1.0)) / 1.0)
    return (base * (1 - fade)).astype(np.uint8) if fade > 0 else base


# --------------------------------------------------------------------------------- phone + app

PHONE_H = 960                         # screen height in the video
SCREEN_W = round(PHONE_H * 390 / 844)
BEZEL = 16
PHONE_X = 1180 - SCREEN_W // 2        # centre of the phone at x = 1180
PHONE_Y = (H - PHONE_H) // 2


def phone_layers() -> tuple[np.ndarray, np.ndarray]:
    """The phone body (shadow, frame, buttons) as an RGBA overlay, and the rounded mask of the screen."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x0, y0 = PHONE_X - BEZEL, PHONE_Y - BEZEL
    x1, y1 = PHONE_X + SCREEN_W + BEZEL, PHONE_Y + PHONE_H + BEZEL
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((x0 + 10, y0 + 28, x1 + 10, y1 + 28), radius=70, fill=(0, 8, 35, 160))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(30)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x0 - 3, y0 - 3, x1 + 3, y1 + 3), radius=68, fill=(120, 140, 165, 255))
    d.rounded_rectangle((x0, y0, x1, y1), radius=64, fill=(12, 14, 18, 255))
    for yy, hh in ((y0 + 170, 70), (y0 + 260, 70)):                  # volume buttons
        d.rounded_rectangle((x0 - 7, yy, x0 - 2, yy + hh), radius=2, fill=(120, 140, 165, 255))
    d.rounded_rectangle((x1 + 2, y0 + 220, x1 + 7, y0 + 330), radius=2, fill=(120, 140, 165, 255))
    mask = Image.new("L", (SCREEN_W, PHONE_H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, SCREEN_W - 1, PHONE_H - 1), radius=50, fill=255)
    return np.array(img), (np.array(mask)[..., None] / 255.0)


def caption_layer(title: str, lines: list[str], step: str) -> np.ndarray:
    """Left-hand caption for the app scenes (RGBA): a small pill, a big title, two or three lines."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x, y = 110, 320
    f = font("bold", 28)
    pw = f.getlength(step) + 44
    d.rounded_rectangle((x, y, x + pw, y + 50), radius=25, fill=NAVY + (255,))
    d.text((x + 22, y + 25), step, font=f, fill=WHITE + (255,), anchor="lm")
    y += 82
    for line in wrap(d, title, font("black", 76), 800):
        d.text((x, y), line, font=font("black", 76), fill=WHITE + (255,))
        y += 92
    y += 22
    for s in lines:
        for line in wrap(d, s, font("regular", 40), 760):
            d.text((x, y), line, font=font("regular", 40), fill=SOFT + (255,))
            y += 54
        y += 10
    return np.array(img)


def over(base: np.ndarray, layer: np.ndarray, alpha: float) -> np.ndarray:
    if alpha <= 0:
        return base
    a = layer[..., 3:4].astype(np.float32) / 255.0 * alpha
    return (base * (1 - a) + layer[..., :3] * a).astype(np.uint8)


# ------------------------------------------------------------------------------------- the edit

CAPTIONS = {
    "chat": ("Meet Max", ["24, studies in Basel and works on the side.",
                           "He asks in his own words, about his own bill, and says he is a bit stressed."],
             "PRODUCT DEMO · CHAT"),
    "calc": ("Kind, personal and exact", ["Claris greets Max by name and takes his stress seriously.",
                                           "CHF 300 franchise + 10 % of CHF 600 = CHF 360, calculated in code.",
                                           "The franchise is saved up in the penguin."],
             "PRODUCT DEMO · CHAT"),
    "neutral": ("Neutral, never selling", ["No franchise or insurer is recommended.",
                                           "Instead: the factors, and the official comparison priminfo.admin.ch."],
                "PRODUCT DEMO · CHAT"),
    "call": ("Prefer to talk? Call them.", ["Max switches to a voice call.", "He picks Claus, hands-free."],
             "PRODUCT DEMO · CALL"),
    "speak": ("Speak Swiss German", ["“Mini Franchise isch 500 Franke …”",
                                     "Transcribed, calculated in code, explained by Apertus,",
                                     "answered out loud."], "PRODUCT DEMO · CALL"),
    "summary": ("End the chat, keep the summary", ["One picture of the whole conversation."], "PRODUCT DEMO"),
}


def build_plan(cap: dict, max_call_answer: float) -> list[dict]:
    """App segments over the recording: [a, b] with a caption and a mode.
    mode None = real speed; ("len", L) = squeezed into L seconds (model waits); ("keep", K) = only the
    first K seconds, at real speed. think=True shows "Apertus is writing" during the segment. Wherever the
    recording jumps, the edit dissolves. Voices are never cut: each spoken answer ends on a full sentence and
    the segment lasts until it has finished."""
    m = dict(cap["marks"])
    mic = next((e["t"] for e in cap["events"] if e["ev"] == "mic"), m["mic"])
    m["spoken"] = min(m["asked_call"], mic + MIC_LEAD + audio_seconds(CALL_AUDIO) + 0.6)
    m["speech"] = mic + MIC_LEAD - 0.4
    m["picker_shown"] = m["picker"] + 1.0

    def seg(a, b, c, mode=None, think=False):
        return {"a": m[a], "b": m[b], "cap": c, "mode": mode, "think": think}

    def keep_for(mark: str, sentences: int, minimum: float, cap_s: float) -> float:
        v = spoken(cap, mark, sentences, cap_s)
        return max(minimum, (v[1] - m[mark]) + v[2] + 0.9) if v else minimum

    return [
        seg("intro", "chat", "chat", ("len", 3.5)),
        seg("chat", "type1", "chat", ("len", 1.5)),
        seg("type1", "ask1", "chat"),                                   # Max speaks, the text is typed
        seg("ask1", "wait1", "chat", think=True),
        seg("wait1", "ans1", "chat", ("len", 2.6), think=True),         # Apertus is writing
        seg("ans1", "q2", "calc"),                                      # coins land, glide up, Claris speaks
        seg("q2", "wait2", "neutral", ("len", 2.4)),
        seg("wait2", "ans2", "neutral", ("len", 1.8), think=True),
        seg("ans2", "chat_end", "neutral", ("keep", keep_for("ans2", 1, 5.0, 9.0))),
        seg("picker_shown", "call", "call", ("keep", 2.4)),            # clean cut to the call screen
        seg("call", "mic", "call", ("keep", 2.2)),
        seg("speech", "spoken", "speak"),                                # the Swiss German question
        seg("spoken", "ans_call", "speak", ("len", 2.2), think=True),   # transcription + Apertus
        seg("ans_call", "call_end", "speak", ("keep", keep_for("ans_call", 2, 6.0, max_call_answer))),
        seg("summary", "sum_shown", "summary", ("len", 1.6)),
        seg("sum_shown", "end", "summary", ("keep", 6.0)),
    ]


def src_end(s: dict) -> float:
    """The last recording time a segment shows."""
    if s["mode"] and s["mode"][0] == "keep":
        return s["a"] + min(s["mode"][1], s["b"] - s["a"])
    return s["b"]


def seg_len(s: dict) -> float:
    mode = s["mode"]
    if mode is None:
        return s["b"] - s["a"]
    return mode[1] if mode[0] == "len" else min(mode[1], s["b"] - s["a"])


def seg_src(s: dict, t_out: float) -> float:
    if s["mode"] and s["mode"][0] == "len":
        return lerp(s["a"], s["b"], min(1.0, max(0.0, (t_out - s["out"]) / s["mode"][1])))
    return s["a"] + (t_out - s["out"])


def sentence_ends(audio: Path) -> list[float]:
    """Where the sentences in a recorded answer end (seconds), from ElevenLabs Scribe word timings (cached)."""
    cache = audio.with_suffix(".ends.json")
    if cache.exists():
        return json.loads(cache.read_text())
    import httpx

    from css_voicebot.config import settings

    with open(audio, "rb") as f:
        r = httpx.post("https://api.elevenlabs.io/v1/speech-to-text", headers={"xi-api-key": settings.elevenlabs_api_key},
                       data={"model_id": settings.elevenlabs_stt_model, "tag_audio_events": "false"},
                       files={"file": (audio.name, f)}, timeout=120)
    r.raise_for_status()
    words = [w for w in r.json().get("words", []) if w.get("type") == "word"]
    ends = [w["end"] for w in words if w["text"].rstrip()[-1:] in ".!?"]
    if words and (not ends or ends[-1] < words[-1]["end"]):
        ends.append(words[-1]["end"])
    cache.write_text(json.dumps(ends))
    return ends


def first_play(cap: dict, after: float) -> dict | None:
    plays = sorted((e for e in cap["events"] if e["ev"] == "play" and e["t"] >= after), key=lambda e: e["t"])
    return plays[0] if plays else None


def spoken(cap: dict, mark: str, sentences: int, limit: float) -> tuple[Path, float, float] | None:
    """The answer read aloud after `mark`: (file, start in the recording, length up to a sentence end)."""
    ev = first_play(cap, cap["marks"][mark])
    if not ev:
        return None
    f = BUILD / "audio" / f"{ev['id']}.mp3"
    if not f.exists():
        return None
    ends = [e for e in sentence_ends(f) if e <= limit]
    if not ends:
        return None
    return f, ev["t"], ends[min(sentences, len(ends)) - 1] + 0.3


def audio_clips(cap: dict) -> list[tuple[Path, float, float, float]]:
    """(file, recording time it starts, offset in the file, length) for every penguin voice clip,
    plus the question spoken into the microphone."""
    plays: dict[str, list] = {}
    for ev in sorted(cap["events"], key=lambda e: e["t"]):
        if ev["ev"] in ("play", "pause"):
            plays.setdefault(ev["id"], []).append(ev)
    clips = []
    for vid, evs in plays.items():
        f = BUILD / "audio" / f"{vid}.mp3"
        if not f.exists():
            continue
        dur = audio_seconds(f)
        for i, ev in enumerate(evs):
            if ev["ev"] != "play":
                continue
            nxt = next((e for e in evs[i + 1:] if e["ev"] == "pause"), None)
            end = nxt["cur"] if nxt else dur
            clips.append((f, ev["t"], ev["cur"], max(0.0, end - ev["cur"])))
    mic = [e for e in cap["events"] if e["ev"] == "mic"]
    if mic:
        clips.append((CALL_AUDIO, mic[0]["t"] + MIC_LEAD, 0.0, audio_seconds(CALL_AUDIO)))
    return clips


def compose(max_call_answer: float = 14.0) -> Path:
    cap = json.loads((BUILD / "capture.json").read_text())
    pj = json.loads((BUILD / "pen.json").read_text())
    pen = Track(BUILD / "pen", pj["frames"], pj["t0"])
    app = Track(BUILD / "frames", cap["frames"], 0.0)
    tl = title_timeline()
    plan = build_plan(cap, max_call_answer)

    dia = make_dialect()
    T_CS, T_PEN, T_TAG = 10.0, tl["pen"], tl["tag"]
    DIA_AUDIO = 0.9                                     # the recording starts this long into the card
    T_DIA = DIA_AUDIO + dia["cut"] + 1.0
    dia0 = T_CS + T_PEN + T_TAG
    app0 = dia0 + T_DIA
    out_t = app0
    for s in plan:
        s["out"] = out_t
        out_t += seg_len(s)
    app_len = out_t - app0
    T_SUM, T_OUT = 0.0, 6.0
    total = app0 + app_len + T_SUM + T_OUT
    print(f"  titles {app0:.1f}s, app {app_len:.1f}s, end {T_SUM + T_OUT:.1f}s -> {total:.1f}s")

    # ---- soundtrack: (file, output start, offset in file, length)
    vo = {k: BUILD / "vo" / f"{k}.mp3" for k, _, _ in VO_LINES}
    v = tl["vlen"]
    sound = [(vo["hey_claris"], T_CS + tl["claris"], 0, v["hey_claris"]),
             (vo["hey_claus"], T_CS + tl["claus"], 0, v["hey_claus"])]
    for start, k in zip(tl["cues"], ("we_are", "help", "ask")):
        sound.append((vo[k], T_CS + T_PEN + start, 0, v[k]))
    sound.append((BUILD / "dialect.mp3", dia0 + DIA_AUDIO, 0, dia["cut"]))
    typing = next(s_ for s_ in plan if s_["a"] == cap["marks"]["type1"])
    max_q = BUILD / "vo" / "max_q.mp3"
    sound.append((max_q, typing["out"] + 0.15, 0, audio_seconds(max_q)))
    real = [(s["a"], s["a"] + seg_len(s), s["out"]) for s in plan if not (s["mode"] and s["mode"][0] == "len")]
    voices = []
    for mark, n in (("ans1", 2), ("ans2", 1), ("ans_call", 2)):
        segment = next(s_ for s_ in plan if s_["a"] == cap["marks"][mark])
        ev = first_play(cap, cap["marks"][mark])
        if ev:
            v = spoken(cap, mark, n, src_end(segment) - ev["t"] - 0.6)
            if v:
                voices.append((v[0], v[1], 0.0, v[2]))
    mic_ev = [e for e in cap["events"] if e["ev"] == "mic"]
    if mic_ev:
        voices.append((CALL_AUDIO, mic_ev[0]["t"] + MIC_LEAD, 0.0, audio_seconds(CALL_AUDIO)))
    for f, t0, off, length in voices:
        for a, b, o in real:
            lo, hi = max(t0, a), min(t0 + length, b)
            if hi - lo > 0.2:
                sound.append((f, o + (lo - a), off + (lo - t0), hi - lo))

    # ---- video
    phone, mask = phone_layers()
    ys, xs = np.nonzero(phone[..., 3])
    px0, py0 = int(xs.min()), int(ys.min())
    phone = phone[py0:int(ys.max()) + 1, px0:int(xs.max()) + 1]     # only the part that has pixels
    cap_layers = {k: caption_layer(*c) for k, c in CAPTIONS.items()}
    badge = badge_layer()
    XCUT = 0.45   # dissolve wherever the recording jumps
    for i, s_ in enumerate(plan):
        s_["jump"] = i > 0 and abs(s_["a"] - src_end(plan[i - 1])) > 0.05
    OUT.mkdir(parents=True, exist_ok=True)
    silent = BUILD / "video_silent.mp4"
    enc = subprocess.Popen([ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                            "-crf", "18", "-pix_fmt", "yuv420p", str(silent)], stdin=subprocess.PIPE)
    screens: dict[str, np.ndarray] = {}
    final = end_screen(cap)

    def screen(src_t: float) -> np.ndarray:
        i = max(0, int(np.searchsorted(app.times, src_t, side="right")) - 1)
        name = app.names[i]
        if name not in screens:
            if len(screens) > 8:
                screens.clear()
            im = cv2.imread(str(BUILD / "frames" / name))[..., ::-1]
            screens[name] = cv2.resize(im, (SCREEN_W, PHONE_H), interpolation=cv2.INTER_AREA)
        return screens[name]

    # caption changes: when each caption starts and which one it replaces
    cap_at, last = [], None
    for s in plan:
        if s["cap"] != last:
            cap_at.append((s["out"], s["cap"], last))
            last = s["cap"]

    def app_frame(t: float) -> np.ndarray:
        s = next(x for x in reversed(plan) if x["out"] <= t)
        f = blend(aurora(t), phone, px0, py0)
        scr = (final if s["cap"] == "summary" else screen(seg_src(s, t))).astype(np.float32)
        if s["jump"] and t - s["out"] < XCUT:
            prev = plan[plan.index(s) - 1]
            k_ = ease((t - s["out"]) / XCUT)
            scr = screen(src_end(prev) - 0.01).astype(np.float32) * (1 - k_) + scr * k_
        region = f[PHONE_Y:PHONE_Y + PHONE_H, PHONE_X:PHONE_X + SCREEN_W].astype(np.float32)
        f[PHONE_Y:PHONE_Y + PHONE_H, PHONE_X:PHONE_X + SCREEN_W] = (scr * mask + region * (1 - mask)).astype(np.uint8)
        start, cur, prev = next(c for c in reversed(cap_at) if c[0] <= t)
        k = ease((t - start) / 0.5)
        if prev and k < 1:
            f = over(f, cap_layers[prev], 1 - k)
        f = over(f, badge, 1.0)
        if s["think"]:
            f = over(f, think_layer(t), ease((t - s["out"]) / 0.3))
        if cur == "summary":
            return over(f, info_panel(t - start), 1.0)
        return over(f, cap_layers[cur], k)

    # scenes: (start, length, draw(t_local, t_global))
    scenes = [
        (0.0, T_CS, lambda u, t: scene_cs(u, aurora(t))),
        (T_CS, T_PEN, lambda u, t: scene_penguins(u, aurora(t), pen, tl)),
        (T_CS + T_PEN, T_TAG, lambda u, t: scene_tagline(u, aurora(t), pen, tl)),
        (dia0, T_DIA, lambda u, t: scene_dialect(u, aurora(t), dia, DIA_AUDIO)),
        (app0, app_len, lambda u, t: app_frame(t)),
        (app0 + app_len + T_SUM, T_OUT, lambda u, t: scene_outro(u, aurora(t), T_OUT, pen, tl)),
    ]
    XFADE = 0.5   # every scene dissolves out of the last frame of the one before

    n = int(total * FPS)
    for i in range(n):
        t = i / FPS
        j = max(k for k, sc in enumerate(scenes) if sc[0] <= t)
        start, length, draw = scenes[j]
        img = draw(t - start, t)
        if j > 1 and t - start < XFADE:       # (the CS card fades out by itself)
            p_start, p_len, p_draw = scenes[j - 1]
            prev = p_draw(p_len - 1 / FPS, start - 1 / FPS)
            k = ease((t - start) / XFADE)
            img = (prev.astype(np.float32) * (1 - k) + img.astype(np.float32) * k).astype(np.uint8)
        enc.stdin.write(np.ascontiguousarray(img, dtype=np.uint8).tobytes())
        if i % (FPS * 10) == 0:
            print(f"  {t:5.1f}s / {total:.0f}s")
    enc.stdin.close()
    enc.wait()

    # ---- soundtrack and mux
    out = OUT / "CStwins_demo_1080p.mp4"
    cmd = [ffmpeg(), "-y", "-loglevel", "error", "-i", str(silent)]
    filters, labels = [], []
    for j, (f, start, off, length) in enumerate(sound):
        cmd += ["-i", str(f)]
        filters.append(f"[{j + 1}:a]atrim=start={off:.3f}:duration={length:.3f},asetpts=PTS-STARTPTS,"
                       f"aformat=sample_rates=48000:channel_layouts=stereo,"
                       f"afade=t=out:st={max(0.0, length - 0.35):.3f}:d=0.35,"
                       f"adelay={int(start * 1000)}|{int(start * 1000)}[s{j}]")
        labels.append(f"[s{j}]")
    filters.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0,apad,atrim=duration={total:.3f}[mix]")
    cmd += ["-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[mix]", "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="http://localhost:7871", help="URL of the running app")
    ap.add_argument("--channel", default="msedge", help="browser for Playwright: msedge or chrome")
    ap.add_argument("--skip-capture", action="store_true", help="re-edit the last recording")
    ap.add_argument("--only-penguins", action="store_true", help="record only the title-card penguins again")
    ap.add_argument("--max-call-answer", type=float, default=14.0, help="longest spoken call answer to keep (cut at a sentence end)")
    a = ap.parse_args()
    BUILD.mkdir(parents=True, exist_ok=True)
    print("voice-over")
    make_voiceover()
    make_max_voice()
    make_dialect()
    if not a.skip_capture:
        print("recording the penguins")
        asyncio.run(capture_penguins(a.base, a.channel))
        if not a.only_penguins:
            print("recording the app")
            asyncio.run(capture(a.base, a.channel))
    print("editing")
    out = compose(a.max_call_answer)
    print(f"done: {out}  ({audio_seconds(out):.1f}s)")


if __name__ == "__main__":
    main()
