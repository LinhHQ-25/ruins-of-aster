# Công cụ rà soát thế giới (chạy trên `world.blend` sau khi dựng)

Cần `bpy` (Blender 5.x dạng module Python). Chạy `check_reach.py` trước: nó ghi `reach_seen.npy` (các ô đứng được) cạnh file blend, hai công cụ đầu dùng file này.

| Lệnh | Tìm gì |
|---|---|
| `python3 ../check_reach.py world.blend` | Vật tương tác không với tới, hố rơi |
| `python3 audit_holes.py world.blend out.json 1.0` | Từ mọi chỗ đứng, bắn tia như camera: **mặt sau** của vật liệu một mặt (Unity không vẽ → nhìn xuyên) và **lỗ trống** nhìn ra trời qua nền |
| `python3 audit_winding.py world.blend` | Khối kín bị lật mặt vào trong |
| `python3 audit_overlap.py world.blend` | Vật tương tác / vật trang trí nằm lọt trong tường, đất, vật khác (`VEG=1` để kiểm thân cây) |
| `python3 audit_panels.py world.blend` | Bảng chữ: mặt chữ bị chắn, quay vào tường, không có chỗ đứng đọc, chữ không thẳng đứng |
| `python3 audit_movers.py world.blend WorldManifest.json` | Bộ phận chuyển động (cửa, nắp, cần gạt, tấm phai, trống xoay…) **trong suốt hành trình**: tư thế 0/33/66/100 % (bản lề), các nấc trượt / bước xoay; báo khi đâm vào tường, sàn, vật khác |
| `python3 audit_coplanar.py world.blend [m2]` | **Chớp nháy (z-fighting)**: hai mặt cùng mặt phẳng, cùng hướng, chồng lên nhau và nhìn thấy được (hai lớp sàn, hai bức tường xây trùng góc…). `ONLY=ENV_Sanct,...` để giới hạn, `ISL=1` in vị trí/kích thước từng khối để biết là khối nào |
| `python3 audit_ghostcol.py world.blend [tỉ lệ]` | **Tường vô hình**: collider hộp gần như trống (hộp bao quanh dây xích chéo, vật đã dời đi…). Bỏ qua ranh giới và bụi cây; collider thân cây (cây là VEG) luôn hiện "trống", bỏ qua |
| `python3 shot.py world.blend outdir ten:x,y,z:tx,ty,tz[:lens]` | Ảnh dựng nhanh một góc nhìn. `BACKFACE=1` tô mặt sau màu hồng (= chỗ Unity sẽ thủng), `HIDE=A_SideGate,...` ẩn vật |

Lưu ý khi đọc kết quả: mắt đứng trong cửa đang đóng (cửa được coi là mở khi tính chỗ đứng) cho ra "mặt sau" giả; vải hai mặt (mặt trùng nhau) trong ảnh Cycles có thể ánh hồng nhưng Unity hiển thị đúng.
