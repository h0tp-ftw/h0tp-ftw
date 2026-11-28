# Maintaining the profile README

The README is a handful of SVG images. Nothing in them depends on a web font, a badge service or a script: text is drawn as outlines, colours are Catppuccin (Frappé for dark mode, Latte for light), and each image is its own link.

## Change something

Everything the art says lives in **`profile.json`**: the hero texts, the terminal lines and rotating words, the buttons, the project list, the daily drivers.

```sh
$EDITOR profile.json
python3 scripts/build_profile.py     # rebuilds assets/, previews the cards in dist/, syncs README.md
python3 scripts/test_build.py        # offline checks, a few seconds
git add -A && git commit
```

- **Add a project:** add an entry to `"projects"` (`repo`, `description`, optional `language` and `title`; backticks in the description become code chips). One entry has `"flagship": true` and gets the two large tiles. The build rewrites the block between `<!-- projects:start -->` and `<!-- projects:end -->` in the README; the workflow draws the card, with its numbers, on the next push. Nothing else is needed — `data/stats.json` does not have to know the project (until a live run has seen it, its card just shows no counts).
- **Buttons and daily drivers** work the same way (`"pills"`, `"drivers"`; their README blocks are generated too). Everything else in README.md is written by hand and left alone. The three blocks live between `<!-- name:start -->` and `<!-- name:end -->` lines; if one of those lines goes missing the build and the tests stop and say so.
- **Long texts** are handled, not pretty: names shrink a little and are then cut with "…"; descriptions wrap to two lines (three on the flagship) and are cut after that; a terminal line longer than 51 characters makes the whole terminal's type smaller (12px down to 10px at 61 characters) and is cut beyond that.
- **Cache:** GitHub caches images hard. The build puts a `?v=<hash of the file>` on every image that lives on `main`, so a changed image gets a new address by itself.
- **A character shows up as `?`:** the glyph table only carries ASCII plus `· — – ’ ‘ “ ” … é × •`. Add the character to `CHARS` in `scripts/extract_glyphs.py` and re-run it (needs `pip install fonttools brotli` and the three `@fontsource` npm packages; nothing else ever needs them). Emoji are dropped: they would look different on every system.

## What is where

| Path | What |
| --- | --- |
| `profile.json` | all texts, links, projects |
| `assets/*.svg` | images that never change by themselves (hero, terminal, buttons, labels, daily drivers, footer) — committed |
| `output` branch | images with live data: project cards, the snake on its card, `stats.json` — published by the workflow, never edited by hand |
| `data/stats.json` | last known stars/forks: the last resort when neither GitHub's API nor the `output` branch can be read, and what a local build without `--live` shows. Optional and allowed to lag (`python3 scripts/build_profile.py --live --save-numbers` refreshes it) |
| `scripts/build_profile.py` | the one entry point; `scripts/art/` holds the drawing code (`tiles.py` static tiles, `cards.py` live tiles, `sprites.py` pixel art, `stats.py` numbers, `core.py` text and colours) |
| `scripts/glyphs.json` | letter outlines of Outfit, Inter and JetBrains Mono (see `scripts/licenses/`) |
| `scripts/publish_output.sh` | pushes `dist/` to the `output` branch without ever dropping or emptying a file |
| `secret.md` | the page behind the terminal. The terminal image must stay wrapped in that link (a test checks it) |

## The workflow (`.github/workflows/snake.yml`)

Runs twice a day, on every push to `main`, and by hand (Actions → "Generate profile assets" → Run workflow). In order: checkout → tests → fetch what is published → snake in snk's palettes → snake in Catppuccin colours → cards with live numbers → publish → verdict. Each step may fail alone:

- GitHub's API does not answer (after 4 tries): the cards are drawn with the numbers published last time, then with `data/stats.json`; the run's summary says which. A repository nobody has numbers for gets a card without counts (a dash on the flagship), never a made-up 0.
- One project's card cannot be drawn: the others are still built, that one keeps its published card, and the run carries a warning.
- The snake action fails, or writes an empty file: the published snake stays. If only the Catppuccin variant fails, the card shows snk's own palette.
- A file comes out empty or malformed: it is not published; the old one stays.
- The `output` branch cannot be read: nothing is pushed at all.

The run ends red when tests, all cards, publishing or both snake steps fail; smaller things are warnings. The README keeps showing the last good images either way. The job summary lists every number and where it came from.

The only third-party code in the job is [Platane/snk](https://github.com/Platane/snk) at the moving tag `@v3`, as before the redesign (the checkout is plain git). It receives the job's token like any action. To pin it, replace `@v3` with the full commit SHA of a release you trust — that could not be looked up from where this was written.

## Going live (once)

The cards are served from the `output` branch, and only the *new* workflow puts them there. Two ways:

1. **Simple:** merge to `main`. The push starts the new workflow; until it finishes (a minute or two, plus up to ~5 minutes of GitHub's image cache) the card and snake-card images show their alt text. Nothing gets stuck.
2. **No gap:** push the branch without merging, then Actions → "Generate profile assets" → Run workflow → pick the branch. That run uses the branch's workflow and publishes the cards next to the two snakes the current README shows. When it is green, merge **right away**: until the merge, the *old* workflow on `main` still runs at 00:00 and 12:00 UTC and on every push to `main`, and it replaces the whole `output` branch with just its two snake files — the cards would be gone again until the first new run.

If the very first run fails at the cards step, the cards stay missing until a run succeeds (there are no committed copies of them); the snake falls back to the one already published.

## Layout rules worth keeping

- Tiles are 408px wide with their own transparent margin; two sit side by side when the README column is at least 816px (GitHub's profile page on a window of ~1250px or more), stack centred below that, and fill the width on a phone. Keep the two links of a row on one line with no space between them.
- Give images a `width` but never a `height` (a fixed height squashes them on phones).
- With the texts as they are now, nothing in a tile is set smaller than 12px (a test checks it): a phone shows the tile at about 80%, which leaves ~9.5px. The one way to get below that is a terminal line of more than 51 characters (see above) — keep them short. No words in the 816px snake image at all: it shrinks to 40% on a phone; its caption is a line of real text in the README.
- Small text in the Latte files goes through `doc.ink()`, which darkens a palette colour (same hue) until it reaches 4.5:1 on its background; Frappé's colours pass as they are. A test measures every run of text.
- Animations are stepped CSS only (no SMIL: it repaints the whole image on every frame), and the first frame is always the finished picture — some viewers show nothing else. `prefers-reduced-motion` switches them off where the browser passes that setting into images.
