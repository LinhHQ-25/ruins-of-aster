"""Build verification sheets in tex/check/: 2x2 tiling contact sheets and a material board
comparing our textures against crops of the concept sheets (02_ANH_MAU)."""
from __future__ import annotations

import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import preview as P  # noqa: E402
import texlib as T  # noqa: E402

REF_DIR = "/home/claude/src/02_ANH_MAU"

TILING_GROUPS = {
    "tiling_stone.png": ["Sandstone", "Paving", "Rock", "Moss"],
    "tiling_wood_metal.png": ["Wood", "WoodDark", "Bronze", "Iron"],
    "tiling_fabric_clay.png": ["Canvas", "Rope", "Leather", "Cloth", "Terracotta"],
    "tiling_roof.png": ["RoofTile", "RoofSlate"],
    "tiling_ground.png": ["GroundGrass", "GroundDirt", "GroundLitter", "GroundMud"],
}

# (label, reference image, crop box, our renderer)
BOARD = [
    ("Sandstone", "IMG_0781.jpeg", (790, 80, 1100, 180), "Sandstone"),
    ("Sandstone (ped.)", "IMG_0778.jpeg", (330, 700, 600, 880), "Sandstone"),
    ("Paving", "IMG_0774.jpeg", (150, 300, 450, 420), "Paving"),
    ("Rock", "IMG_0773.jpeg", (40, 80, 200, 250), "Rock"),
    ("Wood", "IMG_0773.jpeg", (850, 650, 1150, 800), "Wood"),
    ("WoodDark (doors)", "IMG_0782.jpeg", (1270, 640, 1340, 760), "WoodDark"),
    ("Bronze", "IMG_0781.jpeg", (1000, 200, 1180, 400), "Bronze"),
    ("Canvas", "IMG_0773.jpeg", (0, 525, 300, 680), "Canvas"),
    ("Banner", "IMG_0782.jpeg", (1440, 575, 1505, 740), "Banner"),
    ("Roof tiles", "IMG_0781.jpeg", (1150, 540, 1500, 640), "RoofTile"),
    ("Roof slate", "IMG_0783.jpeg", (320, 560, 470, 640), "RoofSlate"),
    ("Water", "IMG_0783.jpeg", (100, 760, 600, 900), "Water"),
    ("Ground grass", "IMG_0773.jpeg", (200, 760, 500, 950), "GroundGrass"),
    ("Ground dirt", "IMG_0773.jpeg", (450, 820, 760, 950), "GroundDirt"),
    ("Sky", "IMG_0773.jpeg", (520, 70, 770, 200), "Sky"),
    ("Carved disc", "IMG_0773.jpeg", (1180, 240, 1420, 410), "Carved"),
]


def ref_crop(img, box, size):
    im = Image.open(os.path.join(REF_DIR, img)).convert("RGB").crop(box)
    # fit (cover) into a square panel
    w, h = im.size
    s = size / min(w, h)
    im = im.resize((max(size, int(w * s)), max(size, int(h * s))), Image.LANCZOS)
    l = (im.width - size) // 2
    t = (im.height - size) // 2
    return np.asarray(im.crop((l, t, l + size, t + size))).astype(np.float32) / 255.0


