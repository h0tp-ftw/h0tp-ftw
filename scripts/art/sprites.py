"""Pixel art, drawn as SVG paths on a whole-pixel grid.

  * Clawd      - the site's mascot, traced from the idle frame of its sprite sheet
                 (original pixel art by @fecet, petdex.dev/pets/clawd-4)
  * critters   - the same seeded, mirrored 7x7 generator the site's flagship tile
                 uses (assets/showcase.js), ported 1:1 so README and site agree
  * the cat    - the sleeping frames of the oneko cat that chases the cursor on the site
"""
from .core import n

M32 = 0xFFFFFFFF


# ---------------------------------------------------------------- grid -> path

def cells_path(cells, unit=1.0, ox=0.0, oy=0.0):
    """Merge a set of (x, y) grid cells into compact path data, one rectangle
    per horizontal run (vertically identical runs are merged)."""
    rows = {}
    for x, y in cells:
        rows.setdefault(y, []).append(x)
    runs = []                                  # (x, y, w, h)
    for y in sorted(rows):
        xs = sorted(set(rows[y]))
        start = prev = xs[0]
        for x in xs[1:] + [None]:
            if x is not None and x == prev + 1:
                prev = x
                continue
            runs.append([start, y, prev - start + 1, 1])
            start = prev = x
    merged = []
    for run in runs:                           # merge equal runs stacked vertically
        for m in merged:
            if m[0] == run[0] and m[2] == run[2] and m[1] + m[3] == run[1]:
                m[3] += 1
                break
        else:
            merged.append(run)
    return "".join(
        f"M{n(ox + x * unit)} {n(oy + y * unit)}h{n(w * unit)}v{n(h * unit)}h{n(-w * unit)}z"
        for x, y, w, h in merged)


def rows_cells(rows, char):
    return [(x, y) for y, row in enumerate(rows) for x, c in enumerate(row) if c == char]


# ---------------------------------------------------------------- critters

def fnv1a(text):
    h = 2166136261
    for ch in text:
        h ^= ord(ch)
        h = (h * 16777619) & M32
    return h


def mulberry32(seed):
    state = [seed & M32]

    def rand():
        state[0] = a = (state[0] + 0x6D2B79F5) & M32
        t = ((a ^ (a >> 15)) * (1 | a)) & M32
        t = ((t + (((t ^ (t >> 7)) * (61 | t)) & M32)) & M32) ^ t
        return ((t ^ (t >> 14)) & M32) / 4294967296
    return rand


def critter_cells(seed):
    """A 7x7 mirrored critter: denser toward the middle, two eyes punched out."""
    rand = mulberry32(seed)
    grid = []
    for y in range(7):
        row = []
        for x in range(4):
            dist = (((3 - x) / 3.2) ** 2 + ((y - 3) / 3.6) ** 2) ** 0.5
            row.append(rand() < 0.98 - dist * 0.62)
        grid.append(row)
    eye_row = 2 + (1 if rand() < 0.45 else 0)
    for y in range(eye_row - 1, eye_row + 2):
        for x in range(1, 4):
            grid[y][x] = True
    grid[eye_row][2] = False
    if rand() < 0.5:
        grid[0][3] = False            # ears / antennae
    grid[6][3] = rand() < 0.3         # feet
    grid[6][1] = rand() < 0.75
    return [(x, y) for y in range(7) for x in range(7) if grid[y][x if x < 4 else 6 - x]]


CRITTER_TONES = ["mauve", "blue", "teal", "pink", "green", "lavender", "peach",
                 "sapphire", "yellow", "sky", "flamingo", "red"]


def critter_field(name, count=15):
    """[(cells, tone)] for a repo name - the same herd the site shows for it."""
    seed = fnv1a(name or "sprite")
    return [(critter_cells((seed + i * 7919) & M32),
             CRITTER_TONES[(i * 5 + (seed % 7)) % len(CRITTER_TONES)])
            for i in range(count)]


# ---------------------------------------------------------------- Clawd

CLAWD_BODY = "#de886d"
CLAWD_W, CLAWD_H = 15, 10      # grid units, including arms and the ground shadow


def clawd(doc, x, y, unit, animate=True, shadow=True):
    """Draw Clawd with his top-left at (x, y); one grid unit = 'unit' px.

    Motion (CSS, stepped like a sprite sheet, off under prefers-reduced-motion):
    a slow idle bob, a blink every 5s, and a small hop every 7.5s."""
    u = unit
    body = cells_path([(cx, cy) for cx in range(2, 13) for cy in range(0, 7)]
                      + [(cx, cy) for cx in (0, 1, 13, 14) for cy in (3, 4)], u)
    legs = cells_path([(cx, cy) for cx in (3, 5, 9, 11) for cy in (7, 8)], u)
    eyes = cells_path([(cx, cy) for cx in (4, 10) for cy in (2, 3)], u)
    ground = (f'<rect x="{n(3 * u)}" y="{n(9 * u)}" width="{n(9 * u)}" height="{n(u * 0.75)}" fill="#000" '
              f'fill-opacity="{0.55 if doc.dark else 0.28}" class="cs"/>') if shadow else ""
    doc.add(f'<g transform="translate({n(x)} {n(y)})" shape-rendering="crispEdges">{ground}'
            f'<g class="ch"><path d="{legs}" fill="{CLAWD_BODY}"/>'
            f'<g class="cb"><path d="{body}" fill="{CLAWD_BODY}"/>'
            f'<path class="ce" d="{eyes}" fill="#11111b"/></g></g></g>')
    if animate:
        # every change lands on a 0.25s beat (the same beat the hero's veils step on)
        eye_y = n(3 * u)

        def up(units):
            return f"transform:translateY({n(-u * units)}px)"
        doc.style(
            f".cb{{animation:cb 1.5s steps(1) infinite}}"
            f"@keyframes cb{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY({n(u * 0.25)}px)}}}}"
            f".ce{{transform-origin:0 {eye_y}px;animation:ce 5s steps(1) infinite}}"
            f"@keyframes ce{{0%,100%{{transform:scaleY(1)}}95%{{transform:scaleY(.2)}}}}"
            f".ch{{animation:ch 7.5s steps(1) infinite}}"
            f"@keyframes ch{{0%,90%,100%{{transform:translateY(0)}}80%{{{up(1.25)}}}83.3333%{{{up(2)}}}86.6667%{{{up(1)}}}}}"
            f".cs{{transform-origin:{n(7.5 * u)}px 0;animation:cs 7.5s steps(1) infinite}}"
            f"@keyframes cs{{0%,90%,100%{{transform:scaleX(1)}}80%,86.6667%{{transform:scaleX(.8)}}83.3333%{{transform:scaleX(.6)}}}}"
            "@media (prefers-reduced-motion:reduce){.cb,.ce,.ch,.cs{animation:none}}")


