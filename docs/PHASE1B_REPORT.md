# Phase 1B — Reliability & Recovery

Ngày: 2026-11-28, Asia/Bangkok. **Engineering PASS. Voice Quality Approval: PENDING_OWNER_REVIEW.**
Không nghiệm thu chất lượng giọng thay Project Owner. Không có blocker kỹ thuật còn lại cho phạm vi 1B đã chạy.

## Thay đổi và giới hạn kiến trúc

Giữ modular monolith, SQLite, engine/provider độc lập và local CPU/free-first. Production vẫn một subprocess
mỗi request rồi giải phóng model. Diagnostic warm benchmark giữ một Nano trong đúng một phiên đo rồi thoát.
Không thêm model, remote GPU, fine-tuning, API trả phí, Docker, Redis hoặc microservices. Không thay AI-Storytelling;
không push/merge GitHub. [ADR 0011–0014](PHASE1B_DESIGN.md) ghi rõ phần mở rộng nằm trong yêu cầu Phase 1B.

Model health hiện có NOT_INSTALLED, DOWNLOADING, READY, CORRUPTED, FAILED. READY cần đúng revision receipt,
đủ file, size và SHA-256. Download hợp lệ được giữ nguyên; `.part` không được inference sử dụng. Tải gián đoạn
giữ partial/validator; Range 206 được kiểm tra Content-Range, server trả 200 thì bắt đầu lại file đó, cuối cùng
luôn kiểm size/hash. DOWNLOADING cần PID/birth time và install lease sống. Storage preflight vẫn giữ cap 25 GiB,
reserve 10 GiB. Range/interruption được kiểm thử bằng fixture; không tải lại weights từ upstream trong 1B.

SQLite migrate v1→v2, đã backup trước khi thay. Jobs giữ status `succeeded` cũ (Engineering COMPLETED), thêm
interrupted, immutable identity, owner/claim token và attempt history. Startup không nhận worker chết là đang
chạy; active OS claim không bị cướp. Actual worker theo dõi application handle trên Windows và thoát khi app chết.
Retry/resume dùng cùng job ID, **tối đa 3 total attempts, 0 automatic retries**, rerun cả request Nano. Không phải
resume giữa sampling/word/segment đã duyệt. Retry job thành công trả artifact cũ, không sinh WAV/attempt mới.

Mỗi attempt ghi WAV riêng, kiểm đủ PCM frames, fsync, lưu receipt/checksum rồi atomic publish WAV/JSON/text
trước SQLite completion. Recovery hoàn tất từ manifest/receipt hợp lệ, không inference lại. Audio cũ được giữ;
file bị hỏng khi thay được quarantine. Thiếu/bad WAV không còn được đánh dấu succeeded. Đây là bảo vệ process
interruption đã kiểm thử, chưa phải chứng minh chịu mọi lỗi phần cứng hoặc mất điện. Legacy 1A thiếu receipt
được giữ lại và cần explicit retry khi không đủ bằng chứng hoàn tất.

## Quality gate và bằng chứng

| Kiểm tra | Kết quả |
|---|---|
| Full pytest | **57 passed in 189.26 s**: 54 offline + 3 real integration; [JUnit](evidence/phase1b/pytest.xml), [log](evidence/phase1b/pytest.txt) |
| Real crash integration | Worker/app bị tắt khi Nano đã nạp; cùng job ID thành công ở attempt 2; retry tiếp không tạo attempt 3 |
| Fault/recovery fixtures | File thiếu/checksum sai, partial/resume/Range fallback, app crash trước receipt/sau receipt/sau publish, cache hỏng, invalid/truncated WAV, retry limit/claim, artifact consistency |
| Ruff / format | PASS; [gate](evidence/phase1b/quality-gate.json) |
| Dependency consistency | Cả hai môi trường PASS |
| Fresh offline rebuild | 58 app + 82 engine packages từ 87 cached wheels, SHA-256 locks; engine mới sinh WAV thật; [evidence](evidence/phase1b/reproducibility.json) |
| Bootstrap chạy hai lần | Cả hai lần bỏ qua cả hai installer; package/model files giữ nguyên size/mtime; [evidence](evidence/phase1b/bootstrap-repeat.json) |
| Gradio / PowerShell startup | HTTP 200, generate/download và SQLite nhất quán; [UI](evidence/phase1b/ui-smoke.json), [startup](evidence/phase1b/start-launcher.json) |
| Audio cũ | 5 WAV có trước Phase 1B giữ nguyên SHA-256 và mtime; [audit](evidence/phase1b/resources-and-integrity.json) |

