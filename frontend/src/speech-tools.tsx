import React, { useEffect, useState } from "react";
import { api, uid } from "./api";
import s from "./quality.module.css";

export function SpeechPanel({
  profile,
  config,
  disabled,
  onBusy,
  saved,
}: {
  profile: any;
  config: any;
  disabled: boolean;
  onBusy: (v: boolean) => void;
  saved: () => Promise<void>;
}) {
  const [language, setLanguage] = useState("vi"),
    [selected, setSelected] = useState<string[]>([]),
    [task, setTask] = useState<any>(null),
    [error, setError] = useState("");
  const clips = profile.clips.filter((c: any) => !c.superseded_by);
  useEffect(() => {
    let closed = false;
    api<any[]>("/tasks")
      .then((rows) => {
        if (closed) return;
        const previous = rows.find(
          (t) =>
            t.payload?.action === "corpus_stt" &&
            t.payload?.voice_id === profile.id,
        );
        if (previous) {
          setTask(previous);
          onBusy(
            ["queued", "running", "stop_requested"].includes(previous.status),
          );
        }
      })
      .catch((e) => {
        if (!closed) setError(e.message);
      });
    return () => {
      closed = true;
      onBusy(false);
    };
  }, [profile.id]);
  useEffect(() => {
    setSelected(
      clips
        .filter((c: any) => c.quality_status !== "OWNER_APPROVED")
        .slice(0, 32)
        .map((c: any) => c.id),
    );
  }, [profile.id]);
  useEffect(() => {
    if (
      !task?.id ||
      !["queued", "running", "stop_requested"].includes(task.status)
    )
      return;
    let closed = false;
    const timer = setTimeout(
      () =>
        api<any>(`/tasks/${task.id}`)
          .then(async (value) => {
            if (closed) return;
            setTask(value);
            if (
              !["queued", "running", "stop_requested"].includes(value.status)
            ) {
              onBusy(false);
              if (value.error) setError(value.error);
              await saved();
            }
          })
          .catch((e) => {
            if (!closed) {
              setError(e.message);
              onBusy(false);
            }
          }),
      700,
    );
    return () => {
      closed = true;
      clearTimeout(timer);
    };
  }, [task]);
  const start = async (ids: string[]) => {
    setError("");
    onBusy(true);
    try {
      setTask(
        await api(`/custom-voices/${profile.id}/stt`, "POST", {
          clip_ids: ids,
          language,
          request_key: uid(),
        }),
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      onBusy(false);
    }
  };
  const installed = config?.status === "INSTALLED_LOCAL";
  return (
    <section aria-label="Local speech recognition" className={s.card}>
      <h3>{"Nh\u1eadn d\u1ea1ng gi\u1ecdng n\u00f3i local"}</h3>
      <p>
        faster-whisper / Whisper Base / CPU INT8 /{" "}
        {config?.status || "Checking"}.{" "}
        {
          "Kh\u00f4ng g\u1eedi audio l\u00ean API. Transcript t\u1ef1 \u0111\u1ed9ng ph\u1ea3i nghe duy\u1ec7t; b\u1ea3n \u0111\u00e3 duy\u1ec7t v\u00e0 ch\u1ec9nh s\u1eeda th\u1ee7 c\u00f4ng \u0111\u01b0\u1ee3c gi\u1eef nguy\u00ean."
        }
      </p>
      <p>
        RAM guard: 2 GiB available;{" "}
        {"kh\u00f4ng n\u1ea1p \u0111\u1ed3ng th\u1eddi v\u1edbi Turbo."}
      </p>
      <label>
        {"Ng\u00f4n ng\u1eef STT"}
        <select
          aria-label="STT language"
          disabled={disabled}
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
        >
          {(config?.languages || ["auto", "vi", "en", "ja"]).map(
            (v: string) => (
              <option key={v} value={v}>
                {v === "auto" ? "Auto-detect" : v}
              </option>
            ),
          )}
        </select>
      </label>
      <button
        disabled={disabled}
        onClick={() =>
          setSelected(
            clips
              .filter((c: any) => c.quality_status !== "OWNER_APPROVED")
              .slice(0, 32)
              .map((c: any) => c.id),
          )
        }
      >
        {"Ch\u1ecdn clip ch\u01b0a duy\u1ec7t (t\u1ed1i \u0111a 32)"}
      </button>
      <details>
        <summary>{selected.length} clips selected</summary>
        {clips.map((c: any) => (
          <div key={c.id}>
            <label>
              <input
                type="checkbox"
                disabled={disabled}
                checked={selected.includes(c.id)}
                onChange={(e) =>
                  setSelected(
                    e.target.checked
                      ? [...selected, c.id]
                      : selected.filter((id) => id !== c.id),
                  )
                }
              />
              {c.id} / {c.duration.toFixed(2)} s / {c.quality_status}
            </label>
            <button
              disabled={disabled || !installed}
              onClick={() => start([c.id])}
            >
              STT {c.id}
            </button>
          </div>
        ))}
      </details>
      <button
        disabled={
          disabled || !installed || !selected.length || selected.length > 32
        }
        onClick={() => start(selected)}
      >
        {"T\u1ea1o transcript local"}
      </button>
      {task && (
        <p role="status" aria-label="STT progress">
          {task.status} / {task.stage} / {task.completed || 0}/
          {task.total || selected.length}
        </p>
      )}
      {task &&
        ["queued", "running", "stop_requested"].includes(task.status) && (
          <button
            onClick={() =>
              api(`/tasks/${task.id}/stop`, "POST", {})
                .then(setTask)
                .catch((e) => setError(e.message))
            }
          >
            {"D\u1eebng sau clip hi\u1ec7n t\u1ea1i"}
          </button>
        )}
      {task && ["failed", "interrupted", "cancelled"].includes(task.status) && (
        <button disabled={disabled} onClick={() => start(selected)}>
          {"Ti\u1ebfp t\u1ee5c (d\u00f9ng cache h\u1ee3p l\u1ec7)"}
        </button>
      )}
      {task?.result?.failed?.length > 0 && (
        <>
          <p role="alert">
            Some clips failed or were interrupted; completed candidates are
            preserved.
          </p>
          <button
            disabled={disabled}
            onClick={() => start(task.result.failed.map((r: any) => r.id))}
          >
            Retry failed clips
          </button>
        </>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
