# SourceArt — mã nguồn tạo toàn bộ tài nguyên

Thư mục này nằm **ngoài `Assets/`** nên Unity không import nó. Nó chứa các script đã tạo ra mọi model, texture, âm thanh, icon, bản đồ và UI trong game, cộng với bộ kiểm thử.

```
blender/world/     dựng khu di tích → World.fbx, WorldManifest.json, layout.json, SurfaceMap.png
  layout.py          mặt bằng, cao độ, vị trí vật phẩm, lời giải (nguồn duy nhất cho tọa độ)
  kit.py             khối đá, tường xếp lớp, cột, bậc, mái, gờ…
  zones.py           trại / cổng / sân / đền ánh sáng / điện thờ / xưởng / thủy công + collider
  mechs.py           cơ cấu chương I: vòng ký hiệu, cần gạt, gương, kênh xoay, cửa phai, van, guồng, bánh răng, vật phẩm
  exp_zones.py       kiến trúc bản mở rộng: hầm bể chứa (4 buồng, hành lang ngập, trại cuối, phòng bia, buồng sập),
                     hốc sau thác, giếng xoắn, đài thiên văn, vườn tây
  exp_mechs.py       cơ cấu, vật nhặt, bảng chữ khắc và mốc G_* của bản mở rộng; rừng cổ thụ, 8 điện thờ thử thách,
                     bộ bàn khảo cổ ảo trong lều
  objspec.py         chuyển danh sách Part thành object Blender có pivot, mốc và con
  water.py           mặt nước (vertex color R = vị trí dọc dòng chảy)
  dress.py           địa hình, lớp phủ đất, đạo cụ, cây, bụi, dây leo, vách đá
  props2.py          đèn lồng, lều, mái bạt, thùng, chậu gốm, kệ, bàn thợ…
  build_world.py     chạy tất cả + nướng AO (Cycles) + xuất FBX
  render_map.py      các lớp nhìn từ trên xuống cho bản đồ nhật ký → build/map/
  render_icons.py    icon túi đồ, render từ chính mesh trong game
  render_story.py    tranh minh họa trang truyện mở đầu (Cycles, KHÔNG phải ảnh Unity)
  preview.py  plan.py  ảnh xem trước / mặt bằng (KHÔNG phải ảnh Unity)
  matlib.py          vật liệu Blender mô phỏng gần đúng shader Unity (chỉ để xem trước)
blender/veg/       cây (3 LOD), bụi, dương xỉ, cỏ, hoa, lau, súng, dây leo, vách đá + texture lá
blender/props/     bàn, ghế, thùng gỗ (bộ công cụ Part dùng chung: propgeo.py)
tex_src/           texture thủ tục; xem TEXTURES.md
  gen_glyphs.py      atlas 24 chữ Aster + chữ số + hình vẽ, constellations.json
  gen_aging.py       T_Weather_A (vệt mưa, rêu, nứt, bẩn) và vữa vôi
  gen_nightsky.py    trời đêm và tám chòm sao
  gen_maipaint.py    hình vẽ phát quang của Mai
  gen_map.py         bản đồ vẽ tay trong nhật ký (cần build/map từ render_map.py)
audio_src/         âm thanh tổng hợp thủ tục (141 file); gen_expansion.py cho phần mở rộng; check_audio.py để kiểm tra
ui_src/            sprite 9-slice, icon (icons.py, icons_exp.py), kiểm tra phông
scripts/           assemble.py (dựng thư mục Unity), validate_fbx.py, check_fbx_transforms.py, check_reach.py
tests/AsterTests/  dotnet run -c Release → kiểm thử logic (dùng trực tiếp Assets/Scripts/Core/*.cs)
compilecheck/      kiểm tra biên dịch C# ngoại tuyến cho Unity 6000.3 (Roslyn + stub)
CONTRACT.md        quy ước chung: bảng màu, ký hiệu, vật liệu, vertex color, tên node
```

## Chạy lại

Các script dùng thư mục gốc `/home/claude/work`, với cấu trúc như trên cộng các thư mục kết quả `tex/`, `audio_out/`, `ui_out/`, `build/`, `icons_out/`.

- Trên Linux/macOS: tạo liên kết `ln -s /đường/dẫn/SourceArt /home/claude/work`.
- Hoặc sửa hằng số đường dẫn ở đầu mỗi script.

Thứ tự chạy:

```
python3 tex_src/build_all.py                 # texture; bước bản đồ cần build/map (chạy lại gen_map.py sau render_map)
python3 blender/veg/gen_textures.py          # texture lá/cỏ/vỏ cây
python3 ui_src/build_all.py
python3 audio_src/build_all.py               # cần ffmpeg + libvorbis
python3 audio_src/check_audio.py
python3 blender/world/build_world.py -- --save-blend
python3 blender/world/render_map.py
python3 tex_src/gen_map.py
python3 blender/world/render_icons.py
python3 blender/world/render_story.py        # không bắt buộc
python3 scripts/assemble.py                  # cần bản project gốc làm mẫu .meta/scene
python3 scripts/validate_fbx.py              # tên node, trục, collider, LOD
python3 scripts/check_fbx_transforms.py      # transform trong FBX = scene Blender
python3 scripts/check_reach.py               # đi lại + tầm với của mọi vật tương tác
cd tests/AsterTests && dotnet run -c Release
```

Cần: Python 3.11+ với `bpy==5.1.*` (pip), numpy, scipy, Pillow, fonttools, opencv-python, ffmpeg có libvorbis, và .NET 8 SDK cho phần test.

## Sửa nhanh

- **Dời một vật phẩm hay cơ cấu:** sửa `layout.py` (hoặc `exp_mechs.py` cho phần mở rộng), build lại, rồi chạy `assemble.py`.
  - Unity chỉ cần import lại `World.fbx`. Tên node giữ nguyên nên code không đổi.
  - Nếu đổi vị trí gương, khe mái, trống mặt trời hay bể ngôi sao, chạy test: test kiểm tra lời giải gương và bảng nghi lễ vẫn khớp hình học.
  - Chạy `render_map.py` + `gen_map.py` để bản đồ nhật ký khớp lại.
- **Đổi màu hoặc mức cũ của vật liệu:** chỉnh `Assets/Materials/M_*.mat` trong Inspector (`_Weather`, `_Age`, `_Verdigris`, `_Stains`…). `assemble.py` sẽ ghi đè nếu chạy lại, nên chép giá trị mới vào `build_materials()`.
