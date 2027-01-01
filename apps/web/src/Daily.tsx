import { useEffect, useRef, useState } from "react";
import { Bell, Clock3, Check, ClipboardPen, X } from "lucide-react";
import {
  api,
  RequestError,
  stamp,
  zone,
  utcFallback,
  type Snapshot,
} from "./api";
import type { Common } from "./Workspace";

export const mini = new URLSearchParams(location.search).get("mini");
function finish(open = false) {
  document.title = open ? "JARVIS_OPEN" : "JARVIS_DISMISS";
}
type Preview = { title: string; due: number; timezone: string };
export function Capture({ close }: { close: () => void }) {
  const [text, set] = useState("");
  const [note, mode] = useState(false);
  const [preview, see] = useState<Preview>();
  const [error, report] = useState("");
  const [busy, working] = useState(false);
  const id = useRef(crypto.randomUUID());
  const sending = useRef(false);
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (e.key === "Escape") close();
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [close]);
  async function save() {
    if (sending.current) return;
    sending.current = true;
    working(true);
    report("");
    try {
      if (!preview && !note) {
        see(
          await api<Preview>("/capture/preview", "POST", {
            content: text,
            timezone: zone,
          }),
        );
        return;
      }
      await api("/capture", "POST", {
        request_id: id.current,
        ...(note ? { title: text } : preview),
      });
      close();
    } catch (e) {
      report(
        e instanceof RequestError
          ? e.message
          : "Save unconfirmed. Check your inbox before retrying.",
      );
    } finally {
      working(false);
      sending.current = false;
    }
  }
  return (
    <form
      className="capture"
      onSubmit={(e) => {
        e.preventDefault();
        save();
      }}
    >
      <div className="between">
        <h2>Quick capture</h2>
        <button
          type="button"
          className="icon"
          aria-label="Close capture"
          onClick={close}
        >
          <X />
        </button>
      </div>
      <input
        autoFocus
        required
        maxLength={300}
        readOnly={busy}
        aria-label="Capture text"
        placeholder={
          note
            ? "Save a private note…"
            : "Remind me tomorrow at 09:00 to review notes"
        }
        value={text}
        onChange={(e) => {
          set(e.target.value);
          see(undefined);
          id.current = crypto.randomUUID();
        }}
      />
      {preview && (
        <p role="status">
          {preview.title} · {stamp(preview.due)} · {preview.timezone}
        </p>
      )}
      {error && <p role="alert">{error}</p>}
      <div className="between">
        <div className="actions">
          <button
            type="button"
            aria-pressed={!note}
            onClick={() => {
              mode(false);
              see(undefined);
            }}
          >
            <Clock3 />
            Reminder
          </button>
          <button
            type="button"
            aria-pressed={note}
            onClick={() => {
              mode(true);
              see(undefined);
              report("");
            }}
          >
            <ClipboardPen />
            Note
          </button>
        </div>
        <button className="primary" disabled={!text.trim() || busy}>
          {note ? "Save note" : preview ? "Save reminder" : "Preview time"}
        </button>
      </div>
    </form>
  );
}
export function QuickDialog({ close }: { close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  return (
    <dialog
      className="palette"
      ref={dialog}
      aria-label="Quick capture"
      onCancel={close}
    >
      <Capture close={close} />
    </dialog>
  );
}
export function announce(data: Snapshot) {
  const pending = data.inbox.filter((a) => !a.announced);
  if (
    !pending.length ||
    data.system.paused ||
    mini ||
    !("__TAURI_INTERNALS__" in window)
  )
    return;
  void Promise.allSettled(
    pending.map((a) =>
      api("/inbox/" + a.occurrence, "POST", {
        action: "announce",
        revision: a.revision,
      }),
    ),
  ).then((res) => {
    if (res.some((r) => r.status === "fulfilled")) {
      document.title = "JARVIS_ALERT";
      window.setTimeout(() => (document.title = "Jarvis"), 600);
    }
  });
}
export function InboxView({ data, busy, update }: Common) {
  const popup = mini === "inbox";
  const [dates, set] = useState<Record<string, string>>({});
  const entries = data.inbox;
  const [page, setPage] = useState(0);
  useEffect(() => {
    if (popup && !entries.length) finish();
  }, [entries.length, popup]);
  return (
    <section className={popup ? "capture" : "panel"}>
      <div className="between">
        <h2>
          {entries.length
            ? entries.length +
              " reminder" +
              (entries.length === 1 ? "" : "s") +
              " due"
            : "All caught up"}
        </h2>
        {popup && (
          <button onClick={() => finish()} aria-label="Hide reminders">
            <X />
          </button>
        )}
      </div>
      {popup && entries.length > 1 ? (
        <button className="primary" onClick={() => finish(true)}>
          Review together
        </button>
      ) : (
        entries.slice(page * 25, page * 25 + 25).map((a) => {
          const action = (kind: string, until?: number) =>
            update("/inbox/" + a.occurrence, "POST", {
              action: kind,
              revision: a.revision,
              until,
            });
          return (
            <article key={a.occurrence} className="memory">
              <h3>
                <Bell />
                {popup ? "Private reminder" : a.title}
              </h3>
              {!popup && (
                <small>
                  Due {stamp(a.due)} · {zone}{" "}
                  {a.revision > 0 ? " · Snoozed" : ""}
                </small>
              )}
              <div className="actions">
                <button
                  disabled={busy || data.system.paused}
                  onClick={() => action("done")}
                >
                  <Check />
                  Done
                </button>
                <button
                  disabled={busy || data.system.paused}
                  onClick={() => action("snooze")}
                >
                  Snooze 20 min
                </button>
                {popup ? (
                  <button onClick={() => finish(true)}>Open</button>
                ) : (
                  <button
                    disabled={busy || data.system.paused}
                    onClick={() => action("dismiss")}
                  >
                    Dismiss
                  </button>
                )}
              </div>
              {!popup && (
                <details>
                  <summary>Reschedule this occurrence</summary>
                  <form
                    className="actions"
                    onSubmit={(e) => {
                      e.preventDefault();
                      action(
                        "snooze",
                        new Date(
                          dates[a.occurrence] + (utcFallback() ? "Z" : ""),
                        ).getTime() / 1000,
                      );
                    }}
                  >
                    <label>
                      New time · {zone}
                      <input
                        required
                        type="datetime-local"
                        onChange={(e) =>
                          set({ ...dates, [a.occurrence]: e.target.value })
                        }
                      />
                    </label>
                    <button disabled={busy || data.system.paused}>Apply</button>
                  </form>
                </details>
              )}
            </article>
          );
        })
      )}
      {page > 0 && <button onClick={() => setPage(page - 1)}>Previous</button>}
      {entries.length > (page + 1) * 25 && (
        <button onClick={() => setPage(page + 1)}>Next</button>
      )}
      {!popup && (
        <p>
          Marking work done leaves future repeats unchanged. Dismissing a
          reminder only clears this inbox.
        </p>
      )}
    </section>
  );
}
type History = {
  zone: string;
  last_seen: number | null;
  paused: boolean;
  history: { type: string; created: number }[];
  runs: {
    status: string;
    attempts: number;
    due: number;
    delivery: number | null;
    state: string | null;
    phone: string | null;
  }[];
};
export function Trace({ id }: { id: string }) {
  const [trace, set] = useState<History>();
  const [failed, fail] = useState(false);
  return (
    <details
      onToggle={(e) => {
        if (e.currentTarget.open) {
          fail(false);
          api<History>("/trace/" + id)
            .then(set)
            .catch(() => fail(true));
        }
      }}
    >
      <summary>Delivery history</summary>
      {failed ? (
        "History unavailable"
      ) : trace ? (
        <>
          <p>
            Scheduled in {trace.zone} · Times shown in {zone}
            <br />
            Worker{" "}
            {trace.last_seen
              ? Date.now() / 1000 - trace.last_seen < 15
                ? "online"
                : "unconfirmed"
              : "unknown"}{" "}
            · Jobs {trace.paused ? "paused" : "enabled"}
            <br />
            Desktop receipt unknown
          </p>
          {trace.runs.map((o, i) => (
            <p key={i}>
              {stamp(o.due)} · {o.status} · {o.attempts} attempts ·{" "}
              {o.delivery
                ? "Local log " + stamp(o.delivery)
                : "No delivery recorded"}{" "}
              · {o.state || "No acknowledgement"} · Phone {o.phone || "off"}
            </p>
          ))}
          {trace.history.map((h, i) => (
            <small key={i}>
              {stamp(h.created)} · {h.type}
              <br />
            </small>
          ))}
        </>
      ) : (
        "Loading…"
      )}
    </details>
  );
}
export function Mini({
  shared,
  error,
}: {
  shared: Common | null;
  error: string;
}) {
  useEffect(() => {
    const close = () => finish();
    window.addEventListener("storage", close);
    return () => window.removeEventListener("storage", close);
  }, []);
  if (!shared)
    return (
      <main className="capture">
        <p>Unlock JARVIS to continue.</p>
        <button onClick={() => finish(true)}>Open JARVIS</button>
      </main>
    );
  return (
    <main>
      {mini === "capture" ? (
        <Capture close={() => finish()} />
      ) : (
        <InboxView {...shared} />
      )}
      {error && <p role="alert">{error}</p>}
    </main>
  );
}

export function ServiceControls({ data, update, busy }: Common) {
  const [confirm, ask] = useState(false);
  const [message, report] = useState("");
  if (!data.system.supervised) return null;
  return (
    <>
      {data.system.startup != null && (
        <button
          className="outline"
          disabled={busy}
          aria-pressed={data.system.startup}
          onClick={() =>
            update(
              data.system.startup ? "/desktop/disable" : "/desktop/enable",
              "POST",
            )
          }
        >
          Start at login · {data.system.startup ? "On" : "Off"}
        </button>
      )}
      {confirm ? (
        <div>
          <p>
            Local reminders will wait until the next launch. All clients will
            disconnect. Server work continues independently.
          </p>
          <button
            className="danger"
            disabled={busy}
            onClick={async () => {
              try {
                await api("/desktop/shutdown", "POST");
                report(
                  "Shutdown requested. Close the window and relaunch to reconnect.",
                );
              } catch {
                report("Shutdown unconfirmed.");
              }
              ask(false);
            }}
          >
            Confirm shutdown
          </button>
          <button onClick={() => ask(false)}>Keep running</button>
        </div>
      ) : (
        <button className="outline" onClick={() => ask(true)}>
          Shut down local API and worker
        </button>
      )}
      {message && <p role="status">{message}</p>}
    </>
  );
}
