import { useSelection } from "../assistant/context";
import { useState } from "react";
import { api, errorMessage } from "@/lib/api/client";
import { useResource } from "@/lib/api/use-resource";
import { Sources } from "../intelligence/evidence";
import type { Run } from "../intelligence/types";
import type { Review } from "../reconciliation/contracts";
import { type Turn, type Session, report, download } from "./report";
import "./notebook.css";
const prompts = [
  "Why was this supplier flagged?",
  "What is the outstanding balance?",
  "Trace the payment trail",
  "Show the confirmed relationship path",
  "Explain discrepancies and reversals",
];
type Props = {
  path: string;
  run?: Run;
  locked: boolean;
  reconcile: () => void;
  locate: (id: string) => void;
};
export function Notebook({ path, run, locked, reconcile, locate }: Props) {
  const url = path + "/investigations";
  const sessions = useResource<Session[]>(url);
  const ledger = useResource<Review>(path + "/reconciliation");
  const [turns, setTurns] = useState<Turn[]>([]),
    [objective, setObjective] = useState(""),
    [question, setQuestion] = useState(""),
    [focus, setFocus] = useState(""),
    [target, setTarget] = useState(""),
    [note, setNote] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [preview, setPreview] = useState("");
  const last = turns.at(-1);
  useSelection({
    session: last?.request.session,
    run: run?.id,
    node: focus,
    invoice: focus,
  });
  const closed = last?.answer.status === "closed";
  const invoices =
    ledger.value?.result.records.filter((r) => r.kind === "invoice") ?? [];
  const nodes = run?.analysis.nodes ?? [];
  async function work(task: () => Promise<void>) {
    setBusy(true);
    setError("");
    setPreview("");
    try {
      await task();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  async function open(id: string) {
    const rows = id ? await api<Turn[]>(url + "/" + id) : [];
    const recent = rows.at(-1);
    setTurns(rows);
    setObjective(recent?.request.objective ?? "");
    setQuestion("");
    setNote("");
    const reusable =
      recent && !recent.stale && recent.request.run === (run?.id ?? null);
    setFocus(reusable ? recent.answer.subject || recent.request.focus : "");
    setTarget(
      reusable ? recent.answer.destination || recent.request.target : "",
    );
  }
  async function submit(action: string) {
    const session = last?.request.session ?? crypto.randomUUID();
    await api(url, "POST", {
      session,
      objective,
      question:
        action === "ask"
          ? question
          : action === "record"
            ? "Reviewer note"
            : "Close investigation",
      focus,
      target,
      run: run?.id ?? null,
      note,
      action,
      expected: turns.length,
    });
    sessions.reload();
    await open(session);
  }
  return (
    <div className="stack notebook" aria-busy={busy}>
      <div>
        <h3>Investigation notebook</h3>
        <p>Private to you · Local evidence only · No case data sent to Groq</p>
      </div>
      {(error || sessions.error || ledger.error) && (
        <p role="alert">{error || sessions.error || ledger.error}</p>
      )}
      <fieldset disabled={busy} className="stack">
        <label>
          Investigation history
          <select
            value={last?.request.session ?? ""}
            onChange={(e) => void work(() => open(e.target.value))}
          >
            <option value="">New investigation</option>
            {sessions.value?.map((s) => (
              <option key={s.session} value={s.session}>
                {s.objective} · {new Date(s.at).toLocaleString()} · {s.status}
              </option>
            ))}
          </select>
        </label>
        <label>
          Objective
          <input
            maxLength={300}
            disabled={!!last || locked}
            value={objective}
            onChange={(e) => setObjective(e.target.value)}
            placeholder="Review supplier settlement and unusual activity"
          />
        </label>
        {!closed && !locked && (
          <>
            <div className="notebook-scope">
              <label>
                Evidence subject
                <select
                  value={focus}
                  onChange={(e) => {
                    setFocus(e.target.value);
                    setTarget("");
                  }}
                >
                  <option value="">Identify from question</option>
                  <optgroup label="Invoices">
                    {invoices.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.invoice_refs.join(", ") || r.id} · {r.currency}{" "}
                        {r.amount}
                      </option>
                    ))}
                  </optgroup>
                  <optgroup label="Graph">
                    {nodes
                      .filter((n) => n.kind !== "invoice")
                      .map((n) => (
                        <option key={n.id} value={n.id}>
                          {n.label} · {n.kind} · {n.id.slice(-6)}
                        </option>
                      ))}
                  </optgroup>
                </select>
              </label>
              <label>
                Connect to
                <select
                  aria-label="Connect to"
                  value={target}
                  disabled={!run}
                  onChange={(e) => setTarget(e.target.value)}
                >
                  <option value="">No destination</option>
                  {nodes
                    .filter((n) => n.id !== focus)
                    .map((n) => (
                      <option key={n.id} value={n.id}>
                        {n.label} · {n.kind}
                      </option>
                    ))}
                </select>
              </label>
            </div>
            {!run && (
              <p>
                Open a current analysis above to investigate a graph connection
                or anomaly.
              </p>
            )}
            <div className="actions">
              {prompts.map((p) => (
                <button
                  key={p}
                  className="text-link"
                  onClick={() => setQuestion(p)}
                >
                  {p}
                </button>
              ))}
            </div>
            <label>
              Investigation question
              <textarea
                maxLength={600}
                rows={2}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
              />
            </label>
            <label>
              Investigation note
              <textarea
                rows={2}
                maxLength={800}
                value={note}
                onChange={(e) => setNote(e.target.value)}
              />
            </label>
            <div className="actions">
              <button
                className="btn"
                disabled={!question.trim() || !objective.trim()}
                onClick={() => void work(() => submit("ask"))}
              >
                Investigate
              </button>
              {last && (
                <>
                  <button
                    className="btn secondary"
                    disabled={!note.trim()}
                    onClick={() => void work(() => submit("record"))}
                  >
                    Save note
                  </button>
                  <button
                    className="text-link"
                    onClick={() => {
                      if (confirm("Close this investigation permanently?"))
                        void work(() => submit("close"));
                    }}
                  >
                    Close investigation
                  </button>
                </>
              )}
            </div>
          </>
        )}
        {last && (
          <div className="actions">
            <button
              className="btn secondary"
              onClick={() =>
                void work(async () => {
                  const fresh = await api<Turn[]>(
                    url + "/" + last.request.session,
                  );
                  setTurns(fresh);
                  setPreview(report(path, fresh));
                })
              }
            >
              Generate report
            </button>
            <button className="text-link" onClick={reconcile}>
              Open reconciliation
            </button>
          </div>
        )}
      </fieldset>
      {busy && <p role="status">Checking evidence and saved history…</p>}
      {preview && (
        <div className="fact private-report">
          <h3>Investigation report</h3>
          <p>
            Check the citations and open questions before sharing this private
            copy.
          </p>
          <button className="btn" onClick={() => download(preview)}>
            Export private report
          </button>
          <pre>{preview}</pre>
        </div>
      )}
      {turns
        .slice()
        .reverse()
        .map((t, i) => {
          const a = t.answer;
          return (
            <article className="fact stack" key={t.at}>
              <small>
                {new Date(t.at).toLocaleString()} · {a.status} · {a.period} ·
                reconciliation v{t.version}
              </small>
              {t.stale && (
                <strong>
                  Historical only. Evidence or decisions have changed. Ask again
                  with current sources.
                </strong>
              )}
              <h3>{t.request.question}</h3>
              {a.claims.map((c, j) => (
                <div className="notebook-claim" data-kind={c.kind} key={j}>
                  <strong>
                    {c.kind === "interpretation" ? "AI interpretation" : c.kind}
                  </strong>
                  <p>{c.text}</p>
                  {c.references.map((k) => {
                    const n = a.citations.findIndex((x) => x.record === k);
                    return (
                      <a key={k} href={"#source-" + i + "-" + n}>
                        [Source {n + 1}]{" "}
                      </a>
                    );
                  })}
                </div>
              ))}
              {a.gaps.length > 0 && (
                <div className="open-questions">
                  <h4>Open questions and limitations</h4>
                  {a.gaps.map((g, j) => (
                    <p key={j}>{g}</p>
                  ))}
                </div>
              )}
              {t.request.note && <p>Reviewer note · {t.request.note}</p>}
              {!t.stale &&
                run &&
                run.id === t.request.run &&
                nodes.some((n) => n.id === (a.subject || t.request.focus)) && (
                  <button
                    className="text-link"
                    onClick={() => locate(a.subject || t.request.focus)}
                  >
                    Inspect on graph
                  </button>
                )}
              {a.citations.map((c, j) => (
                <div id={"source-" + i + "-" + j} key={c.record}>
                  <strong>
                    Source {j + 1} · {c.excerpt}
                  </strong>
                  {!t.stale && (
                    <details>
                      <summary>Inspect evidence</summary>
                      <Sources proofs={[c]} />
                    </details>
                  )}
                </div>
              ))}
              <details>
                <summary>Execution history</summary>
                {a.trace.join(" → ")} · {a.elapsed_ms} ms · {a.provider} ·{" "}
                {a.tokens} tokens · {a.workflow}
              </details>
            </article>
          );
        })}
    </div>
  );
}
