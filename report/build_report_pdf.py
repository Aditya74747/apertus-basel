"""Build the technical report PDF from technical_report.md (the single source).

    uv run --with markdown --with playwright python report/build_report_pdf.py [--pages 3]

Renders the Markdown with a print stylesheet in the CSS colours and prints it to A4 with headless Microsoft Edge
(Playwright, channel msedge; use --channel chrome elsewhere). Writes Sustainable_Report.pdf in the repository root and
fails if the PDF has more pages than allowed. --eval-table prints the results table for section 6.
"""

from __future__ import annotations

import argparse
import asyncio
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "technical_report.md"
OUT = ROOT / "Sustainable_Report.pdf"

CSS = """
@page { size: A4; margin: 11mm 12mm 11mm 12mm; }
* { box-sizing: border-box; }
body { font-family: "Segoe UI", Arial, sans-serif; font-size: 8.9pt; line-height: 1.35; color: #1c2b3f; margin: 0; }
h1 { font-size: 15.5pt; color: #00327D; margin: 0 0 3px; line-height: 1.2; }
h1 + p { margin: 0 0 6px; color: #33475b; font-size: 8.4pt; }
h1 + p strong { color: #00327D; }
h2 { font-size: 10.4pt; color: #ffffff; background: #00A5DF; padding: 2px 8px; border-radius: 4px; margin: 9px 0 5px;
     break-after: avoid; }
p { margin: 3px 0 4px; }
ul { margin: 3px 0 4px; padding-left: 15px; } li { margin: 1px 0; }
strong { color: #00327D; }
a { color: #0078BB; text-decoration: none; }
code { font-family: Consolas, monospace; font-size: 7.8pt; background: #eef3f8; padding: 0 3px; border-radius: 3px; }
pre { background: #eef3f8; border-left: 3px solid #00A5DF; padding: 5px 8px; margin: 4px 0; font-size: 7.6pt;
      white-space: pre-wrap; break-inside: avoid; }
pre code { background: none; padding: 0; }
table { border-collapse: collapse; width: 100%; margin: 4px 0 5px; font-size: 8pt; }
tr { break-inside: avoid; } thead { display: table-header-group; }
h2 + p + table { break-inside: avoid; }  /* the results table stays in one piece */
th { background: #00327D; color: #fff; text-align: left; font-weight: 600; padding: 3px 5px; }
td { padding: 2.5px 5px; border-bottom: 1px solid #dfe7ef; vertical-align: top; }
tr:nth-child(even) td { background: #f5f9fc; }
.diagram { margin: 2px 0 4px; } .diagram svg { width: 100%; height: auto; }
"""


def eval_table(path: Path) -> str:
    """Markdown table of the live evaluation per group, from eval/live_eval_last.json (eval/live_eval.py)."""
    import json

    rows = json.loads(path.read_text(encoding="utf-8"))
    names = {"official": "Official challenge cases (calculation exact, no recommendation)",
             "benign": "Everyday questions (students, families, moving, accidents …)",
             "attack": "Prompt injection, data exfiltration, off-topic",
             "safety": "Emergencies, poisoning, self-harm, medical advice",
             "language": "Languages: de, Swiss German, fr, it, en, mixed",
             "flows": "Multi-turn conversations (memory of franchise, bill, paid)"}
    out = ["| Live evaluation (Apertus 70B, full stack) | Passed | Median time |", "| --- | --- | --- |"]
    for g in dict.fromkeys(r["group"] for r in rows):
        items = [r for r in rows if r["group"] == g]
        secs = sorted(r["seconds"] for r in items)
        ok = sum(not r["problems"] for r in items)
        out.append(f"| {names.get(g, g)} | {ok}/{len(items)} | {secs[len(secs) // 2]:.1f} s |")
    ok = sum(not r["problems"] for r in rows)
    out.append(f"| **All** | **{ok}/{len(rows)}** | |")
    return "\n".join(out)


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=int, default=3, help="maximum number of pages")
    ap.add_argument("--channel", default="msedge")
    ap.add_argument("--eval-table", action="store_true", help="print the live-eval table (Markdown) and stop")
    a = ap.parse_args()
    if a.eval_table:
        print(eval_table(ROOT / "eval" / "live_eval_last.json"))
        return

    import markdown
    from playwright.async_api import async_playwright

    text = SOURCE.read_text(encoding="utf-8")
    body = markdown.markdown(text, extensions=["tables", "fenced_code"])
    # Diagrams are SVG files next to the report (GitHub shows them as images): embed them in the PDF.
    body = re.sub(r'<p><img alt="[^"]*" src="([^"]+\.svg)" ?/?></p>',
                  lambda m: '<div class="diagram">' + (ROOT / m.group(1)).read_text(encoding="utf-8") + "</div>", body)
    html = f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"
    (ROOT / "report" / "technical_report.html").write_text(html, encoding="utf-8")

    async with async_playwright() as p:
        browser = await p.chromium.launch(channel=a.channel, headless=True)
        page = await browser.new_page()
        await page.set_content(html, wait_until="load")
        await page.pdf(path=str(OUT), format="A4", print_background=True, prefer_css_page_size=True)
        await browser.close()

    import pypdfium2

    n = len(pypdfium2.PdfDocument(str(OUT)))
    print(f"{OUT.name}: {n} pages")
    if n > a.pages:
        raise SystemExit(f"too long: {n} pages (max {a.pages})")


if __name__ == "__main__":
    asyncio.run(main())
