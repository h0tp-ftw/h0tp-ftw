"""The live tiles: flagship project, project cards, and the card around the snake.

These are rebuilt by the workflow with fresh numbers and published to the
'output' branch; nothing here talks to the network (see stats.py for that).
"""
import re

from .core import Doc, compact, count, fit, measure, mix, n, normalise
from . import sprites
from .tiles import (ICON_FORK, ICON_STAR, MX, MY, TILE_W, WIDE_W, arrow, card, card_edge,
                    card_fill, hairline, icon)

# GitHub's language colours (github-linguist). Unknown languages get a neutral dot.
LANG_COLOURS = {
    "Python": "#3572A5", "TypeScript": "#3178c6", "JavaScript": "#f1e05a", "PowerShell": "#012456",
    "Shell": "#89e051", "HTML": "#e34c26", "CSS": "#663399", "Rust": "#dea584", "Go": "#00ADD8",
    "C": "#555555", "C++": "#f34b7d", "C#": "#178600", "Java": "#b07219", "Kotlin": "#A97BFF",
    "Swift": "#F05138", "Ruby": "#701516", "PHP": "#4F5D95", "Lua": "#000080", "Dart": "#00B4AB",
    "Svelte": "#ff3e00", "Vue": "#41b883", "Nix": "#7e7eff", "Zig": "#ec915c", "GDScript": "#355570",
    "Jupyter Notebook": "#DA5B0B", "Dockerfile": "#384d54", "Makefile": "#427819", "R": "#198CE7",
}


def star_colour(doc):
    return doc.p["yellow"] if doc.dark else mix(doc.p["yellow"], doc.p["text"], 0.16)


def lang_dot(doc, x, cy, language, r=5):
    colour = LANG_COLOURS.get(language, doc.p["overlay1"])
    doc.add(f'<circle cx="{n(x + r)}" cy="{n(cy)}" r="{r}" fill="{colour}"/>'
            f'<circle cx="{n(x + r)}" cy="{n(cy)}" r="{r + 0.5}" stroke="{doc.p["text"]}" stroke-opacity="0.28"/>')
    return 2 * r


def meta_row(doc, x, base, language, stars, forks, size=12.5, room=352):
    """'● Python  ★ 13  ⑂ 2' - stars and forks only when there are any."""
    p = doc.p
    caption = p["subtext0"] if doc.dark else p["subtext1"]
    if language:
        x += lang_dot(doc, x, base - size * 0.34, language) + 7
        x += doc.text(x, base, fit(language, "mono-400", size, room - 150), "mono-400", size, caption) + 18
    for value, path, colour in ((stars, ICON_STAR, star_colour(doc)), (forks, ICON_FORK, p["overlay1"])):
        if count(value) > 0:
            icon(doc, path, x, base - size * 0.86, size * 1.02, colour)
            x += size * 1.02 + 5
            x += doc.text(x, base, compact(value), "mono-400", size, caption) + 16
    return x


# ---------------------------------------------------------------- rich text

def rich_lines(text, size, width, max_lines, font="inter-400", code_font="mono-400", balance=True):
    """Wrap text that may contain \x60code\x60 spans. Returns lines of
    [(word, is_code)] that fit 'width'; overflow ends in an ellipsis.
    With balance=True the lines are evened out (like CSS text-wrap: balance):
    same number of lines, but the narrowest measure that still gives it."""
    text = "" if text is None else str(text)
    lines = _rich_lines(text, size, width, max_lines, font, code_font)
    fits = not max_lines or len(_rich_lines(text, size, width, None, font, code_font)) <= max_lines
    if balance and fits and len(lines) > 1:
        lo, hi = width * 0.5, width
        for _ in range(12):
            mid = (lo + hi) / 2
            trial = _rich_lines(text, size, mid, None, font, code_font)
            if len(trial) <= len(lines):
                hi = mid
            else:
                lo = mid
        lines = _rich_lines(text, size, hi, None, font, code_font)
    return lines


