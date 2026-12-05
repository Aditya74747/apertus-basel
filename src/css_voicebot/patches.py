"""Illustration patches for the sketchnote board: small hand-made SVG drawings in one sticker style.

Every patch is drawn in a 64 x 64 box with the same navy ink outline and the CSS palette, so a board
always looks like one set. They were drawn for this project (no third-party artwork, no licence to track).
Apertus picks a patch by name; unknown names fall back to the light bulb.
"""

from __future__ import annotations

BLUE, NAVY, SKY = "#00A5DF", "#0B3C5D", "#D6F1FB"
YELLOW, GOLD, GREEN, PINK, RED, PAPER = "#FFD166", "#FFE29A", "#7BD389", "#FFB3C1", "#EF476F", "#FFFFFF"

# One drawing per name. Fills are set per shape; the ink outline comes from the wrapping <g>.
DRAW: dict[str, str] = {
    "money": (
        f'<path d="M8 42v7c0 3.3 7.2 6 16 6s16-2.7 16-6v-7" fill="{YELLOW}"/>'
        f'<ellipse cx="24" cy="42" rx="16" ry="6" fill="{GOLD}"/>'
        f'<path d="M8 31v7c0 3.3 7.2 6 16 6s16-2.7 16-6v-7" fill="{YELLOW}"/>'
        f'<ellipse cx="24" cy="31" rx="16" ry="6" fill="{GOLD}"/>'
        f'<circle cx="45" cy="22" r="13" fill="{YELLOW}"/><circle cx="45" cy="22" r="8" fill="{GOLD}"/>'
        f'<path d="M45 18v8M42 22h6" stroke-width="2.5"/>'),
    "bill": (
        f'<path d="M15 7h34v50l-5.7-3.5-5.6 3.5-5.7-3.5-5.6 3.5-5.7-3.5L15 57z" fill="{PAPER}"/>'
        f'<path d="M22 17h20M22 25h20M22 33h12"/><path d="M22 44h20" stroke="{BLUE}" stroke-width="4"/>'),
    "doctor": (
        f'<path d="M17 9v15a10 10 0 0 0 20 0V9" fill="none"/>'
        f'<path d="M27 34v7a11 11 0 0 0 22 0v-5" fill="none"/>'
        f'<circle cx="49" cy="31" r="6" fill="{BLUE}"/><circle cx="17" cy="8" r="3" fill="{NAVY}"/>'
        f'<circle cx="37" cy="8" r="3" fill="{NAVY}"/>'),
    "hospital": (
        f'<rect x="10" y="22" width="44" height="34" rx="3" fill="{PAPER}"/>'
        f'<rect x="23" y="6" width="18" height="18" rx="4" fill="{RED}"/>'
        f'<path d="M32 10v10M27 15h10" stroke="{PAPER}" stroke-width="3.5"/>'
        f'<rect x="16" y="29" width="8" height="7" rx="1.5" fill="{SKY}"/><rect x="40" y="29" width="8" height="7" rx="1.5" fill="{SKY}"/>'
        f'<path d="M27 56V43h10v13" fill="{SKY}"/>'),
    "calendar": (
        f'<rect x="9" y="13" width="46" height="43" rx="6" fill="{PAPER}"/>'
        f'<path d="M9 19a6 6 0 0 1 6-6h34a6 6 0 0 1 6 6v7H9z" fill="{BLUE}"/>'
        f'<path d="M21 8v10M43 8v10"/>'
        f'<circle cx="21" cy="36" r="2" fill="{NAVY}" stroke="none"/><circle cx="32" cy="36" r="2" fill="{NAVY}" stroke="none"/>'
        f'<circle cx="21" cy="46" r="2" fill="{NAVY}" stroke="none"/><circle cx="32" cy="46" r="2" fill="{NAVY}" stroke="none"/>'
        f'<circle cx="43" cy="41" r="6" fill="{YELLOW}"/>'),
    "shield": (
        f'<path d="M32 6l21 8v14c0 14-9 23-21 29C20 51 11 42 11 28V14z" fill="{BLUE}"/>'
        f'<path d="M22 31l7 7 13-14" stroke="{PAPER}" stroke-width="5" fill="none"/>'),
    "scale": (
        f'<path d="M32 9v42M20 55h24M12 17h40" fill="none"/>'
        f'<path d="M12 17L5 33M12 17l7 16M52 17l-7 16M52 17l7 16" stroke-width="2"/>'
        f'<path d="M4 33a8 5 0 0 0 16 0z" fill="{YELLOW}"/><path d="M44 33a8 5 0 0 0 16 0z" fill="{YELLOW}"/>'
        f'<circle cx="32" cy="9" r="3.5" fill="{BLUE}"/>'),
    "document": (
        f'<path d="M15 7h23l11 11v39H15z" fill="{PAPER}"/><path d="M38 7v11h11" fill="{SKY}"/>'
        f'<path d="M22 28h20M22 36h20M22 44h13"/>'),
    "law": (
        f'<path d="M14 10h32a6 6 0 0 1 0 12H14z" fill="{GOLD}"/>'
        f'<path d="M14 10v38a6 6 0 0 0 6 6h28V22" fill="{PAPER}"/><circle cx="14" cy="16" r="6" fill="{YELLOW}"/>'
        f'<path d="M23 32h18M23 40h18" />'),
    "idea": (
        f'<path d="M32 9a16 16 0 0 0-9 29c2 2 3 4 3 7h12c0-3 1-5 3-7A16 16 0 0 0 32 9z" fill="{YELLOW}"/>'
        f'<path d="M26 51h12M28 57h8"/><path d="M8 24h-4M60 24h-4M14 8l-3-3M50 8l3-3" stroke="{BLUE}"/>'),
    "warning": (
        f'<path d="M32 7l25 46H7z" fill="{YELLOW}"/><path d="M32 23v14"/>'
        f'<circle cx="32" cy="45" r="2.5" fill="{NAVY}" stroke="none"/>'),
    "phone": (
        f'<path d="M19 7l8 11-5 7c3 7 8 12 15 15l7-5 11 8-4 9c-24 2-45-19-43-43z" fill="{BLUE}"/>'
        f'<path d="M40 10a14 14 0 0 1 14 14M40 18a6 6 0 0 1 6 6" fill="none" stroke="{BLUE}"/>'),
    "person": (
        f'<circle cx="32" cy="21" r="11" fill="#FFD9B8"/>'
        f'<path d="M12 57c0-12 9-19 20-19s20 7 20 19z" fill="{BLUE}"/>'),
    "family": (
        f'<circle cx="20" cy="18" r="8" fill="#FFD9B8"/><circle cx="44" cy="18" r="8" fill="#FFD9B8"/>'
        f'<path d="M5 52c0-11 6-17 15-17s15 6 15 17z" fill="{BLUE}"/>'
        f'<path d="M29 52c0-11 6-17 15-17s15 6 15 17z" fill="{PINK}"/>'
        f'<circle cx="32" cy="38" r="6" fill="#FFD9B8"/><path d="M22 58c0-7 4-11 10-11s10 4 10 11z" fill="{YELLOW}"/>'),
    "child": (
        f'<circle cx="32" cy="24" r="10" fill="#FFD9B8"/><path d="M24 18c3-6 13-6 16 0" fill="{GOLD}"/>'
        f'<path d="M17 56c0-11 7-17 15-17s15 6 15 17z" fill="{YELLOW}"/>'),
    "pill": (
        f'<g transform="rotate(-40 32 32)"><rect x="10" y="21" width="44" height="22" rx="11" fill="{PAPER}"/>'
        f'<path d="M32 21h11a11 11 0 0 1 0 22H32z" fill="{RED}"/></g>'),
    "chart": (
        f'<rect x="12" y="36" width="10" height="19" rx="2" fill="{YELLOW}"/>'
        f'<rect x="27" y="24" width="10" height="31" rx="2" fill="{BLUE}"/>'
        f'<rect x="42" y="12" width="10" height="43" rx="2" fill="{GREEN}"/><path d="M7 56h50"/>'),
    "check": (
        f'<circle cx="32" cy="32" r="24" fill="{GREEN}"/>'
        f'<path d="M20 33l8 8 16-17" stroke="{PAPER}" stroke-width="5.5" fill="none"/>'),
    "question": (
        f'<path d="M9 12h46v32H31l-11 11V44H9z" fill="{PAPER}"/>'
        f'<path d="M26 22a6 6 0 1 1 8 6c-2 1-2 2-2 4" fill="none" stroke="{BLUE}" stroke-width="3.5"/>'
        f'<circle cx="32" cy="38" r="2.3" fill="{BLUE}" stroke="none"/>'),
    "swiss": (
        f'<rect x="11" y="11" width="42" height="42" rx="9" fill="#E5383B"/>'
        f'<path d="M32 21v22M21 32h22" stroke="{PAPER}" stroke-width="7" stroke-linecap="butt"/>'),
    "insurance": (
        f'<path d="M6 24L32 9l26 15z" fill="{BLUE}"/><path d="M10 51h44v6H10z" fill="{SKY}"/>'
        f'<path d="M16 28v20M27 28v20M37 28v20M48 28v20" stroke-width="4"/>'),
    "calculator": (
        f'<rect x="14" y="7" width="36" height="50" rx="6" fill="{PAPER}"/>'
        f'<rect x="20" y="13" width="24" height="11" rx="2" fill="{SKY}"/>'
        + "".join(f'<rect x="{x}" y="{y}" width="6" height="5" rx="1.5" fill="{BLUE if (x, y) == (38, 47) else NAVY}" stroke="none"/>'
                  for x in (20, 29, 38) for y in (31, 39, 47))),
    # Savings are kept in a penguin (our mascots), not a piggy bank: blue body, white belly, coin slot.
    "piggybank": (
        f'<ellipse cx="22" cy="58" rx="6" ry="3" fill="{SKY}"/><ellipse cx="42" cy="58" rx="6" ry="3" fill="{SKY}"/>'
        f'<path d="M14 36c-5 4-7 10-6 15 4-1 8-5 9-10" fill="{BLUE}"/><path d="M50 36c5 4 7 10 6 15-4-1-8-5-9-10" fill="{BLUE}"/>'
        f'<ellipse cx="32" cy="36" rx="19" ry="22" fill="{BLUE}"/>'
        f'<ellipse cx="32" cy="45" rx="11" ry="11" fill="{PAPER}"/>'
        f'<circle cx="25.5" cy="25" r="4.2" fill="{PAPER}" stroke-width="1.5"/><circle cx="38.5" cy="25" r="4.2" fill="{PAPER}" stroke-width="1.5"/>'
        f'<circle cx="26" cy="25.5" r="2" fill="{NAVY}" stroke="none"/><circle cx="38" cy="25.5" r="2" fill="{NAVY}" stroke="none"/>'
        f'<path d="M29 31h6l-3 4z" fill="{YELLOW}" stroke-width="1.5"/><path d="M28 18h8" stroke-width="3"/>'
        f'<circle cx="32" cy="7" r="5" fill="{YELLOW}"/>'),
    "clock": (
        f'<circle cx="32" cy="33" r="23" fill="{PAPER}"/><path d="M32 20v13l9 6" stroke="{BLUE}" stroke-width="4"/>'
        f'<path d="M12 12l6 5M52 12l-6 5"/>'),
    "lock": (
        f'<path d="M22 28v-8a10 10 0 0 1 20 0v8" fill="none" stroke-width="4"/>'
        f'<rect x="13" y="28" width="38" height="28" rx="6" fill="{YELLOW}"/>'
        f'<circle cx="32" cy="40" r="3.5" fill="{NAVY}"/><path d="M32 42v6"/>'),
    "search": (
        f'<circle cx="27" cy="27" r="17" fill="{SKY}"/><path d="M39 39l15 15" stroke-width="7"/>'
        f'<path d="M19 22a9 9 0 0 1 8-5" stroke="{PAPER}" stroke-width="3" fill="none"/>'),
    "percent": (
        f'<circle cx="32" cy="32" r="24" fill="{YELLOW}"/><path d="M22 43l20-22" stroke-width="4"/>'
        f'<circle cx="23" cy="23" r="5" fill="{PAPER}"/><circle cx="41" cy="41" r="5" fill="{PAPER}"/>'),
    "stop": (
        f'<path d="M22 7h20l15 15v20L42 57H22L7 42V22z" fill="{RED}"/>'
        f'<path d="M19 32h26" stroke="{PAPER}" stroke-width="6"/>'),
    "heart": f'<path d="M32 55S8 41 8 23a12 12 0 0 1 24-4 12 12 0 0 1 24 4c0 18-24 32-24 32z" fill="{PINK}"/>',
    "emergency": (
        f'<path d="M17 47V32a15 15 0 0 1 30 0v15z" fill="{RED}"/><rect x="11" y="47" width="42" height="9" rx="3" fill="{PAPER}"/>'
        f'<path d="M32 6v6M10 17l5 4M54 17l-5 4" stroke="{RED}"/><path d="M26 30a6 6 0 0 1 6-5" stroke="{PAPER}" fill="none"/>'),
    "poison": (
        f'<path d="M26 7h12v10l7 9v27a4 4 0 0 1-4 4H23a4 4 0 0 1-4-4V26l7-9z" fill="{GREEN}"/>'
        f'<path d="M26 34l12 12M38 34L26 46" stroke="{PAPER}" stroke-width="4"/>'),
    "talk": (
        f'<path d="M6 10h34v22H22l-8 8v-8H6z" fill="{PAPER}"/>'
        f'<path d="M26 28h32v20h-7v8l-8-8H26z" fill="{BLUE}"/>'
        f'<path d="M13 21h20" stroke="{BLUE}"/><path d="M33 38h18" stroke="{PAPER}"/>'),
    "handshake": (
        f'<path d="M4 26l12-8 10 4 8-4 10 2 16 6v12l-8 4-14 10-10-4-14-8-10-2z" fill="{GOLD}"/>'
        f'<path d="M26 22l-8 10 6 4 10-8M32 44l6 4M38 38l6 4M44 34l6 4" fill="none"/>'),
}

