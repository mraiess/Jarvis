import { useEffect, useState } from "react";
import { Laptop, ShieldCheck, Unplug } from "lucide-react";
import { api, RequestError, stamp, type Device, type Update } from "./api";

interface Invitation {
  id: string;
  code: string;
  expires: number;
}

export function Devices({
  devices,
  update,
  refresh,
  busy,
  paused,
  offline,
}: {
  devices: Device[];
  update: Update;
  refresh: () => Promise<void>;
  busy: boolean;
  paused: boolean;
  offline: boolean;
}) {
  const [invite, show] = useState<Invitation>();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [removing, remove] = useState("");
  useEffect(() => {
    if (!invite) return;
    const timer = window.setTimeout(
      () => show(undefined),
      Math.max(0, invite.expires * 1000 - Date.now()),
    );
    return () => clearTimeout(timer);
  }, [invite]);
  useEffect(() => {
    if (
      invite &&
      (offline ||
        paused ||
        devices.some((d) => d.id === invite.id && d.state !== "invited"))
    )
      show(undefined);
  }, [devices, invite, offline, paused]);
  const waiting = devices.find(
    (d) => d.state === "invited" && d.id === invite?.id,
  );
  return (
    <div className="split">
      <section className="panel">
        <h2>Linux devices</h2>
        {!devices.length && (
          <div className="empty">
            <Laptop />
            <strong>No devices paired</strong>Pair this computer to see its
            latest health report.
          </div>
        )}
        {devices.map((device) => {
          const paired = device.state === "paired";
          const live = paired && !offline && device.online;
          const status = paired
            ? offline
              ? "Unconfirmed"
              : live
                ? "Online"
                : "Offline"
            : device.state === "review"
              ? "Compare fingerprints"
              : "Waiting for client";
          const path = "/devices/" + device.id;
          return (
            <article className="device" key={device.id}>
              <div className="between">
                <strong dir="auto">{device.label}</strong>
                <span className={live ? "accent" : ""}>{status}</span>
              </div>
              {device.expires && (
                <p>Pairing expires {stamp(device.expires)}.</p>
              )}
              {device.state === "invited" && device.id !== invite?.id && (
                <p>
                  Codes appear only once. Cancel this pairing and create another
                  if you lost the code.
                </p>
              )}
              {device.fingerprint && !paired && (
                <div>
                  <p>
                    Compare the full fingerprint with the one printed on your
                    computer. Cancel pairing if any character differs.
                  </p>
                  <code className="print" aria-label="Device fingerprint">
                    {device.fingerprint}
                  </code>
                </div>
              )}
              {paired && (
                <>
                  <p>
                    Read-only health ·{" "}
                    {device.last_seen
                      ? "Last seen " + stamp(device.last_seen)
                      : "No report yet"}
                  </p>
                  {live ? (
                    <div className="metrics">
                      <span>
                        Logical CPUs <strong>{device.cpu_count}</strong>
                      </span>
                      <span>
                        1-minute load{" "}
                        <strong>
                          {device.load_one?.toFixed(2) ?? "Unavailable"}
                        </strong>
                      </span>
                    </div>
                  ) : (
                    <p>
                      {offline ? (
                        "Reconnect to check this device."
                      ) : (
                        <>
                          Run <code>make device</code> in the paired checkout to
                          start reporting.
                        </>
                      )}
                    </p>
                  )}
                  <details>
                    <summary>Device fingerprint</summary>
                    <code className="print">{device.fingerprint}</code>
                  </details>
                </>
              )}
              {removing === device.id && paired && (
                <p>Revoking blocks future reports. Pair again to reconnect.</p>
              )}
              <div className="actions">
                {device.state === "review" && (
                  <button
                    className="primary"
                    disabled={paused || busy}
                    onClick={() =>
                      update(path + "/confirm", "POST", {
                        fingerprint: device.fingerprint,
                      })
                    }
                  >
                    <ShieldCheck />
                    Fingerprints match
                  </button>
                )}
                <button
                  className="danger"
                  disabled={busy}
                  onClick={async () => {
                    if (paired && removing !== device.id) {
                      remove(device.id);
                      return;
                    }
                    if (await update(path, "DELETE")) {
                      if (invite?.id === device.id) show(undefined);
                      remove("");
                    }
                  }}
                >
                  <Unplug />
                  {paired
                    ? removing === device.id
                      ? "Confirm revocation"
                      : "Revoke device"
                    : "Cancel pairing"}
                </button>
                {removing === device.id && (
                  <button onClick={() => remove("")}>Keep device</button>
                )}
              </div>
            </article>
          );
        })}
      </section>
      <section className="panel form">
        <h2>Pair this computer</h2>
        <p>
          Local Linux only. This client reports CPU count and system load. It
          cannot receive commands.
        </p>
        {error && <p role="alert">{error}</p>}
        {waiting && invite && !offline && !paused ? (
          <div aria-live="polite">
            <p>
              Run <code>make pair-device</code> in another terminal from this
              checkout. Paste this private code at the hidden prompt.
            </p>
            <label>
              Single-use code
              <input
                className="pairCode"
                readOnly
                autoComplete="off"
                value={invite.code}
                onFocus={(e) => e.target.select()}
              />
            </label>
            <p>
              Keep the code private. Then compare the fingerprint shown here
              with the terminal.
            </p>
          </div>
        ) : (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (busy || pending || paused) return;
              const form = e.currentTarget;
              const label = new FormData(form).get("label");
              setPending(true);
              setError("");
              try {
                const result = await api<Invitation>("/devices/pair", "POST", {
                  label,
                });
                show(result);
                form.reset();
                await refresh();
              } catch (error) {
                setError(
                  error instanceof RequestError
                    ? error.message
                    : "Connection interrupted. Check Devices before creating another code.",
                );
                await refresh();
              } finally {
                setPending(false);
              }
            }}
          >
            <label>
              Device label
              <input
                required
                name="label"
                maxLength={60}
                placeholder="Study laptop"
              />
            </label>
            <button className="primary" disabled={busy || paused || pending}>
              Create pairing code
            </button>
          </form>
        )}
        <p>
          Code and confirmation expire after five minutes. Reporting stops when
          the client closes.
        </p>
      </section>
    </div>
  );
}
