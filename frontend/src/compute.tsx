import React, { useEffect, useState, useRef } from "react";
import { Link } from "react-router-dom";
import { api, uid } from "./api";
import s from "./quality.module.css";

export function ComputePanel({
  projectId,
  engine,
  onChanged,
}: {
  projectId?: string;
  engine?: string;
  onChanged?: () => void;
}) {
  const prepareKey = useRef(uid());
  const [state, setState] = useState<any>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const [progress, setProgress] = useState(""),
    [selected, setSelected] = useState("");
  const [budget, setBudget] = useState({ rpm: 1, tpm: 16000, rpd: 5 });
  const importing = !!state?.transfers.some(
    (t: any) => t.status === "importing",
  );
  const load = () => api("/compute").then(setState);
  useEffect(() => {
    prepareKey.current = uid();
    load().catch((e) => setError(e.message));
    if (!projectId)
      api("/provider-status")
        .then((v) => {
          const b = v.providers.find(
            (p: any) => p.id === "gemini",
          )?.local_budget;
          if (b)
            setBudget({
              rpm: b.rpm_cap,
              tpm: b.tpm_cap,
              rpd: b.rolling_24h_cap,
            });
        })
        .catch(() => {});
  }, [projectId]);
  useEffect(() => {
    if (!busy && !importing) return;
    const timer = setInterval(() => load().catch(() => {}), 1500);
    return () => clearInterval(timer);
  }, [busy, importing]);
  const remoteActive =
    !!state?.kaggle?.session?.version &&
    ["submitted", "queued", "running"].includes(state.kaggle.session.status);
  useEffect(() => {
    if (!remoteActive) return;
    const timer = setInterval(() => {
      api("/compute/kaggle/refresh", "POST", {})
        .then(load)
        .catch((e) => setError(e.message));
    }, 10000);
    return () => clearInterval(timer);
  }, [remoteActive]);
  async function kaggleAction(action: string) {
    setBusy(true);
    setError("");
    try {
      await api("/compute/kaggle/" + action, "POST", {});
      await load();
      setProgress(
        "Đã cập nhật Kaggle. Không có tự động retry hoặc phiên GPU bổ sung.",
      );
      onChanged?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      await load().catch(() => {});
    } finally {
      setBusy(false);
    }
  }
  async function prepare() {
    setBusy(true);
    setError("");
    try {
      const t = await api("/compute/prepare", "POST", {
        project_id: projectId,
        request_key: prepareKey.current,
      });
      await load();
      setSelected(t.id);
      onChanged?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  async function upload(file: File) {
    if (!selected) return;
    setBusy(true);
    setError("");
    setProgress("Đang tải bundle vào ứng dụng local…");
    try {
      await new Promise<void>((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open("POST", `/api/v1/compute/transfers/${selected}/import`);
        xhr.setRequestHeader("X-Studio-Client", "web");
        xhr.upload.onprogress = (e) =>
          setProgress(
            e.lengthComputable
              ? `Đã gửi ${Math.round((e.loaded / e.total) * 100)}% vào local; chờ kiểm tra artifact.`
              : "Đang gửi vào local…",
          );
        xhr.onload = () =>
          xhr.status < 300
            ? resolve()
            : reject(
                new Error(
                  (() => {
                    try {
                      return JSON.parse(xhr.responseText).message;
                    } catch {
                      return "Import bị từ chối";
                    }
                  })(),
                ),
              );
        xhr.onerror = () =>
          reject(
            new Error("Mất kết nối local; có thể import lại cùng bundle."),
          );
        const form = new FormData();
        form.append("file", file);
        xhr.send(form);
      });
      setProgress("Đã kiểm tra và import artifact hợp lệ. Audio cũ được giữ.");
      await load();
      onChanged?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  const rows =
    state?.transfers.filter(
      (t: any) =>
        !projectId ||
        t.source_project_id === projectId ||
        t.project_id === projectId,
    ) || [];
  return (
    <section className={s.card}>
      <h2>Compute &amp; GPU</h2>
      <p>
        Chuẩn bị và import gói local. Chạy notebook Kaggle, upload nội dung và
        dùng GPU cần thao tác riêng của Owner. Không có tự động dispatch hoặc
        chuyển sang trả phí.
      </p>
      <p>
        GPU dùng checkpoint riêng so với ONNX CPU, cùng revision và preset. Chất
        âm tương đương chưa được kiểm chứng; kết quả được lưu thành cohort riêng
        để so sánh.
      </p>
      <div className={s.grid}>
        {state?.providers.map((p: any) => (
          <div key={p.id}>
            <h3>
              {p.label} · {p.status}
            </h3>
            <p>{p.compatibility}</p>
            <p>Quota/cost: {p.quota_cost}</p>
            {p.id !== "local" && !p.real_gpu_execution_verified && (
              <p>Chưa có bằng chứng GPU do ứng dụng trực tiếp xác minh.</p>
            )}
            {p.real_gpu_execution_verified && (
              <p>Đã xác minh CUDA và import audio thành công.</p>
            )}
          </div>
        ))}
      </div>
      {state?.kaggle && (
        <section aria-label="Kaggle live execution">
          <h3>Kaggle GPU · {state.kaggle.gpu_readiness}</h3>
          <p>
            {state.kaggle.configured ? "Configured" : "Not configured"} ·
            Authenticated:{" "}
            {state.kaggle.authenticated === null
              ? "Chưa kiểm tra trong phiên ứng dụng này"
              : state.kaggle.authenticated
                ? "Yes"
                : "No"}
          </p>
          {state.kaggle.last_authentication && (
            <p>
              Tài khoản đã kiểm tra: {state.kaggle.last_authentication.username}{" "}
              · Quota GPU:{" "}
              {Math.max(
                0,
                (state.kaggle.last_authentication.quota.total_seconds -
                  state.kaggle.last_authentication.quota.used_seconds -
                  state.kaggle.last_authentication.quota.reserved_seconds) /
                  3600,
              ).toFixed(2)}{" "}
              giờ còn lại · Pay-to-scale:{" "}
              {state.kaggle.last_authentication.quota.pay_to_scale_enabled
                ? "Bật — chặn submit"
                : "Tắt"}
            </p>
          )}
          <p>
            Chỉ gói smoke hai đoạn tự viết được Owner cho phép; tối đa một phiên
            miễn phí, timeout 30 phút. Chưa cấp quyền gửi truyện production.
          </p>
          <div className={s.row}>
            <button
              disabled={busy || !state.kaggle.configured}
              onClick={() => kaggleAction("verify")}
            >
              Xác thực Kaggle &amp; quota
            </button>
            <button
              disabled={
                busy ||
                !state.kaggle.authorized_smoke ||
                state.kaggle.remaining_sessions < 1
              }
              onClick={() => kaggleAction("submit")}
            >
              Submit smoke GPU miễn phí
            </button>
            <button
              disabled={busy || !state.kaggle.session?.version}
              onClick={() => kaggleAction("refresh")}
            >
              Cập nhật notebook
            </button>
            <button
              disabled={busy || !state.kaggle.session?.version}
              onClick={() => kaggleAction("collect")}
            >
              Tải &amp; import kết quả Kaggle
            </button>
          </div>
          {state.kaggle.session && (
            <>
              <p role="status">
                Notebook: {state.kaggle.session.slug} ·{" "}
                {state.kaggle.session.status} · Đã tải vào local:{" "}
                {((state.kaggle.local_download_bytes || 0) / 1024 ** 2).toFixed(
                  2,
                )}{" "}
                MiB
              </p>
              {state.kaggle.session.failure && (
                <p role="alert" className={s.error}>
                  {state.kaggle.session.failure}
                </p>
              )}
              {state.kaggle.session.remote?.failure && (
                <p>{state.kaggle.session.remote.failure}</p>
              )}
              <p>
                Tiến độ từng segment được xác minh khi có artifact; không suy
                đoán từ thời gian notebook đang chạy.
              </p>
              {state.kaggle.session.quality_run_id && (
                <Link
                  to={"/quality?run=" + state.kaggle.session.quality_run_id}
                >
                  Nghe audio GPU trong Quality Lab
                </Link>
              )}
            </>
          )}
        </section>
      )}
      {projectId && (
        <button disabled={busy || engine !== "vieneu-turbo"} onClick={prepare}>
          Chuẩn bị gói Kaggle từ project
        </button>
      )}
      {projectId && (
        <p>
          Thao tác tạo cohort/baseline mới, giữ nguyên project nguồn. Chỉ Turbo
          được hỗ trợ trong runner thử nghiệm.
        </p>
      )}
      <label>
        Gói inference đã chuẩn bị
        <select
          aria-label="Compute transfer"
          value={selected}
          onChange={(e) => setSelected(e.target.value)}
        >
          <option value="">Chọn gói</option>
          {rows.map((t: any) => (
            <option key={t.id} value={t.id}>
              {t.id.slice(0, 8)} · {t.progress.imported}/{t.progress.total} ·{" "}
              {t.status}
            </option>
          ))}
        </select>
      </label>
      {selected && (
        <>
          <div className={s.row}>
            <a
              href={`/api/v1/compute/transfers/${selected}/input.zip`}
              download
            >
              Tải input ZIP (local)
            </a>
            <Link
              to={`/projects/${rows.find((t: any) => t.id === selected)?.project_id}`}
            >
              Mở cohort
            </Link>
          </div>
          <label>
            Import result.zip từ phiên đã chạy
            <input
              aria-label="Import compute bundle"
              type="file"
              accept=".zip"
              disabled={busy}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) upload(f);
                e.target.value = "";
              }}
            />
          </label>
          <p>
            Checksum, request, voice/model/runtime và WAV được kiểm tra trước
            khi ghi production. Import trùng không tạo phiên bản audio mới.
          </p>
        </>
      )}
      {rows.map((t: any) => (
        <p key={t.id}>
          {t.id.slice(0, 8)} · {t.status} · {t.progress.imported}/
          {t.progress.total} segment · {t.transfer_progress}
          {t.failure ? ` · ${t.failure}` : ""}
        </p>
      ))}
      {progress && <p role="status">{progress}</p>}
      {error && (
        <p role="alert" className={s.error}>
          {error}
        </p>
      )}
      {!projectId && (
        <details>
          <summary>
            Giới hạn thử nghiệm Gemini (không phải quota provider)
          </summary>
          <p>
            Mặc định 1/phút, 5/24 giờ trượt. Lưu dưới đây là thay đổi rõ ràng
            của Owner; ledger cũ không bị xóa. Quota thực tế vẫn chưa xác minh.
            Thiết lập môi trường ưu tiên hơn policy này.
          </p>
          {(["rpm", "tpm", "rpd"] as const).map((k) => (
            <label key={k}>
              {k.toUpperCase()} local
              <input
                type="number"
                min={1}
                value={budget[k]}
                onChange={(e) =>
                  setBudget({ ...budget, [k]: Number(e.target.value) })
                }
              />
            </label>
          ))}
          <button
            disabled={busy}
            onClick={async () => {
              setError("");
              try {
                await api("/providers/gemini/local-budget", "POST", budget);
                setProgress(
                  "Đã lưu cap local; ledger được giữ nguyên. Chưa gọi Gemini.",
                );
              } catch (e) {
                setError(String(e));
              }
            }}
          >
            Lưu cap Gemini theo lựa chọn Owner
          </button>
        </details>
      )}
    </section>
  );
}
