import { useState } from "react";
import { useResource } from "@/lib/api/use-resource";
import { api, errorMessage } from "@/lib/api/client";
import { Feedback } from "@/components/ui/shared";
import { type Review, label, overview } from "./contracts";
import { DecisionForm, type Save } from "./decision";
import { EvidenceRecord } from "./evidence";
export function Reconciliation({
  path,
  locked,
}: {
  path: string;
  locked: boolean;
}) {
  const resource = useResource<Review>(path);
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [search, setSearch] = useState(""),
    [tab, setTab] = useState("Records");
  const data = resource.value;
  if (!data) return <Feedback {...resource} />;
  const { result, version, digest, stale, history } = data;
  const start = !version || stale;
  const disabled = locked || busy || start;
  const save: Save = async (command) => {
    setBusy(true);
    setError("");
    try {
      await api<Review>(path, "POST", {
        ...command,
        request_id: crypto.randomUUID(),
        version,
        digest,
      });
      resource.reload();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  const names = new Map(result.records.map((r) => [r.id, label(r)]));
  const name = (id: string) => names.get(id) || id;
  const match = (value: string) =>
    value.toLowerCase().includes(search.trim().toLowerCase());
  const summary = new Map<string, number>();
  for (const item of result.findings)
    if (!item.resolved)
      summary.set(item.code, (summary.get(item.code) || 0) + 1);
  return (
    <div
      className="stack reconciliation"
      style={{ overflowWrap: "anywhere", minWidth: 0 }}
    >
      <div className="row">
        <strong>
          {start ? "Current evidence preview" : "Version " + version}
        </strong>
        <button
          className="btn secondary"
          disabled={busy}
          onClick={() => {
            setError("");
            resource.reload();
          }}
        >
          Refresh reconciliation
        </button>
      </div>
      <p>
        Current case · All evidence dates, including undated records · Confirmed
        extractions only
      </p>
      {stale && (
        <p className="notice">
          Evidence changed. Earlier decisions remain in history. Start a fresh
          version to allocate against current records.
        </p>
      )}
      {error && (
        <p role="alert" className="notice">
          {error}
        </p>
      )}
      {!result.records.length ? (
        <p>Process a document and confirm its extraction to begin.</p>
      ) : (
        <>
          <div className="balance-counts">
            {overview(result.counts).map(([title, n]) => (
              <span className="fact" key={title}>
                {title} <b>{n}</b>
              </span>
            ))}
          </div>
          <p className="outstanding">
            Outstanding across invoices ·{" "}
            {Object.entries(result.outstanding)
              .map(([c, n]) => c + " " + n)
              .join(" · ") || "No positive balances"}
          </p>
          {start && !locked && (
            <button
              className="btn"
              disabled={busy}
              onClick={() =>
                save({
                  action: "start",
                  target: "",
                  note: "",
                  amount: null,
                  include_fee: false,
                })
              }
            >
              Start review version
            </button>
          )}
        </>
      )}
      <div className="actions">
        {["Records", "Comparisons", "Findings", "History"].map((t) => (
          <button
            key={t}
            aria-pressed={tab === t}
            className={tab === t ? "btn" : "btn secondary"}
            onClick={() => {
              setTab(t);
              setSearch("");
            }}
          >
            {t}
          </button>
        ))}
      </div>
      <p className="tab-guide">
        {
          {
            Records: "Inspect the source and balance of each financial record.",
            Comparisons:
              "A suggested match does not reduce an invoice balance. Review the evidence before confirming.",
            Findings:
              "Check differences and missing evidence before resolving a finding.",
            History: "Trace allocations and reviewer decisions by version.",
          }[tab]
        }
      </p>
      <label>
        Filter {tab.toLowerCase()}
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </label>
      <div key={version + digest} className="stack">
        {tab === "Records" &&
          result.records.map((r, i) =>
            match(label(r) + " " + result.balances[i].status) ? (
              <EvidenceRecord
                key={r.id}
                item={r}
                balance={result.balances[i]}
              />
            ) : null,
          )}
        {tab === "Comparisons" && (
          <>
            {result.links.map((link) => (
              <article className="fact" key={link.first + link.second}>
                {name(link.first)} ↔ {name(link.second)}
                <p>
                  Supporting comparison · {link.rule.replaceAll("_", " ")} · No
                  allocation
                </p>
                {link.conflicts.length > 0 && (
                  <p>Conflicts · {link.conflicts.join(", ")}</p>
                )}
              </article>
            ))}
            {!result.candidates.length && (
              <p>
                No comparisons yet. Check invoice references, statement rows and
                reviewed party links.
              </p>
            )}
            {result.candidates.map((p) => {
              const current = result.decisions[p.id];
              const title = name(p.invoice) + " ↔ " + name(p.event);
              if (
                !match(
                  title + " " + (current?.action || "") + p.conflicts.join(" "),
                )
              )
                return null;
              return (
                <details
                  key={p.id}
                  className="fact"
                  data-review={
                    current?.action || (p.eligible ? "suggested" : "unresolved")
                  }
                >
                  <summary>
                    {title} ·{" "}
                    {current?.action ||
                      (p.eligible ? "Candidate" : "Unresolved")}{" "}
                    {current?.amount}
                  </summary>
                  {p.original && <p>Original payment · {name(p.original)}</p>}
                  {(
                    ["matched", "differences", "missing", "conflicts"] as const
                  ).map((k) => (
                    <p key={k}>
                      <strong>{k}</strong> ·{" "}
                      {p[k].join(", ").replaceAll("_", " ") || "None"}
                    </p>
                  ))}
                  {!p.eligible && (
                    <p>
                      Allocation blocked. Resolve conflicts or supply a verified
                      reference or party link.
                    </p>
                  )}
                  <DecisionForm
                    target={p.id}
                    pair={p}
                    previous={current}
                    save={save}
                    disabled={disabled}
                    fee={result.records.find((r) => r.id === p.event)?.fee}
                  />
                </details>
              );
            })}
          </>
        )}
        {tab === "Findings" && (
          <>
            <p>
              {Array.from(
                summary,
                ([k, n]) => k.replaceAll("_", " ") + " " + n,
              ).join(" · ") || "No open findings"}
            </p>
            {result.findings.map((f) =>
              match(
                f.code.replaceAll("_", " ") +
                  " " +
                  f.records.map(name).join(" "),
              ) ? (
                <details className="fact" key={f.id}>
                  <summary>
                    {f.code.replaceAll("_", " ")} · {f.kind} ·{" "}
                    {f.resolved ? "Resolved" : "Open"}
                  </summary>
                  {f.records.map((id) => (
                    <p key={id}>{name(id)}</p>
                  ))}
                  {[
                    "date_mismatch",
                    "amount_mismatch",
                    "missing_invoice_reference",
                    "insufficient_evidence",
                  ].includes(f.code) ? (
                    <DecisionForm
                      save={save}
                      disabled={disabled}
                      target={f.id}
                      resolved={f.resolved}
                    />
                  ) : (
                    <p>Requires new evidence or a revised allocation.</p>
                  )}
                </details>
              ) : null,
            )}
          </>
        )}
        {tab === "History" && (
          <>
            {!history.length && <p>No saved decisions.</p>}
            {history.map((h) =>
              match(JSON.stringify(h)) ? (
                <article key={h.version} className="fact">
                  <b>
                    v{h.version} · {h.command.action} {h.command.amount}{" "}
                    {h.command.include_fee && "with fee"}
                  </b>
                  <p>{h.command.target.split("|").map(name).join(" · ")}</p>
                  <p>{h.command.note}</p>
                  <small>
                    {h.actor} · {new Date(h.created_at).toLocaleString()}
                  </small>
                </article>
              ) : null,
            )}
          </>
        )}
      </div>
    </div>
  );
}
