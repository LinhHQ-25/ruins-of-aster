# Đối chiếu với ảnh mẫu

> **Lưu ý:** bảng và ảnh trong tài liệu này làm từ bản 26/10/2026, **trước bản mở rộng**. Chúng chỉ phản ánh các khu vực của chương I lúc đó. Phần mở rộng (gương thứ ba ở vườn tây, chữ khắc, hầm bể chứa, rừng, đài thiên văn, vẻ cổ cũ) chưa có ảnh xem trước.

**Về hình ảnh:** mọi hình trong `Docs/Previews` là **render Blender Cycles của chính `World.fbx`**, dùng vật liệu xem trước mô phỏng gần đúng shader Unity (rêu, bẩn, biến thiên màu, đá trên dốc, đèn lồng). Đó **không phải ảnh chụp Unity**, vì môi trường làm việc không chạy được Unity.

Từ bản sửa 26/10, các render ngoài trời còn có **sương mô phỏng theo fog của game**: ExponentialSquared, mật độ 0,0095, màu #A8C2BD, tính trên kênh độ sâu. Camera cũng cắt ở 260 m như camera game, để thấy đúng độ nhạt dần của rừng xa.

Trong Unity, các yếu tố sau sẽ khác với các render này:

- ambient trilight và sương;
- shader nước động (gợn, bọt, nước lan);
- tia nắng dò theo gương;
- hạt bụi lơ lửng và hơi nước;
- chất lượng đổ bóng theo cấu hình.

Các render nội thất (đền ánh sáng, xưởng, điện thờ) **tối hơn** những gì Unity hiển thị. Cycles tính ánh sáng gián tiếp vật lý, còn Unity cộng thêm ánh sáng môi trường đều khắp.

Các tấm so sánh đặt khung ảnh mẫu bên trái và render bên phải: `Docs/Previews/SoSanh/*.jpg`.

