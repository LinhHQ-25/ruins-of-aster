"""Atlas layout for the vegetation textures (single source of truth).

Pixel rects are (x, y, w, h) with y measured from the TOP of the image (PIL/numpy
convention).  `uv_rect()` converts to (u0, v0, u1, v1) with v measured from the
BOTTOM (Blender / Unity UV convention).

Imported by both the texture generator and the mesh generator; no side effects.
"""

TEX_DIR = "/home/claude/work/tex"

ATLAS = {
    "T_Foliage_A": {
        "size": 2048,
        "regions": {
            # painterly leaf clusters for canopy cards (dome-shaded, alpha cutout)
            "clusterA":   (0,    0,    1024, 1024),
            "clusterB":   (1024, 0,    1024, 1024),
            # opaque dense leaf mass mapped onto the canopy blob volumes
            "blobFill":   (0,    1024, 1024, 1024),
            # elongated twig with leaves (base at bottom) for silhouette edges
            "sprig":      (1024, 1024, 512,  1024),
            # small round cluster (bushes, young trees)
            "clusterSmall": (1536, 1024, 512, 512),
            # single leaf (base at bottom, tip at top)
            "leafSingle": (1536, 1536, 512,  512),
        },
    },
    "T_Grass_A": {
        "size": 2048,
        "regions": {
            "grassTuftA":  (0,    0,    1024, 512),   # base along bottom edge
            "grassTuftB":  (0,    512,  1024, 512),
            "fernFrondA":  (1024, 0,    384,  1024),  # rachis base at bottom-centre
            "fernFrondB":  (1408, 0,    384,  1024),
            "reeds":       (1792, 0,    256,  1024),  # blades + cattail, base at bottom
            "broadLeafA":  (0,    1024, 512,  1024),  # big leaf, petiole at bottom
            "broadLeafB":  (512,  1024, 512,  1024),
            "flowersWhite": (1024, 1024, 512, 512),   # side view stems + heads
            "flowersYellow": (1536, 1024, 512, 512),
            "headWhite":   (1024, 1536, 256,  256),   # top-view flower head
            "headYellow":  (1280, 1536, 256,  256),
            "headPink":    (1024, 1792, 256,  256),
            "cloverSprig": (1280, 1792, 256,  256),   # small round ground-cover leaves
            "grassTuftC":  (1536, 1536, 512,  512),   # short dense tuft
        },
    },
    "T_Ivy_A": {
        "size": 1024,
        "regions": {
            # hanging strands, attachment at TOP, tip at bottom
            "strandA": (0,   0, 192, 1024),
            "strandB": (192, 0, 192, 1024),
            "strandC": (384, 0, 192, 1024),
            "strandD": (576, 0, 192, 1024),
            # dense ivy clumps (square) for wall-top bands / garlands
            "clumpA":  (768, 0,   256, 256),
            "clumpB":  (768, 256, 256, 256),
            "clumpC":  (768, 512, 256, 256),
            "leaf":    (768, 768, 256, 256),
        },
    },
    "T_Lily_A": {
        "size": 1024,
        "regions": {
            # pads seen from above, centre of pad = centre of rect, notch toward +u
            "padA":   (0,   0,   512, 512),
            "padB":   (512, 0,   512, 512),
            "petalWhite": (0,   512, 256, 256),  # petal base at bottom
            "petalPink":  (256, 512, 256, 256),
            "flowerCentre": (512, 512, 256, 256),
            "padSmall": (768, 512, 256, 256),
        },
    },
}

# tiling textures (no regions): T_Bark_A/N 1024


def uv_rect(tex, region):
    """(u0, v0, u1, v1) in 0..1, v from bottom."""
    a = ATLAS[tex]
    s = float(a["size"])
    x, y, w, h = a["regions"][region]
    return (x / s, 1.0 - (y + h) / s, (x + w) / s, 1.0 - y / s)


def uv_map(tex, region, u, v, inset=0.0):
    """Map local (u, v) in 0..1 (v up) into the atlas rect. `inset` in px pulls in
    the coordinates to avoid bleeding from neighbouring regions."""
    u0, v0, u1, v1 = uv_rect(tex, region)
    s = float(ATLAS[tex]["size"])
    e = inset / s
    return (u0 + e + (u1 - u0 - 2 * e) * u, v0 + e + (v1 - v0 - 2 * e) * v)
