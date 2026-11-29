# Phase 2 — Multi-engine Voice Library

Ngày thực hiện: 2026-11-28, Asia/Bangkok. Repo: `E:\AI-Content-Studio\AI-Voice-Studio`.

**Phase 2A/2B/2C Engineering PASS. Voice Quality Approval: PENDING_OWNER_REVIEW.**
Có 3 engine thực sự sinh WAV: Nano 11 giọng, Turbo 25 giọng, Piper 1 giọng; tổng 37 Voice ID khác nhau.
37/37 có preview hợp lệ cùng văn bản; chưa giọng nào được nghiệm thu chất lượng thay Owner.

## Thay đổi

- Voice Library: tìm/lọc engine, ngôn ngữ, giới tính upstream, model files; hiển thị engine smoke riêng;
  favorites, preview tái sử dụng, revision/nguồn gốc/capabilities/quyền sử dụng và chọn giọng để generate.
- SQLite v3 giữ nguyên jobs cũ, thêm preview fingerprints, bằng chứng engine READY và lịch sử đánh giá
  append-only. Owner nhập đủ 5 điểm nguyên 1–5, nhận xét và tag; điểm khởi tạo trống. Bộ lọc/sắp xếp chỉ
  sử dụng điểm Owner mới nhất. Không tạo điểm nghe bằng thuật toán; đánh giá không cấp quyền thương mại.
- Turbo và Piper dùng chung Model Manager, ProductionService, job recovery/atomic artifacts, cache và
  driver worker cô lập. Worker lazy, thoát sau request; một global OS lock; không đổi giọng/engine fallback.
- So sánh tối đa 5 giọng cùng văn bản, nghe từng WAV, thời lượng/inference/load/RTF, chấm điểm/favorites,
  CSV/JSON. Corpus 8 nhóm; cấu hình benchmark chọn rõ 5 giọng, không phải xếp hạng chất lượng của Owner.
- Pin file/revision/checksum, config/codec, runtime/dependency hash locks; guard 5 GiB phát sinh, 25 GiB
  tổng và 10 GiB trống. Nano cache identity cũ được kiểm thử tương thích; preview cũ được tái sử dụng.

## Engine, tài nguyên và quyền sử dụng

| Engine | Revision | Bundle byte (kể cả card) | Runtime | Trạng thái |
|---|---|---:|---|---|
| Nano | `aba295eb96a6fa6003ebe417cc1f2802a7adc1dc` | 281,771,889 (đã có) | VieNeu 3.8.5 | READY / 11 preview |
| Turbo fp32 | `61b85e3d937fbbacb387714180e8182823512523` | 520,302,154 (11 file, có codec) | VieNeu 3.8.5, dùng env cũ | READY / 25 preview |
| Piper VAIS1000 medium | `613b6e5ad36ddca4e70e171957291483dc244d9f` | 63,228,719 (3 file) | Piper 1.8.0, env 7 gói riêng | READY / 1 preview |

Turbo codec MOSS Nano ONNX pin `ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae`; chỉ tải decoder cần dùng.
Nano/Turbo/codec được upstream công bố Apache-2.0. Piper runtime GPL-3.0, weights repo MIT và dataset
VAIS1000 CC-BY-4.0 theo card; quyền cá nhân giọng tổng hợp cho video thương mại chưa xác minh, **NOT_CLEARED**.
Upstream consent assertion của VieNeu không phải kiểm toán độc lập. Xem
[MODEL_CATALOG](MODEL_CATALOG.md) và [notices cùng nguồn chính thức](THIRD_PARTY_NOTICES.md).

Không chấp nhận điều kiện gated của quangdung/Piper_checkpoint, không tải checkpoint đó. Chọn public
VAIS1000 cho thử nghiệm cục bộ có ghi provenance. KhanhTTS chỉ khảo sát: weights + tokenizer
3,256,009,772 byte trước dependencies/cache; Torch/CUDA/FP16, fit GPU local 4 GiB chưa được kiểm chứng,
không có minimum VRAM được tác giả xác minh cho máy này. Chưa tải hoặc thực thi.

