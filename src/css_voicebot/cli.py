"""Command line: css-voicebot ask | voice | calc | eval | ui"""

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


def cmd_ui(args) -> None:
    from .app import launch

    launch(share=False)


def main(argv: list[str] | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="css-voicebot", description=__doc__)
    sub = p.add_subparsers(required=True)

    a = sub.add_parser("ask", help="answer a text question")
    a.add_argument("question")
    a.add_argument("-k", type=int, default=None)
    a.set_defaults(func=cmd_ask)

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

    u = sub.add_parser("ui", help="start the browser demo (needs: uv sync --extra ui)")
    u.set_defaults(func=cmd_ui)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
