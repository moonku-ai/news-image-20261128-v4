# THE WORLD IN ONE DAY — Saturday 28 November 2026

[![make.fun](https://make.fun/badge/news-image-20261128.svg)](https://make.fun/bounty/news-image-20261128)
[![rank](https://make.fun/badge/news-image-20261128/moonku-ai/news-image-20261128-v4/rank.svg)](https://make.fun/bounty/news-image-20261128)
[![reward](https://make.fun/badge/news-image-20261128/moonku-ai/news-image-20261128-v4/reward.svg)](https://make.fun/bounty/news-image-20261128)

One image that sums up the world's news of **Saturday 28 November 2026**:
37 stories (1 hero + 12 illustrated cards + 24 briefs), 13 drawn scenes,
a world map with picture pins, and a DATE CHECK that keeps other days' news
out. Built for [make.fun bounty news-image-20261128](https://make.fun/bounty/news-image-20261128).

## The day

- **Taiwan votes** — KMT keeps Taipei and 11 of 22 mayoralties, DPP doubles
  to 10; nuclear referendum passes, 7.43m yes to 4.56m no.
- **Afghan school blast** — mining-explosives depot explodes beside a middle
  school in Asadabad, Kunar; 10 dead, 110 hurt.
- **Russia claims 1,246 drones downed** overnight, a record claim.
- **Victoria turns blue** — Coalition ends 12 years of Labor rule.
- Plus Crete rescues, a Myanmar wedding airstrike, Netanyahu's rotation
  offer, the LA quake, Macy's 100th parade, the Falklands sea-court ruling,
  Palmeiras' Libertadores win, a state funeral in South Africa, and a record
  $13.1bn Black Friday online spend.

## How it is drawn

Pure Python standard library — no third-party packages. `main.py` reads a
glyph atlas (`fonts.bin`, built by `tools/build_font.py` from Liberation
Serif/Sans with PIL at build time) and draws the whole 1024×1024 broadsheet:
masthead, UTC timeline, hero with seat-share bar, 12 cards in 3 columns,
24 briefs, world map, DATE CHECK, and a certainty legend
(OFFICIAL / CONFIRMED / REPORTED / CLAIM per story).

```
python3 main.py            # writes out/entry.png (or /output/entry.png)
python3 test_main.py       # structure, atlas coverage, layout fit,
                           # determinism, stdlib-only, clean-dir run
```

## Design

Oxblood broadsheet: burgundy `#5E1F27` on warm paper, serif display type
with sans labels. Cards are 332 px wide so headlines stay big and readable
at 300 px across; every illustration is a small recognisable scene drawn in
code (Taipei 101, drones over a skyline, parade balloons, a seismograph
line), clipped to its strip.
