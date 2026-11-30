import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, uid } from "./api";
import s from "./quality.module.css";

const narration = [
  "Narrator",
  "Dialogue",
  "Internal monologue",
  "Description",
  "Transition",
];
const intents = [
  "neutral",
  "gentle",
  "affectionate",
  "amused",
  "sad",
  "tense",
  "reflective",
];
const controlLabels: Record<string, string> = {
  context_segmentation: "Chia theo ngữ cảnh/lượt thoại",
  punctuation_normalization: "Chuẩn hóa dấu câu",
  additive_pause: "Bổ sung khoảng nghỉ",
  fixed_preset_reference: "Reference preset cố định",
  fixed_voice_identity: "Giữ nguyên giọng đã chọn",
  speaking_rate: "Tốc độ đọc",
  bounded_sampling: "Sampling giới hạn",
  emotion: "Cảm xúc",
  emotional_intensity: "Cường độ cảm xúc",
  emphasis: "Nhấn giọng",
  speaker_switch: "Đổi người nói",
  custom_reference_style: "Reference phong cách mới",
  phoneme_override: "Ghi đè phoneme",
  non_verbal_tags: "Thẻ âm thanh phi ngôn ngữ",
  pitch: "Cao độ",
  time_stretch: "Time stretch",
};

export function DirectorPanel({
  text,
  voice,
  sample,
  app,
}: {
  text: string;
  voice: string;
  sample: string;
  app: {
    play: (v: { url: string; title: string }) => void;
    reload: () => void;
  };
}) {
  const [plan, setPlan] = useState<any>(null),
    [directions, setDirections] = useState<any>(null);
  const [mode, setMode] = useState("local"),
    [manual, setManual] = useState("");
  const [projects, setProjects] = useState<any[]>([]),
    [pid, setPid] = useState("");
  const [project, setProject] = useState<any>(null),
    [index, setIndex] = useState(0);
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [notice, setNotice] = useState("");
  const [comment, setComment] = useState(""),
    [issue, setIssue] = useState("stress"),
    [at, setAt] = useState("0");
  const [feedback, setFeedback] = useState<any[]>([]),
    [watch, setWatch] = useState("");
  useEffect(() => {
    api<any[]>("/projects")
      .then(setProjects)
      .catch(() => {});
  }, []);
  const loadProject = () =>
    pid
      ? api("/projects/" + pid).then(setProject)
      : Promise.resolve(setProject(null));
  useEffect(() => {
    setPlan(null);
    setDirections(null);
    setNotice("");
    loadProject().catch((e) => setError(String(e)));
  }, [pid]);
  useEffect(() => {
    if (!watch) return;
    let stopped = false,
      timer: ReturnType<typeof setTimeout>;
    const poll = () =>
      api("/tasks/" + watch)
        .then((t) => {
          if (stopped) return;
          if (["queued", "running", "stop_requested"].includes(t.status))
            timer = setTimeout(poll, 1500);
          else {
            setWatch("");
            setNotice(
              t.status === "succeeded"
                ? "Đã tạo phiên bản segment mới."
                : t.error || "Tác vụ đã dừng.",
            );
            loadProject().catch((e) => setError(String(e)));
            app.reload();
          }
        })
        .catch((e) => {
          if (!stopped) {
            setError(String(e));
            setWatch("");
          }
        });
    poll();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [watch]);
  async function perform(fn: () => Promise<void>) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  function accept(p: any) {
    setPlan(p);
    setDirections(p.directions);
    setIndex(0);
  }
  const source = plan?.segments[index],
    d = directions?.segments[index];
  const audioSegment = project?.segments.find(
    (v: any) =>
      v.direction?.segment_id === source?.segment_id &&
      v.direction?.plan_id === plan?.id,
  );
  const update = (field: string, value: any) =>
    setDirections((old: any) => ({
      ...old,
      segments: old.segments.map((v: any, i: number) =>
        i === index ? { ...v, [field]: value } : v,
      ),
    }));
  const loadFeedback = (key: string) =>
    api<any[]>(`/quality/direction/${key}/feedback`).then(setFeedback);
  return (
    <section className={s.card}>
      <h2>Voice Director Lite</h2>
      <p>
        Phân tích cả ngữ cảnh trước và sau. Ý định cảm xúc chưa phải điều khiển
        giọng đã được xác minh. Kế hoạch hợp lệ được dùng lại; không tự gọi
        Gemini khi mở trang.
      </p>
      <div className={s.row}>
        <label>
          Nguồn kế hoạch
          <select
            aria-label="Project direction"
            value={pid}
            onChange={(e) => setPid(e.target.value)}
          >
            <option value="">Văn bản thử và giọng đã chọn phía trên</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Phân tích bằng
          <select
            aria-label="Provider direction"
            value={mode}
            onChange={(e) => setMode(e.target.value)}
          >
            <option value="local">Local rules</option>
            <option value="gemini">Gemini · cần quyền gửi dữ liệu</option>
            <option value="manual">Manual JSON</option>
          </select>
        </label>
      </div>
      {mode === "gemini" && (
        <p>
          Hiện chỉ câu smoke cố định đã được phép gửi. Văn bản khác hoặc hết hạn
          mức sẽ dùng Local, không đổi key/model hay chuyển sang trả phí.
        </p>
      )}
      {mode === "manual" && (
        <label>
          JSON direction
          <textarea
            aria-label="JSON direction"
            value={manual}
            rows={4}
            onChange={(e) => setManual(e.target.value)}
          />
        </label>
      )}
      <div className={s.row}>
        <button
          disabled={busy || !!watch}
          onClick={() =>
            perform(async () => {
              const supplied =
                mode === "manual" ? JSON.parse(manual) : undefined;
              const p = await api("/quality/direction", "POST", {
                text,
                voice_id: voice,
                project_id: pid || undefined,
                mode,
                response: supplied?.directions || supplied,
              });
              accept(p);
              await loadFeedback(p.id);
              setNotice(
                p.cache_hit
                  ? "Đã dùng lại kế hoạch đã lưu, không gọi model."
                  : "Đã lưu kế hoạch để xem xét.",
              );
            })
          }
        >
          {busy ? "Đang phân tích…" : "Phân tích kế hoạch đọc"}
        </button>
        {mode === "gemini" && !pid && (
          <button
            disabled={busy}
            onClick={() =>
              perform(async () => {
                const p = await api("/quality/direction", "POST", {
                  text: sample,
                  voice_id: voice,
                  mode,
                });
                accept(p);
                await loadFeedback(p.id);
              })
            }
          >
            Thử direction bằng câu smoke đã cho phép
          </button>
        )}
        {project?.direction_plan && (
          <button
            disabled={busy}
            onClick={() =>
              perform(async () => {
                const p = await api(
                  `/quality/direction/${project.direction_plan.id}`,
                );
                accept(p);
                await loadFeedback(p.id);
              })
            }
          >
            Mở kế hoạch đang áp dụng
          </button>
        )}
      </div>
      {error && (
        <p className={s.error} role="alert">
          {error}
        </p>
      )}
      {notice && <p role="status">{notice}</p>}
      {plan && (
        <>
          <p>
            {plan.provider} · revision {plan.revision} · {plan.segments.length}{" "}
            segment · {plan.provenance}
          </p>
          {plan.warning && (
            <p role="status">{plan.warning} · Kế hoạch hiện dùng Local.</p>
          )}
          <label>
            Segment
            <select
              aria-label="Segment direction"
              value={index}
              onChange={(e) => setIndex(Number(e.target.value))}
            >
              {plan.segments.map((v: any, i: number) => (
                <option value={i} key={v.segment_id}>
                  {i + 1}. {v.original.slice(0, 70)}
                </option>
              ))}
            </select>
          </label>
          {source && d && (
            <>
              <blockquote className={s.sourceText}>
                {source.original}
              </blockquote>
              <details>
                <summary>Ngữ cảnh và hash nguồn</summary>
                <p>Trước: {source.context_before || "Đầu văn bản"}</p>
                <p>Sau: {source.context_after || "Cuối văn bản"}</p>
                <code className={s.hash}>{source.original_text_hash}</code>
              </details>
              <div className={s.two}>
                <div>
                  <h3>Ý định đọc</h3>
                  <label>
                    Loại lời kể
                    <select
                      aria-label="Loại lời kể"
                      value={d.narration_type}
                      onChange={(e) => update("narration_type", e.target.value)}
                    >
                      {narration.map((v) => (
                        <option key={v}>{v}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Ngữ cảnh người nói
                    <input
                      value={d.speaker_context}
                      maxLength={200}
                      onChange={(e) =>
                        update("speaker_context", e.target.value)
                      }
                    />
                  </label>
                  <label>
                    Cảm xúc dự kiến
                    <select
                      aria-label="Cảm xúc dự kiến"
                      value={d.emotional_intent}
                      onChange={(e) =>
                        update("emotional_intent", e.target.value)
                      }
                    >
                      {intents.map((v) => (
                        <option key={v}>{v}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Cường độ (0–3)
                    <input
                      type="number"
                      min={0}
                      max={3}
                      value={d.emotional_intensity}
                      onChange={(e) =>
                        update("emotional_intensity", Number(e.target.value))
                      }
                    />
                  </label>
                  <label>
                    Nhịp dự kiến
                    <select
                      value={d.intended_pace}
                      onChange={(e) => update("intended_pace", e.target.value)}
                    >
                      {["slow", "natural", "brisk"].map((v) => (
                        <option key={v}>{v}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Khoảng nghỉ dự kiến
                    <select
                      value={d.pause_intent}
                      onChange={(e) => update("pause_intent", e.target.value)}
                    >
                      {["continuation", "clause", "sentence", "scene"].map(
                        (v) => (
                          <option key={v}>{v}</option>
                        ),
                      )}
                    </select>
                  </label>
                  <label>
                    Trích đoạn muốn nhấn (mỗi dòng một cụm gốc)
                    <textarea
                      rows={2}
                      value={d.emphasis_spans.join("\n")}
                      onChange={(e) =>
                        update(
                          "emphasis_spans",
                          e.target.value.split("\n").filter(Boolean),
                        )
                      }
                    />
                  </label>
                  <p>
                    Confidence {d.confidence}/100 · gợi ý cần nghe kiểm tra.
                  </p>
                </div>
                <div>
                  <h3>Engine thực hiện được</h3>
                  <p>
                    {source.supported_controls
                      .map((v: string) => controlLabels[v] || v)
                      .join(" · ")}
                  </p>
                  <h3>Chưa thực hiện được</h3>
                  <p>
                    {source.unsupported_controls
                      .map((v: string) => controlLabels[v] || v)
                      .join(" · ")}
                  </p>
                  <p>
                    Cảm xúc/nhấn giọng không được chèn vào spoken text. Cao độ
                    không bị thay đổi.
                  </p>
                  <details>
                    <summary>Effective direction đã lưu</summary>
                    <pre className={s.json}>
                      {JSON.stringify(source.effective, null, 2)}
                    </pre>
                  </details>
                  <p>
                    {source.pronunciation_references.length} mục phát âm đã có ·{" "}
                    <Link to="/pronunciation/lab">Pronunciation Lab</Link>
                  </p>
                </div>
              </div>
              <div className={s.row}>
                <button
                  disabled={busy || !!watch}
                  onClick={() =>
                    perform(async () => {
                      const p = await api(
                        `/quality/direction/${plan.id}`,
                        "PUT",
                        { revision: plan.revision, directions },
                      );
                      accept(p);
                      setNotice(
                        "Đã lưu sửa kế hoạch. Chọn Áp dụng để đổi điều khiển của project.",
                      );
                    })
                  }
                >
                  Lưu sửa kế hoạch
                </button>
                {pid && (
                  <button
                    disabled={busy || !!watch}
                    onClick={() =>
                      perform(async () => {
                        await api(
                          `/quality/direction/${plan.id}/apply`,
                          "POST",
                          { project_id: pid },
                        );
                        await loadProject();
                        setNotice(
                          "Đã áp dụng. Audio cũ được giữ; segment đổi điều khiển cần tạo phiên bản mới.",
                        );
                      })
                    }
                  >
                    Áp dụng kế hoạch đã lưu vào project
                  </button>
                )}
                <button
                  onClick={() => {
                    const a = document.createElement("a");
                    const url = URL.createObjectURL(
                      new Blob([JSON.stringify(plan, null, 2)], {
                        type: "application/json",
                      }),
                    );
                    a.href = url;
                    a.download = `direction-${plan.id.slice(0, 8)}.json`;
                    a.click();
                    setTimeout(() => URL.revokeObjectURL(url), 1000);
                  }}
                >
                  Tải plan JSON
                </button>
              </div>
              {pid && (
                <>
                  <h3>Nghe và ghi nhận lỗi segment</h3>
                  <div className={s.row}>
                    <button
                      disabled={!audioSegment?.audio_url}
                      onClick={() =>
                        app.play({
                          url: audioSegment.audio_url,
                          title: "Direction · segment hiện tại",
                        })
                      }
                    >
                      Nghe segment hiện tại
                    </button>
                    <button
                      disabled={
                        !audioSegment?.versions?.length ||
                        audioSegment.versions.length < 2
                      }
                      onClick={() =>
                        app.play({
                          url: audioSegment.versions[
                            audioSegment.versions.length - 2
                          ].audio_url,
                          title: "Direction · phiên bản trước",
                        })
                      }
                    >
                      Nghe phiên bản trước
                    </button>
                    <button
                      disabled={busy || !!watch || !audioSegment}
                      onClick={() =>
                        perform(async () => {
                          const t = await api(
                            `/projects/${pid}/render`,
                            "POST",
                            {
                              action: "regenerate",
                              segment_ids: [audioSegment.id],
                              assembly_policy: "director-pause-v1",
                              request_key: uid(),
                            },
                          );
                          setWatch(t.id);
                          app.reload();
                        })
                      }
                    >
                      {watch ? "Đang tạo segment…" : "Tạo lại segment này"}
                    </button>
                    <Link to={`/projects/${pid}`}>Mở trình biên tập</Link>
                  </div>
                  <label>
                    Loại lỗi nghe
                    <select
                      aria-label="Loại lỗi prosody"
                      value={issue}
                      onChange={(e) => setIssue(e.target.value)}
                    >
                      {[
                        ["stress", "Nhấn nhá"],
                        ["pace", "Nhịp đọc"],
                        ["pause", "Khoảng nghỉ"],
                        ["emotion", "Biểu cảm"],
                        ["pronunciation", "Phát âm"],
                        ["omission", "Bỏ từ"],
                        ["repetition", "Lặp từ"],
                        ["other", "Khác"],
                      ].map(([v, l]) => (
                        <option key={v} value={v}>
                          {l}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Mốc lỗi (giây)
                    <input
                      type="number"
                      min={0}
                      step="0.1"
                      value={at}
                      onChange={(e) => setAt(e.target.value)}
                    />
                  </label>
                  <label>
                    Nhận xét segment
                    <textarea
                      aria-label="Feedback prosody"
                      value={comment}
                      maxLength={2000}
                      rows={2}
                      onChange={(e) => setComment(e.target.value)}
                    />
                  </label>
                  <button
                    disabled={busy || !audioSegment?.audio_url || !!watch}
                    onClick={() =>
                      perform(async () => {
                        await api(
                          `/quality/direction/${plan.id}/feedback`,
                          "POST",
                          {
                            project_id: pid,
                            segment_id: audioSegment.id,
                            audio_sha256: audioSegment.current.sha256,
                            issues: [issue],
                            at_seconds: Number(at),
                            comment,
                          },
                        );
                        await loadFeedback(plan.id);
                        setNotice(
                          "Đã lưu feedback gắn với checksum audio và revision kế hoạch.",
                        );
                      })
                    }
                  >
                    Lưu feedback segment
                  </button>
                  <p>
                    {feedback.length} feedback đã lưu; không tự nghiệm thu
                    giọng.
                  </p>
                </>
              )}
            </>
          )}
        </>
      )}
    </section>
  );
}
