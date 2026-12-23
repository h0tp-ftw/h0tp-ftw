# Third-party material in the README art

The images in this repository carry no fonts and load nothing from the network: every letter is an outline copied from one of three open fonts, and the pixel art is redrawn as plain SVG shapes.

| What | Source | Licence |
| --- | --- | --- |
| Glyph outlines in `scripts/glyphs.json` (and, through it, the text in every generated SVG) — display face | [Outfit](https://github.com/Outfitio/Outfit-Fonts) 500/600/700, from npm `@fontsource/outfit` 5.3.0 — Copyright 2021 The Outfit Project Authors | SIL Open Font License 1.1 — [`OFL-Outfit.txt`](OFL-Outfit.txt) |
| … body face | [Inter](https://github.com/rsms/inter) 400/500/600, from npm `@fontsource/inter` 5.3.0 — Copyright 2016 The Inter Project Authors | SIL Open Font License 1.1 — [`OFL-Inter.txt`](OFL-Inter.txt) |
| … monospace | [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) 400/500/700, from npm `@fontsource/jetbrains-mono` 5.3.0 — Copyright 2020 The JetBrains Mono Project Authors | SIL Open Font License 1.1 — [`OFL-JetBrainsMono.txt`](OFL-JetBrainsMono.txt) |
| Star and fork icons (two paths in `scripts/art/tiles.py`) | [Octicons](https://github.com/primer/octicons), npm `@primer/octicons` 19.42.0 — Copyright (c) 2026 GitHub Inc. | MIT — [`MIT-Octicons.txt`](MIT-Octicons.txt) |
| Discord mark on the Discord button | [Simple Icons](https://simpleicons.org) | CC0 1.0 (the artwork; "Discord" and its logo are trademarks of Discord Inc.) |
| Clawd, the orange pixel creature | "Clawd · Original Claude Code pixel mascot by @fecet on petdex.dev" (the portfolio site's own credit) — [petdex.dev/pets/clawd-4](https://petdex.dev/pets/clawd-4); redrawn here as SVG rectangles from the idle frame the site uses | credited as on the portfolio site, and in the README's last line; no licence text is published with the sprite that we know of |
| The sleeping cat in the footer (two frames, redrawn as SVG rectangles in `scripts/art/sprites.py`) | the sprite sheet of [oneko.js](https://github.com/adryd325/oneko.js) by adryd325, which the portfolio site ships; the cat itself is the classic *Neko* by Masayuki Koba | MIT — [`MIT-oneko.txt`](MIT-oneko.txt) |
| Colours | [Catppuccin](https://github.com/catppuccin/catppuccin) Frappé and Latte | MIT |

`scripts/glyphs.json` is a converted subset of the three fonts (about a hundred characters per weight, outlines and kerning only), so it stays under the SIL Open Font License like the fonts themselves; it does not use their names as its own. Text drawn with the outlines — the SVG files — is ordinary artwork and carries no font licence.
