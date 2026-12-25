#!/usr/bin/env python3
"""Ruins of Aster - build the whole UI kit.

  python3 build_all.py [--out ../ui_out] [--fonts] [--no-checks]

Writes sprites/, icons/, manifest.json and check/ under the output folder. --fonts also (re)fetches
and verifies the fonts (needs npm; see build_fonts.py). Requires numpy, Pillow, scipy (+ fontTools
for --fonts). Nothing runs at import time.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def main(argv=None):
    import sprites
    import icons
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "..", "ui_out"))
    ap.add_argument("--fonts", action="store_true")
    ap.add_argument("--no-checks", action="store_true")
    a = ap.parse_args(argv)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    if a.fonts:
        import build_fonts
        build_fonts.main(["--out", out])
    sp = sprites.build(out)
    ic = icons.build(out)
    manifest = {
        "project": "Ruins of Aster / Bí mật khu di tích - UI kit (uGUI, legacy Text)",
        "conventions": {
            "border": "Unity spriteBorder order [left, bottom, right, top] in px; null = Simple sprite",
            "pivot": "normalized [x, y], Unity convention (0,0 = bottom-left)",
            "import": "Texture Type Sprite (2D and UI), Alpha Is Transparency on, sRGB on, no mip-maps "
                      "for UI, Pixels Per Unit 100, Mesh Type Full Rect for sliced sprites",
            "reference_resolution": "Canvas Scaler 1920x1080 (sprites are authored at 1:1 for it)",
            "icons": "128x128 white on transparent, tint via Image.color (cream #F1E3C6, gold #E3B866, "
                     "dark #102326)",
            "fonts": "fonts/*.ttf (see fonts/FONTS.md, fonts/OFL.txt)",
        },
        "palette": {"panel": "#0B2429", "gold_line": "#C9A15A", "text_cream": "#F1E3C6",
                    "text_muted": "#9DB3AD", "text_gold": "#E3B866", "text_dark": "#102326",
                    "button_gold_top": "#E9C077", "button_gold_bottom": "#C38F3B",
                    "card": "#133A3F", "card_edge": "#2C5A5C", "success": "#3FA66B", "paper": "#EBDDBE"},
        "sprites": sp,
        "icons": ic,
    }
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, ensure_ascii=False)
    if not a.no_checks:
        import checks
        checks.build(out, sp + ic)
    print("sprites: %d  icons: %d  -> %s" % (len(sp), len(ic), out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
