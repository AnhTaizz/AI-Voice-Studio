# AI Voice Studio

Dự án con độc lập trong **AI-Content-Studio**. Mở `AI-Content-Studio.code-workspace` ở thư mục cha,
hoặc mở riêng `E:\Projects\AI\AI-Content-Studio\AI-Voice-Studio` để code/commit/push.
Trên máy hiện tại, đường dẫn này là junction tới bản repo vật lý duy nhất tại
`E:\AI-Content-Studio\AI-Voice-Studio`; Git có thể hiển thị đường dẫn vật lý đó.
Assets dùng chung vẫn nằm ngoài repo. Xem [bố cục dự án và hướng dẫn Git](docs/REPOSITORY_LAYOUT.md).

Nền tảng sản xuất giọng nói cá nhân, local-first. Bản đầu triển khai modular monolith Python,
SQLite, engine/provider contracts, VieNeu Nano ONNX CPU, CLI và Gradio.

Giao diện mặc định mới: **React/TypeScript**, bố cục sáng, tạo giọng một nút, tự lưu bản nháp,
trình biên tập từng đoạn, thư viện/so sánh giọng, từ điển và lịch sử. Backend/engine hiện có được giữ nguyên.
Xem [thiết kế đã thống nhất](docs/WEB_UI_DESIGN.md), [báo cáo giao diện](docs/WEB_UI_REPORT.md).
Bản integration Phase 4 hiện ở **http://127.0.0.1:60815/create**; xem [hướng dẫn nhập kịch bản, sửa từng đoạn và xuất WAV/SRT](docs/USER_GUIDE.md).
Máy mới cần chạy `scripts/Setup-Web.ps1` một lần để build frontend; sau đó dùng `Start-Studio.ps1`.
Giao diện Gradio tương thích: `/legacy` hoặc `Start-Studio.ps1 -Legacy`.

Phase 3 thêm **Production Studio**: import script dài, chia segment, phát âm theo scope, generate/resume,
sửa/regenerate riêng đoạn, giữ lịch sử audio, ghép WAV và export SRT/timestamps/bundle.
Xem [hướng dẫn tiếng Việt](docs/USER_GUIDE.md) và [báo cáo Phase 3](docs/PHASE3_REPORT.md).

Phase 2 bổ sung Voice Library, favorites/lịch sử chấm điểm Owner, preview tái sử dụng và so sánh tối đa
5 giọng cùng văn bản, xuất CSV/JSON. Nano/Turbo/Piper dùng chung core; xem trạng thái engine đã kiểm thử,
giới hạn RAM và số giọng thực sự dùng được trong [báo cáo Phase 2](docs/PHASE2_REPORT.md).

Phase 1B đã bổ sung model health, download resume, job recovery/atomic artifacts và explicit retry cùng job ID.
[Report Phase 1B](docs/PHASE1B_REPORT.md) phân biệt Engineering PASS và Voice Quality Approval.

Đọc [trạng thái thực tế](docs/PROJECT_STATE.md), [báo cáo triển khai](docs/EXECUTION_REPORT.md)
và [kiến trúc](docs/ARCHITECTURE.md) trước khi mở rộng.

```text
AI-Voice-Studio/
  src/voice_studio/       contracts, registry, model manager, compute, production, CLI, UI
    engines/             mock test tone + isolated VieNeu worker
    data/model.lock.json reviewed revision, allowlist, hashes, preset identities
  config/                engine dependency specifications and lock
  scripts/               PowerShell launchers and setup
  tests/                 offline foundation tests + opt-in real-engine integration
  examples/              Vietnamese input text (no generated audio)
  docs/                  governance, ADRs, roadmap, evidence and report
  pyproject.toml         project dependencies
```

Trọng số, môi trường Python, SQLite, cache và audio được lưu trong shared assets trên ổ E,
bên ngoài repository. Đường dẫn ứng dụng lấy từ environment; launcher suy ra thư mục assets ngang cấp.

Chạy trên máy đã bootstrap:

```powershell
Set-Location E:\Projects\AI\AI-Content-Studio\AI-Voice-Studio
.\scripts\Start-Studio.ps1
# http://127.0.0.1:7860 ; không tạo public share
```

CLI:

```powershell
.\scripts\Invoke-Studio.ps1 doctor
.\scripts\Invoke-Studio.ps1 voices
.\scripts\Invoke-Studio.ps1 generate --text-file examples\vietnamese.txt --voice nano-minh-quan
.\scripts\Invoke-Studio.ps1 generate --text 'Xin chào Việt Nam' --voice mock-tone
.\scripts\Invoke-Studio.ps1 favorite nano-minh-quan
```

`mock-tone` chỉ là âm thử, không phải giọng nói. Nano là model preview; luôn nghe duyệt trước khi dùng.
Input tối đa 600 ký tự cho một request; Production Studio chia script dài thành nhiều request/segment.
Đã có duyệt/regenerate và pilot khoảng 11 phút; chưa kiểm chứng 30–60 phút. Nano mặc định dùng seed 0; Turbo/Piper không hỗ trợ seed.
Cache nhận diện chính xác model/voice, tham số và cấu hình thực sự áp dụng.
Ứng dụng không tự tải model khi generate; chỉ lệnh `install-model` mới thực hiện tải allowlist đã duyệt.

Thiết lập lại: xem [SETUP.md](docs/SETUP.md). Backend tự đọc `.env`; biến OS được ưu tiên.
`.env.example` chỉ chứa placeholder. Xem [cấu hình và Gemini](docs/ENV_GEMINI_REPORT.md).
Kiểm thử: dùng Python trong `envs/app`, `python -m pytest -q -m 'not integration'` tại repository.
Đặt `AVS_RUN_INTEGRATION=1` cùng `AVS_ASSETS_DIR`, `AVS_ENGINE_PYTHON` để kiểm thử engine thật.

Phase 4 có STT local CPU INT8 và workflow custom enrollment; clone người thật còn BLOCKED_INPUT. Fine-tuning chưa chạy, word alignment và MP3 chưa tích hợp. Release này không dispatch remote GPU.
SRT ở cấp segment; Owner nghe và duyệt từng đoạn, không tự approve bằng QC.
Không phát sinh phí dịch vụ. License cho dependency/model được giữ riêng trong [THIRD_PARTY_NOTICES.md](docs/THIRD_PARTY_NOTICES.md).
Chưa chọn license phân phối mã nguồn của dự án; không suy diễn license model thành license ứng dụng.
