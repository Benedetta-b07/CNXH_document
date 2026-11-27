# 📘 Web Ôn Tập Chủ Nghĩa Xã Hội Khoa Học (CNXHKH)

Trang web hỗ trợ tổng ôn lý thuyết, luyện trắc nghiệm ABCD và thực hành câu hỏi Đúng/Sai tự luận ngắn cho môn **Chủ nghĩa xã hội khoa học** (7 chương), chạy mượt bằng HTML/CSS/JS thuần trên cả máy tính và điện thoại.

---

## 1. Chức năng chính

* **Tổng ôn kiến thức:** Hệ thống hóa toàn bộ lý thuyết 7 chương dạng đóng/mở (Accordion), có thanh tìm kiếm từ khóa tức thì.
* **Trắc nghiệm theo chương:** Luyện tập từng chương (Chương 1 – Chương 7) với 2 chế độ **Luyện tập** (xem đáp án và giải thích ngay) và **Kiểm tra** (nộp bài mới chấm), hỗ trợ trộn câu hỏi và trộn đáp án A/B/C/D.
* **Thi thử cả môn:** Tự động bốc ngẫu nhiên câu hỏi phủ đều 7 chương, tích hợp đồng hồ đếm ngược, bảng điều hướng số câu và thống kê kết quả chi tiết.
* **Đúng/Sai tự luận ngắn (Chấm 2 lớp):**
  * **Chấm Offline:** Tự động chấm nhận định Đúng/Sai, hiển thị đáp án chuẩn và tự đối chiếu từ khóa trọng tâm trong phần giải thích.
  * **Chấm chi tiết bằng AI (Gemini):** Tùy chọn gọi Gemini API (`gemini-3.5-flash-lite` hoặc `gemini-4-hydrogen`) để chấm điểm thang 10 và nhận xét ý đúng/ý còn thiếu.
* **Ôn câu hay sai:** Tự động lưu các câu làm sai vào trình duyệt (`localStorage`) để làm lại riêng.
* **Giao diện thân thiện:** Hỗ trợ chuyển đổi Dark/Light mode, hiển thị chuẩn trên cả PC và điện thoại.

---

## 2. Cách cài đặt & Lấy Gemini API Key

### A. Cách cài đặt và chạy web
* **Cách 1 (Dùng trực tiếp Online):** Truy cập link GitHub Pages của dự án:
  > `https://benedetta-b07.github.io/CNXH_document/`
* **Cách 2 (Chạy Offline trên máy tính):**
  1. Tải mã nguồn về máy (`git clone https://github.com/Benedetta-b07/CNXH_document.git` hoặc bấm **Code → Download ZIP** rồi giải nén).
  2. Mở trực tiếp file `index.html` bằng trình duyệt bất kỳ (Chrome, Edge, Safari...) — không cần cài thêm phần mềm hay chạy server.

### B. Cách lấy và gắn Gemini API Key (Miễn phí, không cần thẻ Visa)
Tính năng chấm tự luận bằng AI yêu cầu Gemini API Key cá nhân. Bạn lấy miễn phí theo 4 bước sau:

1. Truy cập [Google AI Studio](https://aistudio.google.com/) và đăng nhập bằng tài khoản Google của bạn.
2. Ở menu bên trái, chọn **Get API key** → bấm nút **Create API key**.
3. Chọn dự án mặc định (hoặc tạo dự án mới) rồi **Copy** đoạn mã API Key vừa tạo.
4. Quay lại trang web ôn tập, bấm vào biểu tượng **Cài đặt AI** (hình bánh răng trên góc phải) → dán API Key vào ô nhập → chọn model `gemini-3.5-flash-lite` → bấm **Lưu cài đặt**.

*(Lưu ý: API Key bạn nhập chỉ được lưu cục bộ trong `localStorage` của trình duyệt trên máy bạn, không gửi đi đâu khác ngoài việc gọi trực tiếp tới Google Gemini API để chấm bài).*
