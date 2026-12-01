import React, { useEffect, useRef, useState } from "react";
import { api } from "./api";
import s from "./quality.module.css";

type Busy = { disabled: boolean; onBusy: (value: boolean) => void };

export function BulkAudioImport({
  voiceId,
  disabled,
  onBusy,
  completed,
}: Busy & { voiceId: string; completed: (value: any) => Promise<void> }) {
  const [files, setFiles] = useState<File[]>([]),
    [results, setResults] = useState<any[]>([]);
  const input = useRef<HTMLInputElement>(null);
  const upload = async () => {
    onBusy(true);
    setResults([]);
    const outcomes: any[] = [];
    let last: any;
    try {
      for (const file of files) {
        try {
          if (file.size > 64 * 1024 ** 2) throw Error("File exceeds 64 MiB");
          const response = await fetch(
            `/api/v1/custom-voices/${voiceId}/audio?filename=${encodeURIComponent(file.name)}`,
            {
              method: "POST",
              headers: {
                "X-Studio-Client": "web",
                "Content-Type": "application/octet-stream",
              },
              body: file,
            },
          );
          const row = await response.json();
          if (!response.ok) throw Error(row.message || "Import failed");
          last = row;
          outcomes.push({
            name: file.name,
            status: row.duplicate ? "DUPLICATE_SKIPPED" : "IMPORTED",
            id: row.id,
          });
        } catch (e) {
          outcomes.push({
            name: file.name,
            status: "FAILED",
            error: e instanceof Error ? e.message : String(e),
          });
        }
        setResults([...outcomes]);
      }
      setFiles([]);
      if (input.current) input.current.value = "";
      await completed(last);
    } finally {
      onBusy(false);
    }
  };
  return (
    <section aria-label="Bulk audio import">
      <details>
        <summary>
          {"H\u01b0\u1edbng d\u1eabn thu \u00e2m v\u00e0 nh\u1eadp gi\u1ecdng"}
        </summary>
        <p>
          {
            "Ch\u1ec9 d\u00f9ng gi\u1ecdng c\u1ee7a b\u1ea1n ho\u1eb7c c\u00f3 quy\u1ec1n r\u00f5 r\u00e0ng. Thu m\u1ed9t ng\u01b0\u1eddi n\u00f3i trong ph\u00f2ng y\u00ean, kh\u00f4ng nh\u1ea1c/n\u00e9n nhi\u1ec5u/pitch. Gi\u1eef kho\u1ea3ng c\u00e1ch mic v\u00e0 \u00e2m l\u01b0\u1ee3ng \u1ed5n \u0111\u1ecbnh, tr\u00e1nh clipping."
          }
        </p>
        <p>
          {
            "Reference: 3\u20138 gi\u00e2y s\u1ea1ch. Corpus: \u0111\u1ecdc nhi\u1ec1u c\u00e2u 3\u201315 gi\u00e2y, ch\u1eeba kho\u1ea3ng l\u1eb7ng gi\u1eefa c\u00e2u; ghi transcript \u0111\u00fang l\u1eddi \u0111\u00e3 \u0111\u1ecdc. Import gi\u1eef nguy\u00ean raw, kh\u00f4ng t\u1ef1 denoise. M\u1ed7i speaker d\u00f9ng m\u1ed9t h\u1ed3 s\u01a1; kh\u00f4ng l\u1ea5y preset/TTS l\u00e0m dataset m\u1eb7c \u0111\u1ecbnh."
          }
        </p>
      </details>
      <p>
        <a href="/api/v1/custom-voices/guide/recording" download>
          Download recording guide
        </a>
      </p>
      <input
        ref={input}
        aria-label={"Upload audio gi\u1ecdng"}
        type="file"
        multiple
        accept=".wav,.mp3,.flac,.ogg,.m4a,.aac"
        disabled={disabled}
        onChange={(e) => setFiles(Array.from(e.target.files || []))}
      />
      <p>
        {files.length} file / max 20; 64 MiB, 600 s/file.{" "}
        {
          "Tr\u00f9ng checksum \u0111\u01b0\u1ee3c b\u1ecf qua; kh\u00f4ng x\u00f3a file g\u1ed1c."
        }
      </p>
      <button
        disabled={disabled || !files.length || files.length > 20}
        onClick={upload}
      >
        Import audio
      </button>
      <div role="log" aria-label="Import results">
        {results.map((r, i) => (
          <p key={i}>
            {r.name}: {r.status} {r.error}
          </p>
        ))}
      </div>
    </section>
  );
}

