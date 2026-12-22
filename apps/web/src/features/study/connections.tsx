import { useState } from "react";
import { Graph } from "../intelligence/graph";
import "../intelligence/atlas.css";
import { source } from "./ledger";
import type { Open } from "./ledger";
import type { Ledger } from "./ledger";
export default function Connections({
  book,
  initial,
  open,
}: {
  book: Ledger;
  initial: string;
  open: Open;
}) {
  const { nodes = [], edges = [], path = [] } = book;
  const run = { analysis: { nodes, edges } };
  const [trace, showPath] = useState(false);
  const [selected, pick] = useState(initial),
    [records, inspect] = useState(
      nodes.find((n) => n.id === initial)?.records || [],
    );
  return (
    <>
      <div className="actions">
        <button
          className="btn secondary"
          aria-pressed={trace}
          onClick={() => {
            showPath(!trace);
            if (trace) {
              pick(initial);
              inspect(nodes.find((n) => n.id === initial)?.records || []);
            } else {
              pick("");
              inspect(path);
            }
          }}
        >
          {trace ? "Close path" : "Trace two Kaveri payments"}
        </button>
        {trace && <p>{path.join(" → ")}</p>}
      </div>
      <Graph
        run={run}
        selected={selected}
        pick={(id) => {
          showPath(false);
          pick(id);
        }}
        inspect={(ids) => {
          showPath(false);
          inspect(ids);
        }}
        route={trace ? path : []}
        fictional
      />
      <section className="card pad stack">
        <h2>Linked evidence</h2>
        <div className="actions">
          {book.rows
            .filter((r) => records.includes(r.id))
            .map((r) => (
              <button
                key={r.id}
                className="btn secondary"
                onClick={() => open("Documents", r.invoice, r.id)}
              >
                {source(r)} · {r.status}
              </button>
            ))}
        </div>
      </section>
    </>
  );
}
