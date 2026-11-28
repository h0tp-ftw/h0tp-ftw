# Third-party material in the README art

The images in this repository carry no fonts and load nothing from the network: every letter is an outline copied from one of three open fonts, and the pixel art is redrawn as plain SVG shapes.

| What | Source | Licence |
| --- | --- | --- |
| Glyph outlines in `scripts/glyphs.json` (and, through it, the text in every generated SVG) — display face | [Outfit](https://github.com/Outfitio/Outfit-Fonts) 500/600/700, from npm `@fontsource/outfit` 5.3.0 — Copyright 2021 The Outfit Project Authors | SIL Open Font License 1.1 — [`OFL-Outfit.txt`](OFL-Outfit.txt) |
| … body face | [Inter](https://github.com/rsms/inter) 400/500/600, from npm `@fontsource/inter` 5.3.0 — Copyright 2016 The Inter Project Authors | SIL Open Font License 1.1 — [`OFL-Inter.txt`](OFL-Inter.txt) |
| … monospace | [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) 400/500/700, from npm `@fontsource/jetbrains-mono` 5.3.0 — Copyright 2020 The JetBrains Mono Project Authors | SIL Open Font License 1.1 — [`OFL-JetBrainsMono.txt`](OFL-JetBrainsMono.txt) |
| Star and fork icons | [Octicons](https://github.com/primer/octicons) — Copyright GitHub, Inc. | MIT |
| Discord mark on the Discord button | [Simple Icons](https://simpleicons.org) | CC0 1.0 (the artwork; "Discord" and its logo are trademarks of Discord Inc.) |
| Clawd, the orange pixel creature | original pixel art by [@fecet](https://petdex.dev/pets/clawd-4), redrawn here as SVG rectangles from the idle frame the portfolio site uses | as on the portfolio site |
| The sleeping cat in the footer | two frames of the classic *Neko* sprite, as shipped with [oneko.js](https://github.com/adryd325/oneko.js) on the portfolio site | MIT (oneko.js) |
| Colours | [Catppuccin](https://github.com/catppuccin/catppuccin) Frappé and Latte | MIT |

`scripts/glyphs.json` is a converted subset of the three fonts (about a hundred characters per weight, outlines and kerning only), so it stays under the SIL Open Font License like the fonts themselves; it does not use their names as its own. Text drawn with the outlines — the SVG files — is ordinary artwork and carries no font licence.
