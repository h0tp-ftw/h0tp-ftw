"""Shared building blocks: palettes, colour maths, number formatting, text-as-outlines.

Everything here is standard library only; the glyph outlines come from
scripts/glyphs.json (written once by scripts/extract_glyphs.py).
"""
import json
import os
import re
import xml.dom.minidom as minidom
from html import escape as _html_escape

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
ROOT = os.path.dirname(SCRIPTS)

# Catppuccin — the two flavours the README ships (dark = Frappé, light = Latte).
PALETTES = {
    "frappe": {
        "rosewater": "#f2d5cf", "flamingo": "#eebebe", "pink": "#f4b8e4", "mauve": "#ca9ee6",
        "red": "#e78284", "maroon": "#ea999c", "peach": "#ef9f76", "yellow": "#e5c890",
        "green": "#a6d189", "teal": "#81c8be", "sky": "#99d1db", "sapphire": "#85c1dc",
        "blue": "#8caaee", "lavender": "#babbf1", "text": "#c6d0f5", "subtext1": "#b5bfe2",
        "subtext0": "#a5adce", "overlay2": "#949cbb", "overlay1": "#838ba7", "overlay0": "#737994",
        "surface2": "#626880", "surface1": "#51576d", "surface0": "#414559", "base": "#303446",
        "mantle": "#292c3c", "crust": "#232634",
    },
    "latte": {
        "rosewater": "#dc8a78", "flamingo": "#dd7878", "pink": "#ea76cb", "mauve": "#8839ef",
        "red": "#d20f39", "maroon": "#e64553", "peach": "#fe640b", "yellow": "#df8e1d",
        "green": "#40a02b", "teal": "#179299", "sky": "#04a5e5", "sapphire": "#209fb5",
        "blue": "#1e66f5", "lavender": "#7287fd", "text": "#4c4f69", "subtext1": "#5c5f77",
        "subtext0": "#6c6f85", "overlay2": "#7c7f93", "overlay1": "#8c8fa1", "overlay0": "#9ca0b0",
        "surface2": "#acb0be", "surface1": "#bcc0cc", "surface0": "#ccd0da", "base": "#eff1f5",
        "mantle": "#e6e9ef", "crust": "#dce0e8",
    },
}
THEMES = ("frappe", "latte")


# ---------------------------------------------------------------- small helpers

_XML_ILLEGAL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def esc(s):
    """Escape text for XML content or a double-quoted attribute
    (characters XML cannot carry at all, like NUL, are dropped)."""
    return _html_escape(_XML_ILLEGAL.sub("", str(s)), quote=True)


def count(value):
    """A star/fork count as a non-negative int; anything odd counts as 0."""
    if isinstance(value, bool):
        return 0
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


def n(v):
    """Format a number for SVG: at most 2 decimals, no trailing zeros, no '-0'."""
    s = f"{float(v):.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def hex_rgb(c):
    c = c.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    """Blend colour a towards b: t=0 -> a, t=1 -> b (like CSS color-mix in sRGB)."""
    ra, rb = hex_rgb(a), hex_rgb(b)
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ra, rb))


def luminance(colour):
    """WCAG relative luminance of an sRGB colour."""
    def channel(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(v) for v in hex_rgb(colour))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    """WCAG contrast ratio between two colours (1..21)."""
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def readable(colour, background, toward, target=4.5):
    """The colour itself if it already reads on the background; otherwise the
    colour mixed toward 'toward' just far enough to reach the target contrast."""
    for step in range(0, 101, 2):
        candidate = mix(colour, toward, step / 100.0)
        if contrast(candidate, background) >= target:
            return candidate
    return toward


def fit(text, font, size, width, ellipsis="\u2026", tracking=0.0):
    """The text, cut with an ellipsis if it is wider than 'width' px."""
    text = normalise(text, font)
    if measure(text, font, size, tracking) <= width:
        return text
    while text and measure(text.rstrip() + ellipsis, font, size, tracking) > width:
        text = text[:-1]
    return text.rstrip(" -_.,") + ellipsis


def compact(value):
    """83 -> '83', 1234 -> '1.2k', 15400 -> '15k', 2_340_000 -> '2.3M'."""
    v = count(value)
    if v < 1000:
        return str(v)
    for div, suffix in ((1_000, "k"), (1_000_000, "M")):
        x = v / div
        if x < 999.5 or suffix == "M":
            s = f"{x:.1f}" if x < 9.95 else f"{x:.0f}"
            return (s[:-2] if s.endswith(".0") else s) + suffix


