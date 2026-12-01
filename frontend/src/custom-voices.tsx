import React, { useEffect, useRef, useState } from "react";
import { api, uid, type Voice } from "./api";
import { SpeechPanel } from "./speech-tools";
import s from "./quality.module.css";
import {
  BulkAudioImport,
  SegmentationPanel,
  DatasetExport,
} from "./corpus-tools";

type Props = {
  children: React.ReactNode;
  voices: Voice[];
  changed: () => void;
};
const labels: Record<string, string> = {
  BLOCKED_INPUT: "Chưa có audio reference",
  REFERENCE_REQUIRED: "Cần chọn reference",
  ENROLLMENT_REQUIRED: "Cần chuẩn bị reference",
  PREVIEW_REQUIRED: "Cần tạo preview",
  LISTENING_PENDING: "Chờ nghe duyệt",
  OWNER_LISTENING_APPROVED: "Owner đã nghe duyệt",
};

function Metadata({ profile, saved }: { profile: any; saved: () => void }) {
  const [name, setName] = useState(profile.name),
    [description, setDescription] = useState(profile.description || ""),
    [tags, setTags] = useState((profile.tags || []).join(", ")),
    [gender, setGender] = useState(profile.gender || "unknown"),
    [region, setRegion] = useState(profile.region || ""),
    [style, setStyle] = useState(profile.style || ""),
    [group, setGroup] = useState(profile.group || ""),
    [error, setError] = useState("");
  const [language, setLanguage] = useState(profile.language || "vi");
  return (
    <details>
      <summary>Tên, mô tả và phân nhóm</summary>
      <label>
        Tên giọng
        <input
          aria-label="Tên giọng đang sửa"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
      </label>
      <label>
        Mô tả chất giọng
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />
      </label>
      <label>
        Giới tính do Owner khai báo
        <select value={gender} onChange={(e) => setGender(e.target.value)}>
          <option value="unknown">Chưa khai báo</option>
          <option value="female">Nữ</option>
          <option value="male">Nam</option>
          <option value="other">Khác</option>
        </select>
      </label>
      <label>
        Vùng giọng
        <input value={region} onChange={(e) => setRegion(e.target.value)} />
      </label>
      <label>
        Phong cách khai báo
        <input value={style} onChange={(e) => setStyle(e.target.value)} />
      </label>
      <label>
        Tags, phân cách bằng dấu phẩy
        <input value={tags} onChange={(e) => setTags(e.target.value)} />
      </label>
      <label>
        Nhóm giọng
        <input value={group} onChange={(e) => setGroup(e.target.value)} />
      </label>
      <label>
        {"Ng\u00f4n ng\u1eef corpus m\u1eb7c \u0111\u1ecbnh"}
        <input
          aria-label="Corpus language"
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
        />
      </label>
      <button
        onClick={() =>
          api(`/custom-voices/${profile.id}`, "PATCH", {
            revision: profile.revision,
            language,
            name,
            description,
            gender,
            region,
            style,
            group,
            tags: tags
              .split(",")
              .map((v: string) => v.trim())
              .filter(Boolean),
          })
            .then(saved)
            .catch((e) => setError(e.message))
        }
      >
        Lưu thông tin giọng
      </button>
      <button
        onClick={() =>
          api(`/custom-voices/${profile.id}`, "PATCH", {
            revision: profile.revision,
            archived: !profile.archived,
          })
            .then(saved)
            .catch((e) => setError(e.message))
        }
      >
        {profile.archived ? "Khôi phục giọng" : "Archive giọng"}
      </button>
      {error && <p role="alert">{error}</p>}
    </details>
  );
}

