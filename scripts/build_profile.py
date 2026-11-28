#!/usr/bin/env python3
"""Build every image the profile README shows.  Standard library only.

    python3 scripts/build_profile.py            # everything, with the last known numbers
    python3 scripts/build_profile.py --live     # ... asking the GitHub API for the numbers
    python3 scripts/build_profile.py --check    # exit 1 if assets/ or README.md are stale

What goes where
    assets/   committed on main      hero, terminal, pills, section labels, daily drivers, footer
    dist/     published to 'output'  project cards (live stars/forks), the snake card, stats.json
    README.md the project and daily-driver blocks and the ?v= cache tokens are kept in sync

Edit profile.json to change names, texts, projects or links, then run this script.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import xml.dom.minidom as minidom

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from art import cards, core, stats, tiles  # noqa: E402

ROOT = core.ROOT
THEMES = core.THEMES                    # ("frappe", "latte") = dark, light
SECTIONS = [                            # (file stem, index, path, accent)
    ("label-projects", "01", "~/projects", "projects"),
    ("label-drivers", "02", "~/daily-drivers", "setup"),
    ("label-contributions", "03", "~/contributions", "stars"),
]


# ---------------------------------------------------------------- config

def load_config(path=None):
    with open(path or os.path.join(ROOT, "profile.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    for key in ("user", "name", "tagline", "lede", "terminal", "projects", "pills", "drivers"):
        if key not in cfg:
            raise SystemExit(f"profile.json: missing \"{key}\"")
    seen = set()
    for proj in cfg["projects"]:
        if "/" not in proj["repo"]:
            proj["repo"] = f"{cfg['user']}/{proj['repo']}"
        proj["slug"] = slug(proj["repo"].split("/")[-1])
        if proj["slug"] in seen:
            raise SystemExit(f"profile.json: two projects would share the file name card-{proj['slug']}")
        seen.add(proj["slug"])
        proj["description"] = proj.get("description") or ""     # null / missing -> empty, never "None"
    return cfg


def slug(text):
    return re.sub(r"[^a-z0-9._-]+", "-", str(text).lower()).strip("-") or "x"


def pairs(items):
    return [items[i:i + 2] for i in range(0, len(items), 2)]


# ---------------------------------------------------------------- what to build

def static_assets(cfg):
    """{file name: svg} for everything that lives in assets/ (both themes)."""
    out = {}
    for theme in THEMES:
        out[f"hero-{theme}.svg"] = tiles.hero(theme, cfg)
        out[f"terminal-{theme}.svg"] = tiles.terminal(theme, cfg)
        for pill in cfg["pills"]:
            out[f"pill-{slug(pill['id'])}-{theme}.svg"] = tiles.pill(
                theme, pill["label"], pill.get("note", ""), pill.get("kind", "ghost"), pill.get("glyph"))
        for stem, index, path, accent in SECTIONS:
            out[f"{stem}-{theme}.svg"] = tiles.eyebrow(theme, index, path, accent)
        for i, pair in enumerate(pairs(cfg["drivers"]), 1):
            out[f"drivers-{i}-{theme}.svg"] = tiles.drivers(theme, pair)
        out[f"footer-{theme}.svg"] = tiles.footer(theme, cfg)
    return out


def card_assets(cfg, numbers, log=print):
    """({file name: svg}, [repos whose card could not be drawn]) - both themes.

    Each project is drawn on its own: if one entry makes the generator fail,
    the others are still built (and the failed one keeps its published card)."""
    out, failed = {}, []
    for proj in cfg["projects"]:
        known = numbers.get(proj["repo"], {})
        proj = dict(proj, language=proj.get("language") or known.get("language"))
        try:
            files = {}
            for theme in THEMES:
                if proj.get("flagship"):        # two tiles: identity + numbers
                    files[f"card-{proj['slug']}-{theme}.svg"] = cards.flagship_identity(theme, proj)
                    files[f"card-{proj['slug']}-stats-{theme}.svg"] = cards.flagship_numbers(theme, proj, known)
                else:
                    files[f"card-{proj['slug']}-{theme}.svg"] = cards.project(theme, proj, known)
        except Exception as err:
            failed.append(proj["repo"])
            log(f"  ! card for {proj['repo']}: {type(err).__name__}: {err}")
            continue
        out.update(files)
    return out, failed


def is_svg(text):
    """True for a non-empty, well-formed document whose root is <svg>."""
    try:
        return bool(text) and minidom.parseString(text.encode("utf-8")).documentElement.tagName == "svg"
    except Exception:
        return False


def read_text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return ""


def snake_assets(snake_dir, previous, log=print):
    """The snake, as generated by Platane/snk, put on a card.

    Looks for  <snake_dir>/themed-<theme>.svg  (Catppuccin colours) and
    <snake_dir>/plain-{light,dark}.svg  (snk's own palettes).  Whatever is
    missing or broken is skipped: the previously published file then stays."""
    out, notes = {}, []
    plain = {"latte": ("plain-light.svg", "snake.svg"), "frappe": ("plain-dark.svg", "snake-dark.svg")}

    def load(name):
        """The file's text if it is a usable SVG, else "" (and a note if it exists but is not)."""
        if not snake_dir:
            return ""
        path = os.path.join(snake_dir, name)
        text = read_text(path)
        if is_svg(text):
            return text
        if os.path.exists(path):
            notes.append(f"{name}: the snake action wrote an empty or malformed file - ignored")
        return ""
    for theme in THEMES:
        raw_name, legacy = plain[theme]
        raw = load(raw_name)
        if raw:
            out[legacy] = raw                       # the plain snake, under its old name
        themed = load(f"themed-{theme}.svg")
        target = f"snake-{theme}.svg"
        sources = [("Catppuccin colours", themed), ("snk's own palette", raw)]
        if previous and not os.path.exists(os.path.join(previous, target)):
            # first run after the redesign: dress up the snake that is already published
            sources.append(("the snake published earlier", read_text(os.path.join(previous, legacy))))
        for label, source in sources:
            if not is_svg(source):
                continue
            try:
                carded = cards.snake_card(theme, source)
            except Exception as err:                # never let the wrapper take the snake down
                carded = None
                log(f"  ! snake card ({theme}): {err}")
            if carded and is_svg(carded):
                out[target] = carded
                notes.append(f"{target}: new, {label}")
            else:
                out[target] = source
                notes.append(f"{target}: new, {label}, without the card")
            break
        else:
            notes.append(f"{target}: no new snake" + (", keeping the published one" if previous else ""))
    return out, notes


# ---------------------------------------------------------------- README

def raw_url(cfg, branch, name):
    return f"https://raw.githubusercontent.com/{cfg['user']}/{cfg['user']}/{branch}/{name}"


def token(svg):
    return hashlib.sha1(svg.encode("utf-8")).hexdigest()[:8]


def picture(cfg, stem, alt, width, branch="output", tokens=None):
    """<picture> with the Latte file for light mode and the Frappe file otherwise."""
    def url(theme):
        name = f"{stem}-{theme}.svg"
        if branch == "main":
            v = (tokens or {}).get(name)
            return raw_url(cfg, "main", "assets/" + name) + (f"?v={v}" if v else "")
        return raw_url(cfg, branch, name)
    return (f'<picture><source media="(prefers-color-scheme: light)" srcset="{url("latte")}">'
            f'<img alt="{core.esc(alt)}" src="{url("frappe")}" width="{width}"></picture>')


def projects_block(cfg):
    rows, small = [], []
    for proj in cfg["projects"]:
        name = proj.get("title") or proj["repo"].split("/")[-1]
        alt = f"{name} \u2014 {cards.plain(proj['description'])}" + (f" ({proj['language']})" if proj.get("language") else "")
        href = core.esc(f"https://github.com/{proj['repo']}")
        link = f'<a href="{href}">' + picture(cfg, f"card-{proj['slug']}", alt, tiles.TILE_W) + "</a>"
        if proj.get("flagship"):                # identity tile + numbers tile, one row
            rows.append(link + f'<a href="{href}">' + picture(
                cfg, f"card-{proj['slug']}-stats", f"{name}: stars and forks \u2014 open on GitHub", tiles.TILE_W) + "</a>")
        else:
            small.append(link)
    for pair in pairs(small):
        rows.append("".join(pair))              # no whitespace: the tiles carry their own gap
    return "\n<br>\n".join(rows)


def svg_width(svg):
    return int(float(re.search(r'<svg[^>]*\bwidth="([\d.]+)"', svg).group(1)))


def pills_block(cfg, static, tokens):
    links = []
    for pill in cfg["pills"]:
        stem = f"pill-{slug(pill['id'])}"
        alt = pill["label"] + (f": {pill['note']}" if pill.get("note") else "")
        links.append(f'<a href="{core.esc(pill["href"])}">'
                     + picture(cfg, stem, alt, svg_width(static[f"{stem}-frappe.svg"]), "main", tokens) + "</a>")
    return "".join(links)


def drivers_block(cfg, tokens):
    links = []
    for i, pair in enumerate(pairs(cfg["drivers"]), 1):
        alt = " \u00b7 ".join(f"{d['name']} ({d['kind']})" for d in pair)
        links.append(f'<a href="{core.esc(cfg["links"]["setup"])}">' + picture(cfg, f"drivers-{i}", alt, tiles.TILE_W, "main", tokens) + "</a>")
    return "".join(links)


class ReadmeError(ValueError):
    """README.md lost one of the marker pairs the generated blocks live between."""


def sync_readme(text, cfg, static):
    """Regenerate the marked blocks and refresh every ?v= token of a main asset.
    Raises ReadmeError when a block has something to show but its markers are gone -
    otherwise that block would silently stop following profile.json."""
    tokens = {name: token(svg) for name, svg in static.items()}
    blocks = (("pills", cfg["pills"], pills_block(cfg, static, tokens)),
              ("projects", cfg["projects"], projects_block(cfg)),
              ("drivers", cfg["drivers"], drivers_block(cfg, tokens)))
    missing = []
    for key, items, body in blocks:
        pattern = re.compile(rf"(<!-- {key}:start[^>]*-->\n)(?:.*?\n)?(<!-- {key}:end -->)", re.S)
        if not pattern.search(text):
            if items:
                missing.append(key)
            continue
        text = pattern.sub(lambda m: m.group(1) + body + "\n" + m.group(2), text)
    if missing:
        raise ReadmeError("README.md: cannot find the marker pair for " + ", ".join(
            f"<!-- {key}:start --> ... <!-- {key}:end -->" for key in missing)
            + " (each marker on its own line; put them back where the block belongs)")

    def fresh(m):
        name = m.group(2)
        return m.group(1) + name + (f"?v={tokens[name]}" if name in tokens else (m.group(3) or ""))
    return re.sub(r"(/main/assets/)([\w.-]+\.svg)(\?v=\w+)?", fresh, text)


# ---------------------------------------------------------------- writing

def write_files(folder, files):
    """Write {name: text}; returns [(name, size, changed)]."""
    os.makedirs(folder, exist_ok=True)
    report = []
    for name, text in sorted(files.items()):
        path = os.path.join(folder, name)
        changed = read_text(path) != text
        if changed:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        report.append((name, len(text.encode("utf-8")), changed))
    return report


def numbers_sentence(numbers, live):
    """One plain sentence on where the numbers came from (summary and warning)."""
    stale = [r for r, s in numbers.items() if s["source"] in ("published", "committed")]
    unknown = [r for r, s in numbers.items() if s["source"] == "none"]
    if not stale and not unknown:
        return "All numbers came live from the GitHub API."
    parts = []
    if stale:
        parts.append(f"{len(stale)} drawn with the last known numbers ({', '.join(stale)})")
    if unknown:
        parts.append(f"{len(unknown)} with no known numbers at all, so their cards show none ({', '.join(unknown)})")
    lead = (f"{len(stale) + len(unknown)} of {len(numbers)} repositories could not be read from the GitHub API"
            if live else "Built without asking the GitHub API")
    return lead + ": " + "; ".join(parts) + "."


def summary_markdown(numbers, report, snake_notes, live, failed=()):
    lines = ["## Profile assets", "", numbers_sentence(numbers, live)]
    lines += ["", "| Repository | Stars | Forks | Numbers from |", "| --- | ---: | ---: | --- |"]
    for repo, s in numbers.items():
        note = f" \u2014 {s['note']}" if s.get("note") else ""
        shown = (s["stars"], s["forks"]) if s["source"] != "none" else ("\u2013", "\u2013")
        lines.append(f"| {repo} | {shown[0]} | {shown[1]} | {s['source']}{note} |")
    if failed:
        lines += ["", "**Cards that could not be drawn** (the published ones stay): " + ", ".join(failed)]
    lines += ["", "**Snake**", ""] + [f"- {note}" for note in (snake_notes or ["not built in this run"])]
    lines += ["", f"**Files built** \u2014 {len(report)}, {sum(s for _, s, _ in report) / 1024:.0f} KB in total", ""]
    lines += [f"- {name} ({size / 1024:.1f} KB)" for name, size, _ in report]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", choices=("all", "static", "cards"), default="all")
    ap.add_argument("--live", action="store_true", help="ask the GitHub API for stars and forks")
    ap.add_argument("--dist", default=os.path.join(ROOT, "dist"), help="where cards and the snake go")
    ap.add_argument("--previous", help="folder with the files published last time (the output branch)")
    ap.add_argument("--snake-dir", help="folder where Platane/snk wrote its SVGs")
    ap.add_argument("--summary", help="append a Markdown summary to this file")
    ap.add_argument("--save-numbers", action="store_true", help="also refresh data/stats.json")
    ap.add_argument("--check", action="store_true", help="only verify assets/ and README.md are current")
    args = ap.parse_args(argv)
    cfg = load_config()
    readme_path = os.path.join(ROOT, "README.md")

    static = static_assets(cfg)
    if args.check:
        stale = [name for name, svg in static.items() if read_text(os.path.join(ROOT, "assets", name)) != svg]
        readme = read_text(readme_path)
        try:
            if sync_readme(readme, cfg, static) != readme:
                stale.append("README.md")
        except ReadmeError as err:
            print(err)
            return 1
        if stale:
            print("stale (run python3 scripts/build_profile.py):", ", ".join(stale))
            return 1
        print(f"assets/ ({len(static)} files) and README.md are current")
        return 0

    if args.only in ("all", "static"):
        report = write_files(os.path.join(ROOT, "assets"), static)
        print(f"assets/: {len(report)} files, {sum(s for _, s, _ in report) / 1024:.0f} KB, "
              f"{sum(1 for r in report if r[2])} changed")
        readme = read_text(readme_path)
        try:
            synced = sync_readme(readme, cfg, static) if readme else readme
        except ReadmeError as err:
            print(err)
            return 1
        if readme and synced != readme:
            with open(readme_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(synced)
            print("README.md: blocks / cache tokens updated")

    if args.only in ("all", "cards"):
        published = stats.read_known(os.path.join(args.previous, "stats.json")) if args.previous else {}
        committed = stats.read_known(os.path.join(ROOT, "data", "stats.json"))
        repos = [p["repo"] for p in cfg["projects"]]
        print("numbers:" + (" asking the GitHub API" if args.live else " last known (use --live to refresh)"))
        numbers = stats.gather(repos, live=args.live, token=os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN"),
                               published=published, committed=committed)
        for repo, s in numbers.items():
            print(f"  {repo}: " + (f"{s['stars']} stars, {s['forks']} forks" if s["source"] != "none" else "no numbers known")
                  + f" ({s['source']})")
        files, failed = card_assets(cfg, numbers)
        snake, snake_notes = snake_assets(args.snake_dir, args.previous) if (args.snake_dir or args.previous) else ({}, [])
        files.update(snake)
        # stats.json: keep the old timestamp when nothing changed, so the publish step can skip
        when = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        prev_doc = read_text(os.path.join(args.previous, "stats.json")) if args.previous else ""
        doc = stats.dump(numbers, when)
        try:
            prev_json = json.loads(prev_doc)
            if prev_json.get("repos") == json.loads(doc)["repos"] and prev_json.get("updated"):
                doc = stats.dump(numbers, prev_json["updated"])
        except (ValueError, AttributeError):
            pass
        files["stats.json"] = doc
        report = write_files(args.dist, files)
        print(f"{os.path.relpath(args.dist, ROOT)}/: {len(report)} files, {sum(s for _, s, _ in report) / 1024:.0f} KB")
        for note in snake_notes:
            print("  snake:", note)
        if args.save_numbers and any(s["source"] == "live" for s in numbers.values()):
            os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
            with open(os.path.join(ROOT, "data", "stats.json"), "w", encoding="utf-8") as f:
                f.write(stats.dump(numbers, when))
            print("data/stats.json refreshed")
        # what needs a look goes into the log as GitHub annotations, and into the summary
        if args.live and any(s["source"] != "live" for s in numbers.values()):
            print("::warning title=Profile cards::" + numbers_sentence(numbers, True))
        if failed:
            print(f"::warning title=Profile cards::could not draw the card(s) for {', '.join(failed)}; "
                  "the published version stays")
        if args.snake_dir:
            for note in snake_notes:
                if "no new snake" in note or "malformed" in note:
                    print("::warning title=Snake::" + note)
        if args.summary:
            with open(args.summary, "a", encoding="utf-8") as f:
                f.write(summary_markdown(numbers, report, snake_notes, args.live, failed))
        if failed and len(failed) == len(cfg["projects"]):
            print("::error title=Profile cards::no card could be drawn")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
