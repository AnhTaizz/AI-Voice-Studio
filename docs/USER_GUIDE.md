# Hướng dẫn sử dụng AI Voice Studio

Dự án nằm trong workspace AI-Content-Studio. Mở `AI-Content-Studio.code-workspace` ở thư mục cha
để editor chọn đúng repo/interpreter của Voice Studio. Chỉ commit/push bên trong `AI-Voice-Studio`.
Các dự án Storytelling/Image/Video là phạm vi độc lập. Xem [bố cục thư mục](REPOSITORY_LAYOUT.md).

## Mở ứng dụng

Bản giao diện mới đang chạy tại **http://127.0.0.1:7864/create**. Trang cũ tại 7860/7863
được giữ nguyên để bạn lấy lại phần đang soạn. Đóng trang cũ sau khi đã lưu nội dung cần giữ.

Lần khởi động tiếp theo:

```powershell
cd E:\Projects\AI\AI-Content-Studio\AI-Voice-Studio
.\scripts\Start-Studio.ps1
# Mặc định http://127.0.0.1:7860 nếu cổng còn trống
```

Chọn cổng khác: `Start-Studio.ps1 -Port 7864`. Mở giao diện tương thích bằng
`Start-Studio.ps1 -Legacy`, hoặc liên kết trong Cài đặt → Đường dẫn và chẩn đoán.
Ứng dụng chạy localhost. Nội dung, SQLite và audio lưu trong thư mục assets trên ổ E.

## Tạo giọng nhanh

1. Vào **Tạo giọng**, dán nội dung hoặc **Nhập tệp** `.txt`/`.md` UTF-8.
2. Chọn giọng ở khung **Giọng & cách đọc**. Có thể nghe mẫu trước khi chọn.
3. Bấm **Tạo giọng đọc**. Ứng dụng chia đoạn, tạo audio và ghép toàn bài.
4. **Nghe toàn bài** và **Tải WAV**. Trình nghe ở cuối màn hình dùng chung cho mọi trang.

Tên bản thu không bắt buộc. Bỏ trống để ứng dụng đặt tên theo nội dung hoặc tệp.
Markdown được nhập nguyên văn; kiểm tra các ký hiệu không muốn đọc trước khi tạo.
Tốc độ chỉ xuất hiện với giọng có hỗ trợ. Khoảng nghỉ áp dụng khi ghép các đoạn.
Không có nút điều khiển cảm xúc hoặc phong cách khi engine chưa hỗ trợ.

Nội dung được tự lưu vào SQLite và có bản phục hồi trong trình duyệt. Khi chưa kết nối được,
ứng dụng báo bản nháp đang được giữ trên máy. Hai tab sửa cùng bản nháp sẽ có cảnh báo xung đột;
chọn **Giữ nội dung này thành bản nháp mới** để giữ cả hai phiên bản.

## Kịch bản dài và chỉnh từng đoạn

Chọn **Mở trình biên tập** hoặc mở một bản thu trong **Dự án**.

- Sửa trực tiếp nội dung đoạn; thay đổi tự lưu. Khi lưu xong, bấm **Tạo lại** ở đoạn đó.
- **Tạo toàn bài** xử lý các đoạn còn thiếu. Audio hợp lệ ở các đoạn khác được giữ nguyên.
- **Phiên bản** cho phép nghe và tải audio trước đó, kể cả khi đoạn hiện tại cần tạo lại.
- Menu dấu ba chấm hỗ trợ chia đoạn, ghép đoạn kế tiếp hoặc bỏ đoạn. Không xóa audio cũ.
- Sau khi nghe, chọn **Đạt**, **Cần làm lại** hoặc **Cần nghe lại**. Chưa nghe thì giữ **Chưa nghe**.
- Thay giọng sẽ yêu cầu tạo lại audio hiện hành; các bản xuất cũ vẫn còn.

