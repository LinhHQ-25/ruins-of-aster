"""Preview helper: composite cutout textures over a checker for inspection."""
import sys
import numpy as np
from PIL import Image


def over_checker(path, out, scale=0.5, bg=(205, 200, 185)):
    im = Image.open(path).convert('RGBA')
    if scale != 1:
        im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32) / 255
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    chk = (((yy // 16) + (xx // 16)) % 2)[..., None] * 0.08 + 0.92
    b = np.array(bg, np.float32)[None, None] / 255 * chk
    c = a[..., :3] * a[..., 3:4] + b * (1 - a[..., 3:4])
    Image.fromarray((c * 255).astype(np.uint8)).save(out)


if __name__ == '__main__':
    over_checker(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 0.5)
