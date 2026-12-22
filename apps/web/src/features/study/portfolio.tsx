import { Trend, Exposure } from "./visuals";
import { PaymentActivity } from "./activity";
import { useState } from "react";
import {
  ArrowUpRight,
  FileText,
  Landmark,
  RotateCcw,
  Wallet,
  ScanSearch,
} from "lucide-react";
import {
  type Ledger,
  type Open,
  day,
  issue,
  inr,
  label,
  forCase,
} from "./ledger";

export function Portfolio({ open, book }: { open: Open; book: Ledger }) {
  const [filter, set] = useState("All cases");
  const { totals, cases } = book;
  const chartMaximum = Math.max(
    1,
    ...cases.flatMap((c) => [Number(c.gross), Number(c.remaining)]),
  );
  const cards = [
    ["Outstanding", totals.remaining, Wallet],
    ["Invoiced", totals.gross, FileText],
    [
      book.version ? "Allocated payments" : "Gross payments",
      totals.paid,
      Landmark,
    ],
    ["Returned", totals.returned, RotateCcw],
  ] as const;
  return (
    <>
      <div className="stats finance-strip">
        {cards.map(([name, value, Icon], i) => (
          <section key={name} className={i ? "" : "total"}>
            <span>
              <Icon />
              {name}
            </span>
            <button
              className="drill"
              onClick={() => open(i === 0 ? "Reconciliation" : "Transactions")}
            >
              <strong>{inr(value)}</strong>
              <ArrowUpRight size={16} />
            </button>
          </section>
        ))}
      </div>
      <div className="insight-grid">
        <Trend book={book} open={open} />
        <Exposure book={book} open={open} />
      </div>
      {book.summary && (
        <section className="card pad row">
          <button
            className="text-link"
            title="Open balances with a returned or unconfirmed payment"
            onClick={() => open("Anomalies")}
          >
            Disputed exposure · {inr(book.summary.disputed)} ↗
          </button>
          <button className="text-link" onClick={() => set("Settled")}>
            {book.summary.settled} of {cases.length} invoices settled
          </button>
          <button
            className="text-link"
            onClick={() =>
              open(
                "Reconciliation",
                book.rows.find((r) => r.status === "Suggested")?.invoice,
              )
            }
          >
            {book.summary.pending} unallocated payment ↗
          </button>
        </section>
      )}
      <div className="split">
        <section className="card pad stack">
          <div className="row">
            <h2>Invoice exposure</h2>
            <select
              aria-label="Filter exposure"
              value={filter}
              onChange={(e) => set(e.target.value)}
            >
              {["All cases", "Open", "Settled"].map((f) => (
                <option key={f}>{f}</option>
              ))}
            </select>
          </div>
          <small>
            Net credit and debit adjustments · {inr(totals.adjustments)}
          </small>
          <p className="legend">
            <i />
            Invoiced <i />
            Outstanding after adjustments
          </p>
          {cases
            .filter(
              (c) =>
                filter === "All cases" ||
                (filter === "Settled") === (c.status === "settled"),
            )
            .map((c) => (
              <button
                key={c.id}
                className="exposure"
                title={
                  c.id +
                  " · " +
                  inr(c.gross) +
                  " invoiced · " +
                  inr(c.remaining) +
                  " outstanding"
                }
                onClick={() => open("Investigations", c.id)}
              >
                <span>
                  {c.buyer}
                  <small>{c.id}</small>
                </span>
                <span>
                  <meter
                    min="0"
                    max={chartMaximum}
                    value={Number(c.gross)}
                    aria-label="Invoiced"
                  />
                  <meter
                    min="0"
                    max={chartMaximum}
                    value={c.remaining}
                    aria-label="Outstanding"
                  />
                </span>
                <b>{inr(c.remaining)}</b>
              </button>
            ))}
        </section>
        <section className="card stack pad">
          <h2>
            <ScanSearch size={18} /> Business signals
          </h2>
          {!cases.some((c) => issue(book, c)) && (
            <p>No open invoice exceptions.</p>
          )}
          {cases
            .filter((c) => issue(book, c))
            .slice(0, 4)
            .map((c) => (
              <button
                className="queue"
                key={c.id}
                onClick={() => open("Investigations", c.id)}
              >
                <small>
                  {c.buyer} · {c.id}
                </small>
                <b>
                  {issue(book, c)} · {inr(c.remaining)} open{" "}
                  <ArrowUpRight size={15} />
                </b>
                <p>{c.action}</p>
                <small>
                  {forCase(book, c.id).length} supporting{" "}
                  {forCase(book, c.id).length === 1 ? "record" : "records"}
                </small>
              </button>
            ))}
        </section>
      </div>
      <PaymentActivity book={book} open={open} />
      <section className="card pad stack">
        <h2>Counterparty intelligence</h2>
        <div className="actions">
          {Array.from(new Set(cases.map((c) => c.buyer))).map((name) => (
            <button
              key={name}
              className="btn secondary"
              onClick={() =>
                open("Counterparties", cases.find((c) => c.buyer === name)?.id)
              }
            >
              {name} ↗
            </button>
          ))}
        </div>
      </section>
      <section className="card pad stack">
        <h2>Recent entries</h2>
        {book.rows
          .slice(-4)
          .reverse()
          .map((r) => (
            <button
              className="row"
              key={r.id}
              onClick={() => open("Documents", r.invoice, r.id)}
            >
              <span>
                {day(r)} · {r.buyer} · {label(r.kind)}
              </span>
              <b>
                {inr(r.amount)} · {r.status}
              </b>
            </button>
          ))}
      </section>
    </>
  );
}