**Tải bản thu** có WAV, SRT và ZIP. WAV giữ sample rate gốc; SRT có thời gian ở cấp đoạn,
không phải căn từng từ. ZIP chứa audio, các đoạn, văn bản gốc/nội dung đọc và thông tin kiểm tra.
Chưa có MP3, đổi sample rate hoặc chuẩn hóa loudness. Một dự án dùng một giọng.

## Dừng và tiếp tục

Bấm **Dừng sau đoạn hiện tại** khi cần. Worker hoàn tất đoạn đang chạy rồi mới dừng.
Đóng tab trình duyệt không tự hủy công việc. Nếu ứng dụng/worker tắt, vào **Lịch sử** và
chọn **Tiếp tục**. Ứng dụng giữ audio hợp lệ, xử lý phần còn thiếu và không tự chạy lại sau restart.
Retry cùng job giới hạn ba lần. Nếu hết lượt, xem lỗi trước khi yêu cầu một phiên bản mới.

## Chọn và so sánh giọng

**Thư viện giọng** cho phép tìm tên, lọc engine/giới tính upstream, yêu thích, nghe mẫu và tự chấm điểm.
Chỉ bạn mới quyết định điểm sau khi nghe. Cùng tên ở engine khác nhau là các giọng riêng biệt.

Chọn tối đa năm giọng, mở **So sánh**, dùng cùng một đoạn văn và bấm **Tạo so sánh**.
Nghe lần lượt bằng trình nghe chung; tải bảng CSV hoặc JSON nếu cần.
RTF là số liệu hiệu năng, không phải điểm chất lượng. Piper chưa được xác minh quyền dùng giọng thương mại.

## Từ điển và cấu hình kênh

Trong **Từ điển**, thêm từ trong kịch bản và cách đọc, chọn phạm vi toàn ứng dụng, kênh hoặc dự án
bằng tên. Có thể sửa, tắt hoặc xóa. **Thử trước khi áp dụng** cho biết nội dung sẽ được đọc.
Ưu tiên dự án → kênh → toàn ứng dụng. Từ điển mới áp dụng khi tạo dự án hoặc lưu lại đoạn.

Trong **Cài đặt**, lưu giọng/khoảng nghỉ thành cấu hình kênh. Bấm cấu hình đã có để sửa.
Khi chọn cấu hình trên trang tạo giọng, ứng dụng sao chép các thiết lập cho bản thu mới;
thay đổi cấu hình sau này không tự sửa dự án cũ.

## Cài đặt frontend trên máy mới

Chạy `scripts/Setup-Web.ps1` một lần với Node có sẵn. Script dùng `npm ci` theo lock,
lưu dependencies ngoài Git trong assets, kiểm tra dung lượng và build frontend tĩnh.
Chạy lại sẽ bỏ qua cài đặt khi lock/dependencies còn hợp lệ. Runtime chỉ cần môi trường Python đã bootstrap.

Engineering PASS không thay thế Voice Quality Approval. Luôn nghe kiểm tra phát âm, nội dung và quyền
sử dụng giọng trước khi xuất bản. Không suy ra hiệu năng audio dài từ một bản nghe thử ngắn.
# Voice Quality Sprint 01 · bản thử riêng

**Cấu hình mới:** backend tự đọc `.env` khi khởi động; biến OS được ưu tiên. Worktree sprint dùng chung
file `.env` ở checkout chính khi không có file riêng. Lưu file rồi khởi động lại backend để nhận thay đổi;
không dán key vào React hoặc chat. `.env.example` chỉ là danh mục placeholder.

**Cài đặt → Provider & credentials** phân biệt Configured / Authenticated / Ready. Phát hiện key không
tự gọi API. Gemini hiện chỉ được phép xử lý câu smoke do ứng dụng viết. Trong Pronunciation Lab, chọn
Gemini rồi **Dùng câu smoke Gemini**, sau đó bấm phân tích. Kết quả đã lưu dùng cache; đọc chỉ số requests/
tokens/cache trong diagnostics. Phiên âm và native reading vẫn cần anh xác minh/nghe trước khi duyệt.
Số/viết tắt/ký hiệu cũng là ứng viên cách đọc, không tự sửa nguyên văn. JSON Builder v2 có thể tải và nhập lại.
Khi lỗi/quota, **Tiếp tục bằng Local** giữ nguyên nội dung. Kaggle/Modal/CLI chưa bật dispatch.

