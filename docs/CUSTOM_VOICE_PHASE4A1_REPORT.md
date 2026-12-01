# Phase 4A.1 — Custom Voice Enrollment

Ngày 2026-12-01, Asia/Bangkok. Branch `feature/vieneu-custom-voice`, kế thừa `21a1f83`.
Canonical main vẫn `0a6cf2c`; không push, merge, remote GPU, training hoặc paid compute.

## Kết quả và giới hạn xác minh

Workflow enrollment đã hoàn thiện trên Voice Library hiện có. Bốn asset được cài đúng pin,
SDK CPU import PASS, cache/reload/default reference và production approval được kiểm tra bằng fixture.
**Chưa sinh custom voice người thật**: Owner chưa có recording được cấp quyền (**BLOCKED_INPUT**).
Thử encoder bằng tín hiệu tổng hợp bị guard chặn trước khi load model (**BLOCKED_RESOURCE**).
Không dùng preset audio làm dataset, không giả lập kết quả clone, không tự duyệt production.

Mở trực tiếp: **http://127.0.0.1:60815/voices**.
Quality Lab cũ vẫn ở **http://127.0.0.1:54525/quality**; không thay runtime R4 hoặc feedback cũ.
Qwen ARCHIVED / NOT_SELECTED; VoxCPM2 DEFERRED.

## Assets, provenance và storage

Giữ nguyên SDK `vieneu==3.8.5`, base ONNX FP32 và dependency lock. Installer tái sử dụng
`model_manager.install_bundle` với đúng allowlist bốn file, kiểm tra source/revision/size/SHA-256,
resume và commit file atomically. GET config/inference không tự download. Không có model mới khác.

| File | Bytes | SHA-256 |
|---|---:|---|
| denoiser.onnx | 42661414 | b7621953291cfe05e695a9c0ff4255aa2f93239fc17c26627e18b7b6b8f72f0b |
| speaker_encoder.onnx | 28303423 | a6ac6a63997761ae2997373e2ee1c47040854b4b759ea41ec48e4e42df0f4d73 |
| codec/moss_audio_tokenizer_encode.onnx | 815775 | eadea4a645abdcf98714c7aead122ee2ce7da6e080f9f80b977cd1ca8e19473a |
| codec/moss_audio_tokenizer_encode.data | 44507136 | aa751265b2bab2887eac224484546b194875aa7494b607115439b3dc6b228a2c |

Base source/revision: `pnnbao-ump/VieNeu-TTS-v3-Turbo@61b85e3d937fbbacb387714180e8182823512523`.
Codec source/revision: `OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX@ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae`.
Official Hub metadata đối chiếu đủ bốn file. Hai pinned model cards ghi Apache-2.0; điều này
không cấp quyền danh tính người nói. Quyền thương mại/training của custom voice giữ PENDING.

- [Pinned base card](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo/blob/61b85e3d937fbbacb387714180e8182823512523/README.md).
- [Pinned codec card](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX/blob/ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae/README.md).

Download 116287748 bytes (110,9 MiB), 27,078 s. Assets logical sau cài 6390987052 bytes;
free disk 21142396928 bytes. Preflight có headroom 8 MiB; qua cap tổng 25 GiB, free floor 10 GiB,
Phase 2 growth 5 GiB và Phase 3 growth 3 GiB. Toàn bộ file kiểm tra lại checksum sau tải.
Lưu ở external assets `models/vieneu-turbo-reference-assets/<base revision>/`, ngoài Git.
Không pickle, không trust_remote_code, không nâng SDK hoặc tải thêm model.

## Backend và cache

Adapter dùng API thật `OnnxV3LiteEngine.prepare_reference(ref_audio, denoise=False,
use_ref_codes=True, max_seconds=8.0)`; speaker encoder/codec encoder trỏ tới các asset đã pin.
Sáu file source SDK được kiểm hash trước enrollment. Reference 3–8 giây có checksum và version riêng;
không truncate nguồn dài một cách ngầm định. Denoiser được xác minh/cài nhưng xử lý denoise không bật.

