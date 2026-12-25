"""assemble.py — builds the complete Unity project folder from the original project + all generated assets.

  python3 assemble.py            -> /home/claude/work/assembly/RuinsOfAster

Keeps the GUIDs the docs require (World.fbx, Main.unity, Expedition.cs, ExpeditionState.cs, Body.ttf, Title.ttf,
AsterSky.mat, DiscCard.png, DiscLibrary.asset, UI/Items/*.png) and gives every new asset a deterministic GUID
(md5 of its project path), so re-running produces identical metas.
"""
import hashlib, json, math, os, shutil, sys, glob

SRC = '/home/claude/src/04_PROJECT_THAM_CHIEU/RuinsOfAster'
W = '/home/claude/work'
OUT = W + '/assembly/RuinsOfAster'
A = OUT + '/Assets'

KEEP_GUID = {
    'Assets/Resources/Art/World.fbx': 'ce5e5a9b0980734458141e45276d9c15',
    'Assets/Scenes/Main.unity': 'f25182acf75adec43bc3702dc5320300',
    'Assets/Scripts/Runtime/Expedition.cs': '0c92257efce9549885ebffbe8c9b12bb',
    'Assets/Scripts/Core/ExpeditionState.cs': '608b32c5c1285e95832b42d6245bed29',
    'Assets/Resources/Fonts/Body.ttf': '82e885db088dfe24c87f96411e7e71d4',
    'Assets/Resources/Fonts/Title.ttf': '278778870b0cff843888b5201a7d0266',
    'Assets/Materials/AsterSky.mat': '354031d706a0a4a43b1ef196c51ec0ed',
    'Assets/Resources/AR/DiscCard.png': 'f5914832ac39c124082477c1d0ef0940',
}


def guid(rel):
    if rel in KEEP_GUID:
        return KEEP_GUID[rel]
    return hashlib.md5(('aster:' + rel).encode()).hexdigest()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def rel(path):
    return os.path.relpath(path, OUT).replace('\\', '/')


def folder_meta(path):
    r = rel(path)
    write(path + '.meta', f'fileFormatVersion: 2\nguid: {guid(r)}\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {{}}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n')


def ensure_folder_metas():
    for root, dirs, files in os.walk(A):
        for d in dirs:
            p = os.path.join(root, d)
            if not os.path.exists(p + '.meta'):
                folder_meta(p)


# ----------------------------------------------------------------------------- meta templates
def mono_meta(r):
    return (f'fileFormatVersion: 2\nguid: {guid(r)}\nMonoImporter:\n  externalObjects: {{}}\n  serializedVersion: 2\n  defaultReferences: []\n'
            '  executionOrder: 0\n  icon: {instanceID: 0}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n')


def shader_meta(r):
    return (f'fileFormatVersion: 2\nguid: {guid(r)}\nShaderImporter:\n  externalObjects: {{}}\n  defaultTextures: []\n  nonModifiableTextures: []\n'
            '  preprocessorOverride: 0\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n')


def native_meta(r, main=2100000):
    return (f'fileFormatVersion: 2\nguid: {guid(r)}\nNativeFormatImporter:\n  externalObjects: {{}}\n  mainObjectFileID: {main}\n  userData: \n'
            '  assetBundleName: \n  assetBundleVariant: \n')


def text_meta(r):
    return f'fileFormatVersion: 2\nguid: {guid(r)}\nTextScriptImporter:\n  externalObjects: {{}}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n'


def default_meta(r):
    return f'fileFormatVersion: 2\nguid: {guid(r)}\nDefaultImporter:\n  externalObjects: {{}}\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n'


def font_meta(r, names):
    fn = ''.join(f'\n  - {n}' for n in names)
    return (f'fileFormatVersion: 2\nguid: {guid(r)}\nTrueTypeFontImporter:\n  externalObjects: {{}}\n  serializedVersion: 4\n  fontSize: 16\n'
            f'  forceTextureCase: -2\n  characterSpacing: 0\n  characterPadding: 1\n  includeFontData: 1\n  fontNames:{fn}\n  fallbackFontReferences: []\n'
            '  customCharacters: \n  fontRenderingMode: 0\n  ascentCalculationMode: 1\n  useLegacyBoundsCalculation: 0\n  shouldRoundAdvanceValue: 1\n'
            '  userData: \n  assetBundleName: \n  assetBundleVariant: \n')


def audio_meta(r, file):
    name = os.path.splitext(os.path.basename(file))[0]
    long_clip = name.startswith(('mus_', 'amb_'))
    loop3d = name.startswith('loop_')
    load = 2 if long_clip else (1 if loop3d else 0)        # 0 DecompressOnLoad, 1 CompressedInMemory, 2 Streaming
    mono = 0 if (long_clip or name.startswith('stinger')) else 1
    q = 0.55 if long_clip else 0.7
    return (f'fileFormatVersion: 2\nguid: {guid(r)}\nAudioImporter:\n  externalObjects: {{}}\n  serializedVersion: 8\n  defaultSettings:\n'
            f'    serializedVersion: 2\n    loadType: {load}\n    sampleRateSetting: 0\n    sampleRateOverride: 44100\n    compressionFormat: 1\n'
            f'    quality: {q}\n    conversionMode: 0\n    preloadAudioData: {0 if long_clip else 1}\n  platformSettingOverrides: {{}}\n  forceToMono: {mono}\n'
            f'  normalize: 0\n  loadInBackground: {1 if long_clip else 0}\n  ambisonic: 0\n  3D: 1\n  userData: \n  assetBundleName: \n  assetBundleVariant: \n')