# ---------------------------------------------------------------- the cat

CAT_SLEEP = (
    # lower body is shared by both frames; only the "z z" above it alternates
    [
        "..KKKKKK.................",
        "..WWWWKW....KKKK.........",
        "....KKW.....WWKW.........",
        "....KW.......KW..KK......",
        "..KKKKKK....KKKKKWK......",
        "..WWWWWW.K..WWWKKWK......",
        "........KKK....KWWWK.....",
        ".....KKKKWKKKKKKWWWKK....",
        "...KKWWKWWWKWWKWWWWKWK...",
        "..KWWWWKWWWWKKWWWWWWKWK..",
        ".KWWWWKWWWWWWWWWWWWWWKK..",
        ".KWWWWKWWWWWWWWWWWWWWKK..",
        ".KWWWWKWWWWWWWWWWWWWWKKK.",
        "KWWWWWKWWWWWWWWWWWWKWKWK.",
        "KWWWWWWKWKKKWWWWWWKWWKWK.",
        "KWWWWWWKWWWWKKWWWKWWWKWKK",
        "KWWWWWWWKWWWWWKWWWWWKWKWK",
        "KWWWWWWWWKWWWWWWKWKKWKKWK",
        ".KWWWWWWWWKKKKKKKKWWKKWWK",
        "..KKKKKKWWWWWWKKKKWWKWWKK",
        ".......KKKKKKKK..KKKKKKK.",
    ],
    [
        "KKKKKKK..................",
        "WWWWWKW..................",
        "..K.KW...................",
        "..WKW....................",
        "..KWK.....KKKKK..........",
        ".KW.W.....WWWKW..........",
        "KKKKKKK.....KW...........",
        "WWWWWWW...KKKKK..........",
        "..........WWWWW..........",
        "..................K......",
        ".................KWK.....",
        "..........K.....KWWK.....",
        ".........KWK...KWWWK.....",
        "........KWWKKKKKWWWKK....",
        ".....KKKWWWWKWKWWWWKWK...",
        "...KKWWKWWWWWKKWWWWWKWK..",
        "..KWWWKWWWWWWWWWWWWWWKK..",
        "..KWWWKWWWWWWWWWWWWWWKK..",
        ".KWWWWKWWWWWWWWWWWWWWKKK.",
        "KWWWWWKWWWWWWWWWWWWWKKWK.",
        "KWWWWWWKWKKWWWWWWWKKWKWK.",
        "KWWWWWWKWWWKKKWWWKWWWKWKK",
        "KWWWWWWWKWWWWWKWWWWWKWKWK",
        "KWWWWWWWWKWWWWWWKWKKWKKWK",
        ".KWWWWWWWWKKKKKKKKWWKKWWK",
        "..KKKKKKWWWWWWKKKKWWKWWKK",
        ".......KKKKKKKK..KKKKKKK.",
    ],
)
CAT_W, CAT_H = 25, 27


def sleeping_cat(doc, x, y, unit, white="#ffffff", ink="#11111b", animate=True):
    """The cat asleep, bottom-left corner of its 25x27 box at (x, y + 27*unit)."""
    frames = []
    for i, rows in enumerate(CAT_SLEEP):
        oy = (CAT_H - len(rows)) * unit
        frames.append(
            f'<g class="z{i}"><path d="{cells_path(rows_cells(rows, "K"), unit, 0, oy)}" fill="{ink}"/>'
            f'<path d="{cells_path(rows_cells(rows, "W"), unit, 0, oy)}" fill="{white}"/></g>')
    doc.add(f'<g transform="translate({n(x)} {n(y)})" shape-rendering="crispEdges">{"".join(frames)}</g>')
    if animate:
        doc.style(".z1{opacity:0;animation:z1 2.4s steps(1) infinite}.z0{animation:z0 2.4s steps(1) infinite}"
                  "@keyframes z0{0%,100%{opacity:1}50%{opacity:0}}@keyframes z1{0%,100%{opacity:0}50%{opacity:1}}"
                  "@media (prefers-reduced-motion:reduce){.z0,.z1{animation:none}}")
    else:
        doc.style(".z1{opacity:0}")
