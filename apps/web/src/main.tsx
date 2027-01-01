import { Missions } from "./Missions";
import { Integrations, summary, Usage } from "./Integrations";
import { ServiceControls } from "./Daily";
import { Brief, Rehearsal } from "./Planning";
import { Cortex } from "./Cortex";
import { Brain } from "lucide-react";
import {
  useEffect,
  useLayoutEffect,
  useState,
  useRef,
  useCallback,
} from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ArrowRight,
  LockKeyhole,
  CalendarClock,
  CheckCheck,
  ChevronRight,
  CircleCheck,
  CloudOff,
  Database,
  HardDrive,
  Inbox,
  Laptop,
  Layers,
  LayoutGrid,
  ListChecks,
  LogOut,
  Menu,
  MessageSquare,
  Monitor,
  PanelLeft,
  PanelRight,
  Pause,
  Play,
  Plus,
  Radio,
  Search,
  Server,
  Settings,
  ShieldCheck,
  Square,
  X,
  Keyboard,
  Headphones,
  TextCursorInput,
} from "lucide-react";
import {
  api,
  base,
  RequestError,
  snapshot,
  stamp,
  zone,
  utcFallback,
  type Snapshot,
  type MemoryRequest,
  type Task,
  type Update,
} from "./api";
import { Tasks, Approvals, Notebook, Feed, Composer } from "./Workspace";
import { Devices } from "./Devices";
import { Commands, type Command } from "./Commands";
import { Conversation } from "./Conversation";
import { Orb } from "./Orb";
import "@fontsource-variable/inter";
import "./style.css";
import { QuickDialog, announce, InboxView, mini, Mini } from "./Daily";

const pages = {
  Chat: MessageSquare,
  Overview: LayoutGrid,
  Tasks: ListChecks,
  Memory: Database,
  Activity,
  Approvals: ShieldCheck,
  Missions: Layers,
  Devices: Monitor,
  Settings,
  Inbox,
  Cortex: Brain,
};
type Page = keyof typeof pages;
const names = Object.keys(pages) as Page[];
function route(): Page {
  return (
    names.find((k) => k.toLowerCase() === location.hash.slice(1)) || "Chat"
  );
}
function go(p: Page) {
  location.hash = p.toLowerCase();
}

function Brand() {
  return (
    <div className="brand">
      <img src="/jarvis.svg" alt="" />
      JARVIS
    </div>
  );
}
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
      <Brand />
      <section>
        <Orb state={offline || error ? "error" : busy ? "thinking" : "idle"} />
        <div>
          <h1>Sign in to JARVIS</h1>
          <p>Enter your workspace password to continue.</p>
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