def validate_xml(svg):
    """Parse the SVG; raises on malformed XML. Returns the string unchanged."""
    minidom.parseString(svg.encode("utf-8"))
    return svg


# ---------------------------------------------------------------- glyph table

_TABLE = None


def _table():
    global _TABLE
    if _TABLE is None:
        with open(os.path.join(SCRIPTS, "glyphs.json"), encoding="utf-8") as f:
            _TABLE = json.load(f)["fonts"]
    return _TABLE


FALLBACK_CHAR = "?"
# Characters we do not carry outlines for, mapped to ones we do.
SUBSTITUTES = {
    "\u00a0": " ", "\u2009": " ", "\u202f": " ", "\t": " ", "\n": " ",
    "\u2192": "->", "\u2190": "<-", "\u2197": "^", "\u2022": "\u00b7",
    "\u2010": "-", "\u2011": "-", "\u2212": "-",
}


def normalise(text, font="inter-400"):
    """Map a string onto the glyphs the table has (unknown characters -> '?',
    characters outside the Basic Multilingual Plane such as emoji are dropped)."""
    glyphs = _table()[font]["glyphs"]
    out = []
    for ch in str(text):
        if ch in glyphs:
            out.append(ch)
        elif ch in SUBSTITUTES:
            out.append(SUBSTITUTES[ch])
        elif ord(ch) > 0xFFFF or 0xFE00 <= ord(ch) <= 0xFE0F or ord(ch) == 0x200D:
            continue
        elif ord(ch) < 32:
            continue
        else:
            out.append(FALLBACK_CHAR)
    return "".join(out)


def advances(text, font, tracking=0.0):
    """Per-character x offsets (in 1000-upm units) and the total advance."""
    f = _table()[font]
    glyphs, kern = f["glyphs"], f["kern"]
    xs, x, prev = [], 0.0, None
    for ch in text:
        if prev is not None:
            x += kern.get(prev + ch, 0)
        xs.append(x)
        x += glyphs[ch][0] + tracking
        prev = ch
    if text:
        x -= tracking
    return xs, x


def measure(text, font, size, tracking=0.0):
    """Width in px of text set in font at size (tracking in em)."""
    text = normalise(text, font)
    return advances(text, font, tracking * 1000)[1] * size / 1000.0


_CMD = re.compile(r"([MLHVQCZ])([^MLHVQCZ]*)")


def shift_path(d, dx, dy=0):
    """Translate absolute path data (the M/L/H/V/Q/C/Z subset the table uses)."""
    if not dx and not dy:
        return d
    out = []
    for cmd, args in _CMD.findall(d):
        nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", args)]
        if cmd == "H":
            nums = [v + dx for v in nums]
        elif cmd == "V":
            nums = [v + dy for v in nums]
        elif cmd != "Z":
            nums = [v + (dx if i % 2 == 0 else dy) for i, v in enumerate(nums)]
        out.append(cmd + " ".join(n(v) for v in nums))
    return "".join(out)


def text_path(text, font, tracking=0.0):
    """One merged path (1000-upm units, baseline at y=0) for a run of text.
    Returns (path data, advance). Use for gradient fills and clip shapes."""
    text = normalise(text, font)
    glyphs = _table()[font]["glyphs"]
    xs, total = advances(text, font, tracking * 1000)
    return "".join(shift_path(glyphs[ch][1], x) for ch, x in zip(text, xs) if glyphs[ch][1]), total


def wrap(text, font, size, width, max_lines=None, ellipsis="\u2026"):
    """Greedy word wrap to a pixel width. If max_lines is exceeded, the last
    line is cut and ends with an ellipsis. A single over-long word is hard-cut."""
    words = normalise(text, font).split()
    lines, cur = [], ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if measure(trial, font, size) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    truncated = bool(max_lines) and len(lines) > max_lines
    if truncated:
        lines = lines[:max_lines]
    fixed = []
    for i, line in enumerate(lines):
        last = truncated and i == len(lines) - 1
        if last:
            line += ellipsis
        if measure(line, font, size) > width:
            base = line[:-len(ellipsis)] if last else line
            while base and measure(base.rstrip() + ellipsis, font, size) > width:
                base = base[:-1]
            line = base.rstrip(" ,.;:-\u2014") + ellipsis
        fixed.append(line)
    return fixed