def _rich_lines(text, size, width, max_lines, font, code_font):
    space = measure(" ", font, size)

    def w_of(word, code):
        return measure(word, code_font, size * 0.92) + 8 if code else measure(word, font, size)

    words = []
    for i, chunk in enumerate(str(text).split("\x60")):
        code = i % 2 == 1
        for word in normalise(chunk, code_font if code else font).split():
            if w_of(word, code) > width:            # one word wider than the line: cut it
                word = fit(word, code_font, size * 0.92, width - 8) if code else fit(word, font, size, width)
            words.append((word, code))

    lines, cur, cur_w = [], [], 0.0
    for word, code in words:
        ww = w_of(word, code)
        if cur and cur_w + space + ww > width:
            lines.append(cur)
            cur, cur_w = [], 0.0
        cur_w += (space if cur else 0) + ww
        cur.append((word, code))
    if cur:
        lines.append(cur)
    if max_lines and len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        ell = "\u2026"
        while last:
            word, code = last[-1]
            room = width - (sum(w_of(a, b) for a, b in last[:-1]) + space * (len(last) - 1))
            marked = word if word.endswith(ell) else word.rstrip(",.;:") + ell
            if w_of(marked, code) > room and len(last) == 1:
                base = marked[:-1]                  # the only word on the line: cut it, never drop the line
                while base and w_of(base + ell, code) > room:
                    base = base[:-1]
                marked = base + ell
            if w_of(marked, code) <= room:
                last[-1] = (marked, code)
                break
            last.pop()
    return lines


def draw_rich(doc, x, y, lines, size, leading, fill, font="inter-400", code_font="mono-400"):
    p = doc.p
    space = measure(" ", font, size)
    for i, line in enumerate(lines):
        cx, base = x, y + i * leading
        for word, code in line:
            if code:
                cs = size * 0.92
                ww = measure(word, code_font, cs)
                doc.add(f'<rect x="{n(cx)}" y="{n(base - size * 1.02)}" width="{n(ww + 8)}" height="{n(size * 1.42)}" rx="4" '
                        f'fill="{p["text"]}" fill-opacity="{0.1 if doc.dark else 0.08}"/>')
                doc.text(cx + 4, base - 0.2, word, code_font, cs, p["text"])
                cx += ww + 8 + space
            else:
                cx += doc.text(cx, base, word, font, size, fill) + space


# ---------------------------------------------------------------- flagship

FLAGSHIP_H = 300


