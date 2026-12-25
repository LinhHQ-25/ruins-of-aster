#!/usr/bin/env python3
"""Ruins of Aster - UI fonts.

Fetches Be Vietnam Pro (Regular/Medium/SemiBold/Bold) and Lora (SemiBold/Bold) as static TTFs
from the npm packages @expo-google-fonts/be-vietnam-pro and @expo-google-fonts/lora, verifies
Vietnamese coverage with fontTools, and writes:

  ui_out/fonts/*.ttf, ui_out/fonts/OFL.txt, ui_out/fonts/FONTS.md, ui_out/check/font_specimen.png

Usage:
  python3 build_fonts.py [--pkgdir DIR_WITH_EXTRACTED_PACKAGES] [--out ui_out]

Without --pkgdir it runs `npm pack` into a temporary directory and extracts the tarballs there.
Nothing runs at import time.
"""
import argparse
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import unicodedata

PACKAGES = {
    "be-vietnam-pro": "@expo-google-fonts/be-vietnam-pro",
    "lora": "@expo-google-fonts/lora",
}

# (package key, file inside package, output name)
FONTS = [
    ("be-vietnam-pro", "400Regular/BeVietnamPro_400Regular.ttf", "BeVietnamPro-Regular.ttf"),
    ("be-vietnam-pro", "500Medium/BeVietnamPro_500Medium.ttf", "BeVietnamPro-Medium.ttf"),
    ("be-vietnam-pro", "600SemiBold/BeVietnamPro_600SemiBold.ttf", "BeVietnamPro-SemiBold.ttf"),
    ("be-vietnam-pro", "700Bold/BeVietnamPro_700Bold.ttf", "BeVietnamPro-Bold.ttf"),
    ("lora", "600SemiBold/Lora_600SemiBold.ttf", "Lora-SemiBold.ttf"),
    ("lora", "700Bold/Lora_700Bold.ttf", "Lora-Bold.ttf"),
]

TEST_STRING = ("Bí mật khu di tích — Cổng ngoài, Điện thờ, Nhật ký, Túi đồ, Ghi chép, "
               "ỗ ữ ặ ẫ ợ ự Đ đ")


def vietnamese_alphabet():
    """Every precomposed Vietnamese letter (both cases) + combining tone marks."""
    bases = "aăâeêioôơuưy"
    tones = ["", "̀", "́", "̃", "̉", "̣"]  # huyen sac nga hoi nang
    chars = set("đĐ")
    for b in bases:
        for t in tones:
            for c in (b, b.upper()):
                chars.add(unicodedata.normalize("NFC", c + t))
    chars |= set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
    chars |= set(".,:;!?'\"()-–—/…%+×·“”‘’")
    return sorted(chars)


# Informational only (not required): symbols the UI copy might use.
EXTRAS = "→←•°"


COMBINING = ["̀", "́", "̃", "̉", "̣", "̂", "̆", "̛"]


def npm_fetch(workdir):
    paths = {}
    for key, pkg in PACKAGES.items():
        out = subprocess.run(["npm", "pack", pkg, "--json"], cwd=workdir, check=True,
                             capture_output=True, text=True).stdout
        info = json.loads(out)[0]
        tgz = os.path.join(workdir, info["filename"])
        dest = os.path.join(workdir, key)
        os.makedirs(dest, exist_ok=True)
        with tarfile.open(tgz) as tf:
            tf.extractall(dest, filter="data")
        paths[key] = os.path.join(dest, "package")
    return paths


def check_coverage(path):
    from fontTools.ttLib import TTFont
    font = TTFont(path)
    cmap = font.getBestCmap()
    test = unicodedata.normalize("NFC", TEST_STRING)
    missing_test = sorted({c for c in test if c != " " and ord(c) not in cmap})
    missing_alpha = [c for c in vietnamese_alphabet() if ord(c) not in cmap]
    missing_comb = [c for c in COMBINING if ord(c) not in cmap]
    return {
        "test_string_missing": missing_test,
        "alphabet_checked": len(vietnamese_alphabet()),
        "alphabet_missing": missing_alpha,
        "combining_missing": ["U+%04X" % ord(c) for c in missing_comb],
        "glyphs": len(font.getGlyphOrder()),
        "extras_missing": [c for c in EXTRAS if ord(c) not in cmap],
    }


