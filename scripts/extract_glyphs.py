#!/usr/bin/env python3
"""One-time glyph extraction for the profile README art.  NOT run in CI.

SVGs shown through <img> cannot load web fonts, so every piece of text in the
generated art is drawn as outlines.  This script reads the three OFL fonts the
portfolio site uses (Outfit, Inter, JetBrains Mono) and writes a compact glyph
table, scripts/glyphs.json, that build_profile.py lays text out from with the
standard library only.

Re-run it only when you need another weight or character:

    pip install fonttools brotli
    npm install @fontsource/outfit @fontsource/inter @fontsource/jetbrains-mono
    python3 scripts/extract_glyphs.py path/to/node_modules

Table format (all numbers in 1000-units-per-em, y pointing DOWN):
    fonts[name] = {"asc", "desc", "cap", "xh",
                   "glyphs": {char: [advance, "svg path data"]},
                   "kern":   {"AV": -38, ...}}          # pair adjustments
"""
import json
import os
import sys

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

FONTS = {
    # name in the table : (package, file stem)
    "outfit-500": ("outfit", "outfit-latin-500-normal"),
    "outfit-600": ("outfit", "outfit-latin-600-normal"),
    "outfit-700": ("outfit", "outfit-latin-700-normal"),
    "inter-400": ("inter", "inter-latin-400-normal"),
    "inter-500": ("inter", "inter-latin-500-normal"),
    "inter-600": ("inter", "inter-latin-600-normal"),
    "mono-400": ("jetbrains-mono", "jetbrains-mono-latin-400-normal"),
    "mono-500": ("jetbrains-mono", "jetbrains-mono-latin-500-normal"),
    "mono-700": ("jetbrains-mono", "jetbrains-mono-latin-700-normal"),
}
CHARS = "".join(chr(c) for c in range(32, 127)) + "·—–’‘“”…é×•"
KERN_MIN = 6          # ignore pair adjustments smaller than this (1000 upm)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "glyphs.json")


def pair_kerning(font, cmap, scale):
    """Flatten the GPOS 'kern' feature to {left+right: adjustment} for CHARS."""
    if "GPOS" not in font:
        return {}
    gpos = font["GPOS"].table
    lookups = set()
    for rec in gpos.FeatureList.FeatureRecord:
        if rec.FeatureTag == "kern":
            lookups.update(rec.Feature.LookupListIndex)
    names = {ch: cmap[ord(ch)] for ch in CHARS if ord(ch) in cmap}
    kern = {}
    for li in sorted(lookups):
        lookup = gpos.LookupList.Lookup[li]
        for st in lookup.SubTable:
            if st.LookupType == 9:          # extension
                st = st.ExtSubTable
            if st.LookupType != 2:
                continue
            cov = {g: i for i, g in enumerate(st.Coverage.glyphs)}
            for lc, ln in names.items():
                if ln not in cov:
                    continue
                for rc, rn in names.items():
                    key = lc + rc
                    if key in kern:
                        continue            # first matching subtable wins
                    val = None
                    if st.Format == 1:
                        for pvr in st.PairSet[cov[ln]].PairValueRecord:
                            if pvr.SecondGlyph == rn:
                                val = pvr.Value1.XAdvance if pvr.Value1 else 0
                                break
                    else:
                        c1 = st.ClassDef1.classDefs.get(ln, 0)
                        c2 = st.ClassDef2.classDefs.get(rn, 0)
                        rec = st.Class1Record[c1].Class2Record[c2]
                        v = rec.Value1.XAdvance if rec.Value1 else 0
                        # class 0 x class 0 is "no rule here", keep looking
                        if v or c2:
                            val = v
                    if val is not None:
                        kern[key] = val
    out = {}
    for key, val in kern.items():
        v = int(round((val or 0) * scale))
        if abs(v) >= KERN_MIN:
            out[key] = v
    return out


def extract(path):
    font = TTFont(path)
    upm = font["head"].unitsPerEm
    scale = 1000.0 / upm
    cmap = font.getBestCmap()
    glyph_set = font.getGlyphSet()
    os2, hhea = font["OS/2"], font["hhea"]
    glyphs, missing = {}, []
    for ch in CHARS:
        name = cmap.get(ord(ch))
        if name is None:
            missing.append(ch)
            continue
        pen = SVGPathPen(glyph_set, ntos=lambda v: str(int(round(v))))
        glyph_set[name].draw(TransformPen(pen, (scale, 0, 0, -scale, 0, 0)))
        glyphs[ch] = [int(round(glyph_set[name].width * scale)), pen.getCommands()]
    return {
        "asc": int(round(hhea.ascent * scale)),
        "desc": int(round(-hhea.descent * scale)),
        "cap": int(round(getattr(os2, "sCapHeight", 700) * scale)),
        "xh": int(round(getattr(os2, "sxHeight", 500) * scale)),
        "glyphs": glyphs,
        "kern": pair_kerning(font, cmap, scale),
    }, missing


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "node_modules"
    table = {
        "_about": "Glyph outlines of Outfit, Inter and JetBrains Mono (SIL OFL 1.1, "
                  "see assets/FONT-LICENSES.md). Generated by scripts/extract_glyphs.py.",
        "upm": 1000,
        "fonts": {},
    }
    for name, (pkg, stem) in FONTS.items():
        path = os.path.join(root, "@fontsource", pkg, "files", stem + ".woff2")
        data, missing = extract(path)
        table["fonts"][name] = data
        print(f"{name}: {len(data['glyphs'])} glyphs, {len(data['kern'])} kerning pairs"
              + (f", missing {''.join(missing)!r}" if missing else ""))
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(table, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        f.write("\n")
    print(f"wrote {os.path.relpath(OUT)} ({os.path.getsize(OUT) / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
