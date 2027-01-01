import { useEffect, useState } from "react";
import {
  Check,
  FileCheck2,
  FolderOpen,
  ShieldCheck,
  Waypoints,
} from "lucide-react";
import { api, RequestError, stamp, type Snapshot } from "./api";
import type { Mission } from "./Missions";
import type { Node } from "./NeuralMap";

type Folders = { projects: string[]; outputs: string[] };
type Reference = {
  kind: string;
  target: string;
  folder: { path: string } | null;
};
type Capabilities = {
  sources: Record<string, Reference>;
  languages: string[];
  tools: Record<string, { criterion: string; scope: string; timeout: number }>;
};
export type AgentInfo = {
  source: Reference | null;
  project: string;
  output: string;
  file: string;
  memories: string[];
  revisions: Record<string, number>;
  tasks: string[];
  model: string;
  prompt: string | null;
  expires: number;
  approval: string | null;
  reason: string | null;
  tools: string[];
  dispatched: number | null;
  delivered: number | null;
  receipt?: { name: string; digest: string; size: number };
  report?: { markdown: string; findings: number };
};
const names: Record<string, string> = {
  plan: "Plan the review",
  reference: "Read selected source",
  inspect: "Inspect files",
  docs: "Check documentation",
  search: "Search for issues",
  tasks: "List selected tasks",
  recall: "Recall local context",
  summarize: "Prioritize findings",
  validate: "Verify evidence",
  publish: "Write and read back",
};
function explain(code: string) {
  const problems: Record<string, string> = {
    missing_source:
      "Select matching evidence or a configured source for this objective.",
    invalid_source: "The selected file has an unsupported format.",
    source_unavailable:
      "Could not read the approved destination. Check availability before reviewing another mission.",
    source_revoked: "Access changed. Review a new mission.",
    source_already_requested:
      "The approved read was interrupted. Start a new mission to try again.",
    unsupported_objective:
      "Try a review, selected evidence brief or quoted search in English, French or Darija.",
    unsupported_effect:
      "Only local review and a new Markdown report are supported.",
    selected_record_changed:
      "A selected record changed. Review the current revisions in a new mission.",
    separate_folders_required:
      "Choose two separate folders. Neither can be inside the other.",
    approval_expired: "Authorization expired. Start a new review.",
    target_exists: "The report already exists. Nothing was overwritten.",
    output_mismatch:
      "Could not verify the existing report. Inspect the output folder before starting again.",
    no_readable_files:
      "No supported text files found. Check the project folder.",
    stale_project:
      "The project changed again. Retry when the files are stable.",
    plan_already_requested:
      "The planning request was interrupted. A new request needs approval.",
  };
  if (/quota|limit|budget/.test(code))
    return "Planning budget unavailable. Check Integrations or start a local review.";
  return problems[code] || code.replaceAll("_", " ");
}
const example =
  "Inspect this authorized demo project, identify its problems, and produce a prioritized Markdown report.";
