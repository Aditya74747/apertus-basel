"""Make the ~2-minute 1080p demo video for CS twins (Claris & Claus).

The storyboard:
  1. "CS" in white on blue
  2. "CS twin", then "CSS twin" with the two S underlined (two S = two twins)
  3. the penguins: "Hey, I'm Claris" / "Hey, I'm Claus"
  4. "We are CS twins. We are here to help you and make sure you feel great.
     Ask us anything about your health insurance."
  5. product demo, chat, in a phone frame
  6. product demo, call (voice mode), in a phone frame
  7. the end-of-chat summary picture, then an outro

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
BLUE = (0, 84, 166)          # calm insurance blue
BLUE_DARK = (0, 46, 105)
WHITE = (255, 255, 255)
ACCENT = (255, 196, 61)      # warm yellow for the underline

# The call-demo question: Swiss German, synthetic voice (ElevenLabs), from data/.
CALL_AUDIO = ROOT / "data" / "elevenlabs synthetic data" / "ElevenLabs_audio_elevenlabs-v4_Mini Franchise _2026-12-05T08_14_05.mp3"
CHAT_Q1 = "Meine Franchise ist 300 Franken und ich habe eine Rechnung von 1000 Franken. Was muss ich selber zahlen?"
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

        async def bot_text_shown() -> None:
            await page.wait_for_function("() => !document.querySelector('#log .typing')", timeout=240000, polling=100)

        # ---- intro card: name, Claris, German
        mark("intro")
        await page.wait_for_timeout(2200)
        await page.click("#nick")
        await page.keyboard.type("Lea", delay=140)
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
        await page.keyboard.type(CHAT_Q1, delay=38)
        await page.wait_for_timeout(500)
        await page.keyboard.press("Enter")
        mark("ask1")
        await page.wait_for_timeout(1200)
        mark("wait1")
        await bot_text_shown()
        mark("ans1")
        await idle()
        await page.wait_for_timeout(600)
        # Read through the answer from its top while Claris speaks, then open the sources.
        await page.evaluate("""() => { const b = [...document.querySelectorAll('#log .bot')].pop();
            log.style.scrollBehavior = 'auto'; log.scrollTop = b.offsetTop - 70; }""")
        await page.wait_for_timeout(3500)
        for _ in range(16):
            await page.evaluate("() => { log.scrollTop += 14; }")
            await page.wait_for_timeout(120)
        await page.wait_for_timeout(1500)
        await page.evaluate("() => { log.scrollTop = log.scrollHeight; }")
        await page.wait_for_timeout(1200)
        src = page.locator("#log details.sources summary").last
        if await src.count():
            await src.click()
            await page.wait_for_timeout(500)
            await page.evaluate("() => { log.scrollTop = log.scrollHeight; }")
        await page.wait_for_timeout(3500)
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
        await page.evaluate("""() => { const b = [...document.querySelectorAll('#log .bot')].pop();
            log.scrollTop = b.offsetTop - 70; }""")
        await page.wait_for_timeout(7000)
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

    (BUILD / "capture.json").write_text(json.dumps({"frames": frames, "marks": marks, "events": events}, indent=1))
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

def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def ease(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


def background() -> Image.Image:
    """Blue gradient with two soft lights (the twins), for the app scenes."""
    g = np.linspace(0, 1, H)[:, None, None]
    arr = (np.array(BLUE)[None, None, :] * (1 - g) + np.array(BLUE_DARK)[None, None, :] * g)
    img = Image.fromarray(np.repeat(arr, W, axis=1).astype(np.uint8), "RGB")
    glow = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(glow)
    d.ellipse((-300, -250, 700, 750), fill=40)
    d.ellipse((1250, 400, 2250, 1400), fill=30)
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    return Image.composite(Image.new("RGB", (W, H), (60, 140, 230)), img, glow)


_BG: dict[str, Image.Image] = {}


def bg(flat: bool = False) -> Image.Image:
    """Title cards are flat blue (as in the storyboard); app scenes use the gradient."""
    key = "flat" if flat else "grad"
    if key not in _BG:
        _BG[key] = Image.new("RGB", (W, H), BLUE) if flat else background()
    return _BG[key].copy()


def text_w(draw: ImageDraw.ImageDraw, s: str, f: ImageFont.FreeTypeFont) -> float:
    return draw.textlength(s, font=f)


def alpha_text(img: Image.Image, xy, s: str, f, fill=WHITE, alpha: float = 1.0, anchor="la") -> None:
    if alpha <= 0:
        return
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text(xy, s, font=f, fill=tuple(fill) + (int(255 * min(1, alpha)),), anchor=anchor)
    if img.mode == "RGBA":
        img.alpha_composite(layer)
    else:
        img.paste(layer, (0, 0), layer)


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

    def at(self, t: float) -> Image.Image:
        i = max(0, int(np.searchsorted(self.times, t, side="right")) - 1)
        name = self.names[i]
        if name not in self._cache:
            if len(self._cache) > 6:
                self._cache.clear()
            self._cache[name] = Image.open(self.folder / name).convert("RGB")
        return self._cache[name]


# ------------------------------------------------------------------------------------ title scenes

def scene_cs(t: float) -> Image.Image:
    """'CS' -> 'CS twin' -> 'CSS twin' with the two S underlined."""
    img = bg(flat=True)
    d = ImageDraw.Draw(img)
    cy = H // 2 + 10
    if t < 3.0:                                   # CS, fading and settling in
        f = font("black", int(300 * (1.08 - 0.08 * ease(t / 2.5))))
        alpha_text(img, (W / 2, cy), "CS", f, alpha=ease(t / 0.9), anchor="mm")
        return img
    if t < 6.0:                                   # CS twin: "twin" slides in
        k = ease((t - 3.0) / 0.8)
        fb, ft = font("black", 260), font("light", 260)
        w_cs, w_tw, gap = text_w(d, "CS", fb), text_w(d, "twin", ft), 50
        x0 = (W - (w_cs + (gap + w_tw) * k)) / 2
        alpha_text(img, (x0, cy), "CS", fb, anchor="lm")
        alpha_text(img, (x0 + w_cs + gap, cy), "twin", ft, alpha=k, anchor="lm")
        return img
    # CSS twin: a second S drops in, the "SS" gets a yellow underline, a caption explains it
    k = ease((t - 6.0) / 0.7)
    fb, ft = font("black", 260), font("light", 260)
    w_c, w_s, w_tw, gap = text_w(d, "C", fb), text_w(d, "S", fb), text_w(d, "twin", ft), 50
    x0 = (W - (w_c + w_s * (1 + k) + gap + w_tw)) / 2
    alpha_text(img, (x0, cy), "C", fb, anchor="lm")
    alpha_text(img, (x0 + w_c, cy), "S", fb, anchor="lm")
    alpha_text(img, (x0 + w_c + w_s, cy - 120 * (1 - k)), "S", fb, alpha=k, anchor="lm")
    alpha_text(img, (x0 + w_c + w_s * (1 + k) + gap, cy), "twin", ft, anchor="lm")
    u = ease((t - 7.0) / 0.8)
    if u > 0:
        ux0 = x0 + w_c + 6
        d.rounded_rectangle((ux0, cy + 150, ux0 + (2 * w_s - 12) * u, cy + 170), radius=10, fill=ACCENT)
    alpha_text(img, (W / 2, cy + 260), "two S  ·  two twins", font("semi", 54), alpha=ease((t - 7.8) / 0.8), anchor="mm")
    return img


def bubble(img: Image.Image, cx: float, y: float, s: str, alpha: float) -> None:
    if alpha <= 0:
        return
    f = font("bold", 58)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    tw = text_w(d, s, f)
    x0, x1, y0, y1 = cx - tw / 2 - 40, cx + tw / 2 + 40, y - 60, y + 60
    a = int(255 * alpha)
    d.rounded_rectangle((x0, y0, x1, y1), radius=60, fill=(255, 255, 255, a))
    d.polygon([(cx - 22, y1 - 2), (cx + 22, y1 - 2), (cx, y1 + 34)], fill=(255, 255, 255, a))
    d.text((cx, y), s, font=f, fill=BLUE_DARK + (a,), anchor="mm")
    img.alpha_composite(layer)


PEN_Y = 330   # where the penguin recording sits on the penguin card


def scene_penguins(t: float, pen: Track, tl: dict) -> Image.Image:
    img = bg(flat=True)
    rec = pen.at(t).copy()
    blue = Image.new("RGB", rec.size, BLUE)
    for pal, start in (("claris", tl["claris"]), ("claus", tl["claus"])):   # each penguin pops in
        k = ease((t - start + 0.4) / 0.5)
        x = PEN_DIVS[pal]
        box = (x - 300, 0, x + 300, PEN_VIEW[1])
        part = Image.blend(blue.crop(box), rec.crop(box), k)
        rec.paste(part, box[:2])
    img.paste(rec, (0, PEN_Y))
    img = img.convert("RGBA")
    bubble(img, PEN_DIVS["claris"], 250, "Hey, I'm Claris", ease((t - tl["claris"]) / 0.4))
    bubble(img, PEN_DIVS["claus"], 250, "Hey, I'm Claus", ease((t - tl["claus"]) / 0.4))
    return img.convert("RGB")


TAGLINE = ["We are CS twins.", "We are here to help you and make sure you feel great.",
           "Ask us anything about your health insurance."]


def small_pair(rec: Image.Image, height: int) -> Image.Image:
    box = (PEN_DIVS["claris"] - 300, 0, PEN_DIVS["claus"] + 300, PEN_VIEW[1])
    part = rec.crop(box)
    return part.resize((int(part.width * height / part.height), height), Image.LANCZOS)


def scene_tagline(t: float, pen: Track, tl: dict) -> Image.Image:
    img = bg(flat=True)
    pair = small_pair(pen.at(tl["pen"] + t), 400)
    img.paste(pair, ((W - pair.width) // 2, 40))
    d = ImageDraw.Draw(img)
    y = 480
    for i, (start, s) in enumerate(zip(tl["cues"], TAGLINE)):
        f = font("black" if i == 0 else "semi", 80 if i == 0 else 60)
        k = ease((t - start) / 0.6)
        for line in wrap(d, s, f, 1600):
            alpha_text(img, (W / 2, y + (1 - k) * 25), line, f, alpha=k, anchor="ma")
            y += int(f.size * 1.3)
        y += 26
    return img


def scene_summary(t: float, length: float) -> Image.Image:
    img = bg().convert("RGBA")
    sm = Image.open(BUILD / "summary.png").convert("RGBA")
    h = 860
    sm = sm.resize((int(sm.width * h / sm.height), h), Image.LANCZOS)
    if sm.width > 900:
        sm = sm.resize((900, int(sm.height * 900 / sm.width)), Image.LANCZOS)
    k = ease(t / 0.8)
    x, y = 1830 - sm.width, (H - sm.height) // 2 + int((1 - k) * 40)
    card = Image.new("RGBA", (sm.width + 24, sm.height + 24), (255, 255, 255, int(255 * k)))
    m = Image.new("L", card.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, card.width - 1, card.height - 1), radius=28, fill=int(255 * k))
    img.paste(card, (x - 12, y - 12), m)
    sm.putalpha(sm.getchannel("A").point(lambda v: int(v * k)))
    img.alpha_composite(sm, (x, y))
    a = ease((t - 0.3) / 0.6)
    alpha_text(img, (100, 300), "The whole", font("black", 84), alpha=a)
    alpha_text(img, (100, 400), "conversation", font("black", 84), alpha=a)
    alpha_text(img, (100, 500), "in one picture", font("black", 84), fill=ACCENT, alpha=a)
    for i, s in enumerate(["Apertus writes the notes, code draws them:", "no number is invented.", "Nothing personal is kept."]):
        alpha_text(img, (102, 650 + i * 56), s, font("regular", 42), alpha=ease((t - 0.8 - 0.2 * i) / 0.6))
    return img.convert("RGB")


def scene_outro(t: float, length: float, pen: Track, tl: dict) -> Image.Image:
    img = bg(flat=True)
    k = ease(t / 0.8)
    pair = small_pair(pen.at(tl["pen"] + tl["tag"] - 1.8 + min(t, 1.7)), 420)
    pair = Image.blend(Image.new("RGB", pair.size, BLUE), pair, k)
    img.paste(pair, ((W - pair.width) // 2, 70))
    alpha_text(img, (W / 2, 520), "CS twins", font("black", 130), alpha=k, anchor="ma")
    alpha_text(img, (W / 2, 690), "Claris & Claus  ·  your health insurance, explained", font("semi", 50),
               alpha=ease((t - 0.4) / 0.6), anchor="ma")
    alpha_text(img, (W / 2, 810), "Prototype · Hack Apertus Basel 2026 · Powered by Apertus v1.5 (Swiss AI)",
               font("regular", 36), fill=(205, 222, 245), alpha=ease((t - 0.8) / 0.6), anchor="ma")
    alpha_text(img, (W / 2, 862), "Official sources · exact maths in code · no recommendations · no personal data",
               font("regular", 32), fill=(205, 222, 245), alpha=ease((t - 1.0) / 0.6), anchor="ma")
    fade = ease((t - (length - 1.0)) / 1.0)
    return Image.blend(img, Image.new("RGB", (W, H), (0, 0, 0)), fade) if fade > 0 else img


# --------------------------------------------------------------------------------- phone + app

PHONE_H = 960                         # screen height in the video
SCREEN_W = round(PHONE_H * 390 / 844)
BEZEL = 16
PHONE_X = 1180 - SCREEN_W // 2        # centre of the phone at x = 1180
PHONE_Y = (H - PHONE_H) // 2


def phone_layers() -> tuple[np.ndarray, np.ndarray]:
    """Background with the phone body drawn in, plus the rounded mask of the screen."""
    img = bg().convert("RGBA")
    x0, y0 = PHONE_X - BEZEL, PHONE_Y - BEZEL
    x1, y1 = PHONE_X + SCREEN_W + BEZEL, PHONE_Y + PHONE_H + BEZEL
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((x0 + 10, y0 + 24, x1 + 10, y1 + 24), radius=70, fill=(0, 10, 40, 140))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(28)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x0 - 3, y0 - 3, x1 + 3, y1 + 3), radius=68, fill=(70, 80, 95))
    d.rounded_rectangle((x0, y0, x1, y1), radius=64, fill=(14, 16, 20))
    for yy, hh in ((y0 + 170, 70), (y0 + 260, 70)):                  # volume buttons
        d.rounded_rectangle((x0 - 7, yy, x0 - 2, yy + hh), radius=2, fill=(70, 80, 95))
    d.rounded_rectangle((x1 + 2, y0 + 220, x1 + 7, y0 + 330), radius=2, fill=(70, 80, 95))
    mask = Image.new("L", (SCREEN_W, PHONE_H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, SCREEN_W - 1, PHONE_H - 1), radius=50, fill=255)
    return np.array(img.convert("RGB")), (np.array(mask)[..., None] / 255.0)


def caption_layer(title: str, lines: list[str], step: str) -> np.ndarray:
    """Left-hand caption for the app scenes (RGBA)."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x, y = 110, 330
    d.text((x, y), step, font=font("bold", 34), fill=ACCENT + (255,))
    y += 62
    for line in wrap(d, title, font("black", 76), 800):
        d.text((x, y), line, font=font("black", 76), fill=WHITE + (255,))
        y += 92
    y += 22
    for s in lines:
        for line in wrap(d, s, font("regular", 40), 760):
            d.text((x, y), line, font=font("regular", 40), fill=(220, 232, 250, 255))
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
    "chat": ("Chat: ask in your own words", ["Swiss German, German, French, Italian or English.",
                                               "Claris answers from official sources."], "PRODUCT DEMO · CHAT"),
    "calc": ("Exact numbers, calculated in code", ["Franchise first, then 10 % Selbstbehalt.",
                                                    "Apertus explains, the code does the maths.",
                                                    "Sources one tap away."], "PRODUCT DEMO · CHAT"),
    "neutral": ("Neutral, never selling", ["No franchise or insurer is recommended.",
                                           "Instead: the factors, and the official comparison priminfo.admin.ch."],
                "PRODUCT DEMO · CHAT"),
    "call": ("Or just call Claris & Claus", ["Hands-free voice mode.", "Pick a voice: Claris or Claus."],
             "PRODUCT DEMO · CALL"),
    "speak": ("Speak Swiss German", ["“Mini Franchise isch 500 Franke …”", "Transcribed, understood, calculated",
                                     "and answered out loud."], "PRODUCT DEMO · CALL"),
    "summary": ("End the chat, keep the summary", ["One picture of the whole conversation."], "PRODUCT DEMO"),
}


