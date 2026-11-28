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

- **Add a project:** add an entry to `"projects"` (`repo`, `description`, optional `language` and `title`; backticks in the description become code chips). One entry has `"flagship": true` and gets the two large tiles. The build rewrites the block between `<!-- projects:start -->` and `<!-- projects:end -->` in the README; the workflow draws the card on the next push.
- **Buttons and daily drivers** work the same way (`"pills"`, `"drivers"`; their README blocks are generated too). Everything else in README.md is written by hand and left alone.
- **Cache:** GitHub caches images hard. The build puts a `?v=<hash of the file>` on every image that lives on `main`, so a changed image gets a new address by itself.
- **A character shows up as `?`:** the glyph table only carries ASCII plus `· — – ’ ‘ “ ” … é × •`. Add the character to `CHARS` in `scripts/extract_glyphs.py` and re-run it (needs `pip install fonttools brotli` and the three `@fontsource` npm packages; nothing else ever needs them). Emoji are dropped: they would look different on every system.

## What is where

| Path | What |
| --- | --- |
| `profile.json` | all texts, links, projects |
| `assets/*.svg` | images that never change by themselves (hero, terminal, buttons, labels, daily drivers, footer) — committed |
| `output` branch | images with live data: project cards, the snake on its card, `stats.json` — published by the workflow, never edited by hand |
| `data/stats.json` | last known stars/forks, used when neither GitHub's API nor the `output` branch can be read (`python3 scripts/build_profile.py --live --save-numbers` refreshes it) |
| `scripts/build_profile.py` | the one entry point; `scripts/art/` holds the drawing code (`tiles.py` static tiles, `cards.py` live tiles, `sprites.py` pixel art, `stats.py` numbers, `core.py` text and colours) |
| `scripts/glyphs.json` | letter outlines of Outfit, Inter and JetBrains Mono (see `scripts/licenses/`) |
| `scripts/publish_output.sh` | pushes `dist/` to the `output` branch without ever dropping or emptying a file |
| `secret.md` | the page behind the terminal. The terminal image must stay wrapped in that link (a test checks it) |

## The workflow (`.github/workflows/snake.yml`)

Runs twice a day, on every push to `main`, and by hand. In order: tests → fetch what is published → snake in snk's palettes → snake in Catppuccin colours → cards with live numbers → publish → verdict. Each step may fail alone:

- GitHub's API does not answer (after 4 tries): the cards are drawn with the numbers published last time; the run's summary says which.
- The snake action fails: the published snake stays. If only the Catppuccin variant fails, the card shows snk's own palette.
- A file comes out empty or malformed: it is not published; the old one stays.
- The `output` branch cannot be read: nothing is pushed at all.

The run ends red when something needs a look, but the README keeps showing the last good images either way. The job summary lists every number and where it came from.

## Layout rules worth keeping

- Tiles are 408px wide with their own transparent margin; two sit side by side in GitHub's README column and wrap to full width on a phone. Keep the two links of a row on one line with no space between them.
- Give images a `width` but never a `height` (a fixed height squashes them on phones).
- Animations are CSS or SMIL only, stepped, and the first frame is always the finished picture — some viewers show nothing else. `prefers-reduced-motion` switches them off.
