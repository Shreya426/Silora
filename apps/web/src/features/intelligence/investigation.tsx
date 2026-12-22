import { useState } from "react";
import { api, errorMessage } from "@/lib/api/client";
import { type Run, readable } from "./types";
import { Sources } from "./evidence";
export function Investigation({
  run,
  url,
  update,
  locate,
  locked,
}: {
  run: Run;
  url: string;
  update: (v: Run) => void;
  locate: (id: string) => void;
  locked: boolean;
}) {
  const [category, setCategory] = useState(""),
    [selected, setSelected] = useState(""),
    [note, setNote] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const { findings, nodes, evidence } = run.analysis;
  const list = findings.filter((f) => !category || category === f.category);
  const current = list.find((x) => x.id === selected) || list[0];
  const history = run.decisions.filter((d) => d.finding === current?.id);
  const name = (id: string) => nodes.find((n) => n.id === id)?.label || id;
  async function decide(action: string) {
    setBusy(true);
    setError("");
    try {
      update(
        await api<Run>(url + "/reviews", "POST", {
          finding: current.id,
          expected: history.length,
          action,
          note,
        }),
      );
      setNote("");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="atlas-review">
      <div className="stack">
        <select
          aria-label="Finding category"
          value={category}
          onChange={(e) => {
            setCategory(e.target.value);
            setNote("");
          }}
        >
          <option value="">All categories</option>
          {Array.from(new Set(findings.map((f) => f.category))).map((k) => (
            <option key={k} value={k}>
              {k} ({findings.filter((f) => f.category === k).length})
            </option>
          ))}
        </select>
        {list.map((f) => (
          <button
            className="fact"
            key={f.id}
            aria-pressed={current.id === f.id}
            onClick={() => {
              setSelected(f.id);
              setNote("");
            }}
          >
            <b>{readable(f.rule)}</b>
            <br />
            {name(f.subject)} · {f.currency} ·{" "}
            {run.decisions.filter((d) => d.finding === f.id).at(-1)?.action ||
              (f.category === "coverage" ? "Coverage" : "Automated")}
          </button>
        ))}
      </div>
      {!current ? (
        <p>
          No patterns identified for this selection. Check allocation and
          history coverage.
        </p>
      ) : (
        <div className="stack">
          <h3>
            {readable(current.rule)} · v{current.version}
          </h3>
          <p>{current.explanation}</p>
          <p>
            Observed <b>{current.observed}</b> · Baseline{" "}
            <b>{current.baseline}</b> {current.currency}
          </p>
          {nodes.some((n) => n.id === current.subject) && (
            <button
              className="text-link"
              onClick={() => locate(current.subject)}
            >
              Locate {name(current.subject)} on graph
            </button>
          )}
          {current.constituents.map((id) => (
            <button
              key={id}
              className="text-link"
              onClick={() => {
                setCategory("");
                setSelected(id);
                setNote("");
              }}
            >
              {readable(findings.find((f) => f.id === id)?.rule || id)}
            </button>
          ))}
          {history.map((d) => (
            <p className="fact" key={d.at}>
              {d.action} · {new Date(d.at).toLocaleString()} · {d.actor}
              <br />
              {d.note}
            </p>
          ))}
          {current.category !== "coverage" && !locked && (
            <fieldset disabled={busy}>
              <label>
                Review note
                <textarea
                  maxLength={800}
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                />
              </label>
              <div className="actions">
                {["observed", "dismissed", "deferred"].map((a, i) => (
                  <button
                    className="btn secondary"
                    key={a}
                    onClick={() => decide(a)}
                  >
                    {["Confirm observation", "Dismiss", "Defer"][i]}
                  </button>
                ))}
              </div>
            </fieldset>
          )}
          {error && <p role="alert">{error}</p>}
          <Sources
            proofs={evidence.filter((p) => current.records.includes(p.record))}
          />
        </div>
      )}
    </div>
  );
}
