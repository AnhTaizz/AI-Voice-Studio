# Dùng Corpus Manager và STT local

Mở [Voice Library](http://127.0.0.1:60815/voices) → **My Voices → Voice Details**.
Có thể thử xem hai clip trong `Phase 4C STT fixture - synthetic, NOT training`. Đây là dữ liệu kỹ thuật,
không phải giọng người thật để clone hoặc dataset được cấp quyền training.

1. **Add Voice**: khai báo speaker, nguồn và bằng chứng quyền sử dụng. Nếu chỉ quản lý/nhận dạng audio,
   chọn **Chỉ quản lý corpus/STT, không cấp quyền clone** và xác nhận quyền lưu/xử lý local. Tạo custom
   voice để clone cần quyền clone riêng. Một hồ sơ chỉ chứa một speaker.
2. Import một/nhiều file. Raw gốc được giữ, bản chuẩn hóa nằm riêng. Trùng checksum được báo bỏ qua,
   không xóa file của bạn. Nghe nguồn, xem QC clipping/silence/noise proxy.
3. Dùng **Đề xuất phân đoạn**, nghe/chỉnh start/end/bỏ đoạn không dùng, rồi lưu clip. Có thể chọn biên
   thủ công; chỉnh biên tạo clip/WAV mới và giữ bản cũ. Clip STT tối đa 120 giây; tham khảo training Turbo
   tương lai nên thu/cắt 3–15 giây. Cần nội dung đúng transcript, một speaker, ít vang/nhạc nền.
4. Tại **Nhận dạng giọng nói local**, chọn `vi` khi biết tiếng Việt; `auto` nếu cần dự đoán ngôn ngữ.
   Chọn clip chưa duyệt hoặc mở danh sách để chọn riêng (tối đa 32). Bấm **Tạo transcript local**;
   mỗi clip cũng có nút STT riêng. CPU INT8 chạy local, không gửi audio lên API.
5. Theo dõi số clip hoàn thành. Có thể dừng sau clip hiện tại, reload trang để xem task đang chạy hoặc
   **Retry failed clips/Tiếp tục** sau lỗi. Clip đã có receipt/cache hợp lệ được dùng lại. App khởi động
   lại không tự retry. RAM thiếu sẽ báo BLOCKED_RESOURCE; giải phóng ứng dụng không cần thiết rồi
   bấm lại. Không hạ guard 2 GiB STT/Turbo hoặc guard enrollment 3 GiB.
6. Nghe từng clip và sửa **Transcript clip**, language/style. **Lưu transcript clip** chỉ lưu bản sửa;
   sau khi nghe đúng mới bấm **Tôi đã nghe và xác nhận transcript clip**. Base hiện nhận sai đáng kể,
   đặc biệt tên riêng; không tin transcript/timestamps tuyệt đối. Bản đã duyệt/chỉnh tay không bị STT
   ghi đè. Có thể xem candidate/timestamps và chủ động dùng candidate khi chưa duyệt.
7. Khi đủ clip đã review, chọn **Snapshot chỉ clip đã duyệt**. Snapshot bất biến; export cho JSON/JSONL,
   WAV ZIP và checksum. **Training readiness** giải thích blocker; export không cấp quyền huấn luyện,
   không chạy training và không tự tạo voice production-approved.

Nếu tạo custom voice: chọn reference sạch 3–8 giây → Enrollment → Preview → nghe duyệt → chọn reference
mặc định/production. Corpus-only không được clone. Chưa có nguồn audio hợp lệ thì dừng ở corpus/workflow;
không dùng preset TTS/YouTube làm dữ liệu clone/training. Xem thêm [hướng dẫn thu âm](CUSTOM_VOICE_RECORDING_GUIDE.vi.md).

Nghe [pilot Ngọc Huyền](http://127.0.0.1:60815/quality?run=6933345c667f3444f3dd51a8882c1ccb): bấm **Nghe bản 1**,
nghe đoạn đầu/giữa/cuối, chú ý nhịp nghỉ và từ bị lặp/bỏ. Bấm **Hiện cấu hình** để xem baseline, rồi ghi nhận
xét sau khi nghe. Pilot có một bản, không cần chọn người thắng. SRT là timestamp theo segment.

Chưa chọn cấu hình pause/sampling: nghe hai study cũ, chỉ lưu lựa chọn khi chính bạn đã nghe.
[Pause](http://127.0.0.1:60815/quality?run=20b2b655a23ad6db579abf236935fcb1) ·
[Sampling](http://127.0.0.1:60815/quality?run=3223e9a2c668a6e839ff8d73dc9573fb).
Lưu ý dung lượng hiện tại: cap tăng trưởng còn khoảng 95 MiB. Import mới phải reserve cho file tối đa và
bản PCM nên có thể báo BLOCKED_STORAGE dù file bạn chọn nhỏ. Không giảm guard hoặc xóa audio cũ;
playback và STT trên corpus đã lưu vẫn dùng được. Xem báo cáo Phase 4C trước khi tích lũy thêm dữ liệu.