Snapshot dung lượng lúc `2026-11-28T14:44:56Z`: tổng assets **3.538 GiB** (3,799,065,512 byte logical).
Phát sinh Phase 2 **0.947 GiB** / 5 GiB.
Ổ E còn **31.65 GiB**; tổng dưới 25 GiB, dự trữ trên 10 GiB.
Đếm logical bảo thủ cả file hardlink; không coi đó là physical allocation chính xác.
Giữ nguyên SHA-256 và mtime của 19 WAV có trước Phase 2,
không xóa assets cũ, không tải lại 21 file model hợp lệ.

## Đo hiệu năng thật

8 trường hợp × 5 giọng = **40/40 WAV thành công**. Lựa chọn: nano-my-duyen, nano-truc-ly,
turbo-truc-ly, turbo-my-duyen, piper-vais1000-0. Cùng nguyên văn trong mỗi case; tham số native:
Nano seed=0/speed=1; Turbo không seed/speed (temperature=.8, top_k=25, top_p=.95, max_new_frames=300,
repetition_penalty=1.2, chunk<=140, babble retries=0); Piper speed=1 -> length_scale=1, speaker_id=0.
Piper noise defaults lấy từ config đã pin. Không emotion control.
Lock tái lập môi trường không bảo đảm output Turbo/Piper giống từng byte khi sinh mới vì không có seed;
preview hợp lệ được giữ và tái sử dụng theo fingerprint.

