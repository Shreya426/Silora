import { useState, useSyncExternalStore } from "react";
import { day, inr, label, source, type Ledger, type Open } from "./ledger";

const subscribe = () => () => {};
export function PaymentActivity({ book, open }: { book: Ledger; open: Open }) {
  const interactive = useSyncExternalStore(
    subscribe,
    () => true,
    () => false,
  );
  const [from, start] = useState(""),
    [to, end] = useState("");
  const date = (v: string | number) =>
    typeof v === "number" ? "2026-12-" + String(v).padStart(2, "0") : v;
  const entries = book.rows.filter(
    (r) =>
      ["payment", "reversal", "refund"].includes(r.kind) &&
      r.status === "Confirmed" &&
      /^\d{4}-\d{2}-\d{2}$/.test(date(r.day)),
  );
  const rows = entries.filter(
    (r) => (!from || date(r.day) >= from) && (!to || date(r.day) <= to),
  );
  const maximum = rows.reduce(
    (m, r) => Math.max(m, Math.abs(Number(r.amount))),
    1,
  );
  return (
    <section className="card pad stack">
      <div className="row">
        <h2>Payment activity</h2>
        <button
          className="text-link"
          onClick={() => {
            start("");
            end("");
          }}
        >
          All dates
        </button>
      </div>
      <p>
        Dated, confirmed allocations and returns. Each bar opens its source. The
        date range applies to this chart only.
      </p>
      <div className="actions">
        <label>
          From{" "}
          <input
            disabled={!interactive}
            type="date"
            value={from}
            max={to}
            onChange={(e) => start(e.target.value)}
          />
        </label>
        <label>
          Through{" "}
          <input
            disabled={!interactive}
            type="date"
            value={to}
            min={from}
            onChange={(e) => end(e.target.value)}
          />
        </label>
      </div>
      {from && to && from > to ? (
        <p role="alert">Choose an end date on or after the start.</p>
      ) : !rows.length ? (
        <p>No dated confirmed payments or returns in this period.</p>
      ) : (
        <div className="payment-timeline">
          {rows.map((r) => (
            <button
              key={r.id}
              title={source(r)}
              onClick={() => open("Documents", r.invoice, r.id)}
            >
              <b>{inr(r.amount)}</b>
              <span
                style={{
                  height: Math.max(
                    2,
                    (Math.abs(Number(r.amount)) / maximum) * 92,
                  ),
                  background: r.kind === "payment" ? "#177c72" : "#ba5914",
                }}
              />
              <small>{day(r)}</small>
              <small>
                {label(r.kind)} · {r.invoice}
              </small>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
