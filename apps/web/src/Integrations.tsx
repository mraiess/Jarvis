import { useEffect, useRef, useState } from "react";
import {
  Cable,
  Check,
  KeyRound,
  ShieldCheck,
  Cpu,
  CircleCheck,
} from "lucide-react";
import { api, RequestError } from "./api";
import "./integrations.css";

export type Config = {
  providers: Record<
    "gemini",
    {
      name: string;
      models: string[];
      text: boolean;
      tools: boolean;
      voice: boolean;
    }
  >;
  state: "first" | "offline" | "active";
  identifier: string | null;
  verified: string[];
  model: string;
  tested: number | null;
  receipt: {
    checked: number;
    latency: number | null;
    http: number | null;
  } | null;
  result: string | null;
  rpm: number;
  rpd: number;
  tpm: number;
  usage: {
    today: number;
    minute: number;
    reserved: number;
    cooldown: number | null;
  };
};
const steps = [
  "Provider",
  "Private key",
  "Connection",
  "Model & limits",
  "Ready",
];
const icons = [Cable, KeyRound, ShieldCheck, Cpu, CircleCheck];
const reasons: Record<string, string> = {
  verified:
    "The model answered correctly. Free-tier eligibility is unverified.",
  unauthorized: "Invalid API key. Replace it and test again.",
  forbidden: "Access denied. Check the key restrictions and model access.",
  bad_request: "Request rejected. Check your key and model.",
  model_unavailable: "This model is unavailable for your project.",
  quota_exhausted:
    "Provider quota or rate limit reached. Stay offline or try later.",
  transport_error: "Network error. Check your connection.",
  timeout: "Network timeout. No retry was sent.",
  optional_sdk_missing: "Gemini SDK missing. Install the gemini extra locally.",
  provider_cooldown: "Waiting for the provider rate limit to reset.",
  local_minute_limit: "Local minute budget reached. Wait before testing again.",
  local_daily_limit:
    "Local daily budget reached. Local commands are available.",
  billing_required: "Billing requested. JARVIS stopped here.",
  testing: "No completed test result yet.",
};
export function summary(c: Config) {
  return c.state === "active"
    ? c.verified.length
      ? "Gemini · " + c.model
      : "Gemini · Re-test required"
    : "Offline AI · Local commands";
}
export function Usage({ config: c }: { config: Config }) {
  const u = c.usage;
  const quota =
    u.cooldown && u.cooldown * 1000 > Date.now()
      ? "Provider cooldown until " +
        new Date(u.cooldown * 1000).toLocaleTimeString()
      : u.today >= c.rpd
        ? "Daily budget reached"
        : u.minute >= c.rpm || u.reserved >= c.tpm
          ? "Minute budget reached"
          : "Provider quota unknown";
  return (
    <p>
      Local usage · {u.today}/{c.rpd} requests today (Pacific) · {u.minute}/
      {c.rpm} this minute · {u.reserved}/{c.tpm} tokens reserved or reported
      this minute
      <br />
      {quota}
    </p>
  );
}
export function Integrations({
  initial,
  close,
  logout,
}: {
  initial: Config;
  close: () => void;
  logout: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null),
    input = useRef<HTMLInputElement>(null);
  const [c, set] = useState(initial),
    [step, go] = useState(0),
    [busy, work] = useState(false),
    [err, error] = useState(""),
    [confirmed, confirm] = useState(false),
    [model, select] = useState(c.model);
  const first = initial.state === "first";
  const provider = c.providers.gemini;
  const Icon = icons[step];
  const [removing, remove] = useState(false);
  const [limits, change] = useState({ rpm: c.rpm, rpd: c.rpd, tpm: c.tpm });
  useEffect(() => {
    const d = dialog.current!;
    d.showModal();
    return () => d.close();
  }, []);
  useEffect(() => {
    dialog.current?.querySelector("h1")?.focus();
    remove(false);
    error("");
    confirm(false);
  }, [step]);
  async function run(path: string, body?: unknown, method = "POST") {
    work(true);
    remove(false);
    error("");
    try {
      const next = await api<Config>("/integrations/" + path, method, body);
      set(next);
      confirm(false);
      if (path === "offline" || path === "finish") close();
      else if (path === "key") go(method === "DELETE" ? 1 : 2);
    } catch (e) {
      error(
        e instanceof RequestError
          ? e.message
          : "Local API unavailable. Check status before trying again.",
      );
    } finally {
      work(false);
    }
  }
  const choice = { provider: "gemini", model };
  const verified = c.verified.includes(model);
  return (
    <dialog
      className="integration"
      aria-labelledby="integration-heading"
      ref={dialog}
      onCancel={(e) => {
        e.preventDefault();
        if (!busy && !first) close();
      }}
    >
      <header>
        <b>JARVIS　/　{first ? "SETUP" : "INTEGRATIONS"}</b>
        <span>{step + 1} of 5</span>
      </header>
      <div className="setupSteps">
        {steps.map((s, i) => (
          <span
            key={s}
            className={i <= step ? "current" : ""}
            aria-current={i === step ? "step" : undefined}
          >
            {s}
          </span>
        ))}
      </div>
      <fieldset disabled={busy}>
        <Icon size={24} color="var(--cyan)" />
        <h1 id="integration-heading" tabIndex={-1}>
          {
            [
              "Choose your AI provider",
              "Keep your key private",
              "Test one synthetic message",
              "Set your default model",
              "Review your setup",
            ][step]
          }
        </h1>
        {step === 0 && (
          <>
            <p>
              Memory, reminders and local commands work offline. Connect a
              provider for answers you explicitly approve.
            </p>
            <label>
              Provider
              <select value="gemini" onChange={() => {}}>
                {Object.entries(c.providers).map(([id, p]) => (
                  <option key={id} value={id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
            <p>
              {summary(c)} {c.identifier && " · Key " + c.identifier}
            </p>
            <Usage config={c} />
          </>
        )}
        {step === 1 && (
          <>
            <p>
              Use a dedicated Google AI Studio key with billing disabled. The
              local vault holds the key outside your database and backups.
            </p>
            <label>
              Gemini API key
              <input
                ref={input}
                type="password"
                autoComplete="new-password"
                spellCheck={false}
                placeholder={c.identifier || "Paste your key"}
                maxLength={256}
              />
            </label>
            <div className="setupActions">
              <button
                onClick={() => {
                  const field = input.current!;
                  if (!field.value) return error("Enter a key first.");
                  void run(
                    "key",
                    { provider: "gemini", key: field.value },
                    "PUT",
                  );
                  field.value = "";
                }}
              >
                {c.identifier ? "Replace key" : "Save key"}
              </button>
              {c.identifier && (
                <button
                  className="danger"
                  onClick={() => {
                    if (removing) void run("key", undefined, "DELETE");
                    else remove(true);
                  }}
                >
                  {removing ? "Confirm removal" : "Remove key"}
                </button>
              )}
            </div>
            <p>
              Changes apply immediately. Cancel leaves saved keys in the vault.
            </p>
          </>
        )}
        {step === 2 && (
          <>
            <p>
              Gemini · {c.identifier} · {model}
            </p>
            <p>
              Send “Reply only with JARVIS_OK” once. No memories or files. A
              re-test suspends cloud answers until setup is complete.
            </p>
            <p>
              Check the exact project in{" "}
              <a
                href="https://aistudio.google.com/rate-limit"
                target="_blank"
                rel="noreferrer"
              >
                AI Studio limits
              </a>{" "}
              and review{" "}
              <a
                href="https://ai.google.dev/gemini-api/docs/billing"
                target="_blank"
                rel="noreferrer"
              >
                billing
              </a>
              . Connectivity cannot verify your tier.
            </p>
            <label className="consent">
              <input
                type="checkbox"
                checked={confirmed}
                onChange={(e) => confirm(e.target.checked)}
              />
              I checked free access for this key and model. Billing is disabled.
            </label>
            <button
              disabled={!confirmed || busy}
              onClick={() => run("test", { ...choice, free_confirmed: true })}
            >
              Test connection
            </button>
            <p role="status">
              {busy
                ? "Testing…"
                : c.result &&
                  (reasons[c.result] ||
                    "Test incomplete · " + c.result.replaceAll("_", " "))}
            </p>
            {c.receipt && c.result !== "testing" && (
              <p>
                Last test ·{" "}
                {new Date(c.receipt.checked * 1000).toLocaleString()}{" "}
                {c.receipt.http !== null ? " · HTTP " + c.receipt.http : ""}
                {c.receipt.latency !== null
                  ? " · " + c.receipt.latency + " ms"
                  : ""}
                {verified ? " · JARVIS_OK · valid for 24 hours" : ""}
              </p>
            )}
            <Usage config={c} />
          </>
        )}
        {step === 3 && (
          <>
            <label>
              Verified model
              <select value={model} onChange={(e) => select(e.target.value)}>
                {c.verified.map((m) => (
                  <option key={m}>{m}</option>
                ))}
              </select>
            </label>
            <p>
              Adapter · Text {provider.text ? "on" : "off"} · Tools{" "}
              {provider.tools ? "on" : "off"} · Voice{" "}
              {provider.voice ? "on" : "off"}
            </p>
            <div className="setupBudgets">
              {(["rpm", "rpd", "tpm"] as const).map((k, i) => (
                <label key={k}>
                  {["Requests/min", "Requests/day", "Tokens/min"][i]}
                  <input
                    type="number"
                    min={i === 2 ? 256 : 1}
                    max={[5, 25, 2048][i]}
                    required
                    value={limits[k] || ""}
                    onChange={(e) =>
                      change({ ...limits, [k]: Number(e.target.value) })
                    }
                  />
                </label>
              ))}
            </div>
            <Usage config={c} />
          </>
        )}
        {step === 4 && (
          <>
            <p>
              {model} · Key {c.identifier}
            </p>
            <p>
              {limits.rpm} requests/min · {limits.rpd} requests/day ·{" "}
              {limits.tpm} tokens/min
            </p>
            <p>
              Review the exact text before each send. Verification lasts 24
              hours. Paid fallback and automatic retries are disabled.
            </p>
          </>
        )}
        {err && <p role="alert">{err}</p>}
      </fieldset>
      <footer>
        <button disabled={busy} onClick={() => run("offline")}>
          {first ? "Skip · Use offline" : "Use offline"}
        </button>
        {first ? (
          <button disabled={busy} onClick={logout}>
            Sign out
          </button>
        ) : (
          <button disabled={busy} onClick={close}>
            Cancel
          </button>
        )}
        <span />
        {step > 0 && (
          <button disabled={busy} onClick={() => go(step - 1)}>
            Back
          </button>
        )}
        {step === 4 ? (
          <button
            disabled={busy}
            className="primary"
            onClick={() => run("finish", { ...choice, ...limits })}
          >
            <Check size={16} />
            Enter JARVIS
          </button>
        ) : (
          <button
            className="primary"
            disabled={
              busy || (step === 1 && !c.identifier) || (step === 2 && !verified)
            }
            onClick={() => {
              if (step === 3) {
                const bad =
                  dialog.current?.querySelector<HTMLInputElement>(
                    "input:invalid",
                  );
                if (bad) {
                  bad.reportValidity();
                  return;
                }
              }
              go(step + 1);
            }}
          >
            Continue
          </button>
        )}
      </footer>
    </dialog>
  );
}
