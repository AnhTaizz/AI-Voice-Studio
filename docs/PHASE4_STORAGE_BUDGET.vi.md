# Storage inventory và budget — Phase 4 grant đã được duyệt

> Release update 2026-12-02: Owner đã duyệt và đã kích hoạt thêm đúng **4 GiB** working budget.
> Hai ledger lịch sử giữ nguyên SHA; active ceiling = prior minimum ceiling + 4 GiB = **11.320.918.157 B**.
> Working headroom sau activation khoảng **4,06 GiB**; đĩa trống khoảng **17,72 GiB**, reserve luôn >=10 GiB.
> Overall configured cap 25 GiB giữ nguyên; ceiling 12 GiB bên dưới chỉ là đề xuất trước đó, chưa áp dụng.
> V2 reservation 102.102.436 B đã preflight PASS nhưng chưa export/chọn candidate/pause.
> Xem [ADR 0043](PHASE4_STORAGE_GRANT.md). Nội dung inventory/proposal bên dưới là snapshot trước activation.


Ngày kiểm kê: 2026-12-02. Không xóa, di chuyển hoặc deduplicate audio/model/cache/corpus.
Không sửa `.env`, ledgers hay resource guards. Các số dưới là snapshot, phải preflight lại trước mỗi export.

## Phạm vi và cách đo

Assets tại `E:/AI-Content-Studio/AI-Assets/voice-studio`: **70.860 file**, không traverse reparse links;
không có lỗi scan. Logical **6.962.036.460 B (6,484 GiB)**. Dedup theo NTFS volume/file ID còn
**6.591.213.372 B (6,139 GiB)** nội dung file vật lý duy nhất; allocation trên volume là
**6.697.444.112 B (6,237 GiB)**. Allocation không gồm toàn bộ metadata filesystem/MFT.

2.024 hardlink aliases làm tổng logical đếm thêm **370.823.088 B (353,64 MiB)**; đây không phải các bản sao
vật lý độc lập. Đo bằng `GetFileInformationByHandleEx` FileIdInfo và FileStandardInfo, không dùng `st_ino=0`
của DirEntry trên Windows để suy ra mọi file là một hardlink. Allocation tính một lần cho mỗi file ID.
Phân bổ hardlink giữa nhóm phụ thuộc nhóm được duyệt trước; tổng toàn container mới là số vật lý đáng dùng.

| Nhóm | Logical MiB | Allocated MiB, đã loại hardlink lặp |
|---|---:|---:|
| Models, gồm STT và enrollment đã cài | 1.077,17 | 1.077,23 |
| Corpus raw + normalized audio | 3,26 | 3,27 |
| Corpus clips + metadata | 1,73 | 1,76 |
| Corpus dataset snapshots/exports | 0,03 | 0,04 |
| Voice metadata/evaluations | 0,31 | 0,32 |
| Custom reference artifacts | 0 | 0 |
| Native generation jobs/attempts/receipts | 541,38 | 545,26 |
| Production exports và segment copies | 647,69 | 648,91 |
| Cache | 1.679,23 | 1.350,76 |
| Research evidence trong assets | 205,26 | 207,32 |
| Training checkpoints/adapters | 0 | 0 |
| Python runtimes | 1.520,44 | 1.588,02 |
| Tools | 905,21 | 906,28 |
| SQLite/state và các file còn lại | 57,82 | 58,00 |

Custom references/training bằng 0 nghĩa là không có artifact trong các thư mục tương ứng của container này;
không phải xác nhận sẵn sàng clone/train. Corpus hiện tại là engineering fixture, không corpus người thật
đã cấp quyền clone/training. Preset reference metadata nằm trong model bundle, không tính lại thành corpus.

## Các bản sao cùng nội dung

Đối chiếu SHA-256 của toàn bộ 1.780 WAV trong preservation baseline: **401 nhóm** có nhiều physical file IDs,
phần bản sao thêm **1.061.785.369 B logical**, **1.064.449.528 B allocated (~0,991 GiB)**.
Hardlink đã loại trước phép tính này, không cộng trùng vào content-copy savings. Final preservation xác nhận
hash/size/mtime các WAV không đổi. Các nhóm gồm cache/job/attempt/export/segment copies có chủ đích.

Đây không phải dung lượng có thể tự xóa: manifest/history/cache identity đang tham chiếu từng đường dẫn.
Không có cleanup plan được thực thi. Không hash đầy đủ mọi non-WAV package/cache file để kết luận mức trùng
nội dung toàn container; optional sweep đó được dừng, inventory vật lý và WAV evidence đã đầy đủ cho báo cáo.
Không suy diễn phần non-WAV còn lại là duy nhất hoặc có thể thu hồi.

## Research/evidence local ngoài assets cap

Kiểm kê riêng các thư mục local Phase 4 và Qwen được biết tại `.local/voice-studio/`:
**7,033 GiB logical / 7,065 GiB allocated** trong phạm vi này. Riêng nhóm Qwen khoảng **6,716 GiB allocated**,
chủ yếu disposable dependency/runtime/cache từ nghiên cứu cũ. Không phải model đang được đưa vào production.
Không sửa/xóa chúng. Reparse/symlink entries (1.029 ở dependency research) được bỏ qua, không theo ra ngoài.