| Engine | WAV | Load median (s) | Inference median (s) | RTF median | Max worker-tree RSS (MiB) | Model VRAM (MiB) | Tổng audio (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| vieneu-nano | 16 | 1.453 | 5.006 | 0.348 | 466.1 | 0 | 271.00 |
| vieneu-turbo | 16 | 3.331 | 10.887 | 0.837 | 1869.1 | 0 | 232.98 |
| piper | 8 | 0.713 | 0.710 | 0.076 | 268.0 | 0 | 92.13 |

Từng request dùng worker mới, CPU 2 thread, native mono PCM16: Nano 24 kHz, Turbo 48 kHz, Piper 22.05 kHz.
Load chỉ đo khởi tạo model, không gồm Python/import; worker wall và generation wall có trong manifest.
Đây là cold process, OS file cache không bị purge; không gắn nhãn cold boot vật lý hoặc warm inference.
RTF=inference/audio; RSS tree lấy mẫu 50 ms cộng launcher, OS peak từng worker có riêng trong manifest.
VRAM model=0 do CPUExecutionProvider/CUDA disabled; không trừ VRAM của app khác để suy diễn số đo.
GPU context: `name, memory.total [MiB], memory.used [MiB] / NVIDIA GeForce RTX 3050 Laptop GPU, 4096 MiB, 0 MiB`.
Snapshot nvidia-smi trong lúc ba worker đang chạy nằm ở [gpu-observation.json](evidence/phase2/gpu-observation.json).
VRAM global quan sát được 0 MiB; WDDM có thể trả N/A cho attribution từng process, nên không nhận đó
là phép đo chính xác VRAM riêng của từng model. Các adapter được cấu hình CPU, không cấp phát GPU.
Các đoạn corpus ngắn, kể cả đoạn nhiều dấu câu dưới 600 ký tự; **không chứng minh long-form** 5–60 phút.
Không đánh giá omission, tên Nhật, phát âm, cảm xúc hay độ tự nhiên bằng các số hiệu năng này.

RAM guard Phase 1B: log cũ ghi thiếu available RAM, không đủ snapshot để tái dựng số byte lịch sử.
Phase 2 ban đầu tái hiện resource block thật: `ResourceLimitError('Insufficient available RAM: 1502 MiB available, 2048 MiB required; guard unchanged')`. Sau Owner giải phóng RAM, các lượt Turbo
qua ngưỡng 2048 MiB và sinh WAV thành công; không hạ guard. Guard Nano vẫn 768 MiB, Piper 512 MiB.
Turbo 2048 MiB là allowance kỹ thuật bảo thủ, không phải minimum chính thức của upstream. Lỗi mới lưu
snapshot available/required chính xác trong failure.json/export; không tự retry hoặc chuyển giọng.

## Bằng chứng kiểm thử

- **87 passed, 0 skipped**, 0 failures/errors; gồm toàn bộ hồi quy 1A/1B,
  Nano thật, kill worker/app rồi retry cùng job, Turbo/Piper WAV thật. [JUnit](evidence/phase2/pytest.xml),
  [log](evidence/phase2/pytest.log), [quality gate](evidence/phase2/quality-gate.json).
- Offline: discovery/ID uniqueness/routing/native rates/capabilities; ratings/favorites persistence;
  cache/preview corruption; no duplicate retry output; model checksum/incomplete/resume; SQLite migration;
  bounded comparisons/config, RAM/disk budget; không tải model trong default suite.
- Ruff lint/format PASS. App/VieNeu/Piper exact locks 58/
  82/7 gói,
  dependency checks PASS. Bootstrap lặp 2 lượt đều skip cả 3 installer; chặn network trong valid install vẫn PASS.
- [UI 2A](evidence/phase2/2a-ui.json), [UI 2C](evidence/phase2/2c-ui.json): localhost 200, filter thực tế,
  corpus 8 case, so sánh cả ba engine qua endpoint, download CSV/JSON, audio reuse không thêm job hay điểm Owner.
- [UI đang chạy](evidence/phase2/ui-running.json): generate thực qua Voice ID Piper, speed=1.25 áp dụng
  length_scale=0.8; không gửi seed không hỗ trợ. UI localhost không public share.
- [Audit cuối](evidence/phase2/final-audit.json): model files không thay đổi, WAV cũ bảo toàn, storage,
  source tree không chứa weights/audio/env/secrets. Không push/merge; Git hiện vẫn là repo chưa có commit
  từ bootstrap. Không remote GPU/training/paid API/Docker/Redis/microservices/AI-Storytelling.

## Mở giao diện và nghe

UI: `http://127.0.0.1:7860` (localhost, không share public).
Khởi động lại bằng `scripts/Start-Studio.ps1` tại repo canonical.
Preview index: `E:\AI-Content-Studio\AI-Assets\voice-studio\evidence\phase2\previews\index.html`.
Preview manifest: `E:\AI-Content-Studio\AI-Assets\voice-studio\evidence\phase2\previews\previews.json`.
Benchmark JSON: `E:\AI-Content-Studio\AI-Assets\voice-studio\evidence\phase2\configured-benchmark.json`.
CSV tổng 40 kết quả: `E:\AI-Content-Studio\AI-Assets\voice-studio\evidence\phase2\benchmark-all.csv`; từng case cũng có CSV/JSON link trong manifest.
Audio lưu `outputs/<job_id>/narration.wav`, bảng dưới ánh xạ đủ 37 preset thực tế.

| Voice ID | Tên upstream | Engine | Preview job |
|---|---|---|---|
| `nano-adam` | Adam | vieneu-nano | `7dd30dde5b204207abff86856b3b6e86` |
| `nano-ai-han` | Ái Hân | vieneu-nano | `8e5d16a80ad548eb82297e745a553f77` |
| `nano-anh-khoi` | Anh Khôi | vieneu-nano | `0343a584982a4f21812198e6ca241b41` |
| `nano-duc-tri` | Đức Trí | vieneu-nano | `ba13c343f8c849f499ac7594d938c621` |
| `nano-huu-quan` | Hữu Quân | vieneu-nano | `0684df544509430683860248a34c7473` |
| `nano-mai-anh` | Mai Anh | vieneu-nano | `781271abcbb841d18f194b2a49f9d5b7` |
| `nano-manh-dung` | Mạnh Dũng | vieneu-nano | `6d8836d83db846ca9edf8d255e2abe74` |
| `nano-minh-quan` | Minh Quân | vieneu-nano | `b885a10b753148b598039a41fc121d89` |
| `nano-my-duyen` | Mỹ Duyên | vieneu-nano | `350f520c76624ab6b96303e4fb7bbb45` |
| `nano-truc-ly` | Trúc Ly | vieneu-nano | `6cb1abc36f3a489bb24d12e753d8e3d0` |
| `nano-xuan-tien` | Xuân Tiên | vieneu-nano | `f6ac16fe4896456fab9e212448f0cd70` |
| `turbo-adam` | Adam | vieneu-turbo | `a41c80ed7caa4d7e997d0fb3988fd9b0` |
| `turbo-adam-bua` | Adam bựa | vieneu-turbo | `2888f83ffbac4b0483273e787705d089` |
| `turbo-doan-trang` | Đoan Trang | vieneu-turbo | `2934777fcd26414ba6e118383ac5f74f` |
| `turbo-duc-tri` | Đức Trí | vieneu-turbo | `1d525fa05f334dbd88a717452b0e085b` |
| `turbo-hai-dang` | Hải Đăng | vieneu-turbo | `6e93366a5ddd4db5a899e2b3c4b9f004` |
| `turbo-kim-thanh` | Kim Thanh | vieneu-turbo | `3caca17971944aaeb858d47d232f9612` |
| `turbo-mai-anh` | Mai Anh | vieneu-turbo | `5be8aaf379a64f4880a875c14e87d2b3` |
| `turbo-minh-duc` | Minh Đức | vieneu-turbo | `991dbf4e9d4f4f9aadce9d2cf3d77372` |
| `turbo-minh-triet` | Minh Triết | vieneu-turbo | `cad487ce6bd041d0a9af6f1740c1c2d3` |
| `turbo-my-duyen` | Mỹ Duyên | vieneu-turbo | `2aafc85264de4b8faee077c8b440297a` |
| `turbo-ngoc-huyen` | Ngọc Huyền | vieneu-turbo | `9f473f1e653a4c5799bbf2f5a6dafcb2` |
| `turbo-ngoc-linh` | Ngọc Linh | vieneu-turbo | `539e59ffd42e41d4a834f2b008723acb` |
| `turbo-ngoc-tran` | Ngọc Trân | vieneu-turbo | `6b72564ef1e94f05b14212f215d26927` |
| `turbo-pham-tuyen` | Phạm Tuyên | vieneu-turbo | `b75d0ad8585742af8736eaa88573d0a6` |
| `turbo-quang-son` | Quang Sơn | vieneu-turbo | `f6dbe859807b42f28e9bda498891e0b7` |
| `turbo-quoc-tuan` | Quốc Tuấn | vieneu-turbo | `996f6ffc0d6c4bc285b6ce0f12870205` |
| `turbo-quynh-anh` | Quỳnh Anh | vieneu-turbo | `a967038137594abbb7894964725e7464` |
| `turbo-thai-son` | Thái Sơn | vieneu-turbo | `995d285fb55a434983c777aa1b3d498e` |
| `turbo-thanh-binh` | Thanh Bình | vieneu-turbo | `536d5e822a544fce81555775b59c26dd` |
| `turbo-thien-minh` | Thiện Minh | vieneu-turbo | `c79cc061afa24255b7f0f1182723f609` |
| `turbo-thien-tam-duc` | Thiền Tâm Đức | vieneu-turbo | `a9bf44b9a2a04cec98dc82d61c736ad7` |
| `turbo-thuc-doan` | Thục Đoan | vieneu-turbo | `14f4a8c2ba704c01a92350ae73ad401a` |
| `turbo-thuy-dung` | Thùy Dung | vieneu-turbo | `25f208cf62d7424198a633be8b9b66eb` |
| `turbo-truc-ly` | Trúc Ly | vieneu-turbo | `9510bb002d8d43949dffe01c8307739f` |
| `turbo-xuan-vinh` | Xuân Vĩnh | vieneu-turbo | `3c8ae692578844848833fadf0328cb50` |
| `piper-vais1000-0` | VAIS1000 · speaker 0 | piper | `6a94388775e241cd91c412b774d68ca5` |

## Blocker và Phase 3

Không còn blocker kỹ thuật cho 3 engine trong cấu hình đã kiểm thử khi đủ RAM. quangdung gating,
KhanhTTS hardware/rights và commercial voice identity của Piper vẫn chưa giải quyết; không được suy diễn
Engineering PASS thành quyền phát hành hoặc Voice Quality Approval.

Owner nghe 37 preview, chấm 5 tiêu chí và chọn 2–5 favorites; chú ý tên Nhật/số/đơn vị, thiếu/lặp từ và
phụ âm cuối. Tiếp theo làm segment production: chia script, duyệt/tạo lại từng đoạn, giữ hash audio đã duyệt,
resume script và pilot thực 5–10 phút. Sau đó mới mở rộng 30–60 phút, pronunciation dictionary có scope,
ASR/alignment với uncertainty, quyền reference/voice. Chỉ khảo sát remote compute sau phê duyệt riêng,
không có dispatch hoặc fine-tuning trong Phase 2.
