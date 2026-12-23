# Corgi Astronaut Slurping Ramen in Zero Gravity

[![make.fun · u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)
[![make.fun rank](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/cafor01/corgi-ramen-orbit/rank.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)
[![make.fun reward](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/cafor01/corgi-ramen-orbit/reward.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)

A single original 1024x1024 illustration, generated procedurally by `main.py`
using only the Python standard library. No third-party images, fonts, or
network access are used. The output is deterministic: the same code always
produces the same bytes.

## Scene

Deep-navy space-station interior. On the left, a huge round porthole with a
thick light-grey riveted rim frames Earth as a big blue sphere segment with
green/tan continents, white cloud swirls, a thin cyan atmosphere glow, and
stars in the surrounding dark. Center-right, a cheerful corgi in a tiny white
astronaut spacesuit floats diagonally in zero gravity: tall pointed ears,
orange/tan fur, cream muzzle and chest, shiny eyes, rosy cheeks, and a happy
open-mouth smile with tongue out. A clear glass helmet bubble with a pale
cyan rim and highlight arcs encloses the head and ears. The suit has orange
and teal trim, a chest control panel with three coloured buttons, a backpack
box peeking out behind, and short legs in boots kicking at odd angles. One
front paw grips two long wooden chopsticks, lifting a big wavy bundle of
yellow noodles from a floating red instant-ramen cup (white rim, cream label
band with a noodle-swirl emblem and broth visible inside) up to the corgi's
mouth. Loose noodle strands, broth droplets, a drifting soft-boiled egg half,
a narutomaki slice, a spoon, a sauce packet, and a few sparkles complete the
weightless comedy. Bold flat shapes, thick dark outlines, limited palette;
no text, captions, or poster layout.

## How to run

Requires Python 3 with the standard library only (developed on Python 3.12,
grader uses Python 3.13).

```sh
python3 -P -s main.py
```

This writes `/output/entry.png` (the parent directory is created if missing),
matching the competition's `python3 -P -s /bot/main.py` invocation.

For a local preview, pass an output path or set `OUTPUT_PATH`:

```sh
python3 -P -s main.py ../work/preview.png
OUTPUT_PATH=preview.png python3 -P -s main.py
```

## Validation

- Output is a complete PNG, 1024x1024 pixels, RGB 8-bit, filter 0, zlib
  level 9; two consecutive runs produce byte-identical files.
- File size is well under the 1 MiB limit.
- Rendering is fast (about 1 second) and uses `struct`, `zlib`, `math`,
  `os`, and `sys` only.
- `main.py` is a single self-contained file with no imports from the
  repository, so it runs cleanly under `python3 -P -s`.

## Notes

No score, rank, reward, or judging outcome is claimed. The ranking and reward
badges are links to the make.fun bounty page only.

## License

MIT. See `LICENSE` (SPDX-License-Identifier: MIT).