# ---------------------------------------------------------------- the document

class Doc:
    """Collects <defs> + body and writes one self-contained SVG.

    Text is emitted as <use> references to glyph outlines kept once in <defs>,
    so the file never depends on fonts installed on the viewer's machine."""

    def __init__(self, width, height, theme, title=""):
        self.w, self.h, self.theme = width, height, theme
        self.p = PALETTES[theme]
        self.dark = theme != "latte"
        self.title = title
        self.defs, self.body, self.css = [], [], []
        self.texts = []                 # every run of text drawn: where, how wide, how large, which colour
        self._glyph_ids = {}
        self._uid = 0

    # -- colour
    def ink(self, tone, background=None, target=4.5):
        """A palette colour for small text. Frappe's pastels read on their dark
        surfaces as they are; Latte's are darkened (mixed toward black, which
        keeps the hue - the same recipe as the site's terminal) until they reach
        4.5:1 on the given background (default: the card colour)."""
        colour = self.p.get(tone, tone)
        if self.dark:
            return colour
        return readable(colour, background or self.p["base"], "#000000", target)

    # -- plumbing
    def uid(self, prefix="i"):
        self._uid += 1
        return f"{prefix}{self._uid}"

    def add(self, *parts):
        self.body.extend(parts)

    def define(self, markup):
        self.defs.append(markup)

    def style(self, css):
        self.css.append(css)

    def _glyph(self, font, ch):
        key = (font, ch)
        gid = self._glyph_ids.get(key)
        if gid is None:
            gid = f"g{len(self._glyph_ids)}"
            self._glyph_ids[key] = gid
        return gid

    # -- text
    def text(self, x, y, text, font="inter-400", size=14, fill=None, anchor="start",
             tracking=0.0, opacity=None, attrs=""):
        """Draw one run of text with its baseline at y. Returns the width in px."""
        text = normalise(text, font)
        glyphs = _table()[font]["glyphs"]
        xs, total = advances(text, font, tracking * 1000)
        width = total * size / 1000.0
        if anchor == "middle":
            x -= width / 2
        elif anchor == "end":
            x -= width
        self.texts.append({"text": text, "x": x, "y": y, "width": width, "size": size, "font": font,
                           "fill": fill or self.p["text"], "decor": "data-decor" in attrs})
        uses = []
        for ch, gx in zip(text, xs):
            if not glyphs[ch][1]:
                continue  # space
            gid = self._glyph(font, ch)
            pos = f' x="{n(gx)}"' if gx else ""
            uses.append(f'<use xlink:href="#{gid}"{pos}/>')
        if uses:
            op = f' fill-opacity="{n(opacity)}"' if opacity is not None else ""
            scale = f"{size / 1000.0:.4f}".rstrip("0")
            self.add(f'<g transform="translate({n(x)} {n(y)}) scale({scale})" '
                     f'fill="{fill or self.p["text"]}"{op}{attrs}>{"".join(uses)}</g>')
        return width

    def runs(self, x, y, runs, size=14, default_font="inter-400"):
        """Draw [(text, fill) or (text, fill, font)] segments one after another."""
        for run in runs:
            text, fill = run[0], run[1]
            font = run[2] if len(run) > 2 else default_font
            x += self.text(x, y, text, font, size, fill)
        return x

    # -- output
    last = None                         # the document rendered most recently (tests measure it)

    def render(self):
        Doc.last = self
        table = _table()
        glyph_defs = "".join(
            f'<path id="{gid}" d="{table[font]["glyphs"][ch][1]}"/>'
            for (font, ch), gid in self._glyph_ids.items())
        css = f'<style>{"".join(self.css)}</style>' if self.css else ""
        title = f"<title>{esc(self.title)}</title>" if self.title else ""
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
               f'width="{n(self.w)}" height="{n(self.h)}" viewBox="0 0 {n(self.w)} {n(self.h)}" '
               f'fill="none" role="img">{title}{css}<defs>{glyph_defs}{"".join(self.defs)}</defs>'
               f'{"".join(self.body)}</svg>')
        return validate_xml(svg)
