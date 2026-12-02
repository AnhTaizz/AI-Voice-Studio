import React, { useEffect, useRef, useState } from "react";
import { api, uid } from "./api";

const issues: Record<string, string> = {
  stumble: "Vấp từ",
  pronunciation: "Phát âm sai",
  pause_long: "Nghỉ quá dài",
  pause_short: "Nghỉ quá ngắn",
  unnatural: "Thiếu tự nhiên",
  omission: "Nghi thiếu từ",
  repetition: "Nghi lặp từ",
  other: "Khác",
};
export function ListeningMarks({
  run,
  variant,
  updated,
}: {
  run: any;
  variant: any;
  updated?: (v: any) => void;
}) {
  const player = useRef<HTMLAudioElement>(null);
  const [opened, setOpened] = useState(false);
  const [generation, setGeneration] = useState<any>(null),
    [option, setOption] = useState("repeat-baseline"),
    [selection, setSelection] = useState("");
  const [marks, setMarks] = useState<any[]>([]),
    [issue, setIssue] = useState("stumble"),
    [comment, setComment] = useState(""),
    [at, setAt] = useState(0),
    [error, setError] = useState("");
  const checksum = variant.repair_audio?.sha256 || variant.export?.sha256;
  useEffect(() => {
    let closed = false;
    api<any[]>(`/quality/runs/${run.id}/listening-marks`)
      .then((v) => {
        if (!closed) setMarks(v);
      })
      .catch((e) => {
        if (!closed) setError(e.message);
      });
    return () => {
      closed = true;
    };
  }, [run.id]);
  useEffect(() => {
    if (
      !generation?.id ||
      !["queued", "running", "stop_requested"].includes(generation.status)
    )
      return;
    const timer = setTimeout(
      () =>
        api<any>(`/tasks/${generation.id}`)
          .then(async (value) => {
            setGeneration(value);
            if (
              !["queued", "running", "stop_requested"].includes(value.status)
            ) {
              if (value.error) setError(value.error);
              updated?.(await api(`/quality/runs/${run.id}`));
            }
          })
          .catch((e) => setError(e.message)),
      700,
    );
    return () => clearTimeout(timer);
  }, [generation]);
  const seek = (t: number) => {
    if (player.current) {
      player.current.currentTime = t;
      player.current.play().catch((e) => setError(e.message));
      setAt(t);
    }
  };
  return (
    <details
      aria-label={`Listening repair ${variant.label}`}
      onToggle={(e) => setOpened(e.currentTarget.open)}
    >
      <summary>Đánh dấu lỗi / nghe lại theo mốc</summary>
      <p>
        Nhận xét gắn với checksum và segment; không tự duyệt hoặc thay audio
        pilot.
      </p>
      {opened && (
        <audio
          aria-label={`Marked audio ${variant.label}`}
          ref={player}
          controls
          preload="none"
          src={variant.audio_url}
          onPlay={() => {
            document.querySelectorAll("audio").forEach((a) => {
              if (a !== player.current) a.pause();
            });
          }}
          onTimeUpdate={() => setAt(player.current?.currentTime || 0)}
        />
      )}
      <label>
        Mốc giây{" "}
        <input
          aria-label={`Issue seconds ${variant.label}`}
          type="number"
          min="0"
          step="0.1"
          value={Number(at.toFixed(2))}
          onChange={(e) => setAt(Number(e.target.value))}
        />
      </label>
      <button onClick={() => seek(Math.max(0, at - 1.5))}>
        Nghe quanh mốc
      </button>
      <label>
        Loại lỗi{" "}
        <select
          aria-label={`Issue type ${variant.label}`}
          value={issue}
          onChange={(e) => setIssue(e.target.value)}
        >
          {Object.entries(issues).map(([v, l]) => (
            <option key={v} value={v}>
              {l}
            </option>
          ))}
        </select>
      </label>
      <label>
        Nhận xét tại mốc{" "}
        <textarea
          aria-label={`Issue comment ${variant.label}`}
          maxLength={2000}
          value={comment}
          onChange={(e) => setComment(e.target.value)}
        />
      </label>
      <button
        disabled={!checksum}
        onClick={async () => {
          setError("");
          try {
            const saved = await api(
              `/quality/runs/${run.id}/listening-marks`,
              "POST",
              {
                variant: variant.label,
                audio_sha256: checksum,
                at_seconds: at,
                issue,
                comment,
              },
            );
            setMarks([saved, ...marks]);
            setComment("");
          } catch (e) {
            setError(e instanceof Error ? e.message : String(e));
          }
        }}
      >
        Lưu dấu lỗi
      </button>
      {marks
        .filter(
          (m) => m.variant === variant.label && m.audio_sha256 === checksum,
        )
        .map((m) => (
          <p key={m.id}>
            <button onClick={() => seek(Math.max(0, m.at_seconds - 1.5))}>
              {m.at_seconds.toFixed(2)} s · {issues[m.issue]} ·{" "}
              {m.segment_id?.slice(0, 8) || "Khe nối"}
            </button>{" "}
            {m.comment}
          </p>
        ))}
      {variant.repair_audio?.focus_times?.map((t: number, i: number) => (
        <p key={`focus:${i}`}>
          <button onClick={() => seek(Math.max(0, t - 1))}>
            Nghe quanh từ "hơn" · {t.toFixed(2)} s (ASR ước lượng)
          </button>
        </p>
      ))}
      {variant.repair_audio?.timeline?.map((s: any, i: number) => (
        <p key={`${s.segment_id}:${i}`}>
          <button onClick={() => seek(s.start)}>
            Nghe đoạn {i + 1}: {s.start.toFixed(2)}–{s.end.toFixed(2)} s
          </button>
        </p>
      ))}
      {variant.speech_check && (
        <details>
          <summary>Nghi vấn STT / waveform (cần nghe xác minh)</summary>
          <p>{variant.speech_check.limits}</p>
          <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>
            {JSON.stringify(variant.speech_check.suspects, null, 2)}
          </pre>
        </details>
      )}
      {run.repair_segment_id && variant.label === "A" && (
        <section aria-label="Selective repair generation">
          <p>
            {
              "T\u1ea1o m\u1ed9t candidate cho \u0111\u00fang segment, gi\u1eef text/voice/reference; t\u1ed1i \u0111a ba b\u1ea3n nghe k\u1ec3 c\u1ea3 baseline. Guard RAM/storage gi\u1eef nguy\u00ean."
            }
          </p>
          <select
            aria-label="Repair trial"
            value={option}
            onChange={(e) => setOption(e.target.value)}
          >
            <option value="repeat-baseline">Baseline repeat</option>
            <option value="temperature-0.70">Temperature 0.70</option>
            <option value="repetition-1.10">Repetition penalty 1.10</option>
          </select>
          <button
            disabled={
              run.variants.filter((v: any) => v.candidate_job_id).length >= 2 ||
              (generation &&
                ["queued", "running", "stop_requested"].includes(
                  generation.status,
                ))
            }
            onClick={async () => {
              try {
                setError("");
                setGeneration(
                  await api(
                    `/quality/runs/${run.id}/repair-candidate`,
                    "POST",
                    { option, request_key: uid() },
                  ),
                );
              } catch (e) {
                setError(e instanceof Error ? e.message : String(e));
              }
            }}
          >
            {"T\u1ea1o candidate segment"}
          </button>
          {generation && <p role="status">{generation.status}</p>}
        </section>
      )}
      {variant.candidate_job_id &&
        run.owner_review?.preferred_variant === variant.label && (
          <section aria-label="Apply selected repair">
            <p>
              {
                "B\u1ea1n \u0111\u00e3 ch\u1ecdn b\u1ea3n n\u00e0y sau khi nghe. Thao t\u00e1c d\u01b0\u1edbi ch\u1ec9 thay m\u1ed9t segment; gi\u1eef l\u1ecbch s\u1eed v\u00e0 ch\u01b0a export pilot V2."
              }
            </p>
            <button
              onClick={async () => {
                try {
                  const p: any = await api(
                    `/projects/${run.source_project_id}`,
                  );
                  const source = p.segments.find(
                    (v: any) => v.id === run.repair_segment_id,
                  );
                  await api(`/quality/runs/${run.id}/apply-repair`, "POST", {
                    variant: variant.label,
                    audio_sha256: checksum,
                    expected_audio_sha256: source.current.sha256,
                    listening_approved: true,
                  });
                  setSelection(
                    "Selected; export timestamps/SRT will be rebuilt. Original version retained.",
                  );
                } catch (e) {
                  setError(e instanceof Error ? e.message : String(e));
                }
              }}
            >
              {
                "Thay \u0111\u00fang segment b\u1eb1ng b\u1ea3n \u0111\u00e3 ch\u1ecdn"
              }
            </button>
            <a href={`/projects/${run.source_project_id}`}>
              {
                "M\u1edf project: export / l\u1ecbch s\u1eed / kh\u00f4i ph\u1ee5c"
              }
            </a>
            {selection && <p role="status">{selection}</p>}
          </section>
        )}
      {error && <p role="alert">{error}</p>}
    </details>
  );
}
