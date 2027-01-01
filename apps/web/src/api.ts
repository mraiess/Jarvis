export interface Task {
  id: string;
  title: string;
  due: number;
  status: "pending" | "completed" | "cancelled" | "failed" | "delegated";
  host: string | null;
  synced: number | null;
  available: number | null;
  remote_state: string | null;
  remote_id: string | null;
  timezone: string;
  interval_seconds: number | null;
  retry_at: number | null;
  attempts: number;
  notification: string | null;
}
export type MemoryRequest =
  | { skill: "memory.propose"; subject: string; value: string }
  | { skill: "memory.find"; query: string };
export interface Memory {
  project: string | null;
  archived: number;
  id: string;
  subject: string;
  value: string;
  source: string;
  updated: number;
  expires: number | null;
}
export interface Approval {
  id: string;
  target: string;
  subject: string;
  value: string;
  expires: number;
  digest: string;
}
export interface Activity {
  trace?: import("./atlasActivity").TraceRef[];
  id: number;
  type: string;
  object_id: string;
  created: number;
}
export interface Message {
  sources: number;
  id: string;
  content: string;
  role: "user" | "assistant";
  created: number;
}
export interface SystemStatus {
  integration: import("./Integrations").Config;
  startup: boolean | null;
  supervised: boolean;
  scheduler: string | null;
  paused: boolean;
  provider: string;
  worker_online: boolean;
  bot_recent: boolean;
  bot_last_poll: number | null;
  bot_reminders: boolean;
  local_voice: boolean;
  utc_offset_minutes: number | null;
  bot_voice_queries: boolean;
  unconfirmed_replies: number;
  probe: {
    attempts: number;
    reports: number;
    tokens: number | null;
    last: {
      model: string;
      result: string;
      started: number;
      latency_ms: number | null;
    } | null;
  };
  last_seen: number | null;
}
export interface Device {
  id: string;
  label: string;
  state: "invited" | "review" | "paired";
  expires: number | null;
  fingerprint: string | null;
  online: boolean;
  last_seen: number | null;
  cpu_count: number | null;
  load_one: number | null;
}
export interface Snapshot {
  thread: string;
  threads: { id: string; name: string; project: string | null }[];
  inbox: {
    occurrence: string;
    task_id: string;
    due: number;
    title: string;
    available: number;
    revision: number;
    announced: number;
  }[];
  tasks: Task[];
  memory: Memory[];
  approvals: Approval[];
  events: Activity[];
  conversations: Message[];
  system: SystemStatus;
  devices: Device[];
  jobs: { id: string; task_id: string; delivered_at: number | null }[];
}
export type Update = (
  path: string,
  method: string,
  body?: unknown,
) => Promise<boolean>;
export const base = "/api/v1";
export class RequestError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const response = await fetch(base + path, {
    method,
    headers: { "Content-Type": "application/json", "X-Jarvis-Request": "1" },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: AbortSignal.timeout(12000),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new RequestError(
      response.status,
      typeof error?.detail === "string"
        ? error.detail
        : "Request failed. Check the connection.",
    );
  }
  return response.json();
}
export async function snapshot(): Promise<Snapshot> {
  const thread = sessionStorage.getItem("thread") || "";
  const [
    threads,
    events,
    tasks,
    memory,
    approvals,
    conversations,
    system,
    devices,
    jobs,
    inbox,
  ] = await Promise.all([
    api<Snapshot["threads"]>("/threads"),
    api<Activity[]>("/events"),
    api<Task[]>("/tasks"),
    api<Memory[]>("/memory"),
    api<Approval[]>("/approvals"),
    api<Message[]>(
      "/conversations" +
        (thread ? "?thread=" + encodeURIComponent(thread) : ""),
    ),
    api<SystemStatus>("/system?timezone=" + encodeURIComponent(browserZone)),
    api<Snapshot["devices"]>("/devices"),
    api<Snapshot["jobs"]>("/jobs"),
    api<Snapshot["inbox"]>("/inbox"),
  ]);
  // Freeze the choice for this page so a refresh cannot reinterpret an open form.
  if (!clockChecked) {
    if (system.utc_offset_minutes !== -new Date().getTimezoneOffset())
      zone = "UTC";
    clockChecked = true;
  }
  return {
    threads,
    thread: threads.some((t) => t.id === thread) ? thread : "",
    tasks,
    memory,
    approvals,
    events,
    conversations,
    system,
    devices,
    jobs,
    inbox,
  };
}
export const browserZone =
  Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
export let zone = browserZone;
let clockChecked = false;
export function utcFallback() {
  return zone === "UTC" && browserZone !== zone;
}
export function dayKey(date: Date) {
  return utcFallback() ? date.toISOString().slice(0, 10) : date.toDateString();
}
export function stamp(seconds: number) {
  return new Date(seconds * 1000).toLocaleString("en-GB", {
    day: "numeric",
    month: "short",
    timeZone: zone,
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}
export function localDate(seconds: number) {
  const date = new Date(seconds * 1000);
  return new Date(
    date.getTime() - (utcFallback() ? 0 : 60000 * date.getTimezoneOffset()),
  )
    .toISOString()
    .slice(0, 19);
}
