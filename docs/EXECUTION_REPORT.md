# Báo cáo Phase 0 và Phase 1A — 2026-11-28

Đã triển khai và kiểm thử vertical slice local thực tế. Phase 0 hoàn thành về kỹ thuật; Phase 1A
đạt tiêu chí kỹ thuật với engine thật và UI. Việc nghe duyệt, chọn giọng production và phê chuẩn
baseline kiến trúc của Project Owner vẫn đang chờ. Báo cáo không đánh dấu chất lượng lời đọc đã PASS.

## 1. Repository

- Root độc lập: `E:\AI-Content-Studio\AI-Voice-Studio`; Git branch `main`, chưa tạo commit, không có remote, không push/merge.
- Assets ngoài Git: `E:\AI-Content-Studio\AI-Assets\voice-studio`. Thư mục staging ban đầu đã chuyển nội dung sang root được yêu cầu.
- Không tìm thấy tài liệu Phase 0 v0.2 hoặc mã nguồn cũ lúc bắt đầu. Không truy cập/sửa AI-storytelling.

```text
AI-Voice-Studio/
  .vscode/                 interpreter và cấu hình F5
  config/                  app.lock.txt, engine.lock.txt, engine-requirements.txt
  docs/                    vision, requirements, architecture, contracts, ADRs, roadmap, state
    evidence/              JUnit, log test, môi trường, Git, sample manifest và UI smoke
  examples/vietnamese.txt
  scripts/                 setup, CLI, Gradio launchers
  src/voice_studio/        config, contracts, registry, model manager, compute, production, QC, CLI/UI
    data/model.lock.json   revision, allowlist, byte sizes, hashes, preset fingerprints
    engines/               mock và isolated VieNeu worker
  tests/                   30 test nền tảng + 1 integration test engine thật
  pyproject.toml, .python-version, .gitignore, .env.example, README.md, AGENTS.md
```

## 2. Quyết định kiến trúc

Modular monolith Python 3.11 + SQLite + Gradio/CLI; engine và compute provider có Protocol độc lập.
Registry phân biệt speaker identity, style, model revision, reference và version. Local provider
giữ nguyên identity, kiểm tra RAM/disk và dùng khóa OS; không có paid/remote fallback.
VieNeu Nano dùng subprocess Python riêng với `-I`, chỉ ONNX CPU, timeout 180 giây, giải phóng model
khi worker thoát. Model commit, SDK và preset JSON đều được khóa. Download chỉ qua allowlist có
size/SHA-256, tuyệt đối không tự tải trong lệnh generate. Xem [ADRs](DECISIONS.md) và [contracts](CONTRACTS.md).

## 3. Điểm còn mở và blocker

Không còn blocker kỹ thuật cho vertical slice 1A đã kiểm thử. Owner cần nghe duyệt và chọn giọng,
ratify baseline/contracts, quyết định license phân phối mã ứng dụng nếu muốn chia sẻ, và duyệt quyền
đối với reference/dataset mới trước các phase cloning/training. Nano là preview; không suy diễn
WAV hợp lệ thành lời đọc đúng hoàn toàn. Training corpus chưa được upstream công bố đầy đủ.

Chưa có segment editor/approval/resume/batch, pronunciation dictionary theo scope, ASR/alignment,
MP3/SRT export, remote GPU, cloning hay fine-tuning. Chưa nghiệm thu setup từ máy sạch hoặc debug F5
trong VS Code. Những phần này được ghi là planned, không phải tính năng đã PASS.

## 4. Môi trường và dung lượng thực tế

