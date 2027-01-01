import { useState, useEffect } from "react";
import { api, RequestError, stamp, type Snapshot } from "./api";
import type { Graph, Node } from "./NeuralMap";
import { Sharing } from "./Sharing";
import { summary } from "./Integrations";
import "./missions.css";
import { Composer, AgentRun, type AgentInfo } from "./Agent";

type Outline = { id: string; version: number; goal: string; state: string };
export type Mission = Outline & {
  agent?: AgentInfo;
  started: number;
  ended: number;
  done: number;
  total: number;
  percent: number | null;
  stale: boolean;
  kind: string;
  previous: { version: number; done: number; total: number }[];
  steps: {
    num: number;
    tool: string;
    source: string;
    revision: number;
    deps: number[];
    weight: number;
    criteria: string;
    state: string;
    started: number;
    ended: number;
    retry: number;
    attempts: number;
  }[];
  log: { version: number; num: number; action: string; at: number }[];
  result: {
    finding: string;
    evidence: {
      id: string;
      title: string;
      text: string;
      source: string;
      created: number;
      revision: number;
    }[];
  } | null;
};
const path = "/missions";
export function Missions({
  missionKey,
  data,
  now,
  offline,
}: {
  missionKey: { current: string };
  data: Snapshot;
  now: number;
  offline: boolean;
}) {
  const [projectMode, setProjectMode] = useState(true),
    [history, index] = useState<Outline[]>([]),
    [m, view] = useState<Mission>(),
    [items, set] = useState<Node[]>([]),
    [goal, type] = useState(""),
    [kind, choose] = useState("brief"),
    [sources, select] = useState<string[]>([]),
    [query, search] = useState(""),
    [error, report] = useState(""),
    [busy, wait] = useState(false),
    [share, preview] = useState(false),
    [replan, replace] = useState(false);
  useEffect(() => {
    if (missionKey.current) void run("open", missionKey.current);
  }, []);
  function show(next: Mission) {
    missionKey.current = next.id;
    view(next);
  }
  const latest = data.events.at(-1)?.id;
  useEffect(() => {
    let live = true;
    Promise.all([
      api<Outline[]>(path),
      api<Graph>("/cortex"),
      m ? api<Mission>(path + "/" + m.id) : undefined,
    ])
      .then(([list, g, current]) => {
        if (live) {
          index(list);
          set(g.nodes.filter((n) => !n.archived));
          if (current) view(current);
        }
      })
      .catch(() => {
        if (live) report("Local plans unavailable. Reconnect to refresh.");
      });
    return () => {
      live = false;
    };
  }, [latest, m?.id, m?.version, m?.state, offline, data.system.last_seen]);
  const byId = new Map(items.map((n) => [n.id, n]));
  const selected = (key: string) => byId.get(key);
  function clear() {
    missionKey.current = "";
    setProjectMode(true);
    view(undefined);
    select([]);
    type("");
    search("");
    replace(false);
    report("");
    preview(false);
  }
  async function run(action: string, id?: string) {
    wait(true);
    report("");
    try {
      const next = id
        ? await api<Mission>(path + "/" + id)
        : action === "plan"
          ? await api<Mission>(path, "POST", {
              goal,
              kind,
              sources,
              replace: replan ? m?.id : undefined,
              version: replan ? m?.version : undefined,
            })
          : await api<Mission>(path + "/" + m!.id, "POST", {
              action,
              approval: m!.agent?.approval,
              version: m!.version,
            });
      show(next);
      replace(false);
    } catch (e) {
      report(
        e instanceof RequestError
          ? e.message
          : "Refresh the plan to check its state.",
      );
    } finally {
      wait(false);
    }
  }
  const active = m?.steps.filter((s) => s.state === "running") || [];
  const blocked = m?.steps.filter((s) => s.state === "blocked").length;
  const ready = !offline && !busy;
  return (
    <section className="panel stack mission">
      <div className="between bar">
        <h2>Mission control</h2>
        <span>
          {data.system.worker_online ? "Worker online" : "Worker unavailable"} ·{" "}
          {summary(data.system.integration)}
        </span>
      </div>
      <div className="bar">
        <select
          aria-label="Mission history"
          value={m?.id || ""}
          disabled={busy}
          onChange={(e) => {
            clear();
            if (e.target.value) run("open", e.target.value);
          }}
        >
          <option value="">New mission</option>
          {history.map((row) => (
            <option key={row.id} value={row.id}>
              {row.state} · {row.goal}
            </option>
          ))}
        </select>
        {!m && (
          <div className="bar">
            <button
              aria-pressed={projectMode}
              onClick={() => setProjectMode(true)}
            >
              Project agent
            </button>
            <button
              aria-pressed={!projectMode}
              onClick={() => setProjectMode(false)}
            >
              Evidence plan
            </button>
          </div>
        )}
        {m && (
          <button disabled={busy} onClick={clear}>
            New mission
          </button>
        )}
      </div>
      {error && <p role="alert">{error}</p>}
      {!m && projectMode ? (
        <Composer {...{ items, data, show, ready, wait }} />
      ) : m?.agent ? (
        <AgentRun
          {...{
            m,
            info: m.agent,
            items,
            run,
            ready,
            now,
            paused: data.system.paused,
          }}
        />
      ) : !m || replan ? (
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault();
            run("plan");
          }}
        >
          {replan && (
            <p>
              Version {m!.version + 1} will start at zero. Previous progress
              stays in history. Review the revised scope before running.
            </p>
          )}
          <label>
            Mission goal
            <input
              value={goal}
              required
              maxLength={240}
              placeholder="What evidence do we have for the exhibition budget?"
              onChange={(e) => type(e.target.value)}
            />
          </label>
          <label>
            Local tool
            <select value={kind} onChange={(e) => choose(e.target.value)}>
              <option value="brief">Evidence brief · rank by goal terms</option>
              <option value="compare">Compare excerpts · shared words</option>
              <option value="timeline">Chronology · creation order</option>
            </select>
          </label>
          <input
            aria-label="Filter mission records"
            type="search"
            placeholder="Filter by project or title"
            value={query}
            onChange={(e) => search(e.target.value)}
          />
          <label>
            Choose evidence · {sources.length}/6
            <select
              value=""
              disabled={sources.length >= 6}
              onChange={(e) => select([...sources, e.target.value])}
            >
              <option value="" disabled>
                Select a local record…
              </option>
              {items
                .filter(
                  (n) =>
                    !sources.includes(n.id) &&
                    (n.subject + " " + (n.project || ""))
                      .toLowerCase()
                      .includes(query.toLowerCase()),
                )
                .slice(0, 150)
                .map((n) => (
                  <option key={n.id} value={n.id}>
                    {n.project || "Global"} · {n.subject} ·{" "}
                    {n.value.slice(0, 48)}
                  </option>
                ))}
            </select>
          </label>
          <div className="bar">
            {sources.map((k) => (
              <button
                key={k}
                type="button"
                onClick={() => select(sources.filter((x) => x !== k))}
              >
                {selected(k)?.subject || "Unavailable"} ×
              </button>
            ))}
          </div>
          <div className="bar">
            <button
              className="primary"
              disabled={!ready || sources.length < (kind === "compare" ? 2 : 1)}
            >
              Review local plan
            </button>
            {replan && (
              <button type="button" onClick={() => replace(false)}>
                Discard changes
              </button>
            )}
            {busy && <progress aria-label="Planning" />}
          </div>
        </form>
      ) : (
        <>
          <h3>{m.goal}</h3>
          <div className="between bar">
            <b role="status">
              Plan {m.version} · {m.state}{" "}
              {m.percent !== null && "· " + m.percent + "%"}
            </b>
            <span>
              {m.done}/{m.total} verified units ·{" "}
              {m.steps.filter((s) => s.state === "verified").length}/
              {m.steps.length} tasks
            </span>
          </div>
          <progress
            aria-label="Mission progress"
            value={m.percent ?? undefined}
            max={100}
          />
          <p>
            {active.length}/2 workers{" "}
            {active.map((s) => " · " + s.tool + " " + s.num)} · {blocked}{" "}
            blocked ·{" "}
            {m.started
              ? Math.max(0, Math.floor((m.ended || now) - m.started)) +
                "s elapsed"
              : "Awaiting approval"}
          </p>
          {m.stale && (
            <p role="alert">
              Evidence changed or expired. Historical progress shown. Replan to
              validate current records.
            </p>
          )}
          {m.steps.map((s) => (
            <div key={s.num} className="missionStep">
              <div>
                <strong>
                  {s.num} · {s.tool}
                  {s.source &&
                    " / " + (selected(s.source)?.subject || "Missing record")}
                </strong>
                <p>
                  {s.criteria}{" "}
                  {s.deps.length > 0 && "After " + s.deps.join(", ")}
                </p>
                <small>
                  {s.source && "Revision " + stamp(s.revision) + " · "}
                  {s.started ? stamp(s.started) : "Not started"}
                  {s.ended && " → " + stamp(s.ended)} · {s.attempts} attempts{" "}
                  {s.retry && " · retry " + stamp(s.retry)}
                </small>
              </div>
              <div>
                <b>{s.state}</b>
                <br />
                {s.state === "verified" ? "100%" : "0%"} ·{" "}
                {s.state === "verified" ? s.weight : 0}/{s.weight}
              </div>
            </div>
          ))}
          {m.state === "review" && (
            <p>
              Approve read-only local processing of these revisions. No network
              send or device actions.
            </p>
          )}
          <div className="bar">
            {["review", "paused"].includes(m.state) && (
              <button
                className="primary"
                disabled={!ready || m.stale || data.system.paused}
                onClick={() => run(m.state === "review" ? "approve" : "resume")}
              >
                {m.state === "review" ? "Approve local run" : "Resume mission"}
              </button>
            )}
            {m.state === "running" && (
              <button disabled={!ready} onClick={() => run("pause")}>
                Pause mission
              </button>
            )}
            {!["complete", "cancelled"].includes(m.state) && (
              <button disabled={!ready} onClick={() => run("cancel")}>
                Cancel mission
              </button>
            )}
            {!["running", "cancelled"].includes(m.state) && (
              <button
                disabled={!ready}
                onClick={() => {
                  type(m.goal);
                  choose(m.kind);
                  select(
                    m.steps.map((s) => s.source).filter((k) => !!selected(k)),
                  );
                  replace(true);
                }}
              >
                Replan
              </button>
            )}
          </div>
          {m.result && (
            <>
              <h3>Validated result</h3>
              <p>{m.result.finding}</p>
              {m.result.evidence.map((e, i) => (
                <div key={e.id}>
                  <b>
                    [{i + 1}] {e.title}
                  </b>{" "}
                  · {e.source} · {stamp(e.created)}
                  <p>{e.text}</p>
                </div>
              ))}
              <button disabled={!ready} onClick={() => preview(true)}>
                Review a one-time AI question
              </button>
              {share && (
                <Sharing
                  data={data}
                  text={m.goal}
                  scope={{
                    id: m.id,
                    version: m.version,
                    ids: m.result.evidence.map((e) => e.id),
                  }}
                  close={() => preview(false)}
                  sent={() => {
                    preview(false);
                    location.hash = "chat";
                  }}
                />
              )}
            </>
          )}
          {m.previous.map((plan) => (
            <small key={plan.version}>
              Earlier plan {plan.version} · {plan.done}/{plan.total} verified
              units
            </small>
          ))}
          <details>
            <summary>Audit history</summary>
            {m.log.map((l, i) => (
              <p key={i}>
                {stamp(l.at)} · v{l.version} {l.num && " · task " + l.num} ·{" "}
                {l.action}
              </p>
            ))}
          </details>
        </>
      )}
    </section>
  );
}