function Context({ data, now }: { data: Snapshot; now: Date }) {
  // Build the civil week in UTC to avoid transitions at local midnight.
  const start = utcFallback()
    ? new Date(now)
    : new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()));
  start.setUTCDate(start.getUTCDate() - ((start.getUTCDay() + 6) % 7));
  const pending = data.tasks
    .filter((t) => t.status === "pending")
    .sort((a, b) => a.due - b.due);
  return (
    <aside aria-label="Context" className="context">
      <header>
        <h2>Today</h2>
        <time>
          {now.toLocaleDateString("en-GB", {
            timeZone: zone,
            day: "numeric",
            month: "short",
            year: "numeric",
          })}
        </time>
      </header>
      <div className="week" aria-label="Current week">
        {Array.from({ length: 7 }, (_, i) => {
          const d = new Date(start);
          d.setUTCDate(start.getUTCDate() + i);
          const date = d.toISOString().slice(0, 10);
          const scheduled = pending.some(
            (t) =>
              new Date(t.due * 1000).toLocaleDateString("sv-SE", {
                timeZone: zone,
              }) === date,
          );
          return (
            <div
              key={i}
              aria-current={
                now.toLocaleDateString("sv-SE", { timeZone: zone }) === date
                  ? "date"
                  : undefined
              }
              className={scheduled ? "scheduled" : ""}
            >
              <small>
                {d.toLocaleDateString("en-GB", {
                  weekday: "narrow",
                  timeZone: "UTC",
                })}
              </small>
              <span>{d.getUTCDate()}</span>
            </div>
          );
        })}
      </div>
      <section>
        <div className="between">
          <h3>
            <CalendarClock />
            Upcoming
          </h3>
          <a href="#tasks" aria-label="Open reminders">
            <ChevronRight />
          </a>
        </div>
        {pending.length ? (
          pending.slice(0, 3).map((t) => (
            <a key={t.id} className="upcoming" href="#tasks">
              <strong dir="auto">{t.title}</strong>
              <small>
                {new Date(t.due * 1000).toLocaleString("en-GB", {
                  timeZone: zone,
                  day: "numeric",
                  month: "short",
                  hour: "2-digit",
                  minute: "2-digit",
                })}
              </small>
            </a>
          ))
        ) : (
          <div className="clear">
            <CheckCheck />
            No pending reminders
          </div>
        )}
      </section>
      <section>
        <div className="between">
          <h3>
            <Inbox />
            Approvals
          </h3>
          <a href="#approvals" aria-label="Review approvals">
            <ChevronRight />
          </a>
        </div>
        {data.approvals.length ? (
          <a className="accent" href="#approvals">
            {data.approvals.length} awaiting review
          </a>
        ) : (
          <div className="clear">
            <CircleCheck />
            All caught up
          </div>
        )}
      </section>
      <section>
        <div className="between">
          <h3>
            <Activity />
            Recent activity
          </h3>
          <a href="#activity" aria-label="Open activity">
            <ChevronRight />
          </a>
        </div>
        <Feed data={data} limit={4} />
      </section>
    </aside>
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
        title={key}
        href={"#" + key.toLowerCase()}
        aria-current={key === page ? "page" : undefined}
        onClick={() => show(false)}
      >
        <Icon />
        <span>{key}</span>
        {key === "Approvals" && data.approvals.length > 0 && (
          <b> {data.approvals.length}</b>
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
      <nav aria-label="Workspace" className="desktop">
        <small>Workspace</small>
        {names.slice(0, 4).map(item)}
        {item("Cortex")}
        <small>Operations</small>
        {names.slice(4, 8).map(item)}
        {item("Inbox")}
        <div className="foot">
          {item("Settings")}
          <button title="Sign out" aria-label="Sign out" onClick={signOut}>
            <LogOut />
            <span>Sign out</span>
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
            <button title="Sign out" aria-label="Sign out" onClick={signOut}>
              <LogOut />
              Sign out
            </button>
          </div>
        )}
      </nav>
    </aside>
  );
}

