"""render_story.py — illustrations for the story pages shown before a new journey (UI/Story/Story0..3.jpg):
the temple in its days, the gate closed in the mist, the survey camp, sunlight reaching the hall of light.

Blender Cycles renders of the built world (build/world.blend, so run build_world.py --save-blend first) in the drizzle
mood: Unity's rain fog is emulated from the depth pass (preview.py FOG/FOGC), the sun is dimmed, then each frame gets a
light painterly grade (cool shadows, soft bloom, film grain) and is saved as a 1280 x 720 JPEG in ui_out/story/.
These are illustrations, not in-game screenshots.

  python3 render_story.py
"""
import os, subprocess, sys
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = '/home/claude/work/ui_out/story'
PREV = '/home/claude/work/out/preview'
# view, preview state, render settings. Page 0 is the temple in its days (water running, clear sun, a warm "memory"
# grade); the others are today: light drizzle, sun breaking through (Unity's rain fog emulated).
DRIZZLE = dict(FOG='0.0106', FOGC='0.64,0.72,0.71', SUN='3.0', SKY='0.9')
PAGES = [('story0', 'wet', dict(FOG='0.0075', SUN='3.6', SKY='1.0'), True),
         ('story1', 'dry', DRIZZLE, False),
         ('story2', 'dry', DRIZZLE, False),
         ('story3', 'dry', DRIZZLE, False)]


def grade(src, dst, seed, memory=False):
    im = np.asarray(Image.open(src).convert('RGB')).astype(np.float32) / 255.0
    lum = im @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    # gentle desaturation and a cool tint in the shadows, warm hint in the highlights
    im = im * 0.86 + lum[..., None] * 0.14
    shadow = np.clip(1.0 - lum * 1.6, 0, 1)[..., None]
    im = im + shadow * np.array([-0.012, 0.004, 0.018], np.float32) + (1 - shadow) * np.array([0.01, 0.006, -0.008], np.float32)
    if memory:
        # the past: warm, softer, lifted blacks, like an old hand-tinted plate
        lum = im @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        sep = lum[..., None] * np.array([1.08, 0.97, 0.80], np.float32)
        im = im * 0.55 + sep * 0.45
        im = 0.06 + im * 0.92
    # soft bloom from the bright haze
    hi = Image.fromarray((np.clip((im - 0.62) * 2.2, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(14))
    im = im + np.asarray(hi).astype(np.float32) / 255.0 * (0.24 if memory else 0.16)
    rng = np.random.default_rng(seed)
    im = im + (rng.standard_normal(im.shape[:2]).astype(np.float32) * 0.012)[..., None]
    Image.fromarray((np.clip(im, 0, 1) * 255 + 0.5).astype(np.uint8)).save(dst, quality=88, optimize=True, progressive=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    base = dict(os.environ, W='1280', H='720', SAMPLES=os.environ.get('SAMPLES', '56'))
    for v, state, extra, _ in PAGES:
        env = dict(base, **extra)
        subprocess.run([sys.executable, os.path.join(HERE, 'preview.py'), '--', state, v], check=True, env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for i, (v, state, _, memory) in enumerate(PAGES):
        grade(f'{PREV}/{v}_{state}_fog.png', f'{OUT}/Story{i}.jpg', 70 + i, memory)
        print('story page', i, '->', f'{OUT}/Story{i}.jpg')


if __name__ == '__main__':
    main()
