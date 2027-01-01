import { useEffect, useState, useRef, useCallback, memo } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ArrowRight,
  AudioLines,
  CalendarClock,
  ChevronRight,
  CircleCheck,
  Clock3,
  CloudOff,
  Database,
  Hexagon,
  Laptop,
  Layers,
  LayoutDashboard,
  LockKeyhole,
  LogOut,
  Menu,
  MessageSquare,
  Monitor,
  Pause,
  Play,
  Plus,
  Radio,
  Server,
  Settings,
  ShieldCheck,
  Square,
  X,
} from "lucide-react";
import {
  api,
  base,
  RequestError,
  snapshot,
  stamp,
  zone,
  type Snapshot,
  type MemoryRequest,
  type Task,
  type Update,
} from "./api";
import { Tasks, Approvals, Notebook, Chat, Feed, Composer } from "./Workspace";
import { Devices } from "./Devices";
import "./style.css";

const pages = {
  Overview: LayoutDashboard,
  Chat: MessageSquare,
  Tasks: CalendarClock,
  Memory: Database,
  Activity,
  Approvals: ShieldCheck,
  Missions: Layers,
  Devices: Monitor,
  Settings,
};
type Page = keyof typeof pages;
const names = Object.keys(pages) as Page[];
function route(): Page {
  return (
    names.find((k) => k.toLowerCase() === location.hash.slice(1)) || "Overview"
  );
}
function go(p: Page) {
  location.hash = p.toLowerCase();
}
function Brand() {
  return (
    <div className="brand">
      <span>
        <Hexagon />
        <AudioLines />
      </span>
      JARVIS
    </div>
  );
}
const Orbit = memo(function Orbit() {
  return (
    <svg aria-hidden="true" className="orbit" viewBox="0 0 400 320" fill="none">
      <defs>
        <linearGradient id="wire" x1="0" y1="0" x2="1" y2="1">
          <stop stopColor="#358b91" />
          <stop offset=".42" stopColor="#7deada" />
          <stop offset="1" stopColor="#1e5b78" />
        </linearGradient>
      </defs>
      <g
        stroke="url(#wire)"
        strokeWidth=".9"
        transform="translate(200 160) rotate(-25)"
      >
        {Array.from({ length: 61 }, (_, i) => (
          <ellipse
            key={i}
            rx={144 - 0.55 * i}
            ry={66 + i / 2}
            transform={
              "rotate(" +
              i * 2.5 +
              ") translate(" +
              Math.sin(i / 11) * 30 +
              " 0)"
            }
          />
        ))}
      </g>
    </svg>
  );
});

function SignIn({
  onLogin,
  offline,
}: {
  onLogin: () => Promise<void>;
  offline: boolean;
}) {
  const [busy, setBusy] = useState(false);
  const [error, alert] = useState("");
  return (
    <main className="login">
      <div className="loginArt">
        <Brand />
        <Orbit />
        <small>Local workspace</small>
      </div>
      <section>
        <div>
          <small className="accent">
            <LockKeyhole />
            Owner access
          </small>
          <h1>Sign in to JARVIS</h1>
          <p>Use your local workspace password.</p>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setBusy(true);
              alert("");
              const form = e.currentTarget;
              try {
                await api("/auth/login", "POST", {
                  password: new FormData(form).get("password"),
                });
                form.reset();
                await onLogin();
              } catch (error) {
                alert(
                  error instanceof RequestError
                    ? error.message
                    : "Cannot reach the local API. Check that it’s running.",
                );
              } finally {
                setBusy(false);
              }
            }}
          >
            <label>
              Owner password
              <input
                name="password"
                type="password"
                required
                autoComplete="current-password"
                maxLength={256}
                aria-invalid={!!error}
              />
            </label>
            {error && <p role="alert">{error}</p>}
            <button className="primary" disabled={busy}>
              {busy ? "Signing in…" : "Sign in"}
              <ArrowRight />
            </button>
          </form>
          {offline && (
            <p role="alert">
              Local API unavailable. <button onClick={onLogin}>Retry</button>
            </p>
          )}
          <p className="hint">
            <CloudOff />
            Mock mode · Cloud services off
          </p>
        </div>
      </section>
    </main>
  );
}

