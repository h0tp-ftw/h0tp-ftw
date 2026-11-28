#!/usr/bin/env python3
"""Generate the Catppuccin terminal SVGs for the profile README.

v2 — humanized motion (architecture unchanged from v1):
  * per-keystroke intervals jittered ±22 ms, 9% chance of a 100-220 ms
    mid-word hesitation — constant intervals are the #1 machine tell
  * backspacing starts deliberate (58 ms) and accelerates to 30 ms,
    like a hand gaining confidence on the delete key
  * first word starts after a 0.9 s beat so recordings (and readers)
    catch the static intro before motion begins
  * seeded RNG -> reproducible renders

Run: python3 scripts/build_terminal_svg.py
"""
import html
import os
import random
import xml.dom.minidom as minidom

PALETTES = {
    "frappe": {
        "base": "#303446", "crust": "#232634", "surface": "#414559",
        "text": "#c6d0f5", "subtext": "#a5adce", "overlay": "#949cbb",
        "red": "#e78284", "green": "#a6d189", "yellow": "#e5c890",
        "blue": "#8caaee", "mauve": "#ca9ee6", "peach": "#ef9f76",
    },
    "latte": {
        "base": "#eff1f5", "crust": "#dce0e8", "surface": "#ccd0da",
        "text": "#4c4f69", "subtext": "#6c6f85", "overlay": "#8c8fa1",
        "red": "#d20f39", "green": "#40a02b", "yellow": "#df8e1d",
        "blue": "#1e66f5", "mauve": "#8839ef", "peach": "#fe640b",
    },
}

ROTATING_WORDS = [
    "unpaid", "unknown", "overworked", "broke",
    "caffeinated", "sleep-deprived", "passionate", "dedicated",
]
STATUS_PREFIX = "Just another "
STATUS_SUFFIX = "FOSS developer"

# --- humanized timing (seconds) ---
rng = random.Random(0xC0FFEE)
INITIAL_DELAY = 0.9
CHAR_TYPE = 0.082
TYPE_JITTER = 0.022
HESITATE_P = 0.09
HESITATE_LO, HESITATE_HI = 0.10, 0.22
CHAR_ERASE0 = 0.058
CHAR_ERASE_MIN = 0.030
ERASE_DECAY = 0.94
HOLD = 1.6
GAP = 0.5


def prompt():
    return [("h0tp", "green"), ("@", "subtext"), ("portfolio", "blue"),
            (":", "subtext"), ("~", "peach"), ("$", "subtext")]


INTRO_LINES = [
    prompt() + [(" whoami", "text")],
    [("FOSS developer and AI enthusiast", "mauve")],
    prompt() + [(" cat skills.txt", "text")],
    [("Bioinformatics · Game Dev · RL & AI · Cybersecurity", "text")],
    prompt() + [(" cat status.txt", "text")],
]
STATUS_ROW = len(INTRO_LINES)

W, H = 760, 300
PAD_X = 28
BODY_TOP = 86
LINE_H = 33
FONT_SIZE = 17
CW = FONT_SIZE * 0.6
CUR_GAP = CW * 1.2
FONT = "'Fira Code', 'JetBrains Mono', 'Cascadia Code', 'Courier New', monospace"


def _type_times(n):
    """Cumulative per-char typing times with jitter + hesitations."""
    ts = [0.0]
    for _ in range(n):
        d = CHAR_TYPE + rng.uniform(-TYPE_JITTER, TYPE_JITTER)
        if rng.random() < HESITATE_P:
            d += rng.uniform(HESITATE_LO, HESITATE_HI)
        ts.append(ts[-1] + max(0.018, d))
    return ts


def _erase_times(n):
    """Backspace accelerates: 58 ms -> 30 ms per char."""
    ts = [0.0]
    d = CHAR_ERASE0
    for _ in range(n):
        ts.append(ts[-1] + d)
        d = max(CHAR_ERASE_MIN, d * ERASE_DECAY)
    return ts


def schedule():
    """Per-word (start, type_times, erase_times, width_px) + total CYCLE."""
    rows, t = [], INITIAL_DELAY
    for word in ROTATING_WORDS:
        n = len(word)
        tt, et = _type_times(n), _erase_times(n)
        rows.append((t, tt, et, n * CW))
        t += tt[-1] + HOLD + et[-1] + GAP
    return rows, t


def _anim(attr, pts, cycle, mode="linear"):
    dd = []
    for tt, vv in pts:
        if dd and abs(dd[-1][0] - tt) < 1e-9:
            dd[-1] = (tt, vv)
        else:
            dd.append((tt, vv))
    kt = ";".join(f"{min(1.0, tt / cycle):.4f}" for tt, _ in dd)
    vs = ";".join(f"{vv:.1f}" for _, vv in dd)
    return (f'<animate attributeName="{attr}" dur="{cycle:.2f}s" begin="0s" '
            f'repeatCount="indefinite" calcMode="{mode}" keyTimes="{kt}" '
            f'values="{vs}"/>')


def word_pts(start, tt, et, n):
    """Discrete per-char (time, revealed-width): type out, hold, erase back."""
    pts = [(start + t, k * CW) for k, t in enumerate(tt)]
    te = start + tt[-1] + HOLD
    pts += [(te + t, (n - m) * CW) for m, t in enumerate(et)]
    return pts