export function Composer({
  items,
  data,
  show,
  ready,
  wait,
}: {
  items: Node[];
  data: Snapshot;
  show: (next: Mission) => void;
  ready: boolean;
  wait: (sending: boolean) => void;
}) {
  const [caps, discover] = useState<Capabilities>(),
    [scope, selectScope] = useState("project"),
    [folders, set] = useState<Folders>(),
    [project, source] = useState(""),
    [output, destination] = useState(""),
    [goal, type] = useState(""),
    [provider, choose] = useState("local"),
    [selected, pick] = useState<Node[]>([]),
    [error, report] = useState("");
  const config = data.system.integration,
    enabled =
      config.state === "active" && config.verified.includes(config.model);
  useEffect(() => {
    api<Capabilities>("/agent/capabilities")
      .then(discover)
      .catch(() => report("Unable to load source permissions."));
    api<Folders>("/agent/folders")
      .then(set)
      .catch(() =>
        report("Cannot load local folders. Reconnect and reopen Missions."),
      );
  }, []);
  const scoped = (tasks: boolean) =>
    selected.filter((n) => (n.kind === "task") === tasks);
  const revisions = (tasks: boolean) =>
    Object.fromEntries(scoped(tasks).map((n) => [n.id, n.updated]));
  async function review() {
    wait(true);
    report("");
    try {
      show(
        await api<Mission>("/agent", "POST", {
          goal: goal.trim(),
          project: scope === "project" ? project : "",
          source: ["project", "records"].includes(scope) ? "" : scope,
          output,
          provider,
          memories: revisions(false),
          tasks: revisions(true),
        }),
      );
    } catch (e) {
      report(
        e instanceof RequestError
          ? explain(e.message)
          : "Unable to prepare the review. Check the local API.",
      );
    } finally {
      wait(false);
    }
  }
  return (
    <form
      className="stack agent"
      onSubmit={(e) => {
        e.preventDefault();
        void review();
      }}
    >
      <label>
        <strong>
          <Waypoints size={16} /> Project objective
        </strong>
        <textarea
          aria-label="Project objective"
          rows={3}
          maxLength={240}
          required
          value={goal}
          placeholder={example}
          onChange={(e) => type(e.target.value)}
        />
      </label>
      <div className="bar">
        <button type="button" onClick={() => type(example)}>
          Project review
        </button>
        <button
          type="button"
          onClick={() =>
            type("Check project documentation and report broken references.")
          }
        >
          Check docs
        </button>
        <button
          type="button"
          onClick={() => {
            selectScope("records");
            type("Résume les notes sélectionnées.");
          }}
        >
          Selected records
        </button>
        <small>
          {caps?.languages.join(" · ")} · Quote a phrase for literal search.
        </small>
      </div>
      <label>
        Mission source
        <select
          aria-label="Mission source"
          value={scope}
          onChange={(e) => {
            selectScope(e.target.value);
            type("");
          }}
        >
          <option value="project">Authorized project</option>
          <option value="records">
            Selected tasks and Cortex records only
          </option>
          {Object.entries(caps?.sources || {}).map(([key, ref]) => (
            <option key={key} value={key}>
              {ref.folder ? "Local export" : "One public GET"} · {ref.kind} ·{" "}
              {ref.target}
            </option>
          ))}
        </select>
      </label>
      {caps && (
        <details>
          <summary>Available tools and permissions</summary>
          {Object.entries(caps.tools).map(([name, spec]) => (
            <p key={name}>
              <b>{name}</b> · {spec.scope} · {spec.timeout}s · {spec.criterion}
            </p>
          ))}
          <small>
            Only configured sources appear above. Mail and calendar use local
            JSON exports. No account connection.
          </small>
        </details>
      )}
      <div className="agentGrid">
        {(["projects", "outputs"] as const).map((k, i) =>
          i === 0 && scope !== "project" ? (
            <p key={k}>
              {scope === "records"
                ? "Choose at least one record below."
                : caps?.sources[scope]?.folder
                  ? "Only the selected local export is read."
                  : "One request to the exact public URL after approval."}
            </p>
          ) : (
            <label key={k}>
              <strong>
                <FolderOpen size={14} />
                {i ? "Report folder" : "Authorized project"}
              </strong>
              <select
                aria-label={i ? "Report folder" : "Authorized project"}
                required
                value={i ? output : project}
                onChange={(e) => (i ? destination : source)(e.target.value)}
              >
                <option value="">Select folder…</option>
                {folders?.[k].map((path) => (
                  <option key={path}>{path}</option>
                ))}
              </select>
            </label>
          ),
        )}
      </div>
      {folders &&
        ((scope === "project" && !folders.projects.length) ||
          !folders.outputs.length) && (
          <p role="status">
            No folder pair configured. Set JARVIS_AGENT_PROJECTS and
            JARVIS_AGENT_OUTPUTS to separate absolute directories and restart
            JARVIS.
          </p>
        )}
      <details open={scope === "records" || undefined}>
        <summary>Include local evidence · {selected.length} selected</summary>
        <p>
          Selected excerpts will appear in the plaintext report. They stay off
          the planner request.
        </p>
        <div className="agentGrid">
          {[false, true].map((t) => (
            <label key={String(t)}>
              {t ? "Tasks" : "Cortex records"} · {scoped(t).length}/{t ? 12 : 6}
              <select
                value=""
                disabled={scoped(t).length >= (t ? 12 : 6)}
                onChange={(e) => {
                  const n = items.find((n) => n.id === e.target.value);
                  if (n) pick([...selected, n]);
                }}
              >
                <option value="" disabled>
                  Add evidence…
                </option>
                {items
                  .filter(
                    (n) =>
                      (n.kind === "task") === t &&
                      !selected.some((x) => x.id === n.id),
                  )
                  .map((n) => (
                    <option key={n.id} value={n.id}>
                      {n.subject} · {n.value.slice(0, 52)}
                    </option>
                  ))}
              </select>
            </label>
          ))}
        </div>
        <div className="bar">
          {selected.map((n) => (
            <button
              key={n.id}
              type="button"
              onClick={() => pick(selected.filter((x) => x !== n))}
            >
              Remove {n.subject} ×
            </button>
          ))}
        </div>
      </details>
      <div className="agentGrid">
        <label>
          Planner
          <select
            aria-label="Planner"
            value={provider}
            onChange={(e) => choose(e.target.value)}
          >
            <option value="local">Local planner</option>
            <option value="gemini" disabled={!enabled}>
              Gemini · {enabled ? config.model : "set up in Integrations"}
            </option>
          </select>
        </label>
        <p>
          {provider === "local"
            ? "Uses only the approved tools. Project code never runs."
            : "One Gemini planning request after approval. Keep secrets out of the objective."}
        </p>
      </div>
      {error && <p role="alert">{error}</p>}
      <div className="bar">
        <button
          className="primary"
          disabled={
            !ready ||
            data.system.paused ||
            !goal.trim() ||
            (scope === "project" && !project) ||
            (scope === "records" && !selected.length) ||
            !output ||
            (provider === "gemini" && !enabled)
          }
        >
          <ShieldCheck size={15} />
          Review permissions
        </button>
        <small>Nothing runs before approval.</small>
      </div>
    </form>
  );
}
export function AgentRun({
  m,
  info: a,
  items,
  run,
  ready,
  now,
  paused,
}: {
  m: Mission;
  info: AgentInfo;
  items: Node[];
  run: (action: string) => void;
  ready: boolean;
  now: number;
  paused: boolean;
}) {
  const review = m.state === "review",
    expired = now >= a.expires;
  const current = m.steps.filter((s) => s.state === "running");
  const target = a.output + (a.output.includes("\\") ? "\\" : "/") + a.file;
  const scope = (
    <div className="stack agentScope">
      {a.project && (
        <p>
          Read eligible project files, inspect documentation and search text in{" "}
          <code>{a.project}</code>. Allow one local replan if evidence changes.
        </p>
      )}
      {a.source && (
        <p>
          {a.source.folder
            ? "Read local " +
              a.source.kind +
              " export in " +
              a.source.folder.path +
              " · "
            : "Authorize one public HTTPS GET without credentials · "}
          <code>{a.source.target}</code>. Up to ten matching excerpts may appear
          in the report.
        </p>
      )}
      <p>Required reads · {a.tools.join(", ")}</p>
      <p>
        Create one plaintext report without overwriting files at{" "}
        <code>{target}</code>
      </p>
      {[...a.memories, ...a.tasks].map((id) => {
        const n = items.find(
          (n) => n.id === id && n.updated === a.revisions[id],
        );
        return (
          <p key={id}>
            Include excerpt · {n?.subject || "Unavailable"} ·{" "}
            {n?.value.slice(0, 140)} <small>{id}</small>
          </p>
        );
      })}
      {a.model ? (
        <>
          <p>
            {review
              ? "Allow one Gemini request"
              : a.dispatched
                ? "Planning request reserved " + stamp(a.dispatched)
                : "One request available"}{" "}
            · {a.model}. Only the objective and planning instructions go to the
            provider. This consumes your configured budget.
          </p>
          <pre tabIndex={0}>{a.prompt}</pre>
        </>
      ) : (
        <p>Local planner · no Gemini request</p>
      )}
      <small>
        {review ? "Review" : "Authorization"} expires {stamp(a.expires)}
        {review ? " · run limit 15 minutes" : ""}
      </small>
    </div>
  );
  return (
    <div className="stack agent">
      <h2>{m.goal}</h2>
      {review ? (
        <>
          <strong>
            <ShieldCheck size={16} />
            Review access
          </strong>
          {scope}
        </>
      ) : (
        <>
          <div className="between bar">
            <b role="status">
              Plan {m.version} · {m.state}{" "}
              {m.percent !== null ? "· " + m.percent + "%" : ""}
            </b>
            <small>
              {m.done}/{m.total || "—"} verified units · {current.length}/2
              running ·{" "}
              {Math.max(0, Math.floor((m.ended || now) - (m.started || now)))}s
              elapsed
            </small>
          </div>
          <progress
            aria-label="Mission progress"
            value={m.percent ?? undefined}
            max={100}
          />
        </>
      )}
      {a.reason && <p role="alert">{explain(a.reason)}</p>}
      {expired && ["review", "paused"].includes(m.state) && (
        <p role="alert">Approval expired. Start a new mission.</p>
      )}
      {m.state !== "complete" && m.state !== "cancelled" && (
        <div className="bar">
          {(review || m.state === "paused") && (
            <button
              className="primary"
              disabled={!ready || paused || expired}
              onClick={() => run(review ? "approve" : "resume")}
            >
              {review
                ? a.model
                  ? "Approve one Gemini request and run"
                  : a.source && !a.source.folder
                    ? "Approve public read and run"
                    : "Approve and run"
                : "Resume mission"}
            </button>
          )}
          {m.state === "running" && (
            <button disabled={!ready} onClick={() => run("pause")}>
              Pause mission
            </button>
          )}
          <button disabled={!ready} onClick={() => run("cancel")}>
            Cancel mission
          </button>
        </div>
      )}
      {!review && (
        <div className={a.report ? "agentResult" : ""}>
          <div>
            {m.steps.map((s) => {
              const pending = s.deps.filter(
                (num) =>
                  !m.steps.some((v) => v.num === num && v.state === "verified"),
              );
              return (
                <details className={"agentStep " + s.state} key={s.num}>
                  <summary>
                    <span>
                      {s.state === "verified" ? <Check size={13} /> : s.num}
                    </span>
                    {!a.project && s.tool === "summarize"
                      ? "Prepare evidence brief"
                      : names[s.tool] || s.tool}
                    <small>
                      {pending.length && s.state !== "blocked"
                        ? "after " + pending.join(", ")
                        : s.state}
                    </small>
                  </summary>
                  <p>{s.criteria}</p>
                  <small>
                    Step {s.num} · {s.weight} units · {s.attempts} attempts{" "}
                    {s.retry ? " · retry " + stamp(s.retry) : ""}
                  </small>
                </details>
              );
            })}
          </div>
          {a.report && a.receipt && (
            <section className="agentPreview">
              <strong>
                <FileCheck2 size={16} />
                Verified report
              </strong>
              <p>
                {a.project ? a.report.findings + " findings" : "Evidence brief"}{" "}
                · {a.receipt.size} bytes
              </p>
              <pre tabIndex={0} aria-label="Markdown preview">
                {a.report.markdown}
              </pre>
              <details>
                <summary>File and verification receipt</summary>
                <code>{target}</code>
                <p>SHA-256 · {a.receipt.digest}</p>
                <small>Verified at delivery {stamp(a.delivered!)}</small>
              </details>
            </section>
          )}
        </div>
      )}
      {m.previous.map((p) => (
        <small key={p.version}>
          Earlier plan {p.version} · {p.done}/{p.total} units verified
        </small>
      ))}
      {!review && (
        <details>
          <summary>Approved scope</summary>
          {scope}
        </details>
      )}
      <details>
        <summary>Audit history</summary>
        {m.log.map((l, i) => (
          <p key={i}>
            {stamp(l.at)} · v{l.version} {l.num ? " · step " + l.num : ""} ·{" "}
            {l.action}
          </p>
        ))}
      </details>
    </div>
  );
}