function Health({ data, offline }: { data: Snapshot; offline: boolean }) {
  const s = data.system;
  const paired = data.devices.filter((d) => d.state === "paired");
  return (
    <section className="panel health">
      <h2>System status</h2>
      <div>
        <Server />
        Local API{" "}
        <span className={offline ? "warn" : ""}>
          {offline ? "Offline" : "Connected"}
        </span>
      </div>
      <div>
        <Radio />
        Worker{" "}
        <span className={!offline && s.worker_online ? "" : "warn"}>
          {!offline && s.worker_online ? "Online" : "Unconfirmed"}
        </span>
      </div>
      <div>
        <Laptop />
        Devices{" "}
        <span className="muted">
          {offline
            ? "Unconfirmed"
            : paired.length
              ? paired.filter((d) => d.online).length +
                " / " +
                paired.length +
                " online"
              : "Unpaired"}
        </span>
      </div>
      <small>
        {s.last_seen
          ? "Worker last seen " + stamp(s.last_seen)
          : "Waiting for the first worker signal"}
      </small>
    </section>
  );
}

function Navigation({
  data,
  signOut,
  page,
}: {
  data: Snapshot;
  signOut: () => void;
  page: Page;
}) {
  const [open, show] = useState(false);
  function item(key: Page) {
    const Icon = pages[key];
    return (
      <a
        key={key}
        href={"#" + key.toLowerCase()}
        aria-current={key === page ? "page" : undefined}
        onClick={() => show(false)}
      >
        <Icon />
        {key}
        {key === "Approvals" && data.approvals.length > 0 && (
          <b>{data.approvals.length}</b>
        )}
      </a>
    );
  }
  return (
    <aside
      onKeyDown={(e) => {
        if (e.key === "Escape") show(false);
      }}
    >
      <Brand />
      <nav aria-label="Workspace" className="desktop">
        <small>Workspace</small>
        {names.slice(0, 4).map(item)}
        <small>Operations</small>
        {names.slice(4, 8).map(item)}
        <div className="foot">
          {item("Settings")}
          <button onClick={signOut}>
            <LogOut />
            Sign out
          </button>
        </div>
      </nav>
      <nav className="mobile" aria-label="Mobile workspace">
        {names.slice(0, 4).map(item)}
        <button aria-expanded={open} onClick={() => show(!open)}>
          {open ? <X /> : <Menu />}More
        </button>
        {open && (
          <div className="more">
            {names.slice(4).map(item)}
            <button onClick={signOut}>
              <LogOut />
              Sign out
            </button>
          </div>
        )}
      </nav>
    </aside>
  );
}

