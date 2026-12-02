# Phase 4 Stable Consolidation & Pilot V2 Preparation

Ngày 2026-12-02. **INTEGRATION_REVIEW_READY / NOT_PUBLISHED**.
Đã tạo nhánh local `integration/voice-phase4-stable-20261202` từ exact checkpoint `3a7a586`.
Canonical `main` giữ `0a6cf2c`; `feature/vieneu-custom-voice` vẫn ở `3a7a586`.
Không đổi implementation/default, không tạo PR, push hoặc merge.

## Phạm vi đã rà soát

Bảy commit Phase 4A→4C.2, main là ancestor; 68 file nguồn/tài liệu/tests thay đổi.
[Integration plan](PHASE4_INTEGRATION_PLAN.vi.md) ghi từng commit, migration, contract và PR dự kiến.

- **Workflow đủ điều kiện code review tích hợp:** Voice Library/Registry consent và versions; Corpus Manager
  import/dedup/QC/manual transcript/review/snapshot/export; STT CPU local với cache/resume và bảo vệ transcript;
  timestamp feedback; Owner-gated selective repair, giữ lịch sử, restore và tính lại WAV/SRT.
- **Thử nghiệm opt-in:** semantic pause v2, paragraph-first segmentation, one-factor sampling/regeneration và
  ASR/acoustic suspicion signals. Giữ baseline hiện hành; temperature 0,70 chưa là production default.
- **Chưa nghiệm thu:** custom human voice thực tế (BLOCKED_INPUT; encoder guard 3 GiB), độ tự nhiên/candidate
  thắng/pause toàn pilot (Owner chưa chọn), GPU STT/enrollment, sustained 60-minute production. Training chỉ
  có contract, chưa được chạy. Commercial rights PENDING. Technical PASS không cấp listening approval.
- Qwen ARCHIVED/NOT_SELECTED, VoxCPM2 DEFERRED. Branch ancestry và production registry (mock/Nano/Turbo/Piper)
  xác nhận không đưa chúng vào production. Không retry conversion, model mới hoặc remote compute.

## Review và verification thực tế

| Check | Kết quả và giới hạn |
|---|---|
| Regression | 221 PASS / 5 opt-in SKIP, 399,77 s. Không bật real-model tests; ZIP duplicate warning là fixture cố ý. |
| Browser | 9 PASS, 1,4 phút, isolated fixture/assets; full corpus và selective repair/export/restore. `.last-run.json` passed, không failed tests. |
| Python | Ruff lint PASS; Ruff format 153 file PASS. |
| Frontend | Changed-file Prettier PASS; TypeScript noEmit và Vite build PASS. Build index/JS/CSS hash trùng artifact được browser kiểm thử. |
| Formatting debt | Full frontend Prettier báo 9 file cũ ngoài diff, giữ nguyên; không coi đây là full-format PASS. |
| Git/publication | `diff --check` PASS; Head và cả 7 commit patches không thấy token/key/credential URL qua pattern scan, không track audio/model/cache/SQLite/.env; ignore đã kiểm. |
| Migration | Chỉ thêm `voice_assets` với lock/backup; registry v3/production v2 giữ nguyên. Không destructive migration. |
| API/authorization | Local browser mutation policy và credential-filtered worker giữ nguyên; source/current SHA, same text/voice/reference kiểm trước apply. Remote authorization/import không bị nới lỏng. |
| Production read-only | Sáu HTTP GET app/config/project/Lab trả 200; 25 current audio hashes và 13 artifact ở 6 nhóm nghe đúng SHA. Không đổi dữ liệu để thử nghiệm. |

Giới hạn còn lại: browser dùng fixture, không chứng minh clone người thật; STT nhận dạng có sai số, cần review;
“hơ-n” chưa xác định decoder/codec hay stochastic realization qua API đang có. Đường dẫn Windows rất sâu vẫn
cần kiểm trên deployment target; test temp được đặt ngắn để tránh MAX_PATH. Không có model execution mới.

## Pilot V2 và storage

[Pilot V2 preparation](PILOT_V2_PREPARATION.vi.md) chứa link nghe candidate/pause và trình tự apply/export/restore.
Cả 6 nhóm đều chưa có Owner listening choice trong snapshot. Không apply candidate, tạo V2 hoặc đổi pause.
Mọi segment không lỗi sẽ dùng lại đúng WAV hiện có; export mới có UUID/history/timestamps/SRT riêng.

Baseline V2 cần reservation khoảng 97,37 MiB, còn cap khoảng 60,95 MiB; output thực tế cũng khoảng 64,50 MiB
chưa metadata. Vì vậy phải giải quyết budget trước export, ngay cả khi không sinh thêm TTS.
[Storage report](PHASE4_STORAGE_BUDGET.vi.md) phân biệt logical/allocated/hardlink/content copies, dự toán
10/60 phút/corpus và budget đề xuất. Đề xuất không tự thay ledger hoặc cap.

## Bảo toàn và evidence

SQLite backups dùng backup API + integrity check trước kiểm thử, tại thư mục evidence local.
Kết quả đối chiếu cuối: **1.780/1.780 WAV không đổi hash/size/mtime, 0 WAV mới; 0 row SQLite
thêm/sửa/xóa; integrity OK; .env và staging WIP giữ nguyên**. Không thay corpus/reference hoặc rating.
Preservation cuối đối chiếu toàn bộ WAV cũ, .env, staging WIP và từng row SQLite (bao gồm dictionary,
ratings, projects/versions/feedback). Chỉ disposable browser fixture của phiên được dừng sau xác minh PID/birth;
server nghe localhost 60815 của Owner được giữ nguyên.

Evidence local không publish: workspace parent `.local/voice-studio/phase4-consolidation-20261202/`.
Các file chính: `before-summary.json`, `database-backups/`, `regression.xml`, `regression.log`,
`browser-tests.log`, `browser-verified-results/.last-run.json`, `review-snapshot.json`,
`live-read-only-checks.json`, storage inventories và `after-summary.json`.
Không có WAV/SQLite/secrets được đưa vào tài liệu source hoặc commit.

## Những quyết định còn chờ

1. Owner duyệt phạm vi integration trước push/tạo PR; chưa merge/deploy main.
2. Owner nghe chọn/giữ baseline tại segments 12, 16, 19; xác nhận chính sách pause cho V2.
3. Owner duyệt storage budget riêng trước mọi thay đổi cap. Không xóa cache/audio/model để né giới hạn.
4. Custom voice cần audio có quyền clone và đủ RAM; commercial/training rights vẫn kiểm riêng.

Không GPU remote, training/fine-tuning, paid compute, model mới hoặc frontend expansion trong nhiệm vụ này.