def tex_meta(r, kind='color', max_size=1024, android_max=None, mips=True, srgb=True, alpha_transparency=False, wrap=0, wrap_v=None,
             readable=False, compress=True, filter_mode=1, aniso=2, sprite_border=None, sprite=False, ppu=100, npot=1):
    """kind: color | normal | linear | sprite"""
    tex_type = 1 if kind == 'normal' else (8 if sprite else 0)
    srgb_v = 0 if kind in ('normal', 'linear') else (1 if srgb else 0)
    wv = wrap if wrap_v is None else wrap_v
    border = sprite_border or (0, 0, 0, 0)
    android_max = android_max or max_size
    comp = 1 if compress else 0
    plat = ''
    for target, mx, cmp in (('DefaultTexturePlatform', max_size, comp), ('Standalone', max_size, comp), ('Android', android_max, comp)):
        overridden = 1 if target == 'Android' else 0
        fmt = -1
        plat += (f'  - serializedVersion: 4\n    buildTarget: {target}\n    maxTextureSize: {mx}\n    resizeAlgorithm: 0\n    textureFormat: {fmt}\n'
                 f'    textureCompression: {cmp}\n    compressionQuality: 50\n    crunchedCompression: 0\n    allowsAlphaSplitting: 0\n    overridden: {overridden}\n'
                 '    ignorePlatformSupport: 0\n    androidETC2FallbackOverride: 0\n    forceMaximumCompressionQuality_BC6H_BC7: 0\n')
    sprite_sheet = ('  spriteSheet:\n    serializedVersion: 2\n    sprites: []\n    outline: []\n    customData: \n    physicsShape: []\n    bones: []\n'
                    '    spriteID: \n    internalID: 0\n    vertices: []\n    indices: \n    edges: []\n    weights: []\n    secondaryTextures: []\n'
                    '    spriteCustomMetadata:\n      entries: []\n    nameFileIdTable: {}\n')
    if sprite:
        sid = hashlib.md5(('sprite:' + r).encode()).hexdigest()
        sprite_sheet = sprite_sheet.replace('    spriteID: \n', f'    spriteID: {sid[:16]}{sid[16:]}\n')
    return f'''fileFormatVersion: 2
guid: {guid(r)}
TextureImporter:
  internalIDToNameTable: []
  externalObjects: {{}}
  serializedVersion: 13
  mipmaps:
    mipMapMode: 0
    enableMipMap: {1 if mips else 0}
    sRGBTexture: {srgb_v}
    linearTexture: 0
    fadeOut: 0
    borderMipMap: 0
    mipMapsPreserveCoverage: {1 if alpha_transparency and kind == 'color' and not sprite else 0}
    alphaTestReferenceValue: 0.5
    mipMapFadeDistanceStart: 1
    mipMapFadeDistanceEnd: 3
  bumpmap:
    convertToNormalMap: 0
    externalNormalMap: 0
    heightScale: 0.25
    normalMapFilter: 0
    flipGreenChannel: 0
  isReadable: {1 if readable else 0}
  streamingMipmaps: 0
  streamingMipmapsPriority: 0
  vTOnly: 0
  ignoreMipmapLimit: 0
  grayScaleToAlpha: 0
  generateCubemap: 6
  cubemapConvolution: 0
  seamlessCubemap: 0
  textureFormat: 1
  maxTextureSize: {max_size}
  textureSettings:
    serializedVersion: 2
    filterMode: {filter_mode}
    aniso: {aniso}
    mipBias: 0
    wrapU: {wrap}
    wrapV: {wv}
    wrapW: 0
  nPOTScale: {npot}
  lightmap: 0
  compressionQuality: 50
  spriteMode: {1 if sprite else 0}
  spriteExtrude: 1
  spriteMeshType: {0 if sprite else 1}
  alignment: 0
  spritePivot: {{x: 0.5, y: 0.5}}
  spritePixelsToUnits: {ppu}
  spriteBorder: {{x: {border[0]}, y: {border[1]}, z: {border[2]}, w: {border[3]}}}
  spriteGenerateFallbackPhysicsShape: 0
  alphaUsage: 1
  alphaIsTransparency: {1 if alpha_transparency else 0}
  spriteTessellationDetail: -1
  textureType: {tex_type}
  textureShape: 1
  singleChannelComponent: 0
  flipbookRows: 1
  flipbookColumns: 1
  maxTextureSizeSet: 0
  compressionQualitySet: 0
  textureFormatSet: 0
  ignorePngGamma: 0
  applyGammaDecoding: 0
  swizzle: 50462976
  cookieLightType: 0
  platformSettings:
{plat}{sprite_sheet}  mipmapLimitGroupName:
  pSDRemoveMatte: 0
  userData:
  assetBundleName:
  assetBundleVariant:
'''


# ----------------------------------------------------------------------------- material writer
def tex_ref(r):
    return '{fileID: 0}' if r is None else f'{{fileID: 2800000, guid: {guid(r)}, type: 3}}'


def material(name, shader_rel, tex=None, floats=None, colors=None, keywords=(), queue=-1, instancing=1, builtin_shader=None):
    tex = tex or {}
    floats = floats or {}
    colors = colors or {}
    shader = builtin_shader or f'{{fileID: 4800000, guid: {guid(shader_rel)}, type: 3}}'
    te = ''
    for k, v in sorted(tex.items()):
        r, sc = (v, (1, 1)) if not isinstance(v, tuple) else v
        te += f'    - {k}:\n        m_Texture: {tex_ref(r)}\n        m_Scale: {{x: {sc[0]}, y: {sc[1]}}}\n        m_Offset: {{x: 0, y: 0}}\n'
    fl = ''.join(f'    - {k}: {v}\n' for k, v in sorted(floats.items()))
    co = ''.join(f'    - {k}: {{r: {c[0]}, g: {c[1]}, b: {c[2]}, a: {c[3] if len(c) > 3 else 1}}}\n' for k, c in sorted(colors.items()))
    kw = ''.join(f'\n  - {k}' for k in keywords) if keywords else ' []'
    return f'''%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!21 &2100000
Material:
  serializedVersion: 8
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_Name: {name}
  m_Shader: {shader}
  m_Parent: {{fileID: 0}}
  m_ModifiedSerializedProperties: 0
  m_ValidKeywords:{kw}
  m_InvalidKeywords: []
  m_LightmapFlags: 4
  m_EnableInstancingVariants: {instancing}
  m_DoubleSidedGI: 0
  m_CustomRenderQueue: {queue}
  stringTagMap: {{}}
  disabledShaderPasses: []
  m_LockedProperties:
  m_SavedProperties:
    serializedVersion: 3
    m_TexEnvs:
{te if te else '    []' + chr(10)}    m_Ints: []
    m_Floats:
{fl if fl else '    []' + chr(10)}    m_Colors:
{co if co else '    []' + chr(10)}  m_BuildTextureStacks: []
  m_AllowLocking: 1
'''.replace('    m_TexEnvs:\n    []\n', '    m_TexEnvs: []\n').replace('    m_Floats:\n    []\n', '    m_Floats: []\n').replace('    m_Colors:\n    []\n', '    m_Colors: []\n')


def srgb_to_lin(c):
    return c  # material colours are stored as authored (Unity converts _Color in Linear space itself)


T = lambda n: f'Assets/Resources/FX/{n}.png' if n.startswith('T_Glyphs_') else f'Assets/Textures/{n}.png'
SH = lambda n: f'Assets/Shaders/{n}.shader'


