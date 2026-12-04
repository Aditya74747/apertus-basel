"""Styles for the app-like demo UI (phone frame, home sheet, chat) and the answer card."""

APP_CSS = r"""
/* ---------- App frame: looks like a phone app on phones AND on desktop ---------- */
:root {--navy: #13286b; --blue: #0067ac; --cyan: #00a3e0; --grey: #f4f6f9; --line: #e6e9ef;}
body, .gradio-container {background: #e9edf3 !important;}
.gradio-container {max-width: 100% !important; padding: 0 !important;}
footer {display: none !important;}
#phone {max-width: 430px; margin: 0 auto; background: #fff !important; min-height: 100vh;
  font-family: "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; color: var(--navy);
  display: flex; flex-direction: column; gap: 0 !important; padding: 0 !important; border: none !important;}
@media (min-width: 600px) {  /* desktop: show it inside a phone */
  #phone {margin: 28px auto; min-height: 860px; max-height: 92vh; border-radius: 44px !important;
    border: 12px solid #111827 !important; box-shadow: 0 30px 80px #0f172a55; overflow: hidden;}
  #chat {max-height: calc(92vh - 24px); overflow-y: auto;}
}
#phone .block, #phone .form {border: none !important; box-shadow: none !important; background: transparent !important;}
.proto {background: #fff7e6; color: #8a5a00 !important; font-size: 12px; text-align: center; padding: 6px 10px;}
/* home screen */
#home {background: #fff; min-height: 760px; position: relative; padding: 0 !important;}
.home-top {display: flex; justify-content: flex-end; padding: 18px 22px 0;}
.qmark {width: 34px; height: 34px; border: 2px solid var(--navy); border-radius: 50%; display: flex;
  align-items: center; justify-content: center; font-weight: 700; color: var(--navy);}
.home-hero {text-align: center; padding: 30px 26px 10px;}
.home-hero .mark {font-size: 54px;}
.home-hero h1 {font-weight: 400 !important; font-size: 30px !important; color: var(--navy) !important; margin: 14px 0 6px !important;}
.home-hero p {color: #51607e !important; font-size: 15px; margin: 0;}
.sheet {margin: 26px 16px 8px; border-radius: 14px; background: #fff; box-shadow: 0 6px 28px #0f172a24;
  overflow: hidden; border: 1px solid var(--line);}
.sheet h2 {font-size: 21px !important; font-weight: 500 !important; color: var(--navy) !important;
  padding: 20px 20px 16px !important; margin: 0 !important; border-bottom: 1px solid var(--line);}
.row {display: flex; align-items: center; padding: 15px 20px; border-bottom: 1px solid var(--line);
  text-decoration: none !important; color: var(--navy) !important;}
.row .t {font-size: 17px; color: var(--navy);} .row .t small {font-size: 13px; color: #51607e;}
.row .s {font-size: 15px; color: #51607e; margin-top: 3px;} .row .chev {margin-left: auto; font-size: 22px; color: var(--navy);}
#ai-row {margin: -9px 16px 0 !important; border-radius: 0 0 14px 14px !important; background: #f0f7ff !important;
  border: 1px solid var(--line) !important; border-top: none !important; color: var(--navy) !important;
  text-align: left !important; justify-content: flex-start !important; padding: 16px 20px !important;
  font-size: 17px !important; font-weight: 600 !important; box-shadow: 0 10px 24px #0f172a1a !important;}
#ai-row:hover {background: #e3f0ff !important;}
.home-note {font-size: 12px; color: #6b7894 !important; text-align: center; padding: 16px 26px;}
/* chat screen */
#chat {background: var(--grey) !important; padding: 0 !important; gap: 0 !important;}
#chat-head {background: #fff !important; border-bottom: 1px solid var(--line) !important; padding: 10px 12px !important;
  position: sticky; top: 0; z-index: 5; align-items: center !important; flex-wrap: nowrap !important;}
#back {max-width: 44px !important; min-width: 44px !important; font-size: 26px !important; background: transparent !important;
  color: var(--navy) !important; border: none !important; box-shadow: none !important; padding: 0 !important;}
.head-title {font-weight: 600; font-size: 17px; color: var(--navy);} .head-sub {font-size: 12px; color: #6b7894;}
.avatar {width: 34px; height: 34px; border-radius: 50%; background: linear-gradient(135deg, #2e3a8f, var(--blue));
  color: #fff; display: inline-flex; align-items: center; justify-content: center; font-size: 14px; font-weight: 700;
  margin-right: 8px; flex: none;}
#chatlog {padding: 12px 12px 4px !important;}
.msg {margin: 10px 0; display: flex;}
.msg.user {justify-content: flex-end;}
.msg.user .bubble {background: linear-gradient(90deg, #2e3a8f, var(--blue)); color: #fff !important;
  border-radius: 18px 18px 4px 18px; padding: 10px 14px; max-width: 82%; font-size: 15px; line-height: 1.45;}
.msg.user .bubble small {display: block; opacity: .8; font-size: 11px; margin-top: 3px; color: #fff !important;}
.msg.bot {flex-direction: column;}
.msg.bot .card {border-radius: 4px 18px 18px 18px;}
.welcome {background: #fff; border-radius: 4px 18px 18px 18px; padding: 14px 16px; color: var(--navy);
  font-size: 15px; line-height: 1.5; border: 1px solid var(--line);}
.welcome b {color: var(--navy);}
#chips {padding: 2px 12px !important; gap: 6px !important;}
#chips button, .followups button {background: #fff !important; color: var(--blue) !important;
  border: 1px solid #b9d3ec !important; border-radius: 999px !important; font-size: 13px !important;
  text-align: left !important; justify-content: flex-start !important; box-shadow: none !important;}
#composer {background: #fff !important; border-top: 1px solid var(--line) !important; padding: 10px 12px !important;
  position: sticky; bottom: 0; z-index: 5; align-items: flex-end !important; flex-wrap: nowrap !important;}
#composer textarea {border-radius: 22px !important; background: var(--grey) !important; border: 1px solid var(--line) !important;
  color: var(--navy) !important; font-size: 15px !important; padding: 10px 14px !important;}
#send {max-width: 52px !important; min-width: 52px !important; height: 44px; border-radius: 999px !important;
  background: linear-gradient(90deg, #2e3a8f, var(--blue)) !important; color: #fff !important; border: none !important;
  font-size: 18px !important;}
#tools {background: #fff !important; padding: 0 12px 10px !important;}
#tools .label-wrap, #tools button.label-wrap {color: var(--navy) !important;}
.visual svg {box-shadow: 0 2px 10px #0000000f !important;}
"""

