# compilecheck — kiểm tra biên dịch C# ngoại tuyến cho Unity 6000.3

Công cụ này dùng khi **không có Unity Editor**. Nó biên dịch các script trong `Assets/` bằng Roslyn, dựa trên stub API sinh từ:

- mã nguồn tham khảo của Unity (UnityCsReference, tag **6000.3.9f1**, bản gần nhất với 6000.3.26f1 có thể tải);
- mã nguồn các package trong `Packages/manifest.json`.

Nó tách assembly giống Unity (`Assembly-CSharp`, `Assembly-CSharp-Editor`, asmdef), dùng các define của từng nền tảng, và báo lỗi theo đúng định dạng của csc.

**Đây không phải trình biên dịch của Unity.** Công cụ không kiểm tra shader, serialization hay import asset.

```
./check.sh <ProjectPath>                    # Editor, target Standalone
./check.sh <ProjectPath> --android          # player Android (không UNITY_EDITOR, không biên dịch Editor/)
./check.sh <ProjectPath> --android-editor   # Editor với target Android
./check.sh <ProjectPath> --standalone-player
./check.sh <ProjectPath> --warnings         # in cả cảnh báo
```

Gói **không** kèm stub và cache, vì chúng sinh từ UnityCsReference (giấy phép *reference-only*). Để dùng:

1. Clone UnityCsReference vào `../ref/ucs` và checkout tag `6000.3.9f1`.
2. Đặt mã nguồn các package (cùng phiên bản trong `manifest.json`) vào `../ref/<tên package>`.
3. Chạy `./build-stubs.sh` (khoảng 1 phút).
4. Chạy `./check.sh`.

Cần .NET 8 SDK. Công cụ tự build bằng `csc.dll` của SDK, không cần NuGet.

Kết quả với bản bàn giao:

- **0 lỗi, 0 cảnh báo** ở cả 4 chế độ trên.
- Kiểm chứng âm tính: một script cố tình gọi sai API cho ra 6 lỗi, đúng như mong đợi.
