# Pilot V2 — Chuẩn bị, chưa export

Ngày 2026-12-02. Không có lựa chọn Owner trong snapshot của cả 6 nhóm candidate/pause.
**WAITING_OWNER_SELECTION**. Release update: thêm 4 GiB working budget đã được duyệt/kích hoạt; baseline V2 reservation preflight PASS. Không tạo V2, không sinh thêm TTS.

## Bản gốc và audio để nghe

Pilot gốc: 25 segments, 356,47 s, mono PCM16 48 kHz; project `6a4ca5b1c2cf459f9929604691b4b490`.
Export gốc `37e7cd68b9a1486fb50bf8f22f738861` giữ nguyên WAV, manifest, timestamps và SRT.
WAV SHA-256: `2e3c6e8c9ac1d1e1ed6bd3b7aed3707b121bdc686f05c9cb342f890efb2361e9`.
[Nghe pilot gốc](http://127.0.0.1:60815/quality?run=6933345c667f3444f3dd51a8882c1ccb).
Link localhost cần server review hiện có đang chạy trên máy Owner.

| Segment | Các lựa chọn có sẵn | Nghe/chọn |
|---|---|---|
| 12 | A 13,48 s; C hoàn chỉnh 13,61 s; trial temperature 0,70: 13,22 s | [Quality Lab](http://127.0.0.1:60815/quality?run=7945a43660e9583a3b7d62804f3dfb47) |
| 16 | A 14,83 s; trial temperature 0,70: 14,63 s | [Quality Lab](http://127.0.0.1:60815/quality?run=9a1b1fa91bb8b241fd6aab4e3b0ef1d3) |
| 19 | A 14,30 s; trial temperature 0,70: 14,40 s | [Quality Lab](http://127.0.0.1:60815/quality?run=c252b9e71648d78984f6a3a9d14af022) |
| Pause 12→13 | A 25,46 s / B 25,20 s, cùng raw PCM | [A/B](http://127.0.0.1:60815/quality?run=d35f38c07a16218e12fffaa18499abd7) |
| Pause 16→17 | A 28,69 s / B 28,65 s, cùng raw PCM | [A/B](http://127.0.0.1:60815/quality?run=cca7f4500ab59ad83e337e330c1b9dbf) |
| Pause 19→20 | A 27,72 s / B 27,67 s, cùng raw PCM | [A/B](http://127.0.0.1:60815/quality?run=0dc66fb1326cea448640030f6a5d4fa5) |

Cả 13 artifact trong 6 nhóm đã kiểm checksum lại thành công. Candidate nghe tốt hơn hay sửa được “hơ-n”
vẫn phải do Owner quyết định; technical QC/Whisper không thay cho nghe. Chọn A được phép giữ nguyên.

## Quy trình thực hiện sau khi Owner chọn

1. Ghi lựa chọn từng segment và quyết định dùng/không dùng `adaptive-semantic-v2` cho V2. Phản hồi pause
   từng cặp không tự tạo quyền đổi toàn pilot; cần Owner xác nhận chính sách assembly áp dụng cho V2.
2. Snapshot current SHA, original/spoken text hash, voice/model/reference, từng job/version và bản export gốc.
   Xác nhận source chưa đổi và các candidate vẫn có hash đúng. Không encode lại reference/sinh lại segment.
3. Dùng thao tác apply-repair hiện có cho đúng candidate Owner đã chọn. API đòi listening choice và source/current
   SHA; thay một segment, giữ các segment khác và lịch sử. Mỗi lần apply kiểm metadata/storage preflight trước.
   Nếu muốn quay lại, dùng select-version từ lịch sử, không ghi đè file.
4. Tái sử dụng nguyên WAV của tất cả segment còn lại. Giữ review NEEDS_REVIEW cho phần vừa thay đến khi
   Owner duyệt; không tự production-approve. Trial 0,70 chỉ gắn candidate đó, không đổi cấu hình default.
5. Preflight bằng đúng current list và assembly policy. Nếu cap chưa đủ, dừng trước export; không xóa dữ liệu
   hoặc hạ guard. Nếu đủ, export vào UUID/version mới. Không sửa export gốc hoặc tái sử dụng đường dẫn cũ.
6. Assembly giữ mọi frame PCM, chỉ bổ sung silence theo policy đã duyệt. Tính lại start/end frame từng segment,
   `timestamps.json` và SRT theo duration mới; SRT là segment-level, không phải word forced-alignment.
7. Kiểm WAV/SRT/timestamps, content identities và SHA của các segment không đổi; xác minh bản gốc vẫn đúng hash.
   Đăng ký export mới vào Quality Lab theo contract hiện có, giữ original run và feedback. Owner nghe V2 riêng.
8. Nếu cần ZIP download, kiểm storage lần nữa với tổng dung lượng export; không coi export đủ chỗ là ZIP đủ chỗ.

## Dự toán read-only trên baseline hiện tại

Không gọi export để lập bảng này. Tính bằng cùng `boundary_plan` và công thức preflight trong `Workspace.export`.
Tổng WAV nguồn 33.415.820 B; cả 25 current SHA đều hợp lệ.

| Policy giả định | Duration dự tính | Dữ liệu export thêm, chưa metadata | Reservation preflight |
|---|---:|---:|---:|
| Giữ legacy fixed 0,35 s | 356,47 s | 67.636.984 B (64,50 MiB) | 102.102.436 B (97,37 MiB) |
| Adaptive semantic v2, nếu được duyệt | 353,91 s | 67.391.224 B (64,27 MiB) | 101.856.676 B (97,14 MiB) |

Snapshot trước release: cap còn 63.914.401 B (60,95 MiB), khi đó cả hai phương án bị chặn. Phase 4 grant mới thêm 4 GiB, giữ nguyên phần dư này; storage blocker cho baseline V2 đã được giải quyết.
Thiếu tối thiểu khoảng 36,42 MiB cho reservation legacy; ZIP riêng có thể thêm gần 64,5 MiB trước nén.
Candidate thay duration/edge silence, nên đây là dự toán baseline, không phải manifest V2 đã được duyệt.
Tính lại sau khi Owner chọn; không tạo audio dài mới để đoán chất lượng.