# Kế hoạch tích hợp Phase 4A–4C.2 — RELEASE PR, CHƯA MERGE

Ngày kiểm tra: 2026-12-02 (Asia/Bangkok). Nhánh local: `integration/voice-phase4-stable-20261202`.
Base main: `0a6cf2ca2cc5320a77efb1d275ca70dd02eda36b`.
Source head được kiểm thử: `3a7a586df9178563fea22e5833cf319692534508`.
Checkpoint consolidation `5bff386` chỉ thêm tài liệu. Release tiếp theo thêm guard grant ADR 0043 và guide; không đổi implementation/default TTS. Kết quả release mới trong PHASE4_INTEGRATION_RELEASE.vi.md.
Owner đã cho phép push và mở PR trong Phase 4 Integration Release; chưa cho phép merge. Main và nhánh feature giữ nguyên. Release thêm ADR 0043 cho budget và cập nhật hướng dẫn, không đổi TTS defaults.

## Phạm vi và ancestry

Main là ancestor của source head. Bảy commit tuyến tính; diff nguồn so với main gồm 68 file,
9.680 dòng thêm / 24 dòng xóa. Không cherry-pick rời các lớp registry/corpus/task/repair phụ thuộc nhau.

| Commit | Nội dung | Phân loại và giới hạn nghiệm thu |
|---|---|---|
| `118f418` | Consent, custom reference/corpus, immutable metadata | Workflow ổn định; clone người thật chưa xác minh |
| `21a1f83` | Bảo toàn Phase 4A, nhãn Voice Library | Ổn định |
| `92da07e` | Enrollment/cache/default/reference versions, batch preview | Workflow ổn định; encoder cần 3 GiB RAM, thiếu audio được phép clone |
| `2198017` | Corpus Manager, QC/review/snapshot/export, Turbo studies | Quản lý corpus ổn định; sampling/pause studies chỉ để nghe |
| `478696d` | STT local, review-safe tasks/cache, long-form/cache preservation | CPU INT8 đã chạy thật; transcript phải sửa/duyệt; GPU STT chưa tích hợp |
| `8a271e9` | Pause A/B, advisory checker, timestamp marks | Feedback ổn định; semantic pause/segmentation là thử nghiệm opt-in |
| `3a7a586` | Complete candidates, Owner-gated apply/restore/export | Workflow ổn định qua browser; hiệu quả sửa vấp chờ Owner nghe |

Đề xuất review toàn chuỗi với ranh giới trên: merge code workflow không đồng nghĩa nghiệm thu clone,
độ tự nhiên hoặc commercial/training rights. Không tự bỏ gate để làm các hạng mục chưa nghiệm thu khả dụng.
Nếu Owner yêu cầu loại cả source thử nghiệm khỏi PR, cần tách lại diff và kiểm thử dependency; nhánh hiện tại
chưa thực hiện việc đó. Không đưa bất cứ nghiên cứu Qwen/VoxCPM2 nào vào production.

## Kết quả review trọng điểm

| Khu vực | Kết luận |
|---|---|
| Migration | `voice_assets(id,payload)` là bảng mở rộng cộng thêm, dưới lock, có SQLite backup trước tạo. Registry schema 3 và production schema 2 giữ nguyên; không DROP/ALTER/reset. `studio_quality_state` đã tồn tại ở main; extension version 1 vẫn được kiểm tra. |
| Voice Registry | Quyền lưu corpus, clone, reference enrollment, Owner listening và production approval tách riêng. Preview không tự cấp quyền production; reference/model/checksum tham gia identity/cache. Không tự chuyển preset thành dataset training. |
| Corpus | Raw audio giữ nguyên; bounded import/format/path/QC, checksum dedup, immutable recut/snapshot. Export đòi transcript và quyền được duyệt; grouped source split tránh leakage; đa ngôn ngữ/engine trong metadata. |
| STT | Một engine faster-whisper Base CPU INT8 offline; lock URL/SHA, model/source hashes, isolated worker, 2 GiB guard. Resume giữ receipt/cache; CAS không đè transcript manual/approved/concurrent. ASR/timestamps không phải ground truth hoặc forced alignment. |
| Speech Repair | Explicit nghe chọn rồi apply riêng; kiểm source/current SHA, exact text, voice/model/reference. Chỉ đổi một segment; giữ versions/exports khác; review về NEEDS_REVIEW; export sau tính lại SRT. Rollback được kiểm thử. |
| Credentials/authorization | Worker environment lọc credentials, local mutation theo browser header/origin; không thêm quyền remote dispatch. Recovery bỏ qua remote pending chưa claim. Không thay credential, quota hay remote authorization lifecycle. |
| Artifacts/API | Tiếp tục `/api/v1` local app; bounded IDs/files, containment/SHA và artifact provenance. Các routes mới thuộc contract nội bộ, chưa phải API tích hợp Phase 9 ổn định cho bên ngoài. Không thay stable remote artifact import contract. |
| Production baseline | Native PCM/cache cũ được giữ khi regenerate. Không đổi pause default hoặc temperature thành 0,70. Không chọn winner, tạo V2 hoặc production approval trong consolidation. |