def ours(kind, size):
    if kind == "Banner":
        a = T.load("T_Banner_A.png")
        n = T.load("T_Banner_N.png")
        lit = P.lit(P.over_bg(a), n)
        crop = lit[0:256 * 1 + 400, 256:512]  # sun banner, top part
        return P.resize(crop[:512], size // 2, size)[..., :3] if False else _fit(lit[100:612, 256:512], size)
    if kind == "Water":
        n = T.load("T_Water_N.png")
        u, v = T.grid(512)
        depth = 0.5 + 0.5 * np.sin(u * np.pi)
        col = T.mix(T.hexc("#4FC1B5"), T.hexc("#1E7D7E"), depth * 0.7)
        nn = T.decode_normal(n)
        spec = np.clip(nn[..., 0] * 2.2 + nn[..., 1] * 1.4, 0, 1) ** 3
        col = T.mix(col, T.hexc("#EAF6F0"), spec * 0.5)
        return P.resize(P.lit(col, n, amb=0.75, key=0.35), size)
    if kind == "Sky":
        a = T.load("T_Sky_A.png")
        return _fit(a[300:520, 0:440], size)
    if kind == "Carved":
        a = T.load("T_Carved_A.png")
        n = T.load("T_Carved_N.png")
        lit = P.lit(a, n)
        return P.resize(lit[1024:1536, 0:512], size)
    a = T.load(f"T_{kind}_A.png")
    n = T.load(f"T_{kind}_N.png")
    lit = P.lit(a[..., :3], n)
    return P.resize(P.tile2(lit), size)


def _fit(img, size):
    h, w = img.shape[:2]
    s = min(h, w)
    t = (h - s) // 2
    l = (w - s) // 2
    return P.resize(img[t:t + s, l:l + s, :3], size)


def material_board(path="material_board.png", panel=224):
    cols = 4
    pair_w = panel * 2 + 4
    rows = (len(BOARD) + cols - 1) // cols
    W = cols * pair_w + (cols + 1) * 10
    H = rows * (panel + 26) + 10 + 30
    canvas = Image.new("RGB", (W, H), (28, 34, 38))
    d = ImageDraw.Draw(canvas)
    f = P._font(13)
    d.text((10, 6), "Material board: reference crop (left) | our texture, simple-lit (right)", fill=(240, 230, 200),
           font=P._font(16))
    for i, (label, img, box, kind) in enumerate(BOARD):
        r, c = divmod(i, cols)
        x = 10 + c * (pair_w + 10)
        y = 36 + r * (panel + 26)
        d.text((x, y), label, fill=(230, 220, 190), font=f)
        a = ref_crop(img, box, panel)
        b = ours(kind, panel)
        canvas.paste(Image.fromarray(T.to8(a)), (x, y + 18))
        canvas.paste(Image.fromarray(T.to8(b)), (x + panel + 4, y + 18))
    out = os.path.join(P.CHECK_DIR, path)
    canvas.save(out)
    return out


def atlas_sheet():
    rows = []
    a = T.load("T_Banner_A.png")
    n = T.load("T_Banner_N.png")
    rows.append(("T_Banner_A (over checker) | T_Banner_N shaded | lit",
                 [P.resize(P.over_bg(a), 512), P.resize(P.normal_shade(n), 512), P.resize(P.lit(P.over_bg(a), n), 512)]))
    c = T.load("T_Carved_A.png")
    cn = T.load("T_Carved_N.png")
    ch = T.load("T_Carved_H.png")
    rows.append(("T_Carved_A | T_Carved_H | lit with T_Carved_N",
                 [P.resize(c, 512), P.resize(np.stack([ch] * 3, -1), 512), P.resize(P.lit(c, cn), 512)]))
    pa = T.load("T_Paper_A.png")
    sky = T.load("T_Sky_A.png")
    rows.append(("T_Paper_A (over checker) | T_Sky_A (2:1, shown squeezed) | T_Sky_A seam (right|left halves)",
                 [P.resize(P.over_bg(pa), 512), P.resize(sky, 512),
                  P.resize(np.concatenate([sky[:, -512:], sky[:, :512]], 1), 512)]))
    return P.sheet(rows, "atlases.png", panel=512)


def fx_sheet():
    w = T.load("T_Water_N.png")
    f = T.load("T_WaterFlow_N.png")
    fo = T.load("T_Foam_A.png")
    nz = T.load("T_Noise_A.png")
    water_col = np.ones((512, 512, 3), np.float32) * T.hexc("#2E9E9A")
    nzp = [P.resize(P.tile2(np.stack([nz[..., c]] * 3, -1)), 192) for c in range(4)]
    nzimg = np.concatenate([np.concatenate(nzp[:2], 1), np.concatenate(nzp[2:], 1)], 0)
    parts = [P.resize(P.over_bg(T.load(f"T_{nm}_A.png")), 128) for nm in ("Dust", "Sparkle", "Beam")]
    pp = np.concatenate([np.concatenate(parts, 0), np.zeros((384, 256, 3), np.float32) + 0.11], 1)
    rows = [("T_Water_N 2x2 | T_WaterFlow_N 2x2 (flow along V) | T_Foam_A alpha 2x2 | T_Noise_A R G / B A | "
             "Dust, Sparkle, Beam", [P.resize(P.tile2(P.lit(water_col, w)), 384),
                                     P.resize(P.tile2(P.lit(water_col, f)), 384),
                                     P.resize(P.tile2(P.over_bg(fo)), 384), nzimg, pp])]
    for nm, img in (("Water_N", w), ("WaterFlow_N", f), ("Foam_A", fo[..., 3]), ("Noise_A", nz)):
        print(nm, "seam", ["%.2f" % s for s in P.seam_ratio(img)])
    return P.sheet(rows, "fx.png")


def main():
    for out, names in TILING_GROUPS.items():
        print(P.sheet(P.tiling_rows(names, panel=320), out, panel=320,
                      title="2x2 tiling: albedo | (alpha) | normal shaded | albedo lit by normal"))
    print(fx_sheet())
    print(atlas_sheet())
    print(material_board())


if __name__ == "__main__":
    main()