Đây là inventory có giới hạn, không full scan ổ E hoặc các project khác; không bao gồm mọi thư mục local cũ.
Không cộng hai container như một phép dedup chéo đã được chứng minh. Các file này không nằm trong logical
assets growth ledger nhưng đã chiếm dung lượng đĩa dùng để tính reserve. Test fixtures/backups/reports của
phiên này cũng được giữ lại; số sẽ tăng nhẹ sau đóng báo cáo.

## Giới hạn hiện hành

Ổ E tổng **166,01 GiB**, trống tại snapshot **17,85 GiB**. Reserve giữ trống **10 GiB**.
Settings resource cap **25 GiB**, cùng hai growth ledgers cùng lúc:

- Phase 2: baseline 2.782.312.839 B, additional cap 5 GiB; growth 4.179.723.621 B.
- Phase 3: baseline 3.804.725.389 B, additional cap 3 GiB; growth 3.157.311.071 B.
- Giới hạn chặt nhất còn **63.914.401 B = 60,95 MiB**. Không phải máy hết ổ đĩa: nested growth cap đang chặn.

`resources.preflight` áp dụng cả tổng assets, reserve và từng ledger; cap Phase 2/3 còn có trần hợp lệ
5/3 GiB trong source. Chỉ đổi biến tổng storage hoặc điền số lớn vào JSON không phải quy trình nâng budget
hợp lệ. Không làm những việc đó trong nhiệm vụ này.

## Ước tính cho sản xuất và corpus

Công thức native 48 kHz, mono PCM16: `R = seconds × 48.000 × 2` B (chưa header).
Pipeline hiện giữ attempt WAV + final job WAV + cache (khoảng 3R); export gồm assembled WAV và bản sao
segment (khoảng 2R); ZIP có thể thêm gần 2R trước nén. Dự phòng metadata, pauses và candidate bị loại riêng.
Các số 7R là budget bảo thủ từ đầu, không phải cam kết ZIP sẽ lớn bằng WAV hoặc mọi lượt sẽ ghi đủ 7R.

| Sản phẩm mới | Một WAV R | Native + export ~5R | Kèm ZIP, dự phòng ~7R |
|---|---:|---:|---:|
| Pilot 10 phút | 54,93 MiB | 274,66 MiB | 384,52 MiB |
| Audio 60 phút | 329,59 MiB | 1,609 GiB | 2,253 GiB |

Mỗi lần sinh lại/chọn thêm candidate và mỗi immutable export có thể tăng tiếp dung lượng. Có đủ budget
không chứng minh Turbo đủ RAM hoặc chất lượng/sustained runtime 60 phút đã đạt.

Corpus với raw PCM cùng định dạng, normalized + full-coverage clips + portable export dự phòng khoảng 4R:
**1 giờ ~1,287 GiB; 10 giờ ~12,875 GiB**. Codec/sampling source, overlap clips, reference versions và số
snapshot làm thay đổi số thực tế. Audio mono 24 kHz cần khoảng một nửa PCM48, nhưng không tự đổi chuẩn corpus.
Reference 3–8 s PCM48 chiếm ~0,27–0,73 MiB/version chưa metadata; enrollment assets hiện đã tính trong models.
Training artifacts hiện 0; checkpoint/optimizer/LoRA budget phải review theo cấu hình tương lai, chưa dự toán
như một training job đã được cho phép.

V2 dùng lại segments hiện có: ~64,50 MiB output, **97,37 MiB reservation** trước export, ZIP kiểm lần nữa.
Cap 60,95 MiB không đủ. Chi tiết và tính lại sau lựa chọn tại [Pilot V2 preparation](PILOT_V2_PREPARATION.vi.md).

## Budget đề xuất để Owner xem xét

**Không áp dụng các con số này.** Đề xuất một giai đoạn Phase 4 mới với working growth allocation **4 GiB**,
tổng assets mục tiêu khoảng **10,48 GiB**, absolute assets ceiling **12 GiB**, luôn giữ **10 GiB free**.
Với snapshot hiện tại, dùng thêm 4 GiB còn khoảng 13,85 GiB free, trước những thay đổi đĩa ngoài Voice Studio.
Ceiling 25 GiB hiện hành lớn hơn headroom thực tế sau reserve, không nên coi là ngân sách có thể tiêu hết.

Phân bổ 4 GiB gợi ý: 2,5 GiB generated/export/history, 1 GiB corpus, 0,5 GiB cache/research/metadata.
Trong generated allocation, dành trước ít nhất 256 MiB cho một V2 export + ZIP và working headroom.
Một pilot 10 phút và một audio 60 phút cùng giữ đủ copies có thể dùng ~2,63 GiB; cần review allocation lại,
không mặc định cùng chạy cả hai. Corpus nhiều giờ cần storage plan riêng; 10 giờ không phù hợp budget này.

Chỉ sau Owner duyệt mới thiết kế migration budget versioned: giữ nguyên ledger Phase 2/3 như lịch sử,
review cách thay active phase constraint, kiểm bảo toàn/default-deny cho ledger sai và snapshot baseline mới.
Đây là thay đổi guard contract cần review riêng; không nới giới hạn hardcoded, reset ledger hoặc cho phép
vượt guard trong consolidation này. Không xóa Qwen research để giả lập có thêm growth allowance: assets cap
và dung lượng đĩa là hai điều kiện khác nhau.

Evidence local: `storage-metadata.json`, `storage-files-metadata.json`, `storage-audio-duplicates.json`,
`local-storage-physical.json`, `before.json` và `after-summary.json` tại evidence root của consolidation.