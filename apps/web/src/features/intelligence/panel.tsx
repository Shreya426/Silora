import { useState } from "react";
import { useResource } from "@/lib/api/use-resource";
import { api, errorMessage } from "@/lib/api/client";
import { type Summary, type Run, readable } from "./types";
import { Notebook } from "../investigations/notebook";
import { Explorer } from "./explorer";
import { Investigation } from "./investigation";
import "./atlas.css";

export function Intelligence({
  notebook = false,
  path,
  locked,
  reconcile,
}: {
  notebook?: boolean;
  path: string;
  locked: boolean;
  reconcile: () => void;
}) {
  const list = useResource<Summary[]>(path);
  const [run, setRun] = useState<Run>(),
    [tab, setTab] = useState(notebook ? "Notebook" : "Graph"),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [selected, setSelected] = useState("");
  async function load(id: string, body?: unknown) {
    setBusy(true);
    setError("");
    setRun(undefined);
    setSelected("");
    try {
      setRun(await api<Run>(path + id, body ? "POST" : "GET", body));
      if (body) list.reload();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  const a = run?.analysis;
  return (
    <div className="stack intelligence">
      <button
        className="btn secondary"
        onClick={() => setTab(tab === "Notebook" ? "Graph" : "Notebook")}
      >
        {tab === "Notebook" ? "Hide notebook" : "Open investigation notebook"}
      </button>
      <form
        className="actions"
        onSubmit={(e) => {
          e.preventDefault();
          const form = new FormData(e.currentTarget);
          void load("", {
            start: form.get("start"),
            end: form.get("end"),
            threshold: form.get("threshold") || null,
            currency: form.get("currency") || null,
            periods: Number(form.get("periods")),
            multiple: Number(form.get("multiple")),
          });
        }}
      >
        <label>
          From
          <input required name="start" type="date" />
        </label>
        <label>
          Through
          <input required name="end" type="date" />
        </label>
        <label>
          Prior windows
          <input
            type="number"
            min="3"
            max="12"
            name="periods"
            defaultValue="4"
          />
        </label>
        <label>
          Frequency multiple
          <input
            type="number"
            min="2"
            max="20"
            name="multiple"
            defaultValue="3"
          />
        </label>
        <label>
          Optional threshold
          <input name="threshold" inputMode="decimal" placeholder="Amount" />
        </label>
        <label>
          Currency
          <input placeholder="INR" name="currency" pattern="[A-Z]{3}" />
        </label>
        <button className="btn" disabled={locked || busy}>
          Analyse period
        </button>
      </form>
      {tab === "Notebook" && (
        <Notebook
          key={run?.id ?? "ledger"}
          path={path.slice(0, -"/intelligence".length)}
          run={run}
          locked={locked}
          reconcile={reconcile}
          locate={(id) => {
            setSelected(id);
            setTab("Graph");
          }}
        />
      )}
      <div className="row">
        <select
          aria-label="Analysis runs"
          disabled={busy}
          value={run?.id || ""}
          onChange={(e) => {
            if (e.target.value) void load("/" + e.target.value);
          }}
        >
          <option value="">Open a saved analysis</option>
          {list.value?.map((r) => (
            <option disabled={r.stale} key={r.id} value={r.id}>
              {r.window.start} – {r.window.end} · v{r.reconciliation} ·{" "}
              {new Date(r.created).toLocaleString()} {r.stale ? "· Stale" : ""}
            </option>
          ))}
        </select>
        <button className="text-link" onClick={reconcile}>
          Go to reconciliation
        </button>
      </div>
      {(error || list.error) && (
        <p className="notice" role="alert">
          {error || list.error}
        </p>
      )}
      {busy ? (
        <p>Checking evidence…</p>
      ) : !run || !a ? (
        <p>
          Choose a period to explore reviewed evidence. Payment patterns require
          confirmed allocations and explicit payer or recipient records.
        </p>
      ) : (
        <>
          <p>
            {run.window.start} – {run.window.end} · {run.window.periods}{" "}
            preceding equal windows included · Reconciliation v
            {run.reconciliation} · {new Date(run.created).toLocaleString()}
          </p>
          <div className="actions">
            {[
              ["Evidence", a.evidence.length],
              ["Relationships", a.edges.filter((e) => e.confirmed).length],
              [
                "Patterns",
                a.findings.filter((f) => f.category !== "coverage").length,
              ],
              [
                "Awaiting review",
                a.findings.filter(
                  (f) =>
                    f.category !== "coverage" &&
                    !run.decisions.some((d) => d.finding === f.id),
                ).length,
              ],
            ].map(([k, v]) => (
              <div className="fact" key={k}>
                {k} <b>{v}</b>
              </div>
            ))}
          </div>
          <details>
            <summary>Coverage and network metrics</summary>
            {Object.entries({ ...a.metrics, ...a.exclusions }).map(
              ([name, v]) => (
                <p key={name}>
                  {readable(name)} · {v}
                </p>
              ),
            )}
          </details>
          <div className="actions">
            {["Graph", "Investigation findings"].map((k) => (
              <button
                className={tab === k ? "btn" : "btn secondary"}
                key={k}
                onClick={() => setTab(k)}
              >
                {k}
              </button>
            ))}
          </div>
          {tab === "Notebook" ? null : tab === "Graph" ? (
            <Explorer
              key={run.id}
              run={run}
              initial={selected}
              url={path + "/" + run.id}
            />
          ) : (
            <Investigation
              key={run.id}
              run={run}
              update={setRun}
              url={path + "/" + run.id}
              locked={locked}
              locate={(id) => {
                setSelected(id);
                setTab("Graph");
              }}
            />
          )}
        </>
      )}
    </div>
  );
}