CARD_CSS = r"""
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
.seg.franchise, .dot.franchise {background: #b45309;} .seg.sb, .dot.sb {background: #b91c1c;}
.seg.insurer, .dot.insurer {background: #047857;}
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
/* Dark mode: Gradio makes text light, but the card stays white. Pin every colour inside the card
   so it is readable in light and dark mode alike (white text on white was unreadable). */
.card {background: #ffffff !important; color-scheme: light;}
.card, .card :is(p, li, ul, ol, td, th, strong, b, em, div, span, a, h1, h2, h3) {color: #1f2937 !important;}
.card a {text-decoration: none !important;}
.card .muted, .card .foot, .card .docnote, .card .src .muted {color: #6b7280 !important;}
.card :is(.cite, .srcn, .step .num, .seg, .seg *) {color: #ffffff !important;}
.card .badge.blue {color: #1e40af !important;} .card .badge.green {color: #166534 !important;}
.card .badge.amber {color: #92400e !important;} .card .badge.violet {color: #5b21b6 !important;}
.card .badge.slate {color: #334155 !important;} .card .badge.red {color: #991b1b !important;}
.card .badge.lang {color: #4b5563 !important;}
.card .kind.law {color: #5b21b6 !important;} .card .kind.federal {color: #991b1b !important;}
.card .kind.insurer {color: #1e40af !important;} .card .kind.curated {color: #166534 !important;}
.card .kind.example {color: #92400e !important;} .card .kind.ombud {color: #334155 !important;}
.card .check.ok {color: #166534 !important;} .card .check.bad {color: #991b1b !important;}
.card .step, .card .docnote {background: #f8fafc !important;}
.card .src {background: #ffffff !important; border-color: #e5e7eb !important;}
.card .src:hover {background: #f1f5f9 !important;}
.card .billview :is(th, td) {border-color: #f1f5f9 !important; background: transparent !important;}
.card .answer li::marker {color: #2563eb !important;}
"""

