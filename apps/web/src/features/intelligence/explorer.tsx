import { useSelection } from "../assistant/context";
import { useState } from "react";
import { api, errorMessage } from "@/lib/api/client";
import { Graph } from "./graph";
import { Sources } from "./evidence";
import { type Run, readable } from "./types";
export function Explorer({
  run,
  url,
  initial,
}: {
  run: Run;
  url: string;
  initial: string;
}) {
  const { nodes, edges, evidence } = run.analysis;
  const [selected, setSelected] = useState(initial),
    [target, setTarget] = useState(""),
    [route, setRoute] = useState<string[]>([]),
    [message, setMessage] = useState(""),
    [refs, setRefs] = useState<string[]>(
      nodes.find((n) => n.id === initial)?.records || [],
    );
  useSelection({ run: run.id, node: selected });
  const name = (key: string) => nodes.find((n) => n.id === key)?.label || key;
  const current = nodes.find((n) => n.id === selected);
  function pick(id: string) {
    setSelected(id);
    setRoute([]);
    setTarget("");
    setMessage("");
    setRefs(nodes.find((n) => n.id === id)?.records || []);
  }
  async function find() {
    try {
      const path = await api<string[]>(
        url + "/path?" + new URLSearchParams({ source: selected, target }),
      );
      setRoute(path);
      setMessage(path.length ? "" : "No confirmed path in this snapshot.");
      setRefs(
        edges
          .filter(
            (e) =>
              e.confirmed &&
              path.includes(e.source) &&
              path.includes(e.target) &&
              Math.abs(path.indexOf(e.source) - path.indexOf(e.target)) === 1,
          )
          .flatMap((e) => e.records),
      );
    } catch (e) {
      setMessage(errorMessage(e));
    }
  }
  if (!nodes.length)
    return (
      <p>
        No dated, reviewed evidence in this period and its historical windows.
      </p>
    );
  return (
    <>
      <Graph
        run={run}
        selected={selected}
        pick={pick}
        route={route}
        inspect={setRefs}
      />
      <div className="atlas-review">
        <div className="stack">
          <select
            aria-label="Inspect node"
            value={selected}
            onChange={(e) => pick(e.target.value)}
          >
            <option value="">Choose a node</option>
            {nodes.map((n) => (
              <option key={n.id} value={n.id}>
                {n.label} · {n.id.slice(0, 7)}
              </option>
            ))}
          </select>
          {current && (
            <>
              <strong>
                {current.label} · {current.kind}
              </strong>
              <p>
                Component {current.component} · Degree {current.degree} ·
                Centrality {current.centrality.toFixed(3)} · Betweenness{" "}
                {current.bridge?.toFixed(3) ?? "Not computed"}
              </p>
              <select
                aria-label="Path destination"
                value={target}
                onChange={(e) => setTarget(e.target.value)}
              >
                <option value="">Path to…</option>
                {nodes
                  .filter((n) => n.id !== selected)
                  .map((n) => (
                    <option key={n.id} value={n.id}>
                      {n.label} · {n.id.slice(0, 7)}
                    </option>
                  ))}
              </select>
              <button
                className="btn secondary"
                disabled={!target}
                onClick={find}
              >
                Find confirmed path
              </button>
              {edges
                .filter((e) => [e.source, e.target].includes(selected))
                .map((e, i) => (
                  <button
                    className="text-link"
                    key={i}
                    onClick={() => setRefs(e.records)}
                  >
                    {name(e.source)} → {readable(e.relation)} → {name(e.target)}{" "}
                    · {e.confirmed ? "Confirmed" : "Unconfirmed"}
                  </button>
                ))}
            </>
          )}
        </div>
        <div>
          {route.length > 0 && <p>{route.map(name).join(" → ")}</p>}
          {message && <p>{message}</p>}
          <Sources
            proofs={evidence
              .filter((p) => refs.includes(p.record))
              .sort((a, b) => a.day.localeCompare(b.day))}
          />
        </div>
      </div>
    </>
  );
}
