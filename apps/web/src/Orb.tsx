import { memo, useEffect, useRef } from "react";

export type OrbState = "idle" | "listening" | "thinking" | "speaking" | "error";

// Warp circles of latitude in three dimensions, then project the near and far
// sides separately. The idle figure is drawn once, even while the clock updates.
export const Orb = memo(function Orb({
  state,
  small = false,
  level = 0,
}: {
  state: OrbState;
  small?: boolean;
  level?: number;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const node = canvas.current!;
    const ctx = node.getContext("2d");
    if (!ctx) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    const size = small ? 112 : 640;
    node.width = node.height = size;
    const tau = Math.PI * 2;
    const tint =
      state === "error"
        ? "255,130,126"
        : state === "speaking"
          ? "156,193,255"
          : "100,225,241";
    let frame = 0,
      last = -100;
    const active = state !== "idle" && state !== "error";
    function draw(time: number) {
      const g = ctx!;
      const animate = active && !reduced.matches;
      if (animate) frame = requestAnimationFrame(draw);
      if (animate && time - last < 65) return;
      last = time;
      const phase = animate ? time / 900 : 0;
      g.setTransform(size / 320, 0, 0, size / 320, size / 2, size / 2);
      g.clearRect(-160, -160, 320, 320);
      if (!small) {
        for (let i = 0; i < 144; i++) {
          const angle = (i * tau) / 144;
          const r = 139 + (i % 12 === 0 ? 5 : 1.8);
          g.beginPath();
          g.moveTo(Math.cos(angle) * 137, Math.sin(angle) * 137);
          g.lineTo(Math.cos(angle) * r, Math.sin(angle) * r);
          g.strokeStyle =
            "rgba(" + tint + "," + (i % 12 === 0 ? 0.53 : 0.18) + ")";
          g.lineWidth = i % 12 === 0 ? 1.1 : 0.75;
          g.stroke();
        }
        for (const start of [0.38, 2.58, 3.52, 5.72]) {
          g.beginPath();
          g.arc(0, 0, 128, start, start + 0.17);
          g.strokeStyle = "rgba(" + tint + ",.42)";
          g.stroke();
        }
      }
      g.globalCompositeOperation = "lighter";
      const rows = small ? 37 : 87,
        dots = small ? 52 : 153;
      for (let j = 1; j < rows; j++) {
        const a = (Math.PI * j) / rows,
          y = Math.cos(a),
          h = Math.sin(a);
        for (let i = 0; i < dots; i++) {
          const angle =
            (tau * i) / dots +
            0.95 * y +
            phase * (state === "thinking" ? 0.54 : 0.12);
          const x = Math.cos(angle) * h,
            z = Math.sin(angle) * h;
          const wave = Math.sin(4 * x - 3.6 * y + 2.4 * z + phase);
          const turn = 0.42 * wave + Math.sin(3 * y + phase) * 0.28;
          const py = y * Math.cos(turn) + z * Math.sin(turn);
          const depth = z * Math.cos(turn) - y * Math.sin(turn);
          const twist = 0.28 * depth - 0.32;
          const r =
            (small ? 145 : 110) *
            (1 +
              0.042 * Math.sin(4 * angle + 3 * y) * h +
              0.04 * wave +
              (state === "listening" ? 0.05 * Math.sin(phase * 4 + 5 * y) : 0));
          const u = (x * Math.cos(twist) - py * Math.sin(twist)) * r;
          const v = (x * Math.sin(twist) + py * Math.cos(twist)) * r;
          const light = 0.5 + 0.5 * Math.sin(y * 6 + angle * 2 + phase);
          const alpha = (depth > 0 ? 0.42 : 0.13) + 0.32 * light;
          g.fillStyle = "rgba(" + tint + "," + alpha + ")";
          const d = (small ? 5.2 : 1.18) * (0.64 + 0.54 * light + 0.14 * depth);
          g.fillRect(u, v, d, d);
        }
      }
      g.globalCompositeOperation = "source-over";
    }
    function reset() {
      cancelAnimationFrame(frame);
      last = -100;
      draw(0);
    }
    reset();
    reduced.addEventListener("change", reset);
    return () => {
      cancelAnimationFrame(frame);
      reduced.removeEventListener("change", reset);
    };
  }, [state, small]);
  return (
    <canvas
      ref={canvas}
      style={{
        scale:
          state === "listening" &&
          !matchMedia("(prefers-reduced-motion: reduce)").matches
            ? 1 + level * 0.12
            : 1,
      }}
      className={small ? "orb smallOrb" : "orb"}
      data-state={state}
      role="img"
      aria-label={"Assistant " + state}
    />
  );
});
