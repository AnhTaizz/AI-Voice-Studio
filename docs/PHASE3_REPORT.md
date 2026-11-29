# Phase 3 — Voice Production MVP

Ngày báo cáo: 2026-11-28 (Asia/Bangkok).

**P0 Production MVP: Engineering PASS. Phạm vi Phase 3 mở rộng: Engineering PARTIAL.**
**Voice Quality Approval Pending. Production Readiness Pending.**

Owner có thể mở app, chọn voice, import script dài, generate nhiều segment, nghe từng đoạn, sửa riêng một
đoạn, regenerate, resume và export WAV/SRT. Các đường đi này có kiểm thử logic và callback thật.
Không báo toàn bộ UI browser E2E PASS: browser access host unavailable. MP3, resampling và loudness
normalization tùy chọn chưa được triển khai/cấu hình. Không suy diễn pilot thành production 60 phút.

## Milestone và kiến trúc

| Milestone | Trạng thái thực tế |
|---|---|
| 3.1 Workspace | PASS: ID ổn định, SQLite schema 1 riêng, snapshot/config/history; registry v3 giữ nguyên |
| 3.2 Import/segmentation/edit | PASS core: TXT UTF-8, Markdown literal, Unicode, câu/từ, split/merge, giữ original import |
| 3.3 Dictionary | PASS: Global < Channel < Project, NFC, boundary-aware, một lượt, enable/edit/delete; explicit reapply |
| 3.4–3.5 Generation/incremental/cache | PASS: reuse core, persist job ID, old audio/version retention, regenerate bypass qua retry, no auto retry |
| 3.6 Basic QC | PASS basic: PCM16/frames/rate/mono/checksum, clipping/quiet/volume warnings; NaN/Inf bị loại bởi PCM16 contract; không semantic QC |
| 3.7 Assembly/export | PASS native WAV + segment SRT/timestamps/bundle; PARTIAL optional MP3/resampling/normalization |
| 3.8 UI | Callback/API workflow PASS; browser E2E BLOCKED; advanced polish/keyboard/waveform deferred |
| 3.9 Profiles | PASS minimal: native params, voice/engine/pause snapshot, không tự chọn voice chính thức |
| 3.10 Recovery | PASS scoped: safe-boundary cancellation/interruption; real inherited worker/app crash tests; three attempts/manual retry |
| 3.11 Pilot | PASS actual audio/artifacts; medium 155.47 s, long 675.646 s; Owner nghe duyệt pending |

Giữ modular monolith/Gradio và engine/provider abstractions. Không copy engine core, đổi identity hoặc
fallback model. Workspace gọi ProductionService theo segment; artifact identifiers tương đối theo assets,
không dùng Windows absolute path làm identity duy nhất. [ADRs 0018–0019](PHASE3_DECISIONS.md).

SQLite: generation registry vẫn v3, production DB mới schema 1. Backup registry trước deployment;
migration workspace tương lai dùng SQLite backup API trước thay schema, unknown version fail. Tests xác minh
backup/migration và registry cũ không đổi. Source baseline main chưa có commit; các untracked files có trước
được giữ, không reset/clean/commit/push/merge. Bản gốc thay đổi lưu ngoài Git ở evidence/phase3/before/source.

3 engine thực vẫn READY, 37/37 preview còn hợp lệ: Nano 11, Turbo 25, Piper 1. Không sinh lại thư viện.
Owner ratings trong live registry: 0; không có điểm/approval do automation chèn.
Piper thương mại vẫn NOT_CLEARED. Software/weights/data/voice rights tách riêng; export ghi trạng thái
chưa được cấp commercial clearance, kể cả khi Owner approve đoạn về mặt nghe.

## Benchmark thực tế

Nội dung tự soạn; một preset Nano Mỹ Duyên chưa được Owner duyệt. Native 24 kHz PCM16 mono, CPU 2 thread,
seed 0, speed 1, pause .2 s. Không warm worker retention: mỗi fresh request nạp model mới; OS cache không purge.
Warm inference: **N/A**, không giả lập số đo. RTF không đánh giá naturalness, pronunciation hoặc completeness.

