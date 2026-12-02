import React, { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  Play,
  Shuffle,
  Download,
  FlaskConical,
  BookOpen,
  Check,
  RefreshCw,
} from "lucide-react";
import {
  api,
  uid,
  active,
  duration,
  localSave,
  type Voice,
  type Task,
} from "./api";
import s from "./quality.module.css";
import { DirectorPanel } from "./director";
import { ListeningMarks } from "./listening-marks";

type Studio = {
  voices: Voice[];
  tasks: Task[];
  play: (p: { url: string; title: string }) => void;
  reload: () => void;
  error: (e: unknown) => void;
};
type Candidate = { input: string; provenance: string; review_status?: string };
type Name = {
  original_term: string;
  language: string;
  native_reading: string | null;
  candidates: Candidate[];
  provenance: string;
};
type Entry = Name & {
  id: string;
  version: number;
  scope: string;
  scope_id: string;
  compatibility: Record<string, string>;
  review_status: string;
  approved_pronunciation: string | null;
};
const msg = (e: unknown) => (e instanceof Error ? e.message : String(e));
function Problem({ text }: { text: string }) {
  return text ? (
    <p className={s.error} role="alert">
      {text}
    </p>
  ) : null;
}
function useRows(path: string) {
  const [rows, setRows] = useState<any[]>([]);
  const load = () => api<any[]>(path).then(setRows);
  useEffect(() => {
    load().catch(() => {});
  }, [path]);
  return { rows, load };
}
function downloadJSON(value: unknown, name: string) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function shuffle<T>(values: T[]) {
  const copy = [...values];
  for (let i = copy.length - 1; i > 0; i--) {
    const random = new Uint32Array(1);
    crypto.getRandomValues(random);
    const j = random[0] % (i + 1);
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}
const labelStatus = (status: string) =>
  ({
    pending: "Đang chờ",
    running: "Đang tạo",
    succeeded: "Đã có audio",
    blocked: "Đang bị chặn tài nguyên",
    failed: "Cần xử lý",
    cancelled: "Đã dừng",
    waiting_remote: "Chờ chạy/import Kaggle thủ công",
  })[status] || status;

export function AssemblyABButton({
  projectId,
  disabled = false,
}: {
  projectId: string;
  disabled?: boolean;
}) {
  const nav = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const request = useRef(uid());
  return (
    <span className={s.inline}>
      <button
        disabled={disabled || busy}
        onClick={async () => {
          setBusy(true);
          try {
            const result = await api<any>(
              `/projects/${projectId}/assembly-ab`,
              "POST",
              { request_key: request.current },
            );
            nav("/quality?run=" + result.run_id);
          } catch (e) {
            setError(msg(e));
          } finally {
            setBusy(false);
          }
        }}
      >
        <FlaskConical size={16} />
        {busy ? "Đang chuẩn bị…" : "Nghe A/B khoảng nghỉ"}
      </button>
      <Problem text={error} />
    </span>
  );
}

export function QualityPage({ app }: { app: Studio }) {
  const [query, setQuery] = useSearchParams();
  const [config, setConfig] = useState<any>(null),
    [text, setText] = useState(""),
    [voice, setVoice] = useState("turbo-ngoc-huyen");
  const [run, setRun] = useState<any>(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [comment, setComment] = useState("");
  const [reveal, setReveal] = useState(false),
    [order, setOrder] = useState<string[]>([]);
  const [sampling, setSampling] = useState(
    "Touya nhìn Masachika rồi khẽ nói: “Chúng mình vẫn đang nghe. Cậu cứ kể chậm thôi.”",
  );
  const runs = useRows("/quality/runs");
  const runId = query.get("run") || "";
  const submitting = useRef(false);
  useEffect(() => {
    api("/quality/config")
      .then((c) => {
        setConfig(c);
        setText(c.corpus);
      })
      .catch((e) => setError(msg(e)));
  }, []);
  useEffect(() => {
    if (app.voices.length && !app.voices.some((v) => v.id === voice)) {
      const first = app.voices.find(
        (v) => v.engine_status === "READY" && v.model_status === "READY",
      );
      if (first) setVoice(first.id);
    }
  }, [app.voices]);
  useEffect(() => {
    if (!runId) {
      setRun(null);
      return;
    }
    let closed = false;
    let timer: ReturnType<typeof setTimeout>;
    const poll = () =>
      api("/quality/runs/" + runId)
        .then((value) => {
          if (closed) return;
          setRun(value);
          timer = setTimeout(
            poll,
            ["pending", "running"].includes(value.status) ? 1200 : 8000,
          );
        })
        .catch((e) => {
          if (!closed) setError(msg(e));
        });
    poll();
    return () => {
      closed = true;
      clearTimeout(timer);
    };
  }, [runId]);
  useEffect(() => {
    if (run?.id && run.variants)
      setOrder(shuffle(run.variants.map((v: any) => String(v.label))));
    setReveal(false);
  }, [run?.id]);
  useEffect(() => {
    if (!run?.variants) return;
    const labels: string[] = run.variants.map((v: any) => String(v.label));
    setOrder((previous) => [
      ...previous.filter((label) => labels.includes(label)),
      ...shuffle(labels.filter((label: string) => !previous.includes(label))),
    ]);
  }, [run?.variants?.map((v: any) => v.label).join("|")]);
  const task = app.tasks.find((t) => t.payload.run_id === runId);
  async function start(kind = "benchmark") {
    if (submitting.current) return;
    submitting.current = true;
    setBusy(true);
    setError("");
    try {
      const result = await api("/quality/runs", "POST", {
        kind,
        text: kind === "sampling" ? sampling : text,
        voice_id: voice,
        pause: 0.35,
        request_key: uid(),
      });
      setQuery({ run: result.run_id });
      runs.load();
      app.reload();
    } catch (e) {
      setError(msg(e));
    } finally {
      setBusy(false);
      submitting.current = false;
    }
  }
  const shown = order
    .map((label) => run?.variants.find((v: any) => v.label === label))
    .filter(Boolean);
  return (
    <div className={s.page}>
      <header>
        <span className={s.eyebrow}>VOICE QUALITY SPRINT 01</span>
        <h1>Nghe và thử chất lượng</h1>
        <p>
          So sánh cùng nội dung, giữ nguyên giọng và ghi lại cấu hình thực tế.
        </p>
      </header>
      <Problem text={error} />
      {config?.baseline && (
        <section className={s.card}>
          <div className={s.row}>
            <div>
              <h2>Bản gốc Ngọc Huyền</h2>
              <p>
                {duration(config.baseline.duration)} ·{" "}
                {config.baseline.configuration.model.engine} · khoảng nghỉ{" "}
                {config.baseline.pause} giây
              </p>
            </div>
            <button
              onClick={() =>
                app.play({
                  url: config.baseline.audio_url,
                  title: "Baseline Owner · Ngọc Huyền",
                })
              }
            >
              <Play size={16} />
              Nghe bản gốc
            </button>
          </div>
        </section>
      )}
      <section className={s.card}>
        <div className={s.row}>
          <h2>Bộ thử A–E</h2>
          <Link to="/pronunciation/lab">
            <BookOpen size={16} />
            Pronunciation Lab
          </Link>
        </div>
        <p>
          Văn bản mẫu do ứng dụng viết cho thử nghiệm, hướng tới 45–90 giây.
          Thời lượng thực tế được ghi sau khi sinh.
        </p>
        <label>
          Nội dung thử
          <textarea
            aria-label="Nội dung quality benchmark"
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={7}
            maxLength={2500}
          />
        </label>
        <div className={s.row}>
          <label>
            Giọng cố định
            <select
              aria-label="Giọng quality benchmark"
              value={voice}
              onChange={(e) => setVoice(e.target.value)}
            >
              {app.voices.map((v) => (
                <option
                  value={v.id}
                  key={v.id}
                  disabled={
                    v.engine_status !== "READY" || v.model_status !== "READY"
                  }
                >
                  {v.name} · {v.engine}
                </option>
              ))}
            </select>
          </label>
          <button
            className={s.primary}
            disabled={busy || !text.trim() || !!(task && active(task))}
            onClick={() => start()}
          >
            <FlaskConical size={17} />
            Tạo bộ A–E
          </button>
          <button
            disabled={busy}
            onClick={() =>
              setText(
                config.storytelling.cases.map((v: any) => v.text).join("\n\n"),
              )
            }
          >
            Nạp corpus kể chuyện (9 nhóm)
          </button>
          <button
            disabled={busy || !text.trim() || !!(task && active(task))}
            onClick={() => start("storytelling")}
          >
            Tạo A–E storytelling
          </button>
        </div>
        <details>
          <summary>Các biến được thử</summary>
          <ul>
            <li>A: Cấu hình baseline.</li>
            <li>B: Adaptive pause, dùng đúng raw audio của A.</li>
            <li>C: Ứng viên cách đọc tên chưa được duyệt.</li>
            <li>D: Chia đoạn theo câu/tên riêng.</li>
            <li>
              E: Kết hợp các thay đổi thử nghiệm, chưa phải bản được chọn tốt
              nhất.
            </li>
          </ul>
          <p>
            Mặc định tạo production hiện tại được giữ nguyên. Chỉ anh mới chọn
            bản nghe phù hợp.
          </p>
        </details>
        <details>
          <summary>A–E storytelling thử những gì?</summary>
          <p>
            A: baseline; B: cùng raw A, adaptive pause; C: chia theo ngữ
            cảnh/lượt thoại; D: direction với điều khiển engine hỗ trợ; E: kết
            hợp C và D. Turbo D/E thử temperature 0,75 và khoảng nghỉ; không có
            emotion control hay tốc độ trực tiếp. Các bản dùng cùng nội dung/từ
            điển. Local plan không gửi corpus ra ngoài.
          </p>
        </details>
        <details>
          <summary>Sweep sampling nhỏ của Turbo</summary>
          <p>
            Mỗi lượt chỉ thay một yếu tố: temperature 0,70 hoặc repetition
            penalty 1,10, kèm hai lượt mặc định để quan sát biến động. Không có
            seed/speed/emotion control.
          </p>
          <textarea
            aria-label="Nội dung sampling"
            value={sampling}
            onChange={(e) => setSampling(e.target.value)}
            maxLength={280}
            rows={3}
          />
          <button
            disabled={
              busy ||
              app.voices.find((v) => v.id === voice)?.engine !== "vieneu-turbo"
            }
            onClick={() => start("sampling")}
          >
            Chạy sweep câu ngắn
          </button>
        </details>
      </section>
      <DirectorPanel
        text={text}
        voice={voice}
        sample={config?.smoke_text || ""}
        app={app}
      />
      <section className={s.card}>
        <label>
          Mở lượt thử
          <select
            aria-label="Lượt quality study"
            value={runId}
            onChange={(e) =>
              setQuery(e.target.value ? { run: e.target.value } : {})
            }
          >
            <option value="">Chọn lượt đã lưu</option>
            {runs.rows.map((r) => (
              <option key={r.id} value={r.id}>
                {r.kind === "storytelling" ? "Storytelling · " : "Sprint 01 · "}
                {new Date(r.created * 1000).toLocaleString("vi-VN")} ·{" "}
                {app.voices.find((v) => v.id === r.voice_id)?.name ||
                  r.voice_id}{" "}
                · {labelStatus(r.status)}
              </option>
            ))}
          </select>
        </label>
      </section>
      {run && (
        <>
          <section className={s.card}>
            <div className={s.row}>
              <h2>Nghe so sánh · {labelStatus(run.status)}</h2>
              <button onClick={() => setOrder(shuffle(order))}>
                <Shuffle size={16} />
                Xáo trộn
              </button>
              <label className={s.check}>
                <input
                  type="checkbox"
                  checked={reveal}
                  onChange={(e) => setReveal(e.target.checked)}
                />
                Hiện cấu hình
              </label>
            </div>
            <p>
              Nghe lần lượt bằng trình phát chung. Các chỉ số bên dưới chỉ là
              chẩn đoán.
            </p>
            <Problem text={run.error || ""} />
            {!run.execution &&
              ["benchmark", "sampling", "storytelling"].includes(run.kind) && (
                <button
                  disabled={busy}
                  onClick={async () => {
                    setBusy(true);
                    try {
                      const next = await api(
                        `/compute/studies/${run.id}/prepare`,
                        "POST",
                        {},
                      );
                      setQuery({ run: next.id });
                      runs.load();
                    } catch (e) {
                      setError(msg(e));
                    } finally {
                      setBusy(false);
                    }
                  }}
                >
                  Chuẩn bị cohort Kaggle mới
                </button>
              )}
            {run.execution && (
              <div>
                <p>
                  Cohort GPU riêng · EXPERIMENTAL. Chạy notebook rồi import;
                  không tái sử dụng baseline CPU.
                </p>
                {run.transfers?.map((key: string) => (
                  <p key={key}>
                    <a
                      href={`/api/v1/compute/transfers/${key}/input.zip`}
                      download
                    >
                      Tải gói {key.slice(0, 8)}
                    </a>
                  </p>
                ))}
                <Link to="/settings">
                  Import bundle và xem Compute progress
                </Link>
              </div>
            )}
            {!task &&
              !run.execution &&
              ["blocked", "failed", "cancelled", "pending", "running"].includes(
                run.status,
              ) && (
                <button
                  disabled={busy}
                  onClick={async () => {
                    setBusy(true);
                    try {
                      await api(`/quality/runs/${run.id}/resume`, "POST", {
                        request_key: uid(),
                      });
                      app.reload();
                    } catch (e) {
                      setError(msg(e));
                    } finally {
                      setBusy(false);
                    }
                  }}
                >
                  Tiếp tục study đã lưu
                </button>
              )}
            {task && active(task) && (
              <button
                onClick={() =>
                  api(`/tasks/${task.id}/stop`, "POST", {})
                    .then(app.reload)
                    .catch(app.error)
                }
              >
                Dừng sau đoạn hiện tại
              </button>
            )}
            {task &&
              ["failed", "interrupted", "cancelled"].includes(task.status) && (
                <button
                  onClick={() =>
                    api(`/tasks/${task.id}/resume`, "POST", {
                      request_key: uid(),
                    })
                      .then(app.reload)
                      .catch(app.error)
                  }
                >
                  <RefreshCw size={16} />
                  Tiếp tục lượt này
                </button>
              )}
            <label>
              Nhận xét sau khi nghe
              <textarea
                aria-label="Nhận xét quality study"
                value={comment}
                onChange={(e) => setComment(e.target.value)}
                rows={2}
                maxLength={2000}
              />
            </label>
            {run.owner_review && (
              <p role="status">
                Đã lưu lựa chọn của bạn ·{" "}
                {new Date(run.owner_review.created * 1000).toLocaleString(
                  "vi-VN",
                )}
              </p>
            )}
          </section>
          <div className={s.grid}>
            {shown.map((v: any, i: number) => (
              <article className={s.card} key={v.label}>
                <div className={s.row}>
                  <h3>
                    {reveal ? `${v.label} · ${v.description}` : `Bản ${i + 1}`}
                  </h3>
                  <span>{labelStatus(v.status)}</span>
                </div>
                {reveal && v.repair_audio && (
                  <details>
                    <summary>Cấu hình bản nghe</summary>
                    <pre
                      style={{
                        whiteSpace: "pre-wrap",
                        overflowWrap: "anywhere",
                      }}
                    >
                      {JSON.stringify(
                        {
                          voice: v.configuration?.voice?.name,
                          reference: v.configuration?.voice?.reference,
                          model_revision: v.configuration?.model?.revision,
                          sampling:
                            v.effective_sampling || v.effective_parameters,
                          assembly_policy: v.repair_audio.policy,
                          raw_pcm_preserved: v.repair_audio.raw_pcm_preserved,
                        },
                        null,
                        2,
                      )}
                    </pre>
                  </details>
                )}
                {reveal && v.dictionary && (
                  <p>Đang thử cách đọc giả thuyết, chưa được Owner duyệt.</p>
                )}
                <div className={s.row}>
                  <button
                    disabled={!v.audio_url}
                    onClick={() =>
                      app.play({
                        url: v.audio_url,
                        title: reveal
                          ? `Quality ${v.label}`
                          : `Nghe so sánh · Bản ${i + 1}`,
                      })
                    }
                  >
                    <Play size={16} />
                    Nghe bản {i + 1}
                  </button>
                  {v.audio_url && (
                    <a href={v.audio_url} download>
                      <Download size={15} />
                      WAV
                    </a>
                  )}
                </div>
                {v.audio_url && (
                  <ListeningMarks
                    key={`${run.id}:${v.label}`}
                    run={run}
                    variant={v}
                    updated={setRun}
                  />
                )}
                {v.metrics && (
                  <>
                    <p>
                      {duration(v.metrics.audio_seconds)} ·{" "}
                      {v.metrics.raw_audio_reused
                        ? "Dùng lại raw audio, chỉ ghép lại"
                        : "Audio mới trong lượt thử"}
                    </p>
                    <details>
                      <summary>Thông số chẩn đoán</summary>
                      <dl>
                        <dt>RTF inference</dt>
                        <dd>
                          {v.metrics.rtf?.toFixed(3) ?? "Không inference lại"}
                        </dd>
                        <dt>Nạp model / inference</dt>
                        <dd>
                          {v.metrics.load_seconds?.toFixed(2)} /{" "}
                          {v.metrics.inference_seconds?.toFixed(2)} s
                        </dd>
                        <dt>Peak worker RAM</dt>
                        <dd>
                          {(
                            v.metrics.peak_worker_rss_bytes /
                            1024 ** 2
                          ).toFixed(1)}{" "}
                          MiB
                        </dd>
                        <dt>Khoảng lặng p50 / p90</dt>
                        <dd>
                          {v.metrics.silence.p50_seconds?.toFixed(3) ?? "—"} /{" "}
                          {v.metrics.silence.p90_seconds?.toFixed(3) ?? "—"} s
                        </dd>
                        <dt>F0 median / độ lệch</dt>
                        <dd>
                          {v.metrics.f0.median_hz?.toFixed(1) ?? "—"} /{" "}
                          {v.metrics.f0.std_hz?.toFixed(1) ?? "—"} Hz
                        </dd>
                        <dt>QC kỹ thuật</dt>
                        <dd>{v.metrics.quality.technical_status}</dd>
                      </dl>
                      <p>
                        F0 là ước lượng thô có thể sai octave. Không xác minh bỏ
                        từ, phát âm hoặc độ tự nhiên.
                      </p>
                    </details>
                    <button
                      onClick={() =>
                        api(`/quality/runs/${run.id}/review`, "POST", {
                          preferred_variant: v.label,
                          comment,
                        })
                          .then(setRun)
                          .catch(app.error)
                      }
                    >
                      <Check size={16} />
                      Chọn bản này
                    </button>
                  </>
                )}
              </article>
            ))}
          </div>
          <a
            className={s.download}
            href={`/api/v1/quality/runs/${run.id}/manifest`}
            download
          >
            <Download size={16} />
            Tải manifest kết quả
          </a>
        </>
      )}
    </div>
  );
}

function sentenceFor(text: string, term: string) {
  const sentence = text
    .split(/(?<=[.!?…])\s+/)
    .find((line) => line.includes(term) && line.length <= 600);
  return sentence || `${term} bước vào thư viện và khẽ chào mọi người.`;
}

function speechAnnotations(text: string, annotations: any[]) {
  const result: any[] = [];
  let cursor = 0;
  for (const annotation of [...annotations].sort((a, b) => a.start - b.start)) {
    if (text.slice(cursor, annotation.start).trim())
      result.push({
        kind: "narration",
        quote: text.slice(cursor, annotation.start),
        localFallback: true,
      });
    result.push(annotation);
    cursor = annotation.end;
  }
  if (text.slice(cursor).trim())
    result.push({
      kind: "narration",
      quote: text.slice(cursor),
      localFallback: true,
    });
  return result;
}

function NameCard({
  name,
  existing,
  voice,
  scope,
  scopeId,
  text,
  onSaved,
  app,
}: {
  name: Name;
  existing?: Entry;
  voice: string;
  scope: string;
  scopeId: string;
  text: string;
  onSaved: () => void;
  app: Studio;
}) {
  const [entry, setEntry] = useState<Entry | undefined>(existing);
  const [options, setOptions] = useState(
    (existing?.candidates || name.candidates).map((c) => c.input).join("\n"),
  );
  const [native, setNative] = useState(
    existing?.native_reading || name.native_reading || "",
  );
  const [language, setLanguage] = useState(
    existing?.language || name.language || "und",
  );
  const [context, setContext] = useState(sentenceFor(text, name.original_term));
  const [dirty, setDirty] = useState(!existing),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [previewId, setPreviewId] = useState("");
  const readings = [
    ...new Set(
      options
        .split("\n")
        .map((c) => c.trim())
        .filter(Boolean),
    ),
  ];
  async function save() {
    if (readings.length < 1 || readings.length > 5)
      throw new Error(
        "Cần từ 1 đến 5 ứng viên; hãy giữ lại những cách đọc muốn thử.",
      );
    if (entry && !dirty) return entry;
    const record = await api<Entry>("/pronunciation/entries", "POST", {
      id: entry?.id,
      version: entry?.version,
      original_term: name.original_term,
      language,
      native_reading: native || null,
      candidates: readings.map((input) => ({
        input,
        provenance:
          name.candidates.find((c) => c.input === input)?.provenance ||
          "owner-input",
      })),
      compatibility: { voice_id: voice },
      scope,
      scope_id: scope === "global" ? "" : scopeId,
      provenance: name.provenance,
    });
    setEntry(record);
    setDirty(false);
    onSaved();
    return record;
  }
  useEffect(() => {
    if (!previewId) return;
    let closed = false;
    let timer: ReturnType<typeof setTimeout>;
    const poll = () =>
      api<Task>("/tasks/" + previewId)
        .then((task) => {
          if (closed) return;
          if (task.status === "succeeded") {
            app.play({
              url: task.result.audio_url,
              title: `${name.original_term} · ${task.result.candidate}`,
            });
            setPreviewId("");
          } else if (
            ["failed", "cancelled", "interrupted"].includes(task.status)
          ) {
            setError(
              task.error ||
                "Bản nghe thử chưa hoàn tất. Có thể tiếp tục trong Lịch sử.",
            );
            setPreviewId("");
          } else timer = setTimeout(poll, 1000);
        })
        .catch((e) => {
          if (!closed) {
            setError(msg(e));
            setPreviewId("");
          }
        });
    poll();
    return () => {
      closed = true;
      clearTimeout(timer);
    };
  }, [previewId]);
  async function preview(candidate: string) {
    setBusy(true);
    setError("");
    try {
      const record = await save();
      const reply = await api(
        `/pronunciation/entries/${record.id}/preview`,
        "POST",
        { candidate, context, voice_id: voice, request_key: uid() },
      );
      setPreviewId(reply.task_id);
      app.reload();
    } catch (e) {
      setError(msg(e));
    } finally {
      setBusy(false);
    }
  }
  async function approve(reading: string) {
    setBusy(true);
    setError("");
    try {
      const record = await save();
      const approved = await api<Entry>(
        `/pronunciation/entries/${record.id}/approve`,
        "POST",
        { reading, version: record.version },
      );
      setEntry(approved);
      onSaved();
    } catch (e) {
      setError(msg(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <article className={s.card}>
      <div className={s.row}>
        <h3>{name.original_term}</h3>
        <span>
          {entry?.review_status === "APPROVED"
            ? `Đã chọn: ${entry.approved_pronunciation}`
            : "Chưa nghe duyệt"}
        </span>
      </div>
      <p>
        Ứng viên local/manual là giả thuyết. Chỉ chọn duyệt sau khi anh nghe
        hoặc xác minh.
      </p>
      <div className={s.two}>
        <label>
          Ngôn ngữ
          <select
            aria-label={`Ngôn ngữ ${name.original_term}`}
            value={language}
            onChange={(e) => {
              setLanguage(e.target.value);
              setDirty(true);
            }}
          >
            <option value="und">Chưa xác định</option>
            <option value="ja">Nhật · cần xác minh</option>
            <option value="en">Anh</option>
            <option value="vi">Việt</option>
            <option value="zh">Trung</option>
            <option value="ko">Hàn</option>
            <option value="fr">Pháp</option>
            <option value="de">Đức</option>
            <option value="ru">Nga</option>
            {!["und", "ja", "en", "vi", "zh", "ko", "fr", "de", "ru"].includes(
              language,
            ) && <option value={language}>{language} · cần xác minh</option>}
          </select>
        </label>
        <label>
          Native reading nếu đã biết
          <input
            aria-label={`Native reading ${name.original_term}`}
            value={native}
            onChange={(e) => {
              setNative(e.target.value);
              setDirty(true);
            }}
          />
        </label>
      </div>
      <label>
        Cách nhập TTS · mỗi dòng một ứng viên, tối đa 5
        <textarea
          aria-label={`Ứng viên ${name.original_term}`}
          value={options}
          onChange={(e) => {
            setOptions(e.target.value);
            setDirty(true);
          }}
          rows={3}
        />
      </label>
      <label>
        Câu hoàn chỉnh để nghe thử
        <textarea
          aria-label={`Câu thử cho ${name.original_term}`}
          value={context}
          onChange={(e) => setContext(e.target.value)}
          rows={3}
          maxLength={600}
        />
      </label>
      <div className={s.options}>
        {readings.map((reading) => (
          <div className={s.option} key={reading}>
            <strong>{reading}</strong>
            <button
              disabled={busy || !!previewId}
              onClick={() => preview(reading)}
            >
              <Play size={15} />
              Nghe trong câu
            </button>
            <button
              disabled={busy || !!previewId}
              onClick={() => approve(reading)}
            >
              <Check size={15} />
              Duyệt cách đọc này
            </button>
          </div>
        ))}
      </div>
      <div className={s.row}>
        <button
          disabled={busy || !dirty}
          onClick={() => {
            setBusy(true);
            save()
              .catch((e) => setError(msg(e)))
              .finally(() => setBusy(false));
          }}
        >
          Lưu ứng viên chưa duyệt
        </button>
        {previewId && <span role="status">Đang tạo câu nghe thử…</span>}
      </div>
      <Problem text={error} />
    </article>
  );
}

export function PronunciationLabPage({ app }: { app: Studio }) {
  const [query] = useSearchParams();
  const nav = useNavigate();
  const [text, setText] = useState(
    "Touya nhìn Masachika rồi gọi Yusho. Nonoa và Alisa chờ Chisaki, Yuki, Kuze và Elena-senpai ở thư viện.",
  );
  const [voice, setVoice] = useState("turbo-ngoc-huyen"),
    [project, setProject] = useState(query.get("project") || ""),
    [scope, setScope] = useState(query.get("project") ? "project" : "global"),
    [series, setSeries] = useState("");
  const [mode, setMode] = useState("local"),
    [manual, setManual] = useState(""),
    [analysis, setAnalysis] = useState<any>(null),
    [selected, setSelected] = useState<number[]>([]),
    [diff, setDiff] = useState<any>(null),
    [reapply, setReapply] = useState<any>(null);
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [info, setInfo] = useState("");
  const entries = useRows("/pronunciation/entries"),
    projects = useRows("/projects");
  const [providerConfig, setProviderConfig] = useState<any>(null);
  useEffect(() => {
    api("/quality/config")
      .then(setProviderConfig)
      .catch(() => {});
  }, []);
  useEffect(() => {
    if (app.voices.length && !app.voices.some((v) => v.id === voice)) {
      const first = app.voices.find(
        (v) => v.engine_status === "READY" && v.model_status === "READY",
      );
      if (first) setVoice(first.id);
    }
  }, [app.voices]);
  useEffect(() => {
    if (!project) return;
    api("/projects/" + project)
      .then((p) => {
        setText(p.segments.map((x: any) => x.original).join(""));
        setVoice(p.voice_id);
        setSeries(p.channel || "");
        setScope("project");
        setAnalysis(null);
        setReapply(null);
      })
      .catch((e) => setError(msg(e)));
  }, [project]);
  async function analyze() {
    setBusy(true);
    setError("");
    try {
      const result = await api("/intelligence/analyze", "POST", {
        text,
        mode,
        voice_id: voice,
        project_id: project || undefined,
        series,
        response: mode === "manual" ? JSON.parse(manual) : undefined,
      });
      setAnalysis(result);
      setSelected([]);
      setDiff(null);
      setInfo(
        result.cache_hit
          ? "Đã dùng kết quả local được lưu."
          : "Đã tạo gợi ý chưa duyệt.",
      );
    } catch (e) {
      setError(msg(e));
    } finally {
      setBusy(false);
    }
  }
  async function openDraft() {
    if (!diff) return;
    try {
      const draft = {
        id: uid(),
        revision: 0,
        data: {
          name: "Bản nháp từ diff đã chọn",
          text: diff.updated,
          voice_id: voice,
          pause: 0.35,
          channel: series,
        },
      };
      await localSave(draft);
      await api("/drafts/" + draft.id, "PUT", {
        revision: 0,
        data: draft.data,
      });
      nav("/create?draft=" + draft.id);
    } catch (e) {
      setError(msg(e));
    }
  }
  return (
    <div className={s.page}>
      <header>
        <span className={s.eyebrow}>TÊN RIÊNG VÀ CÁCH ĐỌC</span>
        <h1>Pronunciation Lab</h1>
        <p>
          Phát hiện tên, nghe nhiều ứng viên trong câu và lưu lựa chọn của anh.
        </p>
      </header>
      <Problem text={error} />
      <section className={s.card}>
        <div className={s.row}>
          <h2>Nội dung cần kiểm tra</h2>
          <Link to="/pronunciation">Từ điển hiện có</Link>
        </div>
        <div className={s.two}>
          <label>
            Dự án
            <select
              aria-label="Dự án pronunciation lab"
              value={project}
              onChange={(e) => {
                setProject(e.target.value);
                setReapply(null);
              }}
            >
              <option value="">Văn bản thử riêng</option>
              {projects.rows
                .filter((p) => !p.archived)
                .map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
            </select>
          </label>
          <label>
            Giọng nghe thử
            <select
              aria-label="Giọng pronunciation lab"
              value={voice}
              onChange={(e) => setVoice(e.target.value)}
            >
              {app.voices.map((v) => (
                <option
                  key={v.id}
                  value={v.id}
                  disabled={
                    v.engine_status !== "READY" || v.model_status !== "READY"
                  }
                >
                  {v.name} · {v.engine}
                </option>
              ))}
            </select>
          </label>
        </div>
        <label>
          Văn bản gốc
          <textarea
            aria-label="Kịch bản pronunciation lab"
            value={text}
            onChange={(e) => {
              setText(e.target.value);
              setDiff(null);
            }}
            rows={6}
            maxLength={20000}
          />
        </label>
        <div className={s.two}>
          <label>
            Phạm vi cách đọc
            <select
              aria-label="Phạm vi pronunciation lab"
              value={scope}
              onChange={(e) => setScope(e.target.value)}
            >
              <option value="global">
                Toàn ứng dụng · đúng giọng đang chọn
              </option>
              <option value="project" disabled={!project}>
                Dự án đang chọn
              </option>
              <option value="series">Một series / kênh</option>
            </select>
          </label>
          {scope === "series" && (
            <label>
              Tên series / kênh
              <input
                aria-label="Series pronunciation lab"
                value={series}
                onChange={(e) => setSeries(e.target.value)}
              />
            </label>
          )}
        </div>
        <div className={s.row}>
          <label>
            Nguồn gợi ý
            <select
              aria-label="Nguồn text intelligence"
              value={mode}
              onChange={(e) => setMode(e.target.value)}
            >
              <option value="disabled">
                Tắt gợi ý · chỉ dùng từ điển đã duyệt
              </option>
              <option value="local">Gợi ý local</option>
              <option value="manual">Nhập JSON thủ công</option>
              <option
                value="gemini"
                disabled={
                  !providerConfig?.providers.find((p: any) => p.id === "gemini")
                    ?.available
                }
              >
                Gemini API · chỉ gọi khi yêu cầu
              </option>
              <option value="cli" disabled>
                CLI provider · chưa bật
              </option>
            </select>
          </label>
          <button
            className={s.primary}
            disabled={busy || !voice || !text.trim()}
            onClick={analyze}
          >
            <FlaskConical size={17} />
            Phát hiện tên / kiểm tra JSON
          </button>
        </div>
        {mode === "manual" && (
          <label>
            JSON theo schema v1 hoặc Builder v2
            <textarea
              aria-label="JSON pronunciation thủ công"
              value={manual}
              onChange={(e) => setManual(e.target.value)}
              rows={7}
            />
          </label>
        )}
        <p>
          Local và JSON xử lý trên máy. Gemini dùng backend; kịch bản thực tế
          cần được cho phép riêng. CLI chưa bật.
        </p>
        {mode === "gemini" && (
          <div>
            <p>
              Câu thử bên dưới do ứng dụng viết, không chứa kịch bản thực tế.
            </p>
            <button
              onClick={() => {
                setProject("");
                setScope("global");
                setText(providerConfig?.smoke_text || "");
                setAnalysis(null);
              }}
            >
              Dùng câu smoke Gemini
            </button>
          </div>
        )}
        {error && mode === "gemini" && (
          <button
            onClick={() => {
              setMode("local");
              setError("");
            }}
          >
            Tiếp tục bằng Local
          </button>
        )}
        {info && <p role="status">{info}</p>}
      </section>
      {analysis && (
        <>
          <section className={s.card}>
            <div className={s.row}>
              <h2>{analysis.names.length} tên cần kiểm tra</h2>
              <button
                onClick={() =>
                  downloadJSON(
                    {
                      schema_version: 1,
                      offset_unit: "unicode-codepoints",
                      names: analysis.names,
                      suggestions: analysis.suggestions,
                    },
                    "pronunciation-candidates.json",
                  )
                }
              >
                <Download size={16} />
                Tải JSON mẫu
              </button>
              {analysis.builder_json && (
                <button
                  onClick={() =>
                    downloadJSON(
                      analysis.builder_json,
                      "pronunciation-builder-v2.json",
                    )
                  }
                >
                  Tải JSON Builder v2
                </button>
              )}
            </div>
            <p>
              Các biến thể phiên âm chưa được xác minh. Mỗi lựa chọn lưu riêng
              theo engine/model/giọng và scope.
            </p>
          </section>
          {analysis.usage && (
            <section className={s.card}>
              <h2>Gemini diagnostics</h2>
              <p>
                {analysis.usage.cache_hit ? "Cache hit" : "Live"} · requests{" "}
                {analysis.usage.inference_requests} · tokens{" "}
                {analysis.usage.total_tokens} ·{" "}
                {analysis.usage.latency_seconds.toFixed(2)} s · schema{" "}
                {analysis.usage.schema_valid ? "Valid" : "Invalid"}
              </p>
              <p>
                Ngôn ngữ/native reading và cách đọc do model đề xuất, chưa được
                Owner xác minh.
              </p>
            </section>
          )}
          {analysis.utterances?.length > 0 && (
            <section className={s.card}>
              <h2>Lời thoại, suy nghĩ và lời dẫn · đề xuất</h2>
              {speechAnnotations(text, analysis.utterances).map(
                (u: any, i: number) => (
                  <p key={i}>
                    <strong>
                      {u.kind === "dialogue"
                        ? "Lời thoại"
                        : u.kind === "thought"
                          ? "Suy nghĩ"
                          : "Lời dẫn"}
                    </strong>
                    : {u.quote}{" "}
                    {u.localFallback && (
                      <small>
                        {" "}
                        · Chưa được model gắn nhãn; tạm xếp lời dẫn để anh kiểm
                        tra.
                      </small>
                    )}
                  </p>
                ),
              )}
            </section>
          )}
          {analysis.normalizations?.length > 0 && (
            <p>
              Chuẩn hóa số, viết tắt và ký hiệu được hiển thị cùng các ứng viên
              dưới đây. Chỉ áp dụng sau khi anh duyệt; nguyên văn chưa đổi.
            </p>
          )}
          {[
            ...analysis.names,
            ...(analysis.normalizations || []).map((r: any) => ({
              original_term: r.source,
              language: "vi",
              native_reading: null,
              candidates: [{ input: r.spoken, provenance: r.provenance }],
              provenance: r.provenance,
            })),
          ].map((name: Name) => (
            <NameCard
              key={`${name.original_term}:${scope}:${project}:${series}:${voice}`}
              name={name}
              existing={entries.rows.find(
                (e: Entry) =>
                  e.original_term === name.original_term &&
                  e.scope === scope &&
                  e.scope_id ===
                    (scope === "global"
                      ? ""
                      : scope === "project"
                        ? project
                        : series) &&
                  e.compatibility.voice_id === voice,
              )}
              voice={voice}
              scope={scope}
              scopeId={scope === "project" ? project : series}
              text={text}
              onSaved={() => entries.load().catch(app.error)}
              app={app}
            />
          ))}
          {analysis.suggestions.length > 0 && (
            <section className={s.card}>
              <h2>Diff dấu câu và ranh giới</h2>
              <p>
                Chọn từng thay đổi. Bản đã chọn chỉ mở thành bản nháp mới khi
                anh yêu cầu.
              </p>
              {analysis.suggestions.map((change: any, i: number) => (
                <label className={s.suggestion} key={i}>
                  <input
                    type="checkbox"
                    checked={selected.includes(i)}
                    onChange={(e) =>
                      setSelected((old) =>
                        e.target.checked
                          ? [...old, i]
                          : old.filter((n) => n !== i),
                      )
                    }
                  />
                  <span>
                    {change.kind === "boundary"
                      ? "Gợi ý xuống dòng"
                      : `${JSON.stringify(change.before)} → ${JSON.stringify(change.after)}`}
                  </span>
                </label>
              ))}
              <button
                disabled={!selected.length}
                onClick={() =>
                  api("/intelligence/apply", "POST", {
                    text,
                    cache_key: analysis.cache_key,
                    approved_indices: selected,
                  })
                    .then(setDiff)
                    .catch((e) => setError(msg(e)))
                }
              >
                Xem bản đã chọn
              </button>
              {diff && (
                <>
                  <pre className={s.diff}>{diff.updated}</pre>
                  <button onClick={openDraft}>Mở thành bản nháp mới</button>
                </>
              )}
            </section>
          )}
        </>
      )}
      <section className={s.card}>
        <h2>Cách đọc đã lưu</h2>
        {entries.rows.length ? (
          <ul>
            {entries.rows.map((e) => (
              <li key={e.id}>
                <strong>{e.original_term}</strong> ·{" "}
                {e.approved_pronunciation || "Chưa chọn cách đọc"} ·{" "}
                {e.scope === "project"
                  ? projects.rows.find((p) => p.id === e.scope_id)?.name ||
                    "Dự án"
                  : e.scope === "series"
                    ? e.scope_id
                    : "Toàn ứng dụng"}{" "}
                · phiên bản {e.version}
              </li>
            ))}
          </ul>
        ) : (
          <p>Chưa có mục từ nâng cao. Từ điển hiện có vẫn được giữ.</p>
        )}
      </section>
      {project && (
        <section className={s.card}>
          <h2>Áp dụng lại cho dự án</h2>
          <p>
            Xem thay đổi ở nội dung đọc trước. Chỉ đoạn bị ảnh hưởng cần tạo
            lại; audio và phiên bản trước được giữ.
          </p>
          <button
            onClick={() =>
              api("/pronunciation/reapply-preview", "POST", {
                project_id: project,
              })
                .then(setReapply)
                .catch((e) => setError(msg(e)))
            }
          >
            Xem diff áp dụng từ điển
          </button>
          {reapply && (
            <>
              <p>
                {reapply.changes.length} đoạn thay đổi · {reapply.unchanged}{" "}
                đoạn giữ nguyên
              </p>
              {reapply.changes.map((change: any) => (
                <div className={s.diff} key={change.segment_id}>
                  <strong>Đoạn {change.position + 1}</strong>
                  <p>Trước: {change.before}</p>
                  <p>Sau: {change.after}</p>
                </div>
              ))}
              <button
                disabled={!reapply.changes.length}
                onClick={() =>
                  api("/pronunciation/reapply", "POST", {
                    project_id: project,
                    token: reapply.token,
                  })
                    .then((result) => {
                      setInfo(`Đã áp dụng cho ${result.affected.length} đoạn.`);
                      setReapply(null);
                    })
                    .catch((e) => setError(msg(e)))
                }
              >
                Áp dụng diff đã kiểm tra
              </button>
            </>
          )}
          <Link to={"/projects/" + project}>Mở trình biên tập</Link>
        </section>
      )}
    </div>
  );
}