## Verification và publication

- Lượt chạy lại tại đúng source head: **221 PASS / 5 opt-in SKIP**, 399,77 s. Warning duy nhất là ZIP
  duplicate-name fixture cố ý kiểm tra từ chối bundle. Đây không phải lần chạy lại real model.
- **9 browser PASS**, 1,4 phút trên disposable assets/fixture, Edge headless; có upload/corpus review/export,
  feedback, selective replacement/export/restore và multi-tab. Không chạy browser tests trên database production.
- Ruff lint/format PASS (153 file), changed frontend Prettier PASS, TypeScript và Vite build PASS.
  Full frontend formatting còn 9 file cũ ngoài diff; không sửa lan scope hoặc tuyên bố toàn bộ Prettier PASS.
- `git diff --check` PASS. Pattern scan source head và cả 7 commit patches không thấy token/key/credential URL; tracked-file scan
  không thấy WAV, SQLite, model, environment, cache, `.env`, corpus riêng hoặc artifact ZIP. Pattern scan không
  thay thế review credential flows. Ignore `.env`, assets/audio/cache/db/model/environment được xác minh.
- Các head research Qwen/Phase 3C/VoxCPM2 không là ancestor của integration source head. Không có source
  runner Qwen/VoxCPM2 trong range. Qwen ARCHIVED/NOT_SELECTED; VoxCPM2 DEFERRED.
- Evidence local (không publish): `.local/voice-studio/phase4-consolidation-20261202/` ở workspace parent;
  `regression.xml`, `browser-tests.log`, `review-snapshot.json`, storage inventory và preservation summaries.

## PR dự kiến và các bước còn lại

Tiêu đề: **Consolidate Phase 4 corpus, local STT and Owner-gated Turbo speech repair**.
Base `main`; compare `integration/voice-phase4-stable-20261202`. Nội dung PR:

> Add consent-aware voice/corpus workflows, pinned local CPU transcription and explicit segment repair with
> immutable history and timestamp/SRT re-export. Preserve current Turbo defaults and original audio.
> Custom human voice validation and naturalness acceptance remain pending; pause/sampling are opt-in studies.
> Validation: 221 offline passed, 5 opt-in skipped; 9 isolated browser passed; lint/type/build passed.
> No research model integration, model/audio/database artifacts, remote execution or training.

1. Owner đã duyệt push integration branch và tạo PR, chưa merge. Rà soát cuối đúng base/head và checks trước publish.
2. Khi được phép: kiểm full base/head mới, diff gồm tài liệu consolidation, secrets/ignore và CI/review.
   Không dùng SHA rút gọn làm điều kiện duy nhất. Nếu source thay đổi, chạy lại checks bị ảnh hưởng.
3. Trước deploy: backup SQLite bằng backup API + integrity check; hash inventory audio/reviews/dictionary/.env;
   giữ staging WIP. Không copy đè assets hoặc migration production để thử nghiệm.
4. Sau PR được Owner duyệt/merge: xác minh ancestry và sync canonical bằng fast-forward; không reset/force.
   Dừng đúng server/worker do phiên quản lý qua PID/birth; không đóng ứng dụng Owner; giữ WIP trước checkout.
5. Khởi động main mới, kiểm library/corpus/old data, audio versions/feedback, STT absent-runtime handling,
   export và restore. Không tự chạy model/download chỉ vì mở giao diện.

## Readiness

**RELEASE_PR_PREPARED** cho source/workflow trong phạm vi đã kiểm thử. PR là bước chờ Owner review; không tự merge.
Owner acceptance, custom-human enrollment, commercial rights và sustained 60-minute production chưa đạt.
Grant thêm 4 GiB đã được kích hoạt; historical ledgers giữ nguyên, >=10 GiB disk reserve và finite ceiling vẫn áp dụng. V2 còn chờ lựa chọn Owner. Kết quả release mới tại PHASE4_INTEGRATION_RELEASE.vi.md.
Xem [báo cáo consolidation](PHASE4_STABLE_CONSOLIDATION.vi.md), [storage](PHASE4_STORAGE_BUDGET.vi.md)
và [quy trình Pilot V2](PILOT_V2_PREPARATION.vi.md).