Embedding 192 chiều hữu hạn và codes `(T,16)`, `T<=100`, integer `[0,1024)`, được lưu numeric JSON
có digest. Cache gắn voice/reference SHA, version, model revision, runtime fingerprint và config hash.
Reload cache hợp lệ không encode lại; sửa checksum/identity bị từ chối. Tests kiểm cả RAM refusal
trước khi worker được gọi. Không đăng ký một technical fixture vào live Voice Registry.

Batch preview tối đa bốn câu dùng worker benchmark có sẵn: model load một lần, từng WAV/receipt
được lưu trước mẫu tiếp theo, sau đó qua ProductionService finalization. Mẫu thành công được giữ nếu
mẫu sau lỗi; startup có thể recover artifact job. Không tạo resident daemon hoặc benchmark framework.
Batch inference thực tế và so sánh hai reference người thật chưa được xác minh do thiếu input/RAM.

| Runtime | Hỗ trợ hiện có | Bằng chứng thực tế trong Phase 4A.1 |
|---|---|---|
| CPU ONNX | Enrollment và synthesis bằng reference numeric cache | Assets VERIFIED, SDK IMPORT PASS; encoder/model enrollment chưa chạy |
| CPU Turbo preset | Adapter hiện tại, không fallback | WAV smoke PASS, 48 kHz mono, 2,24 giây |
| GPU PyTorch custom reference | Chưa tích hợp custom reference transport | NOT_INTEGRATED / NOT_TESTED; không dispatch |

CPU import: ONNX Runtime 1.32.0, NumPy 2.4.6, soxr 1.1.0, kaldi-native-fbank 1.23.3.
`CPUExecutionProvider` có sẵn; torch không import; không load weights trong import probe.

## RAM và validation thật

Máy có 16866684928 bytes physical RAM. Available biến động: 520368128 bytes sau download,
2446524416 sau import; 3003203584 ngay trước technical enrollment. Ngưỡng enrollment vẫn
3221225472 bytes (3 GiB), synthesis 2147483648 bytes (2 GiB). Technical enrollment ném
MemoryError trước model/encoder; không có peak inference hoặc kết quả embedding để báo PASS.
Sau khi dừng server fixture do agent tạo, available chỉ 1699205120 bytes; không retry load.
Không tìm thấy process có argv đúng VieNeu/Piper worker tồn đọng để giải phóng an toàn.
Không đóng Zalo, IDE, browser, Owner sessions hoặc các server có ownership chưa rõ.

Khi RAM tạm đủ synthesis, opt-in Turbo preset smoke PASS:

| Metric | Giá trị |
|---|---:|
| Job | 931026b32b2e42969400bdd64f121a86 |
| Voice | turbo-truc-ly (preset, không phải custom) |
| WAV SHA-256 | 2056555b028db266091c47f12d7004435b6cf0e0d7e5cafaf1e97ba9f5a3166d |
| RAM trước generation | 2958102528 bytes |
| Model load | 6,388 s |
| Inference | 4,081 s |
| Audio / RTF | 2,24 s / 1,822 |
| Sampled worker tree peak RAM | 1151033344 bytes |
| Worker OS peak RAM | 1131601920 bytes |
| VRAM / GPU | 0 MiB / false |

Đây là một cold preset sample, không có warm/custom inference claim. Native output/attempt được giữ;
không import một preset mới vào Lab dưới danh nghĩa custom voice.

## Owner workflow

1. Vào Voice Library → Add Voice. Khai báo nguồn/người nói/bằng chứng quyền lưu và clone.
2. Import recording hợp lệ vào cùng hồ sơ; có thể thêm recording sau. Nghe raw/normalized và xem QC.
3. Chọn/nghe đoạn 3–8 giây, lưu reference r0001, r0002… của cùng người nói. Mỗi bản bất biến.
4. Enrollment riêng hoặc preview tự enrollment; xem lỗi RAM rõ ràng. Preview đơn hoặc bốn câu một load.
5. Nghe các preview hoặc mở so sánh reference trong Quality Lab. Chỉ Owner bấm nghe duyệt mới cấp quyền
   dùng production. Preview/enrollment/corpus approval không tự cấp quyền này.
