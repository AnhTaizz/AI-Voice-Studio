# Phase 4B — Corpus Manager & Turbo Production Optimization

2026-12-01, Asia/Bangkok. Kế thừa `92da07e` trên `feature/vieneu-custom-voice`.
Main vẫn `0a6cf2c`. Không push/merge, remote GPU, training, paid compute hoặc model TTS mới.

## Kết quả để Owner dùng

- Corpus Manager nằm trong **Voice Library → My Voices → Voice Details**, không xây lại library.
  Mở **http://127.0.0.1:60815/voices**.
- A/B pause Ngọc Huyền: **http://127.0.0.1:60815/quality?run=20b2b655a23ad6db579abf236935fcb1**.
- Bốn mẫu sampling Ngọc Huyền mới: **http://127.0.0.1:60815/quality?run=3223e9a2c668a6e839ff8d73dc9573fb**.
- [Hướng dẫn thu âm/import](CUSTOM_VOICE_RECORDING_GUIDE.vi.md), có nút download trong UI.
- [Contract training tương lai](TRAINING_READINESS_CONTRACT.md). Chưa có training/adapter thực tế.

## A. Corpus Manager

Import tối đa 20 file mỗi lượt, xử lý tuần tự theo endpoint upload hiện có, 64 MiB/600 giây mỗi file.
Kết quả IMPORTED/DUPLICATE_SKIPPED/FAILED hiển thị riêng; một file lỗi không làm mất các file đã import.
Checksum raw trùng được trả về trước decode; normalized trùng được bỏ qua sau xác minh. Không xóa file
người dùng trên máy. Trùng audio đã gắn speaker khác bị chặn để tránh gán sai người nói.

Phân đoạn dùng RMS frame 20 ms, threshold/silence/min/max/padding hữu hạn, không ASR/VAD model.
Owner nghe, sửa start/end hoặc bỏ chọn đề xuất trước khi lưu. Forced-duration cuts có cảnh báo.
Có thể vẫn chọn biên thủ công. Boundary recut tạo WAV/clip mới; clip cũ superseded, giữ file và metadata
version. Snapshot cũ không đổi; UI cho xem lịch sử superseded và lọc language/style/review.

Transcript, language và style sửa thủ công; review gắn checksum audio, transcript hash và version.
Có nghe trực tiếp clip, xác nhận hoặc Reject. Speaker ID kế thừa hồ sơ một người nói; không có auto
speaker/language detection hay diarization. Chỉnh label/transcript phải review lại. Code ngôn ngữ generic;
corpus không đòi engine-specific phonemes, embeddings hoặc codec codes.

QC có duration, PCM/clipping, silence và energy/ZCR noise proxy. Noise là tín hiệu không chắc chắn,
không SNR, không tuyên bố audio sạch, không tự loại tiếng nói hoặc duyệt transcript. Không denoise/gain,
đổi pitch/tốc độ hoặc sửa raw. Những giới hạn này hiển thị trong metadata/UI.

Thống kê có total/QC-pass duration, approved clip total và approved unique duration, clips/transcripts/
reviews/references. Unique duration hợp các khoảng chồng lấn theo recording gốc, tránh đếm trùng.
QC kỹ thuật, corpus review, training readiness và production voice approval vẫn là các trạng thái khác nhau.

## Snapshot và portable export

Giữ nguyên snapshot inventory v1. Nút reviewed-only tạo snapshot v2 engine-independent chỉ từ clip có
review hợp lệ, không lấy clip superseded/rejected. Export từ snapshot chứa clip chưa duyệt bị từ chối.
ZIP gồm `manifest.json`, `metadata.jsonl` UTF-8 và `audio/<sha256>.wav`; UI hiển thị SHA-256 ZIP.
Mọi WAV và snapshot được kiểm checksum trước export/download, lặp export giữ nguyên artifact đã commit.
Tamper manifest/WAV/ZIP bị chặn. Có thể dùng JSONL/manifest cho bước chuyển đổi trainer sau này.

Split cố định theo raw recording SHA, unite recordings có exact clip PCM trùng nhau; clip chồng lấn
không sang nhiều split. Exact audio+labels trùng chỉ export một row; labels mâu thuẫn yêu cầu review.
Ít hơn ba source groups thì validation/test để trống và báo INSUFFICIENT_INDEPENDENT_SOURCES.
Recording-session correlations còn cần Owner xem xét; không giả định các recording độc lập thống kê.

Export giới hạn 256 MiB/1000 clip mỗi snapshot portable; metadata guard hiện có 4 MiB/profile và các
storage guards vẫn giữ nguyên. Cần chia snapshot/phạm vi phù hợp khi corpus lớn; không tăng cap ngầm.
Download là thao tác local, không upload dữ liệu. Rights vẫn PENDING; `training_authorized=false`,
`training_ready=false`. Có contract cho corpus/split/model/config/LoRA/checkpoint/evaluation, chưa có trainer.

