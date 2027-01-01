import * as T from "three";
import { colors, edgeId, type Graph, type Node } from "./NeuralMap";
import type { Signal } from "./atlasActivity";

const tau = Math.PI * 2;
function seed(key: string) {
  let x = 2166136261;
  for (const c of key) x = Math.imul(x ^ c.charCodeAt(0), 16777619);
  return () => {
    x = (Math.imul(1664525, x) + 1013904223) >>> 0;
    return x / 4294967296;
  };
}
// The midline separates two folded superellipsoids. X is anterior/posterior.
function cortexPoint(a: number, u: number, side: number, r: number) {
  const t = Math.sqrt(1 - u * u),
    x = t * Math.cos(a),
    z = t * Math.sin(a);
  const ridge =
    Math.sin(14 * x + 6 * u + 1.7 * Math.sin(7 * z + 3 * u)) +
    Math.sin(12 * u - 4 * z + 2 * Math.sin(9 * x + side)) +
    0.6 * Math.cos(22 * z + 5 * x);
  const groove = Math.exp(-ridge * ridge * 4);
  const q = r * (1 - 0.084 * groove + 0.021 * Math.cos(10 * a) * t);
  const h = 0.97 - 0.12 * x;
  return {
    point: new T.Vector3(
      1.6 * x * q,
      0.27 + u * q * h - 0.12 * x - 0.18 * Math.max(0, x) ** 2,
      side * (0.53 + 0.51 * z * q),
    ),
    groove,
  };
}
export function position(n: Pick<Node, "project" | "id">) {
  const rand = seed("node/" + n.id),
    group = seed("region/" + (n.project || n.id));
  const angle = tau * group() + (rand() - 0.5) * (n.project ? 2.5 : 0.6);
  const side = group() > 0.5 ? 1 : -1;
  const latitude = (group() - 0.5) * 1.32 + (rand() - 0.5) * 1.08;
  return cortexPoint(
    angle,
    T.MathUtils.clamp(latitude, -0.96, 0.96),
    side,
    0.27 + 0.73 * Math.sqrt(rand()),
  ).point;
}
function field() {
  const rand = seed("Cortex / volume"),
    points: number[] = [],
    shades: number[] = [],
    sizes: number[] = [];
  for (let i = 0; i < 38000; i++) {
    const a = tau * rand(),
      u = rand() * 2 - 1,
      t = Math.sqrt(1 - u * u),
      side = rand() > 0.5 ? 1 : -1;
    let p: T.Vector3,
      shade = 1;
    if (i % 21 === 0) {
      const q = rand(),
        r = (0.09 + 0.12 * q) * Math.sqrt(rand());
      p = new T.Vector3(
        0.24 + 0.18 * q + Math.cos(a) * r,
        -1.28 + q * 0.93,
        Math.sin(a) * r,
      );
      shade = 0.62;
    } else if (i % 11 === 0) {
      const r = 0.82 + 0.18 * rand();
      p = new T.Vector3(
        0.86 + 0.6 * t * Math.cos(a) * r,
        -0.59 + 0.37 * u * r,
        t * Math.sin(a) * r * 0.7,
      );
      shade = 0.64 + 0.24 * Math.sin(u * 35);
    } else {
      const inner = rand() < 0.2;
      const sample = cortexPoint(
        a,
        u,
        side,
        inner ? 0.94 * Math.cbrt(rand()) : 0.955 + 0.055 * rand(),
      );
      p = sample.point;
      shade = inner ? 0.36 : 1 - 0.83 * sample.groove;
    }
    points.push(...p.toArray());
    const front = (p.x + 1.6) / 3.2,
      top = (p.y + 1.3) / 2.6;
    const k = shade * (0.52 + rand() * 0.64);
    shades.push(
      k * (0.13 + 0.27 * (1 - front)),
      k * (0.31 + 0.41 * front + 0.16 * top),
      k * (0.78 + 0.19 * (1 - front)),
    );
    sizes.push(1.1 + 2.15 * rand());
  }
  return { points, shades, sizes };
}
function dots(
  real: boolean,
  ratio: T.IUniform<number>,
  voice: T.IUniform<number>,
) {
  return new T.ShaderMaterial({
    uniforms: { ratio, voice },
    transparent: true,
    depthWrite: false,
    depthTest: false,
    blending: T.AdditiveBlending,
    vertexShader: `attribute vec3 shade; attribute float diameter; varying vec3 tint; varying float depth;uniform float ratio;uniform float voice;
 void main(){ vec4 p=modelViewMatrix*vec4(position,1.0); depth=clamp((6.4+p.z)*.5,.22,1.0);
 gl_PointSize=clamp(diameter*ratio*5.3/(-p.z),1.,${real ? "68." : "7."});
 gl_Position=projectionMatrix*p; tint=shade*${real ? "1." : "(1.+.38*voice)"};}`,
    fragmentShader: `varying vec3 tint;varying float depth;
 void main(){float d=length(gl_PointCoord-.5)*2.; if(d>1.)discard;
 ${real ? `float c=1.-smoothstep(.09,.26,d); float ring=1.-smoothstep(.015,.05,abs(d-.36)); gl_FragColor=vec4((tint*(c+.52*ring+.52*exp(-d*d*5.))+vec3(c*.45))*(.61+.39*depth),1.);` : `gl_FragColor=vec4(tint*(.25+.68*depth)*exp(-d*d*2.45),1.);`}
 }`,
  });
}
function buffer(points: number[], shades: number[], sizes?: number[]) {
  const g = new T.BufferGeometry();
  g.setAttribute("position", new T.Float32BufferAttribute(points, 3));
  g.setAttribute(
    sizes ? "shade" : "color",
    new T.Float32BufferAttribute(shades, 3),
  );
  if (sizes) g.setAttribute("diameter", new T.Float32BufferAttribute(sizes, 1));
  return g;
}
export type View = Graph & {
  selected?: string;
  hits: Set<string>;
  paths: Set<string>;
  links: boolean;
};
export type AtlasOptions = {
  pick: (n: Node) => void;
  hover: (n?: Node) => void;
  fallback: () => void;
  benchmark?: boolean;
};
export function scene(canvas: HTMLCanvasElement, options: AtlasOptions) {
  const gl = canvas.getContext("webgl2", {
    antialias: false,
    alpha: false,
    // WebKit can discard the last static frame when a native window resizes.
    preserveDrawingBuffer:
      /AppleWebKit/.test(navigator.userAgent) &&
      !/Chrom(e|ium)/.test(navigator.userAgent),
    powerPreference: "high-performance",
  });
  if (!gl) throw Error("WebGL 2 unavailable");
  const renderer = new T.WebGLRenderer({
    canvas,
    context: gl,
    antialias: false,
    alpha: false,
  });
  renderer.setClearColor(0x09131e);
  const stage = new T.Scene(),
    camera = new T.PerspectiveCamera(36, 1, 0.08, 48),
    root = new T.Group();
  stage.add(root);
  const ratio = { value: 1 },
    voice = { value: 0 },
    motion = matchMedia("(prefers-reduced-motion: reduce)");
  const data = field();
  const backdrop = new T.Points(
    buffer(data.points, data.shades, data.sizes),
    dots(false, ratio, voice),
  );
  const records = new T.Points(
    new T.BufferGeometry(),
    dots(true, ratio, voice),
  );
  const wires = new T.LineSegments(
    new T.BufferGeometry(),
    new T.LineBasicMaterial({
      vertexColors: true,
      transparent: true,
      depthWrite: false,
      blending: T.AdditiveBlending,
    }),
  );
  const spark = new T.Points(
    buffer([0, 0, 0], [0.8, 1, 1], [34]),
    dots(true, ratio, voice),
  );
  spark.visible = false;
  root.add(backdrop, wires, records, spark);
  const spots = new Map<string, T.Vector3>(),
    curves = new Map<string, T.QuadraticBezierCurve3>();
  let view: View = {
      nodes: [],
      edges: [],
      hits: new Set(),
      paths: new Set(),
      links: true,
    },
    animation: Signal | undefined,
    queue: Signal[] = [];
  let yaw = -0.48,
    pitch = 0.22,
    zoom = 1,
    targetYaw = yaw,
    targetPitch = pitch,
    targetZoom = zoom;
  let pan = new T.Vector3(),
    target = new T.Vector3();
  let paused = false,
    orbit = false,
    raf = 0,
    last = 0,
    elapsed = 0,
    tier = 2,
    frames = 0,
    cost = 0,
    shown = true,
    dead = false;
  let width = 0,
    height = 0,
    detail = "Auto";
  function renderGraph() {
    const points: number[] = [],
      shades: number[] = [],
      sizes: number[] = [],
      lines: number[] = [],
      lineColors: number[] = [];
    const active = new Set([...view.hits, ...(animation?.nodes || [])]);
    const lit = new Set([...view.paths, ...(animation?.paths || [])]);
    spots.clear();
    curves.clear();
    for (const n of view.nodes) {
      const p = position(n),
        hot = active.has(n.id),
        selected = n.id === view.selected;
      spots.set(n.id, p);
      points.push(...p.toArray());
      const color = new T.Color(colors[n.kind] || "#7edbea");
      shades.push(...(hot ? [0.55, 1, 1] : [color.r, color.g, color.b]));
      sizes.push(
        selected
          ? 43
          : hot
            ? 34
            : view.nodes.length > 2500
              ? 7
              : view.nodes.length > 400
                ? 10
                : 20,
      );
    }
    // Thin only background wiring. Keep every real node, traced path and focused edge.
    const capacity = [180, 640, 1800][tier];
    const stride = Math.max(1, Math.ceil(view.edges.length / capacity));
    let edgeIndex = 0;
    for (const e of view.edges) {
      if (!e.confirmed) continue;
      const a = spots.get(e.src),
        b = spots.get(e.dst);
      if (!a || !b) continue;
      const id = edgeId(e),
        hit = lit.has(id);
      if (!view.links && !hit) continue;
      if (
        edgeIndex++ % stride &&
        !hit &&
        e.src !== view.selected &&
        e.dst !== view.selected
      )
        continue;
      const mid = a.clone().lerp(b, 0.5);
      mid.y += Math.min(0.39, a.distanceTo(b) * 0.2);
      mid.z *= 0.8;
      const curve = new T.QuadraticBezierCurve3(a, mid, b);
      if (hit) curves.set(id, curve);
      const span = curve.getPoints(hit ? 24 : view.edges.length > 2000 ? 3 : 9);
      const strength = hit ? 1 : view.nodes.length > 400 ? 0.021 : 0.095;
      for (let i = 1; i < span.length; i++) {
        lines.push(...span[i - 1].toArray(), ...span[i].toArray());
        for (let j = 0; j < 2; j++)
          lineColors.push(strength * 0.33, strength * 0.85, strength);
      }
    }
    records.geometry.dispose();
    wires.geometry.dispose();
    records.geometry = buffer(points, shades, sizes);
    wires.geometry = buffer(lines, lineColors);
  }
  function size() {
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    if (!width || !height) return;
    ratio.value = Math.min(
      window.devicePixelRatio || 1,
      [0.8, 1.2, 1.65][tier],
    );
    renderer.setPixelRatio(ratio.value);
    renderer.setSize(width, height, false);
    backdrop.geometry.setDrawRange(0, [12500, 23500, 38000][tier]);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    canvas.dataset.tier = String(tier);
    request();
  }
  function request() {
    if (!dead && !raf && !document.hidden && shown)
      raf = requestAnimationFrame(frame);
  }
  function next() {
    elapsed = 0;
    animation = queue.shift();
    spark.visible = false;
    renderGraph();
  }
  function frame(now: number) {
    raf = 0;
    if (dead || !shown || document.hidden || !width || !height) return;
    const dt = last ? Math.min(now - last, 90) : 16;
    last = now;
    const play = !paused && !motion.matches;
    if (play && orbit) targetYaw += dt * 0.000105;
    const lerp = play ? 1 - Math.exp(-dt * 0.009) : 1;
    yaw += (targetYaw - yaw) * lerp;
    pitch += (targetPitch - pitch) * lerp;
    zoom += (targetZoom - zoom) * lerp;
    pan.lerp(target, lerp);
    camera.position.z = (5.24 * Math.max(1, 1.23 / camera.aspect)) / zoom;
    root.rotation.set(pitch, yaw, 0, "YXZ");
    root.position.copy(pan).applyQuaternion(root.quaternion).negate();
    spark.visible = false;
    if (animation && !paused) {
      elapsed += dt;
      const current = animation.paths[Math.floor(elapsed / 520)];
      if (current && play) {
        const curve = curves.get(current);
        if (curve) {
          spark.position.copy(curve.getPoint((elapsed % 520) / 520));
          spark.visible = true;
        }
      }
      if (elapsed > Math.max(1300, animation.paths.length * 520 + 350)) next();
    }
    renderer.render(stage, camera);
    if (detail === "Auto" && dt > 0 && ++frames >= 16) {
      const mean = cost / 15;
      if ((mean > 31 && tier > 0) || (mean < 15 && tier < 2)) {
        tier += mean > 31 ? -1 : 1;
        if (view.edges.length > 180) renderGraph();
        size();
      }
      frames = 0;
      cost = 0;
    } else if (detail === "Auto") cost += dt;
    const moving =
      Math.abs(targetYaw - yaw) +
        Math.abs(targetPitch - pitch) +
        Math.abs(targetZoom - zoom) +
        pan.distanceTo(target) >
      0.0005;
    if (
      moving ||
      (orbit && play) ||
      (!paused && animation) ||
      options.benchmark
    )
      request();
    else last = 0;
  }
  function focus(id: string) {
    const p = spots.get(id);
    if (!p) return;
    target = p.clone().multiplyScalar(0.84);
    targetYaw = -Math.atan2(p.x, p.z);
    targetPitch = 0.08;
    targetZoom = 1.78;
    request();
  }
  function reset() {
    target.set(0, 0, 0);
    targetYaw = -0.48;
    targetPitch = 0.22;
    targetZoom = 1;
    request();
  }
  function changeZoom(factor: number) {
    targetZoom = T.MathUtils.clamp(targetZoom * factor, 0.63, 2.55);
    request();
  }
  function turn(x: number, y: number) {
    targetYaw += x;
    targetPitch = T.MathUtils.clamp(targetPitch + y, -1.42, 1.42);
    request();
  }
  const pointer = new T.Vector2();
  let start: number[] | undefined;
  function pick(e: PointerEvent) {
    const r = canvas.getBoundingClientRect();
    pointer.set(e.clientX - r.left, e.clientY - r.top);
    const matrix = new T.Matrix4()
      .multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse)
      .multiply(root.matrixWorld);
    let hit: Node | undefined,
      best = 14;
    const v = new T.Vector3();
    for (const n of view.nodes) {
      const p = spots.get(n.id);
      if (!p) continue;
      v.copy(p).applyMatrix4(matrix);
      if (v.z > 1 || v.z < -1) continue;
      const d = Math.hypot(
        pointer.x - (width * (v.x + 1)) / 2,
        pointer.y - (height * (1 - v.y)) / 2,
      );
      if (d < best) {
        hit = n;
        best = d;
      }
    }
    return hit;
  }
  canvas.onpointerdown = (e) => {
    start = [e.clientX, e.clientY, targetYaw, targetPitch];
    canvas.setPointerCapture(e.pointerId);
  };
  canvas.onpointermove = (e) => {
    if (!start) {
      options.hover(pick(e));
      return;
    }
    targetYaw = start[2] + (e.clientX - start[0]) * 0.008;
    targetPitch = T.MathUtils.clamp(
      start[3] + (e.clientY - start[1]) * 0.008,
      -1.42,
      1.42,
    );
    request();
  };
  canvas.onpointerup = (e) => {
    if (start && Math.hypot(e.clientX - start[0], e.clientY - start[1]) < 5) {
      const hit = pick(e);
      if (hit) {
        options.pick(hit);
        focus(hit.id);
      }
    }
    start = undefined;
  };
  canvas.onpointerleave = () => options.hover();
  canvas.onpointercancel = () => {
    start = undefined;
  };
  canvas.onwheel = (e) => {
    e.preventDefault();
    changeZoom(Math.exp(-e.deltaY * 0.001));
  };
  let settled = 0;
  const resize = new ResizeObserver(() => {
    size();
    window.clearTimeout(settled);
    settled = window.setTimeout(request, 180);
  });
  resize.observe(canvas);
  const visibility = () => {
    last = 0;
    if (document.hidden) {
      cancelAnimationFrame(raf);
      raf = 0;
    } else request();
  };
  document.addEventListener("visibilitychange", visibility);
  const observe = new IntersectionObserver(([entry]) => {
    shown = entry.isIntersecting;
    visibility();
  });
  observe.observe(canvas);
  canvas.addEventListener("webglcontextlost", options.fallback);
  motion.addEventListener("change", visibility);
  size();
  return {
    reset,
    focus,
    turn,
    changeZoom,
    update(v: View) {
      if (view.nodes !== v.nodes) {
        const next = new Map(v.nodes.map((n) => [n.id, n.updated]));
        const previous = new Map(view.nodes.map((n) => [n.id, n.updated]));
        const priorLinks = new Map(
          view.edges.map((e) => [edgeId(e), e.created]),
        );
        const keptLinks = new Set(
          v.edges
            .filter(
              (e) => e.confirmed && priorLinks.get(edgeId(e)) === e.created,
            )
            .map(edgeId),
        );
        const valid = (s: Signal) =>
          s.paths.every((id) => keptLinks.has(id)) &&
          s.nodes.every((k) => next.has(k) && next.get(k) === previous.get(k));
        queue = queue.filter(valid);
        if (animation && !valid(animation)) {
          animation = queue.shift();
          elapsed = 0;
          spark.visible = false;
        }
      }
      view = v;
      renderGraph();
      request();
    },
    signal(s: Signal) {
      if (queue.length < 24) queue.push(s);
      if (!animation) next();
      request();
    },
    setVoice(level: number) {
      voice.value = motion.matches || paused ? 0 : level;
      request();
    },
    controls(stop: boolean, rotate: boolean, quality: string) {
      paused = stop;
      orbit = rotate;
      detail = quality;
      const nextTier =
        quality === "Auto"
          ? tier
          : quality === "Low"
            ? 0
            : quality === "Medium"
              ? 1
              : 2;
      if (nextTier !== tier) {
        tier = nextTier;
        renderGraph();
      }
      if (paused) voice.value = 0;
      size();
    },
    stats() {
      return { tier, calls: renderer.info.render.calls, nodes: spots.size };
    },
    dispose() {
      dead = true;
      cancelAnimationFrame(raf);
      resize.disconnect();
      clearTimeout(settled);
      observe.disconnect();
      document.removeEventListener("visibilitychange", visibility);
      motion.removeEventListener("change", visibility);
      canvas.removeEventListener("webglcontextlost", options.fallback);
      for (const part of [records, wires, spark, backdrop]) {
        part.geometry.dispose();
        part.material.dispose();
      }
      renderer.dispose();
    },
  };
}
