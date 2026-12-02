export type Voice = {
  kind?: string;
  profile_id?: string;
  region?: string;
  reference_version?: string;
  default_reference?: boolean;
  id: string;
  name: string;
  engine: string;
  language: string;
  gender: string;
  favorite: boolean;
  owner_rating: number | null;
  model_status: string;
  engine_status: string;
  preview_url: string;
  rights: string;
  rights_label: string;
  capabilities: {
    speed_control: boolean;
    voice_rights: string;
    code_license: string;
    weights_license: string;
  };
};
export type Version = {
  job_id: string;
  sha256: string;
  duration: number;
  audio_url: string;
  quality?: { technical_status: string; findings: string[] };
};
export type Segment = {
  id: string;
  position: number;
  original: string;
  spoken: string;
  status: string;
  review: string;
  audio_url: string | null;
  current: Version | null;
  versions: Version[];
  error: string | null;
};
export type Export = {
  version: string;
  duration: number;
  audio_url: string;
  download_url: string;
};
export type Project = {
  id: string;
  original_script: string;
  name: string;
  channel: string;
  voice_id: string;
  voice_name: string;
  engine: string;
  status: string;
  completed: number;
  total: number;
  pause: number;
  segments: Segment[];
  exports: Export[];
  configuration: {
    parameters: Record<string, number>;
    execution?: Record<string, unknown>;
  };
  archived: boolean;
};
export type ProjectSummary = {
  id: string;
  name: string;
  voice: string;
  engine: string;
  status: string;
  completed: number;
  total: number;
  duration: number | null;
  updated: number;
  archived: boolean;
};
export type Task = {
  id: string;
  project_id: string;
  status: string;
  stage: string;
  error: string | null;
  created: number;
  payload: {
    action: string;
    draft_id?: string;
    revision?: number;
    run_id?: string;
  };
  result: any;
};
export type DraftData = {
  name: string;
  text: string;
  voice_id: string;
  parameters?: Record<string, number>;
  pause: number;
  channel: string;
  profile_id?: string;
  last_task?: string;
};
export type Draft = { id: string; revision: number; data: DraftData };
export const uid = () => crypto.randomUUID().replaceAll("-", "");
export const statusName = (s: string) =>
  ({
    queued: "Đang chờ",
    pending: "Chưa tạo",
    running: "Đang tạo",
    succeeded: "Đã hoàn tất",
    failed: "Cần xử lý",
    interrupted: "Cần tiếp tục",
    cancelled: "Đã dừng",
    stop_requested: "Đang chờ dừng",
  })[s] || s;
export const duration = (seconds: number | null | undefined) =>
  seconds == null
    ? "Chưa có audio"
    : `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;
export const active = (t: Task) =>
  ["queued", "running", "stop_requested"].includes(t.status);
export const normalize = (s: string) =>
  s
    .toLocaleLowerCase("vi")
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .replaceAll("đ", "d");
export async function api<T = any>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch("/api/v1" + path, {
      method,
      headers: { "Content-Type": "application/json", "X-Studio-Client": "web" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error(
      "Chưa kết nối được ứng dụng. Nội dung của bạn vẫn được giữ trên máy.",
    );
  }
  const data = await response.json();
  if (!response.ok)
    throw new Error(data.message || "Chưa thực hiện được. Hãy thử lại.");
  return data;
}
let dbPromise: Promise<IDBDatabase> | undefined;
function db() {
  return (dbPromise ??= new Promise((resolve, reject) => {
    const req = indexedDB.open("voice-studio-drafts", 1);
    req.onupgradeneeded = () => req.result.createObjectStore("drafts");
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  }));
}
export async function localRead(id: string): Promise<Draft | undefined> {
  const store = (await db()).transaction("drafts").objectStore("drafts");
  return new Promise((resolve, reject) => {
    const r = store.get(id);
    r.onsuccess = () => resolve(r.result);
    r.onerror = () => reject(r.error);
  });
}
export async function localSave(draft: Draft) {
  const tx = (await db()).transaction("drafts", "readwrite");
  tx.objectStore("drafts").put(draft, draft.id);
  return new Promise<void>((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}
export async function saveEdit(
  project: string,
  segment: string,
  text: string,
  base: string,
) {
  const tx = (await db()).transaction("drafts", "readwrite");
  tx.objectStore("drafts").put(
    { text, base },
    "edit:" + project + ":" + segment,
  );
  return new Promise<void>((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}
export async function readEdit(
  project: string,
  segment: string,
): Promise<{ text: string; base: string } | undefined> {
  const store = (await db()).transaction("drafts").objectStore("drafts");
  return new Promise((resolve, reject) => {
    const r = store.get("edit:" + project + ":" + segment);
    r.onsuccess = () => resolve(r.result);
    r.onerror = () => reject(r.error);
  });
}
export async function chooseVoice(voice: string) {
  localStorage.setItem("studio.voice", voice);
  const project = localStorage.getItem("studio.project");
  if (project) {
    await api("/projects/" + project, "PATCH", { voice_id: voice });
    window.location.assign("/projects/" + project);
    return;
  }
  const id = localStorage.getItem("studio.draft") || uid();
  const old = await localRead(id);
  if (old)
    await localSave({
      ...old,
      data: {
        ...old.data,
        voice_id: voice,
        parameters: undefined,
        profile_id: undefined,
      },
    });
  window.location.assign("/create?draft=" + id);
}
