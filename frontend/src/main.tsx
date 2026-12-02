import React, {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  useCallback,
} from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  NavLink,
  Link,
  Route,
  Routes,
  useNavigate,
  useSearchParams,
  useParams,
  useLocation,
} from "react-router-dom";
import * as Dialog from "@radix-ui/react-dialog";
import {
  AudioLines,
  Plus,
  FolderOpen,
  Mic2,
  BookOpen,
  History,
  Settings,
  ChevronDown,
  ChevronRight,
  Play,
  Pause,
  Download,
  Heart,
  Search,
  X,
  FileUp,
  ArrowRight,
  Check,
  MoreHorizontal,
  RefreshCw,
  Square,
  Volume2,
  SlidersHorizontal,
  Headphones,
  FileText,
  Copy,
  Archive,
  AlertCircle,
  LoaderCircle,
  CheckCircle2,
  FlaskConical,
} from "lucide-react";
import {
  api,
  uid,
  active,
  statusName,
  duration,
  normalize,
  localRead,
  localSave,
  saveEdit,
  readEdit,
  chooseVoice,
  type Voice,
  type Task,
  type Project,
  type Segment,
  type ProjectSummary,
  type Draft,
  type DraftData,
} from "./api";
import css from "./style.module.css";
import { ProviderSettings } from "./providers";
import { ComputePanel } from "./compute";
import { CustomVoiceLibrary } from "./custom-voices";
import { AssemblyABButton, QualityPage, PronunciationLabPage } from "./quality";

