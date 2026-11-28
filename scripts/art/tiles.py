"""The static tiles: hero, terminal, pills, section labels, daily drivers, footer.

Every image keeps a small transparent margin (MX, MY) around its card, so tiles
placed side by side or stacked in the README get even gaps without any CSS.
"""
import math
import random

from .core import Doc, fit, measure, mix, n, readable, text_path, wrap
from . import sprites

TILE_W = 408          # two tiles side by side fit GitHub's README column (846px on a
WIDE_W = 816          # profile, ~830px on the repo page); a wide image spans both
MX, MY = 6, 3         # transparent margin inside each image -> 12px gaps between cards
RADIUS = 18


def hairline(doc):
    """The 1px edge every card shares (text colour at ~10%)."""
    return doc.p["text"], (0.12 if doc.dark else 0.14)


def card(doc, x, y, w, h, fill, radius=RADIUS, clip_id=None):
    """Card ground + optional clip path with the same shape."""
    if clip_id:
        doc.define(f'<clipPath id="{clip_id}"><rect x="{n(x)}" y="{n(y)}" width="{n(w)}" '
                   f'height="{n(h)}" rx="{radius}"/></clipPath>')
    doc.add(f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{radius}" fill="{fill}"/>')


def card_edge(doc, x, y, w, h, radius=RADIUS):
    """Hairline border, drawn last so nothing paints over it."""
    colour, alpha = hairline(doc)
    doc.add(f'<rect x="{n(x + 0.5)}" y="{n(y + 0.5)}" width="{n(w - 1)}" height="{n(h - 1)}" '
            f'rx="{n(radius - 0.5)}" stroke="{colour}" stroke-opacity="{alpha}"/>')


# ---------------------------------------------------------------- silk veils

def _wave(x0, x1, y0, slope, comps, step=30):
    """Sample y0 + slope*x + sum(A*sin(2pi*x/L + phase)); return a smooth cubic path."""
    pts = []
    x = x0
    while True:                                   # always reaches (or passes) x1
        pts.append((x, y0 + slope * x + sum(a * math.sin(2 * math.pi * x / wl + ph) for a, wl, ph in comps)))
        if x >= x1:
            break
        x += step
    d = f"M{n(pts[0][0])} {n(pts[0][1])}"
    for i in range(len(pts) - 1):                 # Catmull-Rom -> cubic Bezier
        p0 = pts[max(i - 1, 0)]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[min(i + 2, len(pts) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f"C{n(c1[0])} {n(c1[1])} {n(c2[0])} {n(c2[1])} {n(p2[0])} {n(p2[1])}"
    return d, min(p[1] for p in pts)


# Back to front. Each veil: a body that fades out below its crest, and a soft band of
# light that hugs the crest (a few wide, faint strokes clipped to the veil's own shape).
#   tone, body alpha (dark, light), crest alpha (dark, light), y at the left edge
#   (fraction of the height), slope (px per px), waves (amplitude, wavelength, phase),
#   fade span, drift in px, seconds per drift
VEILS = [
    ("lavender", (0.13, 0.22), (0.10, 0.30), 0.30, -0.17, [(16, 520, 1.2), (5, 190, 0.4)], 150, 40, 53),
    ("blue",     (0.24, 0.20), (0.20, 0.34), 0.26, 0.13, [(22, 610, 4.4), (7, 230, 1.9)], 190, -52, 41),
    ("teal",     (0.15, 0.14), (0.13, 0.30), 0.58, -0.20, [(14, 480, 0.2), (5, 170, 3.0)], 120, 36, 59),
    ("mauve",    (0.27, 0.16), (0.22, 0.36), 0.98, -0.40, [(20, 560, 3.6), (6, 210, 5.0)], 180, -44, 47),
    ("pink",     (0.20, 0.15), (0.16, 0.30), 0.83, 0.18, [(15, 430, 1.1), (5, 150, 2.2)], 140, 48, 37),
]
# (stroke width, share of the crest alpha): faint strokes laid just below the crest, widest
# first; together they make a band of light with no visible steps
GLOW = tuple((round(54 * 0.72 ** i, 1), 0.12 + 0.02 * i) for i in range(9))
# An SVG inside <img> repaints whole whenever anything in it changes, so all motion in the
# hero happens on one 4-per-second beat: the veils step on it, and so does Clawd.
VEIL_FPS = 4


def veil_overhang():
    """How far each veil extends past the card on both sides."""
    return max(abs(v[7]) for v in VEILS) + GLOW[0][0] / 2 + 20


def silk(doc, x, y, w, h, clip_id, animate=True):
    """The site's 'silk veils' backdrop rebuilt from five gradient-filled waves that
    drift sideways very slowly, in steps (see VEIL_FPS)."""
    p = doc.p
    if doc.dark:
        ground = mix(p["crust"], p["mauve"], 0.04)
        stops = [(0, ground), (0.4, mix(p["mantle"], p["mauve"], 0.03)), (1, p["crust"])]
    else:
        stops = [(0, mix("#ffffff", p["base"], 0.45)), (1, p["base"])]
    gid = doc.uid("s")
    doc.define(f'<linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
               + "".join(f'<stop offset="{n(o)}" stop-color="{c}"/>' for o, c in stops)
               + "</linearGradient>")
    doc.add(f'<g clip-path="url(#{clip_id})"><rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" fill="url(#{gid})"/>')
    # every veil is wider than the card by more than it ever travels (plus half the widest
    # glow stroke), so neither end can drift into view
    pad = veil_overhang()
    css = []
    li = 0 if doc.dark else 1
    for i, (tone, body_a, crest_a, fy, slope, comps, span, drift, secs) in enumerate(VEILS):
        d, top = _wave(-pad, w + pad, 0, slope, comps)
        d_closed = f"{d}V{n(h + 80)}H{n(-pad)}Z"
        vid, cid = doc.uid("v"), doc.uid("k")
        colour = p[tone]
        body = colour if doc.dark else mix(colour, "#ffffff", 0.25)
        crest = mix(colour, "#ffffff", 0.22 if doc.dark else 0.9)
        doc.define(f'<linearGradient id="{vid}" gradientUnits="userSpaceOnUse" x1="0" y1="{n(top)}" x2="0" y2="{n(top + span)}">'
                   f'<stop offset="0" stop-color="{body}" stop-opacity="{n(body_a[li])}"/>'
                   f'<stop offset="1" stop-color="{body}" stop-opacity="{n(body_a[li] * 0.12)}"/></linearGradient>'
                   f'<clipPath id="{cid}"><path d="{d_closed}"/></clipPath>')
        wid = doc.uid("w")
        doc.define(f'<path id="{wid}" d="{d}"/>')
        glow = "".join(f'<use xlink:href="#{wid}" stroke-width="{n(sw)}" stroke-opacity="{crest_a[li] * share:.3f}"/>' for sw, share in GLOW)
        doc.add(f'<g transform="translate({n(x)} {n(y + h * fy)})"><g class="v{i}">'
                f'<path d="{d_closed}" fill="url(#{vid})"/>'
                f'<g clip-path="url(#{cid})" stroke="{crest}">{glow}</g></g></g>')
        steps = max(2, int(secs * VEIL_FPS))
        css.append(f".v{i}{{animation:v{i} {secs}s steps({steps}) infinite alternate}}"
                   f"@keyframes v{i}{{to{{transform:translateX({drift}px)}}}}")
    # a few dust specks, like the site's backdrop
    rng = random.Random(11)
    specks = "".join(
        f'<circle cx="{n(x + rng.uniform(0.04, 0.96) * w)}" cy="{n(y + rng.uniform(0.05, 0.95) * h)}" '
        f'r="{n(rng.choice((0.7, 0.9, 1.2)))}" fill-opacity="{n(rng.uniform(0.15, 0.45))}"/>' for _ in range(14))
    doc.add(f'<g fill="{p["lavender"] if doc.dark else p["overlay0"]}">{specks}</g>')
    doc.add("</g>")
    if animate:
        doc.style("".join(css) + "@media (prefers-reduced-motion:reduce){"
                  + ",".join(f".v{i}" for i in range(len(VEILS))) + "{animation:none}}")


# ---------------------------------------------------------------- hero

def hero(theme, cfg):
    """'Hi, I'm h0tp' - the site's hero, as one tile."""
    W, H = TILE_W, 300
    doc = Doc(W, H, theme, f"Hi, I'm {cfg['name']} \u2014 {cfg['tagline']}")
    p = doc.p
    x0, y0, w, h = MX, MY, W - 2 * MX, H - 2 * MY
    card(doc, x0, y0, w, h, p["base"], 24, clip_id="c")
    silk(doc, x0, y0, w, h, "c")
    px = x0 + 28

    # identity chip: ~/h0tp-ftw  ·  portfolio & code
    soft = p["subtext1"] if doc.dark else doc.ink("subtext0")     # small secondary text
    cx = doc.text(px, y0 + 40, "~/", "mono-500", 12.5, p["mauve"] if doc.dark else doc.ink("blue"))
    cx = px + cx
    cx += doc.text(cx, y0 + 40, cfg["handle"], "mono-700", 12.5, p["text"])
    doc.text(cx + 12, y0 + 40, fit(cfg["role"], "mono-400", 12.5, x0 + w - 24 - cx - 12), "mono-400", 12.5, soft)

    # greeting + name
    doc.text(px - 1, y0 + 98, "Hi, I\u2019m", "outfit-500", 36, p["subtext1"], tracking=-0.02)
    unit = 4                                    # Clawd's pixel size: whole pixels stay crisp
    room = w - 56 - 18 - sprites.CLAWD_W * unit  # what is left for the name beside him
    size, name = 112, cfg["name"]
    while size > 56 and measure(name, "outfit-600", size) > room:
        size -= 2
    name = fit(name, "outfit-600", size, room)
    d, adv = text_path(name, "outfit-600")
    name_w = adv * size / 1000
    base_y = y0 + 194
    gid = "ng"
    doc.define(f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{n(-0.1 * adv)}" y1="0" x2="{n(adv)}" y2="{n(-adv * 0.176)}">'
               f'<stop offset="0" stop-color="{p["pink"]}"/><stop offset="0.41" stop-color="{p["mauve"]}"/>'
               f'<stop offset="1" stop-color="{p["blue"]}"/></linearGradient>')
    doc.add(f'<path transform="translate({n(px - 0.04 * size)} {n(base_y)}) scale({size / 1000:.4f})" d="{d}" fill="url(#{gid})"/>')

    # Clawd stands on the baseline, to the right of the name
    sprites.clawd(doc, round(px - 0.04 * size + name_w + 18), base_y - 9 * unit, unit)

    # lede (two lines), the flagship's name underlined like the link on the site
    lede_font, lede_size = "inter-400", 14.5
    lines = wrap(cfg["lede"], lede_font, lede_size, w - 56, max_lines=2)
    for i, line in enumerate(lines):
        ly = y0 + 246 + i * 21
        doc.text(px, ly, line, lede_font, lede_size, soft)
        mark = cfg.get("lede_mark")
        if mark and mark in line:
            mx0 = px + measure(line[:line.index(mark)], lede_font, lede_size)
            mw = measure(mark, lede_font, lede_size)
            doc.add(f'<rect x="{n(mx0)}" y="{n(ly + 3.5)}" width="{n(mw)}" height="1.5" rx="0.75" '
                    f'fill="{p["mauve"]}" fill-opacity="0.85"/>')
    card_edge(doc, x0, y0, w, h, 24)
    return doc.render()


# ---------------------------------------------------------------- terminal

# --- humanized timing (seconds) — h0tp's typing model, unchanged ---
#   * per-keystroke intervals jittered +-22 ms, 9% chance of a 100-220 ms
#     mid-word hesitation — constant intervals are the #1 machine tell
#   * backspacing starts deliberate (58 ms) and accelerates to 30 ms,
#     like a hand gaining confidence on the delete key
#   * seeded RNG -> reproducible renders
TYPING_SEED = 0xC0FFEE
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


def _type_times(rng, count):
    """Cumulative per-char typing times with jitter + hesitations."""
    ts = [0.0]
    for _ in range(count):
        d = CHAR_TYPE + rng.uniform(-TYPE_JITTER, TYPE_JITTER)
        if rng.random() < HESITATE_P:
            d += rng.uniform(HESITATE_LO, HESITATE_HI)
        ts.append(ts[-1] + max(0.018, d))
    return ts


def _erase_times(count):
    """Backspace accelerates: 58 ms -> 30 ms per char."""
    ts = [0.0]
    d = CHAR_ERASE0
    for _ in range(count):
        ts.append(ts[-1] + d)
        d = max(CHAR_ERASE_MIN, d * ERASE_DECAY)
    return ts


def typing_schedule(words):
    """Returns (steps, cycle): steps[i] = [(time, chars shown)] for word i.

    The loop is laid out so that it STARTS with the first word fully typed:
    hold -> erase -> type the next word -> ... -> retype the first word.
    A viewer that freezes the first frame (or shows no animation at all)
    therefore sees a complete sentence, never an empty prompt."""
    rng = random.Random(TYPING_SEED)
    raw, t = [], INITIAL_DELAY
    for word in words:
        count = len(word)
        tt, et = _type_times(rng, count), _erase_times(count)
        pts = [(t + dt, k) for k, dt in enumerate(tt)]
        erase_at = t + tt[-1] + HOLD
        pts += [(erase_at + dt, count - m) for m, dt in enumerate(et)]
        raw.append(pts)
        t += tt[-1] + HOLD + et[-1] + GAP
    cycle = t
    origin = raw[0][len(words[0])][0]          # the moment word 0 is complete
    steps = []
    for pts in raw:
        steps.append(sorted(((tm - origin) % cycle, k) for tm, k in pts))
    return steps, cycle


def _keyframes(name, points, cycle, fmt):
    """@keyframes for a value that jumps at the given times (used with step-end).
    points = [(seconds, value)], the first one at 0; the loop returns to it at 100%."""
    frames, last = [], None
    for tm, value in points:
        if value == last:
            continue
        last = value
        frames.append(f"{f'{100 * tm / cycle:.3f}'.rstrip('0').rstrip('.')}%{{{fmt(value)}}}")
    frames.append(f"100%{{{fmt(points[0][1])}}}")
    return f"@keyframes {name}{{{''.join(frames)}}}"


def terminal(theme, cfg):
    """The terminal tile: static intro, then 'Just another <word> FOSS developer'
    typed, held and erased word after word (stepped CSS, no script)."""
    W, H = TILE_W, 300
    t = cfg["terminal"]
    doc = Doc(W, H, theme, f"{t['title']} \u2014 {cfg['tagline']}")
    p = doc.p
    x0, y0, w, h = MX, MY, W - 2 * MX, H - 2 * MY
    bar = 38
    card(doc, x0, y0, w, h, p["base"], 16, clip_id="c")
    doc.add(f'<rect x="{x0}" y="{y0}" width="{w}" height="{bar}" fill="{p["crust"] if doc.dark else p["mantle"]}" clip-path="url(#c)"/>')
    colour, alpha = hairline(doc)
    doc.add(f'<rect x="{x0}" y="{y0 + bar - 0.5}" width="{w}" height="1" fill="{colour}" fill-opacity="{alpha}"/>')
    for i, tone in enumerate(("red", "yellow", "green")):
        doc.add(f'<circle cx="{x0 + 22 + i * 19}" cy="{n(y0 + bar / 2)}" r="5.5" fill="{p[tone]}"/>')
    bar_fill = p["crust"] if doc.dark else p["mantle"]
    doc.text(x0 + w / 2, y0 + bar / 2 + 4.2, fit(t["title"], "mono-400", 12, w - 160), "mono-400", 12,
             p["overlay2"] if doc.dark else doc.ink("overlay1", bar_fill), anchor="middle")

    # The longest line decides the type size: 12px when it fits (51 columns do), smaller
    # down to 10px for longer lines, and anything longer than that is cut with an ellipsis.
    words = t["words"]
    prompt_cols = len(t["user"]) + len(t["host"]) + 5
    font, margin, smallest = "mono-400", 14, 10.0
    most = int((w - 2 * margin) / (smallest * 0.6))

    def clip(text, room=most):
        return text if len(text) <= room else text[:max(1, room - 1)].rstrip() + "…"
    intro = [(clip(cmd, most - prompt_cols), clip(out), tone) for cmd, out, tone in t["intro"]]
    status_cmd = clip(t["status_cmd"], most - prompt_cols)
    cols = max([len(out) for _, out, _ in intro]
               + [len(t["prefix"]) + max(len(word) for word in words) + 2 + len(t["suffix"])]
               + [prompt_cols + len(cmd) for cmd in [c for c, _, _ in intro] + [status_cmd]])
    size = max(smallest, min(12.0, int((w - 2 * margin) / (cols * 0.6) * 100) / 100))
    cw = size * 0.6
    px = x0 + min(20, (w - cols * cw) / 2)
    dim = doc.ink("subtext0")
    prompt = [(t["user"], doc.ink("green")), ("@", dim), (t["host"], doc.ink("blue")),
              (":", dim), ("~", doc.ink("peach")), ("$", dim)]
    y = y0 + bar + 42
    step, gap = 28, 14
    for cmd, out, tone in intro:
        doc.runs(px, y, prompt + [(" " + cmd, p["text"])], size, font)
        y += step
        doc.text(px, y, out, font, size, doc.ink(tone if tone in p else "text"))
        y += step + gap
    doc.runs(px, y, prompt + [(" " + status_cmd, p["text"])], size, font)
    y += step

    # ---- status line. Three kinds of moving parts, all stepped CSS (an SVG inside <img>
    # repaints whole on every change, so nothing here changes between keystrokes):
    #   .w   each word sits fully drawn at the same spot; only the active one is visible
    #   .e   one group that slides to the typing position: a patch in the background
    #        colour hiding the letters not typed yet, the cursor, and the rest of the line
    #   .cur the cursor's blink
    # Without animation (or with reduced motion) the first word is simply complete.
    prefix, suffix = t["prefix"], t["suffix"]
    doc.text(px, y, prefix, font, size, p["text"])
    word_x = px + len(prefix) * cw
    steps, cycle = typing_schedule(words)
    dur = f"{cycle:.2f}s"
    css = [f".w,.e{{animation-duration:{dur};animation-timing-function:step-end;animation-iteration-count:infinite}}"]
    edge = []
    for i, word in enumerate(words):
        shown = steps[i]
        first = len(word) if i == 0 else 0
        visible = [(0.0, 1 if first else 0)] + [(tm, 1 if k else 0) for tm, k in shown if tm > 0]
        css.append(f".w{i}{{animation-name:w{i}}}" + _keyframes(f"w{i}", visible, cycle, lambda v: f"opacity:{v}"))
        doc.add(f'<g class="w w{i}"' + ("" if first else ' opacity="0"') + ">")
        doc.text(word_x, y, word, "mono-700", size, doc.ink("yellow"))
        doc.add("</g>")
        edge += [(tm, k) for tm, k in shown if tm > 0]
    edge = [(0.0, len(words[0]))] + sorted(edge)
    css.append(".e{animation-name:e}" + _keyframes("e", edge, cycle, lambda k: f"transform:translateX({n(k * cw)}px)"))
    longest = max(len(word) for word in words)
    doc.add(f'<g class="e" transform="translate({n(len(words[0]) * cw)} 0)">'
            f'<rect x="{n(word_x)}" y="{n(y - size * 1.05)}" width="{n((longest + 0.5) * cw)}" height="{n(size * 1.5)}" fill="{p["base"]}"/>'
            f'<rect class="cur" x="{n(word_x + 1)}" y="{n(y - size * 0.92)}" width="{n(cw * 0.7)}" height="{n(size * 1.2)}" fill="{doc.ink("yellow")}"/>')
    doc.text(word_x + cw * 1.3, y, suffix, font, size, p["text"])
    doc.add("</g>")
    css.append(".cur{animation:cur 1.06s step-end infinite}@keyframes cur{0%,100%{opacity:1}50%{opacity:0}}"
               "@media (prefers-reduced-motion:reduce){.w,.e,.cur{animation:none}}")
    doc.style("".join(css))
    card_edge(doc, x0, y0, w, h, 16)
    return doc.render()


# ---------------------------------------------------------------- icons

# 16x16 icons. Star, fork: GitHub Octicons (MIT). Discord mark: Simple Icons (CC0), 24x24.
ICON_STAR = ("M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192"
             "a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374"
             "a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Z")
ICON_FORK = ("M5 5.372v.878c0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75v-.878a2.25 2.25 0 1 1 1.5 0v.878"
             "a2.25 2.25 0 0 1-2.25 2.25h-1.5v2.128a2.251 2.251 0 1 1-1.5 0V8.5h-1.5A2.25 2.25 0 0 1 3.5 6.25v-.878"
             "a2.25 2.25 0 1 1 1.5 0ZM5 3.25a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Zm6.75.75a.75.75 0 1 0 0-1.5"
             ".75.75 0 0 0 0 1.5Zm-3 8.75a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Z")
ICON_ARROW = "M4.5 11.5l7-7M6 4.5h5.5V10"          # stroked, north-east
ICON_HEART = "M12 21.2C8.7 19 2 14.4 2 8.9 2 5.9 4.2 3.8 7 3.8c2 0 3.7 1.1 5 3 1.3-1.9 3-3 5-3 2.8 0 5 2.1 5 5.1 0 5.5-6.7 10.1-10 12.3Z"
ICON_DISCORD = ("M20.317 4.37a19.791 19.791 0 00-4.885-1.515.074.074 0 00-.079.037c-.21.375-.444.864-.608 1.25"
                "a18.27 18.27 0 00-5.487 0 12.64 12.64 0 00-.617-1.25.077.077 0 00-.079-.037A19.736 19.736 0 003.677 4.37"
                "a.07.07 0 00-.032.027C.533 9.046-.32 13.58.099 18.057a.082.082 0 00.031.057 19.9 19.9 0 005.993 3.03"
                ".078.078 0 00.084-.028c.462-.63.874-1.295 1.226-1.994a.076.076 0 00-.041-.106 13.107 13.107 0 01-1.872-.892"
                ".077.077 0 01-.008-.128 10.2 10.2 0 00.372-.292.074.074 0 01.077-.01c3.928 1.793 8.18 1.793 12.062 0"
                "a.074.074 0 01.078.01c.12.098.246.198.373.292a.077.077 0 01-.006.127 12.299 12.299 0 01-1.873.892"
                ".077.077 0 00-.041.107c.36.698.772 1.362 1.225 1.993a.076.076 0 00.084.028 19.839 19.839 0 006.002-3.03"
                ".077.077 0 00.032-.054c.5-5.177-.838-9.674-3.549-13.66a.061.061 0 00-.031-.03zM8.02 15.33"
                "c-1.183 0-2.157-1.085-2.157-2.419 0-1.333.956-2.419 2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.956 2.418-2.157 2.418z"
                "m7.975 0c-1.183 0-2.157-1.085-2.157-2.419 0-1.333.955-2.419 2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.946 2.418-2.157 2.418z")


def icon(doc, path, x, y, size, fill, box=16):
    doc.add(f'<path transform="translate({n(x)} {n(y)}) scale({size / box:.4f})" d="{path}" fill="{fill}"/>')


def arrow(doc, x, y, size, stroke, opacity=1.0):
    doc.add(f'<path transform="translate({n(x)} {n(y)}) scale({size / 16:.4f})" d="{ICON_ARROW}" stroke="{stroke}" '
            f'stroke-opacity="{n(opacity)}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>')


# ---------------------------------------------------------------- pills

PILL_H, PILL_MX, PILL_MY = 40, 5, 4


def pill(theme, label, note="", kind="ghost", glyph=None):
    """A link button like the site's hero pills. kind: 'primary' (filled) or 'ghost'.
    glyph: 'clawd', 'discord' or None."""
    pre = Doc(10, 10, theme)
    p = pre.p
    size = 14.5
    pad_l, pad_r, gap = 16, 15, 9
    icon_w = {"clawd": 30, "discord": 19}.get(glyph, 0)
    label_w = measure(label, "inter-600", size)
    note_w = measure(note, "mono-400", 12) if note else 0
    inner = (icon_w + gap if icon_w else 0) + label_w + (10 + note_w if note else 0) + 8 + 12
    w = math.ceil(pad_l + inner + pad_r)
    W, H = w + 2 * PILL_MX, PILL_H + 2 * PILL_MY
    doc = Doc(W, H, theme, label + (" \u2014 " + note if note else ""))
    x0, y0 = PILL_MX, PILL_MY
    if kind == "primary":
        fill = p["text"]
        ink = p["crust"] if doc.dark else p["base"]
        dim = readable(mix(ink, fill, 0.32), fill, ink)
        doc.add(f'<rect x="{x0}" y="{y0}" width="{w}" height="{PILL_H}" rx="{PILL_H / 2}" fill="{fill}"/>')
    else:
        fill = p["base"]
        ink, dim = p["text"], doc.ink("subtext0")
        doc.add(f'<rect x="{x0}" y="{y0}" width="{w}" height="{PILL_H}" rx="{PILL_H / 2}" fill="{fill}"/>'
                f'<rect x="{x0 + 0.5}" y="{y0 + 0.5}" width="{w - 1}" height="{PILL_H - 1}" rx="{PILL_H / 2 - 0.5}" '
                f'stroke="{p["text"]}" stroke-opacity="{0.2 if doc.dark else 0.22}"/>')
    x = x0 + pad_l
    mid = y0 + PILL_H / 2
    if glyph == "clawd":
        sprites.clawd(doc, x, mid - 9, 2, animate=False, shadow=False)
        x += icon_w + gap
    elif glyph == "discord":
        icon(doc, ICON_DISCORD, x, mid - 9.5, 19, ink, box=24)
        x += icon_w + gap
    x += doc.text(x, mid + 5, label, "inter-600", size, ink)
    if note:
        x += 10
        x += doc.text(x, mid + 4.5, note, "mono-400", 12, dim)
    arrow(doc, x + 7, mid - 6, 12, ink, 0.6)
    return doc.render()


# ---------------------------------------------------------------- section label

ACCENTS = {           # one accent per section, as on the site
    "projects": ("mauve", "blue"),
    "setup": ("teal", "sky"),
    "stars": ("yellow", "peach"),
    "people": ("pink", "mauve"),
}


def accent_text(doc, tone, background=None):
    """Accent colour that is safe for small text (Latte hues are deepened)."""
    return doc.ink(tone, background)


def eyebrow(theme, index, path, accent="projects"):
    """'01 / ~/projects' with a hairline running out on both sides."""
    W, H = TILE_W, 46                           # extra air above: the label opens a section
    mid = 30
    doc = Doc(W, H, theme, f"{index} / {path}")
    p = doc.p
    tone = ACCENTS[accent][0]
    size = 13
    page = "#0d1117" if doc.dark else "#ffffff"   # no card: the label sits on GitHub's page
    path = fit(path, "mono-500", size, 240)
    parts = [(index, doc.ink("subtext0", page), "mono-500"), ("  /  ", None, "mono-400"),
             (path, accent_text(doc, tone, page), "mono-500")]
    total = sum(measure(t, f, size) for t, _, f in parts)
    x = (W - total) / 2
    y = mid + 4.5
    for text, fill, font in parts:
        if fill is None:                          # the slash is a divider, not text to read
            x += doc.text(x, y, text, font, size, mix(p["text"], page, 0.55), attrs=' data-decor="1"')
        else:
            x += doc.text(x, y, text, font, size, fill)
    x = (W - total) / 2
    gap = 18
    for side, (xa, xb) in enumerate(((MX, x - gap), (x + total + gap, W - MX))):
        gid = f"h{side}"
        near, far = (xb, xa) if side == 0 else (xa, xb)
        doc.define(f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{n(near)}" y1="0" x2="{n(far)}" y2="0">'
                   f'<stop offset="0" stop-color="{p[tone]}" stop-opacity="0.6"/>'
                   f'<stop offset="0.3" stop-color="{p["text"]}" stop-opacity="{0.3 if doc.dark else 0.24}"/>'
                   f'<stop offset="1" stop-color="{p["text"]}" stop-opacity="0"/></linearGradient>')
        doc.add(f'<rect x="{n(xa)}" y="{n(mid - 0.5)}" width="{n(xb - xa)}" height="1" fill="url(#{gid})"/>')
    return doc.render()


# ---------------------------------------------------------------- daily drivers

def drivers(theme, items, accent="setup"):
    """One tile with two tools side by side: a quiet mono label over the name.
    Two of these tiles make the 'daily drivers' row."""
    W, H = TILE_W, 74
    doc = Doc(W, H, theme, " \u00b7 ".join(f"{it['name']} ({it['kind']})" for it in items))
    p = doc.p
    x0, y0, w, h = MX, MY, W - 2 * MX, H - 2 * MY
    card(doc, x0, y0, w, h, card_fill(doc))
    tone = ACCENTS[accent][0]
    cell = w / len(items)
    for i, it in enumerate(items):
        cx = x0 + i * cell
        colour, alpha = hairline(doc)
        if i:
            doc.add(f'<rect x="{n(cx - 0.5)}" y="{y0 + 14}" width="1" height="{h - 28}" fill="{colour}" fill-opacity="{alpha}"/>')
        tx = cx + 24
        doc.add(f'<rect x="{n(tx)}" y="{n(y0 + 19.5)}" width="5" height="5" fill="{p[tone]}" shape-rendering="crispEdges"/>')  # bullet
        room = cell - 24 - 16
        doc.text(tx + 12, y0 + 26.5, fit(it["kind"], "mono-500", 12, room - 12), "mono-500", 12, accent_text(doc, tone, card_fill(doc)), tracking=0.02)
        size = 18
        while size > 14 and measure(it["name"], "outfit-600", size) > room:
            size -= 0.5
        doc.text(tx, y0 + 50, fit(it["name"], "outfit-600", size, room), "outfit-600", size, p["text"])
    card_edge(doc, x0, y0, w, h)
    return doc.render()


def card_fill(doc):
    """Raised card surface (the site's --surface-card)."""
    p = doc.p
    return mix(p["base"], p["surface0"], 0.34) if doc.dark else p["base"]


# ---------------------------------------------------------------- footer

def footer(theme, cfg):
    """'h0tp@portfolio:~$ exit' with the cat asleep beside it. No card: it sits
    directly on the page, so every colour has to hold on GitHub's own backgrounds."""
    W, H = TILE_W, 72
    t = cfg["terminal"]
    doc = Doc(W, H, theme, f"{t['user']}@{t['host']}:~$ exit")
    p = doc.p
    size = 13
    page = "#0d1117" if doc.dark else "#ffffff"
    dim = doc.ink("overlay1", page)
    runs = [(t["user"], doc.ink("green", page), "mono-500"), ("@", dim, "mono-400"), (t["host"], doc.ink("blue", page), "mono-500"),
            (":", dim, "mono-400"), ("~", doc.ink("peach", page), "mono-500"), ("$", dim, "mono-400"),
            (" exit", p["overlay2"] if doc.dark else p["subtext1"], "mono-400")]
    unit = 2
    cat_w = sprites.CAT_W * unit
    total = sum(measure(s, f, size) for s, _, f in runs) + 18 + cat_w
    x = (W - total) / 2
    base = 50
    x = doc.runs(x, base, runs, size)
    sprites.sleeping_cat(doc, x + 18, base + 4 - sprites.CAT_H * unit, unit,
                         white="#ffffff", ink=p["surface1"] if doc.dark else p["text"])
    return doc.render()