## B. Custom voice readiness và remote enrollment

Live corpus lúc bắt đầu: 0 hồ sơ custom/0 recording có quyền. Vì vậy **BLOCKED_INPUT** cho custom human
voice; không lấy preset, YouTube hay giọng người khác để lấp input. Bốn asset enrollment Phase 4A.1 được
kế thừa, không tải/cài lại. Hướng dẫn Owner thu reference 3–8 giây và corpus 3–15 giây đã có trong UI/docs.

Guard enrollment vẫn 3 GiB available; Turbo synthesis vẫn 2 GiB. Lúc đầu available 1691631616 bytes.
Khi local batch đủ RAM, available trước worker là 3159179264 bytes: đủ Turbo nhưng vẫn thấp hơn guard
3 GiB enrollment. Không hạ guard hoặc đóng Owner apps. Không có custom embedding/preview/consistency
người thật để báo PASS. Corpus kỹ thuật sử dụng nonhuman fixtures trong vùng test tách biệt.

Khảo sát upstream pinned `2e3532fd65c00fc1862cf8ba89f309899453b4f7` có `encode_reference` trả embedding/codes,
nhưng portable/GPU transport hiện tại chỉ có manifest/preset/model allowlist, chưa nhận recording consented,
speaker encoder/encoder codec và artifact enrollment JSON. Có thể tái dùng authorization/reservation,
checksum/receipt và collection lifecycle sau khi bổ sung contract, nhưng chưa phải chức năng đã tích hợp.
Một phiên tương lai phải bind đúng reference SHA, quyền upload/clone, job/model/dependency/notebook hash,
quota free-only, safe loader và explicit Owner authorization. Không tạo hoặc dispatch notebook ở Phase 4B.

## Khảo sát STT

Không cài Whisper/faster-whisper/CTranslate2/PyAV hoặc tải STT weights. Cả app và engine env hiện không
có những package này. Giữ nguyên dependency locks và engine `vieneu==3.8.5`/ONNX Runtime 1.32.0/NumPy 2.4.6.

- faster-whisper audit revision `6cb639e70786aea42b9233006ae60eaf07190bdb`: MIT code, Python >=3.9,
  CPU int8 được upstream hỗ trợ. Upstream CPU small-model benchmark khoảng 1477 MB RAM; đây không phải
  phép đo trên máy Owner. Batch cần nhiều RAM hơn. GPU cần CTranslate2/CUDA/cuDNN tương thích.
- Whisper audit revision `86098128c0b4f24f0e2aa2994de830614b474227`: code/weights MIT theo upstream;
  có rủi ro hallucination và sai khác theo ngôn ngữ. Không dùng ASR làm ground truth hoặc tự duyệt.
- Chưa xác minh một closure Windows/Python 3.11 có URL/SHA, weights/revision/safe loader, transitive
  licenses, storage/memory guard và import/inference thực tế cho STT. Trạng thái **NOT_INTEGRATED**,
  không phải compatibility PASS. Nếu triển khai sau, dùng env/model residency riêng; không sửa env Turbo.

