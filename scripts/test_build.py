#!/usr/bin/env python3
"""Offline tests for the profile art.  Run:  python3 scripts/test_build.py

No network, no third-party packages.  The publish tests need git and bash
(they run scripts/publish_output.sh against a throw-away local remote)."""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import xml.dom.minidom as minidom

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_profile as bp  # noqa: E402
from art import cards, core, sprites, stats, tiles  # noqa: E402

ROOT = core.ROOT
CFG = bp.load_config()
NUMBERS = {p["repo"]: {"stars": 83, "forks": 29, "language": "Python", "source": "live"} for p in CFG["projects"]}


def parse(svg):
    return minidom.parseString(svg.encode("utf-8")).documentElement


def drawn(fn):
    """Run fn() and return (its result, every document it rendered, in order)."""
    seen, original = [], core.Doc.render

    def render(self):
        seen.append(self)
        return original(self)
    core.Doc.render = render
    try:
        return fn(), seen
    finally:
        core.Doc.render = original


def longest_right_edge(doc):
    return max(t["x"] + t["width"] for t in doc.texts)


# ------------------------------------------------------------------ core

class NumberFormatting(unittest.TestCase):
    def test_compact(self):
        cases = {0: "0", 7: "7", 83: "83", 999: "999", 1000: "1k", 1049: "1k", 1050: "1.1k", 1234: "1.2k",
                 9949: "9.9k", 9950: "10k", 15400: "15k", 240000: "240k", 999499: "999k", 999500: "1M",
                 1000000: "1M", 2340000: "2.3M"}
        for value, text in cases.items():
            self.assertEqual(core.compact(value), text, value)

    def test_compact_survives_bad_input(self):
        for bad in (None, "", "abc", -5, [], {}):
            self.assertEqual(core.compact(bad), "0")
        self.assertEqual(core.compact("42"), "42")

    def test_coordinates(self):
        self.assertEqual(core.n(2), "2")
        self.assertEqual(core.n(2.50), "2.5")
        self.assertEqual(core.n(3.14159), "3.14")
        self.assertEqual(core.n(-0.001), "0")
        self.assertEqual(core.n(-1.5), "-1.5")

    def test_mix(self):
        self.assertEqual(core.mix("#000000", "#ffffff", 0), "#000000")
        self.assertEqual(core.mix("#000000", "#ffffff", 1), "#ffffff")
        self.assertEqual(core.mix("#000", "#fff", 0.5), "#808080")


class Escaping(unittest.TestCase):
    def test_esc(self):
        self.assertEqual(core.esc('<a href="x">&'), "&lt;a href=&quot;x&quot;&gt;&amp;")

    def test_hostile_text_still_gives_valid_svg(self):
        nasty = 'x" onload="alert(1)</title><script>alert(1)</script> & <b> ]]> \u0000\u0007'
        proj = {"repo": "me/" + nasty, "description": nasty, "language": nasty, "title": nasty, "slug": "x"}
        for theme in core.THEMES:
            for svg in (cards.project(theme, proj, {"stars": 5, "forks": 2}),
                        cards.flagship_identity(theme, proj),
                        cards.flagship_numbers(theme, proj, {"stars": 5, "forks": 2})):
                root = parse(svg)
                self.assertEqual(root.tagName, "svg")
                self.assertEqual(len(root.getElementsByTagName("script")), 0)
                self.assertFalse(root.hasAttribute("onload"))

    def test_readme_alt_text_is_escaped(self):
        cfg = json.loads(json.dumps(CFG))
        cfg["projects"][1]["description"] = 'say "hi" <now> & then'
        block = bp.projects_block(cfg)
        self.assertIn("say &quot;hi&quot; &lt;now&gt; &amp; then", block)


class TextLayout(unittest.TestCase):
    def test_measure_scales_with_size(self):
        w = core.measure("Hello", "inter-400", 10)
        self.assertAlmostEqual(core.measure("Hello", "inter-400", 20), 2 * w, places=6)
        self.assertGreater(core.measure("Hello!", "inter-400", 10), w)

    def test_monospace_is_monospace(self):
        self.assertAlmostEqual(core.measure("iiii", "mono-400", 10), core.measure("MMMM", "mono-400", 10))
        self.assertAlmostEqual(core.measure("x", "mono-400", 10), 6.0, places=3)

    def test_kerning_is_applied(self):
        apart = core.measure("A", "inter-400", 100) + core.measure("V", "inter-400", 100)
        self.assertLess(core.measure("AV", "inter-400", 100), apart)

    def test_unknown_characters(self):
        self.assertEqual(core.normalise("a\U0001F680b"), "ab")          # emoji dropped
        self.assertEqual(core.normalise("a\u4e2db"), "a?b")             # no outline -> ?
        self.assertEqual(core.normalise("a\u2192b"), "a->b")
        self.assertEqual(core.normalise("tab\there"), "tab here")
        for font in ("inter-400", "outfit-700", "mono-400"):
            for ch in core.normalise("Pok\u00e9mon \u2014 caf\u00e9 \u00b7 it\u2019s", font):
                self.assertIn(ch, core._table()[font]["glyphs"])

    def test_wrap_fits_the_width(self):
        text = "Gamify your Anki reviews, Pok\u00e9mon-style \u2014 catch, train & battle as you learn"
        for width in (120, 200, 333, 500):
            for line in core.wrap(text, "inter-400", 16, width):
                self.assertLessEqual(core.measure(line, "inter-400", 16), width + 1e-6)
        self.assertEqual(" ".join(core.wrap(text, "inter-400", 16, 250)), text)

    def test_wrap_max_lines_ends_with_ellipsis(self):
        lines = core.wrap("one two three four five six seven eight nine ten", "inter-400", 16, 90, max_lines=2)
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[-1].endswith("\u2026"))
        self.assertLessEqual(core.measure(lines[-1], "inter-400", 16), 90)

    def test_wrap_cuts_a_word_that_is_too_long(self):
        lines = core.wrap("Supercalifragilisticexpialidocious", "inter-400", 16, 80)
        self.assertEqual(len(lines), 1)
        self.assertLessEqual(core.measure(lines[0], "inter-400", 16), 80)

    def test_wrap_empty(self):
        self.assertEqual(core.wrap("", "inter-400", 16, 100), [])

    def test_shift_path(self):
        self.assertEqual(core.shift_path("M10 20L30 40H5V6Q1 2 3 4Z", 100, 1), "M110 21L130 41H105V7Q101 3 103 5Z")
        self.assertEqual(core.shift_path("M1 2Z", 0), "M1 2Z")

    def test_rich_lines(self):
        text = "Zero-dep \x60SKILL.md\x60 safety scanner + skill-finder, runnable via \x60npx\x60"
        lines = cards.rich_lines(text, 14, 352, 2)
        self.assertLessEqual(len(lines), 2)
        flat = [w for line in lines for w in line]
        self.assertIn(("SKILL.md", True), flat)
        self.assertIn(("npx", True), flat)
        self.assertIn(("scanner", False), flat)
        self.assertEqual(cards.plain(text), "Zero-dep SKILL.md safety scanner + skill-finder, runnable via npx")

    def test_rich_lines_balance_keeps_the_line_count(self):
        text = "One-script setup to build & debug Anki add-ons right inside VS Code"
        plain = cards.rich_lines(text, 14, 352, 3, balance=False)
        even = cards.rich_lines(text, 14, 352, 3)
        self.assertEqual(len(plain), len(even))
        self.assertEqual([w for line in plain for w in line], [w for line in even for w in line])

    def test_rich_lines_overflow(self):
        lines = cards.rich_lines("word " * 80, 14, 200, 2)
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[-1][-1][0].endswith("\u2026"))

    def test_rich_lines_cut_line_is_never_left_empty(self):
        # the line being cut may consist of one word that was already shortened to the full width
        url = "https://github.com/h0tp-ftw/some-very-long-repository-name/blob/main/docs/README.md"
        for text in (f"See {url} for the details and more", f"{url} {url} {url}", f"a \x60{url}\x60 b c d e f g h i j k l m n o p",
                     "W" * 400 + " tail " * 40, ("x" * 30 + " ") * 40):
            for width in (120, 352, 332):
                for max_lines in (1, 2, 3):
                    lines = cards.rich_lines(text, 14, width, max_lines)
                    whole = cards.rich_lines(text, 14, width, None, balance=False)
                    self.assertTrue(all(lines), "no empty line")
                    self.assertEqual(len(lines), min(max_lines, len(whole)), (text[:30], width, max_lines))
                    if len(whole) > max_lines:
                        self.assertTrue(lines[-1][-1][0].endswith("\u2026"), "the cut is marked")
                    self.assertFalse(lines[-1][-1][0].endswith("\u2026\u2026"))
                    space = core.measure(" ", "inter-400", 14)
                    for line in lines:
                        used = sum(core.measure(w, "mono-400", 14 * 0.92) + 8 if code else core.measure(w, "inter-400", 14)
                                   for w, code in line) + space * (len(line) - 1)
                        self.assertLessEqual(used, width + 1e-6)
        lines = cards.rich_lines(f"See {url} for the details and more", 14, 352, 2)
        self.assertEqual(lines[0], [("See", False)])
        self.assertTrue(lines[1][0][0].startswith("https://github.com/h0tp-ftw/"))