# The emoji Apertus used before map onto the drawings, so older content still gets a patch.
EMOJI = {
    "💰": "money", "🧾": "bill", "🩺": "doctor", "🏥": "hospital", "📅": "calendar", "🛡️": "shield",
    "⚖️": "scale", "📜": "law", "💡": "idea", "⚠️": "warning", "📞": "phone", "👤": "person",
    "👨‍👩‍👧": "family", "🧒": "child", "💊": "pill", "📊": "chart", "✅": "check", "❓": "question",
    "🇨🇭": "swiss", "🏛️": "insurance", "🧮": "calculator", "🐷": "piggybank", "🐧": "piggybank", "⏰": "clock", "🔒": "lock",
    "🔎": "search", "🤝": "handshake", "📄": "document", "💯": "percent", "🛑": "stop", "❤️": "heart",
    "🚨": "emergency", "🚑": "emergency", "🆘": "emergency", "☠️": "poison", "💬": "talk",
}

# Soft blob colour behind each patch, so neighbouring panels differ.
TINTS = ["#E3F6FD", "#FFF4D6", "#E6F7EA", "#FFE8EE"]


def patch_name(icon: str) -> str:
    icon = (icon or "").strip()
    return icon if icon in DRAW else EMOJI.get(icon, "idea")


def patch(icon: str, cx: float, cy: float, r: float, tint: str = TINTS[0]) -> str:
    """A round sticker patch: tinted disc with a white rim and soft shadow, the drawing on top."""
    s = 2 * r * 0.72 / 64  # the drawing fills ~72 % of the disc
    return (f'<circle cx="{cx:.0f}" cy="{cy + 3:.0f}" r="{r:.0f}" fill="{NAVY}" opacity="0.12"/>'
            f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="{r:.0f}" fill="{tint}" stroke="#fff" stroke-width="5"/>'
            f'<g transform="translate({cx - 32 * s:.1f} {cy - 32 * s:.1f}) scale({s:.3f})" stroke="{NAVY}" '
            f'stroke-width="3" stroke-linecap="round" stroke-linejoin="round" fill="none" filter="url(#hand)">'
            f'{DRAW[patch_name(icon)]}</g>')