Mở `http://127.0.0.1:7865/quality` trên máy đang chạy bản sprint. Bản main vẫn ở cổng 7864.
Chọn **Nghe so sánh** để nghe bản gốc, bộ A–E hoặc A/B khoảng nghỉ. Có thể xáo trộn thứ tự,
ẩn/hiện cấu hình và lưu bản mình thích sau khi nghe. Chỉ số kỹ thuật không chấm chất lượng giọng.
Trong trình biên tập, **Nghe A/B khoảng nghỉ** tạo hai bản trên dự án sao chép; audio cũ được giữ.

**Từ điển → Pronunciation Lab**: chọn dự án/giọng/phạm vi, phát hiện tên, sửa tối đa 5 ứng viên,
nghe từng cách đọc trong câu hoàn chỉnh rồi tự chọn **Duyệt cách đọc này**.
Các phiên âm local là giả thuyết; native reading để trống khi chưa biết. Dùng **Xem diff áp dụng từ điển**
và **Áp dụng diff đã kiểm tra** để chỉ tạo lại các đoạn thay đổi. Phiên bản audio trước vẫn nghe được.
Gợi ý dấu câu phải được chọn riêng; bản sửa mở thành bản nháp mới, không ghi đè truyện hiện có.

JSON thủ công được kiểm tra schema; Gemini hỗ trợ mẫu thử theo quyền hiện tại, CLI chưa bật. Khi thiếu RAM, đóng bớt ứng dụng,
chọn **Tiếp tục lượt này** hoặc tiếp tục trong Lịch sử. Guard Turbo vẫn là 2 GiB RAM khả dụng.
Phụ đề mới mặc định dùng nguyên văn đã chỉnh sửa; mục tải xuống có thêm phụ đề spoken/phiên âm.

Trong **Quality Lab → Voice Director Lite**, chọn project hoặc văn bản thử phía trên, rồi chọn **Phân tích
kế hoạch đọc**. Local không gửi dữ liệu đi. Gemini hiện chỉ cho phép câu smoke cố định; hết giới hạn sẽ
hiện lý do và dùng Local. Kế hoạch đã lưu hợp lệ được dùng lại, không tự gọi model khi mở trang.

Chọn segment để xem ngữ cảnh, **Ý định đọc** và **Engine thực hiện được**. Có thể sửa kế hoạch rồi **Lưu sửa**;
chỉ khi bấm **Áp dụng kế hoạch đã lưu vào project** thì điều khiển của project mới đổi. Audio cũ vẫn giữ.
Turbo chưa thực thi được cảm xúc/nhấn giọng/tốc độ trực tiếp; nhãn cảm xúc không phải bằng chứng giọng đã đổi.

Nghe **segment hiện tại / phiên bản trước**, **Tạo lại segment này**, rồi chọn loại lỗi, mốc giây và **Lưu
feedback segment**. Feedback gắn đúng checksum audio và revision đã tạo; nếu audio/kế hoạch đổi, hãy nghe
lại và tạo phiên bản mới trước khi nhận xét. Không có điểm chất lượng tự động.

**Nạp corpus kể chuyện (9 nhóm)** rồi **Tạo A–E storytelling** để thử bộ nghiên cứu mới. Bộ này khác A–E
Sprint 01; nội dung/từ điển giống nhau giữa các bản. Khi thiếu RAM, study giữ tiến độ và có thể **Tiếp tục
study đã lưu** sau khi có đủ RAM. Các WAV Nano ngắn và giới hạn chưa kiểm chứng được ghi trong
[báo cáo prosody](STORYTELLING_PROSODY_REPORT.md). Manual-host runner chỉ dành cho phiên máy được chọn
thủ công; Kaggle/Modal/GPU chưa được bật trong ứng dụng.
