"""render_story2.py — illustrations for the story pages added in bản 7 (UI/Story/Story4..8.jpg): the sacred pool on the
night chapter I ends, the observatory under the moon, the survey team's last camp under the court, the sanctuary at first
light, and the forest in the morning of the true ending.

Same pipeline as render_story.py (Cycles renders of build/world.blend through preview.py, then the painterly grade), with
the night / dawn lighting options of preview.py: SUNCOL, SUNDIR, SKYTINT, LAMPX and LAMPZMAX.

  python3 render_story2.py            # all five
  python3 render_story2.py 6 7        # only some pages
"""
import os, subprocess, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from render_story import grade, OUT, PREV           # noqa: E402

NIGHT = dict(SUN='0.15', SUNCOL='0.55,0.65,1.0', SKY='0.06', SKYTINT='0.25,0.35,0.7', LAMPX='1.4',
             FOG='0.006', FOGC='0.05,0.07,0.12')
UNDER = dict(SUN='0.0', SKY='0.0', LAMPX='1.0', LAMPZMAX='0', VIEW='AgX')
DAWN = dict(SUN='2.6', SUNCOL='1.0,0.72,0.48', SUNDIR='-0.93,0.1,-0.35', SKY='0.6', SKYTINT='1.0,0.8,0.7', VIEW='AgX')
MORNING = dict(SUN='3.2', SUNCOL='1.0,0.88,0.7', SKY='0.9', FOG='0.0075')
# page -> (view, state, lighting, crop box in 0..1 of the frame or None)
PAGES = {
    4: ('pool', 'wet', NIGHT, None),
    5: ('x_obs', 'wet', NIGHT, None),
    6: ('x_camp', 'dry', UNDER, (0.0, 0.14, 0.72, 0.86)),     # the lantern-lit doorway on the right burns out: keep the camp
    7: ('sanct', 'wet', DAWN, None),
    8: ('x_forest0', 'wet', MORNING, None),
}
LIFT = {8}          # the canopy keeps the trail dark even at noon: lift it into a misty green morning


def lift(path):
    im = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255
    im = np.clip(im * 1.9, 0, 1) ** 0.72
    h = im.shape[0]
    y = np.linspace(1, 0, h)[:, None, None]
    haze = np.array([1.0, 0.9, 0.7], np.float32) * 0.10 * y ** 1.5
    im = np.clip(im * np.array([1.06, 1.02, 0.9], np.float32) + haze, 0, 1)
    Image.fromarray((im * 255 + 0.5).astype(np.uint8)).save(path)


def main():
    pick = [int(a) for a in sys.argv[1:]] or sorted(PAGES)
    os.makedirs(OUT, exist_ok=True)
    for k in pick:
        view, state, light, crop = PAGES[k]
        w, h = (1780, 1000) if crop else (1280, 720)
        env = dict(os.environ, W=str(w), H=str(h), SAMPLES=os.environ.get('SAMPLES', '40'), **light)
        subprocess.run([sys.executable, os.path.join(HERE, 'preview.py'), '--', state, view], check=True, env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        src = f'{PREV}/{view}_{state}{"_fog" if "FOG" in light else ""}.png'
        if crop:
            im = Image.open(src)
            W, H = im.size
            im.crop((int(crop[0] * W), int(crop[1] * H), int(crop[2] * W), int(crop[3] * H))).resize((1280, 720), Image.LANCZOS).save(src)
        if k in LIFT:
            lift(src)
        grade(src, f'{OUT}/Story{k}.jpg', 70 + k, memory=False)
        print('story page', k, '->', f'{OUT}/Story{k}.jpg', flush=True)


if __name__ == '__main__':
    main()
