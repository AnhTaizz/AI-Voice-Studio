# Thu âm và nhập giọng của bạn

Dùng Voice Library tại http://127.0.0.1:60815/voices → Add Voice. Chỉ nhập giọng của chính bạn
hoặc một người nói đã cho phép lưu và clone rõ ràng. Khai báo người nói, nguồn và bằng chứng/phạm vi
cho phép. Quyền training và thương mại được xem xét riêng, chưa tự cấp từ việc import hoặc nghe duyệt.

## Chuẩn bị recording

- Chọn phòng yên, tắt nhạc/TV/quạt thổi trực tiếp vào mic. Một recording chỉ có một người nói.
- Giữ khoảng cách mic và mức thu ổn định. Thu thử, nghe bằng tai nghe, tránh tiếng rè/clipping.
- Giữ bản thu gốc. Ưu tiên WAV không nén; app cũng nhận MP3/FLAC/OGG/M4A/AAC, tối đa 64 MiB,
  600 giây mỗi file. Có thể chọn tối đa 20 file mỗi lượt; app xử lý tuần tự, báo lỗi riêng từng file.
- Không pitch-shift, đổi tốc độ, tăng âm lượng hoặc denoise mạnh để ép giọng. App chỉ tạo derivative
  mono PCM16 48 kHz, không sửa raw. Audio TTS/preset không phải dataset được mặc định cấp quyền.
- Reference: chọn 3–8 giây lời nói sạch, trọn câu, cùng người nói. Corpus: ưu tiên câu 3–15 giây,
  để khoảng lặng giữa các câu; có thể thu dài rồi chia sau. Đây là hướng dẫn, không tự cắt reference.

Có thể đọc các câu tự viết sau ở giọng tự nhiên, rồi thu lại bằng một phong cách khác để so sánh:

1. Buổi sáng, tôi mở cửa và nhìn những giọt mưa còn đọng trên lá.
2. “Đừng lo, mình vẫn còn thời gian,” cô nói, rồi đặt cuốn sổ xuống bàn.
3. Mình có nên quay lại không? Ý nghĩ ấy cứ lặng lẽ đi theo cô suốt con đường.
4. Akira và Haruka gặp nhau trước cửa ga, trong lúc chuyến tàu cuối đang đến gần.

Không gán nhãn cảm xúc chỉ vì có câu chỉ dẫn. Label style mô tả recording mà bạn thực sự đã nghe.

## Import → corpus

1. Mở hồ sơ giọng hiện có để thêm recording, không tạo một người nói khác cho mỗi phong cách.
2. Chọn nhiều file → Import audio. `DUPLICATE_SKIPPED` nghĩa là đã có đúng checksum raw hoặc normalized;
   bản gốc trên máy bạn không bị xóa. Audio đã thuộc hồ sơ speaker khác bị chặn để tránh trộn danh tính.
3. Chọn recording trong Audio nguồn. Nghe raw/normalized, xem duration, clipping và silence. Noise là
   ước lượng năng lượng/ZCR để gợi ý nghe kiểm tra, không phải SNR hay xác nhận recording sạch.
4. Đề xuất phân đoạn theo khoảng lặng. Điều chỉnh threshold dBFS, độ dài silence và max clip nếu cần.
   Nghe từng đề xuất, sửa start/end, bỏ chọn đoạn không dùng rồi lưu. Đoạn quá dài có nhãn forced cut.
   Chức năng không tự nhận diện lời nói, speaker hoặc transcript. Có thể luôn chọn biên thủ công.
5. Viết transcript đúng lời đã nói, kể cả tên riêng; chọn mã ngôn ngữ (`vi`, `ja`, `en`, `und`) và style.
   Transcript corpus khác với pronunciation dictionary cho TTS. Không sửa từ để che lỗi phát âm recording.
6. Nghe clip rồi xác nhận transcript, hoặc Reject corpus clip. Mỗi lần sửa transcript/style/language tạo
   metadata version và cần review lại. Chỉnh biên tạo clip mới; bản cũ giữ nguyên và đánh dấu superseded.
7. Thống kê Approved unique audio không đếm chồng lấn trong cùng recording. Approved clip total là tổng
   duration của các clip đã duyệt, có thể lớn hơn unique. Không coi duration là chứng nhận chất lượng.
8. Snapshot chỉ clip đã duyệt → Export → tải Manifest JSON và Portable ZIP. ZIP gồm WAV, manifest và
   metadata.jsonl; checksum ZIP hiển thị trên UI. Snapshot cũ không đổi khi corpus tiếp tục được chỉnh sửa.

## Reference → preview → production

Chọn reference 3–8 giây → Enrollment hoặc Sinh preview. Enrollment cần ít nhất 3 GiB available RAM,
Turbo synthesis cần 2 GiB; app giữ nguyên guard và không tự đóng ứng dụng của bạn. Cache numeric
embedding/reference codes được tái sử dụng; không encode lại mỗi câu.

Dùng Sinh 4 preview để model load một lần cho bốn nội dung. Nghe so sánh nhiều reference versions của
cùng người nói. Chỉ bấm nghe duyệt sau khi đã nghe; preview/enrollment/corpus review không tự duyệt giọng.
Chọn reference mặc định trong các bản đã duyệt rồi mở bản thu mới trong Production Workspace.

Nếu lỗi RAM: lưu việc đang làm và tự đóng ứng dụng không cần thiết nếu bạn muốn; app không làm thay.
Nếu thiếu audio có quyền: trạng thái BLOCKED_INPUT là đúng. Chưa có custom voice thực tế được xác minh
trong Phase 4B. STT chưa được cài; manual transcript luôn dùng được. Không có remote upload/GPU tự động.