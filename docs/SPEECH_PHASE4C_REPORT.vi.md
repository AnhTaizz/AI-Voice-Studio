# Phase 4C — STT local và Turbo production pilot

2026-12-01, Asia/Bangkok. Kế thừa `2198017`, branch `feature/vieneu-custom-voice`.
Canonical main vẫn `0a6cf2c`. Không push/merge, remote GPU, fine-tune, paid compute hoặc model TTS mới.

## Sản phẩm dùng ngay

- [Nghe pilot Ngọc Huyền 5 phút 56 giây](http://127.0.0.1:60815/quality?run=6933345c667f3444f3dd51a8882c1ccb).
  Một bản baseline hoàn chỉnh, 25 đoạn, WAV 48 kHz mono PCM16 và SRT theo segment.
  Bấm **Nghe bản 1**; nghe xong có thể hiện cấu hình và lưu nhận xét. Chưa có chọn giọng/cấu hình thắng.
- [Voice Library / Corpus Manager / STT](http://127.0.0.1:60815/voices): **My Voices → Voice Details → Corpus**.
  Hồ sơ `Phase 4C STT fixture - synthetic, NOT training` có hai clip thử kỹ thuật và transcript thực tế.
- Hai study cũ được giữ nguyên, không sinh lại:
  [Pause A/B](http://127.0.0.1:60815/quality?run=20b2b655a23ad6db579abf236935fcb1),
  [Sampling](http://127.0.0.1:60815/quality?run=3223e9a2c668a6e839ff8d73dc9573fb).
- [Hướng dẫn corpus/STT](SPEECH_CORPUS_GUIDE.vi.md), [thiết kế ADR 0040](SPEECH_PHASE4C_DESIGN.md),
  [kế hoạch tích hợp 4A–4C để Owner duyệt](PHASE4_INTEGRATION_PLAN.vi.md).

## STT đã chọn và kiểm chứng

**faster-whisper 1.2.1 + Whisper Base multilingual / CTranslate2, CPU INT8, hai thread.**
Chọn Base vì phù hợp storage thực tế; Small cộng environment không vừa ngân sách tăng trưởng hiện có.
Không cài thêm Whisper/PyTorch hay model STT thứ hai. GPU STT chưa tích hợp/kiểm chứng.

Model `Systran/faster-whisper-base`, revision `ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66`.
Bốn file model/config/tokenizer/vocabulary tổng **147882941 B**, tất cả đã kiểm size/SHA.
`model.bin` là native CT2, không pickle. Lock 24 package URL/SHA cho Windows x64 CPython 3.11,
resolver report, wheel hashes, import CPU INT8 và `pip check` thực tế đều PASS. Loader/CT2 extension
được pin hash; không remote code, tải ngầm hay token/API truyền audio ra ngoài.

Nguồn upstream: [faster-whisper](https://github.com/SYSTRAN/faster-whisper),
[model đã pin](https://huggingface.co/Systran/faster-whisper-base/tree/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66),
[Whisper](https://github.com/openai/whisper). Các upstream này công bố MIT cho code/weights liên quan;
quyền dữ liệu/giọng cụ thể vẫn phải khai báo riêng. PyPI vulnerability metadata của 24 pin không trả về
advisory tại thời điểm kiểm tra; không coi đó là một cuộc audit bảo mật độc lập đầy đủ.

Environment STT tách riêng; dùng chung các dependency đã pin và so sánh byte với environment VieNeu:
ONNX Runtime, numpy, tokenizers, hf-xet, huggingface-hub. Chỉ xóa các bản trùng vừa tạo trong STT,
không sửa environment gốc. `.pth` chỉ trỏ đúng một đường dẫn đã review; versions/engine-lock/path được
kiểm trước chạy. Giảm storage thật, không sửa cách tính cap. `pip check` sau dùng chung tiếp tục PASS.

### Kết quả nhận dạng thật

Chỉ dùng hai WAV tổng hợp sẵn của Studio trên văn bản tự viết; không có audio người thật đã cấp quyền.
Không dùng các clip này để clone, huấn luyện hoặc tuyên bố chất lượng nhận dạng trên người thật.

| Lượt | Kết quả | Thời gian worker | Peak RAM lấy mẫu |
|---|---|---:|---:|
| Đầu tiên, 2 clip tiếng Việt, tổng 17,78 s | 2/2 transcript + timestamps, 1 model load | 17,547 s | 326250496 B |
| Runtime cuối sau dùng chung dependency, 2 clip vi | 2/2, 1 model load | 7,813 s | 343101440 B |
| Runtime cuối, auto-detect trên clip 13,46 s | 1/1, 1 model load | 7,312 s | 318148608 B |

Lượt đầu: load 1,554 s; inference 3,452 s / RTF 0,799 cho clip 4,32 s và 5,416 s / RTF 0,402 cho
clip 13,46 s. OS-reported high-water RAM 331104256 B; khác sampled RSS do thời điểm lấy mẫu.
Chênh lệch cold/warm phụ thuộc filesystem/cache; không suy ra tăng tốc tổng quát từ hai clip.

Đối chiếu chữ thường Unicode NFC, bỏ punctuation, WER so với text tự viết: **37,5% (6/16 từ)** và
**23,7% (14/59 từ)**. Có lỗi như tên Linh, bưu điện, xe buýt. Tổng 20/75 ≈26,7%; chỉ là phép đo trên hai
clip tổng hợp, không đánh giá độ chính xác người thật hoặc kết luận lỗi do STT hay TTS. Không tự dùng
ASR để kết luận audio bị lặp/bỏ từ. Base hỗ trợ workflow nháp; Owner phải nghe/sửa, chưa phù hợp transcript
training tự động. Auto-detect thực tế trả `vi`, probability 0,999652; đây là dự đoán, không xác nhận ngôn ngữ tuyệt đối.

### Workflow và tính bền vững

Import giữ raw → chọn/điều chỉnh segmentation → QC → chọn vi/auto/en/ja → chọn tối đa 32 clip →
**Tạo transcript local** → nghe clip và chỉnh transcript → xác nhận từng clip → snapshot reviewed-only →
export JSON/JSONL/WAV ZIP hiện có. Có STT từng clip, progress, dừng sau clip, retry các clip lỗi/resume.
Reload UI theo lại task đã lưu. Không tự làm lại toàn bộ batch.

Cache gắn audio SHA/model revision/runtime/source/options/language; lượt chạy lại thực tế dùng cache,
không nạp model. Receipt được ghi ngay từng clip. Offline tests chứng minh resume partial, checksum/timestamp
refusal, manual edit/concurrent edit/Owner-approved text được bảo toàn; candidate không được tự duyệt.
Chạy STT không thay thế bản text thủ công đang có. Chỉnh text đánh dấu alignment phải review lại.

Hai raw fixture/QC/clip/STT/snapshot đã chạy trên corpus thật ở local. Snapshot inventory đã xác minh;
export training trên snapshot chưa review bị từ chối đúng gate. Pipeline review/export hoàn chỉnh được
kiểm bằng disposable fixtures và browser tests, không giả làm Owner nghe duyệt corpus live. Metadata
ngôn ngữ/speaker/source độc lập engine; corpus-only có quyền lưu/xử lý nhưng không có quyền clone.

## Turbo long-form production

Project `6a4ca5b1c2cf459f9929604691b4b490`, portable batch `e3f82c6b81364d61927da8dc92aff1a8`.
25 đoạn / 6430 ký tự tự viết, Ngọc Huyền, baseline sampling gốc, legacy segmentation 280 ký tự,
pause 0,35 s / legacy-fixed-v1. Không áp cấu hình A/B vì Owner chưa chọn.

- Tạo thật **25/25 segment WAV**. Kill đúng worker sau ba receipt hợp lệ, resume giữ nguyên ba SHA,
  hoàn thành 22 đoạn còn lại, nạp model một lần cho lượt resume. Không chạy lại 25 đoạn.
- Tổng audio segment ban đầu 347,94 s, inference hợp lệ cộng dồn 641,445 s, **RTF 1,844**.
  Cold load ban đầu 9,398 s, lượt resume 6,025 s; resumed worker 564,112 s.
  Không cộng thời gian công việc bị kill/disk preflight vào RTF hợp lệ; không có tổng wall chính xác của
  toàn bộ phiên bị gián đoạn. Peak sampled RAM **2005385216 B ≈1,87 GiB**, OS high-water 1986007040 B.
  GPU false, VRAM 0, không remote.
- Resume Workspace các đoạn hợp lệ được kiểm bằng engine cấm inference; một cache hit thật đã kiểm.
  Regenerate đoạn thứ ba ban đầu bị guard 2 GiB chặn. Sau Owner giải phóng RAM, chạy lại đúng một đoạn
  thành công; 24 đoạn khác giữ SHA/version, bản cũ của đoạn thứ ba vẫn tồn tại.
- Sửa lỗi cache có bằng chứng: forced regeneration trước đây ghi đè cache WAV hợp lệ. Bây giờ giữ cache
  cũ, append job/version mới. Regression kiểm SHA/mtime và cache reuse. Không sửa dictionary của Owner.
- Output cuối **356,47 s (5:56,47)**, WAV SHA
  `2e3c6e8c9ac1d1e1ed6bd3b7aed3707b121bdc686f05c9cb342f890efb2361e9`.
  Metrics của bản cuối: inference 636,782 s, tổng load 21,843 s qua các worker cần thiết, RTF 1,786 tính trên 356,47 s gồm pause. SRT 25 segment; timestamps không phải forced alignment. QC kỹ thuật PASS, clipping 0, peak 0,737,
  RMS 0,1093, quiet interval dài nhất 0,76 s. Native 48 kHz, không resample/normalize/pitch/speed.
- Lab dùng chính native export, không tạo thêm bản dài. Import metadata qua `QualityStudio.save` có
  reservation 1 MiB hiện có; `prepare` study mới đòi 128 MiB bị storage cap chặn, giữ nguyên guard.
  Playback/checksum/blind→reveal và sáu artifact A/B cũ đã kiểm trên localhost. Không chọn winner.

QC không xác nhận lặp/bỏ từ, tên riêng, tính tự nhiên của nhịp nghỉ hoặc độ đều âm lượng xuyên segment.
Baseline còn cộng pause tầng nội bộ và tầng assembly; chưa thay đổi vì chưa có listening approval.
Hai study đã lưu vẫn là nơi Owner chọn pause/sampling. Chưa quảng cáo điều khiển cảm xúc. Trace 71 internal chunks của 25 segment ban đầu không có `frame_cap_contact_possible`; tín hiệu này không chứng minh không có cutoff theo nội dung.

## Custom voice và fine-tuning

Custom voice người thật vẫn **BLOCKED_INPUT**: Owner chưa có nguồn thu được phép clone.
Enrollment guard 3 GiB giữ nguyên; encoder cần kiểm lại RAM ngay lúc chạy. Không thử clone preset.

Đã đối chiếu [upstream fine-tuning đúng revision](https://github.com/pnnbao97/VieNeu-TTS/blob/2e3532fd65c00fc1862cf8ba89f309899453b4f7/finetune/README.md)
và source `prepare_dataset.py`, `vieneu_lora/data.py`: một speaker, clip 3–15 s, metadata `file_name|text`,
Parquet có `phones,codes,speaker_embedding,duration,text,file_name`. Report kiểm corpus version, transcript,
review/QC, timestamp bounds, duplicates, speaker, source groups, training rights và base model revision.
Grouped train/validation/test contract được giữ; ít nhóm độc lập là blocker. LoRA identity/chưa tạo,
configuration/checkpoint/resume chưa chạy. Future training cần review safe-loader riêng; CPU ONNX hiện
chưa dùng model merge fine-tune PyTorch. Không encode hay train trong Phase 4C.

Fixture có 0 clip Owner-approved, quyền clone/training false, commercial PENDING. Không tự chuyển thành
training-ready; quyền sử dụng voice thương mại khác với MIT code/model. Qwen ARCHIVED/NOT_SELECTED;
VoxCPM2 DEFERRED, không retry.

## Validation và evidence

Lượt full đầu: 217 offline PASS, 5 opt-in skips (455,26 s). Lượt full trên source cuối: 200 PASS, 17 lỗi do đường dẫn temp quá dài trên Windows, 5 skips (334,39 s). Đã kiểm 15 FileNotFoundError trực tiếp và lỗi cùng đường dẫn trong hai background tasks; chạy lại đúng 17 ca bằng temp ngắn: **17/17 PASS (102,76 s)**. Toàn bộ 217 ca đều có PASS trên source cuối; không sửa code audio hay hạ guard để vượt test. Bốn targeted STT/cache/API tests cũng PASS (23,94 s).
Tám browser regression đã PASS; kiểm lại Corpus sau fix key React gây hiển thị trùng panel STT.
Ruff, Prettier changed files, TypeScript và production build đã chạy. Thực tế STT/CPU INT8 và Turbo
pilot/regenerate ở trên là evidence real-engine, không lấy mock hoặc dry-run làm runtime PASS.

Evidence local không đưa vào Git: `.local/voice-studio/phase4c-20261201/` gồm trước/sau preservation,
DB backup, dependency report/hashes, package review, shared-byte comparison, worker receipts/logs,
STT transcripts/metrics, authored script, pilot manifest/state, browser screenshots và playback SHA proof.
Model/env/audio/SQLite/secrets vẫn ở external assets hoặc ignored local; source duy nhất qua junction.
## Bảo toàn và giới hạn cuối phiên

Inventory trước/sau: **1640/1640 WAV cũ nguyên size/mtime/SHA**, không mất phiên bản. Có 113 đường dẫn WAV
mới (1753 tổng); số đường dẫn bao gồm raw/normalized/cache/attempt/export, không phải 113 câu mới.
Nội dung sinh mới: 25 segment ban đầu + 1 lần regenerate có giữ bản trước + 1 WAV dài lắp ghép.
SQLite integrity `ok`, schema registry 3 / production 2 giữ nguyên. Không xóa hoặc sửa dòng dự án, dictionary,
ratings/job cũ; một dòng `engine_validation` được cập nhật telemetry sau real Turbo validation. Thêm
project/study/task/job/attempt và corpus fixture đúng phạm vi. `.env` và staging WIP hash bằng trước.
Backup SQLite đã tạo trước thao tác; không migration production phá hủy dữ liệu.

Budget cuối: assets logical 6926121983 B, disk free 19753578496 B, phase-3 growth 3121396594 /
3221225472 B; còn **99828878 B ≈95,2 MiB** trong cap. Overall/free-disk vẫn đạt, nhưng reserve bảo thủ cho
import audio mới (MAX_UPLOAD + tối đa 600 s PCM + 4 MiB) hoặc study mới 128 MiB có thể bị chặn. Không
xóa WAV/models cũ, không nới cap/guard. Existing playback, STT đã có corpus và metadata/cache nhỏ hoạt động;
thu âm/import thêm cần xem lại storage budget theo quy trình riêng. Custom human voice tiếp tục BLOCKED_INPUT.

Sau fix DTO, actual browser task chạy 2 cache hits không nạp model và tự gắn lại đúng voice/task khi reload.
STT chỉ có một panel; browser regression cuối 8/8 PASS (57,3 s). Chưa có Owner approval/winner tự sinh.