import { useEffect, useRef, useState } from "react";
import { AudioLines, Mic, X } from "lucide-react";
import { api, base, RequestError } from "./api";
import { Orb, type OrbState } from "./Orb";
import type { useVoice } from "./voice";
import "./channel.css";

type Options = {
  model: string;
  languages: Record<string, string>;
  reason: string;
  seconds: number;
  turns: number;
  daily: number;
};
type AudioRoute = AudioContext & {
  setSinkId?: (device: string) => Promise<void>;
};
type Control = ReturnType<typeof useVoice>;
export function VoiceChannel({ voice }: { voice: Control }) {
  const [open, set] = useState(false);
  if (voice.disabled && !open) return null;
  return (
    <>
      <button
        type="button"
        className="icon"
        aria-label="Voice session"
        title="Voice session"
        onClick={() => {
          voice.cancel();
          set(true);
        }}
      >
        <AudioLines />
      </button>
      {open && <Session voice={voice} close={() => set(false)} />}
    </>
  );
}

function Session({ voice, close }: { voice: Control; close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [options, configure] = useState<Options>(),
    [devices, list] = useState<MediaDeviceInfo[]>([]);
  const [model, choose] = useState("local"),
    [language, lang] = useState("en"),
    [confirmed, confirm] = useState(false);
  const [inputId, input] = useState(""),
    [outputId, output] = useState("");
  const [stage, phase] = useState("Disconnected"),
    [error, fail] = useState(""),
    [remaining, left] = useState(0);
  const [active, toggle] = useState(false),
    [ready, enable] = useState(false),
    [turns, count] = useState(0);
  const [words, transcribe] = useState(""),
    [reply, answer] = useState(""),
    [muted, mute] = useState(false);
  const [mode, setMode] = useState<OrbState>("idle");
  const generation = useRef(0),
    holding = useRef(false),
    silent = useRef(false);
  const socket = useRef<WebSocket | null>(null),
    context = useRef<AudioRoute | null>(null);
  const cuts = useRef(new Set<AudioBufferSourceNode>()),
    playAt = useRef(0);
  const cleanup = useRef(() => {}),
    clock = useRef(0);
  const local = model === "local";
  function refresh() {
    navigator.mediaDevices
      .enumerateDevices()
      .then(list)
      .catch(() => list([]));
  }
  function interrupt() {
    for (const src of cuts.current) {
      src.onended = null;
      src.stop();
      src.disconnect();
    }
    cuts.current.clear();
    playAt.current = 0;
    if (local) window.speechSynthesis?.cancel();
    voice.meter(0);
    setMode("idle");
  }
  function disconnect(reason = "") {
    generation.current++;
    holding.current = false;
    cleanup.current();
    cleanup.current = () => {};
    clearInterval(clock.current);
    interrupt();
    socket.current?.close();
    socket.current = null;
    void context.current?.close();
    context.current = null;
    enable(false);
    toggle(false);
    confirm(false);
    count(0);
    left(0);
    phase("Disconnected");
    fail(reason);
    transcribe("");
    answer("");
  }
  useEffect(() => {
    const d = dialog.current!;
    d.showModal();
    api<Options>("/voice/options")
      .then(configure)
      .catch(() => fail("Cannot read voice capabilities."));
    refresh();
    const hide = () => {
      if (document.hidden || holding.current) disconnect();
    };
    document.addEventListener("visibilitychange", hide);
    window.addEventListener("blur", hide);
    navigator.mediaDevices.addEventListener("devicechange", refresh);
    return () => {
      disconnect();
      d.close();
      document.removeEventListener("visibilitychange", hide);
      window.removeEventListener("blur", hide);
      navigator.mediaDevices.removeEventListener("devicechange", refresh);
    };
  }, []);
  useEffect(() => {
    if (voice.disabled) disconnect(voice.disabled);
  }, [voice.disabled]);
  function received(data: ArrayBuffer, token: number) {
    const ctx = context.current;
    if (!ctx || holding.current || silent.current || !data.byteLength) return;
    const pcm = new Int16Array(data);
    const buffer = ctx.createBuffer(1, pcm.length, 24000);
    const samples = buffer.getChannelData(0);
    let sum = 0;
    for (let i = 0; i < pcm.length; i++) {
      samples[i] = pcm[i] / 32768;
      sum += samples[i] ** 2;
    }
    const src = ctx.createBufferSource();
    src.buffer = buffer;
    src.connect(ctx.destination);
    cuts.current.add(src);
    src.onended = () => {
      src.disconnect();
      cuts.current.delete(src);
      if (
        token === generation.current &&
        !cuts.current.size &&
        !holding.current
      ) {
        voice.meter(0);
        setMode("idle");
        phase("Ready");
      }
    };
    playAt.current = Math.max(ctx.currentTime, playAt.current);
    src.start(playAt.current);
    playAt.current += buffer.duration;
    if (ctx.state === "running") {
      setMode("speaking");
      phase("Speaking");
      voice.meter(Math.min(1, Math.sqrt(sum / pcm.length) * 5));
    }
  }
  function say(text: string, token: number) {
    const synth = window.speechSynthesis;
    const selected = synth
      ?.getVoices()
      .find((v) => v.localService && /^en\b/i.test(v.lang));
    if (!selected || silent.current) return;
    const speech = new SpeechSynthesisUtterance(text);
    speech.voice = selected;
    speech.onstart = () => {
      if (token === generation.current && !holding.current) {
        setMode("speaking");
        phase("Speaking");
        voice.meter(0.45);
      }
    };
    speech.onend = () => {
      if (token === generation.current && !holding.current) {
        setMode("idle");
        phase("Ready");
        voice.meter(0);
      }
    };
    speech.onerror = () => {
      if (token === generation.current && !holding.current)
        fail("Local playback interrupted.");
    };
    synth.speak(speech);
  }
  async function connect() {
    if (!options || active) return;
    disconnect();
    toggle(true);
    phase("Connecting");
    const token = generation.current;
    let transcript = "";
    try {
      if (!local) {
        const ctx: AudioRoute = new AudioContext();
        context.current = ctx;
        if (outputId) {
          if (!ctx.setSinkId) throw new Error();
          await ctx.setSinkId(outputId);
        }
        await ctx.resume();
      }
      const { ticket } = await api<{ ticket: string }>(
        "/voice/ticket",
        "POST",
        { model, language, free_confirmed: confirmed },
      );
      if (token !== generation.current) return;
      const url = new URL(base + "/voice/stream", location.href);
      url.protocol = location.protocol === "https:" ? "wss:" : "ws:";
      const ws = new WebSocket(url);
      socket.current = ws;
      ws.binaryType = "arraybuffer";
      const until = Date.now() + options.seconds * 1000;
      clock.current = window.setInterval(() => {
        const seconds = Math.ceil((until - Date.now()) / 1000);
        left(seconds);
        if (seconds <= 0) disconnect("Session expired.");
      }, 250);
      ws.onopen = () => {
        if (token === generation.current) ws.send(ticket);
      };
      ws.onclose = () => {
        if (token === generation.current)
          disconnect("Voice disconnected. Check permissions and connection.");
      };
      ws.onmessage = (e) => {
        if (token !== generation.current) return;
        if (e.data instanceof ArrayBuffer) {
          received(e.data, token);
          return;
        }
        const value = JSON.parse(e.data);
        switch (value.type) {
          case "ready":
            enable(true);
            phase("Ready");
            break;
          case "listening":
            transcript = "";
            count(value.turn);
            break;
          case "interim":
            transcribe((transcript + value.text).slice(-1200));
            break;
          case "input":
            transcript = (transcript + value.text).slice(-1200);
            transcribe(transcript);
            break;
          case "answer":
            if (!holding.current) {
              answer((s) => (s + value.text).slice(-2400));
              if (local) say(value.text, token);
            }
            break;
          case "done":
            if (
              !holding.current &&
              !cuts.current.size &&
              !window.speechSynthesis?.speaking
            ) {
              phase("Ready");
              setMode("idle");
            }
            break;
          case "interrupted":
            if (!holding.current) {
              interrupt();
              phase("Ready");
            }
            break;
          case "error":
            disconnect(value.reason.replaceAll("_", " "));
            break;
        }
      };
    } catch (e) {
      if (token === generation.current)
        disconnect(
          e instanceof RequestError
            ? e.message
            : "Unable to open the audio channel.",
        );
    }
  }
  async function start() {
    const ws = socket.current;
    if (!ws || !ready || holding.current || turns >= (options?.turns ?? 0))
      return;
    interrupt();
    holding.current = true;
    fail("");
    answer("");
    transcribe("");
    phase("Opening microphone");
    const token = generation.current;
    try {
      const media = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          deviceId: inputId ? { exact: inputId } : undefined,
        },
        video: false,
      });
      const stop = () => media.getTracks().forEach((track) => track.stop());
      if (token !== generation.current || !holding.current) {
        stop();
        return;
      }
      cleanup.current = stop;
      refresh();
      const ctx = new AudioContext({ sampleRate: 16000 });
      let timer = 0;
      cleanup.current = () => {
        clearTimeout(timer);
        stop();
        void ctx.close();
      };
      media.getAudioTracks()[0].onended = () => {
        if (generation.current === token)
          disconnect("Microphone disconnected.");
      };
      await ctx.audioWorklet.addModule("/pcm.js");
      if (!holding.current || token !== generation.current) return;
      await ctx.resume();
      if (!holding.current || token !== generation.current) return;
      if (ctx.sampleRate !== 16000 || ws.readyState !== WebSocket.OPEN)
        throw new Error();
      const node = new AudioWorkletNode(ctx, "jarvis-capture", {
        numberOfOutputs: 0,
      });
      const frame = new Int16Array(1600);
      let size = 0,
        total = 0;
      node.port.onmessage = ({ data }: { data: Float32Array }) => {
        if (
          !holding.current ||
          token !== generation.current ||
          ws.readyState !== WebSocket.OPEN
        )
          return;
        for (const value of data) {
          frame[size++] = Math.round(Math.max(-1, Math.min(1, value)) * 32767);
          if (size === frame.length) {
            if (ws.bufferedAmount > 64000) {
              disconnect("Audio connection stalled.");
              return;
            }
            ws.send(frame);
            voice.meter(
              Math.min(
                1,
                Math.sqrt(
                  frame.reduce((s, v) => s + (v / 32768) ** 2, 0) / size,
                ) * 5,
              ),
            );
            size = 0;
            if (++total === 100) {
              end();
              return;
            }
          }
        }
      };
      ws.send("start");
      ctx.createMediaStreamSource(media).connect(node);
      timer = window.setTimeout(end, 10000);
      cleanup.current = () => {
        node.port.close();
        clearTimeout(timer);
        stop();
        void ctx.close();
      };
      setMode("listening");
      phase("Listening");
    } catch {
      if (token === generation.current)
        disconnect("Microphone unavailable. Check device and permission.");
    }
  }
  function end() {
    if (!holding.current) return;
    holding.current = false;
    cleanup.current();
    cleanup.current = () => {};
    voice.meter(0);
    if (socket.current?.readyState === WebSocket.OPEN) {
      socket.current.send("end");
      phase("Processing");
      setMode("thinking");
    }
  }
  return (
    <dialog
      ref={dialog}
      className="integration streamVoice"
      aria-label="Voice session"
      onCancel={() => close()}
    >
      <header>
        JARVIS / VOICE{" "}
        <button type="button" aria-label="Close voice session" onClick={close}>
          <X />
        </button>
      </header>
      <fieldset>
        <div className="bar">
          <Orb small state={mode} level={voice.level} />
          <h2 role="status">{stage}</h2>
          {active && (
            <small>
              {remaining}s · {turns}/{options?.turns} turns
            </small>
          )}
        </div>
        {!active ? (
          <>
            <label>
              Voice channel
              <select
                value={model}
                onChange={(e) => {
                  choose(e.target.value);
                  lang("en");
                  confirm(false);
                }}
              >
                <option value="local">Offline · English commands</option>
                {options && (
                  <option disabled={!!options.reason} value={options.model}>
                    Gemini Live · {options.model}
                  </option>
                )}
              </select>
            </label>
            {local ? (
              <p>
                System status, list tasks or help me. Playback uses an installed
                local English voice on the system output when available.{" "}
                {options?.reason}
              </p>
            ) : (
              <>
                <label>
                  Reply language
                  <select
                    value={language}
                    onChange={(e) => lang(e.target.value)}
                  >
                    {Object.entries(options!.languages).map(([k, v]) => (
                      <option value={k} key={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                </label>
                <p>
                  Only push-to-talk audio goes to Gemini. No tools or vault
                  context. Up to {options?.daily} sessions/day, 15 seconds of
                  returned audio per session.
                </p>
                <label className="consent">
                  <input
                    type="checkbox"
                    checked={confirmed}
                    onChange={(e) => confirm(e.target.checked)}
                  />
                  I verified free quota for {model} in this project and billing
                  is disabled. Allow one live session.
                </label>
              </>
            )}
            <label>
              Microphone
              <select value={inputId} onChange={(e) => input(e.target.value)}>
                <option value="">System input</option>
                {devices
                  .filter((d) => d.kind === "audioinput" && d.deviceId)
                  .map((d, i) => (
                    <option key={d.deviceId} value={d.deviceId}>
                      {d.label || "Mic " + (i + 1)}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Playback
              <select
                disabled={local || !("setSinkId" in AudioContext.prototype)}
                value={outputId}
                onChange={(e) => output(e.target.value)}
              >
                <option value="">System output</option>
                {!local &&
                  devices
                    .filter((d) => d.kind === "audiooutput" && d.deviceId)
                    .map((d, i) => (
                      <option key={d.deviceId} value={d.deviceId}>
                        {d.label || "Output " + (i + 1)}
                      </option>
                    ))}
              </select>
            </label>
            <p>
              {options?.seconds ?? 60} seconds · three turns · 10 seconds each.
              JARVIS keeps no recording or transcript.
            </p>
          </>
        ) : (
          <>
            <p>
              {local
                ? "On this PC · English commands"
                : model + " · " + language}{" "}
              · Hold to speak. Press again during playback to interrupt.
            </p>
            <p dir="auto" className="streamText">
              {words || "Your transcript appears here."}
            </p>
            <p dir="auto" className="streamText">
              {reply}
            </p>
          </>
        )}
        {error && <p role="alert">{error}</p>}
      </fieldset>
      <footer>
        {active ? (
          <>
            <button
              className="primary holdTalk"
              type="button"
              disabled={
                !ready || (turns >= (options?.turns ?? 0) && !holding.current)
              }
              onPointerDown={(e) => {
                if (e.button === 0) {
                  e.currentTarget.setPointerCapture(e.pointerId);
                  void start();
                }
              }}
              onPointerUp={end}
              onPointerCancel={() => disconnect()}
              onKeyDown={(e) => {
                if ([" ", "Enter"].includes(e.key) && !e.repeat) {
                  e.preventDefault();
                  void start();
                }
              }}
              onKeyUp={(e) => {
                if ([" ", "Enter"].includes(e.key)) {
                  e.preventDefault();
                  end();
                }
              }}
              onBlur={() => {
                if (holding.current) disconnect();
              }}
            >
              <Mic />
              Hold to talk
            </button>
            <button
              type="button"
              onClick={() => {
                silent.current = !muted;
                mute(!muted);
                if (!muted && !holding.current) {
                  interrupt();
                  phase("Ready");
                }
              }}
            >
              {muted ? "Unmute playback" : "Mute playback"}
            </button>
            <button type="button" onClick={() => disconnect()}>
              Stop session
            </button>
          </>
        ) : (
          <button
            type="button"
            className="primary"
            disabled={!options || !!voice.disabled || (!local && !confirmed)}
            onClick={connect}
          >
            {local ? "Open local session" : "Connect to Gemini Live"}
          </button>
        )}
      </footer>
    </dialog>
  );
}