export function SegmentationPanel({
  voiceId,
  audio,
  language,
  disabled,
  onBusy,
  saved,
}: Busy & {
  voiceId: string;
  audio: any;
  language: string;
  saved: () => Promise<void>;
}) {
  const [threshold, setThreshold] = useState(-40),
    [silence, setSilence] = useState(0.35),
    [max, setMax] = useState(15),
    [ranges, setRanges] = useState<any[]>([]),
    [error, setError] = useState("");
  const player = useRef<HTMLAudioElement>(null),
    stop = useRef<number | null>(null);
  const propose = async () => {
    onBusy(true);
    setError("");
    try {
      const value: any = await api(
        `/custom-voices/${voiceId}/audio/${audio.id}/segments/propose`,
        "POST",
        {
          threshold_dbfs: threshold,
          silence_seconds: silence,
          max_seconds: max,
        },
      );
      setRanges(value.ranges.map((r: any) => ({ ...r, selected: true })));
      if (!value.ranges.length)
        setError("No non-quiet intervals found; select boundaries manually");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      onBusy(false);
    }
  };
  const save = async () => {
    onBusy(true);
    setError("");
    try {
      await api(`/custom-voices/${voiceId}/segments`, "POST", {
        audio_id: audio.id,
        ranges: ranges
          .filter((r) => r.selected)
          .map((r) => ({ start: r.start, end: r.end, language })),
      });
      setRanges([]);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      await saved();
      onBusy(false);
    }
  };
  return (
    <section aria-label="Silence segmentation">
      <h3>{"Ph\u00e2n \u0111o\u1ea1n theo kho\u1ea3ng l\u1eb7ng"}</h3>
      <p>
        {
          "Ch\u1ec9 \u0111\u1ec1 xu\u1ea5t bi\u00ean; b\u1ea1n nghe v\u00e0 ch\u1ec9nh tr\u01b0\u1edbc khi l\u01b0u. Kh\u00f4ng nh\u1eadn di\u1ec7n ng\u01b0\u1eddi n\u00f3i hay t\u1ef1 duy\u1ec7t transcript."
        }
      </p>
      <div className={s.row}>
        <label>
          Threshold dBFS
          <input
            aria-label="Silence threshold"
            disabled={disabled}
            type="number"
            min={-60}
            max={-20}
            value={threshold}
            onChange={(e) => setThreshold(Number(e.target.value))}
          />
        </label>
        <label>
          Silence (s)
          <input
            aria-label="Minimum silence"
            disabled={disabled}
            type="number"
            min={0.15}
            max={2}
            step={0.05}
            value={silence}
            onChange={(e) => setSilence(Number(e.target.value))}
          />
        </label>
        <label>
          Max clip (s)
          <input
            aria-label="Maximum clip duration"
            disabled={disabled}
            type="number"
            min={2}
            max={120}
            value={max}
            onChange={(e) => setMax(Number(e.target.value))}
          />
        </label>
      </div>
      <button disabled={disabled} onClick={propose}>
        {"\u0110\u1ec1 xu\u1ea5t ph\u00e2n \u0111o\u1ea1n"}
      </button>
      {ranges.length > 0 && (
        <>
          <audio
            ref={player}
            controls
            preload="metadata"
            src={`/api/v1/custom-voices/${voiceId}/audio/${audio.id}`}
            onTimeUpdate={() => {
              if (
                player.current &&
                stop.current !== null &&
                player.current.currentTime >= stop.current
              ) {
                player.current.pause();
                stop.current = null;
              }
            }}
          />
          {ranges.map((r, i) => (
            <div
              key={i}
              className={s.card}
              aria-label={`Suggested clip ${i + 1}`}
            >
              <label>
                <input
                  type="checkbox"
                  disabled={disabled}
                  checked={r.selected}
                  onChange={(e) =>
                    setRanges(
                      ranges.map((x, j) =>
                        j === i ? { ...x, selected: e.target.checked } : x,
                      ),
                    )
                  }
                />
                Clip {i + 1}{" "}
                {r.forced_cut && "Forced duration cut; listen carefully"}
              </label>
              <label>
                Start
                <input
                  aria-label={`Suggested start ${i + 1}`}
                  disabled={disabled}
                  type="number"
                  min={0}
                  step={0.01}
                  value={r.start}
                  onChange={(e) =>
                    setRanges(
                      ranges.map((x, j) =>
                        j === i ? { ...x, start: Number(e.target.value) } : x,
                      ),
                    )
                  }
                />
              </label>
              <label>
                End
                <input
                  aria-label={`Suggested end ${i + 1}`}
                  disabled={disabled}
                  type="number"
                  min={0}
                  step={0.01}
                  value={r.end}
                  onChange={(e) =>
                    setRanges(
                      ranges.map((x, j) =>
                        j === i ? { ...x, end: Number(e.target.value) } : x,
                      ),
                    )
                  }
                />
              </label>
              <button
                disabled={disabled}
                onClick={() => {
                  if (player.current) {
                    stop.current = r.end;
                    player.current.currentTime = r.start;
                    player.current.play().catch((e) => setError(e.message));
                  }
                }}
              >
                {"Nghe \u0111\u1ec1 xu\u1ea5t"} {i + 1}
              </button>
            </div>
          ))}
          <button
            disabled={
              disabled ||
              !ranges.some((r) => r.selected) ||
              ranges.filter((r) => r.selected).length > 100
            }
            onClick={save}
          >
            {"L\u01b0u c\u00e1c clip \u0111\u00e3 ch\u1ecdn"}
          </button>
        </>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}

export function DatasetExport({
  profile,
  disabled,
  onBusy,
  saved,
}: Busy & { profile: any; saved: () => Promise<void> }) {
  const [selection, setSelection] = useState<string[]>([]);
  const eligible = profile.clips.filter(
    (c: any) => c.quality_status === "OWNER_APPROVED" && !c.superseded_by,
  );
  useEffect(() => {
    setSelection((current) =>
      current.filter((id) => eligible.some((c: any) => c.id === id)),
    );
  }, [profile.revision]);
  const [exports, setExports] = useState<Record<string, any>>({}),
    [error, setError] = useState("");
  const run = async (fn: () => Promise<any>) => {
    onBusy(true);
    setError("");
    try {
      await fn();
      await saved();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      onBusy(false);
    }
  };
  return (
    <section aria-label="Reviewed dataset export">
      <details>
        <summary>Select clips for reviewed snapshot (empty = all)</summary>
        <p>
          Choose a subset for a portable export under 256 MiB / 1000 clips.
          Existing reviews are preserved.
        </p>
        {eligible.map((c: any) => (
          <label key={c.id}>
            <input
              disabled={disabled}
              type="checkbox"
              checked={selection.includes(c.id)}
              onChange={(e) =>
                setSelection(
                  e.target.checked
                    ? [...selection, c.id]
                    : selection.filter((id) => id !== c.id),
                )
              }
            />
            {c.id} · {c.language} · {c.style} · {c.duration.toFixed(2)} s
          </label>
        ))}
      </details>
      <button
        disabled={disabled || !profile.statistics?.approved_clips}
        onClick={() =>
          run(() =>
            api(`/custom-voices/${profile.id}/datasets`, "POST", {
              reviewed_only: true,
              ...(selection.length ? { clip_ids: selection } : {}),
            }),
          )
        }
      >
        {"Snapshot ch\u1ec9 clip \u0111\u00e3 duy\u1ec7t"}
      </button>
      <p>
        {
          "Export ch\u1ec9 nh\u1eadn snapshot c\u00f3 review h\u1ee3p l\u1ec7. Split theo recording g\u1ed1c, kh\u00f4ng tr\u1ed9n clip ch\u1ed3ng l\u1ea5n gi\u1eefa train/validation/test. Ch\u01b0a c\u1ea5p quy\u1ec1n training."
        }
      </p>
      {profile.datasets.map((v: string) => {
        const row = exports[v] || profile.dataset_exports?.[v];
        const base = `/api/v1/custom-voices/${profile.id}/datasets/${v}/export`;
        return (
          <article key={v} className={s.card}>
            <p>Corpus {v.slice(0, 12)}</p>
            <button
              disabled={disabled}
              onClick={() =>
                run(async () => {
                  const r = await api(
                    `/custom-voices/${profile.id}/datasets/${v}/export`,
                    "POST",
                    {},
                  );
                  setExports((previous) => ({ ...previous, [v]: r }));
                })
              }
            >
              Export {v.slice(0, 12)}
            </button>
            {row && (
              <>
                <p>SHA-256 ZIP: {row.package_sha256}</p>
                <a href={base + "/manifest"} download>
                  Manifest JSON
                </a>
                {" · "}
                <a href={base + "/zip"} download>
                  Portable ZIP
                </a>
                <p>
                  <a
                    href={`/api/v1/custom-voices/${profile.id}/datasets/${v}/training-readiness`}
                    download
                  >
                    Training readiness report (no training)
                  </a>
                </p>
                <p>
                  {row.clips} clips · {row.audio_seconds?.toFixed(2)} s ·
                  training: PENDING
                </p>
              </>
            )}
          </article>
        );
      })}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
