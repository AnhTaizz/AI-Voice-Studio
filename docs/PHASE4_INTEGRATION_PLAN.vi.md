# Kế hoạch tích hợp ổn định Phase 4A–4C — CHỜ OWNER DUYỆT

Canonical main `0a6cf2ca2cc5320a77efb1d275ca70dd02eda36b`.
Nhánh local `feature/vieneu-custom-voice`, kế thừa Phase 4B `2198017`.
Chưa push/merge. Kế hoạch này không tự cấp quyền tích hợp hoặc production approval.

## Phạm vi đề xuất

Giữ lịch sử theo thứ tự ancestry, không cherry-pick một phần làm đứt dependency:

| Commit | Chức năng |
|---|---|
| `118f418` | Custom voice/corpus foundation, consent, immutable reference/metadata |
| `21a1f83` | Bảo toàn Phase 4A và sửa heading library |
| `92da07e` | Versioned enrollment/default/preview/corpus readiness |
| `2198017` | Corpus Manager, reviewed export, controlled Turbo studies |
| Phase 4C (commit mới nhất của nhánh này) | STT local có pin/consent/review, official readiness, cache preservation, báo cáo pilot |

Không đưa research Qwen/VoxCPM2, weights, môi trường Python/node, SQLite, WAV/SRT, caches, .env,
credentials, staging WIP, `.local` operator/evidence hoặc corpus cá nhân vào PR. Không đưa artifact
runtime cũ vào source tree. Quá trình review cần phân biệt workflow custom voice đã làm với clone
người thật còn BLOCKED_INPUT; GPU STT/custom và training chưa triển khai.

## Trước khi đề xuất PR

1. Owner xem báo cáo Phase 4A/4A.1/4B/4C, nghe pilot và quyết định phạm vi ổn định được tích hợp.
   Listening approval không tự cấp quyền commercial/training hoặc tự đổi baseline.
2. Xác minh main/head đầy đủ, `git merge-base --is-ancestor`, commit range/diff, không file ngoài scope.
   Re-run secrets/ignore/publication inventory; review credential-filtered workers, pinned native loader,
   consent boundaries, archive/review CAS, cache history và additive DB schema.
3. Backup SQLite qua backup API, inventory/hash WAV, dictionary/ratings, .env và staging WIP. Phases 4A–4C
   thêm JSON metadata/registry records; không có migration phá hủy dữ liệu hoặc đổi schema version
   trong Phase 4C. Review cài extension bảng trước đó và khả năng đọc dữ liệu cũ.
4. Kiểm tra dependency lock trên đúng Windows x64 CPython 3.11, shared path/engine lock và storage/RAM
   preflight. Máy khác không mặc định có STT env/model; không download khi chỉ mở app.
5. Chạy regression/lint/type/build, browser upload→segment→STT mock/task→manual review→snapshot/export,
   cùng real CPU smoke nếu tài nguyên cho phép. Kiểm chứng native audio/SRT/checksum cũ và mới.
6. Chỉ sau Owner cho phép mới push branch/tạo PR. Review/CI cuối; không merge khi chưa được duyệt.

## Sau PR được duyệt và merge

Dừng chỉ server/worker do phiên này quản lý sau kiểm PID và birth identity; không tắt ứng dụng Owner.
Backup dữ liệu, giữ staging WIP và full waveform versions. Tại repo duy nhất qua junction, xác minh
working tree sạch hoặc lưu WIP đúng quy trình, fetch/xác minh ancestry rồi cập nhật bằng fast-forward.
Không reset, force push, checkout đè source WIP hoặc copy đè assets. Không tự chuyển nhánh khi còn WIP.
Khởi động main mới, kiểm library/corpus, dữ liệu/review cũ, WAV/SRT/Quality Lab, STT guard/cache và chức
năng chính. Nếu có blocker, giữ bản đang chạy và báo trước khi thực hiện mutation tiếp theo.