def name_info(path):
    from fontTools.ttLib import TTFont
    n = TTFont(path)["name"]
    get = lambda i: n.getDebugName(i) or ""
    fam = get(16) or get(1)
    sub = get(17) or get(2)
    return {"copyright": get(0), "family": fam, "style": sub, "version": get(5), "ps": get(6)}


def ofl_body(license_file):
    txt = open(license_file, encoding="utf-8").read()
    i = txt.find("-----------------------------------------------------------\nSIL OPEN FONT LICENSE")
    if i < 0:
        i = txt.find("SIL OPEN FONT LICENSE Version 1.1")
    assert i >= 0, "OFL text not found in " + license_file
    return txt[i:].rstrip() + "\n"


def render_specimen(fonts_dir, out_png, results):
    from PIL import Image, ImageDraw, ImageFont
    W = 1800
    rows = [r for r in results]
    H = 120 + len(rows) * 150 + 40
    img = Image.new("RGB", (W, H), (11, 36, 41))
    d = ImageDraw.Draw(img)
    title_f = ImageFont.truetype(os.path.join(fonts_dir, "Lora-Bold.ttf"), 44)
    small_f = ImageFont.truetype(os.path.join(fonts_dir, "BeVietnamPro-Medium.ttf"), 20)
    d.text((48, 30), "Ruins of Aster · Bí mật khu di tích — UI fonts", font=title_f, fill=(227, 184, 102))
    d.line([(48, 100), (W - 48, 100)], fill=(201, 161, 90), width=2)
    y = 120
    for r in rows:
        f_path = os.path.join(fonts_dir, r["file"])
        lbl = "%s %s  (%s)  —  coverage: %s" % (
            r["family"], r["style"], r["file"],
            "OK (test string + %d Vietnamese code points)" % r["coverage"]["alphabet_checked"]
            if not (r["coverage"]["test_string_missing"] or r["coverage"]["alphabet_missing"])
            else "MISSING " + "".join(r["coverage"]["test_string_missing"] + r["coverage"]["alphabet_missing"]))
        d.text((48, y + 6), lbl, font=small_f, fill=(157, 179, 173))
        big = ImageFont.truetype(f_path, 40)
        d.text((48, y + 38), TEST_STRING, font=big, fill=(241, 227, 198))
        sm = ImageFont.truetype(f_path, 22)
        d.text((48, y + 96), "AĂÂBCDĐEÊGHIKLMNOÔƠPQRSTUƯVXY  aăâbcdđeêghiklmnoôơpqrstuưvxy  0123456789  "
               "Nhiệm vụ · Khảo sát khu trại.", font=sm, fill=(241, 227, 198))
        y += 150
    img.save(out_png)


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkgdir", help="dir containing be-vietnam-pro/package and lora/package")
    ap.add_argument("--out", default=os.path.join(here, "..", "ui_out"))
    a = ap.parse_args(argv)
    out = os.path.abspath(a.out)
    fonts_dir = os.path.join(out, "fonts")
    check_dir = os.path.join(out, "check")
    os.makedirs(fonts_dir, exist_ok=True)
    os.makedirs(check_dir, exist_ok=True)

    tmp = None
    if a.pkgdir:
        pk = {k: os.path.join(a.pkgdir, k, "package") for k in PACKAGES}
    else:
        tmp = tempfile.mkdtemp(prefix="aster_fonts_")
        pk = npm_fetch(tmp)

    versions = {}
    for k, p in pk.items():
        with open(os.path.join(p, "package.json"), encoding="utf-8") as fh:
            versions[k] = json.load(fh)["version"]

    results = []
    for key, rel, name in FONTS:
        src = os.path.join(pk[key], rel)
        dst = os.path.join(fonts_dir, name)
        shutil.copyfile(src, dst)
        info = name_info(dst)
        cov = check_coverage(dst)
        results.append(dict(file=name, package=PACKAGES[key], pkg_version=versions[key],
                            coverage=cov, **info))

    # OFL.txt — copyright lines from each font's name table, then the OFL 1.1 text
    seen = []
    for r in results:
        if r["copyright"] not in seen:
            seen.append(r["copyright"])
    body = ofl_body(os.path.join(pk["be-vietnam-pro"], "LICENSE_FONT"))
    with open(os.path.join(fonts_dir, "OFL.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(seen) + "\n\n")
        fh.write("This Font Software is licensed under the SIL Open Font License, Version 1.1.\n"
                 "This license is copied below, and is also available with a FAQ at:\n"
                 "https://openfontlicense.org\n\n")
        fh.write(body)

    # FONTS.md
    lines = ["# UI fonts — Ruins of Aster / Bí mật khu di tích", "",
             "All fonts are licensed under the SIL Open Font License 1.1 (see `OFL.txt`).", "",
             "| File | Family | Style | Font version | Source npm package | Package version |",
             "|---|---|---|---|---|---|"]
    for r in results:
        lines.append("| `%s` | %s | %s | %s | `%s` | %s |" % (
            r["file"], r["family"], r["style"], r["version"], r["package"], r["pkg_version"]))
    lines += ["", "Usage: Be Vietnam Pro for all UI body / labels / buttons; Lora SemiBold/Bold for "
              "display titles (pause header, results card title, journal headings).", "",
              "## Vietnamese coverage check (fontTools cmap)", "",
              "Test string: `%s`" % TEST_STRING, "",
              "Also checked: every precomposed Vietnamese letter in both cases (12 vowels × 6 tones, "
              "Đ/đ) + ASCII letters/digits/punctuation (%d code points) and the combining marks "
              "U+0300 U+0301 U+0303 U+0309 U+0323 U+0302 U+0306 U+031B." %
              results[0]["coverage"]["alphabet_checked"], "",
              "| File | Glyphs | Test string | Alphabet | Combining marks |", "|---|---|---|---|---|"]
    for r in results:
        c = r["coverage"]
        lines.append("| `%s` | %d | %s | %s | %s |" % (
            r["file"], c["glyphs"],
            "OK" if not c["test_string_missing"] else "missing " + "".join(c["test_string_missing"]),
            "OK" if not c["alphabet_missing"] else "missing " + "".join(c["alphabet_missing"]),
            "OK" if not c["combining_missing"] else "missing " + " ".join(c["combining_missing"])))
    miss = sorted({ch for r in results for ch in r["coverage"]["extras_missing"]})
    if miss:
        lines += ["", "**Note:** not covered by every font (informational): %s. In particular `→` "
                  "(U+2192) is absent from both families, so do not type it in uGUI Text — use the "
                  "`icons/arrow_right.png` / `icons/next.png` icon between symbols instead (e.g. "
                  "Lá → Nước → Mặt trời)." % " ".join("`%s` U+%04X" % (ch, ord(ch)) for ch in miss)]
    lines += ["", "Unity: import the .ttf files as Font assets (Character: Dynamic). For legacy uGUI Text "
              "set the fallback list to Be Vietnam Pro Regular.", ""]
    with open(os.path.join(fonts_dir, "FONTS.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))

    render_specimen(fonts_dir, os.path.join(check_dir, "font_specimen.png"), results)

    if tmp:
        shutil.rmtree(tmp, ignore_errors=True)

    ok = True
    for r in results:
        c = r["coverage"]
        good = not (c["test_string_missing"] or c["alphabet_missing"] or c["combining_missing"])
        ok &= good
        print("%-28s %-16s %-10s glyphs=%4d  %s" % (r["file"], r["family"], r["style"], c["glyphs"],
                                                    "OK" if good else "MISSING %r" % c))
    print("ALL OK" if ok else "COVERAGE PROBLEMS")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
