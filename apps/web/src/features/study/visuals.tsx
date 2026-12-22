import { paise, displayPaise } from "./amounts";
import { useState } from "react";
import {
  inr,
  day,
  forCase,
  type Ledger,
  type Open,
  type Invoice,
  type Entry,
} from "./ledger";

export function Trend({ book, open }: { book: Ledger; open: Open }) {
  const [mode, set] = useState("Cumulative");
  const [focus, select] = useState("");
  const data = book.rows
    .filter(
      (r) =>
        r.kind === "invoice" ||
        (r.kind === "payment" && r.status === "Confirmed"),
    )
    .filter(
      (r) => typeof r.day === "number" || /^\d{4}-\d{2}-\d{2}$/.test(r.day),
    )
    .sort((a, b) =>
      String(a.day).localeCompare(String(b.day), "en", { numeric: true }),
    );
  const groups = new Map<string, Entry[]>();
  for (const r of data) {
    const k = day(r);
    groups.set(k, [...(groups.get(k) ?? []), r]);
  }
  const points: {
    date: string;
    rows: Entry[];
    billed: bigint;
    paid: bigint;
  }[] = [];
  for (const [date, rows] of groups) {
    const previous = mode === "Daily" ? undefined : points.at(-1);
    let billed = previous?.billed ?? 0n,
      paid = previous?.paid ?? 0n;
    for (const r of rows) {
      if (r.kind === "invoice") billed += paise(r.amount);
      else paid += paise(r.amount);
    }
    points.push({ date, rows, billed, paid });
  }
  if (!points.length) return null;
  const max = Math.max(
    1,
    ...points.flatMap((p) => [Number(p.billed), Number(p.paid)]),
  );
  const dates = points.map((p) => {
    const date = p.rows[0].day;
    return typeof date === "number"
      ? Date.UTC(2026, 11, date)
      : Date.parse(date);
  });
  const x = (i: number) =>
      12 +
      ((dates[i] - dates[0]) * 576) /
        Math.max(1, dates[dates.length - 1] - dates[0]),
    y = (v: bigint) => 166 - (Number(v) / max) * 148;
  const active =
    points.find((p) => p.date === focus) ?? points[points.length - 1];
  const index = points.indexOf(active);
  return (
    <section className="card pad trend">
      <div className="row">
        <h2>Invoices and receipts</h2>
        <select
          aria-label="Chart period"
          value={mode}
          onChange={(e) => set(e.target.value)}
        >
          <option>Cumulative</option>
          <option>Daily</option>
        </select>
      </div>
      <div className="chart-key">
        <span>
          Invoiced <b>{displayPaise(active.billed)}</b>
        </span>
        <span>
          Confirmed receipts <b>{displayPaise(active.paid)}</b>
        </span>
      </div>
      <svg
        viewBox="0 0 600 180"
        role="img"
        aria-label="Dated invoices and confirmed gross receipts before returns. Choose a date below for amounts."
      >
        {[18, 55, 92, 129, 166].map((v) => (
          <path
            key={v}
            d={"M12 " + v + " H588"}
            stroke="var(--border)"
            strokeDasharray="4 4"
          />
        ))}
        {(["billed", "paid"] as const).map((key, k) => {
          const line = points.map((p, i) => x(i) + "," + y(p[key])).join(" ");
          const color = k ? "#00826a" : "#4667c8";
          return (
            <g key={key}>
              <polygon
                points={"12,166 " + line + " " + x(points.length - 1) + ",166"}
                fill={color}
                opacity=".075"
              />
              <polyline
                fill="none"
                points={line}
                stroke={color}
                strokeWidth="3"
                strokeLinejoin="round"
              />
              <circle
                cx={x(index)}
                cy={y(active[key])}
                r="5"
                fill={color}
                stroke="white"
                strokeWidth="2"
              />
            </g>
          );
        })}
        <path
          d={"M" + x(index) + " 12V166"}
          stroke="#587673"
          strokeDasharray="3 4"
        />
        {points.map((p, i) => (
          <rect
            key={p.date}
            x={i === 0 ? 0 : (x(i) + x(i - 1)) / 2}
            width={
              (i === points.length - 1 ? 600 : (x(i) + x(i + 1)) / 2) -
              (i === 0 ? 0 : (x(i) + x(i - 1)) / 2)
            }
            height="180"
            fill="transparent"
            onPointerMove={() => select(p.date)}
            onClick={() => select(p.date)}
          />
        ))}
      </svg>
      <div className="row">
        <small>{points[0].date}</small>
        <small>{points.at(-1)?.date}</small>
      </div>
      <div className="actions">
        <select
          aria-label="Inspect chart date"
          value={active.date}
          onChange={(e) => select(e.target.value)}
        >
          {points.map((p) => (
            <option key={p.date}>{p.date}</option>
          ))}
        </select>
        {active.rows.map((r) => (
          <button
            key={r.id}
            className="text-link"
            onClick={() => open("Documents", r.invoice, r.id)}
          >
            {r.id} ↗
          </button>
        ))}
      </div>
      <small>
        Only dated records. Gross receipts exclude suggested links and precede
        returns.
      </small>
    </section>
  );
}

