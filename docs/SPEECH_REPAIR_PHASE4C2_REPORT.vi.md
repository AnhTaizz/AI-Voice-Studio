# Phase 4C.2 — VieNeu Turbo Speech Repair

2026-12-02 (Asia/Bangkok), kế thừa `8a271e9`, canonical main vẫn `0a6cf2c`.
**Đã hoàn thành 4 candidate đủ nội dung, sẵn sàng nghe; hiệu quả sửa “hơ-n” CHỜ OWNER ĐÁNH GIÁ.**
Không tự chọn winner, thay segment hoặc export pilot V2 trên dữ liệu thật.

## Nghe ngay

| Nhóm | Các bản đang có | Link Quality Lab |
|---|---|---|
| Đoạn 12 | A: baseline; C: ba phần đã resume đầy đủ, sampling baseline; trial-temperature-0.70: nguyên segment, đổi temperature | [Nghe đoạn 12](http://127.0.0.1:60815/quality?run=7945a43660e9583a3b7d62804f3dfb47) |
| Đoạn 16 | A: baseline; trial-temperature-0.70 | [Nghe đoạn 16](http://127.0.0.1:60815/quality?run=9a1b1fa91bb8b241fd6aab4e3b0ef1d3) |
| Đoạn 19 | A: baseline; trial-temperature-0.70 | [Nghe đoạn 19](http://127.0.0.1:60815/quality?run=c252b9e71648d78984f6a3a9d14af022) |

Bấm **Nghe bản…** để nghe blind, rồi **Hiện cấu hình** để thấy voice/reference/model/sampling.
Nhãn “trial-temperature-0.70” là một lượt sinh ngẫu nhiên, không phải bản đã thắng.
Mở **Đánh dấu lỗi / nghe lại theo mốc** để ghi nhận đúng vị trí vấp. Baseline có mốc “hơn” từ ASR
cũ để mở nhanh; không áp những timestamp đó như forced alignment lên candidate có duration khác.

Sáu WAV pause A/B của Phase 4C.1 được giữ nguyên, không tạo lại và không đổi default:
[12–13](http://127.0.0.1:60815/quality?run=d35f38c07a16218e12fffaa18499abd7) ·
[16–17](http://127.0.0.1:60815/quality?run=cca7f4500ab59ad83e337e330c1b9dbf) ·
[19–20](http://127.0.0.1:60815/quality?run=0dc66fb1326cea448640030f6a5d4fa5).
Ngắt nghỉ tự nhiên hơn hay không vẫn cần Owner nghe; không lấy QC/ASR để quyết định.

## 1. Resume thật, không tạo lại phần hợp lệ

Hai WAV C12 cũ (5,20 s / 6,48 s) được kiểm size, mono PCM16 48 kHz, manifest SHA và native job trước
khi tái sử dụng. Cả hai giữ nguyên checksum/mtime. Phần duy nhất còn thiếu là câu 26 ký tự có “hơn”.
RAM lúc đầu 1765224448 B (~1,64 GiB), thấp hơn guard 2 GiB. Không thử nạp Turbo, không đóng app Owner.
Sau khi Owner giải phóng RAM, đo thực tế 3970490368 B (~3,70 GiB) trước khởi tạo service và
3722944512 B (~3,47 GiB) trước phần thiếu; guard vẫn kiểm lại ngay trước từng inference.

Phần C12 cuối sinh thành công: job `e8fc65b0db354d5a91ec78cc3dfeb6b4`, **1,60 s**, inference **2,923 s**,
load **6,309 s**, peak worker RAM **1129041920 B (~1,05 GiB)**, RTF **1,827**. Đúng một internal chunk,
phoneme giống chunk cuối baseline. Không sửa từ “hơn”. Đoạn 12 được ghép đủ và đưa vào Lab trước khi
thử candidate thứ hai. Sau đó mới lần lượt chạy đoạn 16, 19.

C12 được finalization thành native job có text đầy đủ và provenance ba source job; đây là ghép artifact
đã sinh, không giả làm một inference mới, không override cache cũ. Các WAV source/candidate đều giữ lại.

## 2. Kết quả thật và resource usage

| Candidate đủ nội dung | Duration | Inference | Load | Peak RAM worker | RTF |
|---|---:|---:|---:|---:|---:|
| C12 — resume ba phần, baseline sampling, semantic assembly | 13,61 s | 34,944 s* | 24,144 s* | 1360838656 B | 2,568* |
| D12 — temperature 0,70 | 13,22 s | 20,851 s | 3,640 s | 1493135360 B | 1,577 |
| D16 — temperature 0,70 | 14,63 s | 24,228 s | 4,935 s | 1449009152 B | 1,656 |
| D19 — temperature 0,70 | 14,40 s | 23,281 s | 5,038 s | 1475362816 B | 1,617 |

\* C12 là tổng của ba phần, bao gồm hai phần cũ Phase 4C.1; không tính lại chúng thành chi phí mới.
C12 không phải một lượt full-segment cùng điều kiện với D12: context request và policy ghép khác,
cho nên không dùng bảng này để xếp hạng tốc độ hoặc kết luận riêng tác động segmentation.

**Tỷ lệ sinh hợp lệ: 4/4 lượt TTS mới thành công** (phần cuối C12 + D12/D16/D19), không retry tự động.
Tạo thêm một native composed job C12, tổng 5 job/attempt mới; không nhầm thành 5 lượt TTS.
Có **4 full candidate** và 7 bản nghe kể cả baseline trong ba nhóm (3/2/2); không vượt ba bản/nhóm.
Peak mới cao nhất khoảng **1,39 GiB**, CPU ONNX, VRAM 0, không GPU remote. Tỷ lệ sửa vấp thực sự
**CHƯA XÁC ĐỊNH** vì chưa có đánh giá nghe của Owner cho các candidate này.

Không load model một lần cho toàn bộ session: workflow native hiện tại tạo subprocess mỗi job để
bảo toàn guard/isolation/history; các load times được ghi thật. Không đổi guard/loader để giảm load.

## 3. “Hơ-n”: điều đã kiểm và điều chưa thể kết luận

Kế thừa evidence: bốn từ “hơn” trong đoạn 12/16/19; original/spoken NFC, dictionary không thay từ,
không Director override, từ không nằm tại internal/Workspace boundary. PCM của 25 đoạn gốc nằm
nguyên từng frame trong pilot. Outer assembly không tạo tách âm bên trong từ. SDK inner join ghi nhận
source edge silence, không trim/fade ở preset path đang chạy. Xem [RCA 4C.1](NARRATION_REPAIR_REPORT.vi.md).

Phase 4C.2 kiểm tiếp từng native request và trace:

- Original/spoken text, voice ID, model revision và reference version giữ nguyên cho mọi candidate.
- Chuỗi normalized phoneme chunks của C12/D12/D16/D19 **giống baseline tương ứng**; C12 phần cuối
  vẫn `hˈəːn`. Không thêm dấu gạch hoặc thay chính tả để che triệu chứng.
- D12/D16/D19 chỉ thay temperature **0,80 → 0,70**. top_k=25, top_p=0,95,
  repetition_penalty=1,2, max_new_frames=300 và frame cap theo phoneme vẫn giữ nguyên.
- Không có `frame_cap_contact_possible` trên các trace này. Cờ false không chứng minh audio không vấp.
- Native public API `OnnxV3LiteEngine.infer` trả **waveform sau codec**, không trả acoustic codes/pre-codec
  signal. `_decode_codes` là private, chuỗi frames nằm trong biến local. Không có return_codes API đã
  review; không monkey-patch SDK, không chạy unsafe loader để lấy dữ liệu đó. SDK source hash được lưu
  trong evidence. Adapter giữ `babble_retries=0`.

Câu cuối baseline và lượt resume cùng dài 1,60 s nhưng waveform không vì thế được coi là giống hoặc phát
âm đúng. Biến thiên duration/waveform trên cùng phoneme cho thấy stochastic output có khác, **không đủ**
để khẳng định “hơ-n” là lỗi ngẫu nhiên hoặc đã hết. Chỉ một draw/cấu hình/segment; không đủ số lần nghe
được gắn nhãn để phân biệt lỗi tái diễn có hệ thống với một draw lỗi. Chưa phân lập decoder so với codec.

Whisper từng nhận đúng cả bốn từ “hơn” dù Owner nghe thấy tách âm. Không dùng text ASR đúng hoặc QC
kỹ thuật PASS thay cho nghe. Không tự cho điểm naturalness, không tự chọn candidate thắng.

## 4. Selective repair đã nối đủ workflow

**Đánh dấu lỗi → tạo candidate đúng segment → nghe A/B → Chọn bản này → Thay đúng segment bằng bản
đã chọn → project/export**, hoặc **Phiên bản → Khôi phục bản này**.

1. Dấu lỗi giữ checksum, timestamp, segment; không đồng nghĩa chọn giọng thắng.
2. Tại baseline A, phần repair cho tạo đúng một candidate với baseline-repeat / temperature 0,70 /
   repetition penalty 1,10 được backend hỗ trợ; một yếu tố mỗi trial. Candidate đủ nội dung đã có thì
   dùng lại native job, không sinh lại do double-click/request lặp. D12 đã có và C12 đủ quota nên không
   sinh tiếp trong nhóm 12. Không tự dispatch khi chỉ mở trang.
3. **Chọn bản này** là lựa chọn sau nghe; chưa đổi production. Khi candidate được chọn, nút thay segment
   mới hiện trong panel. Thao tác thay riêng biệt cần listening approval, text hashes, native job/WAV SHA,
   expected-current SHA và đúng model/voice/reference. Source text đổi trong lúc mở tab sẽ bị từ chối.
4. Thay đúng một `current`, append version mới, giữ text/dictionary và mọi segment khác, đặt review
   NEEDS_REVIEW và báo export stale. Không tự duyệt production hoặc đổi sampling của toàn project.
5. Export lần sau dùng duration thực tế, tính lại timestamp và SRT; parameters của native version được
   lưu trong manifest. Bản export cũ không đổi. Ở **Phiên bản**, Owner nghe/download và chủ động khôi
   phục một version tương thích của đúng segment; history không bị xóa.

Đã kiểm đầy đủ bằng synthetic disposable fixtures, kể cả candidate khác duration, stale SHA bị từ chối,
không có Owner preference không được apply, old export không đổi, unrelated segments giữ SHA/version,
SRT mới đổi và rollback được. Browser cũng đi trọn chuỗi trên fixture và xác nhận checksum các đoạn khác.
**Không chạy thao tác chọn/apply/export này trên pilot live**; Owner chưa chọn candidate hay pause.

Dữ liệu thật chỉ được bổ sung candidate vào ba nhóm Lab. Pilot `6a4ca5b1c2cf459f9929604691b4b490` giữ
25 current SHA/versions và export gốc. Chưa có pilot V2.

## 5. Validation, storage và bảo toàn

- **221 regression PASS / 5 opt-in skips**, 385,67 s. Các real Turbo WAV ở trên là runtime evidence;
  không lấy các tests mock làm bằng chứng chất lượng giọng.
- **9 browser PASS** (1,2 phút), gồm Corpus case trước đó timeout và một case repair E2E mới đúng phạm vi.
  Không có case còn thiếu; lint/typecheck/Prettier/build PASS.
- Live localhost: **6 run / 13 audio variants** khớp checksum, playback/seek/mobile PASS; không ghi thử
  Owner winner/feedback lên dữ liệu live.
- **1765/1765 WAV cũ nguyên size/mtime/SHA**, 1780 paths tổng. 15 WAV paths mới gồm source/attempt/
  output/cache và bản ghép của 4 candidate, không phải 15 câu mới. Hai partial và sáu A/B cũ nguyên vẹn.
- SQLite integrity `ok`, registry schema 3 / production schema 2 không đổi. Không xóa/sửa project,
  dictionary, ratings, jobs cũ hoặc .env/staging. Ba Quality Lab rows được append candidate/source metadata;
  một engine-validation telemetry row cập nhật. Thêm 5 native jobs/attempts. Owner reviews vẫn None,
  không tự áp lựa chọn. Database đã backup trước công việc.
- Assets logical **6962036460 B**, tăng Phase 4C.2 **16684043 B (~15,91 MiB)**. Phase-3 growth
  3157311071 / 3221225472 B, còn **63914401 B (~60,95 MiB)** trong cap; không xóa audio để lấy chỗ.
  Free disk lúc kết thúc inference 19506941952 B, vẫn vượt reserve 10 GiB. Budget guard giữ nguyên.

Budget còn lại thấp hơn reservation export 3×PCM của pilot dài và thấp hơn 64 MiB reserve cho một
native synthesis mới. Do đó, chưa hứa chạy thêm trial hoặc export long-form V2 trong budget hiện tại;
Owner cần nghe chọn pause/candidate và xem storage trước bước đó. Không tự tăng cap.

Evidence local: `.local/voice-studio/phase4c2-20261202/` có DB backups, inventory trước/sau, partial SHA,
resume state/logs, native job manifests/metrics, phoneme/sampling identity checks, budget, runtime source
observation, regression/browser reports và live screenshots. Không commit WAV/env/SQLite/models/secrets.
[ADR 0042](SPEECH_REPAIR_PHASE4C2_DESIGN.md). Main `0a6cf2c`; chưa push/merge. Quyền thương mại PENDING;
Qwen ARCHIVED/NOT_SELECTED, VoxCPM2 DEFERRED. Không model mới, fine-tuning, GPU remote hoặc paid compute.