function ClipEditor({
  clip,
  voiceId,
  saved,
  busy,
  onBusy,
}: {
  clip: any;
  voiceId: string;
  saved: () => Promise<void>;
  busy: boolean;
  onBusy: (value: boolean) => void;
}) {
  const [transcript, setTranscript] = useState(clip.transcript),
    [style, setStyle] = useState(clip.style),
    [error, setError] = useState("");
  const [language, setLanguage] = useState(clip.language || "und");
  const [cutStart, setCutStart] = useState(clip.start),
    [cutEnd, setCutEnd] = useState(clip.end);
  const recut = async () => {
    onBusy(true);
    setError("");
    try {
      await api(`/custom-voices/${voiceId}/clips/${clip.id}/recut`, "POST", {
        version: clip.version || 1,
        start: cutStart,
        end: cutEnd,
      });
      await saved();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      onBusy(false);
    }
  };
  const approveClip = async () => {
    onBusy(true);
    setError("");
    try {
      await api(`/custom-voices/${voiceId}/clips/${clip.id}`, "PATCH", {
        version: clip.version || 1,
        transcript,
        style,
        language,
        quality_status: "OWNER_APPROVED",
      });
      await saved();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      onBusy(false);
    }
  };
  return (
    <article className={s.card}>
      <p>
        {clip.id} · {clip.duration.toFixed(2)} s · {clip.sample_rate} Hz ·{" "}
        {clip.quality_status}
      </p>
      <audio
        controls
        preload="metadata"
        aria-label="Corpus clip audio"
        src={`/api/v1/custom-voices/${voiceId}/clips/${clip.id}/audio`}
      />
      <p>
        QC: {clip.quality.findings.join(", ") || "No clipping/silence finding"}{" "}
        · noise: {clip.quality.noise_status || "MANUAL_LISTENING_REQUIRED"} ·{" "}
        {clip.language} · speaker {clip.speaker_id || voiceId}
      </p>
      {clip.superseded_by && (
        <p>Superseded by {clip.superseded_by}; historical audio retained</p>
      )}
      <details>
        <summary>Adjust boundaries (new immutable clip)</summary>
        <label>
          Start
          <input
            aria-label="Recut start"
            disabled={busy || !!clip.superseded_by}
            type="number"
            step={0.01}
            min={0}
            value={cutStart}
            onChange={(e) => setCutStart(Number(e.target.value))}
          />
        </label>
        <label>
          End
          <input
            aria-label="Recut end"
            disabled={busy || !!clip.superseded_by}
            type="number"
            step={0.01}
            min={0}
            value={cutEnd}
            onChange={(e) => setCutEnd(Number(e.target.value))}
          />
        </label>
        <button disabled={busy || !!clip.superseded_by} onClick={recut}>
          Save adjusted clip
        </button>
      </details>
      <p>
        Transcript origin: {clip.transcript_origin?.kind || "manual"} /
        Alignment: {clip.alignment_status || "Owner listening required"}
      </p>
      {clip.asr && (
        <details>
          <summary>STT candidate and timestamps</summary>
          <p>
            {clip.asr.text ||
              "No speech recognized; manual transcript required"}
          </p>
          <p>
            {clip.asr.language} / probability{" "}
            {clip.asr.language_probability?.toFixed(3)} /{" "}
            {clip.asr.metrics?.inference_seconds?.toFixed(2)} s
          </p>
          {clip.asr.segments.map((r: any, i: number) => (
            <p key={i}>
              {r.start.toFixed(2)}?{r.end.toFixed(2)} s: {r.text}
            </p>
          ))}
          <button
            disabled={
              busy ||
              clip.quality_status === "OWNER_APPROVED" ||
              !!clip.superseded_by
            }
            onClick={async () => {
              onBusy(true);
              setError("");
              try {
                await api(
                  `/custom-voices/${voiceId}/clips/${clip.id}/stt/apply`,
                  "POST",
                  { version: clip.version || 1 },
                );
                await saved();
              } catch (e) {
                setError(e instanceof Error ? e.message : String(e));
              } finally {
                onBusy(false);
              }
            }}
          >
            Apply STT candidate for manual review
          </button>
        </details>
      )}
      <label>
        Transcript clip
        <textarea
          aria-label="Transcript clip"
          disabled={busy}
          value={transcript}
          onChange={(e) => setTranscript(e.target.value)}
        />
      </label>
      <label>
        Style clip
        <input
          disabled={busy}
          value={style}
          onChange={(e) => setStyle(e.target.value)}
        />
      </label>
      <label>
        {"Ng\u00f4n ng\u1eef clip"}
        <input
          aria-label="Clip language"
          disabled={busy}
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
        />
      </label>
      <button
        disabled={busy}
        onClick={async () => {
          onBusy(true);
          setError("");
          try {
            await api(`/custom-voices/${voiceId}/clips/${clip.id}`, "PATCH", {
              version: clip.version || 1,
              language,
              transcript,
              style,
            });
            await saved();
          } catch (e) {
            setError(e instanceof Error ? e.message : String(e));
          } finally {
            onBusy(false);
          }
        }}
      >
        Lưu transcript clip
      </button>
      <button disabled={busy || !transcript.trim()} onClick={approveClip}>
        {
          "T\u00f4i \u0111\u00e3 nghe v\u00e0 x\u00e1c nh\u1eadn transcript clip"
        }
      </button>
      <button
        disabled={busy || !!clip.superseded_by}
        onClick={async () => {
          onBusy(true);
          setError("");
          try {
            await api(`/custom-voices/${voiceId}/clips/${clip.id}`, "PATCH", {
              version: clip.version || 1,
              quality_status: "OWNER_REJECTED",
            });
            await saved();
          } catch (e) {
            setError(e instanceof Error ? e.message : String(e));
          } finally {
            onBusy(false);
          }
        }}
      >
        Reject corpus clip
      </button>
      {error && <p role="alert">{error}</p>}
    </article>
  );
}