| Khu vực | Ảnh mẫu (chi tiết cần có) | Đã làm | Khác biệt còn lại |
|---|---|---|---|
| Menu và trại (IMG_0773) | Lều vải, bàn gỗ, đèn lồng, cổng đền phía xa, rừng; UI teal/kem/đồng chừa chỗ cho cảnh | Camera menu nhìn từ trại về cổng; lều chữ A, mái bạt, bàn, đèn lồng có đèn thật, thùng, bếp lửa; sau tường là cây cổ thụ có dây leo; menu bên trái trên nền mờ; mặt trời cao để trại có nắng | Cây và đá quanh trại ít "khối đá lớn" hơn mẫu; tán cây kiểu tròn mịn, ít nhánh lộ hơn |
| Rừng và bầu trời (0773, 0774) | Rừng dày nhiều lớp quanh di tích, cây lớn vượt tường, trời xanh có mây | Cây gần, rừng ngoài dày (326 cây), 9 cây cổ thụ 27–35 m (rễ bạnh, tán dù, dây leo), lớp tán rừng liền 66–150 m nhô thành đồi; trời có ba dãy núi rừng xa nhạt dần và sương thung lũng, chân trời hòa với màu sương của game | Núi trên trời là ảnh vẽ trên skybox, không có thị sai khi di chuyển |
| Nhặt dụng cụ (0773, 0778) | Nhật ký, bản đồ, đèn pin trên bàn; nhãn tương tác cạnh vật | Vật phẩm đặt trên bàn hoặc bệ thật; vật phát sáng nhẹ khi nhắm; nhãn "E/✋ + hành động" cạnh tâm ngắm; icon túi đồ render từ chính mesh | Không có bàn tay người chơi trong khung hình |
| Cổng ba ký hiệu (0778) | Cổng có móng, trụ, khung, cánh gỗ nẹp đồng; 3 ổ đá; cần gạt đồng | Cổng có trụ, lintel, bậc, cánh gỗ nẹp sắt và đồng xoay trên bản lề; ba trống đá 5 mặt (3 dấu cổ: xoắn ốc, mắt, ba chấm + 4 ký hiệu khắc); bảng chọn 4 hình; cần gạt có đế, trục, tay nắm; chốt trượt khi mở | Bảng ổ đá nhỏ và gọn hơn mẫu |
| Đĩa đá và AR (0778, 0779) | Đĩa sa thạch khắc ngôi sao; mặt sau Lá › Nước › Mặt trời; trạng thái tracking | Cùng một mesh cho bệ, trình xem 3D, AR và icon; mặt sau được kiểm tra đọc đúng chiều; thẻ in 15 cm; đủ các trạng thái AR | Chưa thử với camera thật |
| Sân và hồ cạn (0774) | Lát đá ấm, cỏ trong khe, chậu gốm, mái bạt, hồ cạn | Sân lát đá có rêu và bẩn trong khe (shader); cỏ dày hơn ở mép; cụm chậu (có chậu trồng cây); quầy mái bạt và thùng ở góc đông nam; hồ cạn có vũng nước | Mảng lát lớn và sáng hơn mẫu; ít dây leo và tảng đá đổ hơn |
| Đền ánh sáng (0774) | Khe mái, cần gạt, hai gương đồng trên bệ khắc mặt trời, tia vàng tới bia | Khe mái thật trên mái gỗ; cửa trượt; cần gạt trên cột; gương đồng trên bệ, xoay 8 nấc; tia dò theo pháp tuyến gương (chỉ có trong Unity); bia mặt trời phát sáng khi trúng; chốt đồng khóa gương | Render Cycles tối hơn Unity; trong render tĩnh không thấy tia vì tia được vẽ lúc chạy |
| Cổng phụ (0774) | Cổng gỗ có biểu tượng mặt trời mở sang khu nước | Cổng hai cánh có vòng mặt trời; mở bằng cinematic khi bia sáng; bậc lên thềm thủy công | — |
| Thủy công (0781) | Bể nguồn, thác, kệ bảo trì có tay quay, van có mặt bích, ba kênh xoay có trụ đồng, guồng gỗ, nước liên tục | Có đủ các phần: bể và thác; mái che bảo trì có kệ và tay van; bệ van có trục vuông và cửa xả trượt; ba khối kênh xoay có tay quay đồng và chốt khóa; máng tràn tại chỗ nối sai; máng dẫn đổ lên guồng; hố guồng; mương xả | Vách đá nền phẳng và sáng hơn; thác trong render là dải tĩnh (Unity có dòng chảy và bọt) |
| Xưởng (0782) | Bảng bánh răng đá có ổ khắc kích thước, bàn thợ, kệ, đèn lồng, cần gạt, trục truyền | Bánh răng 24/16/12 răng ăn khớp, tâm đúng khoảng cách; bảng có ổ; trục guồng xuyên tường; trục truyền dọc tới thanh khóa điện thờ; bàn thợ, kệ, thùng, dụng cụ; cần gạt khởi động | Xưởng hở mái hiên, ít đồ trang trí hơn mẫu |
| Điện thờ (0783) | Sa bàn, cờ, chậu lửa, van chính nhìn ra kênh | Sa bàn thu nhỏ; cờ teal; chậu lửa ở bậc thềm và năm nguồn sáng ấm trong điện; van chính cạnh ô cửa nhìn ra bể điều tiết; cinematic theo dòng nước về hồ | Không gian trống hơn mẫu |
| Hồ hồi phục và kết quả (0783) | Hồ đầy nước xanh ngọc, lá súng, thác nhỏ, bảng "Hoàn thành khảo sát" (Câu đố 4/4, AR 1/1, Ghi chép n/3) | Nước dâng dần, lá súng nổi lên theo mực nước, vòi đổ, đầm cỏ; bảng kết quả cùng bố cục với mẫu | — |
| UI (0773, 0778, 0784) | Panel teal, viền đồng, chữ kem, nút vàng, joystick, nút tay | Bộ sprite/icon riêng theo đúng bảng màu; phông Be Vietnam Pro / Lora có đủ dấu tiếng Việt; joystick nổi, vùng vuốt nhìn, nút tay | UI dựng bằng code lúc chạy, chưa có ảnh chụp thật |

## Khác biệt có chủ đích

- **Bố trí liền mạch.** Mỗi trang ảnh mẫu là các khung rời và đôi chỗ không nhất quán với nhau. Khu di tích được ghép thành một mặt bằng liền mạch: trại → cổng nam → sân và hồ → đền ánh sáng phía tây → cổng phụ phía đông → thềm thủy công → hố guồng và xưởng → điện thờ phía bắc. Nhờ đó dòng nước đi xuống dốc thật: bể nguồn 3,72 m → kênh → guồng → mương xả → hồ.
- **Ánh nắng.** Hướng nắng cố định (chiều, cao 50°, hướng bắc-đông bắc). Lời giải gương được tính từ chính hướng nắng này, và test kiểm tra lời giải là duy nhất.
- **Tia nắng rừng.** Bỏ các tấm "tia nắng rừng" lớn: ở dạng card phẳng, chúng trông như tấm kính. Tia chỉ còn ở khe mái, nơi có lý do không gian.
- **Cây cổ thụ** được đặt sao cho bóng (dài khoảng 25 m với nắng 50°) không đổ vào trại hay khu di tích. Trại vẫn có nắng, và tia nắng qua khe mái đền không bị tán cây che.
