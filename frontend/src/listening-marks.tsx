import React, { useEffect, useRef, useState } from "react";
import { api } from "./api";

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
export function ListeningMarks({ run, variant }: { run: any; variant: any }) {
  const player = useRef<HTMLAudioElement>(null);
  const [opened, setOpened] = useState(false);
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
      {error && <p role="alert">{error}</p>}
    </details>
  );
}
