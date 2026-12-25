# Nguồn tài nguyên và giấy phép — Ruins of Aster

| Nhóm | Nguồn | Giấy phép / ghi chú |
|---|---|---|
| Mô hình 3D: kiến trúc, cơ cấu, đạo cụ, cây, cỏ, dây leo, vách đá, địa hình, mặt nước | Tạo bằng script Python/Blender cho dự án này (`SourceArt/blender`) | Thuộc dự án. Không dùng model bên thứ ba. |
| Texture (đá, gỗ, đồng, sắt, vải, dây, gốm, mái, đất, lá, nước, bọt, bầu trời, trời đêm, chạm khắc, chữ Aster, lớp làm cũ, cờ, giấy, hình vẽ của Mai) | Tạo thủ tục bằng numpy/scipy (`SourceArt/tex_src`, `SourceArt/blender/veg`) | Thuộc dự án. Không dùng ảnh chụp hay texture tải về. |
| Âm thanh: 141 file ambience, loop 3D, nhạc, stinger, hiệu ứng, chuông, bước chân | Tổng hợp thủ tục (`SourceArt/audio_src`, xem `AUDIO_CREDITS.md`) | Thuộc dự án. Không dùng sample hay bản ghi bên thứ ba. Giai điệu viết mới. |
| Sprite và icon UI | Vẽ thủ tục (`SourceArt/ui_src`) | Thuộc dự án. |
| Icon túi đồ | Render Blender từ chính mesh vật phẩm trong game (`render_icons.py`) | Thuộc dự án. |
| Bản đồ nhật ký, tranh trang truyện | Render Blender từ chính thế giới trong game (`render_map.py` + `gen_map.py`, `render_story.py`) | Thuộc dự án. |
| Phông **Be Vietnam Pro** (Regular, SemiBold) | Google Fonts, qua npm `@expo-google-fonts/be-vietnam-pro` 0.4.1 | SIL Open Font License 1.1 (`Assets/Resources/Fonts/FONTS_LICENSE_OFL.txt`) |
| Phông **Lora** (SemiBold) | Google Fonts, qua npm `@expo-google-fonts/lora` 0.4.2 | SIL Open Font License 1.1 |
| Package Unity (AR Foundation, ARCore, XR Management, Input System, uGUI) | Unity Package Manager | Giấy phép Unity Companion / Unity package. Không chép mã vào Assets. |

Đã gỡ khỏi project:

- Tài nguyên KayKit và Quaternius của bản cũ (cùng `ThirdParty/Quaternius`).
- `Resources/Nature`, `Resources/Reference`, `Resources/Restoration`.
- Các file `.wav` cũ.
- Thẻ AR in (`DiscCard.png`, `DiscLibrary.asset`, `DiscCard_print.pdf`): AR không còn dùng thẻ.

Không còn tài nguyên nào trong project cần ghi công bên thứ ba ngoài hai phông chữ ở trên.

Công cụ kiểm tra biên dịch (`SourceArt/compilecheck`) chỉ dùng khi phát triển. Gói **không** kèm stub sinh từ UnityCsReference (vì giấy phép *reference-only* của Unity). Script `build-stubs.sh` tự tạo lại stub khi bạn có bản clone UnityCsReference.
