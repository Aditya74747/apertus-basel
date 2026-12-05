"""Command line: css-voicebot ask | voice | calc | eval | ui | qr | check"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import ROOT

EVAL_FILE = ROOT / "eval" / "test_questions.jsonl"


def _print_answer(a) -> None:
    print(f"\n[intent: {a.intent} | lang: {a.lang} | llm: {a.used_llm}]\n")
    print(a.text)
    if a.sources and a.used_llm:
        print("\nQuellen:")
        for s in a.sources:
            print(f"  [Q{s['n']}] {s['citation']}")


def cmd_ask(args) -> None:
    from .pipeline import answer

    _print_answer(answer(args.question, k=args.k))


def cmd_voice(args) -> None:
    from .asr import transcribe
    from .pipeline import answer

    t = transcribe(args.audio, language=args.language)
    print(f"Transkript ({t.language}, p={t.language_probability:.2f}): {t.text}")
    _print_answer(answer(t.text))


def cmd_chat(args) -> None:
    """Multi-turn conversation in the terminal (one question per line; empty line or Ctrl-D ends)."""
    from .conversation import Conversation, respond

    conv = Conversation()
    interactive = sys.stdin.isatty()
    while True:
        try:
            q = input("Sie: " if interactive else "")
        except EOFError:
            break
        if not q.strip():
            break
        if not interactive:
            print(f"Sie: {q}")
        _print_answer(respond(conv, q))
        s = conv.slots
        print(f"  [gemerkt: Rechnung={s.bill} Franchise={s.franchise} schon bezahlt={s.franchise_used_before} "
              f"Person={s.person} | offen: {conv.pending}]\n")


def cmd_web(args) -> None:
    from .config import settings
    from .web import launch

    port = args.port or settings.port
    if args.share:  # public HTTPS link for phones (microphone needs HTTPS), via Gradio's share tunnel
        import secrets

        from gradio import networking

        from .qr import make_qr

        url = networking.setup_tunnel("127.0.0.1", port, secrets.token_urlsafe(32), None, None)
        print(f"Public link (changes on every start): {url}")
        make_qr(url, ROOT / "demo_qr.png")
    launch(port=port)


def cmd_calc(args) -> None:
    from .calculator import split_bill

    s = split_bill(args.bill, args.franchise, args.used, args.sb_paid, "child" if args.child else "adult")
    print("\n".join(s.steps()))


def cmd_eval(args) -> None:
    """Intent accuracy on the 10 challenge cases; with --answers also print full answers."""
    from .intents import classify

    rows = [json.loads(l) for l in EVAL_FILE.open(encoding="utf-8") if l.strip()]
    ok = 0
    for t in rows:
        got = classify(t["question"]).name
        ok += got == t["intent"]
        print(f"{t['id']:>2} {'OK ' if got == t['intent'] else 'XX '} expected={t['intent']:<26} got={got}")
        if args.answers:
            from .pipeline import answer

            _print_answer(answer(t["question"]))
            print("-" * 80)
    print(f"\nIntent accuracy: {ok}/{len(rows)}")


def _wer(ref: str, hyp: str) -> float:
    """Word error rate (lower-case, punctuation removed)."""
    import re

    r, h = (re.findall(r"\w+", s.lower()) for s in (ref, hyp))
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
    return d[len(h)] / max(1, len(r))


def cmd_asr_eval(args) -> None:
    """Transcribe the 10 test recordings, compare with the reference text, and check the intent.

    The reference is the Standard German / French wording in data_description.md; speakers talk
    dialect, so WER here is approximate. Fill in data/*.txt for exact transcripts.
    """
    import time

    from .asr import transcribe
    from .intents import classify

    rows = [json.loads(l) for l in EVAL_FILE.open(encoding="utf-8") if l.strip()]
    tot_wer, ok = 0.0, 0
    for t in rows:
        audio = ROOT / "data" / Path(t["audio"]).with_suffix(".wav").name
        t0 = time.perf_counter()
        tr = transcribe(audio, backend=args.backend)
        secs = time.perf_counter() - t0
        wer, intent = _wer(t["question"], tr.text), classify(tr.text).name
        tot_wer, ok = tot_wer + wer, ok + (intent == t["intent"])
        print(f"{t['id']:>2} {t['dialect']:<12} {tr.language:<4} WER {wer:5.1%}  {secs:5.1f}s  "
              f"intent {'OK' if intent == t['intent'] else 'XX'} ({intent})")
        if args.verbose:
            print(f"     {tr.text}\n")
    print(f"\n{args.backend or 'default'}: mean WER {tot_wer / len(rows):.1%}, intents {ok}/{len(rows)}")


def cmd_ui(args) -> None:
    from .app import launch

    launch(share=args.share, public_url=args.public_url)


def cmd_qr(args) -> None:
    from .qr import make_qr

    make_qr(args.url, args.out)


def cmd_check(args) -> None:
    from .config import settings
    from .llm import check

    rag = settings.rag_dir / settings.rag_file
    print(f"LLM_NAME={settings.llm_name}")
    print(f"RAG={rag} (exists: {rag.exists()})")
    print(check())


def main(argv: list[str] | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="css-voicebot", description=__doc__)
    sub = p.add_subparsers(required=True)

    a = sub.add_parser("ask", help="answer a text question")
    a.add_argument("question")
    a.add_argument("-k", type=int, default=None)
    a.set_defaults(func=cmd_ask)

    w = sub.add_parser("web", help="portal demo page with the embeddable assistant widget (needs: --extra ui)")
    w.add_argument("--port", type=int, default=None)
    w.add_argument("--share", action="store_true", help="public HTTPS link via Gradio's tunnel + QR code (demo_qr.png)")
    w.set_defaults(func=cmd_web)

    ch = sub.add_parser("chat", help="multi-turn conversation that remembers amounts between questions")
    ch.set_defaults(func=cmd_chat)

    v = sub.add_parser("voice", help="transcribe an audio file, then answer")
    v.add_argument("audio", type=Path)
    v.add_argument("--language", default=None, help="de/fr/it; default: auto-detect")
    v.set_defaults(func=cmd_voice)

    c = sub.add_parser("calc", help="split a bill into Franchise / Selbstbehalt / insurer")
    c.add_argument("--bill", type=float, required=True)
    c.add_argument("--franchise", type=float, required=True)
    c.add_argument("--used", type=float, default=0.0, help="Franchise already paid this year")
    c.add_argument("--sb-paid", type=float, default=0.0, help="Selbstbehalt already paid this year")
    c.add_argument("--child", action="store_true")
    c.set_defaults(func=cmd_calc)

    e = sub.add_parser("eval", help="run the 10 challenge test questions")
    e.add_argument("--answers", action="store_true", help="also generate full answers")
    e.set_defaults(func=cmd_eval)

    s = sub.add_parser("asr-eval", help="speech recognition quality on the 10 test recordings")
    s.add_argument("--backend", choices=["whisper", "elevenlabs"], default=None)
    s.add_argument("-v", "--verbose", action="store_true", help="print the transcripts")
    s.set_defaults(func=cmd_asr_eval)

    u = sub.add_parser("ui", help="start the browser demo (needs: uv sync --extra ui)")
    u.add_argument("--share", action="store_true", help="public HTTPS link via Gradio + QR code")
    u.add_argument("--public-url", default=None, help="URL of your own tunnel/host, for the QR code")
    u.set_defaults(func=cmd_ui)

    r = sub.add_parser("qr", help="make a QR code for a URL")
    r.add_argument("url")
    r.add_argument("--out", type=Path, default=ROOT / "demo_qr.png")
    r.set_defaults(func=cmd_qr)

    k = sub.add_parser("check", help="test the Apertus endpoint from .env")
    k.set_defaults(func=cmd_check)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