export function Bridge({
  invoice: c,
}: {
  invoice: Pick<
    Invoice,
    "gross" | "paid" | "returned" | "fees" | "adjustments" | "remaining"
  >;
}) {
  const amounts = [
    ["Invoice", paise(c.gross)],
    ["Payments", -paise(c.paid)],
    ["Returns", paise(c.returned)],
    ["Fees", -paise(c.fees)],
    ["Net adjustments", paise(c.adjustments)],
  ] as const;
  let running = 0n;
  const steps: { name: string; start: number; end: number; v: bigint }[] = [];
  for (const [name, v] of amounts) {
    const start = Number(running);
    running += v;
    steps.push({ name, start, end: Number(running), v });
  }
  steps.push({
    name: "Outstanding",
    start: 0,
    end: Number(paise(c.remaining)),
    v: paise(c.remaining),
  });
  const min = Math.min(0, ...steps.map((s) => s.end)),
    range = Math.max(1, Math.max(0, ...steps.map((s) => s.end)) - min);
  return (
    <div className="bridge">
      {steps.map(({ name, start, end, v }, i) => (
        <div key={name}>
          <span>{name}</span>
          <div>
            <i
              style={{
                left: ((Math.min(start, end) - min) / range) * 100 + "%",
                width: (Math.abs(Number(v)) / range) * 100 + "%",
                background:
                  i === 5
                    ? "#0c413b"
                    : i === 0
                      ? "#4866bf"
                      : v < 0
                        ? "#05826c"
                        : "#ba6419",
              }}
            />
          </div>
          <b>
            {v > 0 && i > 0 && i < 5 ? "+" : ""}
            {displayPaise(v)}
          </b>
        </div>
      ))}
    </div>
  );
}

export function Exposure({ book, open }: { book: Ledger; open: Open }) {
  const due = book.cases
    .filter((c) => Number(c.remaining) > 0)
    .sort((a, b) => Number(b.remaining) - Number(a.remaining));
  const total = due.reduce((sum, c) => sum + Number(c.remaining), 0);
  const [id, pick] = useState("");
  const selected = due.find((c) => c.id === id) ?? due[0];
  if (!selected)
    return (
      <section className="card pad">
        <h2>No positive invoice balances</h2>
      </section>
    );
  const colors = ["#087662", "#4969be", "#cb791e", "#855ba7", "#53858b"];
  const offsets: number[] = [];
  let offset = 0;
  for (const c of due) {
    offsets.push(offset);
    offset += (Number(c.remaining) / total) * 100;
  }
  return (
    <section className="card pad concentration">
      <h2>Open balance by invoice</h2>
      <div className="open-ring">
        <svg viewBox="0 0 120 120" aria-hidden="true">
          {due.map((c, i) => {
            const size = (Number(c.remaining) / total) * 100;
            const pos = offsets[i];
            return (
              <circle
                key={c.id}
                cx="60"
                cy="60"
                r="49"
                pathLength="100"
                fill="none"
                stroke={colors[i % 5]}
                strokeWidth={selected === c ? 15 : 11}
                strokeDasharray={size + " " + (100 - size)}
                strokeDashoffset={-pos}
                transform="rotate(-90 60 60)"
                onClick={() => pick(c.id)}
              />
            );
          })}
        </svg>
        <div>
          <strong>
            {((100 * Number(selected.remaining)) / total).toFixed(1)}%
          </strong>
          <small>{selected.id}</small>
        </div>
      </div>
      {due.map((c, i) => (
        <button
          key={c.id}
          className="slice"
          aria-pressed={selected === c}
          onClick={() => pick(c.id)}
        >
          <i style={{ background: colors[i % 5] }} />
          {c.buyer} · {c.id}
          <b>{inr(c.remaining)}</b>
        </button>
      ))}
      <button
        className="text-link"
        onClick={() => open("Reconciliation", selected.id)}
      >
        Explain {selected.id} ↗
      </button>
    </section>
  );
}

export function Trail({
  book,
  c,
  open,
}: {
  book: Ledger;
  c: Invoice;
  open: Open;
}) {
  return (
    <div className="event-trail">
      {forCase(book, c.id)
        .slice()
        .sort((a, b) =>
          String(a.day).localeCompare(String(b.day), "en", { numeric: true }),
        )
        .map((r) => (
          <button
            key={r.id}
            onClick={() => open("Documents", c.id, r.id)}
            data-state={r.status}
          >
            <small>{day(r)}</small>
            <span>
              {r.id} · {r.kind.replaceAll("_", " ")}
              <small>{r.status}</small>
            </span>
            <b>{inr(r.amount)} ↗</b>
          </button>
        ))}
    </div>
  );
}