export function CustomVoiceLibrary({ children, voices, changed }: Props) {
  const [tab, setTab] = useState("builtin"),
    [profiles, setProfiles] = useState<any[]>([]),
    [config, setConfig] = useState<any>(null),
    [selected, setSelected] = useState(""),
    [profile, setProfile] = useState<any>(null),
    [adding, setAdding] = useState(false),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [query, setQuery] = useState("");
  const [name, setName] = useState(""),
    [speaker, setSpeaker] = useState(""),
    [source, setSource] = useState(""),
    [evidence, setEvidence] = useState(""),
    [consent, setConsent] = useState(false),
    [single, setSingle] = useState(false),
    [commercial, setCommercial] = useState(false),
    [training, setTraining] = useState(false);
  const [audioId, setAudioId] = useState(""),
    [start, setStart] = useState(0),
    [end, setEnd] = useState(5),
    [transcript, setTranscript] = useState(""),
    [style, setStyle] = useState(""),
    [previewText, setPreviewText] = useState(""),
    [taskId, setTaskId] = useState(""),
    [task, setTask] = useState<any>(null),
    [caseId, setCaseId] = useState("narration"),
    [refB, setRefB] = useState(""),
    [refC, setRefC] = useState(""),
    [preset, setPreset] = useState("turbo-ngoc-huyen");
  const [corpusOnly, setCorpusOnly] = useState(false);
  const [clipLanguage, setClipLanguage] = useState("vi");
  const [corpusFilter, setCorpusFilter] = useState(""),
    [showHistory, setShowHistory] = useState(false);
  const player = useRef<HTMLAudioElement>(null);
  const selectionEnd = useRef<number | null>(null);
  const load = async () => {
    const rows = await api<any[]>("/custom-voices");
    setProfiles(rows);
    if (selected) setProfile(await api(`/custom-voices/${selected}`));
  };
  useEffect(() => {
    api("/custom-voices/config")
      .then((v: any) => {
        setConfig(v);
        setPreviewText(v.cases[0]?.text || "");
      })
      .catch((e) => setError(e.message));
    load().catch((e) => setError(e.message));
  }, []);
  useEffect(() => {
    setAudioId("");
    setTask(null);
    setTaskId("");
    if (selected)
      api(`/custom-voices/${selected}`)
        .then(setProfile)
        .catch((e) => {
          const builtin = voices.find((v) => v.id === selected);
          if (builtin)
            setProfile({
              id: builtin.id,
              name: builtin.name,
              revision: 0,
              kind: "builtin",
            });
          else setError(e.message);
        });
    else setProfile(null);
  }, [selected]);
  useEffect(() => {
    if (!taskId) return;
    let closed = false;
    let timer: ReturnType<typeof setTimeout>;
    const poll = () =>
      api<any>(`/tasks/${taskId}`)
        .then((v) => {
          if (closed) return;
          setTask(v);
          if (["queued", "running", "stop_requested"].includes(v.status))
            timer = setTimeout(poll, 750);
          else {
            setBusy(false);
            if (v.status === "failed") setError(v.error);
            load()
              .then(changed)
              .catch((e) => setError(e.message));
          }
        })
        .catch((e) => {
          if (!closed) {
            setBusy(false);
            setError(e.message);
          }
        });
    poll();
    return () => {
      closed = true;
      clearTimeout(timer);
    };
  }, [taskId]);
  const act = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setError("");
    try {
      await fn();
      await load();
      changed();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };
  const currentAudio = profile?.audio?.find((v: any) => v.id === audioId);
  const clipBody = {
    audio_id: audioId,
    start,
    end,
    transcript,
    style,
    language: clipLanguage,
  };
  const filtered = profiles.filter(
    (p) =>
      (tab === "archived"
        ? p.archived
        : !p.archived && p.kind === "custom_reference") &&
      `${p.name} ${p.description} ${p.region} ${(p.tags || []).join(" ")}`
        .toLocaleLowerCase()
        .includes(query.toLocaleLowerCase()),
  );
  const approved = [
    ...new Set<string>(
      profile?.approvals?.map((v: any) => v.reference_version) || [],
    ),
  ];
  const preview = async (
    ref: string,
    batch = false,
    enrollmentOnly = false,
  ) => {
    setBusy(true);
    setError("");
    try {
      const task: any = await api(
        `/custom-voices/${selected}/references/${ref}/${enrollmentOnly ? "enroll" : "preview"}`,
        "POST",
        enrollmentOnly
          ? { request_key: uid() }
          : batch
            ? {
                texts: config.cases.slice(0, 4).map((c: any) => c.text),
                request_key: uid(),
              }
            : { text: previewText, request_key: uid() },
      );
      setTaskId(task.id);
      setTask(task);
    } catch (e) {
      setBusy(false);
      setError(e instanceof Error ? e.message : String(e));
    }
  };
  return (
    <div className={s.page}>
      <header>
        <h1>Thư viện giọng</h1>
        <p>
          VieNeu Turbo cho giọng chính · Nano cho preview nhẹ. Quyền thương mại
          và nghe duyệt được quản lý riêng.
        </p>
      </header>
      <nav className={s.row} aria-label="Phân loại thư viện giọng">
        {[
          ["builtin", "Built-in Voices"],
          ["my", "My Voices"],
          ["archived", "Archive"],
        ].map(([value, label]) => (
          <button
            key={value}
            aria-pressed={tab === value}
            onClick={() => {
              setTab(value);
              setSelected("");
              setAdding(false);
            }}
          >
            {label}
          </button>
        ))}
        <button
          onClick={() => {
            setAdding(true);
            setSelected("");
            setTab("my");
          }}
        >
          Add Voice
        </button>
      </nav>
      {error && <p role="alert">{error}</p>}
      {adding && (
        <section className={s.card} aria-label="Thêm custom voice">
          <h2>Add Voice</h2>
          <p>
            Chỉ nhập audio của một người nói có quyền lưu trữ và clone. Không
            lấy preset/audio TTS đã sinh làm dữ liệu training mặc định.
          </p>
          <label>
            Tên custom voice
            <input value={name} onChange={(e) => setName(e.target.value)} />
          </label>
          <label>
            Người nói / mã người nói
            <input
              value={speaker}
              onChange={(e) => setSpeaker(e.target.value)}
            />
          </label>
          <label>
            Nguồn audio
            <input value={source} onChange={(e) => setSource(e.target.value)} />
          </label>
          <label>
            Bằng chứng hoặc phạm vi cho phép
            <textarea
              value={evidence}
              onChange={(e) => setEvidence(e.target.value)}
            />
          </label>
          <label>
            <input
              type="checkbox"
              checked={consent}
              onChange={(e) => setConsent(e.target.checked)}
            />
            {corpusOnly
              ? "Tôi có quyền lưu và xử lý audio local"
              : "Tôi có quyền lưu trữ audio và clone giọng này"}
          </label>
          <label>
            <input
              type="checkbox"
              checked={single}
              onChange={(e) => setSingle(e.target.checked)}
            />
            Audio thuộc một người nói đã khai báo; tôi không trộn speaker
          </label>
          <label>
            <input
              type="checkbox"
              checked={commercial}
              onChange={(e) => setCommercial(e.target.checked)}
            />
            Tôi khai báo có quyền thương mại (vẫn chờ xác minh)
          </label>
          <label>
            <input
              type="checkbox"
              checked={training}
              onChange={(e) => setTraining(e.target.checked)}
            />
            Tôi khai báo có quyền training (Phase 4A không training)
          </label>
          <label>
            <input
              type="checkbox"
              checked={corpusOnly}
              onChange={(e) => setCorpusOnly(e.target.checked)}
            />
            {"Chỉ quản lý corpus/STT, không cấp quyền clone"}
          </label>
          <button
            disabled={
              busy ||
              !consent ||
              !single ||
              !name.trim() ||
              !speaker.trim() ||
              !source.trim() ||
              !evidence.trim()
            }
            onClick={() =>
              act(async () => {
                const p: any = await api("/custom-voices", "POST", {
                  name,
                  corpus_only: corpusOnly,
                  rights: {
                    speaker,
                    source,
                    evidence,
                    store: consent,
                    clone: consent && !corpusOnly,
                    commercial,
                    training,
                  },
                });
                setSelected(p.id);
                setProfile(p);
                setAdding(false);
              })
            }
          >
            Tạo hồ sơ giọng
          </button>
        </section>
      )}
      {tab === "builtin" && !adding && (
        <>
          <details className={s.card}>
            <summary>Đổi tên hoặc archive preset</summary>
            <select
              aria-label="Preset cần quản lý"
              value={selected}
              onChange={(e) => {
                const v = voices.find((v) => v.id === e.target.value);
                setSelected(e.target.value);
                setProfile(
                  profiles.find((p) => p.id === e.target.value) || {
                    id: v?.id,
                    name: v?.name,
                    revision: 0,
                    kind: "builtin",
                  },
                );
              }}
            >
              <option value="">Chọn preset</option>
              {voices
                .filter((v) => v.kind !== "custom_reference")
                .map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.name}
                  </option>
                ))}
            </select>
            {profile?.kind === "builtin" && (
              <Metadata
                key={`${profile.id}:${profile.revision}`}
                profile={profile}
                saved={() => load().then(changed)}
              />
            )}
          </details>
          {children}
        </>
      )}
      {tab !== "builtin" && !adding && (
        <section>
          <label>
            Tìm giọng của tôi
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Tên, tags, vùng giọng…"
            />
          </label>
          <div className={s.grid}>
            {filtered.map((p) => (
              <article className={s.card} key={p.id}>
                <h2>{p.name}</h2>
                <p>
                  {labels[p.review_status] || p.kind} ·{" "}
                  {p.region || "Chưa khai báo vùng"}
                </p>
                <p>
                  Quyền: {p.rights?.status || "Xem metadata preset"} · thương
                  mại: {p.rights?.commercial_status || "PENDING"}
                </p>
                <button
                  onClick={() => {
                    setSelected(p.id);
                    setProfile(p);
                  }}
                >
                  Voice Details
                </button>
              </article>
            ))}
          </div>
          {!filtered.length && (
            <p>
              Chưa có giọng trong nhóm này. Add Voice để bắt đầu khi bạn có
              audio được phép sử dụng.
            </p>
          )}
        </section>
      )}
      {selected && profile?.id === selected && tab !== "builtin" && !adding && (
        <section className={s.card} aria-label="Chi tiết custom voice">
          <h2>{profile.name}</h2>
          <p>
            ID: {profile.id} · metadata v{profile.revision} ·{" "}
            {labels[profile.review_status] || profile.kind}
          </p>
          <Metadata
            key={`${profile.id}:${profile.revision}`}
            profile={profile}
            saved={() => load().then(changed)}
          />
          {profile.kind === "custom_reference" && (
            <>
              <p>
                {profile.rights.clone
                  ? "Cloning: OWNER_DECLARED"
                  : "Cloning: NOT_GRANTED (corpus only)"}{" "}
                / commercial: PENDING / fine-tuning: chưa khả dụng (Phase 4D).
              </p>
              <details>
                <summary>Provenance và quyền sử dụng</summary>
                <p>Người nói: {profile.rights.speaker}</p>
                <p>Nguồn: {profile.rights.source}</p>
                <p>{profile.rights.evidence}</p>
              </details>
              <h3>Audio nguồn</h3>
              <p>
                Raw được giữ nguyên. Bản chuẩn hóa riêng: mono PCM16 48 kHz,
                không tự tăng âm lượng hay denoise.
              </p>
              <BulkAudioImport
                key={`import:${selected}`}
                voiceId={selected}
                disabled={busy || profile.archived}
                onBusy={setBusy}
                completed={async (value) => {
                  if (value) {
                    setAudioId(value.id);
                    setEnd(Math.min(8, value.quality.duration_seconds));
                    setStart(0);
                  }
                  await load();
                }}
              />
              <label>
                Chọn audio nguồn
                <select
                  aria-label="Audio nguồn"
                  value={audioId}
                  onChange={(e) => {
                    setAudioId(e.target.value);
                    setStart(0);
                    const a = profile.audio.find(
                      (v: any) => v.id === e.target.value,
                    );
                    setEnd(Math.min(8, a?.quality.duration_seconds || 5));
                  }}
                >
                  <option value="">Chọn file</option>
                  {profile.audio.map((a: any) => (
                    <option key={a.id} value={a.id}>
                      {a.original_filename} ·{" "}
                      {a.quality.duration_seconds.toFixed(2)} s
                    </option>
                  ))}
                </select>
              </label>
              {currentAudio && (
                <>
                  <audio
                    ref={player}
                    onTimeUpdate={() => {
                      if (
                        player.current &&
                        selectionEnd.current !== null &&
                        player.current.currentTime >= selectionEnd.current
                      ) {
                        player.current.pause();
                        selectionEnd.current = null;
                      }
                    }}
                    controls
                    src={`/api/v1/custom-voices/${selected}/audio/${audioId}`}
                  />
                  <p>
                    {currentAudio.quality.sample_rate} Hz · clipping{" "}
                    {(100 * currentAudio.quality.clipped_fraction).toFixed(3)}%
                    · silence{" "}
                    {(100 * currentAudio.quality.silence_fraction).toFixed(1)}%
                    ·{" "}
                    {currentAudio.quality.findings.join(", ") ||
                      "QC kỹ thuật không phát hiện lỗi"}
                  </p>
                  <a
                    href={`/api/v1/custom-voices/${selected}/audio/${audioId}?raw=true`}
                    download
                  >
                    Tải raw gốc
                  </a>
                  <details>
                    <summary>Checksum và thông tin nguồn</summary>
                    <p>SHA-256 raw: {currentAudio.source_sha256}</p>
                    <p>SHA-256 chuẩn hóa: {currentAudio.normalized_sha256}</p>
                    <p>
                      Gốc {currentAudio.source_sample_rate} Hz /{" "}
                      {currentAudio.source_channels} kênh
                    </p>
                  </details>
                  <p>
                    Speaker: {currentAudio.speaker_id || profile.rights.speaker}{" "}
                    · Language:{" "}
                    {currentAudio.language || profile.language || "und"}
                  </p>
                  {currentAudio.quality.noise_status && (
                    <p>
                      Noise: {currentAudio.quality.noise_status} · proxy floor{" "}
                      {currentAudio.quality.noise_floor_proxy_dbfs} dBFS
                      (heuristic; listen to confirm)
                    </p>
                  )}
                  <SegmentationPanel
                    key={audioId}
                    voiceId={selected}
                    audio={currentAudio}
                    language={clipLanguage}
                    disabled={busy || profile.archived}
                    onBusy={setBusy}
                    saved={load}
                  />
                  <div className={s.row}>
                    <label>
                      Bắt đầu (giây)
                      <input
                        type="number"
                        min="0"
                        step="0.01"
                        value={start}
                        onChange={(e) => setStart(Number(e.target.value))}
                      />
                    </label>
                    <button
                      onClick={() =>
                        setStart(
                          Number((player.current?.currentTime || 0).toFixed(2)),
                        )
                      }
                    >
                      Lấy thời điểm bắt đầu
                    </button>
                    <label>
                      Kết thúc (giây)
                      <input
                        type="number"
                        min="0"
                        step="0.01"
                        value={end}
                        onChange={(e) => setEnd(Number(e.target.value))}
                      />
                    </label>
                    <button
                      onClick={() =>
                        setEnd(
                          Number((player.current?.currentTime || 0).toFixed(2)),
                        )
                      }
                    >
                      Lấy thời điểm kết thúc
                    </button>
                  </div>
                  <button
                    onClick={() => {
                      if (player.current && start >= 0 && end > start) {
                        selectionEnd.current = end;
                        player.current.currentTime = start;
                        player.current.play().catch((e) => setError(e.message));
                      }
                    }}
                  >
                    {"Nghe \u0111o\u1ea1n \u0111ang ch\u1ecdn"}
                  </button>
                  <label>
                    {"Ng\u00f4n ng\u1eef \u0111o\u1ea1n"}
                    <input
                      aria-label="Segment language"
                      value={clipLanguage}
                      onChange={(e) => setClipLanguage(e.target.value)}
                    />
                  </label>
                  <label>
                    Transcript thủ công
                    <textarea
                      value={transcript}
                      onChange={(e) => setTranscript(e.target.value)}
                    />
                  </label>
                  <label>
                    Phong cách của đoạn reference
                    <input
                      value={style}
                      onChange={(e) => setStyle(e.target.value)}
                    />
                  </label>
                  <button
                    disabled={busy || profile.archived}
                    onClick={() =>
                      act(() =>
                        api(
                          `/custom-voices/${selected}/references`,
                          "POST",
                          clipBody,
                        ),
                      )
                    }
                  >
                    Lưu reference mới (3–8 giây)
                  </button>
                  <button
                    disabled={busy || profile.archived}
                    onClick={() =>
                      act(() =>
                        api(
                          `/custom-voices/${selected}/clips`,
                          "POST",
                          clipBody,
                        ),
                      )
                    }
                  >
                    Thêm clip vào corpus
                  </button>
                </>
              )}
              <h3>References</h3>
              <p>
                Thay reference là một phiên bản mới; các bản cũ và audio đã sinh
                được giữ nguyên.
              </p>
              {config?.enrollment?.status === "BLOCKED_BACKEND" && (
                <p role="note">
                  Bộ mã hóa reference chưa được cài đầy đủ. Bạn vẫn có thể
                  import, chọn reference và quản lý corpus; preview thật đang bị
                  chặn. Không có tải model tự động.
                </p>
              )}
              <label>
                Nội dung preview
                <textarea
                  value={previewText}
                  onChange={(e) => setPreviewText(e.target.value)}
                />
              </label>
              {config?.enrollment?.status === "BLOCKED_RESOURCE" && (
                <p role="note">
                  {"BLOCKED_RESOURCE: RAM kh\u1ea3 d\u1ee5ng "}
                  {(config.enrollment.available_ram_bytes / 1024 ** 3).toFixed(
                    2,
                  )}
                  {
                    " GiB; enrollment c\u1ea7n 3 GiB. Guard gi\u1eef nguy\u00ean."
                  }
                </p>
              )}
              {profile.active_reference &&
                approved.includes(profile.active_reference) &&
                !profile.archived && (
                  <button
                    onClick={() => {
                      localStorage.setItem(
                        "studio.voice",
                        selected + "-" + profile.active_reference,
                      );
                      window.location.assign("/create?draft=" + uid());
                    }}
                  >
                    {
                      "D\u00f9ng reference m\u1eb7c \u0111\u1ecbnh cho b\u1ea3n thu m\u1edbi"
                    }
                  </button>
                )}
              {profile.references.map((r: any) => {
                const previews = (profile.previews || []).filter(
                  (p: any) => p.reference_version === r.id,
                );
                const latest = previews.at(-1);
                return (
                  <article className={s.card} key={r.id}>
                    <h4>Reference {r.id}</h4>
                    {r.id === profile.active_reference && (
                      <p>{"Reference m\u1eb7c \u0111\u1ecbnh"}</p>
                    )}
                    <button
                      disabled={busy || profile.archived}
                      onClick={() => preview(r.id, false, true)}
                    >
                      {"Enrollment "}
                      {r.id}
                    </button>
                    <button
                      disabled={busy || profile.archived}
                      onClick={() => preview(r.id, true)}
                    >
                      {"Sinh 4 preview (m\u1ed9t l\u1ea7n n\u1ea1p model)"}
                    </button>
                    {approved.includes(r.id) &&
                      r.id !== profile.active_reference && (
                        <button
                          disabled={busy || profile.archived}
                          onClick={() =>
                            act(() =>
                              api(
                                `/custom-voices/${selected}/references/${r.id}/default`,
                                "POST",
                                { revision: profile.revision },
                              ),
                            )
                          }
                        >
                          {
                            "Ch\u1ecdn l\u00e0m reference m\u1eb7c \u0111\u1ecbnh"
                          }
                        </button>
                      )}

                    <p>
                      {r.start}–{r.end} s · {r.style || "Chưa gắn style"} ·{" "}
                      {approved.includes(r.id)
                        ? "Đã nghe duyệt"
                        : "Chưa nghe duyệt"}
                    </p>
                    <audio
                      controls
                      src={`/api/v1/custom-voices/${selected}/references/${r.id}/audio`}
                    />
                    <p>
                      Transcript:{" "}
                      {r.transcript ||
                        "Không cần transcript để Turbo clone; corpus training cần nhập riêng."}
                    </p>
                    <button
                      disabled={busy || profile.archived}
                      onClick={() => preview(r.id)}
                    >
                      Sinh preview {r.id}
                    </button>
                    {previews.map((p: any) => (
                      <div key={p.job_id}>
                        <p>{p.text}</p>
                        {p.metrics && (
                          <p>
                            {p.metrics.audio_seconds?.toFixed(2)} s · RTF{" "}
                            {p.metrics.rtf?.toFixed(3)} · RAM{" "}
                            {(
                              (p.metrics.peak_worker_rss_bytes ||
                                p.metrics.worker_os_peak_rss_bytes ||
                                0) /
                              1024 ** 2
                            ).toFixed(0)}{" "}
                            MiB
                          </p>
                        )}
                        <audio controls src={p.audio_url} />
                      </div>
                    ))}
                    {latest && !approved.includes(r.id) && (
                      <button
                        disabled={busy || profile.archived}
                        onClick={() =>
                          act(() =>
                            api(
                              `/custom-voices/${selected}/references/${r.id}/approve`,
                              "POST",
                              {
                                job_id: latest.job_id,
                                listening_approved: true,
                              },
                            ),
                          )
                        }
                      >
                        Tôi đã nghe {r.id} — đăng ký sử dụng
                      </button>
                    )}
                  </article>
                );
              })}
              {task && (
                <p role="status">
                  Preview: {task.status}
                  {task.error ? ` · ${task.error}` : ""}
                </p>
              )}
              <section aria-label="Corpus statistics">
                <h3>{"Th\u1ed1ng k\u00ea corpus"}</h3>
                {profile.statistics && (
                  <dl>
                    {[
                      [
                        "Audio total (s)",
                        profile.statistics.audio_seconds.toFixed(2),
                      ],
                      [
                        "Audio QC pass (s)",
                        profile.statistics.qc_audio_seconds.toFixed(2),
                      ],
                      [
                        "Approved unique audio (s)",
                        profile.statistics.approved_unique_seconds?.toFixed(
                          2,
                        ) || "0.00",
                      ],
                      [
                        "Approved clip total (s)",
                        profile.statistics.approved_clip_seconds?.toFixed(2) ||
                          "0.00",
                      ],
                      ["Clips", profile.statistics.clips],
                      [
                        "Transcribed clips",
                        profile.statistics.transcribed_clips,
                      ],
                      [
                        "Owner-approved clips",
                        profile.statistics.approved_clips,
                      ],
                      [
                        "QC-usable references",
                        profile.statistics.usable_references,
                      ],
                      [
                        "Enrolled references",
                        profile.statistics.enrolled_references,
                      ],
                    ].map(([label, value]) => (
                      <React.Fragment key={label}>
                        <dt>{label}</dt>
                        <dd>{value}</dd>
                      </React.Fragment>
                    ))}
                  </dl>
                )}
                <p>
                  Dataset readiness:{" "}
                  {profile.statistics?.dataset_readiness || "EMPTY"}
                </p>
                <p>
                  {
                    "Metadata ng\u00f4n ng\u1eef \u0111\u1ed9c l\u1eadp v\u1edbi engine. Adapter Turbo hi\u1ec7n h\u1ed7 tr\u1ee3: "
                  }
                  {config?.synthesis_languages?.join(", ")}
                </p>
              </section>
              <h3>Corpus</h3>
              <SpeechPanel
                key={`speech:${selected}`}
                profile={profile}
                config={config?.stt}
                disabled={busy || profile.archived}
                onBusy={setBusy}
                saved={load}
              />
              {profile.corpus_only && (
                <p role="note">
                  CORPUS ONLY: no cloning or production-voice permission.
                </p>
              )}
              <p>
                Speaker: {profile.rights.speaker}.{" "}
                {"Transcript tự động và thủ công đều cần Owner nghe duyệt."}
              </p>
              <label>
                Filter language/style/review
                <input
                  aria-label="Corpus filter"
                  value={corpusFilter}
                  onChange={(e) => setCorpusFilter(e.target.value)}
                />
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={showHistory}
                  onChange={(e) => setShowHistory(e.target.checked)}
                />
                Show superseded clips
              </label>
              {profile.clips
                .filter(
                  (c: any) =>
                    (showHistory || !c.superseded_by) &&
                    `${c.language} ${c.style} ${c.quality_status}`
                      .toLowerCase()
                      .includes(corpusFilter.toLowerCase()),
                )
                .map((c: any) => (
                  <ClipEditor
                    key={`${c.id}:${c.version || 1}`}
                    clip={c}
                    voiceId={selected}
                    saved={load}
                    busy={busy}
                    onBusy={setBusy}
                  />
                ))}
              <button
                disabled={busy || !profile.clips.length || profile.archived}
                onClick={() =>
                  act(() =>
                    api(`/custom-voices/${selected}/datasets`, "POST", {}),
                  )
                }
              >
                Đóng băng snapshot corpus
              </button>
              <p>
                Snapshot bất biến để tái hiện dữ liệu. Không tạo training run
                hoặc tự cấp quyền training.
              </p>
              {profile.datasets.map((v: string) => (
                <p key={v}>
                  <a
                    href={`/api/v1/custom-voices/${selected}/datasets/${v}`}
                    download
                  >
                    Dataset {v.slice(0, 12)}
                  </a>
                </p>
              ))}
              <DatasetExport
                key={`datasets:${selected}`}
                profile={profile}
                disabled={busy || profile.archived}
                onBusy={setBusy}
                saved={load}
              />
              <h3>So sánh trong Quality Lab</h3>
              <p>
                A: preset · B/C: hai reference cùng người nói. Mỗi lượt so sánh
                dùng cùng văn bản; cần reference đã nghe duyệt.
              </p>
              <label>
                Preset A
                <select
                  value={preset}
                  onChange={(e) => setPreset(e.target.value)}
                >
                  {voices
                    .filter(
                      (v) =>
                        v.engine === "vieneu-turbo" &&
                        v.kind !== "custom_reference",
                    )
                    .map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.name}
                      </option>
                    ))}
                </select>
              </label>
              <label>
                Reference B
                <select value={refB} onChange={(e) => setRefB(e.target.value)}>
                  <option value="">Chọn reference đã duyệt</option>
                  {approved.map((v: string) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              </label>
              <label>
                Reference C (tùy chọn)
                <select value={refC} onChange={(e) => setRefC(e.target.value)}>
                  <option value="">Không dùng</option>
                  {approved
                    .filter((v: string) => v !== refB)
                    .map((v: string) => (
                      <option key={v}>{v}</option>
                    ))}
                </select>
              </label>
              <label>
                Đoạn nghe thử
                <select
                  value={caseId}
                  onChange={(e) => setCaseId(e.target.value)}
                >
                  {config?.cases.map((c: any) => (
                    <option key={c.id} value={c.id}>
                      {{
                        narration: "Kể chuyện nhẹ nhàng",
                        dialogue: "Lời thoại",
                        thought: "Độc thoại nội tâm",
                        japanese: "Tên riêng Nhật",
                      }[c.id as string] || c.id}
                    </option>
                  ))}
                </select>
              </label>
              <button
                disabled={busy || !refB || profile.archived}
                onClick={() =>
                  act(async () => {
                    const row: any = await api("/quality/runs", "POST", {
                      kind: "custom_reference",
                      request_key: uid(),
                      voice_id: preset,
                      voice_ids: [
                        preset,
                        selected + "-" + refB,
                        ...(refC ? [selected + "-" + refC] : []),
                      ],
                      text: config.cases.find((c: any) => c.id === caseId).text,
                    });
                    window.location.assign(`/quality?run=${row.run_id}`);
                  })
                }
              >
                So sánh A/B/C trong Quality Lab
              </button>
            </>
          )}
        </section>
      )}
    </div>
  );
}
