import { paise, displayPaise } from "./amounts";
import { useState } from "react";
import {
  forCase,
  day,
  inr,
  issue,
  label,
  type Open,
  type Ledger,
  type Invoice,
} from "./ledger";
import { Trail, Bridge } from "./visuals";
type Props = { book: Ledger; open: Open; c: Invoice };
export function Relationship({ book, c, open }: Props) {
  const cases = book.cases.filter((i) => i.buyer === c.buyer);
  const rows = cases
    .flatMap((i) => forCase(book, i.id))
    .sort((a, b) =>
      String(a.day).localeCompare(String(b.day), "en", { numeric: true }),
    );
  const fields = [
    "gross",
    "paid",
    "returned",
    "adjustments",
    "remaining",
  ] as const;
  const totals = fields.map((field) =>
    cases.reduce((v, i) => v + paise(i[field]), 0n),
  );
  return (
    <>
      <section className="relationship card pad">
        <div className="actions">
          <strong className="buyer-initials">
            {c.buyer
              .trim()
              .split(/\s+/)
              .slice(0, 2)
              .map((word) => word[0])
              .join("")
              .toUpperCase()}
          </strong>
          <div>
            <h2>{c.buyer}</h2>
            <small>
              Invoice exposure and dated payment history · {book.issuer}
            </small>
          </div>
        </div>
        <div className="figures">
          {[
            "Invoiced",
            "Payments",
            "Returns",
            "Adjustments",
            "Outstanding",
          ].map((k, i) => (
            <div key={k}>
              <small>{k}</small>
              <b>{displayPaise(totals[i])}</b>
            </div>
          ))}
        </div>
        <p>
          {rows.length} linked entries ·{" "}
          {rows.length
            ? day(rows[0]) + " – " + day(rows[rows.length - 1])
            : "No entries"}{" "}
          ·{" "}
          {
            rows.filter((r) => r.kind === "payment" && r.status === "Confirmed")
              .length
          }{" "}
          confirmed payments
        </p>
      </section>
      <div className="actions">
        {Array.from(new Set(book.cases.map((i) => i.buyer))).map((name) => (
          <button
            className="filter-chip"
            aria-pressed={name === c.buyer}
            key={name}
            onClick={() =>
              open(
                "Counterparties",
                book.cases.find((i) => i.buyer === name)?.id,
              )
            }
          >
            {name}
          </button>
        ))}
      </div>
      {cases.map((i) => (
        <section className="card pad stack" key={i.id}>
          <div className="row">
            <button
              className="text-link"
              onClick={() => open("Reconciliation", i.id)}
            >
              {i.id} · {label(i.status)} ↗
            </button>
            <b>{inr(i.remaining)} remaining</b>
          </div>
          <Bridge invoice={i} />
          <Trail c={i} book={book} open={open} />
        </section>
      ))}
      <button
        className="btn secondary"
        onClick={() => open("Evidence graph", c.id)}
      >
        Explore graph
      </button>
    </>
  );
}
export function Exceptions({ book, open }: Omit<Props, "c">) {
  const [filter, set] = useState("All");
  const flags = book.cases
    .filter((c) => issue(book, c))
    .sort((a, b) => Number(b.remaining) - Number(a.remaining));
  return (
    <section className="stack">
      <h2>Exceptions to investigate</h2>
      <p>Ranked by open balance. These signals do not establish misconduct.</p>
      <div className="actions">
        {["All", ...new Set(flags.map((c) => issue(book, c)))].map((s) => (
          <button
            className="filter-chip"
            key={s}
            aria-pressed={filter === s}
            onClick={() => set(s)}
          >
            {s} ·{" "}
            {flags.filter((c) => s === "All" || issue(book, c) === s).length}
          </button>
        ))}
      </div>
      {!flags.length && <p>No open invoice exceptions.</p>}
      {flags
        .filter((c) => filter === "All" || issue(book, c) === filter)
        .map((c) => {
          const review = book.reviews?.[c.id];
          return (
            <article
              className="flag card pad"
              key={c.id}
              data-high={review?.priority === "High"}
            >
              <div>
                <small>
                  {c.buyer} · {c.id}
                </small>
                <h3>{issue(book, c)}</h3>
                <p>{review?.evidence}</p>
              </div>
              <div>
                <small>Open balance</small>
                <strong>{inr(c.remaining)}</strong>
                <small>
                  {review?.priority && review.priority + " priority · "}
                  {forCase(book, c.id).length}{" "}
                  {forCase(book, c.id).length === 1 ? "record" : "records"}
                </small>
              </div>
              <div>
                <small>Recommended check</small>
                {c.action}
              </div>
              <button
                className="btn secondary"
                onClick={() => open("Investigations", c.id)}
              >
                Investigate ↗
              </button>
            </article>
          );
        })}
    </section>
  );
}
export function Inquiry({ book, c, open }: Props) {
  const [tab, set] = useState("Timeline");
  const review = book.reviews?.[c.id];
  return (
    <section className="card pad stack">
      <small className="kicker">Investigation · {c.id}</small>
      <h2>{review?.question || issue(book, c) || c.buyer}</h2>
      <div className="actions">
        {["Timeline", "Evidence gaps", "Decision"].map((k) => (
          <button
            className="filter-chip"
            aria-pressed={k === tab}
            key={k}
            onClick={() => set(k)}
          >
            {k}
          </button>
        ))}
      </div>
      {tab === "Timeline" ? (
        <Trail book={book} c={c} open={open} />
      ) : tab === "Decision" ? (
        <p>
          {review
            ? review.decision
            : "Open the case notebook for recorded decisions."}
        </p>
      ) : (
        <p>{review?.evidence ?? c.action}</p>
      )}
      <button
        className="text-link"
        onClick={() => open("Reconciliation", c.id)}
      >
        Inspect the balance ↗
      </button>
    </section>
  );
}