type Player = { url: string; title: string };
type AppState = {
  voices: Voice[];
  tasks: Task[];
  reload: () => void;
  reloadVoices: () => void;
  play: (p: Player) => void;
  error: (e: unknown) => void;
};
const Context = createContext<AppState>(null!);
const useApp = () => useContext(Context);
const message = (e: unknown) => (e instanceof Error ? e.message : String(e));
function IconButton({
  label,
  children,
  onClick,
  disabled = false,
}: {
  label: string;
  children: React.ReactNode;
  onClick: () => void;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      className={css.iconButton}
      aria-label={label}
      title={label}
      onClick={onClick}
      disabled={disabled}
    >
      {children}
    </button>
  );
}
function Notice({ text }: { text: string }) {
  return (
    <div className={css.notice} role="alert">
      <AlertCircle size={18} />
      <span>{text}</span>
    </div>
  );
}
function Modal({
  open,
  onOpenChange,
  title,
  children,
}: {
  open: boolean;
  onOpenChange: (v: boolean) => void;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className={css.overlay} />
        <Dialog.Content className={css.modal}>
          <div className={css.modalHead}>
            <Dialog.Title>{title}</Dialog.Title>
            <Dialog.Close className={css.iconButton} aria-label="Đóng">
              <X size={20} />
            </Dialog.Close>
          </div>
          <Dialog.Description className={css.sr}>
            Chọn nội dung và đóng để trở lại bản thu.
          </Dialog.Description>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
function Empty({
  title,
  text,
  children,
}: {
  title: string;
  text: string;
  children?: React.ReactNode;
}) {
  return (
    <div className={css.empty}>
      <AudioLines size={35} />
      <h2>{title}</h2>
      <p>{text}</p>
      {children}
    </div>
  );
}
function useLoad<T>(path: string, initial: T) {
  const [value, set] = useState<T>(initial),
    [error, setError] = useState("");
  const reload = useCallback(() => {
    api<T>(path)
      .then((v) => {
        set(v);
        setError("");
      })
      .catch((e) => setError(message(e)));
  }, [path]);
  useEffect(reload, [reload]);
  return { value, set, error, reload };
}
function AudioPlayer({
  player,
  onError,
}: {
  player: Player | null;
  onError: (error: string) => void;
}) {
  const ref = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  useEffect(() => {
    if (player) {
      ref.current?.load();
      ref.current?.play().catch(() => {});
    }
  }, [player]);
  return (
    <footer className={css.player}>
      <div className={css.playerLabel}>
        <span className={css.playerIcon}>
          <Headphones size={20} />
        </span>
        <div>
          <strong>
            {player?.title || "Bản thu của bạn sẽ xuất hiện ở đây"}
          </strong>
          <small>
            {player
              ? "Nghe và kiểm tra trước khi sử dụng"
              : "Nhập nội dung và chọn một giọng để bắt đầu"}
          </small>
        </div>
      </div>
      <audio
        ref={ref}
        controls
        src={player?.url}
        preload="metadata"
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
        onError={() =>
          player &&
          onError(
            "Chưa mở được audio. Bản nghe mẫu có thể chưa có hoặc tệp đã thay đổi. Hãy tạo bản nghe thử hoặc kiểm tra lại bản thu.",
          )
        }
        aria-label="Trình nghe audio"
      />
      <span className={css.sr}>{playing ? "Đang phát" : "Đã tạm dừng"}</span>
      {player && (
        <a className={css.download} href={player.url} download>
          <Download size={17} />
          <span>Tải audio</span>
        </a>
      )}
    </footer>
  );
}

function App() {
  const location = useLocation();
  useEffect(() => {
    if (
      !location.pathname.startsWith("/voices") &&
      !/^\/projects\/[a-f0-9]{32}$/.test(location.pathname)
    )
      localStorage.removeItem("studio.project");
  }, [location.pathname]);
  const [voices, setVoices] = useState<Voice[]>([]),
    [tasks, setTasks] = useState<Task[]>([]),
    [player, setPlayer] = useState<Player | null>(null),
    [error, setError] = useState("");
  const taskRef = useRef(tasks);
  taskRef.current = tasks;
  const reloadVoices = useCallback(() => {
    api<Voice[]>("/voices")
      .then(setVoices)
      .catch((e) => setError(message(e)));
  }, []);
  const reload = useCallback(() => {
    api<Task[]>("/tasks")
      .then(setTasks)
      .catch((e) => setError(message(e)));
  }, []);
  useEffect(() => {
    reloadVoices();
    reload();
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    const poll = () => {
      if (stopped) return;
      reload();
      timer = setTimeout(poll, taskRef.current.some(active) ? 1000 : 8000);
    };
    timer = setTimeout(poll, 1500);
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [reloadVoices, reload]);
  const running = tasks.filter(active);
  const appState: AppState = {
    voices,
    tasks,
    reload,
    reloadVoices,
    play: setPlayer,
    error: (e) => setError(message(e)),
  };
  return (
    <Context.Provider
      value={{
        voices,
        tasks,
        reload,
        reloadVoices,
        play: setPlayer,
        error: (e) => setError(message(e)),
      }}
    >
      <div className={css.app}>
        <aside className={css.sidebar}>
          <Link
            to="/create"
            className={css.logo}
            aria-label="Voice Studio · Tạo giọng"
          >
            <span>
              <AudioLines size={23} />
            </span>
            <div>
              Voice Studio<small>Không gian giọng đọc</small>
            </div>
          </Link>
          <p className={css.navLabel}>KHÔNG GIAN CỦA BẠN</p>
          <nav>
            {[
              ["/create", Mic2, "Tạo giọng"],
              ["/projects", FolderOpen, "Dự án"],
              ["/voices", AudioLines, "Thư viện giọng"],
              ["/pronunciation", BookOpen, "Từ điển"],
              ["/quality", FlaskConical, "Nghe so sánh"],
              ["/history", History, "Lịch sử"],
            ].map(([url, Icon, label]) => {
              const I = Icon as typeof Mic2;
              return (
                <NavLink
                  key={String(url)}
                  to={String(url)}
                  aria-label={String(label)}
                  title={String(label)}
                  className={({ isActive }) =>
                    isActive ? css.navActive : css.navItem
                  }
                >
                  <I size={20} />
                  <span>{String(label)}</span>
                </NavLink>
              );
            })}
          </nav>
          <div className={css.sidebarBottom}>
            {running.length > 0 && (
              <Link className={css.queueBadge} to="/history">
                <LoaderCircle size={15} className={css.spin} />
                {running.length} tác vụ đang xử lý
              </Link>
            )}
            <NavLink
              to="/settings"
              className={css.navItem}
              aria-label="Cài đặt"
              title="Cài đặt"
            >
              <Settings size={19} />
              Cài đặt
            </NavLink>
            <div className={css.local}>
              <span />
              Chạy trên máy của bạn<small>Nội dung được giữ tại local</small>
            </div>
          </div>
        </aside>
        <main className={css.main}>
          {error && (
            <div className={css.globalError}>
              <Notice text={error} />
              <IconButton label="Đóng thông báo" onClick={() => setError("")}>
                <X size={16} />
              </IconButton>
            </div>
          )}
          <Routes>
            <Route path="/create" element={<CreatePage />} />
            <Route path="/projects" element={<ProjectsPage />} />
            <Route path="/projects/:id" element={<EditorPage />} />
            <Route path="/voices" element={<VoicesPage />} />
            <Route path="/voices/compare" element={<ComparePage />} />
            <Route path="/pronunciation" element={<DictionaryPage />} />
            <Route
              path="/pronunciation/lab"
              element={<PronunciationLabPage app={appState} />}
            />
            <Route path="/quality" element={<QualityPage app={appState} />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="*" element={<CreatePage />} />
          </Routes>
        </main>
        <AudioPlayer player={player} onError={setError} />
      </div>
    </Context.Provider>
  );
}

function VoiceCard({
  voice,
  onSelect,
  selected = false,
}: {
  voice: Voice;
  onSelect?: (v: Voice) => void;
  selected?: boolean;
}) {
  const app = useApp();
  return (
    <article className={`${css.voiceCard} ${selected ? css.selectedCard : ""}`}>
      <div className={css.voiceCardTop}>
        <span className={css.avatar}>{voice.name.slice(0, 1)}</span>
        <div>
          <h3>{voice.name}</h3>
          {voice.reference_version && (
            <small>
              Reference {voice.reference_version}
              {voice.default_reference ? " (default)" : ""}
            </small>
          )}
          <small>
            {voice.engine.replace("vieneu-", "VieNeu ")} ·{" "}
            {voice.language === "vi" ? "Tiếng Việt" : voice.language}
          </small>
        </div>
        <IconButton
          label={voice.favorite ? "Bỏ yêu thích" : "Yêu thích"}
          onClick={() => {
            api(`/voices/${voice.id}/favorite`, "PUT", {
              favorite: !voice.favorite,
            })
              .then(app.reloadVoices)
              .catch(app.error);
          }}
        >
          <Heart size={18} fill={voice.favorite ? "currentColor" : "none"} />
        </IconButton>
      </div>
      <div className={css.voiceMeta}>
        <span>
          {voice.gender === "female"
            ? "Nữ"
            : voice.gender === "male"
              ? "Nam"
              : "Chưa rõ giới tính"}
        </span>
        <span>
          {voice.rights === "unverified" ? "Thử nghiệm" : "Chưa nghe duyệt"}
        </span>
      </div>
      <div className={css.voiceActions}>
        <button
          className={css.secondary}
          onClick={() =>
            app.play({
              url: voice.preview_url,
              title: `Mẫu giọng · ${voice.name}`,
            })
          }
        >
          <Play size={15} />
          Nghe mẫu
        </button>
        {onSelect && (
          <button
            className={css.textButton}
            disabled={
              voice.engine_status !== "READY" || voice.model_status !== "READY"
            }
            onClick={() => onSelect(voice)}
          >
            {selected ? "Đã chọn" : "Dùng giọng này"}
            <ArrowRight size={15} />
          </button>
        )}
      </div>
    </article>
  );
}
function VoicePicker({
  open,
  onClose,
  onChoose,
  selected,
}: {
  open: boolean;
  onClose: () => void;
  onChoose: (v: Voice) => void;
  selected: string;
}) {
  const { voices } = useApp();
  const [query, setQuery] = useState(""),
    [engine, setEngine] = useState(""),
    [favorites, setFavorites] = useState(false);
  const filtered = voices.filter(
    (v) =>
      normalize(v.name).includes(normalize(query)) &&
      (!engine || v.engine === engine) &&
      (!favorites || v.favorite),
  );
  return (
    <Modal
      open={open}
      onOpenChange={(v) => !v && onClose()}
      title="Chọn giọng đọc"
    >
      <div className={css.filters}>
        <label className={css.search}>
          <Search size={17} />
          <input
            placeholder="Tìm giọng đọc…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        <select
          aria-label="Lọc engine"
          value={engine}
          onChange={(e) => setEngine(e.target.value)}
        >
          <option value="">Tất cả engine</option>
          {[...new Set(voices.map((v) => v.engine))].map((e) => (
            <option key={e}>{e}</option>
          ))}
        </select>
        <button
          className={favorites ? css.chipActive : css.chip}
          onClick={() => setFavorites(!favorites)}
        >
          <Heart size={15} />
          Yêu thích
        </button>
      </div>
      <div className={css.voiceGrid}>
        {filtered.map((v) => (
          <VoiceCard
            key={v.id}
            voice={v}
            selected={selected === v.id}
            onSelect={(voice) => {
              onChoose(voice);
              onClose();
            }}
          />
        ))}
      </div>
      {filtered.length === 0 && (
        <Empty
          title="Chưa tìm thấy giọng"
          text="Thử tên khác hoặc bỏ bộ lọc."
        />
      )}
    </Modal>
  );
}
function VoicePanel({
  voiceId,
  parameters,
  pause,
  onChange,
  disabled = false,
  profile,
  onProfile,
}: {
  voiceId: string;
  parameters?: Record<string, number>;
  pause: number;
  onChange: (
    voice: string,
    params: Record<string, number> | undefined,
    pause: number,
  ) => void;
  disabled?: boolean;
  profile?: string;
  onProfile?: (id: string, channel: string) => void;
}) {
  const app = useApp();
  const voice = app.voices.find((v) => v.id === voiceId);
  const [picker, setPicker] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const [narrow, setNarrow] = useState(
    () => window.matchMedia("(max-width: 1000px)").matches,
  );
  useEffect(() => {
    const media = window.matchMedia("(max-width: 1000px)");
    const change = () => setNarrow(media.matches);
    media.addEventListener("change", change);
    return () => media.removeEventListener("change", change);
  }, []);
  const profiles = useLoad<any[]>("/profiles", []);
  const content = (
    <>
      <div className={css.panelTitle}>
        <SlidersHorizontal size={18} />
        <h2>Giọng & cách đọc</h2>
      </div>
      <label className={css.fieldLabel}>GIỌNG ĐANG CHỌN</label>
      <button
        className={css.voiceSelect}
        aria-label="Chọn giọng đọc"
        onClick={() => setPicker(true)}
        disabled={disabled}
      >
        <span className={css.avatar}>{voice?.name[0] || "?"}</span>
        <span>
          <strong>{voice?.name || "Chọn giọng đọc"}</strong>
          <small>{voice?.engine || "Chưa chọn"}</small>
        </span>
        <ChevronDown size={17} />
      </button>
      <button
        className={css.sampleButton}
        disabled={!voice}
        onClick={() =>
          voice &&
          app.play({
            url: voice.preview_url,
            title: `Mẫu giọng · ${voice.name}`,
          })
        }
      >
        <Play size={16} />
        Nghe mẫu giọng
      </button>
      <div className={css.divider} />
      {voice?.capabilities.speed_control && (
        <label className={css.rangeLabel}>
          <span>
            Tốc độ đọc<strong>{parameters?.speed ?? 1}×</strong>
          </span>
          <input
            type="range"
            min="0.75"
            max="1.25"
            step="0.05"
            value={parameters?.speed ?? 1}
            disabled={disabled}
            onChange={(e) =>
              onChange(
                voiceId,
                { ...parameters, speed: Number(e.target.value) },
                pause,
              )
            }
          />
          <small>
            Chậm hơn<span>Nhanh hơn</span>
          </small>
        </label>
      )}
      <label className={css.rangeLabel}>
        <span>
          Nghỉ giữa các đoạn<strong>{pause.toFixed(2)} s</strong>
        </span>
        <input
          type="range"
          min="0"
          max="5"
          step="0.05"
          value={pause}
          disabled={disabled}
          onChange={(e) =>
            onChange(voiceId, parameters, Number(e.target.value))
          }
        />
      </label>
      {onProfile && (
        <label className={css.fieldLabel}>
          CẤU HÌNH KÊNH
          <select
            aria-label="Cấu hình kênh"
            value={profile || ""}
            disabled={disabled}
            onChange={(e) => {
              const p = profiles.value.find((p) => p.id === e.target.value);
              if (p)
                onChange(
                  p.configuration.voice.id,
                  p.configuration.parameters,
                  p.pause,
                );
              onProfile(e.target.value, p?.name || "");
            }}
          >
            <option value="">Thiết lập của tôi</option>
            {profiles.value.map((p) => (
              <option value={p.id} key={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </label>
      )}
      <details className={css.details}>
        <summary>
          Thông tin giọng
          <ChevronDown size={14} />
        </summary>
        <p>
          {voice?.rights === "unverified"
            ? "Giọng dùng thử nghiệm. Quyền dùng giọng cho video thương mại chưa được xác minh."
            : "Giọng preset từ upstream. Bạn cần nghe và đánh giá trước khi sử dụng."}
        </p>
        <p>
          {voice?.engine === "vieneu-turbo"
            ? "Engine này không hỗ trợ chỉnh tốc độ hoặc seed."
            : "Các thiết lập hiển thị là những thiết lập được engine hỗ trợ."}
        </p>
        <small>Chất lượng giọng chưa được Owner duyệt.</small>
      </details>
      <div className={css.tip}>
        <Headphones size={18} />
        <p>
          Nghe mẫu trước khi chọn. Bạn có thể thay giọng cho bản nháp bất kỳ lúc
          nào.
        </p>
      </div>
    </>
  );
  return (
    <>
      <aside className={`${css.voicePanel} ${narrow ? css.compactVoice : ""}`}>
        {narrow ? (
          <button
            className={css.voiceSelect}
            onClick={() => setDrawer(true)}
            aria-label="Mở giọng và cách đọc"
          >
            <Mic2 size={20} />
            <span>
              <strong>{voice?.name || "Chọn giọng đọc"}</strong>
              <small>Giọng & cách đọc</small>
            </span>
            <SlidersHorizontal size={18} />
          </button>
        ) : (
          content
        )}
      </aside>
      {narrow && (
        <Modal open={drawer} onOpenChange={setDrawer} title="Giọng & cách đọc">
          {content}
        </Modal>
      )}
      <VoicePicker
        open={picker}
        onClose={() => setPicker(false)}
        selected={voiceId}
        onChoose={(v) => onChange(v.id, undefined, pause)}
      />
    </>
  );
}

function TaskProgress({
  task,
  project,
}: {
  task: Task;
  project?: Project | null;
}) {
  const app = useApp();
  const done = project?.completed || 0,
    total = project?.total || 0;
  return (
    <div className={css.progressCard}>
      <div>
        <span className={css.status}>
          <span className={active(task) ? css.pulse : ""} />
          {task.stage === "assembly"
            ? "Đang ghép bản thu"
            : statusName(task.status)}
        </span>
        {total > 0 && (
          <small>
            {done}/{total} đoạn
          </small>
        )}
      </div>
      <div className={css.progressTrack}>
        <span
          style={{
            width: `${total ? Math.round((done / total) * 100) : active(task) ? 8 : 0}%`,
          }}
        />
      </div>
      {task.error && <Notice text={task.error} />}
      <div className={css.progressActions}>
        {active(task) && (
          <button
            className={css.textButton}
            disabled={task.status === "stop_requested"}
            onClick={() =>
              api(`/tasks/${task.id}/stop`, "POST", {})
                .then(app.reload)
                .catch(app.error)
            }
          >
            <Square size={13} />
            {task.status === "stop_requested"
              ? "Sẽ dừng sau đoạn đang đọc"
              : "Dừng sau đoạn đang đọc"}
          </button>
        )}
        {["failed", "interrupted", "cancelled"].includes(task.status) && (
          <button
            className={css.secondary}
            onClick={() =>
              api(`/tasks/${task.id}/resume`, "POST", { request_key: uid() })
                .then(app.reload)
                .catch(app.error)
            }
          >
            <RefreshCw size={15} />
            Tiếp tục
          </button>
        )}
        {task.project_id && (
          <Link to={`/projects/${task.project_id}`} className={css.textButton}>
            Mở trình biên tập
            <ArrowRight size={14} />
          </Link>
        )}
      </div>
    </div>
  );
}

function CreatePage() {
  const app = useApp();
  const [search, setSearch] = useSearchParams();
  const nav = useNavigate();
  const idRef = useRef(search.get("draft") || uid());
  const [draft, setDraft] = useState<Draft>({
    id: idRef.current,
    revision: 0,
    data: {
      name: "",
      text: "",
      voice_id: localStorage.getItem("studio.voice") || "nano-minh-quan",
      pause: 0.2,
      channel: "",
    },
  });
  const [ready, setReady] = useState(false),
    [saved, setSaved] = useState("Đang mở bản nháp…"),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [project, setProject] = useState<Project | null>(null),
    [previewTask, setPreviewTask] = useState("");
  const rev = useRef(0),
    dataRef = useRef(draft.data);
  dataRef.current = draft.data;
  const saving = useRef<Promise<Draft> | null>(null);
  const submitting = useRef(false);
  const renderRequest = useRef<{ signature: string; key: string } | null>(null);
  const [conflict, setConflict] = useState(false);
  useEffect(() => {
    let cancelled = false;
    setSearch({ draft: idRef.current }, { replace: true });
    localStorage.setItem("studio.draft", idRef.current);
    localStorage.removeItem("studio.project");
    (async () => {
      let local: Draft | undefined, server: Draft | undefined;
      try {
        local = await localRead(idRef.current);
        server = await api<Draft>("/drafts/" + idRef.current);
      } catch {}
      const chosen = local || server;
      if (cancelled) return;
      if (chosen) {
        const mismatch = !!(
          local &&
          server &&
          server.revision > local.revision &&
          JSON.stringify(local.data) !== JSON.stringify(server.data)
        );
        rev.current = mismatch
          ? local!.revision
          : (server?.revision ?? chosen.revision);
        setDraft({ ...chosen, revision: rev.current });
        if (mismatch) {
          setConflict(true);
          setError(
            "Bản nháp đã thay đổi ở tab khác. Phần đang soạn vẫn được giữ trên máy.",
          );
        }
      }
      setSaved("Bản nháp trên máy");
      setReady(true);
    })();
    return () => {
      cancelled = true;
    };
  }, []);
  const flush = useCallback(async (): Promise<Draft> => {
    if (saving.current) await saving.current;
    const current = {
      id: idRef.current,
      revision: rev.current,
      data: { ...dataRef.current },
    };
    await localSave(current);
    saving.current = api<Draft>("/drafts/" + current.id, "PUT", {
      data: current.data,
      revision: current.revision,
    });
    try {
      const server = await saving.current;
      rev.current = server.revision;
      await localSave({ ...server, data: { ...dataRef.current } });
      setDraft((d) => ({ ...d, revision: server.revision }));
      setSaved("Đã tự lưu");
      setConflict(false);
      return server;
    } catch (e) {
      setSaved("Đã giữ trên máy · chưa lưu được");
      setError(message(e));
      if (message(e).includes("tab khác")) setConflict(true);
      throw e;
    } finally {
      saving.current = null;
    }
  }, []);
  useEffect(() => {
    if (!ready || conflict) return;
    setSaved("Đang lưu…");
    localSave({ ...draft, revision: rev.current }).catch((e) =>
      setError(message(e)),
    );
    const timer = setTimeout(() => flush().catch(() => {}), 1000);
    return () => clearTimeout(timer);
  }, [draft.data, ready, flush, conflict]);
  const update = (patch: Partial<DraftData>) => {
    setError("");
    setDraft((d) => ({ ...d, data: { ...d.data, ...patch } }));
  };
  const task =
    app.tasks.find((t) => t.id === draft.data.last_task) ||
    app.tasks.find((t) => t.payload.draft_id === draft.id);
  const locked = busy || !!(task && active(task));
  const staleResult =
    !!project &&
    (project.original_script !== draft.data.text ||
      project.voice_id !== draft.data.voice_id ||
      project.pause !== draft.data.pause ||
      project.channel !== draft.data.channel ||
      Object.entries(draft.data.parameters || {}).some(
        ([key, value]) => project.configuration.parameters[key] !== value,
      ));
  useEffect(() => {
    if (!task?.project_id) return;
    api<Project>("/projects/" + task.project_id)
      .then(setProject)
      .catch(() => {});
  }, [task?.id, task?.status, app.tasks]);
  useEffect(() => {
    if (task?.status === "succeeded" && project?.exports.length) {
      const e = project.exports.at(-1)!;
      app.play({ url: e.audio_url, title: project.name });
    }
  }, [task?.status, project?.exports.length]);
  useEffect(() => {
    const t = app.tasks.find((t) => t.id === previewTask);
    if (t?.status === "succeeded") {
      const r = t.result?.results?.find((r: any) => r.job_id);
      if (r)
        app.play({
          url: "/api/v1/audio/" + r.job_id,
          title: "Nghe thử · " + draft.data.text.slice(0, 40),
        });
      setPreviewTask("");
    }
  }, [app.tasks, previewTask]);
  async function generate() {
    if (submitting.current || locked) return;
    if (conflict) {
      setError(
        "Hãy giữ phần đang soạn thành bản nháp mới trước khi tạo giọng.",
      );
      return;
    }
    if (!draft.data.text.trim()) {
      setError("Bạn chưa nhập kịch bản. Hãy dán nội dung vào ô bên dưới.");
      return;
    }
    if (!app.voices.some((v) => v.id === draft.data.voice_id)) {
      setError("Hãy chọn một giọng đọc đang có trong thư viện.");
      return;
    }
    submitting.current = true;
    setBusy(true);
    try {
      const saved = await flush();
      const signature = JSON.stringify(saved.data);
      if (renderRequest.current?.signature !== signature)
        renderRequest.current = { signature, key: uid() };
      const t = await api<Task>("/renders", "POST", {
        draft_id: saved.id,
        revision: saved.revision,
        request_key: renderRequest.current!.key,
      });
      renderRequest.current = null;
      update({ last_task: t.id });
      app.reload();
      localStorage.setItem("studio.voice", draft.data.voice_id);
    } catch (e) {
      setError(message(e));
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }
  async function importFile(file: File) {
    if (file.size > 4 * 1024 * 1024) {
      setError("Tệp tối đa 4 MiB.");
      return;
    }
    try {
      const buffer = await file.arrayBuffer();
      const text = new TextDecoder("utf-8", { fatal: true }).decode(buffer);
      update({
        text,
        name: draft.data.name || file.name.replace(/\.(txt|md)$/i, ""),
      });
      if (file.name.endsWith(".md"))
        setSaved(
          "Đã nhập nguyên văn Markdown · hãy kiểm tra ký hiệu trước khi tạo",
        );
    } catch {
      setError("Tệp chưa đúng UTF-8. Hãy lưu lại bằng UTF-8 rồi nhập lại.");
    }
  }
  async function preview() {
    if (!draft.data.text.trim()) return;
    let text = draft.data.text.slice(0, 280);
    if (draft.data.text.length > 280)
      text = text.slice(0, text.lastIndexOf(" "));
    try {
      const t = await api<Task>("/comparisons", "POST", {
        voice_ids: [draft.data.voice_id],
        text,
        request_key: uid(),
      });
      setPreviewTask(t.id);
      app.reload();
    } catch (e) {
      setError(message(e));
    }
  }
  return (
    <>
      <header className={css.pageHeader}>
        <div>
          <span className={css.eyebrow}>VĂN BẢN THÀNH GIỌNG NÓI</span>
          <h1>Tạo giọng đọc</h1>
          <p>Viết nội dung của bạn. Chọn một giọng. Để câu chuyện cất tiếng.</p>
        </div>
        <Link className={css.secondary} to="/projects">
          <FolderOpen size={17} />
          Dự án của tôi
        </Link>
      </header>
      <div className={css.editorLayout}>
        <section>
          <div className={css.editorCard}>
            <div className={css.editorTop}>
              <FileText size={18} />
              <input
                className={css.titleInput}
                aria-label="Tên bản thu"
                placeholder="Bản thu mới · tên sẽ được đặt tự động"
                value={draft.data.name}
                disabled={locked}
                onChange={(e) => update({ name: e.target.value })}
              />
              <span className={css.saveStatus}>
                {saved === "Đã tự lưu" ? <Check size={13} /> : null}
                {saved}
              </span>
            </div>
            <div className={css.editorToolbar}>
              <span className={css.chip}>
                <FileText size={13} />
                Kịch bản gốc
              </span>
              <label className={css.textButton}>
                <FileUp size={15} />
                Nhập tệp
                <input
                  type="file"
                  accept=".txt,.md"
                  hidden
                  disabled={locked}
                  onChange={(e) =>
                    e.target.files?.[0] && importFile(e.target.files[0])
                  }
                />
              </label>
            </div>
            <textarea
              className={css.script}
              aria-label="Kịch bản"
              placeholder={
                "Nhập hoặc dán kịch bản của bạn vào đây…\n\nMột câu chuyện, một lời giới thiệu, hay bất cứ điều gì bạn muốn kể."
              }
              value={draft.data.text}
              disabled={locked || !ready}
              onChange={(e) => update({ text: e.target.value })}
            />
            <div className={css.editorBottom}>
              <span>{draft.data.text.length.toLocaleString("vi")} ký tự</span>
              <span>
                <CheckCircle2 size={14} />
                Tự động chia đoạn khi cần
              </span>
            </div>
          </div>
          {error && <Notice text={error} />}{" "}
          {conflict && (
            <button
              className={css.secondary}
              onClick={async () => {
                const next = {
                  ...draft,
                  id: uid(),
                  revision: 0,
                  data: { ...draft.data, last_task: undefined },
                };
                await localSave(next);
                window.location.assign("/create?draft=" + next.id);
              }}
            >
              Giữ nội dung này thành bản nháp mới
            </button>
          )}
          <div className={css.generateRow}>
            <button
              className={css.secondary}
              disabled={
                locked || !ready || !!previewTask || !draft.data.text.trim()
              }
              onClick={preview}
            >
              <Play size={16} />
              {previewTask ? "Đang tạo bản nghe thử…" : "Nghe thử đoạn đầu"}
            </button>
            <button
              className={css.primary}
              onClick={generate}
              disabled={locked || !ready || app.voices.length === 0}
            >
              {locked ? (
                <LoaderCircle className={css.spin} size={19} />
              ) : (
                <AudioLines size={19} />
              )}
              Tạo giọng đọc
              <ArrowRight size={17} />
            </button>
          </div>
          {task && <TaskProgress task={task} project={project} />}{" "}
          {task?.status === "succeeded" && project?.exports.length ? (
            <div className={css.resultCard}>
              <span className={css.resultIcon}>
                <Check size={23} />
              </span>
              <div>
                <h3>
                  {staleResult
                    ? "Bản thu trước khi chỉnh sửa"
                    : "Bản thu đã sẵn sàng"}
                </h3>
                <p>
                  {staleResult
                    ? "Nội dung hoặc thiết lập đã đổi. Bấm Tạo giọng đọc để cập nhật."
                    : `${project.name} · ${duration(project.exports.at(-1)?.duration)}`}
                </p>
              </div>
              <button
                className={css.secondary}
                onClick={() =>
                  app.play({
                    url: project.exports.at(-1)!.audio_url,
                    title: project.name,
                  })
                }
              >
                <Play size={16} />
                Nghe toàn bài
              </button>
              <a
                className={css.primary}
                href={project.exports.at(-1)!.audio_url}
                download
              >
                <Download size={16} />
                Tải WAV
              </a>
            </div>
          ) : (
            !task && (
              <div className={css.hintRow}>
                <span>
                  <Mic2 size={15} />
                  {
                    app.voices.filter(
                      (v) =>
                        v.engine_status === "READY" &&
                        v.model_status === "READY",
                    ).length
                  }{" "}
                  giọng sẵn sàng
                </span>
                <span>
                  <FolderOpen size={15} />
                  Bản nháp được tự lưu
                </span>
                <span>
                  <Headphones size={15} />
                  Nghe trước khi sử dụng
                </span>
              </div>
            )
          )}
          <div className={css.projectCallout}>
            <div>
              <h3>Làm việc với kịch bản dài?</h3>
              <p>
                Nghe, chỉnh sửa và tạo lại từng đoạn trong trình biên tập dự án.
              </p>
            </div>
            <button
              className={css.textButton}
              onClick={async () => {
                try {
                  if (project) {
                    nav("/projects/" + project.id);
                    return;
                  }
                  const p = await api<Project>("/projects", "POST", draft.data);
                  nav("/projects/" + p.id);
                } catch (e) {
                  setError(message(e));
                }
              }}
            >
              Mở trình biên tập
              <ArrowRight size={16} />
            </button>
          </div>
        </section>
        <VoicePanel
          voiceId={draft.data.voice_id}
          parameters={draft.data.parameters}
          pause={draft.data.pause}
          disabled={locked || !ready}
          profile={draft.data.profile_id}
          onProfile={(id, channel) =>
            update({ profile_id: id || undefined, channel })
          }
          onChange={(voice_id, parameters, pause) =>
            update({ voice_id, parameters, pause, profile_id: undefined })
          }
        />
      </div>
    </>
  );
}

function ProjectsPage() {
  const app = useApp(),
    nav = useNavigate();
  const list = useLoad<ProjectSummary[]>("/projects", []);
  const drafts = useLoad<Draft[]>("/drafts", []);
  const [query, setQuery] = useState(""),
    [filter, setFilter] = useState("all");
  return (
    <>
      <header className={css.pageHeader}>
        <div>
          <span className={css.eyebrow}>KHÔNG GIAN LÀM VIỆC</span>
          <h1>Dự án của tôi</h1>
          <p>Mọi câu chuyện và bản thu, sẵn sàng để tiếp tục.</p>
        </div>
        <Link
          to={"/create?draft=" + uid()}
          reloadDocument
          className={css.primary}
        >
          <Plus size={18} />
          Bản thu mới
        </Link>
      </header>
      <div className={css.filters}>
        <label className={css.search}>
          <Search size={17} />
          <input
            placeholder="Tìm tên bản thu…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        {[
          ["all", "Tất cả"],
          ["pending", "Đang làm"],
          ["succeeded", "Hoàn tất"],
          ["archived", "Đã lưu trữ"],
        ].map(([v, l]) => (
          <button
            key={v}
            className={filter === v ? css.chipActive : css.chip}
            onClick={() => setFilter(v)}
          >
            {l}
          </button>
        ))}
      </div>
      {list.error && <Notice text={list.error} />}
      <div className={css.projectGrid}>
        {list.value
          .filter(
            (p) =>
              normalize(p.name).includes(normalize(query)) &&
              (filter === "archived"
                ? p.archived
                : !p.archived &&
                  (filter === "all" ||
                    (filter === "pending"
                      ? p.status !== "succeeded"
                      : p.status === "succeeded"))),
          )
          .map((p) => (
            <article className={css.projectCard} key={p.id}>
              <div className={css.projectCardIcon}>
                <AudioLines size={24} />
                <span className={css.badge}>
                  {p.archived ? "Đã lưu trữ" : statusName(p.status)}
                </span>
              </div>
              <Link to={"/projects/" + p.id}>
                <h3>{p.name}</h3>
              </Link>
              <p>
                {p.voice} · {p.engine}
              </p>
              <div className={css.projectCardInfo}>
                <span>
                  {p.completed}/{p.total} đoạn
                </span>
                <span>{duration(p.duration)}</span>
              </div>
              <div className={css.projectCardFooter}>
                <small>
                  {new Date(p.updated * 1000).toLocaleDateString("vi-VN")}
                </small>
                <IconButton
                  label="Nhân bản thành bản nháp"
                  onClick={() =>
                    api<Project>(`/projects/${p.id}/duplicate`, "POST", {})
                      .then((n) => nav("/projects/" + n.id))
                      .catch(app.error)
                  }
                >
                  <Copy size={16} />
                </IconButton>
                <IconButton
                  label={p.archived ? "Bỏ lưu trữ" : "Lưu trữ dự án"}
                  onClick={() =>
                    api(`/projects/${p.id}`, "PATCH", { archived: !p.archived })
                      .then(list.reload)
                      .catch(app.error)
                  }
                >
                  <Archive size={16} />
                </IconButton>
                <Link className={css.textButton} to={"/projects/" + p.id}>
                  Mở
                  <ArrowRight size={14} />
                </Link>
              </div>
            </article>
          ))}
      </div>
      {list.value.length === 0 && (
        <Empty
          title="Bắt đầu câu chuyện đầu tiên"
          text="Tạo bản thu hoặc nhập kịch bản để bắt đầu."
        />
      )}
      {drafts.value.some((d) => d.data.text) && (
        <section className={css.section}>
          <h2>Bản nháp gần đây</h2>
          <div className={css.listCard}>
            {drafts.value
              .filter((d) => d.data.text)
              .slice(0, 8)
              .map((d) => (
                <Link
                  key={d.id}
                  className={css.listRow}
                  to={"/create?draft=" + d.id}
                  reloadDocument
                >
                  <FileText size={18} />
                  <span>{d.data.name || d.data.text.slice(0, 70)}</span>
                  <small>Tiếp tục soạn</small>
                  <ChevronRight size={16} />
                </Link>
              ))}
          </div>
        </section>
      )}
    </>
  );
}

function EditorPage() {
  const { id = "" } = useParams();
  const app = useApp();
  useEffect(() => {
    localStorage.setItem("studio.project", id);
  }, [id]);
  const data = useLoad<Project>("/projects/" + id, null!);
  const p = data.value;
  const task = app.tasks.find((t) => t.project_id === id && active(t));
  const [dirty, setDirty] = useState<Record<string, boolean>>({});
  const [voiceConfig, setVoiceConfig] = useState<{
      voice: string;
      parameters?: Record<string, number>;
      pause: number;
    } | null>(null),
    [error, setError] = useState(""),
    [history, setHistory] = useState<Segment | null>(null);
  useEffect(() => {
    const timer = setInterval(data.reload, task ? 1000 : 8000);
    return () => clearInterval(timer);
  }, [id, !!task]);
  const changed =
    voiceConfig &&
    (voiceConfig.voice !== p?.voice_id ||
      JSON.stringify(voiceConfig.parameters) !==
        JSON.stringify(p?.configuration.parameters) ||
      voiceConfig.pause !== p?.pause);
  async function render(action = "generate", segment_ids?: string[]) {
    try {
      if (p?.configuration.execution && action !== "export") {
        throw new Error(
          "Cohort GPU dùng notebook và import bundle trong Compute. Không tự chuyển sang CPU.",
        );
      }
      if (changed) {
        await api("/projects/" + id, "PATCH", {
          voice_id: voiceConfig!.voice,
          parameters: voiceConfig!.parameters,
          pause: voiceConfig!.pause,
        });
        setVoiceConfig(null);
      }
      await api(`/projects/${id}/render`, "POST", {
        action,
        segment_ids,
        request_key: uid(),
      });
      app.reload();
      data.reload();
    } catch (e) {
      setError(message(e));
    }
  }
  if (!p)
    return (
      <Empty
        title={data.error || "Đang mở bản thu…"}
        text="Nội dung đã lưu sẽ xuất hiện tại đây."
      />
    );
  const latest = p.exports.at(-1);
  return (
    <>
      <header className={css.pageHeader}>
        <div>
          <Link to="/projects" className={css.breadcrumb}>
            Dự án của tôi /
          </Link>
          <input
            className={css.projectTitle}
            aria-label="Tên dự án"
            defaultValue={p.name}
            key={p.id}
            onBlur={(e) =>
              api(`/projects/${id}`, "PATCH", { name: e.target.value })
                .then(data.reload)
                .catch(app.error)
            }
          />
          <p>
            {p.completed}/{p.total} đoạn đã tạo · {p.voice_name}
          </p>
        </div>
        <div className={css.row}>
          {latest && <ExportMenu p={p} />}
          <Link
            className={css.secondary}
            to={`/pronunciation/lab?project=${id}`}
          >
            Thử cách đọc tên
          </Link>
          <AssemblyABButton
            projectId={id}
            disabled={
              !!task ||
              !!changed ||
              Object.values(dirty).some(Boolean) ||
              p.completed !== p.total
            }
          />
          <button
            className={css.primary}
            disabled={!!task || Object.values(dirty).some(Boolean)}
            onClick={() => render()}
          >
            {task ? (
              <LoaderCircle size={18} className={css.spin} />
            ) : (
              <AudioLines size={18} />
            )}{" "}
            {p.completed === p.total ? "Cập nhật bản thu" : "Tạo toàn bài"}
          </button>
        </div>
      </header>
      {error && <Notice text={error} />}
      <div className={css.editorLayout}>
        <section>
          {task && <TaskProgress task={task} project={p} />}{" "}
          {changed && (
            <div className={css.notice}>
              <SlidersHorizontal size={18} />
              <span>
                Thiết lập giọng mới sẽ áp dụng khi bạn cập nhật bản thu. Audio
                và bản xuất cũ vẫn được giữ.
              </span>
            </div>
          )}
          <div className={css.document}>
            {p.segments.map((s) => (
              <SegmentBlock
                key={s.id}
                segment={s}
                projectId={id}
                disabled={!!task}
                onSaved={data.reload}
                onDirty={(value) =>
                  setDirty((old) => ({ ...old, [s.id]: value }))
                }
                onRender={() => render("regenerate", [s.id])}
                onHistory={() => setHistory(s)}
              />
            ))}
            <button
              className={css.addParagraph}
              disabled={!!task}
              onClick={() =>
                api(`/projects/${id}/segments`, "POST", { text: "Đoạn mới. " })
                  .then(data.reload)
                  .catch(app.error)
              }
            >
              <Plus size={17} />
              Thêm đoạn
            </button>
          </div>
          {latest && (
            <div className={css.resultCard}>
              <span className={css.resultIcon}>
                <Headphones size={22} />
              </span>
              <div>
                <h3>Bản xuất gần nhất</h3>
                <p>{duration(latest.duration)} · WAV</p>
              </div>
              <button
                className={css.secondary}
                onClick={() =>
                  app.play({ url: latest.audio_url, title: p.name })
                }
              >
                <Play size={16} />
                Nghe toàn bài
              </button>
              <ExportMenu p={p} />
            </div>
          )}
        </section>
        <ComputePanel
          projectId={id}
          engine={p.engine}
          onChanged={data.reload}
        />
        <VoicePanel
          voiceId={voiceConfig?.voice || p.voice_id}
          parameters={
            voiceConfig ? voiceConfig.parameters : p.configuration.parameters
          }
          pause={voiceConfig?.pause ?? p.pause}
          disabled={!!task || !!p.configuration.execution}
          onChange={(voice, parameters, pause) =>
            setVoiceConfig({ voice, parameters, pause })
          }
        />
      </div>
      <Modal
        open={!!history}
        onOpenChange={(v) => !v && setHistory(null)}
        title={`Các phiên bản · Đoạn ${(history?.position ?? 0) + 1}`}
      >
        <div className={css.listCard}>
          {history?.versions
            .slice()
            .reverse()
            .map((v, i) => (
              <div className={css.listRow} key={v.job_id}>
                <span>
                  Phiên bản {history.versions.length - i}
                  <small>{duration(v.duration)}</small>
                </span>
                <button
                  className={css.secondary}
                  onClick={() =>
                    app.play({
                      url: v.audio_url,
                      title: `Đoạn ${history.position + 1} · phiên bản ${history.versions.length - i}`,
                    })
                  }
                >
                  <Play size={15} />
                  Nghe
                </button>
                <button
                  className={css.secondary}
                  disabled={!!task || v.job_id === history.current?.job_id}
                  onClick={async () => {
                    try {
                      await api(
                        `/projects/${id}/segments/${history.id}/select-version`,
                        "POST",
                        {
                          job_id: v.job_id,
                          expected_audio_sha256: history.current?.sha256,
                          confirmed: true,
                        },
                      );
                      setHistory(null);
                      await data.reload();
                    } catch (e) {
                      setError(e instanceof Error ? e.message : String(e));
                    }
                  }}
                >
                  {"Kh\u00f4i ph\u1ee5c b\u1ea3n n\u00e0y"}
                </button>
                <a className={css.textButton} href={v.audio_url} download>
                  <Download size={15} />
                  Tải
                </a>
              </div>
            ))}
        </div>
      </Modal>
    </>
  );
}
function ExportMenu({ p }: { p: Project }) {
  const e = p.exports.at(-1)!;
  return (
    <details className={css.exportMenu}>
      <summary>
        <Download size={16} />
        Tải bản thu
        <ChevronDown size={14} />
      </summary>
      <div>
        <a href={e.audio_url} download>
          Audio WAV
        </a>
        <a
          href={`/api/v1/projects/${p.id}/exports/${e.version}/subtitles.srt`}
          download
        >
          Phụ đề SRT · cấp đoạn
        </a>
        <a
          href={`/api/v1/projects/${p.id}/exports/${e.version}/subtitles.spoken.srt`}
          download
        >
          Phụ đề spoken · phiên âm
        </a>
        <a href={e.download_url} download>
          Toàn bộ bundle ZIP
        </a>
      </div>
    </details>
  );
}
function SegmentBlock({
  segment: s,
  projectId,
  disabled,
  onSaved,
  onRender,
  onHistory,
  onDirty,
}: {
  segment: Segment;
  projectId: string;
  disabled: boolean;
  onSaved: () => void;
  onRender: () => void;
  onHistory: () => void;
  onDirty: (dirty: boolean) => void;
}) {
  const app = useApp();
  const [text, setText] = useState(s.original),
    [state, setState] = useState("Đã lưu"),
    [err, setErr] = useState(""),
    [conflict, setConflict] = useState(false),
    [restored, setRestored] = useState(false);
  const base = useRef(s.original),
    current = useRef(text),
    pending = useRef<Promise<void> | null>(null);
  current.current = text;
  useEffect(() => {
    let stopped = false;
    readEdit(projectId, s.id)
      .then((local) => {
        if (stopped) return;
        if (local && local.text !== s.original) {
          setText(local.text);
          onDirty(true);
          if (local.base !== s.original) {
            setConflict(true);
            setErr(
              "Đoạn đã đổi từ lần soạn trước. Nội dung chưa lưu của bạn vẫn được giữ.",
            );
          }
        }
        setRestored(true);
      })
      .catch((e) => {
        setErr(message(e));
        setRestored(true);
      });
    return () => {
      stopped = true;
    };
  }, [projectId, s.id]);
  useEffect(() => {
    if (!restored || conflict || text === base.current) return;
    onDirty(true);
    setState("Đang lưu…");
    saveEdit(projectId, s.id, text, base.current).catch((e) =>
      setErr(message(e)),
    );
    const timer = setTimeout(async () => {
      try {
        if (pending.current) await pending.current;
        const value = current.current;
        if (value === base.current) return;
        pending.current = api(
          `/projects/${projectId}/segments/${s.id}`,
          "PUT",
          { text: value, expected_original: base.current },
        ).then(async () => {
          base.current = value;
          await saveEdit(projectId, s.id, current.current, value);
          const dirty = current.current !== value;
          onDirty(dirty);
          setState(dirty ? "Đang lưu…" : "Đã lưu");
          onSaved();
        });
        await pending.current;
      } catch (e) {
        setState("Chưa lưu");
        setErr(message(e));
        if (message(e).includes("tab khác")) setConflict(true);
      } finally {
        pending.current = null;
      }
    }, 1000);
    return () => clearTimeout(timer);
  }, [text, restored, conflict]);
  useEffect(() => {
    if (!restored) return;
    if (current.current === base.current && s.original !== base.current) {
      base.current = s.original;
      setText(s.original);
    }
  }, [s.original, restored]);
  const dirty = text !== s.original || conflict;
  return (
    <article className={css.segment}>
      <div className={css.segmentGutter}>
        <span>{s.position + 1}</span>
        <IconButton
          label={`Nghe đoạn ${s.position + 1}`}
          disabled={!s.audio_url}
          onClick={() =>
            app.play({ url: s.audio_url!, title: `Đoạn ${s.position + 1}` })
          }
        >
          <Play size={15} />
        </IconButton>
      </div>
      <div className={css.segmentBody}>
        <textarea
          aria-label={`Nội dung đoạn ${s.position + 1}`}
          value={text}
          disabled={disabled || !restored}
          rows={Math.max(2, Math.ceil(text.length / 85))}
          onChange={(e) => {
            setText(e.target.value);
            setErr("");
            onDirty(true);
          }}
        />
        {s.original !== s.spoken && (
          <details className={css.spoken}>
            <summary>Nội dung đọc đã áp dụng từ điển</summary>
            <p>{s.spoken}</p>
          </details>
        )}
        <div className={css.segmentFoot}>
          <small>
            {dirty ? state + " · cần cập nhật giọng" : statusName(s.status)}
            {s.current ? " · " + duration(s.current.duration) : ""}
          </small>
          <div className={css.row}>
            <button
              className={css.textButton}
              disabled={disabled || dirty}
              onClick={onRender}
            >
              <RefreshCw size={13} />
              {s.current ? "Tạo lại" : "Tạo đoạn"}
            </button>
            {s.current && (
              <>
                <button className={css.textButton} onClick={onHistory}>
                  <History size={13} />
                  Phiên bản
                </button>
                <select
                  aria-label={`Nghe duyệt đoạn ${s.position + 1}`}
                  value={s.review}
                  disabled={disabled || s.status !== "succeeded" || dirty}
                  onChange={(e) =>
                    api(
                      `/projects/${projectId}/segments/${s.id}/review`,
                      "POST",
                      { status: e.target.value },
                    )
                      .then(onSaved)
                      .catch(app.error)
                  }
                >
                  <option value="UNREVIEWED">Chưa nghe</option>
                  <option value="APPROVED">Đạt</option>
                  <option value="REJECTED">Cần làm lại</option>
                  <option value="NEEDS_REVIEW">Cần nghe lại</option>
                </select>
              </>
            )}
            <details className={css.blockMenu}>
              <summary aria-label={`Tuỳ chọn đoạn ${s.position + 1}`}>
                <MoreHorizontal size={17} />
              </summary>
              <div>
                <button
                  disabled={disabled || dirty}
                  onClick={() => {
                    const pos = text
                      .slice(0, Math.floor(text.length / 2))
                      .lastIndexOf(" ");
                    if (pos <= 0) {
                      setErr("Đoạn chưa có vị trí chia phù hợp.");
                      return;
                    }
                    api(
                      `/projects/${projectId}/segments/${s.id}/reshape`,
                      "POST",
                      { split_at: pos + 1 },
                    )
                      .then(onSaved)
                      .catch(app.error);
                  }}
                >
                  Chia thành hai đoạn
                </button>
                <button
                  disabled={disabled || dirty}
                  onClick={() =>
                    api(
                      `/projects/${projectId}/segments/${s.id}/reshape`,
                      "POST",
                      { merge: true },
                    )
                      .then(onSaved)
                      .catch(app.error)
                  }
                >
                  Ghép với đoạn sau
                </button>
                <button
                  disabled={disabled || dirty}
                  onClick={() =>
                    api(`/projects/${projectId}/segments/${s.id}`, "DELETE")
                      .then(onSaved)
                      .catch(app.error)
                  }
                >
                  Bỏ đoạn, giữ audio cũ
                </button>
              </div>
            </details>
          </div>
        </div>
        {s.error && <Notice text={s.error} />} {err && <Notice text={err} />}
        {conflict && (
          <div className={css.row}>
            <button
              className={css.secondary}
              onClick={() => {
                base.current = s.original;
                setConflict(false);
                setErr("");
                setText(current.current);
              }}
            >
              Lưu nội dung đang soạn thay cho đoạn hiện tại
            </button>
            <button
              className={css.textButton}
              onClick={() => {
                base.current = s.original;
                setText(s.original);
                setConflict(false);
                setErr("");
                onDirty(false);
                saveEdit(projectId, s.id, s.original, s.original);
              }}
            >
              Dùng bản đã lưu trên server
            </button>
          </div>
        )}
      </div>
    </article>
  );
}

function VoicesPage() {
  const app = useApp();
  const [query, setQuery] = useState(""),
    [engine, setEngine] = useState(""),
    [gender, setGender] = useState(""),
    [favorites, setFavorites] = useState(false),
    [sort, setSort] = useState("name"),
    [selected, setSelected] = useState<string[]>([]),
    [detail, setDetail] = useState<Voice | null>(null),
    [ratings, setRatings] = useState<Record<string, number>>({}),
    [comment, setComment] = useState("");
  const nav = useNavigate();
  const filtered = app.voices
    .filter(
      (v) =>
        v.kind !== "custom_reference" &&
        normalize(v.name).includes(normalize(query)) &&
        (!engine || engine === v.engine) &&
        (!gender || gender === v.gender) &&
        (!favorites || v.favorite),
    )
    .sort((a, b) =>
      sort === "rating"
        ? (b.owner_rating ?? -1) - (a.owner_rating ?? -1)
        : a.name.localeCompare(b.name, "vi"),
    );
  return (
    <CustomVoiceLibrary voices={app.voices} changed={app.reloadVoices}>
      <header className={css.pageHeader}>
        <div>
          <span className={css.eyebrow}>TÌM GIỌNG CHO CÂU CHUYỆN</span>
          <h2>Built-in Voices</h2>
          <p>
            {app.voices.length} preset hiện có. Nghe mẫu và tìm giọng phù hợp
            với bạn.
          </p>
        </div>
        <button
          className={css.secondary}
          disabled={!selected.length}
          onClick={() => nav("/voices/compare?voices=" + selected.join(","))}
        >
          <Headphones size={17} />
          So sánh{selected.length ? ` (${selected.length}/5)` : ""}
        </button>
      </header>
      <div className={css.filters}>
        <label className={css.search}>
          <Search size={17} />
          <input
            placeholder="Tìm tên giọng…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        <select
          aria-label="Engine"
          value={engine}
          onChange={(e) => setEngine(e.target.value)}
        >
          <option value="">Tất cả engine</option>
          {[...new Set(app.voices.map((v) => v.engine))].map((e) => (
            <option key={e}>{e}</option>
          ))}
        </select>
        <select
          aria-label="Giới tính upstream"
          value={gender}
          onChange={(e) => setGender(e.target.value)}
        >
          <option value="">Mọi giới tính</option>
          <option value="female">Nữ</option>
          <option value="male">Nam</option>
          <option value="unknown">Chưa rõ</option>
        </select>
        <button
          className={favorites ? css.chipActive : css.chip}
          onClick={() => setFavorites(!favorites)}
        >
          <Heart size={15} />
          Yêu thích
        </button>
        <select
          aria-label="Sắp xếp giọng"
          value={sort}
          onChange={(e) => setSort(e.target.value)}
        >
          <option value="name">Theo tên</option>
          <option value="rating">Điểm Owner</option>
        </select>
      </div>
      <div className={css.voiceGrid}>
        {filtered.map((v) => (
          <div key={v.id}>
            <VoiceCard
              voice={v}
              onSelect={(voice) => {
                chooseVoice(voice.id).catch(app.error);
              }}
            />
            <div className={css.cardExtra}>
              <label>
                <input
                  type="checkbox"
                  checked={selected.includes(v.id)}
                  disabled={!selected.includes(v.id) && selected.length >= 5}
                  onChange={() =>
                    setSelected((old) =>
                      old.includes(v.id)
                        ? old.filter((i) => i !== v.id)
                        : [...old, v.id],
                    )
                  }
                />
                So sánh
              </label>
              <button
                className={css.textButton}
                onClick={() => {
                  setDetail(v);
                  setRatings({});
                  setComment("");
                }}
              >
                {v.owner_rating == null
                  ? "Thông tin & đánh giá"
                  : `Điểm của bạn: ${v.owner_rating.toFixed(1)}`}
              </button>
            </div>
          </div>
        ))}
      </div>
      <Modal
        open={!!detail}
        onOpenChange={(v) => !v && setDetail(null)}
        title={detail?.name || "Thông tin giọng"}
      >
        {detail && (
          <>
            <p>
              {detail.engine} ·{" "}
              {detail.language === "vi" ? "Tiếng Việt" : detail.language}
            </p>
            <Notice
              text={
                detail.rights === "unverified"
                  ? "Quyền dùng giọng cho video thương mại chưa được xác minh. Chỉ dùng thử nghiệm khi chưa có bằng chứng quyền."
                  : "Chất lượng giọng cần do bạn nghe và đánh giá. Metadata upstream không phải điểm nghe."
              }
            />
            <details className={css.details}>
              <summary>Nguồn gốc và giấy phép</summary>
              <p>Code: {detail.capabilities.code_license}</p>
              <p>Weights: {detail.capabilities.weights_license}</p>
              <p>{detail.capabilities.voice_rights}</p>
            </details>
            <h3>Đánh giá sau khi nghe</h3>
            {[
              ["naturalness", "Độ tự nhiên"],
              ["pleasantness", "Độ dễ nghe"],
              ["expressiveness", "Độ biểu cảm"],
              ["prosody", "Ngữ điệu"],
              ["pronunciation", "Phát âm"],
            ].map(([key, label]) => (
              <div className={css.ratingRow} key={key}>
                <label>{label}</label>
                <div>
                  {[1, 2, 3, 4, 5].map((n) => (
                    <button
                      key={n}
                      aria-label={`${label} ${n}`}
                      aria-pressed={ratings[key] === n}
                      className={ratings[key] === n ? css.chipActive : css.chip}
                      onClick={() => setRatings({ ...ratings, [key]: n })}
                    >
                      {n}
                    </button>
                  ))}
                </div>
              </div>
            ))}
            <textarea
              className={css.textarea}
              placeholder="Nhận xét sau khi nghe…"
              value={comment}
              onChange={(e) => setComment(e.target.value)}
            />
            <button
              className={css.primary}
              disabled={Object.keys(ratings).length !== 5}
              onClick={() =>
                api(`/voices/${detail.id}/reviews`, "POST", {
                  scores: ratings,
                  comment,
                  tags: [],
                })
                  .then(() => {
                    app.reloadVoices();
                    setDetail(null);
                  })
                  .catch(app.error)
              }
            >
              Lưu đánh giá của tôi
            </button>
          </>
        )}
      </Modal>
    </CustomVoiceLibrary>
  );
}

function ComparePage() {
  const app = useApp();
  const [search] = useSearchParams();
  const [ids, setIds] = useState(
      search.get("voices")?.split(",").filter(Boolean) || [],
    ),
    [text, setText] = useState(
      "Buổi sáng, ánh nắng nhẹ chiếu qua khung cửa. Cô gái mở cuốn sổ nhỏ và viết về chuyến đi sắp tới.",
    ),
    [taskId, setTaskId] = useState(""),
    [error, setError] = useState(""),
    [picker, setPicker] = useState(false);
  const task = app.tasks.find((t) => t.id === taskId);
  return (
    <>
      <header className={css.pageHeader}>
        <div>
          <Link to="/voices" className={css.breadcrumb}>
            Thư viện giọng /
          </Link>
          <h1>Nghe và so sánh</h1>
          <p>Dùng cùng một nội dung cho tối đa 5 giọng.</p>
        </div>
      </header>
      <div className={css.compareEditor}>
        <textarea
          aria-label="Nội dung so sánh"
          maxLength={600}
          value={text}
          onChange={(e) => setText(e.target.value)}
          className={css.textarea}
        />
        <div className={css.row}>
          <button
            className={css.secondary}
            disabled={ids.length >= 5}
            onClick={() => setPicker(true)}
          >
            <Plus size={16} />
            Thêm giọng ({ids.length}/5)
          </button>
          <button
            className={css.primary}
            disabled={!text.trim() || !ids.length || (!!task && active(task))}
            onClick={() =>
              api<Task>("/comparisons", "POST", {
                voice_ids: ids,
                text,
                request_key: uid(),
              })
                .then((t) => {
                  setTaskId(t.id);
                  app.reload();
                })
                .catch((e) => setError(message(e)))
            }
          >
            <AudioLines size={18} />
            Tạo so sánh
          </button>
        </div>
      </div>
      {error && <Notice text={error} />}
      <div className={css.voiceGrid}>
        {ids.map((id) => {
          const voice = app.voices.find((v) => v.id === id);
          const result = task?.result?.results?.find(
            (r: any) => r.voice_id === id,
          );
          return (
            voice && (
              <article className={css.compareCard} key={id}>
                <div className={css.row}>
                  <h3>{voice.name}</h3>
                  <small>{voice.engine}</small>
                  <IconButton
                    label={"Bỏ " + voice.name}
                    onClick={() => setIds(ids.filter((i) => i !== id))}
                  >
                    <X size={16} />
                  </IconButton>
                </div>
                <button
                  className={css.sampleButton}
                  onClick={() =>
                    app.play({
                      url: result?.job_id
                        ? "/api/v1/audio/" + result.job_id
                        : voice.preview_url,
                      title:
                        voice.name + (result ? " · so sánh" : " · mẫu giọng"),
                    })
                  }
                >
                  <Play size={16} />
                  {result ? "Nghe bản so sánh" : "Nghe mẫu có sẵn"}
                </button>
                {result && (
                  <p>
                    {duration(result.audio_seconds)} · RTF{" "}
                    {result.rtf?.toFixed(3)}
                    {result.preview_reused ? " · dùng audio đã có" : ""}
                  </p>
                )}
                {result?.error && <Notice text={result.error} />}
                <Link className={css.textButton} to="/voices">
                  Đánh giá / yêu thích
                  <ArrowRight size={14} />
                </Link>
                <button
                  className={css.secondary}
                  onClick={() => {
                    chooseVoice(voice.id).catch(app.error);
                  }}
                >
                  Dùng giọng này
                  <ArrowRight size={15} />
                </button>
              </article>
            )
          );
        })}
      </div>
      {task && active(task) && <TaskProgress task={task} />}
      {task && task.result?.results?.length > 0 && (
        <div className={css.row}>
          <a
            className={css.secondary}
            href={`/api/v1/tasks/${task.id}/comparison.csv`}
            download
          >
            <Download size={16} />
            Tải bảng so sánh CSV
          </a>
          <a
            className={css.textButton}
            href={`/api/v1/tasks/${task.id}/comparison.json`}
            download
          >
            JSON
          </a>
        </div>
      )}
      <VoicePicker
        open={picker}
        onClose={() => setPicker(false)}
        selected=""
        onChoose={(voice) =>
          setIds((old) =>
            old.includes(voice.id) ? old : [...old, voice.id].slice(0, 5),
          )
        }
      />
    </>
  );
}

function DictionaryPage() {
  const app = useApp();
  const entries = useLoad<any[]>("/dictionary", []),
    projects = useLoad<ProjectSummary[]>("/projects", []),
    profiles = useLoad<any[]>("/profiles", []);
  const [editing, setEditing] = useState<any>(null),
    [sample, setSample] = useState(""),
    [spoken, setSpoken] = useState(""),
    [channel, setChannel] = useState(""),
    [project, setProject] = useState("");
  const blank = {
    source: "",
    target: "",
    scope: "global",
    scope_id: "",
    enabled: true,
  };
  return (
    <>
      <header className={css.pageHeader}>
        <div>
          <span className={css.eyebrow}>ĐỌC ĐÚNG THEO CÁCH CỦA BẠN</span>
          <h1>Từ điển phát âm</h1>
          <Link to="/pronunciation/lab">
            Mở Pronunciation Lab · thử và duyệt nhiều cách đọc
          </Link>
          <p>Tên riêng, từ viết tắt và cách đọc bạn muốn dùng.</p>
        </div>
        <button
          className={css.primary}
          onClick={() => setEditing({ ...blank })}
        >
          <Plus size={17} />
          Thêm cách đọc
        </button>
      </header>
      <div className={css.listCard}>
        <div className={css.dictionaryHeader}>
          <span>Từ trong kịch bản</span>
          <span>Cách đọc</span>
          <span>Áp dụng cho</span>
          <span />
        </div>
        {entries.value.map((e) => (
          <div className={css.dictionaryRow} key={e.id}>
            <strong>{e.source}</strong>
            <span>{e.target}</span>
            <small>
              {e.scope === "global"
                ? "Toàn ứng dụng"
                : e.scope === "project"
                  ? projects.value.find((p) => p.id === e.scope_id)?.name ||
                    "Dự án"
                  : e.scope_id}
            </small>
            <div className={css.row}>
              <input
                type="checkbox"
                aria-label={"Bật " + e.source}
                checked={e.enabled}
                onChange={() =>
                  api("/dictionary", "POST", {
                    ...e,
                    key: e.id,
                    id: undefined,
                    enabled: !e.enabled,
                  })
                    .then(entries.reload)
                    .catch(app.error)
                }
              />
              <button
                className={css.textButton}
                onClick={() => setEditing({ ...e, key: e.id, id: undefined })}
              >
                Sửa
              </button>
            </div>
          </div>
        ))}
        {!entries.value.length && (
          <Empty
            title="Chưa có cách đọc riêng"
            text="Ví dụ: thêm cách đọc cho tên nhân vật hoặc từ viết tắt trong kịch bản của bạn."
          />
        )}
      </div>
      <section className={css.section}>
        <h2>Thử trước khi áp dụng</h2>
        <div className={css.twoColumns}>
          <textarea
            className={css.textarea}
            aria-label="Văn bản thử phát âm"
            placeholder="Nhập một đoạn có từ cần đọc thử…"
            value={sample}
            onChange={(e) => setSample(e.target.value)}
          />
          <div className={css.spokenPreview}>
            {spoken ||
              "Nội dung đọc sau khi áp dụng từ điển sẽ xuất hiện ở đây."}
          </div>
        </div>
        <div className={css.row}>
          <select
            aria-label="Dự án áp dụng"
            value={project}
            onChange={(e) => setProject(e.target.value)}
          >
            <option value="">Không chọn dự án</option>
            {projects.value.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <select
            aria-label="Kênh áp dụng"
            value={channel}
            onChange={(e) => setChannel(e.target.value)}
          >
            <option value="">Toàn ứng dụng</option>
            {profiles.value.map((p) => (
              <option key={p.id} value={p.name}>
                {p.name}
              </option>
            ))}
          </select>
          <button
            className={css.secondary}
            onClick={() =>
              api("/pronunciation-preview", "POST", {
                text: sample,
                project,
                channel,
              })
                .then((r) => setSpoken(r.spoken))
                .catch(app.error)
            }
          >
            Xem nội dung đọc
            <ArrowRight size={15} />
          </button>
        </div>
        <p className={css.muted}>
          Ưu tiên dự án → kênh → toàn ứng dụng. Để áp dụng cho bản thu đã có,
          hãy lưu lại đoạn cần cập nhật trong trình biên tập.
        </p>
      </section>
      <Modal
        open={!!editing}
        onOpenChange={(v) => !v && setEditing(null)}
        title={editing?.key ? "Sửa cách đọc" : "Thêm cách đọc"}
      >
        {editing && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              api("/dictionary", "POST", editing)
                .then(() => {
                  entries.reload();
                  setEditing(null);
                })
                .catch(app.error);
            }}
          >
            <label className={css.formField}>
              Từ trong kịch bản
              <input
                required
                value={editing.source}
                onChange={(e) =>
                  setEditing({ ...editing, source: e.target.value })
                }
              />
            </label>
            <label className={css.formField}>
              Cách đọc
              <input
                value={editing.target}
                onChange={(e) =>
                  setEditing({ ...editing, target: e.target.value })
                }
              />
            </label>
            <label className={css.formField}>
              Áp dụng cho
              <select
                value={editing.scope}
                onChange={(e) =>
                  setEditing({
                    ...editing,
                    scope: e.target.value,
                    scope_id: "",
                  })
                }
              >
                <option value="global">Toàn ứng dụng</option>
                <option value="channel">Một kênh</option>
                <option value="project">Một dự án</option>
              </select>
            </label>
            {editing.scope !== "global" && (
              <label className={css.formField}>
                Chọn {editing.scope === "project" ? "dự án" : "kênh"}
                <select
                  required
                  value={editing.scope_id}
                  onChange={(e) =>
                    setEditing({ ...editing, scope_id: e.target.value })
                  }
                >
                  <option value="">Chọn…</option>
                  {(editing.scope === "project"
                    ? projects.value.map((p) => ({ id: p.id, name: p.name }))
                    : profiles.value.map((p) => ({ id: p.name, name: p.name }))
                  ).map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <div className={css.row}>
              <button className={css.primary}>Lưu cách đọc</button>
              {editing.key && (
                <button
                  type="button"
                  className={css.dangerButton}
                  onClick={() =>
                    api("/dictionary", "POST", { ...editing, delete: true })
                      .then(() => {
                        entries.reload();
                        setEditing(null);
                      })
                      .catch(app.error)
                  }
                >
                  Xóa entry
                </button>
              )}
            </div>
          </form>
        )}
      </Modal>
    </>
  );
}

function HistoryPage() {
  const app = useApp();
  const list = useLoad<ProjectSummary[]>("/projects", []);
  const [filter, setFilter] = useState("all");
  return (
    <>
      <header className={css.pageHeader}>
        <div>
          <span className={css.eyebrow}>CÔNG VIỆC ĐÃ LƯU</span>
          <h1>Lịch sử bản thu</h1>
          <p>Tiếp tục công việc, nghe lại và tìm các phiên bản trước.</p>
        </div>
      </header>
      <div className={css.filters}>
        {[
          ["all", "Tất cả"],
          ["active", "Đang tạo"],
          ["failed", "Cần xử lý"],
          ["succeeded", "Hoàn tất"],
        ].map(([v, l]) => (
          <button
            className={filter === v ? css.chipActive : css.chip}
            key={v}
            onClick={() => setFilter(v)}
          >
            {l}
          </button>
        ))}
      </div>
      <div className={css.listCard}>
        {app.tasks
          .filter(
            (t) =>
              filter === "all" ||
              (filter === "active"
                ? active(t)
                : filter === "failed"
                  ? ["failed", "interrupted", "cancelled"].includes(t.status)
                  : t.status === filter),
          )
          .map((t) => (
            <div className={css.historyRow} key={t.id}>
              <div className={css.historyIcon}>
                <AudioLines size={19} />
              </div>
              <div className={css.historyContent}>
                <strong>
                  {list.value.find((p) => p.id === t.project_id)?.name ||
                    (t.payload.action === "compare"
                      ? "So sánh giọng"
                      : t.payload.run_id
                        ? "Lượt thử chất lượng"
                        : t.payload.action === "pronunciation_preview"
                          ? "Nghe thử cách đọc tên"
                          : "Bản thu mới")}
                </strong>
                <small>
                  {new Date(t.created * 1000).toLocaleString("vi-VN")} ·{" "}
                  {statusName(t.status)}
                </small>
                {t.error && <p className={css.errorText}>{t.error}</p>}
              </div>
              <div className={css.row}>
                {t.payload.run_id && (
                  <Link
                    className={css.textButton}
                    to={`/quality?run=${t.payload.run_id}`}
                  >
                    Mở lượt so sánh
                  </Link>
                )}
                {t.payload.action === "pronunciation_preview" &&
                  t.status === "succeeded" &&
                  t.result?.audio_url && (
                    <button
                      className={css.secondary}
                      onClick={() =>
                        app.play({
                          url: t.result.audio_url,
                          title: "Câu thử cách đọc tên",
                        })
                      }
                    >
                      Nghe câu thử
                    </button>
                  )}
                {["failed", "interrupted", "cancelled"].includes(t.status) && (
                  <button
                    className={css.secondary}
                    onClick={() =>
                      api(`/tasks/${t.id}/resume`, "POST", {
                        request_key: uid(),
                      })
                        .then(app.reload)
                        .catch(app.error)
                    }
                  >
                    Tiếp tục
                  </button>
                )}
                {active(t) && (
                  <button
                    className={css.secondary}
                    onClick={() =>
                      api(`/tasks/${t.id}/stop`, "POST", {})
                        .then(app.reload)
                        .catch(app.error)
                    }
                  >
                    Dừng
                  </button>
                )}
                {t.project_id && (
                  <Link
                    className={css.textButton}
                    to={"/projects/" + t.project_id}
                  >
                    Mở bản thu
                    <ArrowRight size={15} />
                  </Link>
                )}
              </div>
            </div>
          ))}
        {!app.tasks.length && (
          <Empty
            title="Chưa có lượt tạo giọng"
            text="Những bản thu mới sẽ được lưu tại đây."
          />
        )}
      </div>
      <section className={css.section}>
        <h2>Bản thu từ trước</h2>
        <div className={css.listCard}>
          {list.value
            .filter((p) => !p.archived)
            .map((p) => (
              <Link to={"/projects/" + p.id} key={p.id} className={css.listRow}>
                <FileText size={17} />
                <span>{p.name}</span>
                <small>{duration(p.duration)}</small>
                <ChevronRight size={15} />
              </Link>
            ))}
        </div>
      </section>
    </>
  );
}

function SettingsPage() {
  const app = useApp();
  const resources = useLoad<any>("/resources", null);
  const profiles = useLoad<any[]>("/profiles", []);
  const [name, setName] = useState(""),
    [profileKey, setProfileKey] = useState<string | undefined>(),
    [voice, setVoice] = useState("nano-minh-quan"),
    [pause, setPause] = useState(0.2),
    [info, setInfo] = useState("");
  return (
    <>
      <header className={css.pageHeader}>
        <div>
          <span className={css.eyebrow}>THIẾT LẬP CỦA BẠN</span>
          <h1>Cài đặt</h1>
          <p>Cấu hình kênh và thông tin ứng dụng trên máy.</p>
        </div>
      </header>
      <ProviderSettings />
      <ComputePanel />
      <section className={css.settingsCard}>
        <h2>Cấu hình kênh</h2>
        <p className={css.muted}>
          Lưu giọng và khoảng nghỉ để dùng khi tạo dự án mới. Dự án cũ không tự
          thay đổi.
        </p>
        <div className={css.profileList}>
          {profiles.value.map((p) => (
            <button
              className={css.chip}
              key={p.id}
              onClick={() => {
                setProfileKey(p.id);
                setName(p.name);
                setVoice(p.configuration.voice.id);
                setPause(p.pause);
                setInfo("");
              }}
            >
              {p.name} · {p.configuration.voice.name}
            </button>
          ))}
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            api("/profiles", "POST", {
              name,
              voice_id: voice,
              pause,
              key: profileKey,
            })
              .then(() => {
                profiles.reload();
                setInfo("Đã lưu cấu hình kênh.");
                setName("");
                setProfileKey(undefined);
              })
              .catch(app.error);
          }}
          className={css.profileForm}
        >
          <label>
            Tên kênh
            <input
              required
              placeholder="Ví dụ: Romcom"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </label>
          <label>
            Giọng đọc
            <select
              aria-label="Giọng đọc"
              value={voice}
              onChange={(e) => setVoice(e.target.value)}
            >
              {app.voices.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.name} · {v.engine}
                </option>
              ))}
            </select>
          </label>
          <label>
            Khoảng nghỉ (giây)
            <input
              type="number"
              step=".05"
              min="0"
              max="5"
              value={pause}
              onChange={(e) => setPause(Number(e.target.value))}
            />
          </label>
          <button className={css.primary}>
            {profileKey ? "Cập nhật cấu hình" : "Lưu cấu hình"}
          </button>
          {profileKey && (
            <button
              type="button"
              className={css.textButton}
              onClick={() => {
                setProfileKey(undefined);
                setName("");
              }}
            >
              Tạo cấu hình mới
            </button>
          )}
        </form>
        {info && <p role="status">{info}</p>}
      </section>
      <section className={css.settingsCard}>
        <h2>Âm thanh mặc định</h2>
        <div className={css.settingLine}>
          <span>Định dạng xuất</span>
          <strong>WAV · PCM16 mono</strong>
        </div>
        <div className={css.settingLine}>
          <span>Phụ đề</span>
          <strong>SRT · cấp đoạn</strong>
        </div>
        <p className={css.muted}>
          Giữ sample rate gốc của giọng. Chưa cấu hình MP3, resampling hoặc
          loudness normalization.
        </p>
      </section>
      <section className={css.settingsCard}>
        <h2>Tài nguyên máy</h2>
        {resources.value ? (
          <>
            <div className={css.settingLine}>
              <span>RAM khả dụng</span>
              <strong>
                {(resources.value.ram_available / 1024 ** 3).toFixed(1)} GiB /{" "}
                {(resources.value.ram_total / 1024 ** 3).toFixed(1)} GiB
              </strong>
            </div>
            <div className={css.settingLine}>
              <span>Dung lượng trống</span>
              <strong>
                {(resources.value.storage.free_bytes / 1024 ** 3).toFixed(1)}{" "}
                GiB
              </strong>
            </div>
            <div className={css.settingLine}>
              <span>Engine đã kiểm chứng</span>
              <strong>
                {
                  new Set(
                    app.voices
                      .filter((v) => v.engine_status === "READY")
                      .map((v) => v.engine),
                  ).size
                }
              </strong>
            </div>
            <button className={css.secondary} onClick={resources.reload}>
              <RefreshCw size={15} />
              Cập nhật
            </button>
            <details className={css.details}>
              <summary>Đường dẫn và chẩn đoán</summary>
              <p>{resources.value.assets}</p>
              <p>
                Giới hạn tổng 25 GiB · giữ ít nhất 10 GiB trống. Giới hạn theo
                từng phase vẫn được áp dụng.
              </p>
              <p>Providers: {resources.value.providers.join(", ")}</p>
              <a
                href="/legacy"
                className={css.textButton}
                target="_blank"
                rel="noreferrer"
              >
                Mở giao diện Gradio tương thích
                <ArrowRight size={14} />
              </a>
            </details>
          </>
        ) : (
          <p>Đang đọc tài nguyên…</p>
        )}
      </section>
    </>
  );
}

createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>,
);
