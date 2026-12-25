# Ruins of Aster — non-vegetation textures

All files are PNG in `work/tex/`, generated procedurally (no photos, no downloaded textures) by
the scripts in `work/tex_src/`. Rebuild everything with `python3 tex_src/build_all.py`, which takes
about 4 minutes. All noise is seeded, so a rebuild reproduces the same files.
Vegetation textures (`T_Bark`, `T_Foliage`, `T_Grass`, `T_Ivy`, `T_Lily`, `VEG_ATLAS.json`) belong to
the other agent and are not covered here.

## Conventions

- **Colour space.** Every `_A` albedo is **sRGB**. Every `_N`, `_M` and `_H` map, plus `T_Noise_A`, is **linear data**: in Unity, untick *sRGB (Color Texture)* or import it as a *Normal map*.
- **Normal maps.** OpenGL convention: green = +Y = up the texture. They are derived from the same height fields as the albedo and kept at moderate strength. Unity's default import (*Normal map*, no flip) is correct.
- **Mask `_M` maps.** R = metallic, G = smoothness, B = height/cavity (0.5 ≈ mean surface). A is unused.
- **Ground splats.** The alpha channel of each `_A` holds **height** (0 = low, 1 = high), for height-blending.
- **Cutouts.** These use straight alpha. RGB is dilated outward from the opaque pixels so mip-maps do not halo.
- **Tiling textures.** These wrap seamlessly; the check sheets show them tiled 2×2. "Tile" below is the number of metres one repeat should cover, so the Unity material tiling = 1 / tile size when UV0 is in metres.
- **Atlas UV rectangles.** The JSON files give `u0, v0, u1, v1` with **v measured from the bottom**, as in Unity and Blender.

## Tiling materials