def build_materials():
    noise = T('T_Noise_A')
    mats = {}

    weather = T('T_Weather_A')

    def stone(n, a, nm, tile, color=(1, 1, 1), moss=0.35, tint=0.16, smooth=0.16, edge=0.45, grime=0.35, moss_scale=0.7, age=0.6, desat=0.14):
        s = 1.0 / tile
        mats[n] = material(n, SH('AsterStone'), tex={'_MainTex': (T(a), (s, s)), '_BumpMap': (T(nm), (s, s)), '_MossTex': T('T_Moss_A'), '_NoiseTex': noise,
                                                     '_WeatherTex': weather},
                           floats={'_BumpScale': 0.9, '_Smoothness': smooth, '_TintVar': tint, '_WarmCool': 0.05, '_EdgeLight': edge, '_AOStrength': 0.9,
                                   '_MossAmount': moss, '_MossScale': moss_scale, '_Grime': grime, '_Glow': 0, '_Weather': age, '_WeatherScale': 0.33,
                                   '_Desaturate': desat},
                           colors={'_Color': (*color, 1), '_MossColor': (0.55, 0.62, 0.33, 1), '_GrimeColor': (0.36, 0.33, 0.27, 1),
                                   '_StreakColor': (0.42, 0.40, 0.36, 1), '_LichenColor': (0.78, 0.74, 0.52, 1)})

    def lit(n, a, nm=None, tile=None, color=(1, 1, 1), metal=0.0, smooth=0.3, mask=None, tint=0.1, edge=0.35, edge_color=(1, 0.9, 0.7), emission=(0, 0, 0), bump=0.8,
            age=0.0, age_color=(0.62, 0.6, 0.56), verd=0.0, verd_color=(0.32, 0.55, 0.47), stains=0.35):
        s = (1.0 / tile) if tile else 1.0
        tex = {'_MainTex': (T(a), (s, s)) if a else (None, (1, 1)), '_BumpMap': (T(nm), (s, s)) if nm else (None, (1, 1)),
               '_MaskTex': (T(mask), (s, s)) if mask else (None, (1, 1)), '_WeatherTex': weather}
        mats[n] = material(n, SH('AsterLit'), tex=tex,
                           floats={'_BumpScale': bump if nm else 0, '_Metallic': metal, '_Smoothness': smooth, '_UseMask': 1 if mask else 0, '_TintVar': tint,
                                   '_EdgeLight': edge, '_AOStrength': 0.9, '_Glow': 0, '_Age': age, '_Verdigris': verd, '_Stains': stains},
                           colors={'_Color': (*color, 1), '_EdgeColor': (*edge_color, 1), '_EmissionColor': (*emission, 1), '_AgeColor': (*age_color, 1),
                                   '_VerdigrisColor': (*verd_color, 1)})

    def foliage(n, a, nm=None, wind=0.06, trans=0.6, cutoff=0.45, tintvar=0.18, color=(1, 1, 1), smooth=0.12, trans_color=(0.75, 0.95, 0.35)):
        mats[n] = material(n, SH('AsterFoliage'), tex={'_MainTex': T(a)},
                           floats={'_Cutoff': cutoff, '_TintVar': tintvar, '_YellowShift': 0.35, '_Translucency': trans, '_AOStrength': 0.8,
                                   '_WindStrength': wind, '_WindSpeed': 1.1, '_Smoothness': smooth},
                           colors={'_Color': (*color, 1), '_TransColor': (*trans_color, 1)}, queue=2450)

    stone('M_Sandstone', 'T_Sandstone_A', 'T_Sandstone_N', 2.0, color=(1.0, 0.97, 0.92), moss=0.34, tint=0.2, grime=0.4, age=0.68)
    stone('M_Paving', 'T_Paving_A', 'T_Paving_N', 2.0, color=(1.0, 0.98, 0.94), moss=0.42, tint=0.24, grime=0.5, moss_scale=0.9, age=0.5)
    stone('M_Rock', 'T_Rock_A', 'T_Rock_N', 4.0, color=(0.88, 0.82, 0.74), moss=0.5, smooth=0.12, tint=0.18, grime=0.4, age=0.5, desat=0.08)
    stone('M_Plaster', 'T_Plaster_A', 'T_Plaster_N', 2.0, color=(1.0, 0.98, 0.95), moss=0.18, tint=0.1, grime=0.55, smooth=0.12, edge=0.3, age=0.75)
    lit('M_Wood', 'T_Wood_A', 'T_Wood_N', 1.0, smooth=0.22, edge=0.3, age=0.45, stains=0.5)
    lit('M_WoodDark', 'T_WoodDark_A', 'T_WoodDark_N', 1.0, smooth=0.2, edge=0.3, age=0.35, stains=0.45)
    lit('M_Bronze', 'T_Bronze_A', 'T_Bronze_N', 0.5, metal=0.85, smooth=0.55, mask='T_Bronze_M', edge=0.5, edge_color=(1, 0.88, 0.6), verd=0.75, stains=0.2)
    lit('M_Iron', 'T_Iron_A', 'T_Iron_N', 0.5, metal=0.7, smooth=0.4, mask='T_Iron_M', edge=0.3, verd=0.6, verd_color=(0.45, 0.24, 0.12), stains=0.3)
    lit('M_Canvas', 'T_Canvas_A', 'T_Canvas_N', 1.0, color=(0.96, 0.88, 0.74), smooth=0.08, edge=0.1, bump=0.5, age=0.3, stains=0.55)
    lit('M_Rope', 'T_Rope_A', 'T_Rope_N', 0.25, smooth=0.1, edge=0.1, age=0.4, stains=0.2)
    lit('M_Terracotta', 'T_Terracotta_A', 'T_Terracotta_N', 0.5, smooth=0.3, edge=0.35, age=0.2, stains=0.45)
    lit('M_RoofTile', 'T_RoofTile_A', 'T_RoofTile_N', 1.0, smooth=0.25, edge=0.25, bump=1.0, age=0.25, stains=0.6, verd=0.35, verd_color=(0.4, 0.47, 0.3))
    lit('M_RoofSlate', 'T_RoofSlate_A', 'T_RoofSlate_N', 1.0, smooth=0.35, edge=0.25, stains=0.5, verd=0.3, verd_color=(0.62, 0.62, 0.46))
    lit('M_Leather', 'T_Leather_A', 'T_Leather_N', 0.5, smooth=0.35, edge=0.3, age=0.35, stains=0.3)
    lit('M_Cloth', 'T_Cloth_A', 'T_Cloth_N', 0.5, color=(0.25, 0.55, 0.57), smooth=0.08, edge=0.1, bump=0.5, age=0.4, stains=0.4)
    lit('M_Bark', 'T_Bark_A', 'T_Bark_N', 1.0, smooth=0.1, edge=0.15, bump=1.0, stains=0.2)
    lit('M_Carved', 'T_Carved_A', 'T_Carved_N', None, color=(1.0, 0.93, 0.82), mask='T_Carved_M', smooth=0.2, edge=0.4, bump=1.0, age=0.1, stains=0.45)
    lit('M_CarvedBronze', 'T_Carved_A', 'T_Carved_N', None, color=(1.0, 0.78, 0.45), metal=0.8, smooth=0.5, edge=0.5, bump=1.0, verd=0.7, stains=0.15)
    lit('M_Mirror', None, None, None, color=(0.92, 0.9, 0.85), metal=1.0, smooth=0.96, edge=0.0, tint=0.0, stains=0.0)
    lit('M_Collision', None, None, None, color=(1, 0, 1), stains=0.0)
    lit('M_GlyphInk', None, None, None, color=(0.13, 0.1, 0.08), smooth=0.05, edge=0.0, stains=0.0)
    lit('M_Jade', None, None, None, color=(0.36, 0.6, 0.46), smooth=0.62, edge=0.3, edge_color=(0.85, 1.0, 0.9), stains=0.1, age=0.1)
    lit('M_Lumen', None, None, None, color=(0.58, 0.7, 0.6), smooth=0.45, edge=0.2, emission=(0.05, 0.16, 0.08), stains=0.15)
    foliage('M_Foliage', 'T_Foliage_A', wind=0.06, trans=0.65)
    foliage('M_Grass', 'T_Grass_A', wind=0.09, trans=0.55, cutoff=0.5)
    foliage('M_Ivy', 'T_Ivy_A', wind=0.025, trans=0.5)
    foliage('M_Lily', 'T_Lily_A', wind=0.0, trans=0.2, smooth=0.45)
    foliage('M_Banner', 'T_Banner_A', wind=0.04, trans=0.25, tintvar=0.04, smooth=0.1, trans_color=(0.25, 0.6, 0.6), color=(0.9, 0.86, 0.79))
    foliage('M_Paper', 'T_Paper_A', wind=0.0, trans=0.15, tintvar=0.03, smooth=0.1, trans_color=(1, 0.95, 0.8))
    mats['M_Ground'] = material('M_Ground', SH('AsterGround'), tex={'_GrassTex': T('T_GroundGrass_A'), '_DirtTex': T('T_GroundDirt_A'),
                                                                     '_LitterTex': T('T_GroundLitter_A'), '_MudTex': T('T_GroundMud_A'),
                                                                     '_BumpMap': T('T_GroundGrass_N'), '_NoiseTex': noise, '_RockTex': T('T_Rock_A')},
                                floats={'_Tile': 0.25, '_BlendSharp': 0.2, '_AOStrength': 0.85, '_MacroVar': 0.18, '_RockTile': 0.25, '_SlopeStart': 0.72})

    def water(n, flow, ripple, foam, alpha_s, alpha_d, normal_strength, shallow=(0.31, 0.76, 0.71), deep=(0.07, 0.42, 0.44)):
        mats[n] = material(n, SH('AsterWater'), tex={'_NormalA': T('T_Water_N'), '_NormalB': T('T_WaterFlow_N'), '_FoamTex': T('T_Foam_A')},
                           floats={'_RippleScale': ripple, '_FlowSpeed': flow, '_NormalStrength': normal_strength, '_Smoothness': 0.93,
                                   '_AlphaShallow': alpha_s, '_AlphaDeep': alpha_d, '_FoamAmount': foam, '_Fill': 1.05, '_Drain': 0, '_FrontSoft': 0.1, '_Fade': 1,
                                   '_Reverse': 0},
                           colors={'_Shallow': (*shallow, 1), '_Deep': (*deep, 1), '_FoamColor': (0.92, 0.97, 0.94, 1)}, queue=3000)

    water('M_Water', 0.0, 0.55, 0.8, 0.6, 0.92, 0.55)
    water('M_WaterFlow', 0.7, 0.8, 1.0, 0.62, 0.9, 0.7)
    water('M_WaterFall', 1.9, 1.1, 1.6, 0.7, 0.85, 0.9, shallow=(0.55, 0.86, 0.82))
    mats['M_Beam'] = material('M_Beam', SH('AsterBeam'), tex={'_MainTex': T('T_Beam_A')}, floats={'_Intensity': 0.32, '_NearFade': 1.5, '_Scroll': 0.05},
                              colors={'_Color': (1.0, 0.88, 0.6, 1)})
    mats['M_Flame'] = material('M_Flame', SH('AsterGlow'), tex={'_MainTex': T('T_Dust_A')}, floats={'_Flicker': 0.3, '_Glow': 1},
                               colors={'_Color': (1.6, 0.85, 0.3, 1)})
    mats['M_Glass'] = material('M_Glass', SH('AsterGlass'), floats={'_Smoothness': 0.92}, colors={'_Color': (1, 0.95, 0.8, 0.25), '_EmissionColor': (0.6, 0.35, 0.1, 1)})
    mats['M_Amber'] = material('M_Amber', SH('AsterGlass'), floats={'_Smoothness': 0.9}, colors={'_Color': (0.95, 0.6, 0.18, 0.55), '_EmissionColor': (0.5, 0.24, 0.04, 1)})
    return mats


