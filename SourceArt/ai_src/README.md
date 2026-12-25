# ai_src — GlyphNet (nhận dạng hình khắc vẽ tay, chương I)

Mạng nơ-ron tích chập nhỏ đọc hình người chơi tự vẽ lên vòng đá ở **Cổng ba vòng đá (I-3)**: Lá, Nước, Nắng, Đá, hoặc "Khác".

| Tệp | Việc |
|---|---|
| `glyphstrokes.py` | Sinh nét vẽ tay tổng hợp cho 5 lớp (theo icon trong game + biến thể run tay, nghiêng, thiếu/thừa nét). |
| `glyphraster.py` | Nét vẽ → ảnh 28×28. **Phải giống hệt** `Assets/Scripts/Core/GlyphNet.cs` (`GlyphRaster`). |
| `train_glyphnet.py` | Huấn luyện bằng numpy (không cần PyTorch), xuất `Assets/Resources/AI/GlyphNet.onnx` (Sentis chạy) và `GlyphNetWeights.bytes` (C# dự phòng), kiểm ONNX Runtime, ghi `report/`. |
| `make_report_figure.py` | Hình tổng hợp cho báo cáo: `report/glyphnet_report.png`. |

Chạy lại: `python3 train_glyphnet.py` (~5 phút, 2 nhân CPU) rồi `python3 make_report_figure.py`.
Cần: numpy, onnx, onnxruntime, matplotlib.

Trong game: `Runtime/UI/DrawPadUI.cs` (bảng vẽ), `Runtime/AI/GlyphReader.cs` (chọn Sentis hoặc C#),
`Scripts/AI/Sentis/SentisGlyphNet.cs` (chỉ biên dịch khi có gói `com.unity.ai.inference`).
Kiểm thử: `SourceArt/tests/AsterTests/AITests.cs` so ảnh và xác suất C# với Python (`report/glyphnet_vectors.json`).
