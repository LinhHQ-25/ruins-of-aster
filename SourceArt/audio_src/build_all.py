"""
build_all.py - regenerate every audio asset from scratch, then verify.

    python3 build_all.py

Deterministic: every generator uses fixed random seeds, so the output is
reproducible. Requires numpy, scipy, matplotlib and ffmpeg with libvorbis.
"""
import glob
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from audiolib import OUT_DIR, META_PATH  # noqa: E402

STEPS = ["gen_ambience.py", "gen_spatial.py", "gen_music.py", "gen_sfx.py", "gen_footsteps.py", "gen_expansion.py", "gen_crow.py"]

if __name__ == "__main__":
    t0 = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)
    for f in glob.glob(os.path.join(OUT_DIR, "*.ogg")):
        os.remove(f)
    if os.path.exists(META_PATH):
        os.remove(META_PATH)
    for s in STEPS:
        print(f"== {s}")
        subprocess.run([sys.executable, os.path.join(HERE, s)], check=True, cwd=HERE)
    print("== check_audio.py")
    subprocess.run([sys.executable, os.path.join(HERE, "check_audio.py")], check=True, cwd=HERE)
    print(f"done in {time.time() - t0:.0f} s")