def _flagship_frame(doc, side, accent):
    """Card ground for one half ('a' = left, 'b' = right). Returns (x0, y0, w, h)."""
    x0, y0, w, h = MX, MY, doc.w - 2 * MX, doc.h - 2 * MY
    card(doc, x0, y0, w, h, card_fill(doc), 24, clip_id="c")
    # one glow, centred on the edge the two halves share
    gx = x0 + w if side == "a" else x0
    doc.define(f'<radialGradient id="glow" gradientUnits="userSpaceOnUse" cx="{gx}" cy="{y0}" r="{n(w * 0.95)}">'
               f'<stop offset="0" stop-color="{accent}" stop-opacity="{0.22 if doc.dark else 0.15}"/>'
               f'<stop offset="1" stop-color="{accent}" stop-opacity="0"/></radialGradient>')
    doc.add(f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="url(#glow)" clip-path="url(#c)"/>')
    return x0, y0, w, h


def flagship_identity(theme, project):
    """Left half of the flagship: where it lives, its name, his one-line pitch."""
    name = project.get("title") or project["repo"].split("/")[-1]
    doc = Doc(TILE_W, FLAGSHIP_H, theme, caption_of(name, project.get("description")))
    p = doc.p
    accent = p["mauve"]
    x0, y0, w, h = _flagship_frame(doc, "a", accent)
    px = x0 + 32
    caption = p["subtext0"] if doc.dark else p["subtext1"]
    ky = y0 + 48
    badge = "FLAGSHIP"
    bw = measure(badge, "mono-500", 12, 0.06) + 20
    path = fit("~/projects/" + project["repo"].split("/")[-1], "mono-400", 13, w - 64 - 12 - bw)
    kx = px + doc.text(px, ky, path, "mono-400", 13, caption)
    bx = kx + 12
    doc.add(f'<rect x="{n(bx)}" y="{n(ky - 15.5)}" width="{n(bw)}" height="22" rx="11" fill="{accent}" fill-opacity="0.12"/>'
            f'<rect x="{n(bx + 0.5)}" y="{n(ky - 15)}" width="{n(bw - 1)}" height="21" rx="10.5" stroke="{accent}" stroke-opacity="0.4"/>')
    badge_ink = mix(accent, p["text"], 0.38) if doc.dark else doc.ink("mauve", mix(card_fill(doc), accent, 0.3))
    doc.text(bx + 10, ky - 0.3, badge, "mono-500", 12, badge_ink, tracking=0.06)
    # the name: as large as the tile allows, and cut only if it still does not fit at 40px
    size = 72
    while size > 40 and measure(name, "outfit-700", size, -0.035) > w - 64:
        size -= 1
    shown = fit(name, "outfit-700", size, w - 64, tracking=-0.035)
    doc.text(px - size * 0.04, y0 + 134, shown, "outfit-700", size, p["text"], tracking=-0.035)
    lines = rich_lines(project.get("description"), 17, w - 64, 3)
    draw_rich(doc, px, y0 + 172, lines, 17, 25.5, p["subtext1"])
    if project.get("language"):
        ly = y0 + h - 30
        lx = px + lang_dot(doc, px, ly - 4.5, project["language"]) + 8
        doc.text(lx, ly, fit(project["language"], "mono-400", 13, w - 64 - 20), "mono-400", 13, caption)
    card_edge(doc, x0, y0, w, h, 24)
    return doc.render()


def flagship_numbers(theme, project, stats):
    """Right half of the flagship: the herd of generated critters the site shows
    for the same repo, live stars and forks, and the way in."""
    name = project.get("title") or project["repo"].split("/")[-1]
    stars, forks = stats.get("stars", 0), stats.get("forks", 0)
    have = known(stats)                         # no numbers known at all -> dashes, never a made-up 0
    doc = Doc(TILE_W, FLAGSHIP_H, theme, (f"{name}: {compact(stars)} stars, {compact(forks)} forks" if have else str(name))
              + " \u2014 open on GitHub")
    p = doc.p
    accent = p["mauve"]
    x0, y0, w, h = _flagship_frame(doc, "b", accent)
    px = x0 + 32
    caption = p["subtext0"] if doc.dark else p["subtext1"]

    # critters: two rows of five, a few of them taking turns to wake up
    unit, cols = 7, 5
    size = 7 * unit
    gap = (w - 64 - cols * size) / (cols - 1)
    fx, fy = px, y0 + 36
    base_alpha = 0.62 if doc.dark else 0.5
    herd = sprites.critter_field(project["repo"].split("/")[-1].lower(), 10)
    lit = {1: 0, 8: 1, 4: 2, 5: 3, 2: 4}
    for i, (cells, tone) in enumerate(herd):
        col, row = i % cols, i // cols
        cls = f' class="k k{lit[i]}"' if i in lit else ""
        doc.add(f'<path{cls} d="{sprites.cells_path(cells, unit, fx + col * (size + gap), fy + row * (size + 20))}" '
                f'fill="{p[tone]}" fill-opacity="{base_alpha}" shape-rendering="crispEdges"/>')
    total = 12.0
    css = [f".k{{animation:k {total}s steps(1) infinite}}"]
    for j in range(len(lit)):
        css.append(f".k{j}{{animation-delay:{n(1.2 + j * total / len(lit))}s}}")
    css.append(f"@keyframes k{{0%,9%,100%{{fill-opacity:{base_alpha};transform:none}}"
               "1%{fill-opacity:.8;transform:translateY(-2px)}2%,7%{fill-opacity:1;transform:translateY(-4px)}"
               "8%{fill-opacity:.8;transform:translateY(-2px)}}"
               "@media (prefers-reduced-motion:reduce){.k{animation:none}}")
    doc.style("".join(css))

    colour, alpha = hairline(doc)
    ry = y0 + 192
    doc.add(f'<rect x="{px}" y="{ry}" width="{w - 64}" height="1" fill="{colour}" fill-opacity="{alpha}"/>')
    nx = px
    for value, label, path, tint in ((stars, "STARS", ICON_STAR, star_colour(doc)),
                                     (forks, "FORKS", ICON_FORK, p["overlay1"])):
        num_w = doc.text(nx - 1, ry + 52, compact(value) if have else "\u2013", "outfit-700", 38,
                         p["text"] if have else caption, tracking=-0.02)
        icon(doc, path, nx, ry + 62, 13, tint)
        lab_w = doc.text(nx + 18, ry + 73, label, "mono-500", 12, caption, tracking=0.06)
        nx += max(num_w, 18 + lab_w) + 22
    # the call to action (the whole tile is the link; this is its affordance)
    label = "Open on GitHub"
    bw = measure(label, "inter-600", 14.5) + 20 + 21 + 16
    bh = 44
    bx, by = x0 + w - 32 - bw, ry + 32
    ink = p["crust"] if doc.dark else p["base"]
    doc.add(f'<rect x="{n(bx)}" y="{n(by)}" width="{n(bw)}" height="{bh}" rx="{bh / 2}" fill="{p["text"]}"/>')
    tw = doc.text(bx + 20, by + bh / 2 + 5, label, "inter-600", 14.5, ink)
    arrow(doc, bx + 20 + tw + 8, by + bh / 2 - 6.5, 13, ink, 0.75)
    card_edge(doc, x0, y0, w, h, 24)
    return doc.render()


def plain(text):
    """Description without the code-span backticks (for titles / alt text)."""
    return "" if text is None else str(text).replace("\x60", "")


def caption_of(name, description):
    """'name — description', or just the name when there is no description."""
    text = plain(description).strip()
    return f"{name} \u2014 {text}" if text else str(name)


def known(stats):
    """False when we have no numbers at all for a repository (never seen it)."""
    return bool(stats) and stats.get("source") != "none"


# ---------------------------------------------------------------- project card

def project(theme, proj, stats):
    """A small project tile: name, one-line description, language, stars/forks."""
    W, H = TILE_W, 166
    name = proj.get("title") or proj["repo"].split("/")[-1]
    doc = Doc(W, H, theme, caption_of(name, proj.get("description")))
    p = doc.p
    x0, y0, w, h = MX, MY, W - 2 * MX, H - 2 * MY
    card(doc, x0, y0, w, h, card_fill(doc))
    px = x0 + 22
    # fit the name beside the arrow: shrink a little first, then cut
    room = w - 44 - 28 - 14
    size = 20
    while size > 15 and measure(name, "outfit-600", size, -0.005) > room:
        size -= 0.5
    doc.text(px, y0 + 40, fit(name, "outfit-600", size, room, tracking=-0.005), "outfit-600", size, p["text"], tracking=-0.005)
    # go-arrow, top right
    cx, cy = x0 + w - 22 - 14, y0 + 33
    colour, alpha = hairline(doc)
    doc.add(f'<circle cx="{cx}" cy="{cy}" r="13.5" stroke="{colour}" stroke-opacity="{alpha + 0.04}"/>')
    arrow(doc, cx - 6.5, cy - 6.5, 13, p["overlay1"] if doc.dark else p["overlay2"])
    lines = rich_lines(proj.get("description"), 14, w - 44, 2)
    draw_rich(doc, px, y0 + 68, lines, 14, 21.5, p["subtext1"] if doc.dark else doc.ink("subtext0"))
    meta_row(doc, px, y0 + h - 24, proj.get("language"), stats.get("stars", 0), stats.get("forks", 0), room=w - 44)
    card_edge(doc, x0, y0, w, h)
    return doc.render()


# ---------------------------------------------------------------- snake card

SNAKE_COLOURS = {
    # empty cell + four contribution levels, the snake itself
    "frappe": {"dots": ["#414559", "#5b4f7a", "#8465ad", "#ad85d4", "#ca9ee6"], "snake": "#ef9f76"},
    "latte": {"dots": ["#dce0e8", "#d5bff5", "#b993f2", "#9c5ff0", "#8839ef"], "snake": "#fe640b"},
}


def snake_card(theme, snake_svg):
    """Put the contribution snake (the SVG Platane/snk generated) on a card that
    matches the rest. Returns None if the snake does not look like an SVG we can
    embed - the caller then publishes the plain snake instead.
    (No words in this image: it is 816px wide and shrinks to the column on a
    phone, where any caption would be unreadable. The README carries the line.)"""
    m = re.search(r"<svg\b([^>]*)>(.*)</svg>\s*$", snake_svg, re.S)
    if not m:
        return None
    attrs, inner = m.group(1), m.group(2)
    vb = re.search(r'viewBox="\s*(-?[\d.]+)[ ,]+(-?[\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+)\s*"', attrs)
    if vb:
        vx, vy, vw, vh = (float(v) for v in vb.groups())
    else:
        mw = re.search(r'\bwidth="([\d.]+)', attrs)
        mh = re.search(r'\bheight="([\d.]+)', attrs)
        if not (mw and mh):
            return None
        vx, vy, vw, vh = 0.0, 0.0, float(mw.group(1)), float(mh.group(1))
    if vw <= 0 or vh <= 0 or "<script" in inner.lower():
        return None
    W = WIDE_W
    x0, y0, w = MX, MY, W - 2 * MX
    pad_x, top, bottom = 22, 16, 14
    iw = w - 2 * pad_x
    ih = iw * vh / vw
    h = top + ih + bottom
    H = round(h + 2 * MY)
    doc = Doc(W, H, theme, "Contribution graph, eaten by a snake")
    card(doc, x0, y0, w, h, card_fill(doc))
    doc.add(f'<svg x="{n(x0 + pad_x)}" y="{n(y0 + top)}" width="{n(iw)}" height="{n(ih)}" '
            f'viewBox="{n(vx)} {n(vy)} {n(vw)} {n(vh)}">{inner}</svg>')
    card_edge(doc, x0, y0, w, h)
    return doc.render()
