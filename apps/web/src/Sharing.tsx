import { useEffect, useRef, useState } from "react";
import { api, RequestError, type Snapshot } from "./api";
import type { Graph } from "./NeuralMap";
type Preview = { prompt: string; nonce: string | null; model: string };
export function Sharing({
  data,
  text,
  close,
  sent,
  scope,
}: {
  data: Snapshot;
  text: string;
  close: () => void;
  sent: () => void;
  scope?: { id: string; version: number; ids: string[] };
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [nodes, set] = useState<Graph["nodes"]>([]),
    [records, include] = useState<string[]>([]),
    [attachments, attach] = useState<string[]>([]);
  const [preview, show] = useState<Preview>(),
    [message, report] = useState(""),
    [busy, wait] = useState(false);
  const project = data.threads.find((t) => t.id === data.thread)?.project;
  useEffect(() => {
    dialog.current?.showModal();
    api<Graph>("/cortex")
      .then((g) =>
        set(
          g.nodes.filter(
            (n) =>
              !n.archived &&
              (scope
                ? scope.ids.includes(n.id)
                : !n.project || n.project === project),
          ),
        ),
      )
      .catch(() => report("Local sources unavailable"));
  }, [project]);
  async function submit() {
    const body = {
      text,
      records,
      attachments,
      mission: scope?.id,
      version: scope?.version,
      thread: data.thread || null,
    };
    wait(true);
    report("");
    try {
      if (preview?.nonce) {
        await api("/cloud/send", "POST", { ...body, nonce: preview.nonce });
        sent();
      } else show(await api("/cloud/preview", "POST", body));
    } catch (e) {
      show(undefined);
      report(
        e instanceof RequestError
          ? e.message
          : "Unconfirmed. Check history before trying again.",
      );
    } finally {
      wait(false);
    }
  }
  return (
    <dialog
      ref={dialog}
      className="recordForm"
      onCancel={close}
      aria-label="Sharing preview"
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
      >
        <h2>One question · no automatic history</h2>
        <p>{text}</p>
        <label>
          Add a local source
          <select
            disabled={busy}
            value=""
            onChange={(e) => {
              show(undefined);
              include([...records, e.target.value]);
            }}
          >
            <option value="" disabled>
              Choose a record…
            </option>
            {nodes
              .filter((n) => !records.includes(n.id))
              .map((n) => (
                <option key={n.id} value={n.id}>
                  {n.subject} · {n.value.slice(0, 55)}
                </option>
              ))}
          </select>
        </label>
        {records.map((id) => (
          <button
            disabled={busy}
            type="button"
            key={id}
            onClick={() => {
              show(undefined);
              include(records.filter((k) => k !== id));
            }}
          >
            Remove · {nodes.find((n) => n.id === id)?.subject}
          </button>
        ))}
        {!scope && (
          <label>
            Text attachment
            <input
              disabled={busy}
              type="file"
              accept=".txt,.md"
              onChange={async (e) => {
                const file = e.target.files?.[0];
                e.target.value = "";
                if (!file) return;
                if (file.size > 1400 || !/[.](txt|md)$/i.test(file.name)) {
                  report("Use a smaller text file.");
                  return;
                }
                wait(true);
                show(undefined);
                try {
                  attach([...attachments, await file.text()]);
                } catch {
                  report("Could not open attachment.");
                } finally {
                  wait(false);
                }
              }}
            />
          </label>
        )}
        {attachments.map((_, i) => (
          <button
            type="button"
            disabled={busy}
            key={i}
            onClick={() => {
              show(undefined);
              attach(attachments.filter((_, j) => i !== j));
            }}
          >
            Remove attachment {i + 1}
          </button>
        ))}
        {preview && (
          <>
            <h3>{preview.model}</h3>
            <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>
              {preview.prompt}
            </pre>
            {!preview.nonce && (
              <p>
                Nothing sent. Enable a verified provider in Settings and resume
                jobs first.
              </p>
            )}
          </>
        )}
        {message && <p role="alert">{message}</p>}
        <div className="bar">
          <button type="button" onClick={close}>
            Stay local
          </button>
          <button
            className="primary"
            disabled={busy || preview?.nonce === null}
          >
            {preview?.nonce ? "Send once to Gemini" : "Preview exact text"}
          </button>
        </div>
      </form>
    </dialog>
  );
}