# ----------------------------------------------------------------------------- scene
def scene_yaml(sun_rot):
    world_guid = KEEP_GUID['Assets/Resources/Art/World.fbx']
    expedition_guid = KEEP_GUID['Assets/Scripts/Runtime/Expedition.cs']
    sky = KEEP_GUID['Assets/Materials/AsterSky.mat']
    qx, qy, qz, qw = sun_rot
    with open(SRC + '/Assets/Scenes/Main.unity', encoding='utf-8') as f:
        orig = f.read()
    head = orig[:orig.index('--- !u!1 &104399105')]
    # render settings tuned for the warm afternoon haze (the game re-applies them at runtime)
    rep = {
        '  m_FogColor: {r: 0.67, g: 0.74, b: 0.68, a: 1}': '  m_FogColor: {r: 0.66, g: 0.76, b: 0.74, a: 1}',
        '  m_FogMode: 1': '  m_FogMode: 3',
        '  m_FogDensity: 0.01': '  m_FogDensity: 0.0095',
        '  m_AmbientSkyColor: {r: 0.51, g: 0.63, b: 0.7, a: 1}': '  m_AmbientSkyColor: {r: 0.56, g: 0.68, b: 0.78, a: 1}',
        '  m_AmbientEquatorColor: {r: 0.4, g: 0.46, b: 0.41, a: 1}': '  m_AmbientEquatorColor: {r: 0.44, g: 0.5, b: 0.44, a: 1}',
        '  m_AmbientGroundColor: {r: 0.26, g: 0.25, b: 0.18, a: 1}': '  m_AmbientGroundColor: {r: 0.25, g: 0.23, b: 0.18, a: 1}',
        '  m_Sun: {fileID: 1444255331}': '  m_Sun: {fileID: 200000002}',
    }
    for a, b in rep.items():
        assert a in head, a
        head = head.replace(a, b)
    body = f'''--- !u!1 &100000001
GameObject:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  serializedVersion: 6
  m_Component:
  - component: {{fileID: 100000003}}
  - component: {{fileID: 100000002}}
  m_Layer: 0
  m_Name: Expedition
  m_TagString: Untagged
  m_Icon: {{fileID: 0}}
  m_NavMeshLayer: 0
  m_StaticEditorFlags: 0
  m_IsActive: 1
--- !u!114 &100000002
MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: 100000001}}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {{fileID: 11500000, guid: {expedition_guid}, type: 3}}
  m_Name:
  m_EditorClassIdentifier: Assembly-CSharp::Aster.Expedition
  world: {{fileID: 0}}
  sun: {{fileID: 200000002}}
--- !u!4 &100000003
Transform:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: 100000001}}
  serializedVersion: 2
  m_LocalRotation: {{x: 0, y: 0, z: 0, w: 1}}
  m_LocalPosition: {{x: 0, y: 0, z: 0}}
  m_LocalScale: {{x: 1, y: 1, z: 1}}
  m_ConstrainProportionsScale: 0
  m_Children: []
  m_Father: {{fileID: 0}}
  m_LocalEulerAnglesHint: {{x: 0, y: 0, z: 0}}
--- !u!1 &200000001
GameObject:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  serializedVersion: 6
  m_Component:
  - component: {{fileID: 200000003}}
  - component: {{fileID: 200000002}}
  m_Layer: 0
  m_Name: Sun
  m_TagString: Untagged
  m_Icon: {{fileID: 0}}
  m_NavMeshLayer: 0
  m_StaticEditorFlags: 0
  m_IsActive: 1
--- !u!108 &200000002
Light:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: 200000001}}
  m_Enabled: 1
  serializedVersion: 12
  m_Type: 1
  m_Color: {{r: 1, g: 0.87, b: 0.68, a: 1}}
  m_Intensity: 1.2
  m_Range: 10
  m_SpotAngle: 30
  m_InnerSpotAngle: 21.80208
  m_CookieSize2D: {{x: 0.5, y: 0.5}}
  m_Shadows:
    m_Type: 2
    m_Resolution: -1
    m_CustomResolution: -1
    m_Strength: 0.82
    m_Bias: 0.04
    m_NormalBias: 0.35
    m_NearPlane: 0.2
    m_CullingMatrixOverride:
      e00: 1
      e01: 0
      e02: 0
      e03: 0
      e10: 0
      e11: 1
      e12: 0
      e13: 0
      e20: 0
      e21: 0
      e22: 1
      e23: 0
      e30: 0
      e31: 0
      e32: 0
      e33: 1
    m_UseCullingMatrixOverride: 0
  m_Cookie: {{fileID: 0}}
  m_DrawHalo: 0
  m_Flare: {{fileID: 0}}
  m_RenderMode: 0
  m_CullingMask:
    serializedVersion: 2
    m_Bits: 4294967295
  m_RenderingLayerMask: 1
  m_Lightmapping: 4
  m_LightShadowCasterMode: 0
  m_AreaSize: {{x: 1, y: 1}}
  m_BounceIntensity: 1
  m_ColorTemperature: 6570
  m_UseColorTemperature: 0
  m_BoundingSphereOverride: {{x: 0, y: 0, z: 0, w: 0}}
  m_UseBoundingSphereOverride: 0
  m_UseViewFrustumForShadowCasterCull: 1
  m_ForceVisible: 0
  m_ShadowRadius: 0
  m_ShadowAngle: 0
  m_LightUnit: 1
  m_LuxAtDistance: 1
  m_EnableSpotReflector: 1
--- !u!4 &200000003
Transform:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: 200000001}}
  serializedVersion: 2
  m_LocalRotation: {{x: {qx:.6f}, y: {qy:.6f}, z: {qz:.6f}, w: {qw:.6f}}}
  m_LocalPosition: {{x: 0, y: 40, z: 0}}
  m_LocalScale: {{x: 1, y: 1, z: 1}}
  m_ConstrainProportionsScale: 0
  m_Children: []
  m_Father: {{fileID: 0}}
  m_LocalEulerAnglesHint: {{x: 0, y: 0, z: 0}}
--- !u!1001 &300000001
PrefabInstance:
  m_ObjectHideFlags: 0
  serializedVersion: 2
  m_Modification:
    serializedVersion: 3
    m_TransformParent: {{fileID: 0}}
    m_Modifications: []
    m_RemovedComponents: []
    m_RemovedGameObjects: []
    m_AddedGameObjects: []
    m_AddedComponents: []
  m_SourcePrefab: {{fileID: 100100000, guid: {world_guid}, type: 3}}
--- !u!1660057539 &9223372036854775807
SceneRoots:
  m_ObjectHideFlags: 0
  m_Roots:
  - {{fileID: 300000001}}
  - {{fileID: 100000003}}
  - {{fileID: 200000003}}
'''
    return head.replace('{fileID: 2100000, guid: 354031d706a0a4a43b1ef196c51ec0ed, type: 2}', f'{{fileID: 2100000, guid: {sky}, type: 2}}') + body