def build_plan(cap: dict, max_call_answer: float) -> list[dict]:
    """App segments over the recording: [a, b] with a caption and a mode.
    mode None = real speed; ("len", L) = squeezed into L seconds (model waits); ("keep", K) = only the
    first K seconds, at real speed. Sound is kept wherever the recording plays at real speed."""
    m = dict(cap["marks"])
    mic = next((e["t"] for e in cap["events"] if e["ev"] == "mic"), m["mic"])
    m["spoken"] = min(m["asked_call"], mic + MIC_LEAD + audio_seconds(CALL_AUDIO) + 0.6)
    m["intro_typed"] = m["chat"] - 1.0
    seg = lambda a, b, c, mode=None: {"a": m[a], "b": m[b], "cap": c, "mode": mode}
    return [
        seg("intro", "chat", "chat", ("len", 4.5)),
        seg("chat", "type1", "chat", ("len", 2.5)),
        seg("type1", "ask1", "chat", ("len", 3.6)),
        seg("ask1", "wait1", "chat"),
        seg("wait1", "ans1", "chat", ("len", 1.8)),       # Apertus is thinking
        seg("ans1", "q2", "calc", ("keep", 11.5)),
        seg("q2", "wait2", "neutral", ("len", 2.4)),
        seg("wait2", "ans2", "neutral", ("len", 1.6)),
        seg("ans2", "chat_end", "neutral", ("keep", 5.5)),
        seg("chat_end", "call", "call", ("len", 3.0)),
        seg("call", "mic", "call", ("keep", 5.5)),
        seg("mic", "spoken", "speak"),                     # the question, spoken into the microphone
        seg("spoken", "ans_call", "speak", ("len", 1.8)),  # transcription + Apertus
        seg("ans_call", "call_end", "speak", ("keep", max_call_answer)),
        seg("summary", "sum_shown", "summary", ("len", 1.6)),
        seg("sum_shown", "end", "summary", ("keep", 5.0)),
    ]


