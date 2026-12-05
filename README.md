# ColorSeg Studio

Ứng dụng desktop tiếng Việt (PySide6 / Qt Widgets) phục vụ đề tài **Phân đoạn ảnh màu bằng GrabCut**, hỗ trợ xử lý ảnh cục bộ trên Linux (không gửi ảnh ra ngoài).

## Yêu cầu hệ thống

- **Hệ điều hành:** Linux (X11/Wayland) hoặc Windows 10/11.
- **Python:** Python 3.10 trở lên (đã kiểm thử trên Python 3.14/Linux).
- **Công cụ:** `python3-venv` (hoặc `uv`) và kết nối mạng cho lần cài đặt thư viện đầu tiên.

Các thư viện chính trong `requirements.txt`:
- `PySide6>=6.8,<7`
- `numpy>=2.2,<3`
- `opencv-python-headless>=4.10,<6`
- `openpyxl>=3.1,<4`
- `reportlab>=4.2,<6`

## Cài đặt và chạy

Clone repository về máy và chạy script cài đặt:

### Trên Linux

```bash
git clone https://github.com/chifunedarklord/ColorSeg-Studio.git
cd ColorSeg-Studio
chmod +x setup.sh run.sh
./setup.sh
./run.sh
```

- `setup.sh` sẽ tự động tạo môi trường ảo `.venv` (ưu tiên `uv`, nếu không có sẽ dùng `python3 -m venv`) và cài đặt các gói phụ thuộc từ `requirements.txt`.
- Sau khi cài đặt xong, những lần sau chỉ cần chạy `./run.sh` (có thể gọi từ bất kỳ thư mục nào).

### Trên Windows (PowerShell / Command Prompt)

```powershell
git clone https://github.com/chifunedarklord/ColorSeg-Studio.git
cd ColorSeg-Studio
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

- Những lần sau chỉ cần kích hoạt môi trường ảo và chạy lại:

```powershell
.venv\Scripts\activate
python main.py
```

## Hướng dẫn sử dụng nhanh

1. **Mở ảnh:** Mở ứng dụng sẽ thấy canvas trống, bấm nút **+** để chọn ảnh (hoặc kéo thả ảnh, mở dự án `.cseg` từ menu **Tệp**, hoặc mở thư mục để duyệt cây ảnh).
2. **Đánh dấu & Phân đoạn:**
   - Khoanh vùng đối tượng (`M`), đánh dấu nét tiền cảnh (`F`) và nét nền (`B`).
   - Bấm **Phân đoạn**. Mặc định ứng dụng tự động phân tích màu/độ sáng để chọn phương pháp phù hợp, hoặc bạn có thể chọn thủ công GrabCut / K-Means / Otsu trong **Phòng thuật toán**.
3. **Xem kết quả:** Chuyển đổi giữa **Ảnh gốc / Mặt nạ / Sau hậu kỳ / Ảnh tách nền** trên thanh công cụ phía trên.
4. **Chỉnh sửa mask:** Dùng bút sửa mask (`Shift+F` để thêm tiền cảnh, `Shift+B` để xóa về nền; cỡ bút `1` sửa từng pixel), tẩy nét (`E`), hoàn tác/làm lại (`Ctrl+Z` / `Ctrl+Shift+Z`).
5. **Lưu & Xuất:** Bấm **Lưu** (`Ctrl+S`) để lưu dự án `.cseg` (nhúng sẵn ảnh, mask, nét vẽ, cấu hình và lịch sử), hoặc **Xuất** để xuất ảnh PNG (giữ kênh alpha), JPEG, mask, từng thành phần liên thông hoặc báo cáo đánh giá.

### Phím tắt chính

- `Ctrl+O`: Mở ảnh
- `Ctrl+S`: Lưu dự án
- `Ctrl+Shift+O`: Mở dự án
- `M`: Khoanh vùng (ROI)
- `F` / `B`: Bút đánh dấu tiền cảnh / nền
- `Shift+F` / `Shift+B`: Bút sửa mask tiền cảnh / nền
- `E`: Tẩy nét
- `H`: Di chuyển (Pan)
- `Ctrl+0`: Vừa khung (cuộn chuột để thu phóng)

## Tính năng nổi bật

- **Phòng thuật toán:** Tùy chỉnh không gian màu (`RGB`, `HSV`, `Lab`), khởi tạo `K-Means++`, giới hạn vòng lặp, chọn kênh `Otsu`, và chế độ `GrabCut` / `Hybrid`.
- **Hậu kỳ hình thái học:** Hỗ trợ nối tiếp erosion, dilation, opening, closing, lấp lỗ, median, Gaussian blur và trích xuất đường biên; có nút khôi phục mask gốc.
- **Đánh giá định lượng:** Nạp mặt nạ chuẩn (ground truth) để tính IoU, Dice, Precision, Recall, Accuracy, F1, TP/FP/FN/TN và bản đồ lỗi FP/FN.
- **Xử lý hàng loạt (Batch):** Chạy hàng loạt trên thư mục ảnh, ghép mặt nạ chuẩn theo tên tệp, xem/chỉnh trực tiếp từng kết quả trong không gian xử lý và xuất bảng CSV / Excel / PDF.