6. Chọn reference mặc định trong các bản đã duyệt. Duyệt bản mới không tự đổi mặc định cũ.
   Dùng nút bản thu mới để mở Production Workspace với reference đó; không sửa project đang có.
7. Corpus: lưu clip, sửa transcript/ngôn ngữ/style; nghe ngay WAV clip rồi xác nhận transcript.
   Sửa transcript/ngôn ngữ/style làm mất hiệu lực review cũ và tạo metadata version mới.

Thống kê gồm total duration, QC-pass duration, số clip/transcribed/Owner-approved, references QC-usable,
enrolled và approved; dataset readiness phân biệt EMPTY/NEEDS_TRANSCRIPTS/NEEDS_CLIP_REVIEW/
CORPUS_REVIEWED_TRAINING_PENDING. QC là tín hiệu kỹ thuật, không phải quality/listening approval.
Metadata ngôn ngữ theo từng profile/clip và compatible_engines riêng; corpus clip không gắn cứng engine.
Turbo synthesis hiện chỉ nhận `vi`; giữ clip ngôn ngữ khác cho engine tương thích tương lai, không fallback.
Snapshot corpus vẫn bất biến và `training_authorized=false`; Phase 4B/4D chưa thực hiện.

## Kiểm thử và bảo toàn

- Full offline regression: 209 PASS, 5 opt-in skipped (285,04 s). Warning duy nhất là fixture ZIP duplicate.
- Final custom suites: 18 PASS; guard/backend suite sau diagnostics change: 6 PASS.
- Browser cuối: 7 PASS / 54,0 s, Edge headless, fixture assets tách biệt. Bao gồm nghe clip, lưu/reload
  language/transcript, explicit corpus approval, missing-backend refusal, archive, production và Quality Lab.
- Ruff lint/format, Prettier cho c?c file ?? thay ??i, TypeScript và Vite build PASS. SDK import và preset inference báo riêng ở trên.
- Browser vòng đầu phát hiện chỉnh clip khi request lưu trước đang chạy; khóa input khi busy khắc phục.
  Test favorite được sửa để đợi card load trước kiểm state khi fixture server được dùng lại.
- Startup bỏ qua remote pending slot chưa từng claim (attempts=0), tránh biến queue nghiên cứu cũ thành
  interrupted khi mở local UI; không cấp quyền hoặc dispatch remote. Regression test giữ nguyên row.

Baseline thực tế 1604 WAV paths (bao gồm 1534 WAV lịch sử và các bản sao/audio từ các phase sau).
Preset smoke thêm hai path native/attempt. Không mất audio version. Test use_cache=False của core cũ
đã thay một cache WAV; khôi phục byte/SHA và mtime ban đầu từ native output cũ còn nguyên, khôi phục
entry metrics từ receipt tương ứng, giữ cả bản mới và backup trước khôi phục. Không đổi data source.
Database backup trước thao tác; không migration schema mới. Job/attempt smoke là append-only; một
engine validation receipt Turbo cập nhật sang smoke mới. Ratings/dictionary/feedback/.env/staging giữ nguyên.
Bằng chứng private: `.local/voice-studio/phase4a1-20261201/`, gồm preflight, install, SDK probe,
resource snapshots, tests, technical refusal, cache restoration, trước/sau preservation và review screenshots.

## Blocker còn lại

- BLOCKED_INPUT: cần audio người nói với quyền clone/lưu rõ ràng. Không tự tải giọng bên ngoài.
- BLOCKED_RESOURCE: enrollment cần 3 GiB available tại lúc chạy; máy chưa giữ được mức này ổn định.
- REAL_CUSTOM_NOT_VERIFIED: chưa có encoder thật, custom preview, reload inference hoặc hai-reference
  listening thực tế. Fixture PASS không thay thế các gate này.
- GPU custom reference chưa tích hợp; quyền thương mại/training PENDING. Không automatic production approval.
Sanitized summary: [validation.json](evidence/custom-voice-phase4a1/validation.json).