function App() {
  const [data, set] = useState<Snapshot | null>(null);
  const [loading, load] = useState(true),
    [offline, disconnected] = useState(false),
    [error, alert] = useState("");
  const [busy, working] = useState(false);
  const [now, time] = useState(new Date());
  const [page, select] = useState(route);
  const [initial, edit] = useState<Task>();
  const [note, setNote] = useState<MemoryRequest>();
  const heading = useRef<HTMLHeadingElement>(null);
  const revision = useRef(0);
  const signOut = useCallback(() => {
    revision.current++;
    set(null);
    setNote(undefined);
    alert("");
    edit(undefined);
    disconnected(false);
    go("Overview");
  }, []);
  const refresh = useCallback(async () => {
    const seq = ++revision.current;
    try {
      const next = await snapshot();
      if (seq === revision.current) {
        set(next);
        disconnected(false);
      }
    } catch (e) {
      if (seq !== revision.current) return;
      if (e instanceof RequestError && e.status === 401) signOut();
      else disconnected(true);
    } finally {
      load(false);
    }
  }, [signOut]);
  useEffect(() => {
    refresh();
    function change() {
      const next = route();
      select(next);
      if (next !== "Tasks") edit(undefined);
      if (next !== "Memory") setNote(undefined);
      alert("");
      window.scrollTo(0, 0);
      requestAnimationFrame(() => heading.current?.focus());
    }
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, [refresh]);
  const signed = !!data;
  const latest = useRef(0);
  latest.current = data?.events.at(-1)?.id || 0;
  useEffect(() => {
    if (!signed) return;
    const stream = new EventSource(
      base + "/events/stream?after=" + latest.current,
    );
    let timer = 0;
    stream.onmessage = () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(refresh, 100);
    };
    stream.addEventListener("signout", signOut);
    stream.onerror = () => {
      refresh();
    };
    const check = window.setInterval(refresh, 12000);
    const clock = window.setInterval(() => time(new Date()), 1000);
    return () => {
      stream.close();
      clearInterval(check);
      clearInterval(clock);
      clearTimeout(timer);
    };
  }, [signed, refresh, signOut]);
  const update: Update = async (path, method, body) => {
    if (busy) return false;
    alert("");
    working(true);
    try {
      const response = await api<{ memory?: MemoryRequest }>(
        path,
        method,
        body,
      );
      if (path === "/auth/logout") signOut();
      else if (path === "/conversations" && response.memory) {
        setNote(response.memory);
        go("Memory");
      } else {
        if (path === "/conversations") go("Chat");
        await refresh();
      }
      return true;
    } catch (e) {
      if (e instanceof RequestError && e.status === 401) signOut();
      else
        alert(
          e instanceof RequestError
            ? e.message
            : "Connection interrupted. Check Activity before trying again.",
        );
      return false;
    } finally {
      working(false);
    }
  };
  if (loading)
    return <main className="loading">Connecting to the local API…</main>;
  if (!data) return <SignIn onLogin={refresh} offline={offline} />;
  const shared = { data, update, busy: busy || offline };
  const hour = now.getHours();
  const pending = data.tasks.filter((t) => t.status === "pending").length;
  const paused = data.system.paused;
  return (
    <div className="shell">
      <a
        href="#workspace"
        className="skip"
        onClick={(e) => {
          e.preventDefault();
          heading.current?.focus();
        }}
      >
        Skip to workspace
      </a>
      <Navigation
        data={data}
        signOut={() => update("/auth/logout", "POST")}
        page={page}
      />
      <main id="workspace">
        <header>
          <div>
            <h1 tabIndex={-1} ref={heading}>
              {page}
            </h1>
            <span className="mode">Mock mode</span>
          </div>
          <div>
            <time>
              <Clock3 />
              {now.toLocaleTimeString("en-GB")}
            </time>
            <button
              disabled={busy}
              className={paused ? "primary" : "stop"}
              onClick={() => update(paused ? "/resume" : "/stop", "POST")}
            >
              {paused ? (
                <>
                  <Play />
                  Resume jobs
                </>
              ) : (
                <>
                  <Square />
                  Stop jobs
                </>
              )}
            </button>
          </div>
        </header>
        <div className="body">
          {offline && (
            <p role="alert">
              Offline. Showing the last saved view.{" "}
              <button onClick={refresh}>Retry</button>
            </p>
          )}
          {paused && (
            <p className="notice" role="status">
              <Pause />
              Jobs paused. Local reminders will wait. Pending approvals and
              Telegram sends were cancelled.
            </p>
          )}
          {error && <p role="alert">{error}</p>}
          {page === "Overview" && (
            <div className="grid">
              <div className="stack">
                <section className="panel hero">
                  <Orbit />
                  <small>
                    {now.toLocaleDateString("en-GB", {
                      weekday: "long",
                      day: "numeric",
                      month: "long",
                    })}
                  </small>
                  <h2>
                    Good{" "}
                    {hour < 12
                      ? "morning"
                      : hour < 18
                        ? "afternoon"
                        : "evening"}
                    .
                  </h2>
                  <p>
                    {pending
                      ? pending +
                        " pending reminder" +
                        (pending === 1 ? "" : "s") +
                        "."
                      : "Your schedule is clear."}
                  </p>
                  <Composer {...shared} />
                </section>
                <section className="panel">
                  <div className="between">
                    <h2>Upcoming reminders</h2>
                    <button className="outline" onClick={() => go("Tasks")}>
                      <Plus />
                      New reminder
                    </button>
                  </div>
                  <Tasks
                    {...shared}
                    edit={(task) => {
                      edit(task);
                      go("Tasks");
                    }}
                  />
                  {pending > 4 && (
                    <a href="#tasks">
                      All reminders <ArrowRight />
                    </a>
                  )}
                </section>
              </div>
              <div className="stack">
                {data.approvals.length > 0 && (
                  <a className="panel notice" href="#approvals">
                    <ShieldCheck />
                    {data.approvals.length} awaiting review <ChevronRight />
                  </a>
                )}
                <Health offline={offline} data={data} />
                <section className="panel">
                  <div className="between">
                    <h2>Activity</h2>
                    <a href="#activity">
                      View all <ChevronRight />
                    </a>
                  </div>
                  <Feed data={data} limit={4} />
                </section>
              </div>
            </div>
          )}
          {page === "Tasks" && <Tasks {...shared} initial={initial} />}
          {page === "Chat" && <Chat {...shared} />}
          {page === "Activity" && (
            <section className="panel">
              <h2>Recent events</h2>
              <p>
                Latest 200 events. Local delivery and Telegram confirmation are
                tracked separately.
              </p>
              <Feed data={data} />
            </section>
          )}
          {page === "Memory" && (
            <Notebook
              {...shared}
              initial={note}
              clear={() => setNote(undefined)}
              review={() => go("Approvals")}
            />
          )}
          {page === "Approvals" && <Approvals {...shared} />}
          {page === "Settings" && (
            <div className="grid">
              <section className="panel details">
                <h2>Local workspace</h2>
                <p>Browser timezone · {zone}</p>
                <p>Chat · Deterministic mock</p>
                <p>Delivery · Local activity log</p>
                <p>
                  Calls, calendar and cloud chat are off. The optional Gemini
                  test runs separately.
                </p>
                <h3>Gemini diagnostic</h3>
                <p>
                  {data.system.probe.attempts} local attempts today (Pacific
                  time)
                  {data.system.probe.tokens != null && (
                    <>
                      {" "}
                      · {data.system.probe.tokens} tokens reported across{" "}
                      {data.system.probe.reports} responses
                    </>
                  )}
                  <br />
                  {data.system.probe.last ? (
                    <>
                      Last result · {data.system.probe.last.model} ·{" "}
                      {data.system.probe.last.result.replaceAll("_", " ")} ·{" "}
                      {stamp(data.system.probe.last.started)}
                    </>
                  ) : (
                    "No diagnostic has run on this database."
                  )}
                </p>
                <h3>Private messaging</h3>
                <p>
                  Telegram ·{" "}
                  {data.system.bot_recent
                    ? data.system.bot_reminders
                      ? "Recent poll, private reminders enabled"
                      : "Recent poll, commands only"
                    : "No recent poll"}
                  <br />
                  Voice queries ·{" "}
                  {data.system.bot_voice_queries
                    ? "Local English queries enabled"
                    : "Off"}
                  {data.system.bot_last_poll && (
                    <>
                      <br />
                      Last successful poll {stamp(data.system.bot_last_poll)}
                    </>
                  )}
                  {data.system.unconfirmed_replies > 0 && (
                    <>
                      <br />
                      {data.system.unconfirmed_replies} unconfirmed replies.
                      Check Telegram before repeating a command.
                    </>
                  )}
                </p>
                <p>
                  Stop jobs pauses local reminders, cancels open approvals and
                  revokes pending Telegram reminders. Sends already in progress
                  may still arrive.
                </p>
                <a href="#memory">
                  <Database />
                  Manage or export memory
                </a>
              </section>
              <Health offline={offline} data={data} />
            </div>
          )}
          {page === "Devices" && (
            <Devices
              devices={data.devices}
              update={update}
              refresh={refresh}
              busy={shared.busy}
              paused={paused}
              offline={offline}
            />
          )}
          {page === "Missions" && (
            <section className="panel">
              <h2>Mission planning</h2>
              <div className="empty">
                <Layers />
                Multi-step missions are unavailable in this build.
                <a href="#tasks">
                  <CircleCheck />
                  Schedule a local task
                </a>
              </div>
            </section>
          )}
        </div>
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
