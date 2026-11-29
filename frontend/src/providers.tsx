import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "./api";
import s from "./quality.module.css";

const reason = (value: string) =>
  ({
    local_no_auth: "Chạy trên máy; không cần xác thực.",
    credential_missing: "Chưa có credential.",
    provider_disabled: "Provider đang tắt.",
    model_not_selected: "Chưa chọn model.",
    smoke_not_verified: "Chưa có smoke test hợp lệ trong phiên này.",
    ready: "Đã kiểm tra thành công.",
    cli_adapter_not_enabled: "Chưa bật adapter CLI.",
    remote_execution_not_enabled: "Chưa bật remote GPU.",
    free_tier_not_verified: "Chưa xác nhận Free tier.",
    quota_not_verified: "Chưa có chính sách quota.",
    pricing_review_expired: "Cần kiểm tra lại chính sách giá.",
    free_policy_expired: "Chính sách miễn phí đã hết hạn kiểm tra.",
    metadata_check_failed: "Chưa xác minh được credential/model.",
    quota_exceeded: "Provider báo hết quota; dùng Local.",
    request_failed_or_invalid_schema:
      "Yêu cầu thất bại hoặc JSON không hợp lệ.",
  })[value] || value;

export function ProviderSettings() {
  const [state, setState] = useState<any>(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [usage, setUsage] = useState<any>(null);
  const load = () => api("/provider-status").then(setState);
  useEffect(() => {
    load().catch((e) => setError(e.message));
  }, []);
  async function check(action: string) {
    setBusy(true);
    setError("");
    try {
      const result = await api("/providers/gemini/" + action, "POST", {});
      if (action === "smoke") setUsage(result.usage);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      await load().catch(() => {});
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className={s.page}>
      <div className={s.card}>
        <h2>Provider &amp; credentials</h2>
        <p>
          Configured: đã có cấu hình. Authenticated: đã kiểm tra xác thực.
          Ready: đã chạy smoke hợp lệ và còn đáp ứng policy. Phát hiện
          credential không tự gọi API.
        </p>
        {error && <p role="alert">{error}</p>}
        <div className={s.grid}>
          {state?.providers.map((p: any) => (
            <div key={p.id}>
              <h3>{p.label}</h3>
              <p>
                <strong>
                  {p.configured ? "Configured" : "Not configured"}
                </strong>
              </p>
              <p>
                Authenticated:{" "}
                {p.authenticated === null
                  ? "Not checked"
                  : p.authenticated
                    ? "Yes"
                    : "No"}{" "}
                · Ready: {p.ready ? "Yes" : "No"}
              </p>
              <p>{reason(p.reason)}</p>
              {p.model && <p>Model: {p.model}</p>}
              {p.local_budget && (
                <p>
                  Giới hạn thử nghiệm của ứng dụng:{" "}
                  {p.local_budget.used_attempts}/
                  {p.local_budget.rolling_24h_cap} lượt trong 24 giờ trượt, tối
                  đa {p.local_budget.rpm_cap}/phút. Quota thực tế của Gemini:
                  chưa biết.
                </p>
              )}
            </div>
          ))}
        </div>
        <p>
          Gemini chỉ dùng model free đã chọn và một key cố định. Smoke dùng câu
          mẫu ngắn; quota lỗi sẽ dừng, không đổi key hay model. Kịch bản thực tế
          cần được cho phép riêng.
        </p>
        <p>
          Ready phản ánh lần kiểm tra thành công; hạn mức còn lại có thể thay
          đổi. Kết quả cache vẫn dùng được khi không gọi API mới.
        </p>
        <div className={s.row}>
          <button
            disabled={
              busy ||
              !state?.providers.find((p: any) => p.id === "gemini")?.configured
            }
            onClick={() => check("verify")}
          >
            Kiểm tra xác thực Gemini
          </button>
          <button
            disabled={
              busy ||
              !state?.providers.find((p: any) => p.id === "gemini")?.configured
            }
            onClick={() => check("smoke")}
          >
            Chạy Gemini smoke mẫu
          </button>
          <Link to="/pronunciation/lab">Mở Pronunciation Lab</Link>
        </div>
        {usage && (
          <p role="status">
            {usage.cache_hit ? "Cache hit" : "Live request"} · requests{" "}
            {usage.inference_requests} · tokens {usage.total_tokens} ·{" "}
            {usage.latency_seconds.toFixed(2)} s · schema{" "}
            {usage.schema_valid ? "Valid" : "Invalid"}
          </p>
        )}
        <p>
          CLI, Kaggle và Modal chỉ hiển thị tình trạng cấu hình; chưa bật gọi
          CLI hoặc remote GPU.
        </p>
      </div>
    </section>
  );
}