Nguồn sơ cấp: [faster-whisper README](https://github.com/SYSTRAN/faster-whisper/blob/6cb639e70786aea42b9233006ae60eaf07190bdb/README.md),
[license](https://github.com/SYSTRAN/faster-whisper/blob/6cb639e70786aea42b9233006ae60eaf07190bdb/LICENSE),
[Whisper README](https://github.com/openai/whisper/blob/86098128c0b4f24f0e2aa2994de830614b474227/README.md),
[model card](https://github.com/openai/whisper/blob/86098128c0b4f24f0e2aa2994de830614b474227/model-card.md).

## C. Turbo optimization có kiểm soát

Inventory hiện có: 25 Turbo presets, 11 có metadata female. Tập trung Ngọc Huyền theo lựa chọn nghe trước
của Owner; không xếp hạng các giọng chỉ từ metadata. Model revision, SDK, FP32 CPU/codec và voice identity
không thay đổi. Không pitch-shift, time-stretch hoặc quảng cáo emotion control.

Audit actual worker/SDK xác nhận: outer segmentation của workspace và inner normalization/chunking
(max_chars 140 mặc định) là hai tầng. SDK thêm gap nội bộ; legacy export lại thêm pause cố định ở biên.
Adaptive assembly đo trailing/leading silence rồi chỉ thêm phần còn thiếu. Nó không xóa raw PCM hoặc
bảo đảm giảm mọi pause nội bộ; không tự sửa default policy.

Sampling thực sự hỗ trợ temperature, top_k, top_p, max_new_frames và repetition_penalty, trong bounds
`quality_settings.py` hiện có. Không hỗ trợ seed/speed/emotion qua adapter. Style argument của SDK bị
ignore; style corpus là label của audio. Voice Director chỉ hiện thực các điều khiển đã hỗ trợ (pause,
segmentation/punctuation theo plan bound nguồn), unsupported emotion/style không trở thành tính năng.
Pronunciation dictionary cũ giữ nguyên; phải preview/duyệt tên riêng trước áp dụng, không tự tạo rule.

### Pause A/B: cùng raw audio, không inference mới

Source là baseline Ngọc Huyền storytelling đã có, 6 segments; clone vào project nghiên cứu mới.
A: legacy fixed pause, **86,91 s**, SHA `e387690ad0319b8160004687f3ed510d951275b880be477b8a2ef63b95c081ba`.
B: adaptive measured pause, **86,22 s**, SHA `c8ab4c29a8d747d0f276568d4feab4c2a8f250a08fbea7d4c9dc5f33d95ea3e9`.
Cả hai QC kỹ thuật PASS; original segments/baseline giữ nguyên. Chênh 0,69 s không phải chứng nhận B hay hơn.
Inference/load mới bằng 0, RTF không áp dụng; RAM trong source generation metrics là lịch sử, không phải
peak mới của assembly. Owner nghe chọn; chưa lưu preference hoặc thay default.

### Sampling: 4 WAV mới, một model load

Corpus tự viết, cùng text và Ngọc Huyền. Portable runner hiện có, CPU FP32, mỗi item một attempt,
lưu WAV/receipt ngay; native import qua ProductionService finalization + Workspace segment versions,
sau đó export vào Quality Lab. Không ghi global synthesis cache, không thay baseline.

| Mẫu | Thay đổi so với default | Audio | Inference | RTF |
|---|---|---:|---:|---:|
| default | Không | 4,32 s | 7,691 s | 1,780 |
| temperature-0.70 | Chỉ temperature 0,8 → 0,7 | 4,40 s | 7,074 s | 1,608 |
| repetition-1.10 | Chỉ repetition penalty 1,2 → 1,1 | 4,40 s | 7,127 s | 1,620 |
| default-repeat | Không; kiểm độ dao động stochastic | 4,48 s | 7,006 s | 1,564 |

Model load **5,247 s**, worker wall **35,450 s**, total raw audio **17,60 s**, RTF gộp inference **1,642**.
Sampled worker-tree peak RAM **1373237248 bytes (~1,28 GiB)**. GPU false, VRAM 0, provider fee 0.
Có một cold sample và ba warm samples nhưng parameters/audio duration khác nhau; không coi đây là
benchmark tốc độ kiểm soát hoàn toàn hoặc proof consistency dài hạn. Default-repeat khác hash là dự kiến.
Không tự chọn sampling winner. Đây là preset inference, không phải custom voice validation.

## Validation và bảo toàn

Full regression: **213 PASS, 5 opt-in skipped**, 359,66 s (final run; previous run 391,79 s). Actual CPU batch là evidence riêng, không biến
các skipped tests thành PASS. Browser workflow mới kiểm upload nhiều file/trùng, editable boundaries,
review, checksum ZIP, history và reload; các browser regressions cũ được giữ. Lint/typecheck/build và
final browser/preservation summary is recorded in the sanitized evidence below.

Baseline đầu phiên **1606 WAV paths**, gồm toàn bộ 1534 WAV lịch sử và các audio/bản sao tích lũy trước.
Backup SQLite trước thao tác. Không schema migration, không reset/force push, không sửa .env/staging,
ratings/dictionary/feedback hoặc baseline source. Chỉ thêm local studies/projects/jobs/audio được mô tả.
Private evidence nằm tại `.local/voice-studio/phase4b-20261201/`; chỉ sanitized metadata vào Git.

## Giới hạn còn lại

Custom human voice BLOCKED_INPUT; enrollment cần đủ 3 GiB available tại thời điểm chạy. STT chưa tích hợp.
Noise/segmentation không phải mô hình hiểu lời nói. Session grouping và quyền training/commercial còn
PENDING. GPU custom enrollment NOT_INTEGRATED, training NOT_RUN. Chưa có Owner listening approval,
long-form consistency proof hoặc winner. Qwen ARCHIVED/NOT_SELECTED; VoxCPM2 DEFERRED.

Final validation: **8 browser PASS** (including the new end-to-end corpus workflow), Ruff lint/format,
changed-file Prettier, TypeScript and build PASS. Live read-only browser verified all six WAV checksums,
playback, blind/reveal UI, 37 presets and recording-guide download; no feedback/preference was written.
Preservation: **1640 WAV paths**, **0/1606 old paths changed/missing**, .env/staging match; SQLite
integrity ok, no existing database rows changed/deleted. Append-only additions: 6 projects, 2 studies,
1 task, 4 jobs/attempts. Existing ratings/dictionary/feedback and source baseline remain intact.
See [sanitized evidence](evidence/corpus-phase4b/validation.json).
Reviewed snapshots support an optional selected subset; other clip reviews remain unchanged.
