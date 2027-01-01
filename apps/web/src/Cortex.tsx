import { useTalking, Talking } from "./Talking";
import { useEffect, useState, useRef, lazy, Suspense, useMemo } from "react";
import { Plus, Search, Pin, List, Network, ArrowRight } from "lucide-react";
import { api, stamp, localDate, RequestError, type Snapshot } from "./api";
import {
  NeuralMap,
  colors,
  edgeId,
  type Graph,
  type Edge,
  type Node,
} from "./NeuralMap";
import "./cortex.css";

import { activitySince, type Signal } from "./atlasActivity";
const Atlas = lazy(() => import("./Atlas"));
const memoryKinds = Object.keys(colors).slice(0, -2);
type Review = { review: Node; affected: string[] };
export type Recall = {
  origin?: string;
  citations: Node[];
  edges: Edge[];
  direct: string[];
};
const error = (e: unknown) =>
  e instanceof RequestError
    ? e.message
    : "Local memory unavailable. Reconnect to the PC and retry.";
const empty = {
  subject: "",
  value: "",
  source: "Owner",
  project: "",
  kind: "fact",
};
function Editor({
  initial,
  graph,
  close,
  saved,
}: {
  initial: Partial<Node>;
  graph: Graph;
  close: () => void;
  saved: (id: string, message: string) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [kind, choose] = useState(initial.kind || "fact"),
    [problem, report] = useState(""),
    [busy, wait] = useState(false);
  const [review, set] = useState<Review>();
  const form = useRef<HTMLFormElement>(null);
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  async function save(choice = "review") {
    const d = new FormData(form.current!);
    const value =
      d.get("value") ||
      (kind === "handoff"
        ? ["Changed", "Blocked", "Next"]
            .map((k) => k + " · " + d.get(k))
            .join("\n")
        : `Last contact · ${d.get("contact")}\nNext · ${d.get("next")}\nDraft · ${d.get("draft")}`);
    wait(true);
    report("");
    try {
      const res = await api<Review | { id: string; duplicate?: boolean }>(
        initial.id ? "/cortex/" + initial.id : "/cortex",
        initial.id ? "PUT" : "POST",
        {
          subject: d.get("subject"),
          value,
          project: d.get("project"),
          source: d.get("source"),
          kind,
          choice,
          tasks: d.getAll("tasks"),
          version: review?.review.updated || initial.updated,
          replace_id: review?.review.id,
        },
      );
      if ("review" in res) set(res);
      else
        saved(
          res.id,
          res.duplicate ? "Identical record already saved." : "Saved locally.",
        );
    } catch (e) {
      report(error(e));
    } finally {
      wait(false);
    }
  }
  return (
    <dialog className="recordForm" ref={dialog} onCancel={close}>
      <form
        ref={form}
        onChange={() => set(undefined)}
        onSubmit={(e) => {
          e.preventDefault();
          save();
        }}
      >
        <div className="between">
          <h2>{initial.id ? "Edit record" : "New record"}</h2>
          <button type="button" onClick={close}>
            Cancel
          </button>
        </div>
        <div className="bar">
          <label>
            Type
            <select value={kind} onChange={(e) => choose(e.target.value)}>
              {memoryKinds.map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </label>
          <label>
            Project
            <input
              name="project"
              list="projects"
              placeholder="Global"
              maxLength={80}
              defaultValue={initial.project || ""}
            />
          </label>
        </div>
        <label>
          Subject
          <input
            autoFocus
            required
            name="subject"
            maxLength={100}
            defaultValue={initial.subject}
          />
        </label>
        {initial.id || !["handoff", "lead"].includes(kind) ? (
          <label>
            Details
            <textarea
              required
              aria-label="Details"
              name="value"
              rows={4}
              maxLength={2000}
              defaultValue={initial.value}
            />
          </label>
        ) : kind === "handoff" ? (
          ["Changed", "Blocked", "Next"].map((k) => (
            <label key={k}>
              {k}
              <input name={k} required maxLength={600} />
            </label>
          ))
        ) : (
          <>
            <label>
              Last contact
              <input name="contact" type="date" required />
            </label>
            <label>
              Next step
              <input name="next" required maxLength={400} />
            </label>
            <label>
              Reply draft · stays local
              <textarea name="draft" maxLength={1200} />
            </label>
          </>
        )}
        <label>
          Source
          <input
            required
            name="source"
            maxLength={100}
            defaultValue={initial.source || "Owner"}
          />
        </label>
        {graph.nodes.some((n) => n.kind === "task") && (
          <details>
            <summary>Link tasks</summary>
            {graph.nodes
              .filter((n) => n.kind === "task")
              .map((t) => (
                <label key={t.id} className="bar">
                  <input type="checkbox" name="tasks" value={t.id} />
                  {t.subject}
                </label>
              ))}
          </details>
        )}
        {review ? (
          <div>
            <b>Same subject · {review.review.source}</b>
            <p>{review.review.value}</p>
            <p>
              Linked reminders stay unchanged ·{" "}
              {review.affected.join(", ") || "None"}
            </p>
            <div className="bar">
              {["replace", "keep"].map((c) => (
                <button
                  key={c}
                  type="button"
                  disabled={busy}
                  onClick={() => save(c)}
                >
                  {c === "replace" ? "Replace" : "Keep both"}
                </button>
              ))}
              <button type="button" onClick={close}>
                Ask later
              </button>
            </div>
          </div>
        ) : (
          <button disabled={busy} className="primary">
            Save record
          </button>
        )}
        {problem && <p role="alert">{problem}</p>}
      </form>
    </dialog>
  );
}

let sourceId = "";
export function openSources(id: string) {
  sourceId = id;
  location.hash = "cortex";
}
let recallDraft = "";
export function openRecall(q: string) {
  recallDraft = q;
  location.hash = "cortex";
}
export function Cortex({
  data,
  offline,
}: {
  data: Snapshot;
  offline: boolean;
}) {
  const [graph, set] = useState<Graph>({ nodes: [], edges: [] }),
    [loading, load] = useState(true),
    [revision, reload] = useState(0);
  const [query, type] = useState(""),
    [project, scope] = useState("*"),
    [kind, filter] = useState(""),
    [since, date] = useState(""),
    [archived, archive] = useState(false);
  const [atlas, setAtlas] = useState(true),
    [signals, signal] = useState<Signal[]>([]);
  const cursor = useRef(data.events.at(-1)?.id || 0);
  const [list, showList] = useState(false),
    [focused, focus] = useState(false),
    [semantic, concepts] = useState(true);
  const [id, select] = useState(""),
    [editor, edit] = useState<Partial<Node>>(),
    [answer, reply] = useState<Recall>();
  const [message, report] = useState(""),
    [days, interval] = useState(7),
    [flash, pulse] = useState(""),
    [limit, more] = useState(400);
  const event = [...data.events]
    .reverse()
    .find((e) =>
      /^(memory\.(created|updated|deleted)|mission\.|task\.|job\.|cortex\.|thread\.|response\.|delivery\.)/.test(
        e.type,
      ),
    );
  const tool = [...data.events]
    .reverse()
    .find((e) => e.type.startsWith("mission.tool."));
  const start = useRef(data.events.at(-1)?.id || 0);
  const seq = useRef(0);
  const talking = useTalking(
    data.system.local_voice,
    offline || data.system.paused,
    seq,
  );
  const currentThread = data.threads.find((t) => t.id === data.thread);
  useEffect(() => {
    if (sourceId) {
      const origin = sourceId;
      sourceId = "";
      const run = ++seq.current;
      api<Recall>("/cloud/sources/" + origin, "POST")
        .then((r) => {
          if (run !== seq.current) return;
          reply(r);
          select(origin);
          report(
            "Owner-selected context. Archived or deleted records are unavailable.",
          );
        })
        .catch((e) => report(error(e)));
    }
    const pending = recallDraft;
    recallDraft = "";
    if (pending) {
      type(pending);
      scope(currentThread?.project || "");
      void search(pending, currentThread?.project || "");
    }
  }, []);
  useEffect(() => {
    let live = true;
    api<Graph>("/cortex")
      .then((g) => {
        if (!live) return;
        const batch = activitySince(data.events, cursor.current, g);
        cursor.current = batch.cursor;
        signal(batch.signals);
        set(g);
        if (event && event.id > start.current) {
          start.current = event.id;
          if (/memory.(created|updated)|cortex.recalled/.test(event.type))
            pulse(event.object_id);
        }
        reply((prev) =>
          prev &&
          prev.citations.every((c) =>
            g.nodes.some((n) => n.id === c.id && n.updated === c.updated),
          ) &&
          prev.edges.every((e) =>
            g.edges.some((l) => edgeId(l) === edgeId(e) && l.confirmed),
          )
            ? prev
            : undefined,
        );
      })
      .catch((e) => {
        if (live) report(error(e));
      })
      .finally(() => {
        if (live) load(false);
      });
    return () => {
      live = false;
    };
  }, [event?.id, revision]);
  useEffect(() => {
    const t = setTimeout(() => pulse(""), 1600);
    return () => clearTimeout(t);
  }, [flash]);
  const projects = Array.from(
    new Set(
      [...graph.nodes, ...data.threads].flatMap((n) =>
        n.project ? [n.project] : [],
      ),
    ),
  );
  const inScope = useMemo(
    () =>
      graph.nodes.filter(
        (n) =>
          (project === "*" || !n.project || n.project === project) &&
          Boolean(n.archived) === archived,
      ),
    [graph, project, archived],
  );
  const mapped = new Map(inScope.map((n) => [n.id, n]));
  const current = mapped.get(id);
  const connections = graph.edges.filter(
    (e) =>
      mapped.has(e.src) && mapped.has(e.dst) && (e.src === id || e.dst === id),
  );
  const nearby = new Set([id, ...connections.flatMap((e) => [e.src, e.dst])]);
  const cited = useMemo(
      () => new Set(answer?.citations.map((n) => n.id)),
      [answer],
    ),
    used = useMemo(() => new Set(answer?.edges.map(edgeId)), [answer]);
  const filtered = useMemo(
    () =>
      inScope.filter(
        (n) =>
          (!focused || nearby.has(n.id)) &&
          (!kind || kind === n.kind) &&
          (!since || localDate(n.created).slice(0, 10) >= since) &&
          (!list ||
            (answer
              ? cited.has(n.id)
              : (n.subject + " " + n.value)
                  .toLowerCase()
                  .includes(query.toLowerCase()))),
      ),
    [inScope, focused, id, kind, since, list, query, answer],
  );
  const visible =
    atlas && !list
      ? filtered
      : filtered.length <= limit || list
        ? filtered.slice(0, limit)
        : [...filtered]
            .sort(
              (a, b) =>
                Number(cited.has(b.id) || b.id === id) -
                Number(cited.has(a.id) || a.id === id),
            )
            .slice(0, limit);
  const pin = (n: Node) => {
    select(n.id);
    focus(false);
  };
  const reset = () => {
    seq.current++;
    talking.reset();
    reply(undefined);
    report("");
    focus(false);
  };
  async function search(q = query, p = project, aloud = false) {
    talking.begin();
    const run = ++seq.current;
    try {
      const r = await api<Recall>("/recall", "POST", {
        query: q,
        project: p === "*" ? "" : p,
        all_projects: p === "*",
        semantic,
      });
      if (run !== seq.current) return;
      reply(r);
      filter("");
      date("");
      archive(false);
      focus(false);
      select(r.direct[0] || "");
      talking.end(aloud ? r.citations[0]?.value : undefined);
      report(r.direct.length ? "" : "No matching records.");
    } catch (e) {
      if (run === seq.current) {
        talking.failed();
        report(error(e));
      }
    }
  }
  async function change(path: string, body?: unknown, method = "POST") {
    try {
      const r = await api<{ suggested?: number }>(path, method, body);
      reset();
      reload((v) => v + 1);
      if (r.suggested !== undefined)
        report(r.suggested + " new suggestions. Review dashed links below.");
      if (method === "DELETE") location.hash = "approvals";
    } catch (e) {
      report(error(e));
    }
  }
  const mark = (changeSet: object) =>
    change("/cortex/" + id, changeSet, "PATCH");
  function linked(e: Edge, remove = false) {
    const { src, dst, relation } = e;
    change("/links", { src, dst, relation, remove });
  }
  const row = (n: Node, note?: string) => (
    <button
      key={n.id}
      className="result"
      aria-pressed={n.id === id}
      onClick={() => pin(n)}
    >
      <i style={{ background: colors[n.kind] }} />
      <span>
        {n.pinned ? "★ " : ""}
        {n.subject}
        <small>{note || n.value.slice(0, 90)}</small>
      </span>
    </button>
  );
  const proposals = graph.edges.filter(
    (e) => !e.confirmed && mapped.has(e.src) && mapped.has(e.dst),
  );
  return (
    <section className="cortex" aria-label="Local Cortex">
      <datalist id="projects">
        {projects.map((p) => (
          <option key={p}>{p}</option>
        ))}
      </datalist>
      <div className="brainPane">
        <form
          className="bar find"
          onSubmit={(e) => {
            e.preventDefault();
            search();
          }}
        >
          <input
            type="search"
            placeholder="Search local records…"
            aria-label="Search local records"
            value={query}
            maxLength={300}
            required
            onChange={(e) => {
              type(e.target.value);
              reset();
            }}
          />
          <button className="accent">
            <Search />
            Recall
          </button>
          <select
            aria-label="Project scope"
            value={project}
            onChange={(e) => {
              scope(e.target.value);
              select("");
              reset();
            }}
          >
            <option value="*">All projects</option>
            <option value="">Global only</option>
            {projects.map((p) => (
              <option key={p}>{p}</option>
            ))}
          </select>
          <button
            type="button"
            className="primary"
            onClick={() =>
              edit({ ...empty, project: project === "*" ? "" : project })
            }
          >
            <Plus />
            New
          </button>
        </form>
        <div className="bar layers">
          <button
            aria-pressed={atlas && !list}
            onClick={() => {
              showList(false);
              setAtlas(true);
            }}
          >
            3D
          </button>
          <button
            aria-pressed={!atlas && !list}
            onClick={() => {
              showList(false);
              setAtlas(false);
            }}
          >
            <Network />
            2D
          </button>
          <button aria-pressed={list} onClick={() => showList(true)}>
            <List />
            List
          </button>
          <select
            aria-label="Record type"
            value={kind}
            onChange={(e) => filter(e.target.value)}
          >
            <option value="">All types</option>
            {Object.keys(colors).map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
          <label className="bar">
            <input
              type="checkbox"
              checked={semantic}
              onChange={(e) => concepts(e.target.checked)}
            />
            Concepts
          </label>
          <label className="bar">
            <input
              type="checkbox"
              checked={archived}
              onChange={(e) => {
                archive(e.target.checked);
                reset();
              }}
            />
            Archived
          </label>
        </div>
        <Talking
          t={talking}
          query={query}
          read={() => search(query, project, true)}
        />
        {message && (
          <div role="status">
            {message}{" "}
            <button
              onClick={() => {
                report("");
                reload((v) => v + 1);
              }}
            >
              Refresh
            </button>
          </div>
        )}
        {tool && (
          <small role="status">
            Last verified mission step · {tool.type.split(".")[2]} ·{" "}
            {stamp(tool.created)}
          </small>
        )}
        {atlas && !list && !loading ? (
          <Suspense
            fallback={<div className="empty">Preparing the atlas…</div>}
          >
            <Atlas
              nodes={visible}
              edges={graph.edges}
              hits={cited}
              paths={used}
              selected={current?.id}
              pick={pin}
              activity={signals}
              links
              voice={talking.level}
              fallback={() => {
                setAtlas(false);
                report("WebGL unavailable. Switched to the 2D map.");
              }}
            />
          </Suspense>
        ) : !visible.length ? (
          <div className="empty">
            {loading
              ? "Opening local records…"
              : !graph.nodes.length
                ? "Save your first record to start the map."
                : "No records match these filters."}
          </div>
        ) : list ? (
          <div className="recordList">
            {visible.map((n) =>
              row(n, stamp(n.created) + " · " + n.value.slice(0, 100)),
            )}
          </div>
        ) : (
          <NeuralMap
            nodes={visible}
            edges={graph.edges}
            current={current}
            pick={pin}
            cited={cited}
            used={used}
            flash={flash}
          />
        )}
        <div className="bar legend">
          {Object.keys(colors)
            .filter((k) => visible.some((n) => n.kind === k))
            .map((k) => (
              <button key={k} onClick={() => filter(kind ? "" : k)}>
                <i style={{ background: colors[k] }} />
                {k}
              </button>
            ))}
        </div>
        <div className="bar timeline">
          <label className="bar">
            Since
            <input
              type="date"
              value={since}
              onChange={(e) => date(e.target.value)}
            />
          </label>
          <small>
            {visible.length} / {filtered.length} records
          </small>
          {visible.length < filtered.length && (
            <button
              onClick={() => {
                more(limit + 400);
                showList(true);
              }}
            >
              More in list
            </button>
          )}
          <button
            onClick={() => {
              type("Where was I?");
              search("Where was I?");
            }}
          >
            Where was I?
          </button>
        </div>
      </div>
      <div
        className="inspector"
        tabIndex={0}
        role="region"
        aria-label="Record inspector"
      >
        {answer && (
          <section>
            <div className="between">
              <h2>Local sources · {cited.size}</h2>
              <button
                onClick={() => {
                  reset();
                  type("");
                }}
              >
                Clear
              </button>
            </div>
            {answer.citations.map((n, i) =>
              row(
                n,
                `${answer.origin ? answer.edges[i].provenance + (n.updated > answer.edges[i].created ? " · changed since request" : "") : "[" + (i + 1) + "]"} ${n.source} · ${n.value.slice(0, 85)}`,
              ),
            )}
            <small>{used.size} confirmed links followed</small>
          </section>
        )}
        {current ? (
          <section key={id}>
            <div className="between">
              <small style={{ color: colors[current.kind] }}>
                {current.kind.toUpperCase()} / {current.project || "Global"}
              </small>
              <button
                onClick={() => {
                  select("");
                  focus(false);
                }}
              >
                Close
              </button>
            </div>
            <h2>{current.subject}</h2>
            <p>{current.value}</p>
            <small>
              Source · {current.source}
              <br />
              Revision · {stamp(current.updated)}
              <br />
              Confidence ·{" "}
              {current.kind === "conversation"
                ? "Unverified transcript"
                : "Recorded directly, unscored"}
            </small>
            <div className="bar">
              <button
                aria-pressed={!!current.pinned}
                onClick={() => mark({ pinned: !current.pinned })}
              >
                <Pin />
                {current.pinned ? "Unpin" : "Pin"}
              </button>
              <button onClick={() => mark({ archived: !current.archived })}>
                {archived ? "Restore" : "Archive"}
              </button>
              {memoryKinds.includes(current.kind) ? (
                <>
                  <button onClick={() => edit(current)}>Edit</button>
                  <button
                    onClick={() => change("/memory/" + id, undefined, "DELETE")}
                  >
                    Review deletion
                  </button>
                </>
              ) : current.kind === "task" ? (
                <a href="#tasks">Manage in Tasks</a>
              ) : (
                <button onClick={() => switchThread(current.thread || "")}>
                  Open thread
                </button>
              )}
              {current.project && (
                <button onClick={() => mark({ project: "" })}>
                  Make global
                </button>
              )}
            </div>
            {current.kind === "task" && (
              <form
                className="bar"
                onSubmit={(e) => {
                  e.preventDefault();
                  mark({
                    project: new FormData(e.currentTarget).get("project"),
                  });
                }}
              >
                <input
                  name="project"
                  defaultValue={current.project || ""}
                  list="projects"
                  placeholder="Global"
                  aria-label="Task project"
                  maxLength={80}
                />
                <button>Set project</button>
              </form>
            )}
            <div className="between">
              <h3>Connections · {connections.length}</h3>
              <button aria-pressed={focused} onClick={() => focus(!focused)}>
                Focus
              </button>
            </div>
            {connections.map((e) => (
              <div key={edgeId(e)} className="connection">
                {row(
                  mapped.get(e.src === id ? e.dst : e.src)!,
                  `${e.src === id ? "→" : "←"} ${e.relation} · ${e.confirmed ? "confirmed" : "inferred"}`,
                )}
                <small>
                  {e.provenance} · {stamp(e.created)}
                </small>
                <div className="bar">
                  {!e.confirmed && (
                    <button onClick={() => linked(e)}>Confirm link</button>
                  )}
                  <button onClick={() => linked(e, true)}>Remove link</button>
                </div>
              </div>
            ))}
            <form
              className="bar"
              onSubmit={(e) => {
                e.preventDefault();
                change("/links", {
                  src: id,
                  ...Object.fromEntries(new FormData(e.currentTarget)),
                });
              }}
            >
              <select name="relation" aria-label="Relation">
                {[
                  "related",
                  "about",
                  "depends on",
                  "cites",
                  "works with",
                  "supersedes",
                ].map((r) => (
                  <option key={r}>{r}</option>
                ))}
              </select>
              <select
                aria-label="Connect to"
                name="dst"
                required
                defaultValue=""
              >
                <option value="">Select record</option>
                {inScope
                  .filter((n) => n.id !== id)
                  .map((n) => (
                    <option value={n.id} key={n.id}>
                      {n.subject} · {n.value.slice(0, 35)}
                    </option>
                  ))}
              </select>
              <button>
                Link
                <ArrowRight />
              </button>
            </form>
          </section>
        ) : (
          <section>
            <small>ON THIS PC</small>
            <h2>
              {project === "*" ? "All projects" : project || "Global memory"}
            </h2>
            <p>
              {inScope.length} records ·{" "}
              {inScope.filter((n) => !n.project).length} global
            </p>
            <small>
              Project searches include global records. Choose a project to
              preview its context.
            </small>
            <h3>Recently updated</h3>
            {inScope.slice(0, 5).map((n) => row(n))}
          </section>
        )}
        <section>
          <div className="between">
            <h3>Suggestions · {proposals.length}</h3>
            <button onClick={() => change("/consolidate")}>Find links</button>
          </div>
          <small>Dashed links are suggestions. Review each before use.</small>
          {proposals.map((e) => (
            <button
              className="result"
              key={edgeId(e)}
              onClick={() => pin(mapped.get(e.src)!)}
            >
              {mapped.get(e.src)!.subject} · {e.relation} ·{" "}
              {mapped.get(e.dst)!.subject}
            </button>
          ))}
        </section>
        <section>
          <h3>Follow-ups</h3>
          <label>
            Days since contact
            <input
              type="number"
              min="0"
              value={days}
              onChange={(e) => interval(+e.target.value)}
            />
          </label>
          {inScope
            .filter(
              (n) =>
                n.kind === "lead" &&
                Date.parse(n.value.split("\n")[0].split(" · ")[1]) <=
                  Date.now() - days * 86400000,
            )
            .map((n) => row(n))}
          <button
            onClick={() =>
              edit({
                ...empty,
                kind: "lead",
                project: project === "*" ? "" : project,
              })
            }
          >
            Add lead
          </button>
        </section>
      </div>
      {editor && (
        <Editor
          graph={graph}
          initial={editor}
          close={() => edit(undefined)}
          saved={(key, msg) => {
            reset();
            edit(undefined);
            report(msg);
            select(key);
            scope("*");
            archive(false);
            date("");
            filter("");
            type("");
            reload((v) => v + 1);
          }}
        />
      )}
    </section>
  );
}
export function switchThread(id: string) {
  sessionStorage.setItem("thread", id);
  location.hash = "chat";
  location.reload();
}
export function Threads({ data }: { data: Snapshot }) {
  const [newThread, create] = useState(false),
    [review, see] = useState<{
      digest: string;
      name: string;
      count: number;
      memories: number;
    }>(),
    [problem, report] = useState("");
  const path = "/threads/" + data.thread;
  async function run(f: () => Promise<void>) {
    try {
      await f();
    } catch (e) {
      report(error(e));
    }
  }
  return (
    <div className="threadBar bar">
      <select
        aria-label="Conversation thread"
        value={data.thread}
        onChange={(e) => switchThread(e.target.value)}
      >
        <option value="">Main conversation</option>
        {data.threads.map((t) => (
          <option key={t.id} value={t.id}>
            {t.name} {t.project && "· " + t.project}
          </option>
        ))}
      </select>
      <button onClick={() => create(!newThread)}>New thread</button>
      {data.thread && (
        <button onClick={() => run(async () => see(await api(path)))}>
          Review deletion
        </button>
      )}
      <a href="#cortex">Browse records</a>
      {newThread && (
        <form
          className="bar"
          onSubmit={(e) => {
            e.preventDefault();
            const body = Object.fromEntries(new FormData(e.currentTarget));
            run(async () =>
              switchThread(
                (await api<{ id: string }>("/threads", "POST", body)).id,
              ),
            );
          }}
        >
          <input
            name="name"
            required
            aria-label="Thread name"
            placeholder="Thread name"
            maxLength={80}
          />
          <input
            name="project"
            aria-label="Thread project"
            placeholder="Project (optional)"
            maxLength={80}
          />
          <button>Create thread</button>
        </form>
      )}
      {review && (
        <div>
          Delete {review.count} messages and their links from {review.name}? All{" "}
          {review.memories} saved memories remain.{" "}
          <button
            onClick={() =>
              run(async () => {
                await api(path, "DELETE", { digest: review.digest });
                switchThread("");
              })
            }
          >
            Delete thread
          </button>
          <button onClick={() => see(undefined)}>Cancel</button>
        </div>
      )}
      {problem && <p role="alert">{problem}</p>}
    </div>
  );
}
