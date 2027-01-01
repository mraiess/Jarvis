import { useEffect, useState } from "react";
import {
  api,
  stamp,
  localDate,
  type Task,
  type Snapshot,
  type Update,
} from "./api";
import type { Graph, Node } from "./NeuralMap";
export function Delivery({
  task: t,
  data,
  update,
}: {
  task: Task;
  data: Snapshot;
  update: Update;
}) {
  const [preview, show] = useState<"assign" | "cancel">();
  const [poll, watch] = useState(false);
  const [syncError, fail] = useState(false);
  const destination = data.system.scheduler;
  useEffect(() => {
    if (!poll || !destination || destination !== t.host || data.system.paused)
      return;
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible")
        api("/scheduler/" + t.id, "POST", { operation: "inspect", destination })
          .then(() => fail(false))
          .catch(() => fail(true));
    }, 60000);
    return () => clearInterval(timer);
  }, [poll, t.host, t.id, destination, data.system.paused]);
  const remote = t.status === "delegated";
  const action = async (operation: string) => {
    const { title, due, timezone, interval_seconds } = t;
    await update("/scheduler/" + t.id, "POST", {
      operation,
      destination,
      assignment:
        operation === "assign"
          ? { title, due, timezone, interval_seconds }
          : undefined,
    });
    show(undefined);
  };
  return (
    <div>
      {remote ? (
        <>
          <p>
            Server · {t.host} · {t.remote_state}
          </p>
          <p>
            Last sync · {t.synced ? stamp(t.synced) : "unconfirmed"}
            {t.available && " · alert available " + stamp(t.available)}
          </p>
          {t.remote_id && <small>Server task · {t.remote_id}</small>}
          <p>Local delivery held. Stop jobs controls this PC only.</p>
          {!destination || destination !== t.host ? (
            <p>Scheduler disconnected.</p>
          ) : (
            <div className="bar">
              <button onClick={() => action("inspect")}>Sync status</button>
              <button aria-pressed={poll} onClick={() => watch(!poll)}>
                Check each minute while viewing · {poll ? "On" : "Off"}
              </button>
              {syncError && (
                <small>Server unavailable. Last known state shown.</small>
              )}
              {!t.synced && (
                <button onClick={() => show("assign")}>Review retry</button>
              )}
              <button onClick={() => show("cancel")}>Cancel on server</button>
            </div>
          )}
        </>
      ) : (
        <small>
          Delivery · This PC{" "}
          {destination && t.status === "pending" && (
            <button onClick={() => show("assign")}>
              Review server handoff
            </button>
          )}
        </small>
      )}
      {preview && (
        <section className="panel">
          <h3>
            {preview === "assign" ? "Move delivery to " : "Cancel on "}
            {destination}?
          </h3>
          {preview === "assign" && (
            <>
              <p>
                {t.title} · {new Date(t.due * 1000).toISOString()} ·{" "}
                {t.timezone} ·{" "}
                {t.interval_seconds
                  ? "every " + t.interval_seconds + " seconds"
                  : "once"}
              </p>
              <p>
                Shares these fields and the task ID only. Local scheduling stops
                even if the receipt is lost. Phone sends require a separate
                approval.
              </p>
            </>
          )}
          <button onClick={() => action(preview)}>
            Confirm {preview === "assign" ? "handoff" : "cancellation"}
          </button>
          <button onClick={() => show(undefined)}>Keep unchanged</button>
        </section>
      )}
    </div>
  );
}

export function Brief({ data }: { data: Snapshot }) {
  const [leads, set] = useState<Node[]>(),
    [error, failed] = useState(false);
  const last = data.events.at(-1)?.id;
  useEffect(() => {
    let live = true;
    api<Graph>("/cortex")
      .then((g) => {
        if (live) {
          failed(false);
          set(g.nodes.filter((n) => n.kind === "lead" && !n.archived));
        }
      })
      .catch(() => {
        if (live) failed(true);
      });
    return () => {
      live = false;
    };
  }, [last]);
  const day = localDate(Date.now() / 1000).slice(0, 10);
  const tasks = data.tasks.filter(
    (t) => t.status === "pending" && localDate(t.due).slice(0, 10) <= day,
  );
  return (
    <section className="panel">
      <h2>Morning brief</h2>
      <h3>
        Due through today ·{" "}
        <a aria-label="Tasks due through today" href="#tasks">
          Tasks
        </a>
      </h3>
      {tasks.length ? (
        tasks.slice(0, 8).map((t) => (
          <p key={t.id}>
            {t.title} · {stamp(t.due)}
          </p>
        ))
      ) : (
        <p>No pending local deadlines.</p>
      )}
      <h3>
        Open follow-ups ·{" "}
        <a aria-label="Cortex follow-ups" href="#cortex">
          Cortex
        </a>
      </h3>
      {error ? (
        <p>Local memory unavailable.</p>
      ) : leads?.length ? (
        leads.slice(0, 6).map((n) => (
          <p key={n.id}>
            {n.subject} · {n.value.split("\n")[1]} · {n.source}
          </p>
        ))
      ) : (
        <p>{leads ? "No open leads." : "Reading local records…"}</p>
      )}
      <small>
        Calendar and repository disconnected. Server tasks excluded.
      </small>
    </section>
  );
}

const template = [
  ["Choose the audience and one outcome", "Owner input", "None"],
  [
    "Select sample data and prepare the walkthrough",
    "Local files if approved later",
    "May expose client details",
  ],
  [
    "Rehearse the main workflow and a fallback",
    "Demo environment if approved later",
    "May create test records",
  ],
  ["Prepare the follow-up questions", "Owner review", "No reply sent"],
];
export function Rehearsal() {
  const [goal, set] = useState("Help me prepare a client demo"),
    [steps, plan] = useState<typeof template>([]),
    [done, finish] = useState(false);
  return (
    <section className="panel stack">
      <h2>Mission rehearsal</h2>
      <p>
        Local demo planning template. No tools run and no permissions are
        granted.
      </p>
      <label>
        Demo objective
        <input
          value={goal}
          onChange={(e) => {
            set(e.target.value);
            finish(false);
          }}
        />
      </label>
      <button
        disabled={!goal.trim()}
        onClick={() => {
          plan(template);
          finish(false);
        }}
      >
        Preview steps
      </button>
      {steps.map(([step, permission, effect], i) => (
        <div key={i}>
          <label>
            Step {i + 1}
            <input
              value={step}
              readOnly={done}
              onChange={(e) =>
                plan(
                  steps.map((s, j) =>
                    i === j ? [e.target.value, permission, effect] : s,
                  ),
                )
              }
            />
          </label>
          <small>
            For the original step · {permission} · {effect}
          </small>
          {!done && (
            <button onClick={() => plan(steps.filter((_, j) => j !== i))}>
              Skip step {i + 1}
            </button>
          )}
        </div>
      ))}
      {!!steps.length &&
        (done ? (
          <div>
            <h3>Plan only · {goal}</h3>
            <ol>
              {steps.map(([step], i) => (
                <li key={i}>{step}</li>
              ))}
            </ol>
            <button onClick={() => finish(false)}>Edit plan</button>
          </div>
        ) : (
          <button
            disabled={!goal.trim() || steps.some(([s]) => !s.trim())}
            onClick={() => finish(true)}
          >
            Prepare plan
          </button>
        ))}
    </section>
  );
}
