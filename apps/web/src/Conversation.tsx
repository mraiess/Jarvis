import { VoiceChannel } from "./VoiceChannel";
import { Sharing } from "./Sharing";
import { Threads, openRecall, openSources } from "./Cortex";
import { useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  CalendarDays,
  Clock3,
  Command,
  History,
  Mic,
  MicOff,
  NotebookPen,
  Square,
  Volume2,
  X,
} from "lucide-react";
import { zone, dayKey, utcFallback } from "./api";
import { Orb } from "./Orb";
import { useVoice } from "./voice";
import type { Common } from "./Workspace";

type Props = Common & {
  openCommands: () => void;
  offline: boolean;
  failed: boolean;
  thinking: boolean;
};
export function Conversation({
  data,
  busy,
  update,
  openCommands,
  offline,
  failed,
  thinking,
}: Props) {
  const [sharing, share] = useState(false);
  const held = useRef(false);
  const [message, set] = useState("");
  const tail = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  const voice = useVoice(
    data.system.local_voice,
    data.system.paused || offline,
  );
  const state =
    offline || (failed && voice.mode === "idle")
      ? "error"
      : thinking
        ? "thinking"
        : voice.mode;
  const listening = voice.mode === "listening",
    speaking = voice.mode === "speaking";
  const [focused, focus] = useState(false);
  const hasHistory = !!data.conversations.length;
  const empty = !hasHistory || focused || listening;
  useEffect(() => {
    tail.current?.scrollIntoView({ block: "nearest" });
  }, [data.conversations[0]?.id, empty]);
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (document.querySelector("dialog[open]")) return;
      if (e.key === "Escape") {
        held.current = false;
        voice.cancel();
      }
      if (
        e.code === "Space" &&
        e.altKey &&
        !e.repeat &&
        !busy &&
        !voice.disabled &&
        !voice.waiting &&
        voice.mode === "idle"
      ) {
        e.preventDefault();
        held.current = true;
        voice.record();
      }
    };
    const release = (e: KeyboardEvent) => {
      if (e.code !== "Space" || !held.current) return;
      held.current = false;
      if (listening) voice.record();
      else if (voice.waiting) voice.cancel();
    };
    const blur = () => {
      if (held.current) {
        held.current = false;
        voice.cancel();
      }
    };
    window.addEventListener("keydown", key);
    window.addEventListener("keyup", release);
    window.addEventListener("blur", blur);
    return () => {
      window.removeEventListener("keydown", key);
      window.removeEventListener("keyup", release);
      window.removeEventListener("blur", blur);
    };
  });
  async function send(content: string) {
    if (!content.trim() || busy) return;
    voice.cancel();
    if (/^(where was i\??|\/ask .+)$/i.test(content.trim()))
      return openRecall(content.trim().replace(/^\/ask /i, ""));
    if (
      await update("/conversations", "POST", {
        content: content.trim(),
        timezone: zone,
      })
    ) {
      focus(false);
      set("");
      box.current?.focus();
    }
  }
  const hour = utcFallback() ? new Date().getUTCHours() : new Date().getHours();
  return (
    <section className="conversation" aria-label="Conversation">
      <Threads data={data} />
      {sharing && (
        <Sharing
          data={data}
          text={message}
          close={() => share(false)}
          sent={() => {
            share(false);
            set("");
            focus(false);
          }}
        />
      )}
      {empty ? (
        <div className="welcome">
          <Orb level={voice.level} state={state} />
          <h2>
            {offline
              ? "Connection interrupted"
              : listening
                ? "Listening…"
                : state === "thinking"
                  ? "Thinking…"
                  : "Good " +
                    (hour < 12
                      ? "morning"
                      : hour < 18
                        ? "afternoon"
                        : "evening") +
                    "."}
          </h2>
          <p>
            {offline
              ? "Reconnect to send a message."
              : "What would you like to do?"}
          </p>
          <div className="starters">
            <button disabled={busy} onClick={() => send("What’s on today?")}>
              <CalendarDays />
              My day
            </button>
            <a href="#tasks">
              <Clock3 />
              Set a reminder
            </a>
            <a href="#memory">
              <NotebookPen />
              Save a fact
            </a>
          </div>
        </div>
      ) : (
        <div
          className="messages"
          role="log"
          aria-label="Recent messages"
          tabIndex={0}
        >
          <div className="thread">
            {[...data.conversations].reverse().map((m, i) => {
              const assistant = m.role === "assistant";
              const date = new Date(m.created * 1000);
              const before = data.conversations[data.conversations.length - i];
              const day = dayKey(date);
              return (
                <div key={m.id}>
                  {(!before ||
                    day !== dayKey(new Date(before.created * 1000))) && (
                    <div className="day">
                      <span>
                        {day === dayKey(new Date())
                          ? "Today"
                          : date.toLocaleDateString("en-GB", {
                              timeZone: zone,
                              day: "numeric",
                              month: "long",
                            })}
                      </span>
                    </div>
                  )}
                  <article className={"line " + m.role}>
                    {assistant ? (
                      <img src="/jarvis.svg" alt="" />
                    ) : (
                      <span className="person">O</span>
                    )}
                    <div>
                      <div className="sender">
                        <strong>{assistant ? "JARVIS" : "You"}</strong>
                        <time>
                          {date.toLocaleTimeString("en-GB", {
                            timeZone: zone,
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </time>
                        {assistant && voice.canSpeak && (
                          <button
                            className="icon read"
                            aria-label="Read reply aloud"
                            title="Read with local system voice"
                            onClick={() => voice.speak(m.content)}
                          >
                            <Volume2 />
                          </button>
                        )}
                      </div>
                      <p dir="auto">{m.content}</p>
                      {m.sources > 0 && (
                        <button onClick={() => openSources(m.id)}>
                          Check supplied sources · {m.sources}
                        </button>
                      )}
                    </div>
                  </article>
                </div>
              );
            })}
            <div ref={tail} />
          </div>
        </div>
      )}
      <div className="composeDock">
        {(voice.notice ||
          listening ||
          speaking ||
          voice.waiting ||
          voice.mode === "thinking") && (
          <div className="voiceNote" role="status">
            {listening
              ? "Listening for “system status”, “list tasks” or “help me” · 10 s maximum"
              : speaking
                ? "Reading aloud"
                : voice.waiting
                  ? "Waiting for microphone permission…"
                  : voice.mode === "thinking"
                    ? "Processing locally…"
                    : voice.notice}
            <button
              aria-label="Dismiss voice"
              className="icon"
              onClick={voice.cancel}
            >
              <X />
            </button>
          </div>
        )}
        <form
          className="compose"
          onSubmit={(e) => {
            e.preventDefault();
            send(message);
          }}
        >
          <textarea
            aria-label="Message"
            ref={box}
            placeholder="Message JARVIS…"
            maxLength={4000}
            value={message}
            readOnly={busy}
            onChange={(e) => set(e.target.value)}
            rows={2}
            onKeyDown={(e) => {
              if (
                e.key === "Enter" &&
                !e.shiftKey &&
                !e.nativeEvent.isComposing
              ) {
                e.preventDefault();
                send(message);
              }
            }}
          />
          <div className="composeRow">
            {hasHistory && !listening && (
              <button
                type="button"
                className="icon focusOrb"
                aria-label={focused ? "Show conversation" : "Show voice orb"}
                title={focused ? "Show conversation" : "Show voice orb"}
                onClick={() => focus(!focused)}
              >
                {focused ? (
                  <History />
                ) : (
                  <Orb level={voice.level} state={state} small />
                )}
              </button>
            )}
            <button
              type="button"
              className="tools"
              aria-label="Commands"
              onClick={openCommands}
            >
              <Command />
              Commands
            </button>
            <button
              type="button"
              disabled={busy || !message.trim()}
              onClick={() => openRecall(message)}
            >
              Recall
            </button>
            <button
              type="button"
              disabled={busy || !message.trim()}
              onClick={() => {
                voice.cancel();
                share(true);
              }}
            >
              Preview
            </button>
            <div className="grow" />
            <VoiceChannel voice={voice} />
            <span className="micHint">
              {voice.disabled
                ? "Mic off"
                : listening
                  ? "Finish"
                  : "Hold Alt+Space"}
            </span>
            <button
              type="button"
              className="icon"
              title={
                voice.disabled ||
                (listening ? "Finish voice query" : "Start a local voice query")
              }
              aria-label={
                voice.disabled ||
                (listening ? "Finish voice query" : "Start a local voice query")
              }
              disabled={
                !!voice.disabled ||
                busy ||
                voice.waiting ||
                voice.mode === "thinking"
              }
              onClick={voice.record}
            >
              {listening ? <Square /> : voice.disabled ? <MicOff /> : <Mic />}
            </button>
            <button
              className="send primary"
              aria-label="Send"
              title="Send · Enter"
              disabled={busy || !message.trim()}
            >
              <ArrowUp />
            </button>
          </div>
        </form>
        <div className="composeHelp">
          <span>
            {empty ? "Local commands · Mock mode" : "Local history · Mock mode"}
          </span>
          <span>Enter to send · Shift + Enter for new line</span>
        </div>
      </div>
    </section>
  );
}