def seg_len(s: dict) -> float:
    mode = s["mode"]
    if mode is None:
        return s["b"] - s["a"]
    return mode[1] if mode[0] == "len" else min(mode[1], s["b"] - s["a"])


def seg_src(s: dict, t_out: float) -> float:
    if s["mode"] and s["mode"][0] == "len":
        return lerp(s["a"], s["b"], min(1.0, max(0.0, (t_out - s["out"]) / s["mode"][1])))
    return s["a"] + (t_out - s["out"])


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


def compose(max_call_answer: float = 22.0) -> Path:
    cap = json.loads((BUILD / "capture.json").read_text())
    pj = json.loads((BUILD / "pen.json").read_text())
    pen = Track(BUILD / "pen", pj["frames"], pj["t0"])
    app = Track(BUILD / "frames", cap["frames"], 0.0)
    tl = title_timeline()
    plan = build_plan(cap, max_call_answer)

    T_CS, T_PEN, T_TAG = 10.0, tl["pen"], tl["tag"]
    app0 = T_CS + T_PEN + T_TAG
    out_t = app0
    for s in plan:
        s["out"] = out_t
        out_t += seg_len(s)
    app_len = out_t - app0
    T_SUM, T_OUT = 6.0, 6.0
    total = app0 + app_len + T_SUM + T_OUT
    print(f"  titles {app0:.1f}s, app {app_len:.1f}s, end {T_SUM + T_OUT:.1f}s -> {total:.1f}s")

    # ---- soundtrack: (file, output start, offset in file, length)
    vo = {k: BUILD / "vo" / f"{k}.mp3" for k, _, _ in VO_LINES}
    v = tl["vlen"]
    sound = [(vo["hey_claris"], T_CS + tl["claris"], 0, v["hey_claris"]),
             (vo["hey_claus"], T_CS + tl["claus"], 0, v["hey_claus"])]
    for start, k in zip(tl["cues"], ("we_are", "help", "ask")):
        sound.append((vo[k], T_CS + T_PEN + start, 0, v[k]))
    real = [(s["a"], s["a"] + seg_len(s), s["out"]) for s in plan if not (s["mode"] and s["mode"][0] == "len")]
    for f, t0, off, length in audio_clips(cap):
        for a, b, o in real:
            lo, hi = max(t0, a), min(t0 + length, b)
            if hi - lo > 0.2:
                sound.append((f, o + (lo - a), off + (lo - t0), hi - lo))

    # ---- video
    phone_bg, mask = phone_layers()
    cap_layers = {k: caption_layer(*c) for k, c in CAPTIONS.items()}
    OUT.mkdir(parents=True, exist_ok=True)
    silent = BUILD / "video_silent.mp4"
    enc = subprocess.Popen([ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                            "-crf", "18", "-pix_fmt", "yuv420p", str(silent)], stdin=subprocess.PIPE)
    screens: dict[str, np.ndarray] = {}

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
        f = phone_bg.copy()
        scr = screen(seg_src(s, t)).astype(np.float32)
        region = f[PHONE_Y:PHONE_Y + PHONE_H, PHONE_X:PHONE_X + SCREEN_W].astype(np.float32)
        f[PHONE_Y:PHONE_Y + PHONE_H, PHONE_X:PHONE_X + SCREEN_W] = (scr * mask + region * (1 - mask)).astype(np.uint8)
        start, cur, prev = next(c for c in reversed(cap_at) if c[0] <= t)
        k = ease((t - start) / 0.5)
        if prev and k < 1:
            f = over(f, cap_layers[prev], 1 - k)
        return over(f, cap_layers[cur], k)

    def fade(a: np.ndarray, b: np.ndarray, k: float) -> np.ndarray:
        return (a.astype(np.float32) * (1 - k) + b.astype(np.float32) * k).astype(np.uint8)

    n = int(total * FPS)
    for i in range(n):
        t = i / FPS
        if t < T_CS:
            img = np.array(scene_cs(t))
        elif t < T_CS + T_PEN:
            img = np.array(scene_penguins(t - T_CS, pen, tl))
        elif t < app0:
            img = np.array(scene_tagline(t - T_CS - T_PEN, pen, tl))
        elif t < app0 + app_len:
            img = app_frame(t)
            if t - app0 < 0.6:
                img = fade(np.array(scene_tagline(T_TAG, pen, tl)), img, ease((t - app0) / 0.6))
        elif t < app0 + app_len + T_SUM:
            img = np.array(scene_summary(t - app0 - app_len, T_SUM))
            if t - app0 - app_len < 0.5:
                img = fade(app_frame(app0 + app_len - 0.01), img, ease((t - app0 - app_len) / 0.5))
        else:
            img = np.array(scene_outro(t - app0 - app_len - T_SUM, T_OUT, pen, tl))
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
    ap.add_argument("--max-call-answer", type=float, default=22.0, help="seconds of the spoken call answer to keep")
    a = ap.parse_args()
    BUILD.mkdir(parents=True, exist_ok=True)
    print("voice-over")
    make_voiceover()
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
