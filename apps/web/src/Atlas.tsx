import { useEffect, useRef, useState } from "react";
import {
  Minus,
  Plus,
  Orbit,
  Pause,
  Play,
  RotateCcw,
  Waypoints,
} from "lucide-react";
import { scene, type View } from "./atlasScene";
import type { Node } from "./NeuralMap";
import type { Signal } from "./atlasActivity";
import "./atlas.css";

type Props = View & {
  pick: (n: Node) => void;
  fallback: () => void;
  activity: Signal[];
  voice: number;
};
export default function Atlas(props: Props) {
  const canvas = useRef<HTMLCanvasElement>(null),
    engine = useRef<ReturnType<typeof scene> | null>(null);
  const [paused, pause] = useState(false),
    [orbit, turn] = useState(false),
    [quality, tier] = useState("Auto"),
    [links, toggle] = useState(true),
    [over, hover] = useState<Node>();
  const pick = useRef(props.pick);
  pick.current = props.pick;
  const last = useRef(0);
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  useEffect(() => {
    try {
      engine.current = scene(canvas.current!, {
        pick: (n) => pick.current(n),
        hover,
        fallback: props.fallback,
      });
    } catch {
      props.fallback();
    }
    return () => {
      engine.current?.dispose();
      engine.current = null;
    };
  }, []);
  useEffect(() => {
    engine.current?.update({ ...props, links });
  }, [
    props.nodes,
    props.edges,
    props.selected,
    props.hits,
    props.paths,
    links,
  ]);
  useEffect(() => {
    for (const e of props.activity)
      if (e.id > last.current) {
        last.current = e.id;
        engine.current?.signal(e);
      }
  }, [props.activity]);
  useEffect(() => {
    engine.current?.controls(paused, orbit, quality);
  }, [paused, orbit, quality]);
  useEffect(() => engine.current?.setVoice(props.voice), [props.voice]);
  useEffect(() => {
    if (props.selected) engine.current?.focus(props.selected);
    else engine.current?.reset();
  }, [props.selected]);
  const ids = new Set(props.nodes.map((n) => n.id));
  const total = props.edges.filter(
    (e) => e.confirmed && ids.has(e.src) && ids.has(e.dst),
  ).length;
  const zoom = (n: number) => engine.current?.changeZoom(n);
  return (
    <div className="atlas">
      <canvas
        ref={canvas}
        role="img"
        tabIndex={0}
        aria-label="Neural atlas. Drag or use arrows to orbit, plus and minus to zoom. Use List to browse by keyboard."
        onKeyDown={(e) => {
          const nav: Record<string, () => void> = {
            ArrowUp: () => engine.current?.turn(0, -0.12),
            ArrowDown: () => engine.current?.turn(0, 0.12),
            ArrowLeft: () => engine.current?.turn(-0.12, 0),
            ArrowRight: () => engine.current?.turn(0.12, 0),
            "+": () => zoom(1.2),
            "=": () => zoom(1.2),
            "-": () => zoom(0.83),
            Home: () => engine.current?.reset(),
          };
          if (nav[e.key]) {
            e.preventDefault();
            nav[e.key]();
          }
        }}
      />
      <div className="atlasInfo">
        <b>NEURAL ATLAS</b>
        <span>
          {props.nodes.length} records · {total} confirmed links
        </span>
      </div>
      <div className="atlasNote">
        {over && ids.has(over.id) ? (
          <b>
            {over.subject} · {over.project || "Global"}
          </b>
        ) : total > 180 ? (
          "All records · Background links reduced by quality level"
        ) : props.nodes.length ? (
          "Rings mark records · Fine particles show anatomy"
        ) : (
          "No records in view · Add a memory or change filters"
        )}
      </div>
      <div className="atlasTools">
        <button
          aria-label="Zoom out"
          title="Zoom out"
          onClick={() => zoom(0.82)}
        >
          <Minus />
        </button>
        <button aria-label="Zoom in" title="Zoom in" onClick={() => zoom(1.22)}>
          <Plus />
        </button>
        <button
          aria-label="Reset view"
          title="Reset view"
          onClick={() => {
            turn(false);
            engine.current?.reset();
          }}
        >
          <RotateCcw />
        </button>
        <button
          aria-label="Orbit"
          title={reduced ? "Reduced motion is on" : "Orbit"}
          disabled={reduced}
          aria-pressed={orbit}
          onClick={() => turn(!orbit)}
        >
          <Orbit />
        </button>
        <button
          aria-label="Show connections"
          title="Connections"
          aria-pressed={links}
          onClick={() => toggle(!links)}
        >
          <Waypoints />
        </button>
        <button
          aria-label={paused ? "Resume motion" : "Pause motion"}
          title={paused ? "Resume motion" : "Pause motion"}
          aria-pressed={paused}
          onClick={() => pause(!paused)}
        >
          {paused ? <Play /> : <Pause />}
        </button>
        <select
          aria-label="Graphics quality"
          value={quality}
          onChange={(e) => tier(e.target.value)}
        >
          {["Auto", "Low", "Medium", "High"].map((q) => (
            <option key={q}>{q}</option>
          ))}
        </select>
      </div>
    </div>
  );
}
