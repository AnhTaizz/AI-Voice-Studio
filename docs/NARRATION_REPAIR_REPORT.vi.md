# Phase 4C.1 — Natural Narration & Speech Repair

2026-12-02 (Asia/Bangkok), kế thừa `478696d`, main vẫn `0a6cf2c`.
**PARTIAL: A/B pause + chẩn đoán + feedback đã dùng được; candidate C/D đầy đủ BLOCKED_RESOURCE.**
Chưa chứng minh bản nào nghe tự nhiên hơn, chưa sửa xong lỗi tách âm “hơn”, chưa tạo pilot V2.
Không fine-tune, model TTS mới, GPU remote, paid compute, push hoặc merge.

## Nghe trực tiếp

Trong Lab, bấm **Nghe bản 1/2** để nghe blind, rồi **Hiện cấu hình** để biết baseline/adaptive.
Chỉ bấm **Chọn bản này** sau khi chính Owner nghe; không tự áp cấu hình vào production.

| Nhóm | Link | Nội dung |
|---|---|---|
| Pause sau đoạn 12 | [A/B 12–13](http://127.0.0.1:60815/quality?run=d35f38c07a16218e12fffaa18499abd7) | Cuối câu, cùng PCM |
| Pause sau đoạn 16 | [A/B 16–17](http://127.0.0.1:60815/quality?run=cca7f4500ab59ad83e337e330c1b9dbf) | Chuyển đoạn, cùng PCM |
| Pause sau đoạn 19 | [A/B 19–20](http://127.0.0.1:60815/quality?run=0dc66fb1326cea448640030f6a5d4fa5) | Chuyển đoạn, cùng PCM |
| Raw có “hơn”, đoạn 12 | [Nghe raw 12](http://127.0.0.1:60815/quality?run=7945a43660e9583a3b7d62804f3dfb47) | “Mưa bắt đầu nặng hạt hơn.” |
| Raw có “hơn”, đoạn 16 | [Nghe raw 16](http://127.0.0.1:60815/quality?run=9a1b1fa91bb8b241fd6aab4e3b0ef1d3) | “tốt hơn”, “gọn gàng hơn” |
| Raw có “hơn”, đoạn 19 | [Nghe raw 19](http://127.0.0.1:60815/quality?run=c252b9e71648d78984f6a3a9d14af022) | “giá cao hơn” |

Mỗi bản có **Đánh dấu lỗi / nghe lại theo mốc**: bật player của phần này, nhập/chọn mốc giây, chọn
Vấp từ / Phát âm sai / Nghỉ quá dài / Nghỉ quá ngắn / Thiếu tự nhiên, rồi **Lưu dấu lỗi**.
Dấu đã lưu gắn SHA audio và segment; bấm dấu để nghe từ trước mốc 1,5 s. Trong nhóm raw có nút
**Nghe quanh từ “hơn”** dùng timestamp ASR ước lượng. Chọn bản tốt nhất và ghi dấu lỗi là hai thao tác riêng.
Không cần chọn winner để lưu lỗi. Không ghi feedback kỹ thuật giả vào pilot live thay cho Owner.

[Pilot gốc 5:56](http://127.0.0.1:60815/quality?run=6933345c667f3444f3dd51a8882c1ccb) không đổi.
Có thể đánh dấu trực tiếp pilot; timestamp của player này tính trên toàn bản, raw group tính từ đầu segment.

## Root cause: điều đã xác minh

1. **Original / dictionary / Unicode:** bốn từ “hơn” ở đoạn 12, 16 (hai lần), 19 đều giữ nguyên trong spoken
   text, NFC, không ký tự format-control. Dictionary fingerprint rỗng, pronunciation provenance rỗng;
   không thay “hơn” thành “hơ-n” hoặc cách viết sai. Không sửa dictionary của Owner.
2. **Director:** pilot không có plan/realization được áp; không có speed/pitch/emotion mapping ảnh hưởng.
3. **Workspace:** baseline `legacy-280-v1`, 25 segment. Đoạn 12 gom cuối một đoạn văn và câu đầu đoạn
   sau vào một request; đây là hạn chế tổ chức context. Nhưng SDK bên trong đã nhận biết paragraph.
4. **Internal chunking / normalization:** từng từ “hơn” nằm trọn trong một chunk, không tại điểm chia.
   Trace phoneme đều là một đơn vị `hˈəːn`. Bốn frame-cap flags false; điều này không chứng minh waveform
   không lỗi. Hai phần C được sinh sau đó có normalized text/phonemes giống hệt hai chunk cũ, nên đổi
   Workspace granularity đơn thuần chưa tạo bằng chứng cải thiện đầu vào phonetic hoặc chất lượng.
5. **Raw / assembly:** đã đọc và so sánh PCM — **25/25 segment nằm nguyên từng frame trong pilot**.
   Vì vậy, tách âm bên trong từ mà Owner nghe trong export đã nằm trong tín hiệu trước outer assembly;
   không do cắt/ghép giữa hai Workspace segment. Chưa xác định được chính xác instance nghe lỗi vì Owner
   chưa chỉ timestamp. Chưa có WAV trước codec/unjoined internal chunks, nên không quy chắc cho decoder,
   codec hay cách engine hiện thực âm cuối. Sampling chưa được chứng minh là nguyên nhân.
6. **Silence trimming:** SDK preset gọi `join_audio_chunks(..., silence_ps=...)`, giữ chunk arrays và chỉ
   bù silence còn thiếu; không gọi `trim_and_fade` ở đường chạy này. Workspace cũng giữ nguyên source PCM,
   không trim/fade/resample/normalize loudness. Sự hiện diện hàm trim trong SDK không có nghĩa nó đã chạy.
7. **Pause đã xác minh:** Workspace `legacy-fixed-v1` cộng 0,35 s cố định ngoài trailing/leading silence
   có sẵn. Đây là phần pause cộng thêm có thể cô lập/sửa ở hậu xử lý; không sửa được vấp bên trong từ.

## Mốc “hơn” để kiểm tra

| Đoạn | Raw, giây | Pilot gốc, giây | Cụm |
|---|---:|---:|---|
| 12 | 12,90–13,12 | 169,94–170,16 (~2:50) | nặng hạt hơn |
| 16 | 4,98–5,22 | 216,68–216,92 (~3:37) | tốt hơn |
| 16 | 6,56–6,84 | 218,26–218,54 (~3:38) | gọn gàng hơn |
| 19 | 5,76–5,94 | 260,96–261,14 (~4:21) | giá cao hơn |

Đây là **ASR estimates**, không forced alignment hay xác nhận vị trí chính xác của âm “n”. Whisper nhận
đúng cả bốn từ “hơn”; do đó transcript trông đúng vẫn có thể bỏ sót hiện tượng tách âm mà Owner nghe.
Không dùng timestamp/duration ASR để kết luận phát âm đúng.

## Bản sửa pause/segmentation

Giữ nguyên default và ba policy cũ. Thêm opt-in `adaptive-semantic-v2`:
continuation 0,08 / dấu phẩy-clause 0,22 / cuối câu 0,42 / chuyển đoạn 0,65 / explicit scene marker 0,90 s.
Đây là cấu hình để nghe thử, chưa phải nhịp kể tối ưu được duyệt. Scene chỉ nhận marker rõ (`***`, `---`,
`###`), không dùng suy diễn ngữ nghĩa. Paragraph có whitespace ở cuối được nhận đúng.

Đo trailing + leading silence trên cửa sổ 10 ms, chỉ chèn `max(0,target-existing)` frame zero. Không xóa
silence đã có, không cắt âm cuối hoặc ép khoảng lặng dài xuống target. Pause đã nằm bên trong raw vẫn
được giữ. Các mức pause khác nhau không thể thay thế đánh giá ngữ cảnh bằng tai.

| Khe nối | A baseline thực đo | B adaptive v2 thực đo | Độ dài A / B |
|---|---:|---:|---:|
| 12 → 13, sentence | 0,68 s | 0,42 s | 25,46 / 25,20 s |
| 16 → 17, paragraph | 0,69 s | 0,65 s | 28,69 / 28,65 s |
| 19 → 20, paragraph | 0,70 s | 0,65 s | 27,72 / 27,67 s |

**Sáu WAV A/B đã tạo**, không TTS lại; từng đoạn PCM trong cả A/B đã kiểm frame-exact với source.
Chênh lệch 0,26 s ở nhóm 12 lớn hơn hai nhóm còn lại. Chưa chấm nhóm nào tốt hơn bằng metrics.
Các nhóm này chưa chứng minh hiệu quả ở scene/comma hoặc tất cả paragraph của một truyện dài.

Thêm `narration-phrases-v2`: paragraph-first rồi dùng splitter sentence/clause/protected name hiện có,
max 140 ký tự, giữ exact source slices và không chia trong từ/cụm được bảo vệ. Với input quá dài không
có boundary an toàn thì từ chối, không cắt âm tiết hay thay Unicode. Không tự thay pinned SDK chunker.
Hai chunk C đầu trùng chunk baseline là evidence giới hạn của thay đổi này, không che bằng tuyên bố
“segmentation cải tiến đã làm giọng tự nhiên”. Chưa chọn làm baseline.

## Speech Quality Checker

Tái sử dụng faster-whisper Base INT8 đã pin; không tải model/dependency, không gửi audio ra API.
Đọc ba WAV production gốc (13,48 + 14,83 + 14,30 = 42,61 s), một lần load 1,764 s.
Inference 9,100 / 9,647 / 13,760 s; RTF 0,675 / 0,651 / 0,962; peak sampled RAM **350785536 B (~335 MiB)**,
CPU INT8, GPU false. Không ghi đè transcript/corpus review và không import trùng raw.

So spoken text thực tế (đã qua dictionary) với ASR NFC/casefold: đánh dấu possible omission,
addition/repetition hoặc recognition/pronunciation mismatch; word duration >0,9 s, quiet interval >0,85 s,
abrupt edge energy là tín hiệu khác. Ba baseline có 9/4/6 nghi vấn, phần lớn có thể do Whisper đọc nhầm
như “Linh”, “phong thư”, “Mưa”. Không coi đó là số lỗi TTS đã xác nhận.

`automatically_rejected=false`, `content_verified=false`, trạng thái LISTENING_REVIEW_REQUIRED.
Giới hạn: chưa forced alignment, chưa phát hiện âm tiết kéo dài/tách âm đáng tin cậy, không đo naturalness,
không tự loại WAV vì transcript ASR sai. Raw được giữ dù checker báo nghi vấn. API/cache/loader/2 GiB
RAM guard và khóa loại trừ model vẫn được dùng. Dấu lỗi nghe do Owner mới là evidence cần bổ sung.

## Selective regeneration: kết quả thật và blocker

Dùng request mới cùng text/voice/reference; không đổi current version của 25 segment pilot.
C dự kiến là một candidate segment 12, ghép ba exact slices (94/122/26 ký tự), baseline sampling.
D dự kiến một candidate cho mỗi đoạn 12/16/19, chỉ đổi temperature 0,70, giữ các sampling parameters
được backend hỗ trợ. Tổng tối đa hai candidate mới cho đoạn 12, một cho 16/19; không auto chọn winner.

Lượt đầu bị RAM guard chặn trước Turbo (1057 MiB <2048 MiB), không tạo audio. Sau khi regression kết
thúc và dừng đúng server fixture do phiên này mở, RAM vượt guard; sinh được hai phần C rồi guard lại
chặn phần thứ ba (2010 MiB <2048 MiB). Các lần kiểm sau vẫn dao động dưới ngưỡng; giữ guard, không
đóng ứng dụng Owner. Không dùng CPU/GPU fallback, không tự nới RAM/storage.

| Artifact mới | Audio | Inference / load | Peak RAM | Trạng thái |
|---|---:|---:|---:|---|
| C12 phần 1 | 5,20 s | 12,452 / 10,169 s | 1360838656 B | WAV hợp lệ, partial |
| C12 phần 2 | 6,48 s | 19,568 / 7,666 s | 1268043776 B | WAV hợp lệ, partial |
| C12 phần 3 + D12/D16/D19 | — | — | — | BLOCKED_RESOURCE / NOT_RUN |

[Nghe partial 1](http://127.0.0.1:60815/api/v1/audio/017153f07f3148eba69e110c6dd4857a) ·
[Nghe partial 2](http://127.0.0.1:60815/api/v1/audio/1fdb9443226048f2bc1676b9dbf80cf3).
Hai phần này không chứa câu “Mưa bắt đầu nặng hạt hơn” chưa sinh; không công bố chúng như candidate
đủ nội dung hoặc minh chứng sửa “hơ-n”. Chúng có phoneme/chunk text giống baseline tương ứng;
khác waveform từ stochastic decoding không chứng minh segmentation là nguyên nhân.

**0 candidate full segment hoàn chỉnh**, **2 partial TTS WAV hợp lệ** giữ nguyên; không giả lập C/D PASS.
A/B pause là sáu WAV ghép lại, không phải sáu lần sinh giọng mới. Ba raw groups trỏ audio cũ không copy.
Chưa đủ evidence để tạo pilot V2 hoặc thay defaults. Sampling chưa được kiểm thực tế trong Phase 4C.1.

## Validation và bảo toàn

220 offline PASS / 5 opt-in skips (379,81 s); ba targeted repair tests trên source cuối PASS (6,02 s).
Browser: 7/8 PASS lượt đầu; Corpus import vượt timeout 5 giây khi máy áp lực tài nguyên, chạy lại riêng
không sửa source: 1/1 PASS (12,3 s). Cả tám ca có PASS; quality test kiểm lưu dấu theo SHA/segment,
reload/replay và Owner review cũ không đổi. Real localhost đã kiểm sáu run/chín audio variants: checksum,
playback, seek panel, mobile overflow, không ghi Owner feedback kỹ thuật. Lint/typecheck/build PASS.

Evidence nằm `.local/voice-studio/phase4c1-20261201/` và external assets: DB backup trước, inventory SHA,
RCA/timeline, source/assembly PCM proofs, ASR cache/metrics, requests/partial jobs, resource exceptions,
A/B manifests, browser screenshots. Audio/models/env/database/secrets không đưa vào Git. Xem
[ADR 0041](NARRATION_REPAIR_DESIGN.md). Quyền thương mại vẫn PENDING; Qwen ARCHIVED/NOT_SELECTED,
VoxCPM2 DEFERRED. Không nghiên cứu model khác hoặc fine-tune.
## Bảo toàn cuối phiên và budget

Inventory trước/sau: **1753/1753 WAV cũ nguyên size/mtime/SHA**, 1765 đường dẫn WAV tổng cộng.
12 đường dẫn mới gồm 6 WAV pause A/B và các bản output/attempt/cache của 2 partial TTS; không phải 12
candidate full segment. Không thay current/versions của pilot gốc. SQLite integrity `ok`, production
schema 2 / registry schema 3 không đổi. Không xóa/sửa row cũ của project, dictionary, ratings hoặc jobs;
thêm 6 Quality Lab records, 4 jobs/attempts (2 blocked, 2 thành công) và cập nhật một engine-validation
telemetry row. `.env` và staging WIP hash bằng trước. Backup DB đã tạo trước nghiên cứu.

Assets logical 6945352417 B; phase-3 growth 3140627028 / 3221225472 B; disk free 19550896128 B.
Tăng trong Phase 4C.1 **19230434 B (~18,34 MiB)**, thấp hơn giới hạn Owner 95 MiB. Còn khoảng
**76,86 MiB** trong cap tăng trưởng toàn cục. Không xóa WAV để lấy chỗ hoặc nới cap/RAM/safe-loader.
Metadata/audio import nghiên cứu dùng đúng allocation ngắn đã biết và preflight hiện có; reserve cho
study/portable runner mới 128 MiB vẫn giữ nguyên, không dùng cho workload này. No weights/dependency
downloads. Lượt live cuối tiếp tục PASS cho 6 run/9 variants (checksum/playback/seek/mobile); không có
request mutation hoặc Owner review giả trong bước xác minh.

Checkpoint source local của Phase 4C.1 giữ trạng thái PARTIAL và các blocker trên. Các phần đã làm có
thể review riêng; integration 4A–4C vẫn cần Owner duyệt theo kế hoạch cũ, chưa tự bổ sung commit này vào
main. Bước tiếp theo hợp lý là Owner đánh dấu đúng instance “hơ-n” và nghe A/B, rồi xét một thử nghiệm
thay internal chunk layout thật sự hoặc một regeneration/sampling draw khi RAM ổn định. Không suy ra
cần fine-tune hoặc model khác từ kết quả này.