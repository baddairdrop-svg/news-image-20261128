# The World in One Day — 28 November 2026

[![make.fun · news-image-20261128](https://make.fun/badge/news-image-20261128.svg)](https://make.fun/bounty/news-image-20261128?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)
[![rank](https://make.fun/badge/news-image-20261128/baddairdrop-svg/news-image-20261128/rank.svg)](https://make.fun/bounty/news-image-20261128/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)
[![reward](https://make.fun/badge/news-image-20261128/baddairdrop-svg/news-image-20261128/reward.svg)](https://make.fun/bounty/news-image-20261128?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261128)

A program that draws one image summing up the world's news of
Saturday 28 November 2026, for the make.fun bounty
[news-image-20261128](https://make.fun/bounty/news-image-20261128),
entered by **@badd-airdrop2**.

## The image

"THE WORLD IN ONE DAY": a 1024x1024 newspaper front page with a
masthead, a six-number stat strip, colour region chips, a UTC
timeline, three hero cards with drawn scenes of the actual
events (Taiwan's vote, the Kunar school blast, claimed drone
interceptions over Russia), eight grid cards each with its own
drawn scene, a world map with numbered pins, a 30-story ALSO
list, and a red DATE CHECK box.

Every story on the page happened or was first reported on
Saturday 28 November 2026, as the named outlets reported it.
Each story was verified independently: event date and first
publication date checked separately against the original source,
with the UTC time recorded where known. Stories that look like
Saturday news but are not (the Kenya verdict, the German budget,
the Gaza clinic strike, the Peru helicopter crash, the Uganda
Ebola trial, the EU budget summit, Sunday's Spanish election,
OPEC+ and Davis Cup final) are listed in the DATE CHECK box
with their real dates.

## Run

```
python3 main.py
```

Writes `/output/entry.png` (1024x1024). Pure Python 3 standard
library, no network, deterministic: two runs produce identical
bytes. Type is set from DejaVu glyph bitmaps in `glyphs.py`
(generated at build time by `gen_glyphs.py`, not needed at run
time). Story data lives in `stories.py`.

## Licence

MIT — see `LICENSE`. DejaVu fonts are free-licence; only
rasterised glyph bitmaps are included.