| Test | Segments | Audio gồm pause (s) | Wall gồm export (s) | Load median/fresh (s) | Fresh inference tổng (s) | Fresh inference-only RTF | E2E RTF | Max worker-tree MiB | Cache hits |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A-short | 1 | 16.930 | 12.72 | 1.393 | 6.477 | 0.383 | 0.751 | 457.4 | 0 |
| B-medium | 13 | 245.016 | 174.08 | 1.477 | 92.574 | 0.382 | 0.710 | 461.3 | 0 |
| B-targeted | 8 | 155.470 | 111.05 | 1.495 | 58.243 | 0.378 | 0.714 | 464.6 | 0 |
| C-long | 35 | 675.646 | 461.00 | 1.495 | 237.423 | 0.363 | 0.682 | 458.4 | 1 |

Fresh inference-only RTF loại cả thời gian lẫn duration của cache hits; E2E RTF dùng toàn bộ output có pause.
Benchmark JSON gốc lưu cả contribution RTF trên toàn bộ speech; [performance-summary](evidence/phase3/performance-summary.json)
ghi cách tính fresh đúng ở trên. Worker-tree RSS lấy mẫu 50 ms, gồm launcher; OS peak có riêng trong jobs.
Peak VRAM riêng model không được lấy mẫu độc lập ở Phase 3. CPUExecutionProvider không cấp buffer GPU;
GPU snapshot hậu kiểm: `name, memory.total [MiB], memory.used [MiB] / NVIDIA GeForce RTX 3050 Laptop GPU, 4096 MiB, 0 MiB`. Không coi snapshot này là peak VRAM.
Máy đo: `12th Gen Intel(R) Core(TM) i5-12450H`, RAM 15.71 GiB.

B medium ban đầu 245.016 s vượt mục tiêu 2–3 phút, giữ nguyên và bổ sung B-targeted đạt 155.47 s.
C long mục tiêu 5–10 phút nhưng thực tế **675.646 s = 11 phút 15.646 s**, là file dài nhất đã sinh/ghép.
Không giảm thời lượng báo cáo để ép khớp mục tiêu. Sau sửa 2 segment, bản export mới dài 646.976 s;
33 segment còn lại giữ nguyên checksum/mtime và job ID, bản export trước vẫn còn nguyên.
Không có benchmark dài trên toàn bộ 37 preset và không kiểm chứng 30–60 phút.

## Recovery và bằng chứng

- Test D: đúng 2 job mới cho 2 segment sửa, 33 audio không đổi. Chỉ invalidate segment bị sửa và bản ghép/timestamps.
- Test E: đóng iterator tại ranh giới segment, reopen service/workspace, đối soát rồi explicit resume;
  job đầu được tái sử dụng, không mất/bỏ sót segment. Đây là fault injection tại safe boundary, không giả
  nhận là kill giữa sampling của production pilot. Tests real kế thừa vẫn kill worker/app khi Nano đang chạy.
- Duplicate request có production OS lease và job claim/idempotency. Cancel flag bền vững, STOP_REQUESTED
  cho đến ranh giới; không báo cancel ngay khi worker còn chạy. Đóng trình duyệt không tự hủy app-owned work.
- Regenerate lỗi giữ bản audio tốt cũ; failed replacement không được export như nội dung mới. Receipt/hash,
  missing/truncated/corrupt audio/cache, resource blocks và max 3 attempts có regression/fault tests.
- Full gate cuối: **99 passed, 0 skipped**, 0 failures/errors. Baseline trước code: 87 PASS.
  [Final JUnit](evidence/phase3/final/pytest.xml), [logs/gate](evidence/phase3/final/quality-gate.json).
- Lint/formatter, dependency integrity 58/82/7 package environments PASS. Không cài dependency/model mới.
- [UI callback evidence](evidence/phase3/ui-callbacks.json): preview thực, create/generate/playable file,
  edit/regenerate riêng đoạn, giữ các job khác, export, mở lại project qua service mới và UI callback.
  Chưa có browser E2E vì tool báo browser access host unavailable; Owner cần kiểm tra bố cục/click/audio playback
  bằng trình duyệt thật. Không dùng HTML/source inspection để gắn nhãn UI E2E PASS.
