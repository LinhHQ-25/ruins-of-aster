"""Regenerate every non-vegetation texture into ../tex and rebuild the check sheets.

Usage:  python3 build_all.py            (deterministic: all noise is seeded)
Requires numpy, scipy, pillow, opencv-python.
"""
from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gen_banner  # noqa: E402
import gen_carved  # noqa: E402
import gen_clay  # noqa: E402
import gen_fabric  # noqa: E402
import gen_aging  # noqa: E402
import gen_fx  # noqa: E402
import gen_glyphs  # noqa: E402
import gen_ground  # noqa: E402
import gen_metal  # noqa: E402
import gen_paper  # noqa: E402
import gen_nightsky  # noqa: E402
import gen_sky  # noqa: E402
import gen_stone  # noqa: E402
import gen_wood  # noqa: E402
import gen_maipaint  # noqa: E402
import gen_map  # noqa: E402
import make_checks  # noqa: E402

STEPS = [("stone", gen_stone.main), ("wood", gen_wood.main), ("metal", gen_metal.main),
         ("fabric", gen_fabric.main), ("clay/roof", gen_clay.main), ("ground/moss", gen_ground.main),
         ("water/fx/noise/particles", gen_fx.main), ("banner", gen_banner.main), ("paper", gen_paper.make),
         ("carved", gen_carved.main), ("sky", gen_sky.main), ("glyphs + constellations", gen_glyphs.main),
         ("night sky", gen_nightsky.main), ("aging overlays + plaster", gen_aging.main), ("Mai's UV paint", gen_maipaint.main),
         ("journal map (needs build/map from blender/world/render_map.py)", gen_map.main), ("check sheets", make_checks.main)]


def main():
    for name, fn in STEPS:
        t = time.time()
        fn()
        print(f"[{name}] {time.time() - t:.1f}s")


if __name__ == "__main__":
    main()
