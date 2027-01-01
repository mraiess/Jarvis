import { useMemo, useRef, useState } from "react";
import { Box, Minus, Plus, Scan } from "lucide-react";
import type { Memory } from "./api";

export type Node = Memory & {
  kind: string;
  project: string | null;
  pinned: number;
  archived: number;
  created: number;
  thread: string | null;
  due: number | null;
};
export type Edge = {
  src: string;
  dst: string;
  relation: string;
  provenance: string;
  confirmed: number;
  created: number;
};
export type Graph = { nodes: Node[]; edges: Edge[] };
export const colors: Record<string, string> = {
  fact: "#7de5eb",
  preference: "#dfadfa",
  project: "#61c3ff",
  decision: "#ffca80",
  person: "#fe9b94",
  note: "#9aacf9",
  source: "#a7d47e",
  handoff: "#55e3b1",
  lead: "#e7a4c7",
  task: "#e6dd84",
  conversation: "#88a8c2",
};
export const edgeId = (e: Edge) => [e.src, e.relation, e.dst].join("/");
const outline =
  "M393 94 C395 40 340 14 294 46 C245 36 207 56 188 98 C144 105 105 149 108 194 C66 227 57 285 84 327 C58 376 90 434 126 446 C127 489 173 521 208 521 C228 565 289 582 332 557 C370 569 396 542 393 493 C381 403 404 328 390 255 C379 201 400 139 393 94Z";