# ------------------------------------------------------------------ images

class Images(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.static = bp.static_assets(CFG)
        cls.cards, failed = bp.card_assets(CFG, NUMBERS)
        assert not failed, failed
        cls.all = dict(cls.static, **cls.cards)

    def test_every_image_is_wellformed_and_self_contained(self):
        self.assertGreaterEqual(len(self.all), 30)
        for name, svg in self.all.items():
            root = parse(svg)
            self.assertEqual(root.tagName, "svg", name)
            self.assertTrue(root.getAttribute("viewBox"), name)
            for tag in ("script", "image", "foreignObject", "text", "a"):
                self.assertEqual(len(root.getElementsByTagName(tag)), 0, f"{name} contains <{tag}>")
            urls = set(re.findall(r'https?://[^"\s<)]+', svg))
            self.assertLessEqual(urls, {"http://www.w3.org/2000/svg", "http://www.w3.org/1999/xlink"}, name)
            self.assertNotIn("@import", svg, name)
            self.assertNotIn("url(http", svg, name)

    def test_every_reference_resolves(self):
        for name, svg in self.all.items():
            ids = set(re.findall(r'\bid="([^"]+)"', svg))
            refs = set(re.findall(r'xlink:href="#([^"]+)"', svg)) | set(re.findall(r'url\(#([^)]+)\)', svg))
            self.assertLessEqual(refs, ids, name)
            self.assertEqual(len(ids), len(re.findall(r'\bid="', svg)), f"{name}: duplicate id")

    def test_sizes_stay_small(self):
        for name, svg in self.all.items():
            self.assertLess(len(svg.encode("utf-8")), 150 * 1024, name)
        self.assertLess(sum(len(s.encode("utf-8")) for s in self.all.values()) / 2, 700 * 1024)

    def test_build_is_deterministic(self):
        self.assertEqual(self.static, bp.static_assets(CFG))
        self.assertEqual(self.cards, bp.card_assets(CFG, NUMBERS)[0])

    def test_tiles_fit_the_readme_column(self):
        for name, svg in self.all.items():
            width = bp.svg_width(svg)
            self.assertLessEqual(width, tiles.WIDE_W, name)
        self.assertLessEqual(2 * tiles.TILE_W, 830)       # two tiles side by side, profile and repo page

    def test_both_themes_exist_for_everything(self):
        for name in self.all:
            other = name.replace("-frappe.svg", "-latte.svg") if name.endswith("-frappe.svg") else name.replace("-latte.svg", "-frappe.svg")
            self.assertIn(other, self.all)

    def test_animations_can_be_switched_off(self):
        for name, svg in self.all.items():
            if "animation:" in svg:
                self.assertIn("prefers-reduced-motion", svg, name)


class Legibility(unittest.TestCase):
    """Measured, not eyeballed: where every run of text sits, how large it is, how well it reads."""

    @classmethod
    def setUpClass(cls):
        static, docs = drawn(lambda: bp.static_assets(CFG))
        cls.docs = list(zip(static, docs))
        (card_files, _), docs = drawn(lambda: bp.card_assets(CFG, NUMBERS))
        cls.docs += list(zip(card_files, docs))
        assert all(name.endswith(f"-{doc.theme}.svg") for name, doc in cls.docs)

    def test_text_stays_inside_its_tile(self):
        for name, doc in self.docs:
            margin = tiles.PILL_MX if name.startswith("pill-") else 0 if name.startswith(("label-", "footer-")) else tiles.MX
            for t in doc.texts:
                self.assertGreaterEqual(t["x"], margin + 8, f"{name}: {t['text']!r}")
                self.assertLessEqual(t["x"] + t["width"], doc.w - margin - 8, f"{name}: {t['text']!r}")

    def test_nothing_is_set_smaller_than_12px(self):
        # a phone shows a 408px tile at ~80%: 12px is the floor for ~9.5px there
        for name, doc in self.docs:
            for t in doc.texts:
                self.assertGreaterEqual(t["size"], 12 - 1e-6, f"{name}: {t['text']!r} at {t['size']}px")

    def backdrop(self, name, doc, t):
        p = doc.p
        if name.startswith(("label-", "footer-")):
            return "#0d1117" if doc.dark else "#ffffff"              # no card: GitHub's own page
        if t["fill"] in (p["crust"], p["base"]) or "pill-portfolio" in name:
            return p["text"]                                          # a filled button
        if name.startswith("terminal-") and t["y"] < tiles.MY + 38:
            return p["crust"] if doc.dark else p["mantle"]            # title bar
        if name.startswith(("terminal-", "hero-", "pill-")):
            return p["base"]
        return tiles.card_fill(doc)

    def test_small_text_reads_on_its_background(self):
        checked = 0
        for name, doc in self.docs:
            if name.startswith("hero-") and doc.dark:
                continue                                              # light text over the veils: judged by eye
            for t in doc.texts:
                if t["decor"] or t["size"] >= 24:
                    continue
                ratio = core.contrast(t["fill"], self.backdrop(name, doc, t))
                self.assertGreaterEqual(ratio, 4.5, f"{name}: {t['text']!r} {t['fill']} is {ratio:.2f}:1")
                checked += 1
        self.assertGreater(checked, 150)

    def test_latte_colours_are_darkened_not_swapped(self):
        doc = core.Doc(10, 10, "latte")
        for tone in ("yellow", "green", "peach", "teal", "blue"):
            deep = doc.ink(tone)
            self.assertGreaterEqual(core.contrast(deep, doc.p["base"]), 4.5)
            r, g, b = core.hex_rgb(doc.p[tone])
            r2, g2, b2 = core.hex_rgb(deep)
            self.assertEqual(sorted((r, g, b)).index(max(r, g, b)), sorted((r2, g2, b2)).index(max(r2, g2, b2)))
            self.assertEqual((r, g, b).index(max(r, g, b)), (r2, g2, b2).index(max(r2, g2, b2)), tone)   # same dominant channel
        self.assertEqual(core.Doc(10, 10, "frappe").ink("yellow"), core.PALETTES["frappe"]["yellow"])
        self.assertAlmostEqual(core.contrast("#000000", "#ffffff"), 21.0, places=1)


class Veils(unittest.TestCase):
    def test_wave_spans_the_whole_range(self):
        for x0, x1 in ((-70, 466), (-111, 507), (0, 396), (-5.5, 401.25)):
            d, _ = tiles._wave(x0, x1, 0, 0.1, [(10, 300, 0)])
            xs = [float(v) for v in re.findall(r"(-?[\d.]+) -?[\d.]+(?=C|$)", d)]
            self.assertEqual(xs[0], x0)
            self.assertGreaterEqual(xs[-1], x1)

    def test_no_veil_can_drift_an_edge_into_view(self):
        svg = tiles.hero("frappe", CFG)
        root = parse(svg)
        card_w = tiles.TILE_W - 2 * tiles.MX
        drifts = {int(i): float(px) for i, px in re.findall(r"@keyframes v(\d)\{to\{transform:translateX\((-?[\d.]+)px\)", svg)}
        self.assertEqual(len(drifts), len(tiles.VEILS))
        widest = max(sw for sw, _ in tiles.GLOW) / 2
        waves = [p for p in root.getElementsByTagName("path") if p.getAttribute("id").startswith("w")]
        self.assertEqual(len(waves), len(tiles.VEILS))
        for i, wave in enumerate(waves):
            xs = [float(v) for v in re.findall(r"(-?[\d.]+) -?[\d.]+(?=C|$)", wave.getAttribute("d"))]
            for shift in (0.0, drifts[i]):              # both ends of the travel
                self.assertLess(min(xs) + shift, -widest, f"veil {i}: left end shows")
                self.assertGreater(max(xs) + shift, card_w + widest, f"veil {i}: right end shows")


class Terminal(unittest.TestCase):
    WORDS = CFG["terminal"]["words"]

    def test_loop_starts_with_the_first_word_complete(self):
        steps, cycle = tiles.typing_schedule(self.WORDS)
        self.assertEqual(steps[0][0], (0.0, len(self.WORDS[0])))
        for other in steps[1:]:
            self.assertGreater(other[0][0], 0.0)
        self.assertGreater(cycle, 10)

    def test_every_word_is_typed_out_and_erased(self):
        steps, cycle = tiles.typing_schedule(self.WORDS)
        for word, pts in zip(self.WORDS, steps):
            shown = [k for _, k in pts]
            self.assertEqual(max(shown), len(word))
            self.assertEqual(min(shown), 0)
            self.assertTrue(all(0 <= t < cycle for t, _ in pts))
            self.assertTrue(all(abs(a - b) <= 1 for a, b in zip(shown, shown[1:])), "one character at a time")

    def test_only_one_word_is_visible_at_a_time(self):
        steps, cycle = tiles.typing_schedule(self.WORDS)

        def shown_at(pts, t, start):
            value = start
            for tm, k in pts:
                if tm <= t:
                    value = k
            return value
        t = 0.0
        while t < cycle:
            visible = sum(1 for i, pts in enumerate(steps) if shown_at(pts, t, len(self.WORDS[0]) if i == 0 else 0) > 0)
            self.assertLessEqual(visible, 1, f"t={t:.2f}")
            t += 0.05

    def test_typing_is_humanised_and_reproducible(self):
        a, _ = tiles.typing_schedule(self.WORDS)
        b, _ = tiles.typing_schedule(self.WORDS)
        self.assertEqual(a, b)
        second = a[1]                                    # intervals while typing word 2 are not constant
        gaps = {round(t2 - t1, 4) for (t1, k1), (t2, k2) in zip(second, second[1:]) if k2 == k1 + 1}
        self.assertGreater(len(gaps), 3)

    def test_still_frame_shows_a_complete_sentence(self):
        svg = tiles.terminal("frappe", CFG)
        root = parse(svg)
        groups = {g.getAttribute("class"): g for g in root.getElementsByTagName("g") if g.getAttribute("class")}
        cw = float(re.search(r"translateX\(([\d.]+)px\)", svg).group(1)) / len(self.WORDS[0])
        self.assertTrue(6 <= cw <= 7.2)
        # what a viewer without animation sees: word 1 complete, the rest of the line right after it
        self.assertFalse(groups["w w0"].hasAttribute("opacity"))
        for i in range(1, len(self.WORDS)):
            self.assertEqual(groups[f"w w{i}"].getAttribute("opacity"), "0")
        self.assertRegex(groups["e"].getAttribute("transform"), r"^translate\([\d.]+ 0\)$")
        self.assertAlmostEqual(float(groups["e"].getAttribute("transform")[10:].split()[0]), len(self.WORDS[0]) * cw, places=1)
        # ... and the animation starts from exactly that picture
        self.assertIn("@keyframes w0{0%{opacity:1}", svg)
        self.assertIn("@keyframes w1{0%{opacity:0}", svg)
        self.assertIn("@keyframes e{0%{transform:translateX(", svg)
        self.assertNotIn("<animate", svg)               # stepped CSS only: SMIL repaints on every frame

    def test_his_lines_are_set_at_12px(self):
        tiles.terminal("frappe", CFG)
        body = [t for t in core.Doc.last.texts if t["font"].startswith("mono")]
        self.assertEqual({t["size"] for t in body}, {12.0})

    def test_long_lines_shrink_the_type_then_get_cut(self):
        card_right = tiles.TILE_W - tiles.MX
        for length, smallest in ((56, 10.5), (80, 10.0), (400, 10.0)):
            cfg = json.loads(json.dumps(CFG))
            cfg["terminal"]["intro"][1][1] = "x" * length
            if length > 100:
                cfg["terminal"]["intro"][0][0] = "y" * length    # an endless command line, too
            tiles.terminal("frappe", cfg)
            doc = core.Doc.last
            self.assertGreaterEqual(min(t["size"] for t in doc.texts), smallest)
            self.assertLessEqual(longest_right_edge(doc), card_right - 13.9, length)
        self.assertTrue(any(t["text"].endswith("\u2026") for t in doc.texts))

    def test_keyframes_run_forward_and_close_the_loop(self):
        svg = tiles.terminal("latte", CFG)
        found = re.findall(r"@keyframes (\w+)\{((?:[^{}]*\{[^{}]*\})*)\}", svg)
        self.assertGreaterEqual(len(found), len(self.WORDS) + 2)
        for name, body in found:
            stops = [float(v) for v in re.findall(r"([\d.]+)%", body)]
            if name == "cur":
                continue
            self.assertEqual(stops[0], 0.0, name)
            self.assertEqual(stops[-1], 100.0, name)
            self.assertEqual(stops, sorted(stops), name)
            values = re.findall(r"\{([^{}]*)\}", body)
            self.assertEqual(values[0], values[-1], name)


class Cards(unittest.TestCase):
    PROJ = {"repo": "me/thing", "slug": "thing", "description": "Does a thing", "language": "Python"}

    def test_numbers_reach_the_card(self):
        svg = cards.flagship_numbers("frappe", dict(self.PROJ, title="Thing"), {"stars": 1234, "forks": 29})
        self.assertIn("Thing: 1.2k stars, 29 forks", svg)

    def test_zero_counts_are_not_shown(self):
        none = cards.project("frappe", self.PROJ, {"stars": 0, "forks": 0})
        some = cards.project("frappe", self.PROJ, {"stars": 3, "forks": 0})
        both = cards.project("frappe", self.PROJ, {"stars": 3, "forks": 2})
        self.assertNotIn(tiles.ICON_STAR, none)
        self.assertIn(tiles.ICON_STAR, some)
        self.assertNotIn(tiles.ICON_FORK, some)
        self.assertIn(tiles.ICON_FORK, both)

    def test_missing_numbers_do_not_break_a_card(self):
        for bad in ({}, {"stars": None}, {"stars": "x", "forks": -1}):
            try:
                parse(cards.project("latte", self.PROJ, bad))
            except Exception as err:                     # pragma: no cover
                self.fail(f"{bad}: {err}")

    def test_language_dot(self):
        self.assertIn("#3572A5", cards.project("frappe", self.PROJ, {}))
        unknown = cards.project("frappe", dict(self.PROJ, language="Brainfuck"), {})
        self.assertIn(core.PALETTES["frappe"]["overlay1"], unknown)
        parse(cards.project("frappe", dict(self.PROJ, language=None), {}))

    def test_long_names_and_descriptions_fit(self):
        card_right = tiles.TILE_W - tiles.MX
        names = ["awesome-reinforcement-learning-playground", "very-long-repository-name-" * 4, "W" * 60, "a b c " * 30]
        texts = ["lorem ipsum " * 60, "Supercalifragilisticexpialidocious" * 6, "x" * 300 + " \x60" + "y" * 300 + "\x60 tail"]
        for name in names:
            for text in texts:
                proj = dict(self.PROJ, repo="me/" + name.replace(" ", "-"), title=name, description=text, language="L" * 80)
                for theme in core.THEMES:
                    parse(cards.project(theme, proj, {"stars": 123456, "forks": 98765}))
                    doc = core.Doc.last
                    self.assertLessEqual(longest_right_edge(doc), card_right - 21.5, (name[:20], text[:20]))
                    title = doc.texts[0]
                    self.assertLessEqual(title["x"] + title["width"], card_right - 22 - 28 - 13, "the name stays clear of the arrow")
                    self.assertTrue(title["text"].endswith("\u2026"))
                    self.assertGreaterEqual(title["size"], 15)
                    parse(cards.flagship_identity(theme, proj))
                    doc = core.Doc.last
                    self.assertLessEqual(longest_right_edge(doc), card_right - 31.5, (name[:20], text[:20]))
                    self.assertGreaterEqual(min(t["size"] for t in doc.texts), 12)
                    parse(cards.flagship_numbers(theme, proj, {"stars": 12345678, "forks": 7654321}))
                    self.assertLessEqual(longest_right_edge(core.Doc.last), card_right - 31.5)

    def test_a_name_that_fits_is_left_alone(self):
        cards.project("frappe", dict(self.PROJ, repo="me/acoustic-engine"), {})
        self.assertEqual(core.Doc.last.texts[0]["text"], "acoustic-engine")
        self.assertEqual(core.Doc.last.texts[0]["size"], 20)
        cards.flagship_identity("frappe", dict(self.PROJ, title="Ankimon"))
        self.assertIn(("Ankimon", 72), [(t["text"], t["size"]) for t in core.Doc.last.texts])

    def test_no_description_is_not_the_word_none(self):
        for missing in (None, "", "   "):
            proj = dict(self.PROJ, description=missing)
            for draw in (lambda: cards.project("frappe", proj, {}), lambda: cards.flagship_identity("latte", proj)):
                svg = draw()
                self.assertIn("<title>thing</title>", svg)
                self.assertNotIn("None", " ".join(t["text"] for t in core.Doc.last.texts))
        cfg_text = json.dumps(dict(json.loads(json.dumps(CFG)), projects=[{"repo": "me/x", "description": None}]))
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        with open(os.path.join(tmp, "profile.json"), "w", encoding="utf-8") as f:
            f.write(cfg_text)
        self.assertEqual(bp.load_config(os.path.join(tmp, "profile.json"))["projects"][0]["description"], "")

    def test_unknown_numbers_are_never_shown_as_zero(self):
        unknown = {"stars": 0, "forks": 0, "language": None, "source": "none"}
        svg = cards.flagship_numbers("frappe", dict(self.PROJ, title="Thing"), unknown)
        shown = [t["text"] for t in core.Doc.last.texts]
        self.assertNotIn("0", shown)
        self.assertEqual(shown.count("\u2013"), 2)
        self.assertIn("<title>Thing \u2014 open on GitHub</title>", svg)
        self.assertNotIn(tiles.ICON_STAR, cards.project("frappe", self.PROJ, unknown))
        cards.flagship_numbers("frappe", dict(self.PROJ, title="Thing"), {"stars": 0, "forks": 0, "source": "live"})
        self.assertEqual([t["text"] for t in core.Doc.last.texts].count("0"), 2)     # a real zero is a number

    def test_site_critters(self):
        # the same herd the site draws for "ankimon" (first critter, checked against assets/showcase.js)
        cells, tone = sprites.critter_field("ankimon")[0]
        self.assertEqual(tone, "green")
        self.assertEqual(cells[:6], [(3, 0), (1, 1), (2, 1), (3, 1), (4, 1), (5, 1)])
        for cells, _ in sprites.critter_field("anything", 15):
            self.assertEqual({(6 - x, y) for x, y in cells}, set(cells), "critters are mirror-symmetric")

    def test_cells_path_merges_runs(self):
        self.assertEqual(sprites.cells_path([(0, 0), (1, 0), (0, 1), (1, 1), (3, 0)]), "M0 0h2v2h-2zM3 0h1v1h-1z")


class Snake(unittest.TestCase):
    RAW = ('<svg viewBox="-16 -32 880 192" width="880" height="192" xmlns="http://www.w3.org/2000/svg">'
           '<style>:root{--c0:#eee}.c{fill:var(--c0)}</style><rect class="c" x="2" y="2" width="12" height="12"/></svg>')

    def test_card_carries_no_words(self):
        cards.snake_card("frappe", self.RAW)
        self.assertEqual(core.Doc.last.texts, [])        # 816px wide: any text would be ~5px on a phone

    def test_card_keeps_the_snake_intact(self):
        for theme in core.THEMES:
            svg = cards.snake_card(theme, self.RAW)
            root = parse(svg)
            inner = [e for e in root.getElementsByTagName("svg") if e is not root]
            self.assertEqual(len(inner), 1)
            self.assertEqual(inner[0].getAttribute("viewBox"), "-16 -32 880 192")
            self.assertIn('<rect class="c" x="2" y="2" width="12" height="12"/>', svg)
            self.assertAlmostEqual(float(inner[0].getAttribute("width")) / float(inner[0].getAttribute("height")), 880 / 192, places=2)

    def test_card_refuses_what_it_does_not_understand(self):
        self.assertIsNone(cards.snake_card("frappe", ""))
        self.assertIsNone(cards.snake_card("frappe", "<html>404</html>"))
        self.assertIsNone(cards.snake_card("frappe", '<svg xmlns="http://www.w3.org/2000/svg"><rect/></svg>'))
        self.assertIsNone(cards.snake_card("frappe", self.RAW.replace("<rect", "<script>1</script><rect")))

    def test_without_viewbox_uses_width_and_height(self):
        raw = self.RAW.replace(' viewBox="-16 -32 880 192"', "")
        self.assertIn('viewBox="0 0 880 192"', cards.snake_card("latte", raw))

    def _dirs(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        snk, prev = os.path.join(tmp, "snk"), os.path.join(tmp, "prev")
        os.makedirs(snk)
        os.makedirs(prev)
        return snk, prev

    def _write(self, folder, name, text):
        with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
            f.write(text)

    def test_prefers_the_catppuccin_snake(self):
        snk, prev = self._dirs()
        self._write(snk, "themed-frappe.svg", self.RAW.replace("#eee", "#414559"))
        self._write(snk, "plain-dark.svg", self.RAW)
        self._write(snk, "plain-light.svg", self.RAW)
        out, notes = bp.snake_assets(snk, prev, log=lambda *_: None)
        self.assertIn("#414559", out["snake-frappe.svg"])
        self.assertIn("#eee", out["snake-latte.svg"])            # no themed latte -> plain light
        self.assertEqual(out["snake.svg"], self.RAW)             # old names keep working
        self.assertEqual(out["snake-dark.svg"], self.RAW)

    def test_broken_snake_is_ignored(self):
        snk, prev = self._dirs()
        self._write(snk, "themed-frappe.svg", "<svg")            # truncated
        self._write(snk, "plain-dark.svg", "")
        out, notes = bp.snake_assets(snk, prev, log=lambda *_: None)
        self.assertEqual(out, {})
        self.assertEqual(sum("empty or malformed" in note for note in notes), 2)     # said, so the run can warn
        self.assertEqual(sum("no new snake" in note for note in notes), 2)

    def test_first_run_dresses_up_the_published_snake(self):
        snk, prev = self._dirs()
        self._write(prev, "snake-dark.svg", self.RAW)
        out, _ = bp.snake_assets(snk, prev, log=lambda *_: None)
        self.assertIn("snake-frappe.svg", out)
        self.assertNotIn("snake-latte.svg", out)
        self._write(prev, "snake-frappe.svg", out["snake-frappe.svg"])
        again, _ = bp.snake_assets(snk, prev, log=lambda *_: None)
        self.assertEqual(again, {})                              # already carded: leave it alone

    def test_workflow_uses_the_same_colours(self):
        with open(os.path.join(ROOT, ".github", "workflows", "snake.yml"), encoding="utf-8") as f:
            workflow = f.read()
        for theme, colours in cards.SNAKE_COLOURS.items():
            line = f"snk/themed-{theme}.svg?color_snake={colours['snake']}&color_dots={','.join(colours['dots'])}"
            self.assertIn(line, workflow)


# ------------------------------------------------------------------ numbers

class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def http_error(code, headers=None):
    return urllib.error.HTTPError("https://api.github.com/x", code, "err", headers or {}, None)


class Opener:
    """Plays back a script of replies: bytes/dicts are answers, exceptions are raised."""

    def __init__(self, *script):
        self.script, self.calls = list(script), 0

    def __call__(self, req, timeout=None):
        self.calls += 1
        self.last = req
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return FakeResponse(item if isinstance(item, bytes) else json.dumps(item).encode())


GOOD = {"stargazers_count": 83, "forks_count": 29, "language": "Python"}


class Fetching(unittest.TestCase):
    def setUp(self):
        self.waits = []

    def get(self, opener, **kw):
        return stats.fetch_repo("me/thing", "tok", opener=opener, sleep=self.waits.append, **kw)

    def test_good_answer(self):
        opener = Opener(GOOD)
        self.assertEqual(self.get(opener), {"stars": 83, "forks": 29, "language": "Python"})
        self.assertEqual(opener.last.get_header("Authorization"), "Bearer tok")
        self.assertEqual(self.waits, [])

    def test_retries_network_errors_and_5xx(self):
        opener = Opener(urllib.error.URLError("reset"), http_error(502), TimeoutError(), GOOD)
        self.assertEqual(self.get(opener)["stars"], 83)
        self.assertEqual(opener.calls, 4)
        self.assertEqual(self.waits, [2, 4, 8])

    def test_retries_garbage(self):
        opener = Opener(b"<html>oops</html>", GOOD)
        self.assertEqual(self.get(opener)["forks"], 29)

    def test_retries_a_reply_cut_off_half_way(self):
        import http.client
        opener = Opener(http.client.IncompleteRead(b"{\"starg"), http.client.RemoteDisconnected("gone"), GOOD)
        self.assertEqual(self.get(opener)["stars"], 83)
        self.assertEqual(opener.calls, 3)

    def test_gives_up_after_the_last_attempt(self):
        opener = Opener(*[http_error(503)] * 4)
        with self.assertRaises(stats.FetchError):
            self.get(opener)
        self.assertEqual(opener.calls, 4)

    def test_404_is_not_retried(self):
        opener = Opener(http_error(404), GOOD)
        with self.assertRaises(stats.FetchError):
            self.get(opener)
        self.assertEqual(opener.calls, 1)

    def test_short_rate_limit_is_waited_out(self):
        opener = Opener(http_error(429, {"Retry-After": "3"}), GOOD)
        self.assertEqual(self.get(opener)["stars"], 83)
        self.assertEqual(self.waits, [3])

    def test_long_rate_limit_is_not(self):
        opener = Opener(http_error(403, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "99999999999"}), GOOD)
        with self.assertRaises(stats.FetchError):
            self.get(opener)
        self.assertEqual(self.waits, [])

    def test_plain_403_is_not_retried(self):
        opener = Opener(http_error(403), GOOD)
        with self.assertRaises(stats.FetchError):
            self.get(opener)
        self.assertEqual(opener.calls, 1)

    def test_odd_answers_are_rejected(self):
        for reply in ({}, [], {"stargazers_count": "83", "forks_count": 1}, {"stargazers_count": -1, "forks_count": 1},
                      {"stargazers_count": True, "forks_count": 1}, {"stargazers_count": 5}, {"message": "Not Found"}):
            with self.assertRaises(stats.FetchError, msg=str(reply)):
                self.get(Opener(reply))


class Fallbacks(unittest.TestCase):
    REPOS = ["me/a", "me/b", "me/c", "me/d"]

    def gather(self, fetch, live=True):
        published = {"me/b": {"stars": 20, "forks": 2, "language": "Go"}}
        committed = {"me/b": {"stars": 1, "forks": 0, "language": None}, "me/c": {"stars": 30, "forks": 3, "language": None}}
        return stats.gather(self.REPOS, live=live, published=published, committed=committed, fetch=fetch, log=lambda *_: None)

    def test_each_repo_uses_the_best_number_available(self):
        def fetch(repo, token):
            if repo == "me/a":
                return {"stars": 10, "forks": 1, "language": "Python"}
            raise stats.FetchError(f"{repo}: down")
        got = self.gather(fetch)
        self.assertEqual([(got[r]["stars"], got[r]["source"]) for r in self.REPOS],
                         [(10, "live"), (20, "published"), (30, "committed"), (0, "none")])
        self.assertIn("down", got["me/b"]["note"])

    def test_one_repo_blowing_up_does_not_take_the_others_down(self):
        def fetch(repo, token):
            if repo == "me/a":
                raise RuntimeError("something nobody thought of")
            return {"stars": 5, "forks": 0, "language": None}
        got = self.gather(fetch)
        self.assertEqual([got[r]["source"] for r in self.REPOS], ["none", "live", "live", "live"])
        self.assertIn("RuntimeError", got["me/a"]["note"])

    def test_offline_build_never_calls_the_api(self):
        def fetch(repo, token):
            raise AssertionError("network used")
        got = self.gather(fetch, live=False)
        self.assertEqual(got["me/b"]["source"], "published")

    def test_dump_and_read_round_trip(self):
        got = self.gather(lambda repo, token: {"stars": 7, "forks": 0, "language": "C"})
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        path = os.path.join(tmp, "stats.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(stats.dump(got, "2026-01-01T00:00:00Z"))
        self.assertEqual(stats.read_known(path)["me/a"], {"stars": 7, "forks": 0, "language": "C"})

    def test_unknown_numbers_are_not_written_down(self):
        def fetch(repo, token):
            raise stats.FetchError("down")
        doc = json.loads(stats.dump(self.gather(fetch), "now"))
        self.assertNotIn("me/d", doc["repos"])
        self.assertEqual(doc["repos"]["me/b"]["stars"], 20)

    def test_read_known_survives_garbage(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        path = os.path.join(tmp, "stats.json")
        self.assertEqual(stats.read_known(path), {})
        for text in ("", "not json", "[]", '{"repos": []}', '{"repos": {"me/a": {"stars": "many"}, "me/b": 3}}'):
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            self.assertEqual(stats.read_known(path), {}, text)

    def test_summary_names_the_fallbacks(self):
        def fetch(repo, token):
            raise stats.FetchError("boom")
        got = self.gather(fetch)
        text = bp.summary_markdown(got, [("card-a-frappe.svg", 2048, True)], ["snake-frappe.svg: new"], True, ["me/c"])
        self.assertIn("4 of 4 repositories could not be read from the GitHub API", text)
        self.assertIn("2 drawn with the last known numbers (me/b, me/c)", text)
        self.assertIn("2 with no known numbers at all, so their cards show none (me/a, me/d)", text)
        self.assertIn("| me/b | 20 | 2 | published", text)
        self.assertIn("| me/d | \u2013 | \u2013 | none", text)
        self.assertIn("Cards that could not be drawn** (the published ones stay): me/c", text)
        self.assertIn("card-a-frappe.svg (2.0 KB)", text)
        live = self.gather(lambda repo, token: {"stars": 1, "forks": 0, "language": None})
        self.assertEqual(bp.numbers_sentence(live, True), "All numbers came live from the GitHub API.")


class CardFailures(unittest.TestCase):
    def setUp(self):
        self.original = cards.project
        self.addCleanup(setattr, cards, "project", self.original)

    def test_one_bad_card_leaves_the_others_standing(self):
        def picky(theme, proj, numbers):
            if proj["slug"] == "shucky":
                raise ZeroDivisionError("drawn badly")
            return self.original(theme, proj, numbers)
        cards.project = picky
        messages = []
        files, failed = bp.card_assets(CFG, NUMBERS, log=messages.append)
        self.assertEqual(failed, ["h0tp-ftw/shucky"])
        self.assertIn("ZeroDivisionError", messages[0])
        self.assertFalse(any("shucky" in name for name in files))
        self.assertEqual(len(files), 2 * (len(CFG["projects"]) + 1) - 2)

    def test_build_goes_on_and_only_fails_when_every_card_did(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        summary = os.path.join(tmp, "summary.md")

        def run_build():
            out = io.StringIO()
            stdout, sys.stdout = sys.stdout, out
            try:
                code = bp.main(["--only", "cards", "--dist", os.path.join(tmp, "dist"), "--summary", summary])
            finally:
                sys.stdout = stdout
            return code, out.getvalue()
        cards.project = lambda theme, proj, numbers: 1 / 0
        code, log = run_build()
        self.assertEqual(code, 0)                                   # the flagship still came out
        self.assertIn("::warning title=Profile cards::could not draw", log)
        self.assertTrue(os.path.exists(os.path.join(tmp, "dist", "card-ankimon-stats-frappe.svg")))
        self.assertTrue(os.path.exists(os.path.join(tmp, "dist", "stats.json")))
        self.assertFalse(os.path.exists(os.path.join(tmp, "dist", "card-shucky-frappe.svg")))
        flagship = cards.flagship_identity
        self.addCleanup(setattr, cards, "flagship_identity", flagship)
        cards.flagship_identity = lambda theme, proj: 1 / 0
        code, log = run_build()
        self.assertEqual(code, 1)
        self.assertIn("::error title=Profile cards::no card could be drawn", log)


# ------------------------------------------------------------------ README and config

class Readme(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.static = bp.static_assets(CFG)
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            cls.readme = f.read()

    def test_committed_assets_and_readme_are_current(self):
        stale = [name for name, svg in self.static.items() if bp.read_text(os.path.join(ROOT, "assets", name)) != svg]
        self.assertEqual(stale, [], "run: python3 scripts/build_profile.py")
        self.assertEqual(bp.sync_readme(self.readme, CFG, self.static), self.readme, "run: python3 scripts/build_profile.py")

    def test_every_image_in_the_readme_exists(self):
        built = set(bp.card_assets(CFG, NUMBERS)[0]) | {"snake-frappe.svg", "snake-latte.svg"}
        user = CFG["user"]
        main = re.findall(rf"raw\.githubusercontent\.com/{user}/{user}/main/assets/([\w.-]+)", self.readme)
        output = re.findall(rf"raw\.githubusercontent\.com/{user}/{user}/output/([\w.-]+)", self.readme)
        self.assertTrue(main and output)
        self.assertEqual(set(main) - set(self.static), set())
        self.assertEqual(set(output) - built, set())
        self.assertEqual(len(re.findall(r"https?://[^\s\"<>)]+\.svg", self.readme)), len(main) + len(output),
                         "every image comes from this repository")

    def test_every_project_and_image_has_a_link_and_alt_text(self):
        for proj in CFG["projects"]:
            self.assertIn(f'href="https://github.com/{proj["repo"]}"', self.readme)
        imgs = re.findall(r"<img\b[^>]*>", self.readme)
        self.assertGreaterEqual(len(imgs), 10)
        for img in imgs:
            self.assertRegex(img, r'alt="[^"]{3,}"')
            self.assertRegex(img, r'width="\d+"')
            self.assertNotIn("height=", img)            # a fixed height would squash images on phones
        self.assertEqual(self.readme.count("<picture>"), self.readme.count('media="(prefers-color-scheme: light)"'))

    def test_the_terminal_is_still_the_secret_door(self):
        m = re.search(r'<a href="([^"]+)" title="hmm\?"><picture>.*?</picture></a>', self.readme)
        self.assertTrue(m)
        self.assertTrue(m.group(1).endswith("/blob/main/secret.md"))
        self.assertIn("terminal-frappe.svg", m.group(0))
        self.assertTrue(os.path.exists(os.path.join(ROOT, "secret.md")))

    def test_sync_is_idempotent_and_leaves_other_text_alone(self):
        text = ("intro\n<!-- projects:start -->\nold\n<!-- projects:end -->\n"
                "<!-- pills:start (x) -->\n<!-- pills:end -->\n<!-- drivers:start -->\nold\n<!-- drivers:end -->\n"
                "outer https://x/main/assets/hero-frappe.svg?v=old and /main/assets/unknown.svg?v=keep\n")
        once = bp.sync_readme(text, CFG, self.static)
        self.assertEqual(bp.sync_readme(once, CFG, self.static), once)
        self.assertTrue(once.startswith("intro\n<!-- projects:start -->\n<a href="))
        self.assertNotIn("\nold\n", once)
        self.assertIn(f"hero-frappe.svg?v={bp.token(self.static['hero-frappe.svg'])}", once)
        self.assertIn("unknown.svg?v=keep", once)

    def test_a_lost_marker_is_an_error_not_a_silent_skip(self):
        for key in ("pills", "projects", "drivers"):
            for broken in (self.readme.replace(f"<!-- {key}:end -->", ""),
                           self.readme.replace(f"<!-- {key}:end -->", f"<!-- {key}:emd -->"),
                           re.sub(rf"<!-- {key}:start[^>]*-->", "", self.readme)):
                self.assertNotEqual(broken, self.readme)
                with self.assertRaises(bp.ReadmeError, msg=key) as caught:
                    bp.sync_readme(broken, CFG, self.static)
                self.assertIn(f"{key}:start", str(caught.exception))

    def test_a_section_without_entries_needs_no_markers(self):
        cfg = dict(CFG, drivers=[])
        text = re.sub(r"<!-- drivers:start.*?<!-- drivers:end -->\n", "", self.readme, flags=re.S)
        bp.sync_readme(text, cfg, bp.static_assets(cfg))

    def test_his_words_stay_real_text(self):
        self.assertIn("<sub>\U0001F40D watch the snake eat my commits</sub>", self.readme)
        self.assertRegex(self.readme, r'Clawd[^<]*<a href="https://petdex\.dev/pets/clawd-4">@fecet')

    def test_config(self):
        self.assertEqual(sum(1 for p in CFG["projects"] if p.get("flagship")), 1)
        for proj in CFG["projects"]:
            self.assertRegex(proj["repo"], r"^[\w.-]+/[\w.-]+$")
            self.assertTrue(proj["description"])
        self.assertEqual(bp.slug("My Repo!"), "my-repo")

    def test_committed_numbers_are_wellformed(self):
        # data/stats.json is only a last resort and may lag behind profile.json: a project it
        # does not know yet simply shows no counts until a live run. But what it does say must be usable.
        path = os.path.join(ROOT, "data", "stats.json")
        if not os.path.exists(path):
            return
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        self.assertIsInstance(doc.get("repos"), dict)
        self.assertEqual(set(stats.read_known(path)), set(doc["repos"]), "every entry needs integer stars (and forks)")
        for repo in doc["repos"]:
            self.assertRegex(repo, r"^[\w.-]+/[\w.-]+$")

    def test_a_new_project_needs_nothing_but_its_config_entry(self):
        cfg = json.loads(json.dumps(CFG))
        cfg["projects"].append({"repo": "h0tp-ftw/brand-new", "slug": "brand-new", "description": "Just added", "language": "Go"})
        numbers = stats.gather([p["repo"] for p in cfg["projects"]], live=False,
                               committed=stats.read_known(os.path.join(ROOT, "data", "stats.json")), log=lambda *_: None)
        self.assertEqual(numbers["h0tp-ftw/brand-new"]["source"], "none")
        files, failed = bp.card_assets(cfg, numbers)
        self.assertEqual(failed, [])
        self.assertNotIn(tiles.ICON_STAR, files["card-brand-new-frappe.svg"])
        self.assertIn('href="https://github.com/h0tp-ftw/brand-new"', bp.projects_block(cfg))


# ------------------------------------------------------------------ publishing

def run(cmd, cwd, check=True, env=None):
    res = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True,
                         env=dict(os.environ, RETRY_PAUSE="0", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull, **(env or {})))
    if check and res.returncode:
        raise AssertionError(f"{cmd} failed:\n{res.stdout}")
    return res


@unittest.skipUnless(shutil.which("git") and shutil.which("bash"), "needs git and bash")
class Publishing(unittest.TestCase):
    SVG = '<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>'

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.remote = os.path.join(self.tmp, "remote.git")
        self.work = os.path.join(self.tmp, "work")
        run(["git", "init", "-q", "--bare", self.remote], self.tmp)
        run(["git", "init", "-q", self.work], self.tmp)
        run(["git", "remote", "add", "origin", self.remote], self.work)
        with open(os.path.join(self.work, "README.md"), "w") as f:
            f.write("main\n")
        run(["git", "add", "."], self.work)
        run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"], self.work)
        self.dist = os.path.join(self.work, "dist")

    def fill(self, files):
        shutil.rmtree(self.dist, True)
        os.makedirs(self.dist)
        for name, text in files.items():
            with open(os.path.join(self.dist, name), "w", encoding="utf-8") as f:
                f.write(text)

    def publish(self, check=True, remote="origin"):
        return run(["bash", os.path.join(HERE, "publish_output.sh"), "dist", "output", remote], self.work, check)

    def published(self):
        names = run(["git", "ls-tree", "-r", "--name-only", "output"], self.remote).stdout.split()
        return {name: run(["git", "show", f"output:{name}"], self.remote).stdout for name in names}

    def head(self):
        return run(["git", "rev-parse", "output"], self.remote).stdout.strip()

    def test_first_publish_creates_the_branch(self):
        self.fill({"a.svg": self.SVG, "stats.json": "{}"})
        self.publish()
        self.assertEqual(self.published(), {"a.svg": self.SVG, "stats.json": "{}"})
        self.assertEqual(run(["git", "status", "--porcelain", "--untracked-files=no"], self.work).stdout, "")

    def test_files_that_were_not_rebuilt_are_kept(self):
        self.fill({"snake.svg": self.SVG, "card.svg": self.SVG})
        self.publish()
        newer = self.SVG.replace('width="1"', 'width="2"')
        self.fill({"card.svg": newer})                            # the snake failed this time
        out = self.publish().stdout
        self.assertIn("kept   snake.svg", out)
        self.assertEqual(self.published(), {"snake.svg": self.SVG, "card.svg": newer})

    def test_broken_files_never_replace_good_ones(self):
        self.fill({"card.svg": self.SVG, "stats.json": '{"a": 1}'})
        self.publish()
        self.fill({"card.svg": "<svg", "stats.json": "", "new.svg": "<html>nope</html>", "ok.svg": self.SVG})
        out = self.publish().stdout
        self.assertEqual(self.published(), {"card.svg": self.SVG, "stats.json": '{"a": 1}', "ok.svg": self.SVG})
        self.assertEqual(out.count("was empty or malformed"), 3)

    def test_kept_files_keep_their_name_mode_and_kind(self):
        # whatever else lives on the branch: odd names, an executable, a symlink, a folder
        self.fill({"a.svg": self.SVG, "caf\u00e9 \u2014 na\u00efve.txt": "bonjour\n", "run.sh": "#!/bin/sh\n"})
        os.makedirs(os.path.join(self.dist, "sub dir"))
        with open(os.path.join(self.dist, "sub dir", "note.txt"), "w") as f:
            f.write("nested\n")
        os.chmod(os.path.join(self.dist, "run.sh"), 0o755)
        os.symlink("a.svg", os.path.join(self.dist, "link.svg"))
        self.publish()
        before = run(["git", "ls-tree", "-r", "output"], self.remote).stdout
        self.assertIn("100755", before)
        self.assertIn("120000", before)
        newer = self.SVG.replace('width="1"', 'width="5"')
        self.fill({"a.svg": newer})
        out = self.publish().stdout
        self.assertEqual(out.count("kept   "), 4)
        after = run(["git", "ls-tree", "-r", "output"], self.remote).stdout
        self.assertEqual([line for line in before.splitlines() if "a.svg" not in line.split("\t")[1] or "link" in line],
                         [line for line in after.splitlines() if "a.svg" not in line.split("\t")[1] or "link" in line])
        self.assertEqual(run(["git", "show", "output:a.svg"], self.remote).stdout, newer)
        names = run(["git", "-c", "core.quotePath=false", "ls-tree", "-r", "--name-only", "output"], self.remote).stdout
        self.assertIn("caf\u00e9 \u2014 na\u00efve.txt", names)
        self.assertIn("sub dir/note.txt", names)
        self.fill({"a.svg": newer})
        self.assertIn("nothing changed", self.publish().stdout)

    def test_nothing_changed_means_no_commit(self):
        self.fill({"a.svg": self.SVG})
        self.publish()
        before = self.head()
        self.fill({"a.svg": self.SVG})
        self.assertIn("nothing changed", self.publish().stdout)
        self.assertEqual(self.head(), before)

    def test_the_branch_is_a_single_snapshot(self):
        self.fill({"a.svg": self.SVG})
        self.publish()
        self.fill({"a.svg": self.SVG.replace('width="1"', 'width="3"')})
        self.publish()
        self.assertEqual(run(["git", "rev-list", "--count", "output"], self.remote).stdout.strip(), "1")

    def test_unreachable_remote_publishes_nothing(self):
        self.fill({"a.svg": self.SVG})
        self.publish()
        before = self.head()
        self.fill({"b.svg": self.SVG})
        res = self.publish(check=False, remote=os.path.join(self.tmp, "nowhere.git"))
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("nothing was published", res.stdout)
        self.assertEqual(self.head(), before)

    def test_nothing_to_publish_is_an_error(self):
        self.fill({"a.svg": ""})
        res = self.publish(check=False)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("nothing to publish", res.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=1)