Hai môi trường tái lập dùng thư mục disposable riêng, đã xóa sau khi giữ log. Live envs/app và envs/vieneu
không bị thay. Wheelhouse/cache ở ổ E được giữ để tái lập offline. Hash locks giới hạn Windows CPython 3.11;
chưa chứng minh máy Windows sạch chưa có Python/uv hoặc OS/Python khác.

## Benchmark VieNeu Nano hiện có

SDK 3.8.5, pinned revision aba295eb96a6fa6003ebe417cc1f2802a7adc1dc, ONNX CPU, 2 threads, seed 0.
Cold = fresh worker; không flush OS disk cache. Production liên tiếp vẫn nạp model từng request. Warm chỉ
đo trong diagnostic worker; bỏ warmup trước hai warm calls. Inference không gồm load; wall/OS peak/tree RSS
có trong JSON. Tree RSS sample mỗi 50 ms; RAM session là aggregate peak chung, không giả là peak riêng từng đoạn.

| Run | Load s | Inference s | Audio s | RTF | Peak tree MiB |
|---|---:|---:|---:|---:|---:|
| Fresh worker 1 | 3.028 | 14.888 | 8.110 | 1.836 | 437.7 |
| Fresh worker 2 | 15.230 | 11.659 | 8.110 | 1.438 | 437.3 |
| Fresh worker 3 | 1.975 | 21.329 | 8.110 | 2.630 | 438.0 |
| Warm call 1 | shared 1.772 | 9.814 | 8.110 | 1.210 | session 464.6 |
| Warm call 2 | shared 1.772 | 9.310 | 8.110 | 1.148 | session 464.6 |
| Segmented script (10 đoạn) | shared | 80.686 | speech 71.926 | 1.122 | session 464.6 |

Kịch bản dài tạo **73.726 s** WAV gồm speech 71.926 s và
khoảng nghỉ 0.2 s giữa các đoạn. Chia tối đa 140 ký tự tại ranh giới từ; chưa phải workflow phân đoạn/duyệt
production. File: `E:\AI-Content-Studio\AI-Assets\voice-studio\evidence\phase1b\benchmark\bf3b7b7e318143629359d0c786551041\narration.wav`. Timestamps cấp segment, không có word alignment. Cache tắt ở các production
runs. [Đầy đủ từng đoạn, RAM, load và wall time](evidence/phase1b/benchmark.json).

Có 1 phiên thử benchmark bị resource guard chặn vì RAM khả dụng dưới 768 MiB. Không đóng
ứng dụng khác hoặc hạ guard; log lỗi được giữ ở [benchmark-errors.json](evidence/phase1b/benchmark-errors.json).
Sau khi RAM khả dụng trở lại, phiên đo đầy đủ trên đây thành công. Số đo chịu ảnh hưởng tải nền; không dùng
benchmark ngắn này để kết luận đã nghiệm thu long-form 30–60 phút. Không có ASR/listening approval.

## Preset discovery và preview

11 preset được kiểm tra từ asset SDK đúng hash, đối chiếu danh sách do engine thực trả và đăng ký metadata
vào registry. Gender/description là metadata upstream; style labels cũ được giữ với provenance, không biến
thành đánh giá nghe hoặc tự xếp hạng chất lượng.

| Preset | ID | Gender upstream | Voice Quality Approval |
|---|---|---|---|
| Adam | `nano-adam` | male | PENDING_OWNER_REVIEW |
| Ái Hân | `nano-ai-han` | female | PENDING_OWNER_REVIEW |
| Mỹ Duyên | `nano-my-duyen` | female | PENDING_OWNER_REVIEW |
| Đức Trí | `nano-duc-tri` | male | PENDING_OWNER_REVIEW |
| Hữu Quân | `nano-huu-quan` | male | PENDING_OWNER_REVIEW |
| Xuân Tiên | `nano-xuan-tien` | female | PENDING_OWNER_REVIEW |
| Mai Anh | `nano-mai-anh` | female | PENDING_OWNER_REVIEW |
| Trúc Ly | `nano-truc-ly` | female | PENDING_OWNER_REVIEW |
| Anh Khôi | `nano-anh-khoi` | male | PENDING_OWNER_REVIEW |
| Minh Quân | `nano-minh-quan` | male | PENDING_OWNER_REVIEW |
| Mạnh Dũng | `nano-manh-dung` | male | PENDING_OWNER_REVIEW |

