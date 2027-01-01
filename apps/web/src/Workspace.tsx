import { openRecall } from "./Cortex";
import { Delivery } from "./Planning";
import { Trace } from "./Daily";
import { useEffect, useState } from "react";
import {
  ArrowUp,
  CalendarClock,
  CircleCheck,
  Download,
  History,
  LockKeyhole,
  Pencil,
  Plus,
  Repeat2,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import {
  base,
  localDate,
  stamp,
  zone,
  utcFallback,
  type Update,
  type Task,
  type Snapshot,
  type Memory,
  type MemoryRequest,
} from "./api";

export type Common = { data: Snapshot; update: Update; busy: boolean };

export function Composer({ update, busy }: { update: Update; busy: boolean }) {
  const [message, set] = useState("");
  return (
    <form
      className="compose"
      onSubmit={async (e) => {
        e.preventDefault();
        if (
          message.trim() &&
          (await update("/conversations", "POST", {
            content: message.trim(),
            timezone: zone,
          }))
        ) {
          set("");
        }
      }}
    >
      <textarea
        aria-label="Message"
        placeholder="Ask about your day or set a reminder…"
        rows={2}
        maxLength={4000}
        required
        value={message}
        disabled={busy}
        onChange={(e) => set(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            e.currentTarget.form?.requestSubmit();
          }
        }}
      />
      <div className="composeRow">
        <span>Local mock</span>
        <button className="primary" disabled={busy || !message.trim()}>
          Send <ArrowUp size={16} />
        </button>
      </div>
    </form>
  );
}

function cadence(seconds: number) {
  const labels: Record<number, string> = {
    60: "Every minute",
    3600: "Hourly",
    86400: "Every 24 hours",
    604800: "Every 7 days",
  };
  return labels[seconds] || "Every " + seconds + " seconds";
}

