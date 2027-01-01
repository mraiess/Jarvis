import { VoiceChannel } from "./VoiceChannel";
import { useEffect, useState, type RefObject } from "react";
import { Mic, Square, Volume2 } from "lucide-react";
import { useVoice } from "./voice";

const phases = [
  "Listening",
  "Processing",
  "Retrieving memory",
  "Speaking",
  "Interrupted",
  "Error",
  "Idle",
];
export function useTalking(
  enabled: boolean,
  paused: boolean,
  seq: RefObject<number>,
) {
  const v = useVoice(enabled, paused);
  const [phase, set] = useState(""),
    [demo, show] = useState(-1);
  const live =
    phase === "Retrieving memory" ||
    v.waiting ||
    !["idle", "error"].includes(v.mode);
  const reset = () => {
    set("");
    show(-1);
    v.cancel();
  };
  function stop() {
    seq.current++;
    reset();
    set("Interrupted");
  }
  useEffect(() => {
    if (demo < 0) return;
    const timer = setTimeout(
      () => show(demo === phases.length - 1 ? -1 : demo + 1),
      1400,
    );
    return () => clearTimeout(timer);
  }, [demo]);
  useEffect(() => {
    if (paused && (live || demo >= 0)) stop();
  }, [paused]);
  useEffect(() => {
    function hide() {
      if (document.hidden && (live || demo >= 0)) stop();
    }
    function key(e: KeyboardEvent) {
      if (e.key === "Escape" && (live || demo >= 0)) stop();
    }
    document.addEventListener("visibilitychange", hide);
    window.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("visibilitychange", hide);
      window.removeEventListener("keydown", key);
    };
  });
  useEffect(
    () => () => {
      seq.current++;
    },
    [],
  );
  const label =
    demo >= 0
      ? "Synthetic demo · " + phases[demo]
      : phase ||
        (v.waiting
          ? "Requesting microphone"
          : {
              idle: "Idle",
              listening: "Listening",
              speaking: "Speaking",
              thinking: "Processing",
              error: "Error",
            }[v.mode]);
  return {
    v,
    label,
    live,
    stop,
    demo,
    paused,
    reset,
    preview: () => {
      reset();
      show(0);
    },
    begin: () => {
      reset();
      set("Retrieving memory");
    },
    end: (text?: string) => {
      set("");
      if (text) v.speak(text.slice(0, 600));
    },
    failed: () => set("Error"),
    level: demo >= 0 ? ([0, 3].includes(demo) ? 0.8 : 0) : v.level,
  };
}
export function Talking({
  t,
  query,
  read,
}: {
  t: ReturnType<typeof useTalking>;
  query: string;
  read: () => void;
}) {
  const { v, demo, live } = t;
  return (
    <div className="talking bar">
      <b role="status">{t.label}</b>
      {demo < 0 && (
        <>
          <button
            disabled={!!v.disabled || (live && v.mode !== "listening")}
            title={
              v.disabled || "System status, list tasks or help me · 10 seconds"
            }
            onClick={() => {
              if (v.mode !== "listening") t.reset();
              void v.record();
            }}
          >
            <Mic />
            {v.mode === "listening" ? "Finish query" : "Local mic"}
          </button>
          <button
            disabled={!v.canSpeak || live || !query.trim()}
            title={
              v.canSpeak
                ? "Read the first match aloud on this device"
                : "Requires a local English voice"
            }
            onClick={read}
          >
            <Volume2 />
            Recall aloud
          </button>
          <VoiceChannel voice={v} />
          {v.notice && <span>{v.notice}</span>}
        </>
      )}
      {live || demo >= 0 ? (
        <button onClick={t.stop}>
          <Square />
          Stop voice
        </button>
      ) : (
        <button disabled={t.paused} onClick={t.preview}>
          Synthetic demo
        </button>
      )}
    </div>
  );
}