| File | Size | Tile | Notes |
|---|---|---|---|
| T_Sandstone_A / _N / _M | 1024² | 2 m | Warm weathered sandstone: fine grain, faint horizontal strata, soft chisel facets, a few pits, blotchy weathering stains. No block pattern. M: metallic 0, smoothness ≈0.15–0.27, B = height. |
| T_Paving_A / _N | 1024² | 2 m | Flatter, foot-worn sandstone (flattened highs) with faint dirt settled in the lows. |
| T_Rock_A / _N | 1024² | 4 m | Cliff/boulder sandstone: 8 strata ledges per repeat, a few vertical joints, iron-stain streaks, greyer/warmer layer tints. |
| T_Wood_A / _N | 1024² | 1 m | Warm brown grain running along **U**, 2 knots, light weathering, hairline checks. No plank seams. |
| T_WoodDark_A / _N | 1024² | 1 m | Older, darker, greyer variant with more checks (doors, old beams). |
| T_Bronze_A / _N / _M | 512² | 0.5 m | Brushed and worn bronze/brass (#9C7238 → #DDB466): hammered dimples, fine scratches, teal patina blotches (#4F7A68) favouring cavities (≈9 % coverage). M: metallic 0.85 / smoothness 0.55 on clean metal, 0.2 / 0.25 on patina. |
| T_Iron_A / _N / _M | 512² | 0.5 m | Dark aged iron with temper tints, scratches, pitting and small rust patches. M: metallic 0.75 → 0.1 on rust. |
| T_Canvas_A / _N | 512² | 1 m | Cream plain-weave canvas (128 threads per repeat), sun-bleached patches, faint tide-mark stains. |
| T_Rope_A / _N | 256² | 0.25 m along U | 3-strand twisted rope, 3 lays per repeat along U. V wraps once around the rope. |
| T_Terracotta_A / _N | 512² | 0.5 m | Fired clay (#B5653A) with faint wheel-throwing lines, glaze-like darker patches and grit specks. |
| T_RoofTile_A / _N | 1024² | 1 m | Terracotta barrel tiles (#9E4F35 family): 4 across U × 4 rows along V. V runs up the slope and each row's lip overlaps the row below. Strong curved relief in the normal map. |
| T_RoofSlate_A / _N | 1024² | 1 m | Grey-blue slate (#6F7F8C family), 4 × 4 per repeat with alternate rows staggered, worn lips, a little moss in a few gaps. |
| T_Leather_A / _N | 512² | 0.5 m (suggested) | Brown pebbled leather with creases and worn highlights. |
| T_Cloth_A / _N | 512² | 0.5 m (suggested) | Generic twill fabric, neutral light grey-beige (#D1CCC3), so the material colour can tint it. |
| T_Moss_A / _N | 512² | 1 m | Cushion moss overlay for stone tops. **Alpha = height**, for a height-blended overlay. |

## Terrain splat set (alpha = height)

| File | Size | Tile | Notes |
|---|---|---|---|
| T_GroundGrass_A / _N | 1024² | 4 m | Lush short grass from painted, tapered blade strokes; yellow-green to green patches. |
| T_GroundDirt_A / _N | 1024² | 4 m | Warm ochre path dirt with small pebbles and grit. |
| T_GroundLitter_A / _N | 1024² | 4 m | Forest floor: dark soil, ~5 000 fallen leaves, twigs and moss patches. |
| T_GroundMud_A / _N | 1024² | 4 m | Wet dark-olive mud with painted sheen on the ridges and small dark puddles. Puddles are the flat low areas in alpha. |

## Water, FX, utility

| File | Size | Space | Notes |
|---|---|---|---|
| T_Water_N | 512² | linear | Tiling gentle ripples (band-limited, built from integer frequencies so it wraps exactly). |
| T_WaterFlow_N | 512² | linear | Ripples elongated along **V** (flow direction) for channels. Scroll along V. |
| T_Foam_A | 512² | sRGB | White RGB; the foam pattern (bubble network and dense patches) is in **alpha**. Tiling. |
| T_Noise_A | 256² | **linear** | R = smooth low-frequency fBm, G = higher-frequency fBm, B = cellular (Worley F1), A = blue-ish noise. Tiling. |
| T_Dust_A | 64² | sRGB | Soft round mote: white RGB, alpha falloff. |
| T_Sparkle_A | 64² | sRGB | Soft 4-point star with faint diagonals: white RGB, alpha. |
| T_Beam_A | 256² | sRGB | Soft vertical light-shaft card: alpha fades across U and toward both ends, with faint vertical streaks. |
| T_Sky_A | 2048×1024 | sRGB | Equirectangular. Zenith #4A8FE0 → horizon #A9D3F2 with warm haze near the horizon. Painted cumulus sit at about 4–32° elevation; the top 15 % is clean; no sun disc. The lower half is a muted greenish-blue haze. Seamless horizontally and dithered against banding. |

## Atlases

### T_Banner_A / T_Banner_N (1024²; `T_Banner_atlas.json`)

There are four banners, each 256 × 1024. Banner *i* uses `u ∈ [i/4, (i+1)/4]` and `v ∈ [0, 1]`:

| Index | Emblem | Bottom edge |
|---|---|---|
| 0 | Aster | Pointed |
| 1 | Sun | Swallowtail |
| 2 | Leaf | Pointed |
| 3 | Water | Swallowtail |

- The bottom edge is cut with alpha; use cutout or alpha test.
- The cloth is deep teal (#1E4A4C) with faded edges.
- The gold/bronze embroidery (#C9A04E) carries satin-stitch texture: side borders, a top sleeve band, a diamond row, the emblem medallion, a small ornament and sawtooth teeth along the cut edge.
- The normal map has a subtle weave, and the embroidery is raised.

### T_Paper_A (1024², RGBA; `T_Paper_atlas.json`)

The alpha is the sheet silhouette, with some torn edges; use cutout at about 0.5. Region UVs (v from the bottom):

| Region | u0, v0, u1, v1 | Content |
|---|---|---|
| book_spread | 0, 0.5625, 0.6875, 1 | Open book: handwriting on the left page, gate-with-three-dials sketch on the right page, red ribbon in the gutter, red-brown boards around the pages. |
| journal_cover | 0.6875, 0.5625, 1, 1 | Brown leather cover with an embossed leaf in a ring, stitched border, corner marks and a spine band on the left. |
| survey_map | 0, 0, 0.5625, 0.5625 | Folded map (3 × 2 creases): ruins site plan with the aster, gate, camp tents, water wheel, river, dashed paths, trees, mountains and a compass rose with N. |
| note_1 | 0.5625, 0.28125, 0.78125, 0.5625 | Torn note; gate sketch. |
| note_2 | 0.78125, 0.28125, 1, 0.5625 | Ruled note; mirror and light-ray sketch. |
| note_3 | 0.5625, 0, 0.78125, 0.28125 | Note with a folded corner; water-wheel sketch. |
| parchment_card | 0.78125, 0, 1, 0.28125 | Parchment card with a gold double border, aster and leaf. |

The handwriting is abstract squiggles, so it is language-neutral. Real UI text should be overlaid in Unity.

### T_Carved_A / _N / _H (+ _M) (2048², a 4×4 grid of 512 cells; `T_Carved_atlas.json`)

- **Height (`_H`, linear, single channel).** 0.5 = untouched surface; lower = carved groove; higher = raised relief. Grooves have bevelled, chiselled walls and flat bottoms.
- **Albedo.** Sandstone tone, darkened in the grooves, with lighter worn convex edges.

Cells, row-major from the top-left:

| Cells | Contents |
|---|---|
| 0–3 | Leaf, water, sun, mountain |
| 4–6 | Spiral mark, eye mark, dots mark |
| 7 | Aster emblem |
| 8 | disc_front: aster centre in relief, rings, a band of 16 triangles and a running-scroll border |
| 9 | disc_back: **blank worn face** since the expansion. The glyph sentence on the back is drawn at runtime by the glyph system (`Glyphs.cs`, atlas `T_Glyphs_A`), so it follows the save (Học giả seed, New Game+ meanings) and only shows under grazing light in AR-1 |
| 10 | sun_lock: a **bronze** sun disc with raised alternating long/short rays and teal patina in the grooves |
| 11 | gear_socket_marks: size marks with 1/2/3 notches, a tick ruler, a 24-tick ring and dot counts |
| 12–15 | Borders: Greek key / chevron, running scroll / bead-and-reel, leaf vine / three-line water, aster rosettes / dentils |

- **Border cells (12–15).** Each has a top band and a bottom band. Each band repeats horizontally with a period of 1/4 of the cell width; the JSON lists the band rectangles.
- **Cell 11.** The JSON lists the sub-rectangles of the individual marks.
- **`T_Carved_M`.** This is an addition to the brief. R = metallic is non-zero only on the bronze sun_lock disc; G = smoothness; B = height. Use it for `M_Carved`, or for a bronze material that uses cell 10.

All symbols come from one shared vector library (`tex_src/symbols.py`). It follows the CONTRACT.md designs:

- **Leaf:** tilted 35°, with a vein and 3 vein pairs plus a stem.
- **Water:** 3 wavy lines.
- **Sun:** a circle with 8 alternating rays.
- **Mountain:** two peaks with a snow zigzag.
- **Ancient marks:** a spiral, an almond-shaped eye with a dot, and 3 dots inside a ring.
- **Aster:** an 8-petal flower in a ring.

The banner, paper and carving textures all draw from this library, so the symbols match everywhere.

## Expansion textures

| File | Size | Space | Notes |
|---|---|---|---|
| T_Glyphs_A / _N | 2048² | sRGB / normal | Aster script atlas, 8 × 8 cells of 256 (`gen_glyphs.py`). The glyphs are white, with the shape stored in alpha. Cells 0–23 are the 24 ideograms; each group shares a radical. Cells 24–31 are the octal digits; cells 32–63 are pictograms, with 56–63 being the eight constellations. N holds the carved-groove normals. Lives in `Resources/FX` because the runtime builds the materials. Also writes `constellations.json`. |
| T_Weather_A | 1024² | **linear** | Aging overlay (`gen_aging.py`), world-projected by AsterStone and AsterLit so the weathering runs across block seams. R = rain streaks and lime leaching, G = lichen and moss blotches, B = hairline cracks, A = grime. The shaders scale it by the material's `_Weather` / `_Age` and the global `_AsterAge` (1 while the temple is dry, 0.75 once the water is back). |
| T_Plaster_A / _N | 1024² | sRGB / normal | Worn lime plaster: warm off-white, mottled, with stains and fine crazing; tiles every 2 m. Used by `M_Plaster`. |
| T_NightSky_A | 2048×1024 | sRGB (sky import) | Equirectangular night sky in the same layout as T_Sky_A. Blue-black gradient, the Milky Way with dust lanes, about 3 600 stars and the eight Aster constellations as slightly brighter stars. The constellation lines are drawn only in AR and on the desk. There is no moon disc; AsterSky draws the moon. |
| T_MaiPaint_A | 1024² | sRGB | Mai's fluorescent paint marks, seen only under the violet lens (Aster/Ink with `_UseAlpha 0`), in 2 × 2 cells: 0 west garden, 1 the loose slab at the reservoir, 2 a forest junction, 3 her last drawing. Hand-jittered strokes with drips, spatter and a dry-brush alpha. |
| UI/Map/MapSurface, MapCistern | 1400×980, 840×840 | sRGB (UI) | Mai's hand-drawn journal map (`gen_map.py`), drawn from top-down Blender passes of the built world (`blender/world/render_map.py`) with ink outlines, watercolour washes, paper grain and labels. The extents match `Guide.MapX0..` in Core. These are Blender-derived drawings, not Unity screenshots. |

## Verification sheets (`tex/check/`)

- `tiling_*.png`: every tiling texture tiled 2×2. Columns are albedo, alpha (when present), the normal map shaded by a top-left light, and the albedo lit by its normal. The labels give a seam metric: wrap-seam difference ÷ 95th-percentile interior difference. Every value is ≤ 1.3 (≤ 1 means the seam is no stronger than an ordinary interior line). The few values above 1 come from strongly directional textures (WoodDark, Leather, GroundMud normals). Those seams were inspected at 1:1 and are not visible.
- `fx.png`: water and flow normals, foam alpha and noise channels (all 2×2), plus the particles.
- `atlases.png`: banner, carvings (A / H / lit) and paper atlases; the sky and its horizontal wrap.
- `material_board.png`: crops from the concept sheets beside our textures (simple-lit) for sandstone, paving, rock, wood, dark wood, bronze, canvas, banner, roof tiles, slate, water, grass, dirt, sky and the carved disc.

## Source files (`tex_src/`)

| File | Contents |
|---|---|
| `texlib.py` | Periodic Perlin, fBm, Worley, facets, LIC brush strokes, Kuwahara painterly filter, height → normal, I/O |
| `symbols.py` | Shared symbol designs, rasteriser and SDF |
| `gen_stone.py` | Sandstone, paving, rock |
| `gen_wood.py` | Wood, dark wood |
| `gen_metal.py` | Bronze, iron |
| `gen_fabric.py` | Canvas, rope, leather, cloth |
| `gen_clay.py` | Terracotta, roof tiles, slate |
| `gen_ground.py` | Splat set, moss |
| `gen_fx.py` | Water, foam, noise, particles |
| `gen_banner.py` | Banner atlas |
| `gen_paper.py` | Paper atlas |
| `gen_carved.py` | Carvings atlas |
| `gen_sky.py` | Sky |
| `gen_glyphs.py` | Aster script atlas + constellations.json |
| `gen_aging.py` | T_Weather_A, plaster |
| `gen_nightsky.py` | Night sky |
| `gen_maipaint.py` | Mai's UV paint marks |
| `gen_map.py` | Journal maps (run `blender/world/render_map.py` first) |
| `preview.py`, `make_checks.py` | Check sheets |
| `build_all.py` | Runs everything |

No module does any work at import time.
Dependencies: numpy, scipy, Pillow, opencv-python.