| Hạng mục | Quan sát |
|---|---|
| OS | Windows-11-10.0.26200-SP0 |
| CPU | 12th Gen Intel(R) Core(TM) i5-12450H |
| RAM tổng | 15.71 GiB; khả dụng ban đầu khoảng 1.43 GiB, biến động theo ứng dụng khác |
| GPU | NVIDIA GeForce RTX 3050 Laptop GPU, 4096 MiB, 610.78 |
| VS Code | 1.148.0 tại E:/Microsoft VS Code |
| Python | mặc định 3.14.2; app/engine riêng dùng 3.11.9 |
| Công cụ | uv 0.13.10; portable MinGit 2.56.1; FFmpeg không có trên PATH |
| E trống trước bootstrap | 35.04 GiB |
| E trống lúc chốt báo cáo | 33.24 GiB / 166.01 GiB |
| Tài nguyên mới trong assets | 1.73 GiB logical, gồm environments/tools/cache/model/audio |
| Policy lưu trữ | dưới 25 GiB mới; còn hơn 10 GiB trống — đạt bằng số đo |

uv tạo environments nhưng tải artifact gặp lỗi DNS; pip dùng cùng PyPI chính thức để hoàn tất.
Không thay đổi global site-packages hoặc system PATH. Requirements pins tái lập phiên bản Windows;
chúng chưa phải một uv lock có hash cho mọi nền tảng. [Snapshot môi trường](evidence/environment.json).

## 5. Model đã tải

- `pnnbao-ump/VieNeu-TTS-v3-Nano`, revision `aba295eb96a6fa6003ebe417cc1f2802a7adc1dc`.
- SDK `vieneu==3.8.5`; ONNX Runtime 1.32.0, sea-g2p 0.11.0; không cài PyTorch/CUDA.
- 7 tệp allowlist: 4 graph ONNX + config + constants + model card.
  Tổng **281,771,889 bytes (268.72 MiB)**, mọi size/hash đã kiểm tra lại.
- 11 preset trong SDK; preset asset SHA-256 `2ca4cbf475409e61fda662fbd3fb3a3ac3e980bbc3925fedb4d1199c4ccac3e7`.
- Source/weights/preset assets được upstream công bố Apache-2.0. Upstream FAQ xác nhận quyền/consent
  của bundled presets và cho phép dùng audio thương mại; đây là công bố của tác giả, không phải
  kiểm toán độc lập training data hoặc quyền cho mọi giọng được upload sau này.
- [Model card được khóa](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Nano/blob/aba295eb96a6fa6003ebe417cc1f2802a7adc1dc/README.md),
  [catalog đủ 9 nguồn ứng viên](MODEL_CATALOG.md), [notices](THIRD_PARTY_NOTICES.md).

Không tải các model ứng viên khác, checkpoint pickle, cloning graphs hoặc GPU runtime.
Model card có ví dụ/default cũ; adapter dựa vào preset thực tế và hash SDK để không đổi giọng âm thầm.

## 6. Chức năng đã triển khai

Model/Voice registry SQLite; tìm giọng, favorite qua CLI; capability validation; local execution;
mock E2E; Nano thật; UTF-8 text-file import; lưu request/status/error/result; audio cache có xác minh
hash; WAV + original/spoken scripts + manifest + quality report + segment timestamp JSON; đo load,
inference, RTF, wall time và RSS; UI chọn 11 giọng, nhập văn bản, local provider, tốc độ và nghe/tải WAV.
Input giới hạn 600 ký tự/request. SDK tự chunk bên trong, không phải workflow segment được duyệt.
QC hiện kiểm cấu trúc WAV/peak/RMS/clipping; mọi audio vẫn yêu cầu human review. Retry tự động bằng 0.

## 7. Test và bằng chứng

| Kiểm tra | Kết quả / bằng chứng |
|---|---|
| Full pytest tại root đích | **31 passed in 41.80s**; [log](evidence/pytest.txt), [JUnit](evidence/pytest-results.xml) |
| Engine thật | 1 test trong full suite, cache bị tắt, WAV Việt 24 kHz; RSS của worker thật >64 MiB |
| Ruff / format | đạt; [lint](evidence/ruff.txt), [format](evidence/format.txt) |
| Dependency consistency | cả app/engine: No broken requirements; [app](evidence/app-dependencies.txt), [engine](evidence/engine-dependencies.txt) |
| CLI PowerShell | doctor, voices --query, generate âm thử đều exit 0; [verification](evidence/verification.json) |
| Gradio thật | localhost HTTP 200; gọi /generate và tải WAV; [UI smoke](evidence/ui-smoke.json) |
| Start-Studio.ps1 | HTTP 200 với assets mặc định, server thử nghiệm được đóng; [startup](evidence/start-launcher.json) |
| Storage / hashes / Git | số đo hiện tại, bundle khớp hash, Git root độc lập và ignore dữ liệu nặng |

