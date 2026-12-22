import { Bridge, Trail } from "./visuals";
import { Inquiry } from "./desks";
import { PaymentActivity } from "./activity";
import dynamic from "next/dynamic";
import { useWorkspace } from "../workspace/context";
import { useResource } from "@/lib/api/use-resource";
import type { Evidence } from "@/lib/api/contracts";
import { Feedback } from "@/components/ui/shared";
import { useState } from "react";
import { Download, ArrowRight } from "lucide-react";
import {
  type Ledger,
  day,
  source,
  label,
  inr,
  forCase,
  type Invoice,
  type Entry,
} from "./ledger";
import type { Open, Section } from "./ledger";
import { useSelection } from "../assistant/context";
export function Register({
  book,
  page,
  initial,
  open,
}: {
  book: Ledger;
  page: Section;
  initial: string;
  open: Open;
}) {
  const [query, set] = useState(""),
    [filter, choose] = useState(""),
    [reverse, sort] = useState(true),
    [id, pick] = useState(initial);
  const [inspect, setInspect] = useState("");
  const [kind, setKind] = useState("");
  const docs = page === "Documents";
  const cases = page === "Cases";
  const rows = book.rows.filter((r) => !cases || r.kind === "invoice");
  const state = (r: Entry) =>
    cases ? label(book.cases.find((c) => c.id === r.id)!.status) : r.status;
  const visible = rows
    .filter(
      (r) =>
        (!kind || r.kind === kind) &&
        (!filter || state(r) === filter) &&
        [r.id, r.buyer, r.invoice, label(r.kind)]
          .join(" ")
          .toLowerCase()
          .includes(query.toLowerCase()),
    )
    .sort(
      (a, b) =>
        (reverse ? -1 : 1) *
        String(a.day).localeCompare(String(b.day), "en", { numeric: true }),
    );
  const missing = initial && !rows.some((r) => r.id === initial);
  const selected =
    visible.find((r) => r.id === id) ||
    (missing && id === initial ? undefined : visible[0]);
  const detail = selected && book.sources?.[selected.id];
  const review = selected && book.reviews?.[selected.invoice];
  const invoice = book.cases.find((c) => c.id === selected?.invoice);
  useSelection({
    invoice: invoice?.id,
    entry: selected?.id,
    buyer: invoice?.buyer,
    document: selected?.document,
  });
  return (
    <div className={"register " + page}>
      {page === "Transactions" && <PaymentActivity book={book} open={open} />}
      <div className="actions">
        {["", ...new Set(rows.map((r) => (cases ? state(r) : r.kind)))].map(
          (k) => (
            <button
              className="filter-chip"
              key={k}
              aria-pressed={(cases ? filter : kind) === k}
              onClick={() => (cases ? choose(k) : setKind(k))}
            >
              {k ? label(k) : "All " + page.toLowerCase()} ·{" "}
              {
                rows.filter((r) => !k || (cases ? state(r) : r.kind) === k)
                  .length
              }
            </button>
          ),
        )}
      </div>
      <div className="split">
        <section className="card index-list">
          {missing && id === initial && (
            <p role="status">
              This source is outside the current register. Inspect the original
              in case documents.
            </p>
          )}
          <div className="toolbar">
            <input
              aria-label="Search records"
              placeholder="Find a buyer or reference"
              value={query}
              onChange={(e) => set(e.target.value)}
            />
            <select
              aria-label="Status"
              value={filter}
              onChange={(e) => choose(e.target.value)}
            >
              <option value="">All statuses</option>
              {Array.from(new Set(rows.map(state))).map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
            <button className="text-link" onClick={() => sort(!reverse)}>
              {reverse ? "Newest first" : "Oldest first"}
            </button>
          </div>
          {!visible.length && (
            <p className="pad">
              No records match. Change the search or status.
            </p>
          )}
          <div className="ledger-items">
            {visible.map((r) => (
              <button
                aria-pressed={selected === r}
                className="ledger-row"
                key={r.id}
                onClick={() => {
                  pick(r.id);
                  setInspect("");
                }}
              >
                <span>
                  <b>{docs ? source(r) : r.id}</b>
                  <small>
                    {day(r)} · {label(r.kind)}
                  </small>
                </span>
                <span>
                  {r.buyer}
                  <small>{state(r)}</small>
                </span>
                <b>{inr(r.amount)}</b>
                {cases && (
                  <small>
                    {book.reviews?.[r.id]?.priority} ·{" "}
                    {forCase(book, r.id).length} records ·{" "}
                    {inr(book.cases.find((c) => c.id === r.id)!.remaining)} open
                  </small>
                )}
              </button>
            ))}
          </div>
        </section>
        {selected && invoice && (
          <section className="card pad stack">
            {docs && (
              <div className="paper">
                <small className="kicker">
                  Source extract · {label(selected.kind)}
                </small>
                <h3>{selected.buyer}</h3>
                <p>{detail?.location || source(selected)}</p>
                <div className="row">
                  <span>{day(selected)}</span>
                  <strong>{inr(selected.amount)}</strong>
                </div>
              </div>
            )}
            {cases && (
              <>
                <h2>{invoice.buyer}</h2>
                <Bridge invoice={invoice} />
              </>
            )}
            {page === "Transactions" && (
              <div className="transfer">
                <span>{selected.id}</span>
                <b>
                  {selected.status === "Confirmed"
                    ? "→"
                    : selected.status === "Issued"
                      ? "·"
                      : "⇢"}
                </b>
                <span>{invoice.id}</span>
                <small>
                  {["Suggested", "Deferred", "Rejected"].includes(
                    selected.status,
                  )
                    ? selected.status + " · no balance change"
                    : selected.basis || label(selected.kind)}
                </small>
              </div>
            )}
            <span className="tag">{state(selected)}</span>
            <h2>{source(selected)}</h2>
            <p>
              {day(selected)} · {selected.buyer}
            </p>
            <strong className="amount">{inr(selected.amount)}</strong>
            <dl className="facts">
              <div>
                <dt>Invoice reference</dt>
                <dd>
                  {["Suggested", "Deferred", "Rejected"].includes(
                    selected.status,
                  )
                    ? "Unconfirmed"
                    : invoice.id}
                </dd>
              </div>
              <div>
                <dt>Invoice balance</dt>
                <dd>{inr(invoice.remaining)}</dd>
              </div>
            </dl>
            <p>
              {selected.basis ||
                (selected.status === "Suggested"
                  ? "Amount matches the balance. Excluded until a reviewer confirms the link."
                  : invoice.action)}
            </p>
            {cases && review && (
              <>
                <h3>Case review · {review.priority}</h3>
                <p>
                  {review.evidence} · {review.reviewed} Dec 2026
                </p>
                <p>{review.decision}</p>
              </>
            )}
            {detail && !cases && (
              <>
                <h3>Extracted record</h3>
                <p>
                  {detail.location} · {detail.direction}
                </p>
                <dl className="facts">
                  <div>
                    <dt>Validation</dt>
                    <dd>{detail.validation}</dd>
                  </div>
                  <div>
                    <dt>Privacy</dt>
                    <dd>{detail.privacy}</dd>
                  </div>
                </dl>
              </>
            )}
            {selected.document && (
              <button
                className="text-link"
                onClick={() => setInspect(selected.document || "")}
              >
                Inspect original and extraction
              </button>
            )}
            {inspect && inspect === selected.document && selected.version && (
              <Original
                version={selected.version}
                id={inspect}
                close={() => setInspect("")}
              />
            )}
            <h3>Related records</h3>
            {cases || !docs ? (
              <Trail book={book} c={invoice} open={open} />
            ) : (
              forCase(book, invoice.id).map((r) => (
                <button
                  key={r.id}
                  className="text-link"
                  onClick={() => open("Documents", r.invoice, r.id)}
                >
                  {r.id} · {r.status}
                </button>
              ))
            )}
            <button
              className="btn"
              onClick={() => open("Investigations", invoice.id)}
            >
              Review case <ArrowRight />
            </button>
          </section>
        )}
      </div>
    </div>
  );
}
export function Review({
  book,
  invoice: c,
  investigation,
  report,
  open,
}: {
  book: Ledger;
  invoice: Invoice;
  investigation: boolean;
  report: boolean;
  open: Open;
}) {
  const rows = forCase(book, c.id);
  const review = book.reviews?.[c.id];
  const amounts = [
    ["Invoice", c.gross],
    ["Payments", c.paid],
    ["Returns", c.returned],
    ["Fees", c.fees],
    ["Net adjustments", c.adjustments],
    ["Outstanding", c.remaining],
  ] as const;
  const finding = rows.some((r) => ["Suggested", "Deferred"].includes(r.status))
    ? book.version
      ? "Suggested comparisons are excluded until confirmed."
      : "The transfer matches the remaining amount but lacks the invoice reference. It has not reduced the balance."
    : c.status === "settled"
      ? "Confirmed entries settle the invoice."
      : "The invoice remains open after the recorded entries.";
  function download() {
    const text = [
      (book.version ? "Private case · " : "Fictional case study · ") +
        book.issuer,
      c.buyer +
        " · " +
        c.id +
        (book.version ? " · Version " + book.version : " · 14 Dec 2026"),
      ...(review
        ? [
            review.objective,
            review.question,
            review.decision,
            review.evidence,
            "Sources · " + review.citations.join(", "),
          ]
        : []),
      ...amounts.map(([k, v]) => k + " " + inr(v)),
      finding,
      c.action,
      ...rows.map(
        (r) =>
          day(r) + " · " + source(r) + " · " + inr(r.amount) + " · " + r.status,
      ),
    ].join("\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([text], { type: "text/plain;charset=utf-8" }),
    );
    a.download = book.version
      ? "silora-reconciliation.txt"
      : "fictional-case-" + c.id + ".txt";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  return (
    <div
      className={
        report
          ? "report-sheet"
          : investigation
            ? "inquiry stack"
            : "reconcile split"
      }
    >
      {investigation && <Inquiry book={book} c={c} open={open} />}
      {report && (
        <header>
          <small>
            {book.version ? "Private case" : "Fictional case study"} ·{" "}
            {book.issuer}
          </small>
          <h2>Statement of reconciliation</h2>
          <p>
            {c.id} / {c.buyer} ·{" "}
            {book.version ? "Version " + book.version : "14 Dec 2026"}
          </p>
          <button className="text-link" onClick={() => window.print()}>
            Print / Save PDF
          </button>
        </header>
      )}
      <section className="card pad stack">
        {report && (
          <>
            <h3>Executive summary</h3>
            <p>
              {inr(c.remaining)} remains on {c.id} after confirmed entries.{" "}
              {rows.length} linked records are listed below.{" "}
              {
                rows.filter((r) => ["Suggested", "Deferred"].includes(r.status))
                  .length
              }{" "}
              comparisons await a decision.
            </p>
          </>
        )}
        <span className="tag">
          {report ? "Reconciliation report" : "Case review"} · {c.id}
        </span>
        <h2>
          {c.buyer} · {label(c.status)}
        </h2>
        <h3>
          {report
            ? "Financial summary"
            : investigation
              ? "Balance under review"
              : "How the balance was calculated"}
        </h3>
        {investigation ? (
          <strong className="amount">{inr(c.remaining)} outstanding</strong>
        ) : (
          <Bridge invoice={c} />
        )}
        {!report &&
          !investigation &&
          rows
            .filter((r) =>
              ["Suggested", "Deferred", "Rejected"].includes(r.status),
            )
            .map((r) => (
              <div key={r.id} className="comparison">
                <small className="kicker">
                  {r.status} · excluded from balance
                </small>
                <div className="row">
                  <b>
                    {c.id} · {inr(c.remaining)}
                  </b>
                  <b>
                    {r.id} · {inr(r.amount)}
                  </b>
                </div>
                <p>
                  {r.buyer} · {day(r)} ·{" "}
                  {r.basis || "Invoice reference unconfirmed"}
                </p>
                <button
                  className="text-link"
                  onClick={() => open("Documents", c.id, r.id)}
                >
                  Check payment evidence ↗
                </button>
              </div>
            ))}
        <h3>Balance analysis</h3>
        <p>{finding}</p>
        {review && (
          <>
            <h3>
              {report ? "Investigation summary" : "Review history"} ·{" "}
              {review.reviewed} Dec 2026
            </h3>
            <p>{review.objective}</p>
            {!investigation && <b>{review.question}</b>}
            <p>{review.decision}</p>
            <small>
              {review.priority} · {review.evidence}
            </small>
          </>
        )}
        <h3>Next action</h3>
        <p>{c.action}</p>
        <div className="actions">
          <button
            className="btn secondary"
            onClick={() => open("Evidence graph", c.id)}
          >
            Trace relationships
          </button>
          {report ? (
            <button className="btn" onClick={download}>
              <Download />
              Export report
            </button>
          ) : (
            <button className="btn" onClick={() => open("Reports", c.id)}>
              Preview report
            </button>
          )}
        </div>
      </section>
      <section className="card pad stack">
        <h2>Supporting evidence</h2>
        {rows.map((r) => (
          <button
            className="queue"
            key={r.id}
            onClick={() => open("Documents", c.id, r.id)}
          >
            <b>{source(r)}</b>
            <small>
              {day(r)} · {inr(r.amount)} · {r.status}
            </small>
          </button>
        ))}
      </section>
    </div>
  );
}

const Extraction = dynamic(() =>
  import("../documents/extraction-review").then((m) => m.ExtractionReview),
);
function Original({
  id,
  close,
  version,
}: {
  version: number;
  id: string;
  close: () => void;
}) {
  const { base } = useWorkspace(),
    path = base + "/documents/" + id;
  const data = useResource<Evidence>(path);
  return data.value ? (
    <Extraction
      latest={version}
      file={data.value}
      path={path}
      close={close}
      writable={false}
    />
  ) : (
    <Feedback {...data} />
  );
}