POLISH_CSS = r"""
/* polish */
/* On Hugging Face Spaces an injected link style (padding 2px 8px, no border) overrides the rows and
   the help icon, so these are pinned. */
.sheet a.row {padding: 15px 20px !important; border-bottom: 1px solid #e6e9ef !important; margin: 0 !important;
  border-radius: 0 !important; display: flex !important;}
.sheet a.row:last-child {border-bottom: none !important;}
.sheet {border: 1px solid #e6e9ef !important;}
.qmark {border: 2px solid #13286b !important; width: 34px !important; height: 34px !important; border-radius: 50% !important;}
.row, .row * {text-align: left !important;}
.row > div {flex: 1;}
#ai-row {width: calc(100% - 56px) !important; box-sizing: border-box; margin: -9px 28px 0 !important;
  min-height: 58px;}
.msg.user {scroll-margin-top: 96px;}
"""

CSS = APP_CSS + CARD_CSS + POLISH_CSS


# Injected as a plain <style> in <head>: Gradio rewrites selectors in custom CSS, which breaks rules
# that must reach its own wrapper elements (the 16px/32px padding around the app on phones).
HEAD_STYLE = """<style>
@media (max-width: 599px) {
  .gradio-container > .main, .gradio-container .main.fillable, .gradio-container .wrap,
  .gradio-container .contain {padding: 0 !important; margin: 0 !important; max-width: 100% !important;}
  #phone {max-width: 100% !important;}
}
/* The app is always light (like the insurer's app). Gradio's dark mode otherwise turns all text light on our
   white surfaces (measured contrast 1.1:1). Override Gradio's theme variables inside the app area ... */
#phone, .dark #phone {
  color-scheme: light; color: #13286b;
  --body-text-color: #1f2937; --body-text-color-subdued: #4b5563; --block-label-text-color: #4b5563;
  --block-title-text-color: #1f2937; --block-info-text-color: #4b5563; --input-placeholder-color: #6b7280;
  --background-fill-primary: #ffffff; --background-fill-secondary: #f4f6f9; --block-background-fill: #ffffff;
  --input-background-fill: #f4f6f9; --input-background-fill-focus: #ffffff; --border-color-primary: #e5e7eb;
  --block-border-color: #e5e7eb; --button-secondary-background-fill: #ffffff; --button-secondary-text-color: #0067ac;
  --checkbox-background-color: #ffffff; --slider-color: #0067ac; --link-text-color: #1d4ed8;
  --color-accent-soft: #e0ecf8; --neutral-50: #f9fafb; --neutral-100: #f3f4f6; --neutral-200: #e5e7eb;
  --neutral-700: #374151; --neutral-800: #1f2937; --neutral-900: #111827;
}
/* ... and pin the colours of our own elements (measured WCAG AA, 4.5:1 for normal text). */
#phone .qmark, #phone .home-hero h1, #phone .sheet h2, #phone .row .t, #phone .chev, #phone .head-title,
#phone .welcome, #phone .welcome *, #phone .home-hero .mark {color: #13286b !important;}
#phone .home-hero p, #phone .row .s, #phone .row small, #phone .head-sub {color: #4b5563 !important;}
#phone .home-note {color: #4b5563 !important;}
#phone .proto {color: #6b4400 !important; background: #fff4d6 !important;}
#phone .avatar {color: #ffffff !important;}
#phone .msg.user .bubble, #phone .msg.user .bubble * {color: #ffffff !important;}
#phone .visual .dl {color: #1d4ed8 !important;}
#phone #composer textarea {color: #13286b !important; background: #f4f6f9 !important;}
#phone #composer textarea::placeholder {color: #6b7280 !important;}
#phone #tools, #phone #tools .label-wrap, #phone #tools label, #phone #tools span, #phone #tools p {color: #1f2937 !important;}
#phone #tools .card :is(.step .num, .seg, .seg *, .cite, .srcn) {color: #ffffff !important;}  /* white on coloured chips */
#phone #chips button, #phone .followups button {color: #0b4f8a !important; background: #ffffff !important;}
#phone .card .outro {margin-top: 12px; padding: 10px 12px; border-radius: 12px; background: #eef6ff !important;
  border: 1px dashed #93c5fd;}
#phone .card .outro, #phone .card .outro * {color: #13286b !important;}
#phone .app-primary {background: linear-gradient(90deg, #2e3a8f, #0067ac) !important; color: #ffffff !important;
  border: none !important;}
</style>"""
