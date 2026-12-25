# UI fonts — Ruins of Aster / Bí mật khu di tích

All fonts are licensed under the SIL Open Font License 1.1 (see `OFL.txt`).

| File | Family | Style | Font version | Source npm package | Package version |
|---|---|---|---|---|---|
| `BeVietnamPro-Regular.ttf` | Be Vietnam Pro | Regular | Version 1.002; ttfautohint (v1.8.3) | `@expo-google-fonts/be-vietnam-pro` | 0.4.1 |
| `BeVietnamPro-Medium.ttf` | Be Vietnam Pro | Medium | Version 1.002; ttfautohint (v1.8.3) | `@expo-google-fonts/be-vietnam-pro` | 0.4.1 |
| `BeVietnamPro-SemiBold.ttf` | Be Vietnam Pro | SemiBold | Version 1.002; ttfautohint (v1.8.3) | `@expo-google-fonts/be-vietnam-pro` | 0.4.1 |
| `BeVietnamPro-Bold.ttf` | Be Vietnam Pro | Bold | Version 1.002; ttfautohint (v1.8.3) | `@expo-google-fonts/be-vietnam-pro` | 0.4.1 |
| `Lora-SemiBold.ttf` | Lora | SemiBold | Version 3.008 | `@expo-google-fonts/lora` | 0.4.2 |
| `Lora-Bold.ttf` | Lora | Bold | Version 3.008 | `@expo-google-fonts/lora` | 0.4.2 |

Usage: Be Vietnam Pro for all UI body / labels / buttons; Lora SemiBold/Bold for display titles (pause header, results card title, journal headings).

## Vietnamese coverage check (fontTools cmap)

Test string: `Bí mật khu di tích — Cổng ngoài, Điện thờ, Nhật ký, Túi đồ, Ghi chép, ỗ ữ ặ ẫ ợ ự Đ đ`

Also checked: every precomposed Vietnamese letter in both cases (12 vowels × 6 tones, Đ/đ) + ASCII letters/digits/punctuation (219 code points) and the combining marks U+0300 U+0301 U+0303 U+0309 U+0323 U+0302 U+0306 U+031B.

| File | Glyphs | Test string | Alphabet | Combining marks |
|---|---|---|---|---|
| `BeVietnamPro-Regular.ttf` | 524 | OK | OK | OK |
| `BeVietnamPro-Medium.ttf` | 524 | OK | OK | OK |
| `BeVietnamPro-SemiBold.ttf` | 524 | OK | OK | OK |
| `BeVietnamPro-Bold.ttf` | 524 | OK | OK | OK |
| `Lora-SemiBold.ttf` | 889 | OK | OK | OK |
| `Lora-Bold.ttf` | 889 | OK | OK | OK |

**Note:** not covered by every font (informational): `←` U+2190 `→` U+2192. In particular `→` (U+2192) is absent from both families, so do not type it in uGUI Text — use the `icons/arrow_right.png` / `icons/next.png` icon between symbols instead (e.g. Lá → Nước → Mặt trời).

Unity: import the .ttf files as Font assets (Character: Dynamic). For legacy uGUI Text set the fallback list to Be Vietnam Pro Regular.
