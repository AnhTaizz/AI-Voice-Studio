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
            {p.id !== "local" && (
              <p>Chưa có bằng chứng GPU do ứng dụng trực tiếp xác minh.</p>
            )}
          </div>
        ))}
      </div>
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