function usePreference(key: string) {
  const [value, set] = useState(() => {
    try {
      return localStorage.getItem(key) === "1";
    } catch {
      return false;
    }
  });
  function toggle() {
    try {
      localStorage.setItem(key, value ? "0" : "1");
    } catch {
      /* Private sessions may disable storage. */
    }
    set(!value);
  }
  return [value, toggle] as const;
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
  const [compact, toggleRail] = usePreference("jarvis.rail");
  const [hidden, toggleContext] = usePreference("jarvis.context");
  const [locked, lock] = useState(localStorage.getItem("jarvis.lock") === "1");
  const [capture, quick] = useState(false);
  function protect() {
    localStorage.setItem("jarvis.lock", "1");
    lock(true);
    signOut();
    void api("/lock", "POST").catch(() => {});
  }
  const [setup, configure] = useState(false);
  const [palette, show] = useState(false);
  const [thinking, think] = useState(false);
  const revision = useRef(0);
  const missionKey = useRef("");
  const signOut = useCallback(() => {
    missionKey.current = "";
    revision.current++;
    configure(false);
    set(null);
    quick(false);
    setNote(undefined);
    alert("");
    edit(undefined);
    disconnected(false);
    show(false);
    go("Chat");
  }, []);
  const refresh = useCallback(async () => {
    const seq = ++revision.current;
    try {
      const next = await snapshot();
      if (seq === revision.current) {
        set(next);
        if (localStorage.getItem("jarvis.lock") !== "1") announce(next);
        disconnected(false);
      }
    } catch (e) {
      if (seq !== revision.current) return;
      if (e instanceof RequestError && e.status === 401) signOut();
      else if (e instanceof RequestError && e.status === 423) {
        lock(true);
        signOut();
      } else disconnected(true);
    } finally {
      load(false);
    }
  }, [signOut]);
  useEffect(() => {
    refresh();
    function sync(e: StorageEvent) {
      if (e.key === "jarvis.lock" && e.newValue === "1") {
        signOut();
        lock(true);
      }
    }
    window.addEventListener("storage", sync);
    function change() {
      const next = route();
      select(next);
      if (next !== "Tasks") edit(undefined);
      if (next !== "Memory") setNote(undefined);
      alert("");
      show(false);
    }
    window.addEventListener("hashchange", change);
    return () => {
      window.removeEventListener("hashchange", change);
      window.removeEventListener("storage", sync);
    };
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
    think(path === "/conversations");
    try {
      const response = await api<{ memory?: MemoryRequest }>(
        path,
        method,
        path === "/conversations" && data?.thread
          ? { ...(body as object), thread: data.thread }
          : body,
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
      think(false);
    }
  };

  useLayoutEffect(() => {
    if (!signed) return;
    heading.current?.focus({ preventScroll: true });
    document.querySelector(".body")?.scrollTo(0, 0);
  }, [page, signed]);

  function focusMessage() {
    if (page === "Chat")
      document.querySelector<HTMLTextAreaElement>(".compose textarea")?.focus();
    else go("Chat");
  }
  const commands: Command[] = [
    {
      label: page === "Chat" ? "Focus message" : "Open chat",
      icon: TextCursorInput,
      keys: "Ctrl + /",
      run: focusMessage,
    },
    { label: "Set a reminder", icon: CalendarClock, run: () => go("Tasks") },
    { label: "Save a fact", icon: Database, run: () => go("Memory") },
    {
      label: "Quick capture",
      icon: Plus,
      keys: "Ctrl + J",
      run: () => quick(true),
    },
    {
      label: "Presentation lock",
      icon: LockKeyhole,
      keys: "Ctrl + Shift + L",
      run: protect,
    },
    ...names.map((p, i) => ({
      label: "Go to " + p,
      icon: pages[p],
      keys: i < 9 ? "Ctrl + " + (i + 1) : undefined,
      run: () => go(p),
    })),
    {
      label: "Toggle navigation",
      icon: PanelLeft,
      keys: "Ctrl + B",
      run: toggleRail,
    },
    {
      label: "Toggle chat context",
      icon: PanelRight,
      keys: "Ctrl + I",
      run: toggleContext,
    },
  ];
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (signed && e.ctrlKey && e.shiftKey && e.key.toLowerCase() === "l") {
        e.preventDefault();
        protect();
        return;
      }
      if (capture || setup || data?.system.integration.state === "first")
        return;
      if (
        !signed ||
        e.isComposing ||
        e.altKey ||
        e.shiftKey ||
        (!e.ctrlKey && !e.metaKey)
      )
        return;
      const letter = e.key.toLowerCase();
      if (letter === "j" && !palette) {
        e.preventDefault();
        quick(true);
        return;
      }
      if (letter === "k") {
        e.preventDefault();
        show(!palette);
        return;
      }
      if (palette) return;
      if (letter === "b") {
        e.preventDefault();
        toggleRail();
      } else if (letter === "i") {
        e.preventDefault();
        toggleContext();
      } else if (letter === "/") {
        e.preventDefault();
        focusMessage();
      } else if (/^[1-9]$/.test(letter)) {
        e.preventDefault();
        go(names[Number(letter) - 1]);
      }
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  });
  if (loading)
    return <main className="loading">Connecting to the local API…</main>;
  if (mini)
    return (
      <Mini
        shared={
          data && !locked ? { data, update, busy: busy || offline } : null
        }
        error={error}
      />
    );
  if (locked || !data)
    return (
      <>
        {locked && (
          <button
            className="stop lockStop"
            onClick={async () => {
              try {
                await api("/stop", "POST");
                alert("Jobs stopped");
              } catch {
                alert("Stop unconfirmed. Check the service.");
              }
            }}
          >
            Stop jobs {error}
          </button>
        )}
        <SignIn
          offline={offline && !locked}
          onLogin={async () => {
            localStorage.removeItem("jarvis.lock");
            lock(false);
            await refresh();
          }}
        />
      </>
    );
  const shared = { data, update, busy: busy || offline };
  const pending = data.tasks.filter((t) => t.status === "pending").length;
  const paused = data.system.paused;
  const context = page === "Chat" && !hidden;
  return (
    <div
      className={
        "shell" + (compact ? " compact" : "") + (context ? " withContext" : "")
      }
    >
      {(setup || data.system.integration.state === "first") && (
        <Integrations
          initial={data.system.integration}
          close={() => {
            configure(false);
            void refresh();
          }}
          logout={() => void update("/auth/logout", "POST")}
        />
      )}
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
      <header className="titlebar">
        <div>
          <Brand />
          <button
            className="icon railToggle"
            title="Toggle navigation · Ctrl+B"
            aria-label="Toggle navigation"
            aria-pressed={compact}
            onClick={toggleRail}
          >
            <PanelLeft />
          </button>
        </div>
        <button
          className="search"
          aria-keyshortcuts="Control+k"
          onClick={() => show(true)}
        >
          <Search />
          <span>Find a command</span>
          <kbd aria-hidden="true">Ctrl K</kbd>
        </button>
        <div>
          <button
            disabled={busy || offline}
            className={paused ? "resume" : "stop"}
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
          {page === "Chat" && (
            <button
              className="icon contextToggle"
              aria-label="Toggle context"
              title="Toggle context · Ctrl+I"
              aria-pressed={context}
              onClick={toggleContext}
            >
              <PanelRight />
            </button>
          )}
        </div>
      </header>
      <Navigation
        data={data}
        signOut={() => update("/auth/logout", "POST")}
        page={page}
      />
      <main id="workspace">
        <header className="pageTitle">
          <h1 tabIndex={-1} ref={heading}>
            {page}
          </h1>
          {page === "Chat" && <span className="model">Local mock</span>}
          {data.inbox.length > 0 && (
            <button className="accent inboxCount" onClick={() => go("Inbox")}>
              <Inbox />
              {data.inbox.length}
            </button>
          )}
          <div className="grow" />
          <button
            className="icon"
            aria-label="Quick capture"
            title="Quick capture · Ctrl+J"
            onClick={() => quick(true)}
          >
            <Plus />
          </button>
          <button
            className="icon"
            aria-label="Presentation lock"
            title="Presentation lock · Ctrl+Shift+L"
            onClick={protect}
          >
            <LockKeyhole />
          </button>
          <button
            className="icon keys"
            aria-label="Keyboard shortcuts"
            title="Keyboard shortcuts"
            onClick={() => show(true)}
          >
            <Keyboard />
          </button>
        </header>
        <div className="alerts">
          {offline && (
            <p role="alert">
              Offline. Showing the last saved view. Live PC memory and server
              sync unavailable. <button onClick={refresh}>Retry</button>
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
        </div>
        {page === "Chat" ? (
          <Conversation
            {...shared}
            openCommands={() => show(true)}
            offline={offline}
            failed={!!error}
            thinking={thinking}
          />
        ) : page === "Cortex" ? (
          <Cortex data={data} offline={offline} />
        ) : (
          <div
            className="body"
            tabIndex={0}
            role="region"
            aria-label={page + " workspace"}
          >
            {page === "Overview" && (
              <div className="grid">
                <div className="stack">
                  <section className="panel">
                    <h2>
                      {now.toLocaleDateString("en-GB", {
                        timeZone: zone,
                        weekday: "long",
                        day: "numeric",
                        month: "long",
                      })}
                    </h2>
                    <p>
                      Try “List tasks”, “System status” or “Remember Course:
                      Physics”. Review memory drafts before saving.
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
                  <Brief data={data} />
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
            {page === "Inbox" && <InboxView {...shared} />}
            {page === "Tasks" && <Tasks {...shared} initial={initial} />}

            {page === "Activity" && (
              <section className="panel">
                <h2>Recent events</h2>
                <p>
                  Latest 200 events. Local delivery and Telegram confirmation
                  are tracked separately.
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
                  <h2>Integrations</h2>
                  <p>{summary(data.system.integration)}</p>
                  <Usage config={data.system.integration} />
                  <button onClick={() => configure(true)}>
                    Manage integrations
                  </button>
                  <h2>Local workspace</h2>
                  <p>Workspace timezone · {zone}</p>
                  <p>Chat · Deterministic mock</p>
                  <p>
                    Delivery · This PC{" "}
                    {data.system.scheduler &&
                      " / optional scheduler " + data.system.scheduler}
                  </p>
                  <p>
                    Calls and calendar are disconnected. Cloud answers require
                    an explicit preview. Run the Gemini test in Integrations.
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
                    revokes pending Telegram reminders. Sends already in
                    progress may still arrive.
                  </p>
                  <a href="#memory">
                    <Database />
                    Manage or export memory
                  </a>
                </section>
                <div className="stack">
                  <Health offline={offline} data={data} />
                  <section className="panel details">
                    <h2>Desktop</h2>
                    <ServiceControls {...shared} />
                    <p>
                      Ctrl + K opens commands. Ctrl + Alt + J shows the native
                      window where supported. Closing it quits the app unless
                      you enable Close to tray. The API and worker run
                      separately. Ctrl + Alt + Space opens Quick Capture. Ctrl +
                      Shift + L locks this workspace.
                    </p>
                    <button
                      className="outline"
                      aria-pressed={compact}
                      onClick={toggleRail}
                    >
                      Compact navigation · {compact ? "On" : "Off"}
                    </button>
                    <button
                      className="outline"
                      aria-pressed={!hidden}
                      onClick={toggleContext}
                    >
                      Chat context · {hidden ? "Off" : "On"}
                    </button>
                    <h3>
                      <Headphones /> Voice
                    </h3>
                    <p>
                      {data.system.local_voice
                        ? "Microphone queries enabled. Use the mic for “system status”, “list tasks” or “help me”. Up to ten seconds of audio go to this API."
                        : "Mic off. Start the backend with make run-voice to enable three read-only English queries."}{" "}
                      Playback requires a local English system voice.
                    </p>
                    <h3>
                      <HardDrive /> Backup and restore
                    </h3>
                    <p>
                      In the project terminal use <code>make backup</code>. Stop
                      the API, worker and bot before <code>make restore</code>.
                      Keep backups private.
                    </p>
                  </section>
                </div>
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
              <div className="stack">
                <Missions
                  missionKey={missionKey}
                  data={data}
                  now={now.getTime() / 1000}
                  offline={offline}
                />
                <Rehearsal />
              </div>
            )}
          </div>
        )}
      </main>
      {context && <Context data={data} now={now} />}
      <footer className="status">
        <span className={offline ? "warn" : "ok"}>
          <i />
          {offline ? "Offline" : "Connected"}
        </span>
        <span className="worker">
          <Radio />
          Worker{" "}
          <span>
            {offline
              ? "Unknown"
              : data.system.worker_online
                ? "Online"
                : "Unconfirmed"}
          </span>
        </span>
        <div className="grow" />
        <span>
          <CloudOff />
          Local by default
        </span>
        <time
          title={
            utcFallback()
              ? "Browser and server time zone rules differ. Using UTC for this session."
              : zone
          }
        >
          {utcFallback() ? "UTC " : ""}
          {now.toLocaleTimeString("en-GB", {
            timeZone: zone,
            hour: "2-digit",
            minute: "2-digit",
          })}
        </time>
      </footer>
      {capture && (
        <QuickDialog
          close={() => {
            quick(false);
            refresh();
          }}
        />
      )}
      {palette && <Commands items={commands} close={() => show(false)} />}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
