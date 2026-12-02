# Phase 4 Integration Release — chờ Owner duyệt PR, chưa merge

Ngày 2026-12-02. Nhánh `integration/voice-phase4-stable-20261202`, kế thừa `5bff386`.
Expected main `0a6cf2ca2cc5320a77efb1d275ca70dd02eda36b`; main/feature checkpoint không được đổi.
Owner cho phép push/mở PR và thêm 4 GiB working storage, không cho phép merge hoặc tạo Pilot V2 tự động.

## Storage đã kích hoạt

[ADR 0043](PHASE4_STORAGE_GRANT.md) bổ sung local grant schema 1, gắn SHA-256 của cả hai ledger cũ.
Không đổi/xóa/reset ledger lịch sử. Trần mới bằng min(trần Phase 2, trần Phase 3) + 4 GiB, giữ phần dư cũ.
Active ceiling **11.320.918.157 B (~10,54 GiB)**; sau activation còn **4.358.881.054 B (~4,06 GiB)**.
Đĩa trống lúc activation **19.024.195.584 B (~17,72 GiB)**, luôn kiểm reserve >=10 GiB sau planned write.
Configured overall assets cap 25 GiB vẫn áp dụng; proposal ceiling 12 GiB trước đó chưa áp dụng.

Mọi preflight đo lại dung lượng logical và disk free thực tế; grant không tự tạo/gia hạn khi startup.
Changed/missing history, malformed/unknown/expanded grant và vượt ceiling/reserve đều bị từ chối.
Máy chưa có grant tiếp tục dùng guards cũ. Grant/activation receipt nằm ngoài Git, không tự cài khi clone PR.
Preflight baseline V2 reservation **102.102.436 B PASS**, chỉ là kiểm dự phòng; chưa export audio.

## Phạm vi PR và kết quả review

- **Voice Library/Registry:** profiles/consent, audio/reference versions, Owner listening/production approval tách biệt.
- **Corpus Manager:** bounded batch import, checksum dedup, editable segmentation, QC/transcript review, immutable
  snapshots và portable dataset export, metadata nhiều ngôn ngữ/engine. Giữ nguyên raw audio.
- **STT:** faster-whisper Base local CPU INT8, pinned URL/SHA, isolated worker/cache/partial receipts/resume;
  manual/approved/concurrent transcript không bị tự ghi đè. ASR có sai số, không tự training-ready.
- **Custom enrollment:** bốn assets đã cài và checksum, CPU ONNX API/cache/reference workflow có sẵn; chưa chứng minh
  clone người thật vì thiếu audio có quyền; guard encoder 3 GiB giữ nguyên. GPU enrollment chưa tích hợp.
- **Selective speech repair:** explicit nghe/chọn/apply đúng segment, kiểm source/current/audio SHA và exact text/
  voice/reference; giữ versions/exports cũ; rollback; export tính lại timestamps và SRT theo duration mới.
- **Adaptive Pause:** giữ silence đã có và PCM gốc; semantic v2/segmentation/sampling trial opt-in, chưa đổi default.
  Hiệu quả nghe chưa nghiệm thu; temperature 0,70 không là default. Không tạo V2 khi Owner chưa chọn.
- **Migration/backward compatibility:** chỉ thêm `voice_assets` với lock và SQLite backup; registry v3/production v2
  giữ nguyên; legacy JSON/defaults/cache/old export đọc được. Budget grant là file local optional, không DB migration.
- **Security/credentials/artifacts:** local browser mutation/origin guards, credential-filtered workers, pinned
  non-pickle native loaders, bounded paths/checksums và remote import authorization giữ nguyên. Không thêm dispatch
  quyền mới. Không commit WAV/model/cache/SQLite/credentials/.env/corpus riêng hoặc `.local` artifacts.
- **Qwen/VoxCPM2:** không có trong production registry/runtime hoặc branch ancestry integration. Qwen ARCHIVED/
  NOT_SELECTED, VoxCPM2 DEFERRED. Không model download, remote GPU, training/fine-tuning hoặc paid services.

Chi tiết phân loại ổn định/thử nghiệm/chưa nghiệm thu trong [integration plan](PHASE4_INTEGRATION_PLAN.vi.md).
PR vẫn cần Owner review; technical PASS không xác nhận naturalness, clone identity hoặc commercial rights.

## Verification

**236 regression PASS / 5 opt-in SKIP**, 489,01 s; **9 browser PASS**, 1,3 phút. Ruff lint/format, changed frontend Prettier, TypeScript noEmit và Vite build PASS. Warning ZIP duplicate là fixture bảo mật cố ý. Không chạy real model/GPU tests trong release này.

18 targeted storage/backward-compatibility checks PASS trước activation (15 grant cases cùng 3 legacy checks). Full suite trên chính source release bao gồm những kiểm tra này. SQLite backup/integrity OK; đối chiếu 1.780 WAV không đổi hash/size/mtime, không WAV mới; .env/staging WIP và mọi row SQLite giữ nguyên. Frontend đã build được publish vào ignored default dist, giữ bundle cũ và backup index.
Evidence local: workspace parent `.local/voice-studio/phase4-release-20261202/`.
`regression.xml`/log, browser `.last-run.json`, lint/format/build logs, budget activation receipt,
publication scan, SQLite backups và preservation summaries. Không publish raw local evidence/secrets.

## Hướng dẫn và các blocker còn lại

[Hướng dẫn sử dụng](USER_GUIDE.md) đi từ nhập script → chọn giọng → sinh/nghe/duyệt từng đoạn → sửa riêng
đoạn vấp → so sánh/apply/restore → export WAV/SRT/ZIP. Có workflow corpus/STT/reference và xử lý guard.
[Quality Lab](http://127.0.0.1:60815/quality), [Voice Library](http://127.0.0.1:60815/voices).

1. Owner chọn candidate các segment 12/16/19 và xác nhận pause trước Pilot V2; không tự chọn winner.
2. Custom-human voice còn BLOCKED_INPUT; cần audio được cấp quyền và đủ RAM trước enrollment thực tế.
3. STT cần sửa/nghe transcript; “hơ-n” chưa xác định nguyên nhân nội tại; 60-minute sustained production chưa đo.
4. Quyền dùng giọng thương mại PENDING; corpus export/preview không tự cấp quyền clone hoặc training.
5. Chờ Owner review/merge PR. Chỉ sau merge mới đồng bộ canonical main bằng fast-forward với backups,
   hash inventory và UI/data smoke; không reset/force push hoặc copy đè production assets.