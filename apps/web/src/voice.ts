import { useEffect, useRef, useState } from "react";
import { base } from "./api";
import type { OrbState } from "./Orb";

export function useVoice(enabled: boolean, paused: boolean) {
  const [level, meter] = useState(0);
  const [mode, setMode] = useState<OrbState>("idle");
  const [notice, report] = useState("");
  const [voices, available] = useState<SpeechSynthesisVoice[]>([]);
  const [waiting, wait] = useState(false);
  const release = useRef<() => void>(() => {});
  const finish = useRef<() => void>(() => {});
  const version = useRef(0);
  const support = !!(
    window.isSecureContext &&
    typeof navigator.mediaDevices?.getUserMedia === "function" &&
    typeof window.AudioWorkletNode === "function"
  );
  const disabled = paused
    ? "Jobs paused"
    : !enabled
      ? "Mic off · start with make run-voice"
      : !support
        ? "Microphone unavailable here"
        : "";

  function cancel() {
    meter(0);
    version.current++;
    release.current();
    release.current = () => {};
    finish.current = () => {};
    wait(false);
    setMode("idle");
    report("");
  }
  useEffect(() => {
    const synth = window.speechSynthesis;
    const changed = () =>
      available(
        synth
          ?.getVoices()
          .filter((v) => v.localService && /^en\b/i.test(v.lang)) ?? [],
      );
    changed();
    synth?.addEventListener("voiceschanged", changed);
    const hide = () => {
      if (document.hidden) cancel();
    };
    document.addEventListener("visibilitychange", hide);
    return () => {
      document.removeEventListener("visibilitychange", hide);
      synth?.removeEventListener("voiceschanged", changed);
      version.current++;
      release.current();
    };
  }, []);
  useEffect(() => {
    if (paused) cancel();
  }, [paused]);
  function fail(message: string) {
    cancel();
    setMode("error");
    report(message);
  }
  function speak(text: string) {
    if (paused || !voices.length) return;
    cancel();
    const token = version.current;
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.voice = voices[0];
    utterance.lang = voices[0].lang;
    let decay = 0;
    const boundary = () => {
      if (token !== version.current) return;
      meter(0.8);
      clearTimeout(decay);
      decay = window.setTimeout(() => {
        if (token === version.current) meter(0);
      }, 165);
    };
    utterance.onboundary = boundary;
    utterance.onstart = () => {
      if (version.current === token) {
        boundary();
        setMode("speaking");
      }
    };
    utterance.onend = () => {
      if (version.current === token) {
        clearTimeout(decay);
        meter(0);
        setMode("idle");
      }
    };
    utterance.onerror = () => {
      if (version.current === token) fail("Local playback failed.");
    };
    release.current = () => {
      clearTimeout(decay);
      window.speechSynthesis.cancel();
    };
    window.speechSynthesis.speak(utterance);
  }

  async function record() {
    if (disabled || waiting) return;
    if (mode === "listening") {
      finish.current();
      return;
    }
    cancel();
    wait(true);
    const token = version.current;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1 },
        video: false,
      });
      const stop = () => stream.getTracks().forEach((track) => track.stop());
      if (version.current !== token) {
        stop();
        return;
      }
      release.current = stop;
      stream.getAudioTracks().forEach((track) =>
        track.addEventListener(
          "ended",
          () => {
            if (token === version.current) fail("Microphone disconnected.");
          },
          { once: true },
        ),
      );
      const context = new AudioContext({ sampleRate: 16000 });
      let timer = window.setTimeout(() => {
        if (token === version.current) fail("Microphone setup timed out.");
      }, 10000);
      const dispose = () => {
        finish.current = () => {};
        window.clearTimeout(timer);
        stop();
        void context.close();
      };
      release.current = dispose;
      if (context.sampleRate !== 16000) throw new Error();
      await context.audioWorklet.addModule("/pcm.js");
      if (version.current !== token) return;
      await context.resume();
      if (version.current !== token) return;
      const node = new AudioWorkletNode(context, "jarvis-capture", {
        numberOfOutputs: 0,
      });
      const samples = new Int16Array(160000);
      let next = 0;
      let length = 0,
        submitted = false;
      node.port.onmessage = ({ data }: { data: Float32Array }) => {
        if (version.current !== token || submitted) return;
        if (length >= next) {
          meter(
            Math.min(
              1,
              Math.sqrt(data.reduce((s, v) => s + v * v, 0) / data.length) * 5,
            ),
          );
          next = length + 1200;
        }
        for (const n of data) {
          if (length >= samples.length) break;
          samples[length++] = Math.round(Math.max(-1, Math.min(1, n)) * 32767);
        }
        if (length === samples.length) finish.current();
      };
      finish.current = async () => {
        if (submitted || token !== version.current) return;
        submitted = true;
        node.port.close();
        dispose();
        const controller = new AbortController();
        release.current = () => controller.abort();
        meter(0);
        setMode("thinking");
        const timeout = window.setTimeout(() => controller.abort(), 12000);
        try {
          const result = await fetch(base + "/voice/query", {
            method: "POST",
            headers: {
              "Content-Type": "application/octet-stream",
              "X-Jarvis-Request": "1",
            },
            body: samples.slice(0, length),
            signal: controller.signal,
          });
          const data = await result.json();
          if (token !== version.current) return;
          if (!result.ok) {
            fail(data.detail || "Voice query unavailable.");
            return;
          }
          report(data.content);
          setMode("idle");
        } catch {
          if (token === version.current)
            fail("Unable to reach local voice recognition.");
        } finally {
          window.clearTimeout(timeout);
          samples.fill(0);
        }
      };
      context.createMediaStreamSource(stream).connect(node);
      window.clearTimeout(timer);
      timer = window.setTimeout(() => finish.current(), 10000);
      wait(false);
      setMode("listening");
    } catch {
      if (token === version.current)
        fail("Microphone unavailable. Check permission or use text.");
    }
  }
  return {
    mode,
    level,
    meter,
    notice,
    waiting,
    record,
    cancel,
    disabled,
    canSpeak: voices.length > 0 && !paused,
    speak,
  };
}
