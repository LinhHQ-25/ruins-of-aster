"""make_card.py — AR reference card (Resources/AR/DiscCard.png) + printable A4 PDF (15 cm card).
Built from the Blender render of the in-game disc (front) and the UI kit icons/fonts. High-contrast, non-repeating
details (corner symbols in different places, text, border notches) give ARCore enough features to track."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps
import random, math
W = '/home/claude/work'
S = 1024
rng = random.Random(7)
card = Image.new('RGBA', (S, S), (236, 222, 190, 255))
# parchment grain
px = card.load()
for y in range(S):
    for x in range(S):
        n = rng.random()
        if n < 0.08:
            r, g, b, a = px[x, y]
            d = rng.randint(-22, 10)
            px[x, y] = (max(0, r + d), max(0, g + d), max(0, b + d), 255)
card = card.filter(ImageFilter.GaussianBlur(0.6))
d = ImageDraw.Draw(card)
teal, gold, ink = (30, 74, 76, 255), (201, 160, 78, 255), (58, 42, 24, 255)
d.rectangle([0, 0, S - 1, S - 1], outline=teal, width=46)
d.rectangle([58, 58, S - 59, S - 59], outline=gold, width=6)
d.rectangle([74, 74, S - 75, S - 75], outline=ink, width=2)
# asymmetric notches along the border
for i in range(23):
    t = rng.uniform(0.08, 0.92)
    side = rng.randint(0, 3)
    L = rng.randint(10, 26)
    if side == 0: x, y = int(t * S), 23; d.rectangle([x - 4, y - L // 2, x + 4, y + L // 2], fill=gold)
    if side == 1: x, y = int(t * S), S - 23; d.rectangle([x - 4, y - L // 2, x + 4, y + L // 2], fill=gold)
    if side == 2: x, y = 23, int(t * S); d.rectangle([x - L // 2, y - 4, x + L // 2, y + 4], fill=gold)
    if side == 3: x, y = S - 23, int(t * S); d.rectangle([x - L // 2, y - 4, x + L // 2, y + 4], fill=gold)
# dark medallion behind the disc for edge contrast
d.ellipse([170, 190, S - 170, S - 150], fill=(42, 64, 60, 255))
d.ellipse([182, 202, S - 182, S - 162], outline=gold, width=5)
disc = Image.open(W + '/icons_out/card/disc_front.png').convert('RGBA').resize((620, 620), Image.LANCZOS)
# boost carving contrast a little
lum = ImageOps.autocontrast(disc.convert('L'), cutoff=1)
rgb = ImageOps.colorize(lum, black=(78, 56, 32), mid=(176, 140, 96), white=(240, 218, 176))
disc = Image.merge('RGBA', (*rgb.split(), disc.split()[3]))
card.alpha_composite(disc, ((S - 620) // 2, 222))
# corner symbols (different symbol in each corner: no rotational symmetry)
for name, pos, size in (('leaf', (96, 96), 96), ('water', (S - 196, 104), 88), ('sun', (100, S - 200), 100), ('mountain', (S - 200, S - 196), 92)):
    ic = Image.open(f'{W}/ui_out/icons/{name}.png').convert('RGBA').resize((size, size), Image.LANCZOS)
    tint = Image.new('RGBA', ic.size, ink)
    tint.putalpha(ic.split()[3])
    card.alpha_composite(tint, pos)
fb = ImageFont.truetype(W + '/ui_out/fonts/Lora-SemiBold.ttf', 52)
fs = ImageFont.truetype(W + '/ui_out/fonts/BeVietnamPro-SemiBold.ttf', 26)
d = ImageDraw.Draw(card)
d.text((S // 2, 150), 'BÍ MẬT KHU DI TÍCH', font=fb, fill=ink, anchor='mm')
d.text((S // 2, S - 130), 'THẺ HIỆN VẬT · ĐĨA ĐÁ CỔ ASTER', font=fs, fill=ink, anchor='mm')
d.text((S // 2, S - 98), 'in rộng 15 cm · đặt trên mặt phẳng đủ sáng', font=ImageFont.truetype(W + '/ui_out/fonts/BeVietnamPro-Regular.ttf', 21), fill=(90, 70, 45, 255), anchor='mm')
card = card.convert('RGB')
card.save(W + '/icons_out/card/DiscCard.png', optimize=True)
# printable A4 at 300 dpi with a 15 cm card and cut marks
dpi = 300
A4 = (int(21.0 / 2.54 * dpi), int(29.7 / 2.54 * dpi))
page = Image.new('RGB', A4, 'white')
cpx = int(15 / 2.54 * dpi)
big = card.resize((cpx, cpx), Image.LANCZOS)
ox, oy = (A4[0] - cpx) // 2, int(3.0 / 2.54 * dpi)
page.paste(big, (ox, oy))
pd = ImageDraw.Draw(page)
for (x, y) in ((ox, oy), (ox + cpx, oy), (ox, oy + cpx), (ox + cpx, oy + cpx)):
    pd.line([x - 60, y, x - 15, y], fill='black', width=3); pd.line([x + 15, y, x + 60, y], fill='black', width=3)
    pd.line([x, y - 60, x, y - 15], fill='black', width=3); pd.line([x, y + 15, x, y + 60], fill='black', width=3)
ft = ImageFont.truetype(W + '/ui_out/fonts/BeVietnamPro-Regular.ttf', 40)
lines = ['Ruins of Aster — thẻ AR cho đĩa đá cổ', 'In ở tỉ lệ 100 % (không "vừa trang"): cạnh thẻ phải đúng 15 cm.',
         'Trong game: Túi đồ › Đĩa đá cổ › Xem bằng AR, rồi hướng camera vào thẻ.',
         'Giấy mờ cho kết quả tốt hơn giấy bóng (ít lóa).']
for i, t in enumerate(lines):
    pd.text((A4[0] // 2, oy + cpx + 160 + i * 64), t, font=ft, fill=(40, 40, 40), anchor='mm')
page.save(W + '/icons_out/card/DiscCard_print.pdf', resolution=dpi)
print('card ok', card.size, A4)