const folds = [
  "M294 46 Q331 64 308 99 T310 153 Q335 187 308 216 T299 268",
  "M188 98 Q207 90 227 109 C261 141 282 113 282 97 M227 109 Q250 136 228 160 Q210 186 226 207",
  "M108 194 Q144 159 163 184 C188 219 219 228 244 207 T277 158",
  "M84 327 Q100 294 146 307 T209 293 Q236 261 268 279 T336 260 Q351 234 390 255",
  "M126 446 Q174 457 183 416 Q193 383 232 392 T307 365 Q321 332 353 343 T394 332",
  "M208 521 C188 474 255 479 253 448 T285 408 Q309 398 327 422 T389 431",
  "M332 557 Q340 530 301 516 Q273 504 290 479 T332 468 Q357 483 354 512",
  "M101 242 C145 213 155 272 195 249 M152 307 Q173 323 146 354 T130 404 M234 294 Q215 320 241 336 T268 368 M353 86 Q326 105 343 128 T354 191 Q345 209 368 220",
  "M183 416 Q173 381 196 359 M253 448 Q208 472 196 448 M327 422 Q360 414 348 383 M155 138 Q177 154 191 140 M252 65 Q230 77 249 91",
];
function layout(nodes: Node[]) {
  const ordered = [...nodes].sort(
    (a, b) =>
      (a.project || "").localeCompare(b.project || "") ||
      a.kind.localeCompare(b.kind) ||
      a.id.localeCompare(b.id),
  );
  // Equal-area spiral patches on the two hemispheres. No synthetic points.
  const positions = ordered.map((_, i) => {
    const j = Math.floor(i / 2),
      side = i % 2 ? 1 : -1,
      count = Math.ceil((nodes.length - (i % 2)) / 2);
    const r = Math.sqrt((j + 0.35) / count),
      a = j * 2.39996 + side * 0.33;
    return {
      x: side * (151 + 128 * r * Math.cos(a)),
      y: 233 * r * Math.sin(a),
      z: Math.sin(3 * a) * 92 * Math.sqrt(1 - r * r),
    };
  });
  // Order points around each lobe so records in one project form adjacent clusters.
  const angle = (x: number, y: number) => Math.atan2(y, Math.abs(x) - 151);
  positions.sort(
    (a, b) =>
      Math.sign(a.x) - Math.sign(b.x) || angle(a.x, a.y) - angle(b.x, b.y),
  );
  return positions.map((point, i) => ({ ...point, n: ordered[i] }));
}
export function NeuralMap({
  nodes,
  edges,
  current,
  pick,
  cited,
  used,
  flash,
}: Graph & {
  current?: Node;
  pick: (n: Node) => void;
  cited: Set<string>;
  used: Set<string>;
  flash: string;
}) {
  const [zoom, scale] = useState(1),
    [x, yaw] = useState(0),
    [pan, move] = useState([0, 0]),
    [depth, toggle] = useState(false),
    [over, hover] = useState<Node>();
  const drag = useRef<number[]>([]);
  const coords = useMemo(() => layout(nodes), [nodes]);
  const points = new Map(
    coords.map(({ n, x: dx, y, z }) => {
      const f = depth ? 840 / (840 - z * Math.cos(x) + dx * Math.sin(x)) : 1;
      return [
        n.id,
        {
          n,
          x: 400 + (depth ? dx * Math.cos(x) + z * Math.sin(x) : dx) * f,
          y: 300 + y * f,
          f,
        },
      ];
    }),
  );
  const label = points.get((over || current)?.id || "");
  function change(z: number) {
    scale(Math.min(5, Math.max(0.55, z)));
  }
  return (
    <div className="neural">
      <svg
        className="map"
        viewBox="0 0 800 600"
        role="img"
        aria-label={
          "Cortex map of " +
          nodes.length +
          " records. Switch to List for keyboard selection."
        }
        onWheel={(e) => change(zoom * Math.exp(-e.deltaY * 0.001))}
        onPointerDown={(e) => {
          drag.current = [e.clientX, e.clientY, ...pan, x];
          if (!(e.target as Element).closest("[data-node]"))
            e.currentTarget.setPointerCapture(e.pointerId);
        }}
        onPointerMove={(e) => {
          if (!drag.current.length) return;
          const [a, b, left, top, angle] = drag.current,
            s = Math.max(
              800 / e.currentTarget.clientWidth,
              600 / e.currentTarget.clientHeight,
            );
          if (depth && !e.shiftKey) yaw(angle + (e.clientX - a) * 0.009);
          else move([left + (e.clientX - a) * s, top + (e.clientY - b) * s]);
        }}
        onPointerUp={() => (drag.current = [])}
        onPointerCancel={() => (drag.current = [])}
        onPointerLeave={() => {
          drag.current = [];
          hover(undefined);
        }}
      >
        <g
          transform={`translate(${400 + pan[0]} ${300 + pan[1]}) scale(${zoom}) translate(-400 -300)`}
        >
          {[-1, 1].map((side) => (
            <g
              key={side}
              transform={`translate(400 0) scale(${side * (depth ? Math.cos(x) : 1)} 1) translate(-400 0)`}
              fill="none"
              stroke="#345a67"
            >
              <path d={outline} fill="#122027" strokeWidth="2" />
              {folds.map((d, i) => (
                <g key={i}>
                  <path
                    d={d}
                    stroke="#0f191f"
                    strokeWidth="11"
                    strokeLinecap="round"
                  />
                  <path d={d} opacity=".67" />
                </g>
              ))}
            </g>
          ))}
          {edges.map((e) => {
            const a = points.get(e.src),
              b = points.get(e.dst);
            if (!a || !b) return null;
            const active = used.has(edgeId(e)),
              adjacent = [e.src, e.dst].includes(current?.id || "");
            return (
              <path
                key={edgeId(e)}
                d={`M${a.x},${a.y} Q${(a.x + b.x) / 2 + 0.15 * (a.y - b.y)},${(a.y + b.y) / 2 + 0.15 * (b.x - a.x)} ${b.x},${b.y}`}
                fill="none"
                stroke={
                  active ? "#b9fcff" : e.confirmed ? "#60b4c1" : "#b69fe3"
                }
                strokeWidth={active ? 3 : adjacent ? 2 : 1.4}
                strokeDasharray={e.confirmed ? undefined : "5 6"}
                opacity={active || adjacent ? 1 : 0.55}
              />
            );
          })}
          {[...points.values()]
            .sort((a, b) => a.f - b.f)
            .map(({ n, x, y, f }) => {
              const bright = cited.has(n.id),
                selected = current?.id === n.id,
                r = (nodes.length > 220 ? 3.6 : n.pinned ? 9 : 6.5) * f;
              return (
                <g
                  key={n.id}
                  transform={`translate(${x} ${y})`}
                  data-node={n.id}
                  data-hit={bright}
                  onClick={() => pick(n)}
                  onPointerEnter={() => hover(n)}
                  onPointerLeave={() => hover(undefined)}
                  style={{ color: colors[n.kind], cursor: "pointer" }}
                >
                  <circle
                    r={r + 6}
                    fill="currentColor"
                    fillOpacity=".13"
                    stroke={bright ? "#b9fcff" : selected ? "white" : "none"}
                    strokeWidth={bright ? 2.5 : 1.5}
                  />
                  <circle
                    r={r}
                    fill="currentColor"
                    stroke="#0b171c"
                    strokeWidth="1.5"
                  />
                  {flash === n.id && (
                    <circle
                      className="signal"
                      r={r + 3}
                      stroke="currentColor"
                      fill="none"
                    />
                  )}
                </g>
              );
            })}
          {label && (
            <g
              transform={`translate(${Math.min(605, Math.max(5, label.x - 90))} ${label.y - 48})`}
              pointerEvents="none"
            >
              <rect
                width="180"
                height="28"
                rx="5"
                fill="#202932"
                stroke="#45636b"
              />
              <text
                x="90"
                y="18"
                textAnchor="middle"
                fill="#eafafa"
                fontSize="13"
              >
                {label.n.subject.slice(0, 22)}
              </text>
            </g>
          )}
        </g>
      </svg>
      <div className="mapTools">
        <button aria-label="Zoom out" onClick={() => change(zoom / 1.25)}>
          <Minus />
        </button>
        <button
          aria-label="Fit graph"
          onClick={() => {
            scale(1);
            move([0, 0]);
            yaw(0);
          }}
        >
          <Scan />
        </button>
        <button aria-label="Zoom in" onClick={() => change(zoom * 1.25)}>
          <Plus />
        </button>
        <button
          aria-pressed={depth}
          onClick={() => {
            toggle(!depth);
            yaw(0.36);
          }}
        >
          <Box />
          3D
        </button>
        {depth && <small>Drag to rotate · Shift to pan</small>}
      </div>
    </div>
  );
}
