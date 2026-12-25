"""make_compare.py — side-by-side sheets: concept frame (left) vs Blender Cycles render of the built world (right).
Every output image carries a burned-in label saying it is a Blender render, not a Unity screenshot."""
import os
from PIL import Image, ImageDraw, ImageFont

W = '/home/claude/work'
OUT = W + '/out/compare'
os.makedirs(OUT, exist_ok=True)
REF = '/home/claude/src/02_ANH_MAU/'
PRE = W + '/out/preview/'
FONT = ImageFont.truetype(W + '/ui_out/fonts/BeVietnamPro-SemiBold.ttf', 22)
FONT_S = ImageFont.truetype(W + '/ui_out/fonts/BeVietnamPro-Regular.ttf', 18)
# frame boxes inside the 1536x1024 concept sheets (left, top, right, bottom)
TL, TR, BL, BR = (6, 70, 762, 430), (774, 70, 1530, 430), (6, 535, 762, 895), (774, 535, 1530, 895)
PAIRS = [
    ('01_menu', 'IMG_0773.jpeg', TL, 'menu_dry', 'Màn hình chính: trại khảo sát, cổng đền phía xa'),
    ('02_camp', 'IMG_0773.jpeg', BL, 'camp_dry', 'Trại khảo sát'),
    ('03_gate', 'IMG_0778.jpeg', TR, 'refgate_dry', 'Cổng ba ký hiệu (dấu cổ ban đầu) và cần gạt'),
    ('04_court', 'IMG_0774.jpeg', TL, 'court_dry', 'Sân di tích, hồ cạn, điện thờ'),
    ('05_hall', 'IMG_0774.jpeg', BL, 'hall_dry', 'Đền ánh sáng: khe mái, gương (tia dò theo gương chỉ có trong Unity)'),
    ('06_sidegate', 'IMG_0774.jpeg', BR, 'side_dry', 'Cổng phụ sang khu thủy công'),
    ('07_waterworks', 'IMG_0781.jpeg', TL, 'terrace_wet', 'Khu thủy công: bể nguồn, thác, ba đoạn kênh xoay'),
    ('08_wheel', 'IMG_0781.jpeg', BR, 'wheel_wet', 'Guồng nước và trục vào xưởng'),
    ('09_workshop', 'IMG_0782.jpeg', TL, 'workshop_wet', 'Xưởng cơ khí, bảng bánh răng'),
    ('10_diorama', 'IMG_0783.jpeg', TL, 'diorama_wet', 'Điện thờ và sa bàn'),
    ('11_pool', 'IMG_0783.jpeg', BL, 'pool_wet', 'Hồ sau khi hồi phục'),
]


def fit(im, w, h):
    r = min(w / im.width, h / im.height)
    return im.resize((int(im.width * r), int(im.height * r)), Image.LANCZOS)


made = []
for name, ref, box, pre, caption in PAIRS:
    src = PRE + pre + '_fog.png' if os.path.exists(PRE + pre + '_fog.png') else PRE + pre + '.png'
    if not os.path.exists(src):
        print('missing preview', pre)
        continue
    a = Image.open(REF + ref).convert('RGB').crop(box)
    b = Image.open(src).convert('RGB')
    h = 405
    a = fit(a, 720, h)
    b = fit(b, 720, h)
    sheet = Image.new('RGB', (1460, h + 86), (11, 36, 41))
    sheet.paste(a, (10, 46))
    sheet.paste(b, (730, 46))
    d = ImageDraw.Draw(sheet)
    d.text((14, 12), 'Ảnh mẫu (concept, ' + ref + ')', font=FONT, fill=(227, 184, 102))
    d.text((734, 12), 'Render Blender Cycles của World.fbx — KHÔNG phải ảnh Unity', font=FONT, fill=(241, 227, 198))
    d.text((14, h + 54), caption + '  ·  vật liệu và sương mô phỏng gần đúng Unity; ánh sáng/hậu kỳ trong Unity sẽ khác', font=FONT_S, fill=(157, 179, 173))
    sheet.save(f'{OUT}/{name}.jpg', quality=90)
    made.append(name)
# plain labelled copies of every preview
os.makedirs(W + '/out/previews_labeled', exist_ok=True)
for f in sorted(os.listdir(PRE)):
    if not f.endswith('.png') or f in ('dl.png', 'mc.png') or f.startswith(('lever', 'dial', 'gears', 'sanct', 'aerial', 'gate_', 'disc')):
        continue
    im = Image.open(PRE + f).convert('RGB')
    d = ImageDraw.Draw(im)
    d.rectangle([0, im.height - 34, im.width, im.height], fill=(11, 36, 41))
    fogged = f.endswith('_fog.png')
    label = 'Render Blender Cycles (xem trước World.fbx' + (', sương mô phỏng fog Unity' if fogged else '') + ') — không phải ảnh chụp Unity'
    d.text((10, im.height - 30), label, font=FONT_S, fill=(241, 227, 198))
    im.save(W + '/out/previews_labeled/' + f.replace('_fog.png', '.png').replace('.png', '.jpg'), quality=88)
print('compare sheets:', made)
