# Hướng dẫn sử dụng AI Voice Studio

Bản Phase 4 local hiện tại: **http://127.0.0.1:60815/create**.
[Thư viện giọng](http://127.0.0.1:60815/voices) · [Dự án](http://127.0.0.1:60815/projects) ·
[Quality Lab](http://127.0.0.1:60815/quality) · [Lịch sử](http://127.0.0.1:60815/history).
Các URL cần ứng dụng đang chạy trên máy của bạn. Phase 4 đã merge vào canonical main qua PR #2; Owner sử dụng và nghe đánh giá chất lượng.

## 1. Nhập kịch bản và chọn giọng

1. Vào **Tạo giọng**, dán văn bản hoặc **Nhập tệp** `.txt`/`.md` UTF-8. Kiểm tra ký hiệu Markdown
   không muốn đọc; chúng được nhập nguyên văn. Đặt tên bản thu nếu muốn.
2. Mở **Giọng & cách đọc**, chọn đúng engine và giọng. Giọng Ngọc Huyền Turbo là baseline kể chuyện hiện tại.
   Cùng tên ở engine khác nhau không có nghĩa là cùng voice identity. Nghe mẫu trong Thư viện trước.
3. Giữ sampling/pause hiện hành nếu chưa nghe duyệt một cấu hình khác. Turbo không có điều khiển cảm xúc,
   pitch/speed trực tiếp đã được xác minh. Temperature 0,70 chỉ là trial, không phải mặc định mới.
4. Dùng **Từ điển** hoặc **Thử cách đọc tên** nếu cần, xem diff trước khi áp dụng. Kịch bản gốc và spoken text
   được giữ riêng. Không viết sai chính tả “hơn” để che lỗi phát âm.
5. Bấm **Tạo giọng đọc**. Ứng dụng chia đoạn, tạo audio và ghép bản thu. Nội dung nháp tự lưu; đợi trạng thái
   lưu xong trước khi đóng trang. Khi hai tab xung đột, giữ thành bản nháp mới để bảo toàn cả hai.

## 2. Nghe và duyệt từng đoạn

Mở **Mở trình biên tập** hoặc chọn bản thu trong **Dự án**.

- Nghe toàn bài để tìm vấn đề; sau đó bấm **Nghe đoạn** ở đoạn cần kiểm tra.
- Chọn **Đạt**, **Cần làm lại**, **Cần nghe lại**, hoặc để **Chưa nghe**. QC PASS không tự đánh dấu đạt.
- Nếu nội dung sai, sửa đúng văn bản của riêng đoạn, đợi lưu rồi bấm **Tạo lại** ở đoạn đó.
- Nếu chỉ vấp/phát âm chưa tự nhiên, giữ đúng văn bản/voice/reference và tạo lại riêng đoạn. Các đoạn còn lại
  được tái sử dụng; không cần bấm tạo lại toàn bài để chẩn đoán một lỗi.
- **Phiên bản** giữ các bản cũ để nghe/tải. **Khôi phục bản này** chọn lại audio cũ còn tương thích với text,
  model và reference hiện tại; không ghi đè file. Nếu text đã đổi, không dùng lại audio của nội dung khác.

## 3. So sánh và áp dụng speech repair

Với nhóm repair đã chuẩn bị trong **Quality Lab**, như các đoạn 12, 16 và 19 của pilot:

1. Nghe baseline và các candidate; dùng blind order nếu muốn. Có thể hiện cấu hình sau khi nghe.
2. Đánh dấu timestamp/segment: vấp từ, phát âm sai, nghỉ quá dài/quá ngắn hoặc thiếu tự nhiên.
   Bấm mốc đã lưu để nghe lại; nhận xét gắn với checksum audio. Lưu nhận xét không tự chọn winner.
3. Chọn bản thích sau khi nghe và lưu lựa chọn. Nếu có candidate mới phù hợp, nút
   **Thay đúng segment bằng bản đã chọn** mới xuất hiện; đây là thao tác riêng, không tự áp dụng chỉ vì bạn thích.
4. Bấm nút thay segment chỉ khi muốn dùng candidate đó. Source/current hash, nội dung và voice/reference phải
   còn khớp; nếu báo stale, mở lại project và nghe đúng bản mới trước khi quyết định.
5. Mở project, nghe lại đoạn đã thay và các chỗ nối bên cạnh. Audio vừa thay cần nghe duyệt lại.
6. Khi đã chấp nhận, **Cập nhật bản thu** để ghép/export lại. Các đoạn hợp lệ khác không sinh lại; timestamps/SRT
   được tính theo duration mới. Export cũ và mọi phiên bản segment vẫn còn.
7. Nếu không thích, mở **Phiên bản → Khôi phục bản này**, rồi export mới khi bạn muốn quay lại bản cũ.

Các tùy chọn candidate có giới hạn ba bản nghe kể cả baseline. Chỉ thay một yếu tố sampling mỗi trial;
không dùng Whisper hoặc RTF để tự chọn bản thắng. Regenerate vẫn cần đủ RAM và storage.

**Pilot nghiên cứu hiện tại:** chưa tạo V2 khi Owner chưa chọn candidate và pause. Nghe và chọn theo
[Pilot V2 preparation](PILOT_V2_PREPARATION.vi.md); việc tăng budget không tự cấp quyền chọn hay export V2.

## 4. Ngắt nghỉ và tên riêng

Khoảng nghỉ của project không bị thay bởi các study. **Nghe A/B khoảng nghỉ** dùng các bản đối chiếu riêng;
Adaptive Pause tính cả silence sẵn có, không cắt frame lời nói. `adaptive-semantic-v2` và segmentation mới
vẫn là thử nghiệm opt-in. Nghe A/B xong phải xác nhận chính sách dùng cho bản xuất; không tự đổi default.

Trong **Từ điển**, kiểm tra từ nguyên bản và cách đọc, phạm vi dự án/kênh/toàn ứng dụng. Ưu tiên dự án →
kênh → toàn ứng dụng. Pronunciation Lab chỉ tạo ứng viên cách đọc; Owner nghe và duyệt trước áp dụng diff.
Không cần gửi kịch bản hoặc audio lên API ngoài để dùng các chức năng local này.

## 5. Xuất WAV, SRT và giữ lịch sử

Sau khi các đoạn đã tạo đủ và đã nghe kiểm tra, chọn **Cập nhật bản thu** nếu có thay đổi. Mở **Tải bản thu**:

- **Audio WAV:** mono PCM16, giữ sample rate native; chưa có MP3 hoặc loudness normalization tự động.
- **Phụ đề SRT · cấp đoạn:** nội dung gốc đã chỉnh sửa, timestamps theo audio export hiện tại.
- **Phụ đề spoken/phiên âm:** nội dung thực sự gửi TTS, có xét dictionary.
- **ZIP:** WAV, bản sao từng segment, script, manifest/checksums và timestamps. Tạo ZIP cần preflight riêng;
  export WAV đủ dung lượng không đồng nghĩa ZIP cũng đủ chỗ.

Sau sửa segment, bản xuất gần nhất có thể vẫn là bản cũ: hãy cập nhật rồi kiểm duration/version mới trước tải.
Mỗi export có version riêng; không thay file của pilot gốc. SRT là cấp segment, chưa phải căn từng từ.

## 6. Voice Library, Corpus Manager và STT

Trong **Thư viện giọng**, dùng favorites, preview, so sánh cùng văn bản và ghi nhận xét sau khi nghe.
Các giọng custom có hồ sơ riêng:

1. Chỉ import audio của người nói có quyền sử dụng phù hợp. Quyền lưu corpus không tự cấp quyền clone/train.
2. Import nhiều tệp; checksum giúp phát hiện trùng. Raw audio được giữ nguyên. Gợi ý cắt theo silence có thể
   sửa thủ công; nghe QC clipping/silence/noise/duration và xác nhận đúng speaker/ngôn ngữ/style.
3. Với clip cần transcript, chọn ngôn ngữ STT hoặc Auto-detect, chọn từng clip hay một batch tối đa 32 clip,
   rồi **Tạo transcript local**. faster-whisper Base chạy CPU INT8, không gửi audio lên API.
4. Nghe lại và sửa transcript. STT có sai số; timestamps là ước lượng. Apply candidate không tự duyệt clip;
   transcript manual/approved được bảo vệ khi chạy lại. Task/receipt/cache giúp tiếp tục phần còn thiếu.
5. Duyệt audio và transcript đúng version trước tạo dataset snapshot. Snapshot/export bất biến, có manifest
   và checksum; không tự cấp quyền training hoặc chuyển dữ liệu sang training-ready.
6. Custom reference cần đoạn sạch 3–8 giây, transcript đúng và quyền clone. Chọn reference → Enrollment →
   Preview → nghe duyệt → chọn default/reference được duyệt → dùng trong project. Có thể thêm audio và nhiều
   reference versions cho cùng người nói. Project cũ giữ reference snapshot đã chọn.

Enrollment assets đã cài/kiểm checksum; CPU ONNX backend/workflow đã có. **Custom voice người thật chưa được
xác minh vì chưa có input được cấp quyền**; encoder cần tối thiểu 3 GiB RAM khả dụng. GPU enrollment chưa
được tích hợp; không tự dispatch. Hướng dẫn thu âm: [Recording guide](CUSTOM_VOICE_RECORDING_GUIDE.vi.md).
Commercial voice rights PENDING; không suy ra quyền thương mại từ việc preview/enrollment chạy được.

## 7. Khi task dừng hoặc bị guard chặn

- **Dừng sau đoạn hiện tại** giữ các kết quả hoàn tất; đóng tab không tự hủy task. Trong **Lịch sử**, tiếp tục
  đúng task đã lưu khi đủ tài nguyên. Không gửi lại yêu cầu mới liên tục để né lỗi hoặc tạo bản sao.
- Turbo/STT cần 2 GiB RAM khả dụng; enrollment cần 3 GiB. Tự đóng ứng dụng không cần thiết nếu muốn;
  hệ thống không tự đóng phiên làm việc của bạn hoặc hạ guard.
- Storage kiểm tổng assets, grant còn lại và dung lượng trống thực tế trước tác vụ ghi lớn. Grant Phase 4
  thêm 4 GiB đã được Owner duyệt, luôn giữ tối thiểu 10 GiB trống; không tự gia hạn hoặc xóa audio/cache.
- Đọc exception cụ thể khi task lỗi. Không đổi model, CPU/GPU fallback hoặc sampling tùy tiện để che lỗi.

## Khởi động lần sau

Dùng bản frontend đã build và môi trường hiện có, không cần tải thêm model:

```powershell
cd E:\Projects\AI\AI-Content-Studio\AI-Voice-Studio
.\scripts\Start-Studio.ps1 -Port 60815
```

Nếu cổng đang có ứng dụng, dùng tab hiện tại; không mở thêm server trùng hoặc tự tắt ứng dụng khác.
Port mặc định của launcher là 7860 nếu không chỉ định. `.env` chỉ nằm backend, không dán credentials vào UI.
Qwen không được chọn cho production; VoxCPM2 DEFERRED. Remote GPU/fine-tuning chưa được cho phép trong release này.