Tests bao gồm cache hỏng/metadata sai, durable failures, no paid fallback, revision mismatch,
parameter bounds, database version guard, process lock, disk budget/reserve và favorite persistence.
Một lượt phát triển ban đầu từng lỗi import SDK; đã sửa bằng worker isolated. Phép đo launcher-only
ban đầu đã bị loại bỏ; mẫu cuối dùng process-tree RSS và OS peak của worker. Các launcher đã được
sửa binding/default path rồi kiểm thử thực tế lại. Không lấy các kết quả cũ làm bằng chứng PASS.

## 8. WAV mẫu và số đo

Mẫu đầy đủ từ `examples/vietnamese.txt`, giọng Minh Quân, seed 0, 2 ONNX threads, CPU:

`E:\AI-Content-Studio\AI-Assets\voice-studio\outputs\d275e385b521425dbd760b8c13c0a789\narration.wav`

- WAV mono PCM16, 24 kHz; **8.11 giây**.
- Model load 2.076 s; inference **8.616 s**;
  RTF **1.062**; total wall 13.068 s.
- Sampled process-tree peak **436.59 MiB**;
  worker OS peak **419.98 MiB**.
- Clipped fraction 0.0; không thấy lỗi tín hiệu trong bộ check hiện tại.
- Audio SHA-256 `fd76a6f7051ac28e5e990c328a890f7781aa8c5d3fe2fcc7e845288f153f9b53`.
- Không dùng GPU; phí provider = 0, chưa tính điện năng. Đây là một smoke sample, không phải quality benchmark.
- Chưa nghe duyệt/ASR; `content_verified=false`, `review_status=human_review_required`.

[Manifest mẫu](evidence/sample-manifest.json) và [QC mẫu](evidence/sample-quality.json).
UI smoke tạo thêm audio 4.888 giây qua endpoint thực tế.
Timestamps hiện chỉ là một segment từ 0 đến hết WAV; chưa có word alignment hoặc subtitle SRT.

## 9. Khởi động ứng dụng

```powershell
Set-Location E:\AI-Content-Studio\AI-Voice-Studio
.\scripts\Start-Studio.ps1
# Mở http://127.0.0.1:7860
```

Các server dùng để smoke test đã đóng. Nếu execution policy của máy chặn script, có thể chạy launcher
đã kiểm tra bằng `powershell -ExecutionPolicy Bypass -File .\scripts\Start-Studio.ps1` (chỉ process đó).
Mở thư mục root này trong VS Code để dùng interpreter/F5 configuration đã cung cấp. [Setup chi tiết](SETUP.md).

```powershell
.\scripts\Invoke-Studio.ps1 doctor
.\scripts\Invoke-Studio.ps1 generate --text-file examples\vietnamese.txt --voice nano-minh-quan
```

## 10. Phase 1B

1. Owner nghe mẫu và ratify baseline; chọn preset/quality target cho production.
2. Thêm model health/install status, job inspection và recovery rõ ràng cho stale running jobs;
   test kill/restart, partial download và timeout cleanup.
3. Kiểm thử setup mới từ lock, offline startup, môi trường Windows khác và retention/quota cho cache.
4. Mở rộng benchmark ngắn để so chất lượng Nano với một lựa chọn khác sau review license/storage;
   không tự đổi model/giọng. Giữ scope remote/cloning/training cho phase tương ứng.
5. Chuẩn bị segment contracts/approval cho Phase 3 và pilot audio thật **5–10 phút** trước khi
   tiến tới 30–60 phút. [Roadmap và acceptance/test plan từng phase](ROADMAP.md).