- [Audit](evidence/phase3/final-audit.json): 102 file WAV có trước checkpoint Phase 3
  (canonical outputs/<job_id>/narration.wav trước deployment) giữ nguyên SHA/mtime; không phải số production khác nhau.
  Mutable cache nằm ngoài snapshot bảo toàn này; cache integrity/reuse có regression riêng. Không dùng
  cache thay cho bằng chứng bảo toàn audio job gốc. Export checksums,
  segment timestamps, model health và 37 preview đều kiểm tra lại. Không còn generation job RUNNING.

QC PASS chỉ là kỹ thuật. Warnings về clipping/quiet/volume không tự retry hoặc auto approve. Semantic cutoff,
omission/repetition/timbre/naturalness chưa được máy xác minh; ASR/alignment deferred, không tải thêm model.

## Dung lượng và đường dẫn

Assets 3.869 GiB logical. Phase 3 phát sinh 0.326 / 3 GiB.
E còn 31.31 GiB, reserve >=10 GiB; overall <=25 GiB. Snapshot tại audit, không phải
physical hardlink allocation. Deadline generation tự động 6 giờ được lưu trong state/phase3-budget.json;
requests vẫn timeout 180 s, không bỏ guard, không training/remote/API trả phí/power configuration changes.

UI chính: http://127.0.0.1:7860; `scripts/Start-Studio.ps1` giữ compatibility. Server kiểm thử ở 7862 được
đóng khi bàn giao. [USER_GUIDE tiếng Việt](USER_GUIDE.md). Scripts/baseline/budget/evidence nằm ngoài weights.
Production database: `AVS_ASSETS_DIR/state/production.sqlite3`.
Benchmark checkpoint: `E:\AI-Content-Studio\AI-Assets\voice-studio\evidence\phase3\benchmark.json`.

- A-short: `E:\AI-Content-Studio\AI-Assets\voice-studio\productions\c489513558694681b6dd54d2fe79f1c1\exports\8fc15bed72fb418f90eb3b11b64fc125`.
- B-medium: `E:\AI-Content-Studio\AI-Assets\voice-studio\productions\0ff4d1d7fa414920a15c692663696ede\exports\eab57451296c4f21a20050e709c52c1e`.
- C-long: `E:\AI-Content-Studio\AI-Assets\voice-studio\productions\c78dd11ffe0c44159d64dcba5b31b812\exports\d20bf9dae9134542bb360d1b270d4d81`.
- D-incremental: `E:\AI-Content-Studio\AI-Assets\voice-studio\productions\c78dd11ffe0c44159d64dcba5b31b812\exports\b4ee1e49538746fe845168232ad29621`.
- E-interruption: `E:\AI-Content-Studio\AI-Assets\voice-studio\productions\9cc6b96254b84d4ca8f26ee527eabf78\exports\bd50a33fda63487ca95a471a7047d754`.
- B-targeted: `E:\AI-Content-Studio\AI-Assets\voice-studio\productions\59746caa893f41e6a708feb0b73b1dfa\exports\79f9865c853441bb9b6d44dbe23dff94`.

## Blockers / công việc còn lại / Phase 3B

- Browser automation host unavailable: callback/API tests đã làm; Owner kiểm tra browser UI thực và nghe.
- MP3 encoder chưa cấu hình; không cài thêm encoder. Resampling/loudness normalization/advanced UI còn deferred.
- Chưa independently sample peak VRAM tại Phase 3. CPU backend, không nạp GPU model.
- Chất lượng 37 preset và mọi production chờ Owner; Piper voice commercial identity chưa xác minh.
- Pilot mới 11 phút, chưa production 60 phút hoặc power-loss/filesystem-failure proof.

Owner chọn favorites sau khi nghe, thử workflow hằng ngày và review tên Nhật/số/đơn vị, thiếu/lặp từ,
ngắt câu và consistency giữa segment. Tiếp theo ưu tiên hoàn thiện browser E2E, output processing/versioned
normalization và UI polish trước long-form 30–60 phút. Phase 3B chỉ thiết kế/triển khai remote sau phê duyệt
riêng, giữ serialized job/artifact/model identity, quota/cost observability và không paid fallback.
Không có Kaggle/Colab/Modal/remote calls trong phiên này.