def build(theme):
    p = PALETTES[theme]
    rows, cycle = schedule()
    status_y = BODY_TOP + STATUS_ROW * LINE_H
    word_x = PAD_X + len(STATUS_PREFIX) * CW
    w0 = rows[0][3]

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" fill="none" font-family="{FONT}">'
    ]

    # ---- defs: shadow + one type/erase reveal clip per word
    out.append('<defs><filter id="sh" x="-8%" y="-8%" width="116%" height="124%">'
               '<feDropShadow dx="0" dy="6" stdDeviation="10" '
               'flood-color="#000000" flood-opacity="0.22"/></filter>')
    for i, (s, tt, et, wpx) in enumerate(rows):
        steps = word_pts(s, tt, et, len(ROTATING_WORDS[i]))
        pts = ([(0.0, 0)] if s > 0 else []) + steps + [(cycle, 0)]
        authored = round(wpx) if i == 0 else 0
        out.append(
            f'<clipPath id="clipW{i}"><rect x="{word_x:.0f}" '
            f'y="{status_y - 23}" width="{authored}" height="28" rx="2">'
            f'{_anim("width", pts, cycle, "discrete")}</rect></clipPath>'
        )
    out.append('</defs>')

    # ---- window chrome
    out.append(f'<rect x="8" y="8" width="{W - 16}" height="{H - 16}" rx="14" '
               f'fill="{p["base"]}" stroke="{p["surface"]}" stroke-width="1.5" '
               f'filter="url(#sh)"/>')
    out.append(f'<path d="M22,8 H{W - 22} A14,14 0 0 1 {W - 8},22 V48 H8 V22 '
               f'A14,14 0 0 1 22,8 Z" fill="{p["crust"]}"/>')
    for cx, col in [(30, "red"), (50, "yellow"), (70, "green")]:
        out.append(f'<circle cx="{cx}" cy="28" r="6" fill="{p[col]}"/>')
    out.append(f'<text x="{W / 2:.0f}" y="32" text-anchor="middle" '
               f'font-size="13" fill="{p["overlay"]}">h0tp@portfolio: ~</text>')

    # ---- intro lines (static)
    for i, segs in enumerate(INTRO_LINES):
        y = BODY_TOP + i * LINE_H
        out.append(f'<text x="{PAD_X}" y="{y}" font-size="{FONT_SIZE}" '
                   f'xml:space="preserve">')
        for text, key in segs:
            out.append(f'<tspan fill="{p[key]}">{html.escape(text)}</tspan>')
        out.append('</text>')

    # master edge timeline (drives cursor + suffix reflow)
    edge = []
    for i, (s, tt, et, wpx) in enumerate(rows):
        edge += word_pts(s, tt, et, len(ROTATING_WORDS[i]))
    if edge[0][0] > 1e-9:
        edge = [(0.0, 0)] + edge
    edge.append((cycle, 0))
    cur_pts = [(t, word_x + w + 1) for t, w in edge]
    suf_pts = [(t, word_x + w + CUR_GAP) for t, w in edge]

    # ---- status line: prefix, clipped words, reflowing suffix, cursor
    out.append(f'<text x="{PAD_X}" y="{status_y}" font-size="{FONT_SIZE}" '
               f'textLength="{len(STATUS_PREFIX) * CW:.1f}" lengthAdjust="spacingAndGlyphs" '
               f'xml:space="preserve"><tspan fill="{p["text"]}">'
               f'{html.escape(STATUS_PREFIX)}</tspan></text>')
    for i, word in enumerate(ROTATING_WORDS):
        out.append(
            f'<g clip-path="url(#clipW{i})"><text x="{word_x:.0f}" y="{status_y}" '
            f'font-size="{FONT_SIZE}" fill="{p["yellow"]}" '
            f'textLength="{len(word) * CW:.1f}" lengthAdjust="spacingAndGlyphs" '
            f'xml:space="preserve">{html.escape(word)}</text></g>'
        )
    out.append(
        f'<text y="{status_y}" font-size="{FONT_SIZE}" fill="{p["text"]}" '
        f'textLength="{len(STATUS_SUFFIX) * CW:.1f}" lengthAdjust="spacingAndGlyphs" '
        f'x="{word_x + w0 + CUR_GAP:.0f}">{html.escape(STATUS_SUFFIX)}'
        f'{_anim("x", suf_pts, cycle, "discrete")}</text>'
    )
    out.append(
        f'<text y="{status_y}" font-size="{FONT_SIZE}" fill="{p["text"]}" '
        f'x="{word_x + w0 + 1:.0f}">▌'
        f'<animate attributeName="opacity" values="1;1;0;0" '
        f'keyTimes="0;0.499;0.5;1" dur="1.06s" repeatCount="indefinite"/>'
        f'{_anim("x", cur_pts, cycle, "discrete")}</text>'
    )

    out.append('</svg>')
    return "".join(out)


def main():
    assets = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "assets"))
    os.makedirs(assets, exist_ok=True)
    _, cycle = schedule()
    for theme, fname in [("frappe", "terminal-frappe.svg"), ("latte", "terminal-latte.svg")]:
        svg = build(theme)
        minidom.parseString(svg)  # fail loudly on malformed XML
        path = os.path.join(assets, fname)
        with open(path, "w", encoding="utf-8") as f:
            f.write(svg + "\n")
        print(f"wrote {os.path.relpath(path, os.path.dirname(assets))} "
              f"({len(svg)} bytes, type/erase cycle {cycle:.1f}s)")


if __name__ == "__main__":
    main()
