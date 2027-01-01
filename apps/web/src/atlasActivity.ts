import type { Activity } from "./api";
import { edgeId, type Graph, type Node } from "./NeuralMap";
export type TraceRef = {
  src: string;
  revision: number;
  dst: string | null;
  target_revision: number | null;
  relation: string | null;
  edge_created: number | null;
};
export type Signal = {
  id: number;
  label: string;
  nodes: string[];
  paths: string[];
};
export function activitySince(
  events: Activity[],
  cursor: number,
  graph: Graph,
) {
  const nodes = new Map(graph.nodes.map((n) => [n.id, n]));
  const edges = new Map(
    graph.edges.filter((e) => e.confirmed).map((e) => [edgeId(e), e.created]),
  );
  const signals: Signal[] = [];
  function valid(n: Node | undefined, revision: number | null) {
    return (
      n &&
      !n.archived &&
      (!n.expires || n.expires > Date.now() / 1000) &&
      n.updated === revision
    );
  }
  for (const e of events) {
    if (e.id <= cursor) continue;
    cursor = e.id;
    const ids = new Set<string>(),
      paths: string[] = [];
    const changed = nodes.get(e.object_id);
    if (
      [
        "memory.created",
        "memory.updated",
        "cortex.updated",
        "task.created",
      ].includes(e.type) &&
      changed &&
      changed.updated <= e.created &&
      valid(changed, changed.updated)
    )
      ids.add(e.object_id);
    for (const ref of e.trace || []) {
      if (!valid(nodes.get(ref.src), ref.revision)) continue;
      if (ref.dst) {
        const key = [ref.src, ref.relation, ref.dst].join("/");
        if (
          !valid(nodes.get(ref.dst), ref.target_revision) ||
          edges.get(key) !== ref.edge_created
        )
          continue;
        paths.push(key);
        ids.add(ref.dst);
      }
      ids.add(ref.src);
    }
    if (ids.size)
      signals.push({ id: e.id, label: e.type, nodes: [...ids], paths });
  }
  return { cursor, signals };
}
