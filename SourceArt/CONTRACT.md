# Ruins of Aster — shared art/tech contract (read fully before working)

Project: Unity 6000.3 (Built-in Render Pipeline, Linear color space, Android + PC), first-person
exploration/puzzle game in an ancient warm-sandstone temple overgrown by a lush sunny forest.
Reference concept images (the ART TARGET — study them at full resolution):
`/home/claude/src/02_ANH_MAU/IMG_0773.jpeg … IMG_0784.jpeg` (8 sheets × 4 frames).
Style: high-quality stylized, soft and rich in material (think painterly "Ghibli/Genshin-lite"):
deliberate silhouettes, chamfered/rounded edges proportional to size, enough curve segments,
smooth normals, materials that react naturally to light. NOT low-poly faceted, NOT plastic toy,
NOT voxel/Lego, NOT photoreal. Everything must belong to ONE coherent style.

## Palette (approximate sRGB; verify against the reference images)
- Sandstone lit #D9BC8C…#C9A878, in shade #8C7A63, joints/mortar #6B5A45, worn edges lighter #E8D3A8.
- Paving lit #D8C29A. Moss on tops #6E8A3A / #8BA04A (sparse, never a dirty overall green cast).
- Foliage lit #8DBB4A, mid #4F8A2E, dark #2C5420 (many greens, yellow-green highlights).
- Bark #6B4A30. Wood (planks/beams) lit #7A4A26, dark #3E2312, low gloss with visible grain.
- Bronze/brass highlight #D9AE5E, base #9C7238, patina teal-green in crevices #4F7A68.
- Banner cloth deep teal #1E4A4C with gold/bronze trim #C9A04E. Tent canvas cream #E2CFA6.
- Water shallow turquoise #4FC1B5, deep #1E7D7E, foam #EAF6F0.
- Terracotta pots #B5653A. Workshop roof tiles terracotta #9E4F35; sanctuary roof slate #6F7F8C.
- Sky zenith #4A8FE0 → horizon #A9D3F2, white cumulus clouds. Sun warm yellow, shadows slightly cool.
- UI: panel teal-black #0B2429 (≈92 % opaque), thin gold border #C9A15A, cream text #F1E3C6,
  muted text #9DB3AD, primary button gold #E3B866→#C9963F with dark text #102326.

## Symbols (one design language everywhere: UI, carvings, disc, banners)
- LÁ (Leaf): one pointed oval leaf, tilted ~35°, central vein + 3 pairs of side veins, short stem.
- NƯỚC (Water): three stacked parallel wavy lines.
- MẶT TRỜI (Sun): circle with 8 straight rays (alternating long/short is OK).
- NÚI (Mountain): two overlapping triangular peaks (left bigger) with a snow-cap zigzag line.
- Ancient marks (initial states of the three gate dials — must NOT resemble the four above):
  Mark A = spiral coil; Mark B = almond/vesica "eye" with a dot; Mark C = three dots in a triangle inside a ring.
- ASTER emblem: 8-petal star flower inside a ring (front of the stone disc, banners, UI ornament).
The correct gate order is LÁ → NƯỚC → MẶT TRỜI.

## Units, axes, origins (Blender side)
- Blender 5.1 Python module `bpy` (pip). Start scripts with `bpy.ops.wm.read_factory_settings(use_empty=True)`.
- 1 unit = 1 metre, Z up, +Y = north. The player eye height is 1.62 m; doors ≥ 2.2 m clear.
- Each asset is built at the origin, resting ON z = 0 (its lowest point at z = 0), facing −Y (front)
  unless stated otherwise. Apply all transforms (identity rotation/scale) before handing over.
- Smooth shading with correct normals (use auto-smooth-like behaviour: sharp only where intended,
  chamfers carry the light). No flipped normals, no non-manifold garbage, no zero-area faces.

## Materials (Blender material NAME == Unity material name; use exactly these names)
Tiling materials (UV0 in METRES: 1 UV unit = 1 m of surface; Unity sets the texture scale):
`M_Sandstone`, `M_Paving`, `M_Rock` (cliffs/boulders), `M_Wood` (grain along U), `M_WoodDark`,
`M_Bronze`, `M_Iron`, `M_Canvas`, `M_Rope` (fibres along U), `M_Terracotta`, `M_RoofTile`, `M_RoofSlate`,
`M_Bark` (U around trunk, V along trunk, V in metres), `M_Ground` (terrain splat), `M_Leather`, `M_Cloth`.
Atlas / unique-UV materials (UV0 in 0..1 of their own texture):
`M_Foliage` (leaf atlas, alpha-cutout), `M_Grass` (grass/fern/flower atlas, cutout), `M_Ivy` (cutout),
`M_Banner` (banner atlas), `M_Paper` (journal/map/notes atlas), `M_Lily` (lily pads/flowers),
`M_Glass` (lantern glass, transparent), `M_Flame` (emissive), `M_Mirror`, `M_Carved` (dial/disc faces).
If you need a new material, prefix `M_` and tell me in your report.

## Vertex colours (one colour attribute named "Col", stored LINEAR, RGBA, white = neutral)
- R = ambient occlusion (1 = fully open, 0 = fully occluded). Bake/compute it if you can.
- G = 1 − edge wear (1 = clean, lower = worn/convex edge that should be lightened).
- B = wind sway weight for vegetation (0 at trunk base/rigid parts, rising to 1 at leaf tips); 1 elsewhere is fine.
- A = per-element random tint variation 0..1 (e.g. per stone block, per leaf cluster); 1 if unused.

## Textures (all in /home/claude/work/tex/, PNG, power-of-two, seamlessly tiling where tiling)
- Albedo `T_<Name>_A.png` (sRGB, no baked strong lighting; soft painterly micro-shading is OK).
- Normal `T_<Name>_N.png` (OpenGL convention, +Y up/green = up, linear).
- Mask `T_<Name>_M.png` when needed: R = metallic, G = smoothness, B = height/cavity, A = unused.
- Cutout textures carry alpha in `_A.png` (straight alpha, edges dilated so mip-maps don't halo).
- Sizes: hero tiling 1024², secondary 512², UI per spec.

## Performance budget (Android mid-range target)
Hero tree LOD0 ≤ 6 000 tris, LOD1 ≤ 1 500, LOD2 ≤ 300. Bush ≤ 900. Fern ≤ 300. Grass tuft ≤ 80.
Props: small 100–1 500 tris, large (tent, shelf, workbench) ≤ 5 000. Keep material count per asset low (1–3).

## Ownership
The world layout, architecture, mechanisms (gate, dials, mirrors, channels, water wheel, gears, valves),
the stone disc, export to FBX and all Unity code belong to the lead. Your module must be importable
and callable from the lead's Blender build script without side effects at import time.