Năm preview nữ cùng `examples/preview.vi.txt`, seed 0, speed 1.0; không xếp hạng chất lượng/phong cách:

| Preset | ID | Duration | WAV |
|---|---|---:|---|
| Mỹ Duyên | `nano-my-duyen` | 10.970 s | `E:\AI-Content-Studio\AI-Assets\voice-studio\outputs\350f520c76624ab6b96303e4fb7bbb45\narration.wav` |
| Mai Anh | `nano-mai-anh` | 9.290 s | `E:\AI-Content-Studio\AI-Assets\voice-studio\outputs\781271abcbb841d18f194b2a49f9d5b7\narration.wav` |
| Trúc Ly | `nano-truc-ly` | 9.710 s | `E:\AI-Content-Studio\AI-Assets\voice-studio\outputs\6cb1abc36f3a489bb24d12e753d8e3d0\narration.wav` |
| Ái Hân | `nano-ai-han` | 10.320 s | `E:\AI-Content-Studio\AI-Assets\voice-studio\outputs\8e5d16a80ad548eb82297e745a553f77\narration.wav` |
| Xuân Tiên | `nano-xuan-tien` | 8.462 s | `E:\AI-Content-Studio\AI-Assets\voice-studio\outputs\f6ac16fe4896456fab9e212448f0cd70\narration.wav` |

Mở trang nghe đối chiếu offline: **`E:\AI-Content-Studio\AI-Assets\voice-studio\evidence\phase1b\previews\d3ac0f1a2280414daf8c50740469424f\index.html`**.
[Manifest preview và thông số](evidence/phase1b/previews.json). Tất cả vẫn PENDING_OWNER_REVIEW; output QC chỉ
kiểm tín hiệu/cấu trúc và không xác nhận nội dung lời đọc.

## Dung lượng và sử dụng

Assets ngoài Git hiện **2.59 GiB logical**; ổ E còn **32.47 GiB**. Model Nano không
đổi revision/weights, không có model mới được tải. Weights/audio/env/cache/secrets được ignore; audit không thấy
binary artifact nặng trong repo. SQLite v2; job counts: `{'failed': 2, 'succeeded': 19}`. Không giữ model resident sau các phép đo.

```powershell
cd E:\AI-Content-Studio\AI-Voice-Studio
.\scripts\Invoke-Studio.ps1 model-status
.\scripts\Invoke-Studio.ps1 jobs
.\scripts\Invoke-Studio.ps1 recover
.\scripts\Invoke-Studio.ps1 retry <job-id>
.\scripts\Invoke-Studio.ps1 discover-voices
.\scripts\Start-Studio.ps1
```

`resume <job-id>` là alias explicit retry cả request. `generate --job-id <32-hex-id>` hỗ trợ idempotency;
ID cũ với nội dung khác bị từ chối. Gradio vẫn ở http://127.0.0.1:7860 khi khởi động; server smoke đã đóng.

## Đề xuất Phase 2

1. Voice Library UI cho 11 preset hiện có: search, gender/source filters, favorites, preview và version/model health.
2. Lưu owner listening review tách khỏi Engineering PASS; chỉ thêm style/quality tags sau khi có đánh giá.
3. Tái sử dụng preview có fingerprint text/voice/model/parameters; hiển thị provenance và explicit regenerate.
4. Giữ model hiện tại; trước mắt không cần model mới, remote/training hoặc frontend framework lớn.
5. Sau Voice Library mới tiến tới segment approval/regenerate và pilot 5–10 phút của Phase 3.

Owner cần nghe duyệt trước khi chọn giọng production; điều này không phải blocker của Phase 2 engineering.