export function Tasks({
  data,
  busy,
  update,
  edit,
  initial,
}: { edit?: (t: Task) => void; initial?: Task } & Common) {
  const [editing, set] = useState<Task | undefined>(initial);
  const [filter, filterBy] = useState("All");
  function begin(t: Task) {
    set(t);
  }
  const shown = data.tasks.filter((t) =>
    edit
      ? t.status === "pending"
      : filter === "All" ||
        (filter === "Recurring"
          ? t.interval_seconds && t.status === "pending"
          : t.status === filter.toLowerCase()),
  );
  const list = (
    <div>
      {!shown.length && (
        <div className="empty">
          <CalendarClock />
          <strong>{edit ? "Nothing scheduled" : "No reminders here"}</strong>
          {edit
            ? "Add a reminder or use the command box."
            : "Choose a time to schedule a reminder."}
        </div>
      )}
      {(edit ? shown.slice(0, 4) : shown).map((t) => (
        <article className="entry" key={t.id}>
          <div className="entryIcon">
            {t.status === "completed" ? (
              <CircleCheck />
            ) : t.interval_seconds ? (
              <Repeat2 />
            ) : (
              <CalendarClock />
            )}
          </div>
          <div className="grow">
            <strong dir="auto">{t.title}</strong>
            <p>
              {stamp(t.due)}{" "}
              {t.interval_seconds ? " · " + cadence(t.interval_seconds) : ""}
            </p>
            <small>
              {t.status}
              {t.notification && " · Telegram " + t.notification}
              {t.retry_at ? " · Retrying " + stamp(t.retry_at) : ""}
              {t.timezone !== zone ? " · Scheduled in " + t.timezone : ""}
            </small>
            <Trace id={t.id} />
            {!edit && <Delivery task={t} data={data} update={update} />}
          </div>
          {(t.notification === "pending" || t.notification === "review") && (
            <button
              className="danger"
              disabled={busy}
              onClick={() =>
                update("/tasks/" + t.id + "/notification", "DELETE")
              }
            >
              Revoke Telegram
            </button>
          )}
          {t.status === "pending" && (
            <div className="actions">
              <button
                onClick={() => (edit ? edit(t) : begin(t))}
                disabled={busy}
              >
                Reschedule
              </button>
              <button
                className="danger"
                onClick={async () => {
                  if (
                    (await update("/tasks/" + t.id, "DELETE")) &&
                    editing?.id === t.id
                  )
                    set(undefined);
                }}
                disabled={busy}
              >
                Cancel
              </button>
            </div>
          )}
        </article>
      ))}
    </div>
  );
  if (edit) return list;
  return (
    <div className="split">
      <section className="panel">
        <div className="between">
          <h2>Reminders</h2>
          <select
            aria-label="Filter reminders"
            value={filter}
            onChange={(e) => filterBy(e.target.value)}
          >
            {[
              "All",
              "Pending",
              "Recurring",
              "Completed",
              "Cancelled",
              "Failed",
            ].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </div>
        {list}
      </section>
      <section className="panel form">
        <h2>{editing ? "Edit reminder" : "New reminder"}</h2>
        <form
          key={editing?.id || "new"}
          onSubmit={async (e) => {
            e.preventDefault();
            const form = e.currentTarget;
            const fields = new FormData(form);
            const interval = Number(fields.get("repeat"));
            if (
              await update(
                editing ? "/tasks/" + editing.id : "/tasks",
                editing ? "PATCH" : "POST",
                {
                  title: fields.get("title"),
                  due: fields.get("due"),
                  timezone: zone,
                  interval_seconds: interval || null,
                },
              )
            ) {
              form.reset();
              set(undefined);
              filterBy("All");
            }
          }}
        >
          <label>
            Reminder title
            <input
              name="title"
              autoFocus={!!editing}
              required
              maxLength={300}
              defaultValue={editing?.title}
              placeholder="What should I remember?"
            />
          </label>
          <label>
            Local date and time
            <input
              name="due"
              type="datetime-local"
              step="1"
              required
              defaultValue={editing ? localDate(editing.due) : undefined}
            />
          </label>
          <small>
            {zone} · Local mock delivery
            {utcFallback()
              ? " · Browser and server clocks disagree. Enter times in UTC."
              : ""}
          </small>
          {(editing?.notification === "pending" ||
            editing?.notification === "review") && (
            <p>
              Saving changes revokes this Telegram reminder. Only the local
              reminder will run.
            </p>
          )}
          <label>
            Repeat
            <select name="repeat" defaultValue={editing?.interval_seconds || 0}>
              <option value="0">Once</option>
              {Array.from(
                new Set([
                  60,
                  3600,
                  86400,
                  604800,
                  ...(editing?.interval_seconds
                    ? [editing.interval_seconds]
                    : []),
                ]),
              ).map((v) => (
                <option key={v} value={v}>
                  {cadence(v)}
                </option>
              ))}
            </select>
          </label>
          <button className="primary" disabled={busy}>
            {editing ? (
              <>
                <Pencil />
                Save schedule
              </>
            ) : (
              <>
                <Plus />
                Create reminder
              </>
            )}
          </button>
          {editing && (
            <button type="button" onClick={() => set(undefined)}>
              Cancel edit
            </button>
          )}
        </form>
      </section>
    </div>
  );
}

export function Notebook({
  data,
  busy,
  update,
  review,
  initial,
  clear,
}: Common & {
  review: () => void;
  initial?: MemoryRequest;
  clear: () => void;
}) {
  const [editing, set] = useState<Memory>();
  const [exportStatus, setExportStatus] = useState("");
  useEffect(() => {
    const saved = () =>
      setExportStatus(
        "Export saved in Downloads/JARVIS. Keep this plaintext file private.",
      );
    const failed = () =>
      setExportStatus(
        "Export failed. Check that your Downloads folder exists and its JARVIS folder is private.",
      );
    window.addEventListener("jarvis-export-saved", saved);
    window.addEventListener("jarvis-export-failed", failed);
    return () => {
      window.removeEventListener("jarvis-export-saved", saved);
      window.removeEventListener("jarvis-export-failed", failed);
    };
  }, []);
  const draft = initial?.skill === "memory.propose" ? initial : undefined;
  const [query, search] = useState(
    initial?.skill === "memory.find" ? initial.query : "",
  );
  const project = data.threads.find((t) => t.id === data.thread)?.project;
  const matches = data.memory
    .filter(
      (m) => !m.archived && (!initial || !m.project || m.project === project),
    )
    .filter((m) =>
      (m.subject + " " + m.value)
        .toLocaleLowerCase()
        .includes(query.toLocaleLowerCase()),
    );
  return (
    <div className="split">
      <section className="panel">
        <div className="between">
          <h2>Saved facts</h2>
          <a
            href={base + "/memory/export"}
            onClick={() => setExportStatus("")}
            download
          >
            <Download />
            Export JSON
          </a>
        </div>
        {exportStatus && <p role="status">{exportStatus}</p>}
        <input
          aria-label="Search memory"
          type="search"
          placeholder="Search saved facts"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
        {initial && (
          <small>
            Chat context · {project ? project + " and global" : "Global only"}
          </small>
        )}
        {query && (
          <button onClick={() => openRecall(query)}>
            Recall with Cortex links
          </button>
        )}
        {!matches.length && (
          <div className="empty">
            <LockKeyhole />
            {query
              ? "No matches. Try a different search."
              : "Save a fact to keep it here on this device."}
          </div>
        )}
        {matches.map((m) => (
          <article className="memory" key={m.id}>
            <strong dir="auto">{m.subject}</strong>
            <p dir="auto">{m.value}</p>
            <small>
              {m.project || "Global"} · {m.source} · Updated {stamp(m.updated)}
              {m.expires ? " · Expires " + stamp(m.expires) : ""}
            </small>
            <div className="actions">
              <button
                disabled={busy}
                onClick={() => {
                  clear();
                  set(m);
                }}
              >
                <Pencil />
                Edit
              </button>
              <button
                className="danger"
                disabled={busy || data.system.paused}
                onClick={async () => {
                  if (await update("/memory/" + m.id, "DELETE")) review();
                }}
              >
                <Trash2 />
                Forget
              </button>
            </div>
          </article>
        ))}
      </section>
      <section className="panel form">
        <h2>
          {editing
            ? "Edit memory"
            : draft
              ? "Review memory draft"
              : "New memory"}
        </h2>
        <p>
          {draft
            ? "Nothing saved yet. Check the text and expiry. Leaving this page discards the draft."
            : "Stored locally. Keep credentials out of your notes."}
        </p>
        <form
          key={editing?.id || (draft ? "draft" : "new")}
          onSubmit={async (e) => {
            e.preventDefault();
            const form = e.currentTarget;
            const f = new FormData(form);
            const expiry = f.get("expiry");
            if (
              await update(
                editing ? "/memory/" + editing.id : "/memory",
                editing ? "PATCH" : "POST",
                {
                  thread: draft && data.thread ? data.thread : undefined,
                  subject: f.get("subject"),
                  source: editing?.source ?? (draft ? "owner chat" : "owner"),
                  value: f.get("value"),
                  expires: expiry
                    ? new Date(
                        String(expiry) + (utcFallback() ? "Z" : ""),
                      ).getTime() / 1000
                    : null,
                },
              )
            ) {
              form.reset();
              set(undefined);
              clear();
              search("");
            }
          }}
        >
          <label>
            Subject
            <input
              required
              autoFocus={!!editing}
              name="subject"
              maxLength={100}
              defaultValue={editing?.subject ?? draft?.subject}
            />
          </label>
          <label>
            Fact
            <textarea
              name="value"
              required
              rows={4}
              maxLength={2000}
              defaultValue={editing?.value ?? draft?.value}
            />
          </label>
          <label>
            Expires (optional)
            <input
              type="datetime-local"
              step="1"
              name="expiry"
              defaultValue={
                editing?.expires ? localDate(editing.expires) : undefined
              }
            />
          </label>
          <button className="primary" disabled={busy}>
            Save memory
          </button>
          {draft && (
            <button type="button" disabled={busy} onClick={clear}>
              Discard draft
            </button>
          )}
          {editing && (
            <button type="button" onClick={() => set(undefined)}>
              Cancel edit
            </button>
          )}
        </form>
      </section>
    </div>
  );
}

export function Approvals({ data, update, busy }: Common) {
  return (
    <section className="panel">
      <h2>Review requests</h2>
      {!data.approvals.length && (
        <div className="empty">
          <ShieldCheck />
          No pending approvals
        </div>
      )}
      {data.approvals.map((a) => (
        <article key={a.id} className="memory">
          <h3>Delete “{a.subject}” permanently?</h3>
          <p dir="auto">{a.value}</p>
          <p>
            This removes the saved fact from local memory. Any previous exports
            remain on disk.
          </p>
          <small>Expires {stamp(a.expires)}</small>
          <div className="actions">
            <button
              disabled={busy}
              onClick={() => update("/approvals/" + a.id + "/deny", "POST")}
            >
              Deny
            </button>
            <button
              className="danger"
              disabled={busy}
              onClick={() =>
                update("/approvals/" + a.id + "/approve", "POST", {
                  digest: a.digest,
                })
              }
            >
              Approve deletion
            </button>
          </div>
        </article>
      ))}
    </section>
  );
}

const actions: Record<string, string> = {
  "memory.propose": "Memory draft requested",
  "memory.find": "Memory search requested",
  "recovery.snapshot": "Backup prepared with jobs paused",
  "recovery.restored": "Restored local copy",
  "device.invited": "Device pairing code created",
  "device.claimed": "Device fingerprint ready for review",
  "device.paired": "Read-only device paired",
  "device.revoked": "Device access revoked",
  "device.online": "Device connected",
  "device.expired": "Device pairing expired",
  "telegram.accepted": "Owner command accepted",
  "telegram.reply_confirmed": "Telegram accepted the reply",
  "telegram.review": "Telegram reminder awaiting confirmation",
  "telegram.scheduled": "Telegram reminder scheduled",
  "telegram.expired": "Telegram reminder expired",
  "telegram.revoked": "Telegram reminder revoked",
  "telegram.attempted": "Telegram dispatch started",
  "telegram.unknown": "Telegram delivery unconfirmed",
  "telegram.confirmed": "Telegram accepted the reminder",
  "job.delivered": "Delivered locally · mock",
  "job.failed": "Delivery failed",
  "job.retry": "Retry scheduled",
  "job.claimed": "Worker claimed reminder",
  "task.created": "Reminder scheduled",
  "task.cancelled": "Reminder cancelled",
  "task.rescheduled": "Reminder updated",
  "memory.deleted": "Memory deleted",
  "memory.created": "Memory saved",
  "memory.updated": "Memory updated",
  "system.paused": "Jobs stopped",
  "system.resumed": "Jobs resumed",
  "approval.requested": "Approval requested",
  "approval.approve": "Deletion approved",
  "approval.deny": "Deletion denied",
  "approval.expired": "Approval expired",
  "response.complete": "Chat reply ready",
  "action.succeeded": "Local task created",
  "action.denied": "Action declined",
};
export function Feed({
  data,
  limit = 200,
}: {
  data: Snapshot;
  limit?: number;
}) {
  const tasks = new Map(data.tasks.map((t) => [t.id, t.title]));
  const jobs = new Map(data.jobs.map((j) => [j.id, j.task_id]));
  return (
    <div>
      {!data.events.length && (
        <div className="empty">
          <History />
          Your actions will appear here.
        </div>
      )}
      {[...data.events]
        .reverse()
        .slice(0, limit)
        .map((e) => {
          const name = tasks.get(jobs.get(e.object_id) || e.object_id);
          return (
            <article className="feed" key={e.id}>
              <i />
              <div>
                <div>{actions[e.type] || e.type}</div>
                {name && <p dir="auto">{name}</p>}
                <small>{stamp(e.created)}</small>
              </div>
            </article>
          );
        })}
    </div>
  );
}
