# Vision — baseline 0.3

AI Voice Studio phục vụ nhiều kênh, thể loại nội dung, giọng đọc và ngôn ngữ trong hệ sinh thái video
của chủ dự án. Voice Production là ưu tiên chính; Voice Lab hỗ trợ lựa chọn có bằng chứng;
Voice Training chỉ sử dụng khi chất lượng production cần cải thiện.

Sản phẩm là công cụ cá nhân trên Windows, dùng local CPU/GPU và có thể mở rộng tới Kaggle, Colab,
Modal. Không có SaaS, billing hay multi-tenancy. Free-first và local-first không đồng nghĩa với việc
tự chuyển provider hay tự đổi giọng/model để tránh giới hạn tài nguyên.

Mục tiêu dài hạn là audio 30–60 phút hoặc dài hơn, có segment được duyệt, khả năng tiếp tục sau gián đoạn,
provenance đầy đủ và artifact dễ tích hợp vào công cụ dựng video. Mục tiêu ngắn hạn là một WAV tiếng Việt
thật, tái lập được trên máy hiện tại, trước khi đầu tư vào training.

Không tìm thấy bộ tài liệu Phase 0 v0.2 trong workspace hay project root lúc bắt đầu. Baseline này dựa
trực tiếp vào brief người dùng; số phiên bản tài liệu không hàm ý đã được chủ dự án phê duyệt.