def look_rotation(fwd, up=(0, 1, 0)):
    import numpy as np
    f = np.array(fwd, float); f /= np.linalg.norm(f)
    r = np.cross(up, f); r /= np.linalg.norm(r)
    u = np.cross(f, r)
    m = np.array([r, u, f]).T          # columns = right, up, forward
    tr = m[0, 0] + m[1, 1] + m[2, 2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        w = 0.25 * s; x = (m[2, 1] - m[1, 2]) / s; y = (m[0, 2] - m[2, 0]) / s; z = (m[1, 0] - m[0, 1]) / s
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        w = (m[2, 1] - m[1, 2]) / s; x = 0.25 * s; y = (m[0, 1] + m[1, 0]) / s; z = (m[0, 2] + m[2, 0]) / s
    elif m[1, 1] > m[2, 2]:
        s = math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        w = (m[0, 2] - m[2, 0]) / s; x = (m[0, 1] + m[1, 0]) / s; y = 0.25 * s; z = (m[1, 2] + m[2, 1]) / s
    else:
        s = math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
        w = (m[1, 0] - m[0, 1]) / s; x = (m[0, 2] + m[2, 0]) / s; y = (m[1, 2] + m[2, 1]) / s; z = 0.25 * s
    return (x, y, z, w)


def fbx_meta(materials):
    ext = ''
    for m in sorted(materials):
        ext += (f'  - first:\n      type: UnityEngine:Material\n      assembly: UnityEngine.CoreModule\n      name: {m}\n'
                f'    second: {{fileID: 2100000, guid: {guid("Assets/Materials/" + m + ".mat")}, type: 2}}\n')
    with open(SRC + '/Assets/Resources/Art/World.fbx.meta', encoding='utf-8') as f:
        t = f.read()
    t = t.replace('  externalObjects: {}\n', '  externalObjects:\n' + ext, 1)
    rep = {'    materialImportMode: 1': '    materialImportMode: 2', '    importVisibility: 1': '    importVisibility: 0',
           '    importBlendShapes: 1': '    importBlendShapes: 0', '    preserveHierarchy: 0': '    preserveHierarchy: 1',
           '    sortHierarchyByName: 1': '    sortHierarchyByName: 0', '  animationType: 2': '  animationType: 0',
           '    importPhysicalCameras: 1': '    importPhysicalCameras: 0'}
    for a, b in rep.items():
        assert a in t, a
        t = t.replace(a, b)
    return t


# ----------------------------------------------------------------------------- main
def main():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    shutil.copytree(SRC, OUT, ignore=shutil.ignore_patterns('Library', 'Temp', 'Obj', 'obj', 'Logs', 'UserSettings', 'Builds', '*.csproj', '*.sln'))
    # ---- remove the old implementation (scripts, shaders, art, audio, third-party, references)
    for p in ['Assets/Scripts', 'Assets/Shaders', 'Assets/Editor', 'Assets/ThirdParty', 'Assets/Resources/Art', 'Assets/Resources/Audio',
              'Assets/Resources/Nature', 'Assets/Resources/Reference', 'Assets/Resources/Restoration']:
        full = os.path.join(OUT, p)
        if os.path.exists(full):
            shutil.rmtree(full)
        if os.path.exists(full + '.meta'):
            os.remove(full + '.meta')
    for f in glob.glob(A + '/Materials/*'):
        if not os.path.basename(f).startswith('AsterSky.mat'):
            os.remove(f)
    # ---- scripts
    for src_root, dst_root in ((W + '/unity/Scripts', A + '/Scripts'), (W + '/unity/Editor', A + '/Editor')):
        for f in glob.glob(src_root + '/**/*.cs', recursive=True):
            dst = os.path.join(dst_root, os.path.relpath(f, src_root))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(f, dst)
            write(dst + '.meta', mono_meta(rel(dst)))
    # ---- shaders
    for f in glob.glob(W + '/unity/Shaders/*.shader'):
        dst = A + '/Shaders/' + os.path.basename(f)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(f, dst)
        write(dst + '.meta', shader_meta(rel(dst)))
    # ---- textures
    cutout = {'T_Foliage_A', 'T_Grass_A', 'T_Ivy_A', 'T_Lily_A', 'T_Banner_A', 'T_Paper_A', 'T_Dust_A', 'T_Sparkle_A', 'T_Beam_A', 'T_Foam_A', 'T_Rain_A', 'T_Splash_A',
              'T_MaiPaint_A'}
    big = {'T_Foliage_A': 2048, 'T_Grass_A': 2048, 'T_Carved_A': 2048, 'T_Carved_N': 2048, 'T_Carved_M': 2048, 'T_Sky_A': 2048, 'T_NightSky_A': 2048,
           'T_Glyphs_A': 2048, 'T_Glyphs_N': 2048}
    for f in sorted(glob.glob(W + '/tex/T_*.png')):
        n = os.path.splitext(os.path.basename(f))[0]
        if n == 'T_Carved_H':
            continue          # height map only used to derive the normal map; not needed at runtime
        # the Aster script atlas is loaded at runtime (journal, AR, glyph fallback): it lives in Resources/FX
        dst = (A + '/Resources/FX/' if n.startswith('T_Glyphs_') else A + '/Textures/') + n + '.png'
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(f, dst)
        mx = big.get(n, 1024)
        android = 1024 if mx > 1024 and n not in ('T_Carved_A', 'T_Foliage_A', 'T_Sky_A', 'T_NightSky_A', 'T_Glyphs_A') else mx
        if n.endswith('_N'):
            meta = tex_meta(rel(dst), 'normal', mx, android)
        elif n.endswith(('_M', '_H')) or n in ('T_Noise_A', 'T_Weather_A'):
            meta = tex_meta(rel(dst), 'linear', mx, android)
        elif n in ('T_Sky_A', 'T_NightSky_A'):
            meta = tex_meta(rel(dst), 'color', 2048, 2048, mips=False, wrap=0, wrap_v=1, aniso=1)
        elif n == 'T_Glyphs_A':
            meta = tex_meta(rel(dst), 'color', 2048, 2048, alpha_transparency=True, wrap=1, aniso=4)
        elif n == 'T_Beam_A':
            meta = tex_meta(rel(dst), 'color', 256, 256, alpha_transparency=True, wrap=1)
        else:
            meta = tex_meta(rel(dst), 'color', mx, android, alpha_transparency=n in cutout)
        write(dst + '.meta', meta)
    # ---- materials
    for name, text in build_materials().items():
        dst = A + '/Materials/' + name + '.mat'
        write(dst, text)
        write(dst + '.meta', native_meta(rel(dst)))
    sky = material('AsterSky', SH('AsterSky'), tex={'_MainTex': T('T_Sky_A'), '_NightTex': T('T_NightSky_A')},
                   floats={'_Exposure': 1.0, '_SunSize': 0.025, '_SunGlow': 0.6, '_Rotation': 0, '_CloudDrift': 0.25, '_Night': 0, '_Stars': 1,
                           '_NightRotation': 0, '_SkyMirror': 1},
                   colors={'_SunColor': (1, 0.95, 0.85, 1), '_Tint': (1, 1, 1, 1), '_Horizon': (0, 0, 0, 1), '_MoonColor': (0.8, 0.86, 1, 1),
                           '_MoonDir': (0.3, 0.6, -0.7, 0), '_SunDirSky': (0, 0, 0, 0)}, instancing=0)
    write(A + '/Materials/AsterSky.mat', sky)
    write(A + '/Materials/AsterSky.mat.meta', native_meta('Assets/Materials/AsterSky.mat'))
    fx = {
        'SunRay': material('SunRay', SH('AsterBeam'), tex={'_MainTex': T('T_Beam_A')}, floats={'_Intensity': 0.55, '_NearFade': 1.0, '_Scroll': 0.08},
                           colors={'_Color': (1.0, 0.86, 0.55, 1)}),
        'Dust': material('Dust', SH('AsterParticle'), tex={'_MainTex': T('T_Dust_A')}, floats={'_Boost': 1.3}, instancing=0),
        'Mist': material('Mist', SH('AsterParticle'), tex={'_MainTex': T('T_Dust_A')}, floats={'_Boost': 1.0}, instancing=0),
        'Rain': material('Rain', SH('AsterParticle'), tex={'_MainTex': T('T_Rain_A')}, floats={'_Boost': 1.0}, instancing=0),
        'Splash': material('Splash', SH('AsterParticle'), tex={'_MainTex': T('T_Splash_A')}, floats={'_Boost': 1.1}, instancing=0),
        # Aster script on the world (GlyphAtlas.Material) and the other effects loaded by name at runtime
        'GlyphCarved': material('GlyphCarved', SH('AsterGlyph'), tex={'_MainTex': T('T_Glyphs_A'), '_BumpMap': T('T_Glyphs_N')},
                                floats={'_Depth': 1.1, '_Soft': 0, '_Metallic': 0, '_Smoothness': 0.1, '_Reveal': 1},
                                colors={'_Color': (0.17, 0.14, 0.11, 0.86)}, instancing=0),
        'GlyphBronze': material('GlyphBronze', SH('AsterGlyph'), tex={'_MainTex': T('T_Glyphs_A'), '_BumpMap': T('T_Glyphs_N')},
                                floats={'_Depth': 0.9, '_Soft': 0, '_Metallic': 0.55, '_Smoothness': 0.35, '_Reveal': 1},
                                colors={'_Color': (0.13, 0.1, 0.06, 0.9)}, instancing=0),
        'GlyphPaper': material('GlyphPaper', SH('AsterGlyph'), tex={'_MainTex': T('T_Glyphs_A'), '_BumpMap': None},
                               floats={'_Depth': 0, '_Soft': 0.5, '_Metallic': 0, '_Smoothness': 0.05, '_Reveal': 1},
                               colors={'_Color': (0.09, 0.08, 0.07, 0.9)}, instancing=0),
        'GlyphShadow': material('GlyphShadow', SH('AsterGlyph'), tex={'_MainTex': T('T_Glyphs_A'), '_BumpMap': None},
                                floats={'_Depth': 0, '_Soft': 2.5, '_Metallic': 0, '_Smoothness': 0.05, '_Reveal': 1},
                                colors={'_Color': (0.03, 0.03, 0.04, 0.72)}, instancing=0),
        'GlyphUv': material('GlyphUv', SH('AsterInk'), tex={'_MainTex': T('T_Glyphs_A')}, floats={'_UseAlpha': 1, '_Reveal': 1},
                            colors={'_Color': (1.3, 1.0, 2.6, 1)}, instancing=0),
        'GlyphMoon': material('GlyphMoon', SH('AsterMoonGlyph'), tex={'_MainTex': T('T_Glyphs_A')}, floats={'_Waver': 0.0035, '_Reveal': 1},
                              colors={'_Color': (0.75, 0.86, 1.3, 1)}, instancing=0),
        'Paint': material('Paint', SH('AsterInk'), tex={'_MainTex': T('T_MaiPaint_A')}, floats={'_UseAlpha': 0, '_Reveal': 1},
                          colors={'_Color': (1.5, 1.5, 1.5, 1)}, instancing=0),
        'Firefly': material('Firefly', SH('AsterParticleAdd'), tex={'_MainTex': T('T_Dust_A')}, floats={'_Boost': 3.0, '_Blink': 0.6}, instancing=0),
        'TorchLens': material('TorchLens', SH('AsterGlow'), tex={'_MainTex': T('T_Dust_A')}, floats={'_Flicker': 0.04, '_Glow': 1},
                              colors={'_Color': (1.6, 1.4, 1.0, 1)}),
        'TorchBeam': material('TorchBeam', SH('AsterCone'), floats={'_Intensity': 0.22, '_NearFade': 0.35}, colors={'_Color': (1.0, 0.93, 0.78, 1)}, instancing=0),
        'StarGlow': material('StarGlow', SH('AsterGlow'), tex={'_MainTex': T('T_Dust_A')}, floats={'_Flicker': 0.0, '_Glow': 0},
                             colors={'_Color': (1.7, 1.15, 0.5, 1)}),
        'MoonRay': material('MoonRay', SH('AsterBeam'), tex={'_MainTex': T('T_Beam_A')}, floats={'_Intensity': 0.4, '_NearFade': 1.5, '_Scroll': 0.03},
                            colors={'_Color': (0.62, 0.76, 1.0, 1)}),
        'Ghost': material('Ghost', SH('AsterGhost'), floats={'_Alpha': 1, '_Fill': 0.12}, colors={'_Color': (0.55, 0.9, 1.0, 1)}, instancing=0),
        'SkyDome': material('SkyDome', SH('AsterSkyDome'), tex={'_MainTex': T('T_NightSky_A')}, floats={'_Boost': 1.6},
                            colors={'_Horizon': (0.05, 0.07, 0.1, 1)}, instancing=0),
        'Soil': material('Soil', SH('AsterSoil'), tex={'_MainTex': T('T_GroundDirt_A'), '_NoiseTex': T('T_Noise_A'), '_Mask': None},
                         floats={'_Layer': 0, '_Tiling': 3}, instancing=0),
        'Reticle': material('Reticle', SH('AsterReticle'), colors={'_Color': (0.95, 0.78, 0.42, 1)}, instancing=0),
    }
    for n, text in fx.items():
        dst = A + f'/Resources/FX/{n}.mat'
        write(dst, text)
        write(dst + '.meta', native_meta(rel(dst)))
    # ---- world
    man = json.load(open(W + '/build/WorldManifest.json'))
    os.makedirs(A + '/Resources/Art', exist_ok=True)
    shutil.copy2(W + '/build/World.fbx', A + '/Resources/Art/World.fbx')
    write(A + '/Resources/Art/World.fbx.meta', fbx_meta(man['materials']))
    shutil.copy2(W + '/build/WorldManifest.json', A + '/Resources/Art/WorldManifest.json')
    write(A + '/Resources/Art/WorldManifest.json.meta', text_meta('Assets/Resources/Art/WorldManifest.json'))
    from PIL import Image as _Im      # RGB so Unity picks an RGB format (a grey PNG may become Alpha8 and read as 0 in .r)
    _Im.open(W + '/build/SurfaceMap.png').convert('RGB').save(A + '/Resources/Art/SurfaceMap.png')
    write(A + '/Resources/Art/SurfaceMap.png.meta', tex_meta('Assets/Resources/Art/SurfaceMap.png', 'linear', 256, 256, mips=False, readable=True,
                                                             compress=False, filter_mode=0, wrap=1, aniso=0))
    # ---- audio
    for f in sorted(glob.glob(W + '/audio_out/*.ogg')):
        dst = A + '/Resources/Audio/' + os.path.basename(f)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(f, dst)
        write(dst + '.meta', audio_meta(rel(dst), f))
    # ---- fonts (Body/Title keep their GUIDs, new files take their place)
    fonts = {'Body.ttf': ('BeVietnamPro-Regular.ttf', ['Be Vietnam Pro', 'Roboto', 'Noto Sans']),
             'BodyBold.ttf': ('BeVietnamPro-SemiBold.ttf', ['Be Vietnam Pro SemiBold', 'Roboto', 'Noto Sans']),
             'Title.ttf': ('Lora-SemiBold.ttf', ['Lora SemiBold', 'Noto Serif', 'Roboto'])}
    for dstn, (srcn, names) in fonts.items():
        dst = A + '/Resources/Fonts/' + dstn
        shutil.copy2(W + '/ui_out/fonts/' + srcn, dst)
        write(dst + '.meta', font_meta(rel(dst), names))
    for extra in ('OFL.txt', 'FONTS.md'):
        shutil.copy2(W + '/ui_out/fonts/' + extra, A + '/Resources/Fonts/' + ('FONTS_LICENSE_OFL.txt' if extra == 'OFL.txt' else 'FONTS.md'))
    for extra in ('FONTS_LICENSE_OFL.txt', 'FONTS.md'):
        write(A + '/Resources/Fonts/' + extra + '.meta', text_meta('Assets/Resources/Fonts/' + extra))
    # ---- UI
    ui = json.load(open(W + '/ui_out/manifest.json'))
    for s in ui['sprites']:
        f = W + '/ui_out/' + s['file']
        dst = A + '/Resources/UI/Sprites/' + os.path.basename(f)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(f, dst)
        b = s['border'] or [0, 0, 0, 0]
        write(dst + '.meta', tex_meta(rel(dst), 'color', 1024, 1024, mips=False, alpha_transparency=True, compress=False, wrap=1, sprite=True,
                                      sprite_border=b, aniso=0, npot=0))
    for f in sorted(glob.glob(W + '/ui_out/icons/*.png')):
        dst = A + '/Resources/UI/Icons/' + os.path.basename(f)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(f, dst)
        write(dst + '.meta', tex_meta(rel(dst), 'color', 256, 256, mips=True, alpha_transparency=True, compress=False, wrap=1, sprite=True, aniso=0, npot=0))
    # story pages shown before a new journey (Blender renders of the built world, see blender/world/render_story.py)
    for f in sorted(glob.glob(W + '/ui_out/story/Story*.jpg')):
        dst = A + '/Resources/UI/Story/' + os.path.basename(f)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(f, dst)
        write(dst + '.meta', tex_meta(rel(dst), 'color', 2048, 2048, mips=False, wrap=1, sprite=True, aniso=0, npot=0))
    # item icons keep their GUIDs (read from the original metas)
    items_dir = A + '/Resources/UI/Items'
    for f in sorted(glob.glob(W + '/icons_out/*.png')):
        n = os.path.basename(f)
        dst = items_dir + '/' + n
        old_meta = SRC + '/Assets/Resources/UI/Items/' + n + '.meta'
        g = None
        if os.path.exists(old_meta):
            for line in open(old_meta):
                if line.startswith('guid:'):
                    g = line.split()[1]
        r = rel(dst)
        if g:
            KEEP_GUID[r] = g
        shutil.copy2(f, dst)
        write(dst + '.meta', tex_meta(r, 'color', 512, 512, mips=True, alpha_transparency=True, compress=False, wrap=1, sprite=True, aniso=0, npot=0))
    # Mai's journal map (gen_map.py over the Blender top-down passes)
    for f in sorted(glob.glob(W + '/ui_out/map/Map*.png')):
        dst = A + '/Resources/UI/Map/' + os.path.basename(f)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(f, dst)
        write(dst + '.meta', tex_meta(rel(dst), 'color', 2048, 2048, mips=False, wrap=1, aniso=0, npot=0))
    # ---- the printed AR card is gone (AR now places scenes on detected planes; no image tracking)
    for old in (A + '/Resources/AR', OUT + '/DiscCard_print.pdf'):
        if os.path.isdir(old):
            shutil.rmtree(old)
        elif os.path.exists(old):
            os.remove(old)
        if os.path.exists(old + '.meta'):
            os.remove(old + '.meta')
    # ---- scene
    import numpy as np
    sd = np.array(json.load(open(W + '/build/layout.json'))['sun_dir'])
    unity_dir = (-sd[0], sd[2], -sd[1])
    write(A + '/Scenes/Main.unity', scene_yaml(look_rotation(unity_dir)))
    # ---- ARCore: Required -> Optional (the whole game is playable with the 3D viewer; see README)
    arc = A + '/XR/Settings/ARCoreSettings.asset'
    t = open(arc, encoding='utf-8').read()
    assert '  m_Requirement: 0' in t
    write(arc, t.replace('  m_Requirement: 0', '  m_Requirement: 1'))
    # ---- folder metas, sanity
    ensure_folder_metas()
    missing = []
    for root, dirs, files in os.walk(A):
        for fn in files:
            if fn.endswith('.meta'):
                continue
            if not os.path.exists(os.path.join(root, fn) + '.meta'):
                missing.append(rel(os.path.join(root, fn)))
    guids = {}
    dup = []
    for m in glob.glob(A + '/**/*.meta', recursive=True):
        for line in open(m, encoding='utf-8'):
            if line.startswith('guid:'):
                g = line.split()[1]
                if g in guids:
                    dup.append((guids[g], rel(m)))
                guids[g] = rel(m)
                break
    package_extras()
    print('assets without meta:', missing)
    print('duplicate guids:', dup)
    print('assembled', OUT)



def package_extras():
    """Docs at the project root, labelled previews, and the generator sources (outside Assets, not imported by Unity)."""
    for f in ('README.md', 'CREDITS.md', 'CHANGELOG.md'):
        shutil.copy2(W + '/docs/' + f, OUT + '/' + f)
    for d, dst in ((W + '/out/compare', OUT + '/Docs/Previews/SoSanh'), (W + '/out/previews_labeled', OUT + '/Docs/Previews/Blender')):
        if os.path.isdir(d):
            shutil.copytree(d, dst, dirs_exist_ok=True)
    for f in ('icons_sheet.jpg',):
        if os.path.exists(W + '/icons_out/' + f):
            os.makedirs(OUT + '/Docs/Previews', exist_ok=True)
            shutil.copy2(W + '/icons_out/' + f, OUT + '/Docs/Previews/' + f)
    if os.path.exists(W + '/docs/SO_SANH_ANH_MAU.md'):
        shutil.copy2(W + '/docs/SO_SANH_ANH_MAU.md', OUT + '/Docs/SO_SANH_ANH_MAU.md')
    SA = OUT + '/SourceArt'
    ign = shutil.ignore_patterns('__pycache__', '*.pyc', 'bin', 'obj', 'cache', 'stubs', '*.blend1', 'check', '*.blend')
    for d in ('blender', 'tex_src', 'audio_src', 'ui_src', 'scripts', 'tests', 'compilecheck'):
        shutil.copytree(W + '/' + d, SA + '/' + d, ignore=ign, dirs_exist_ok=True)
    shutil.copy2(W + '/CONTRACT.md', SA + '/CONTRACT.md')
    shutil.copy2(W + '/docs/SourceArt_README.md', SA + '/README.md')
    shutil.copy2(W + '/docs/compilecheck_README.md', SA + '/compilecheck/README.md')
    os.makedirs(SA + '/build', exist_ok=True)
    for f in ('layout.json', 'WorldManifest.json', 'stats.json'):
        shutil.copy2(W + '/build/' + f, SA + '/build/' + f)
    for src, dst in ((W + '/audio_out/AUDIO_CREDITS.md', SA + '/audio_src/AUDIO_CREDITS.md'), (W + '/audio_out/manifest.json', SA + '/audio_src/audio_manifest.json'),
                     (W + '/tex/TEXTURES.md', SA + '/tex_src/TEXTURES.md'), (W + '/ui_out/manifest.json', SA + '/ui_src/ui_manifest.json'),
                     (W + '/ui_out/fonts/FONTS.md', SA + '/ui_src/FONTS.md')):
        if os.path.exists(src):
            shutil.copy2(src, dst)
    for j in glob.glob(W + '/tex/*.json'):
        shutil.copy2(j, SA + '/tex_src/' + os.path.basename(j))
    # tests: compile the project's own Core scripts and read layout.json relative to SourceArt
    cs = SA + '/tests/AsterTests/AsterTests.csproj'
    t = open(cs, encoding='utf-8').read().replace('../../unity/Scripts/Core/*.cs', '../../../Assets/Scripts/Core/*.cs')
    write(cs, t)
    tf = SA + '/tests/AsterTests/Tests.cs'
    t = open(tf, encoding='utf-8').read().replace('"/home/claude/work/build/layout.json"', '"../../build/layout.json"')
    write(tf, t)

if __name__ == '__main__':
    main()
