"use client";
import dynamic from "next/dynamic";
import { ArrowRight } from "lucide-react";
import { Portfolio } from "./portfolio";
import { Register, Review } from "./review";
import { useSelection } from "../assistant/context";
import { type Open, type Section, type Ledger } from "./ledger";
import "./study.css";
import { Relationship, Exceptions } from "./desks";
const Connections = dynamic(() => import("./connections"), {
  loading: () => <p role="status">Mapping evidence relationships…</p>,
});
export type DeskProps = {
  page: Section;
  invoice: string;
  entry: string;
  open: Open;
};
export function FinancialDesk({
  book,
  page,
  invoice,
  entry,
  open,
}: DeskProps & { book: Ledger }) {
  const current = book.cases.find((c) => c.id === invoice) ?? book.cases[0];
  const register = ["Cases", "Documents", "Transactions"].includes(page);
  return (
    <>
      <div className="page-title">
        <div>
          <h1 tabIndex={-1}>
            {page === "Overview" ? "Financial overview" : page}
          </h1>
          <p>
            {book.issuer} ·{" "}
            {book.version
              ? "INR invoice allocations · Version " + book.version
              : "1–14 Dec 2026"}
          </p>
        </div>
        {current &&
          (page === "Overview" ? (
            <button
              className="btn"
              onClick={() => open("Investigations", current.id)}
            >
              Investigate a payment <ArrowRight />
            </button>
          ) : (
            !register &&
            page !== "Anomalies" && (
              <select
                aria-label="Review invoice"
                value={current.id}
                onChange={(e) => open(page, e.target.value)}
              >
                {book.cases.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.id} · {c.buyer}
                  </option>
                ))}
              </select>
            )
          ))}
      </div>
      {!!book.excluded && (
        <p className="notice">
          {book.excluded} records outside the INR invoice view. Use
          reconciliation for the complete ledger.
        </p>
      )}
      {!current ? (
        <p>
          No reviewed INR invoices available. Check extractions and start a
          current reconciliation.
        </p>
      ) : (
        <div className="study stack">
          {!register && <Scope invoice={current.id} buyer={current.buyer} />}
          {page === "Overview" ? (
            <Portfolio open={open} book={book} />
          ) : page === "Evidence graph" ? (
            !book.version ? (
              <Connections
                book={book}
                key={current.id}
                initial={current.id}
                open={open}
              />
            ) : (
              <button className="btn" onClick={() => open("Evidence graph")}>
                Open case graph
              </button>
            )
          ) : register ? (
            <Register
              key={page + entry}
              book={book}
              page={page}
              initial={entry}
              open={open}
            />
          ) : page === "Counterparties" ? (
            <Relationship book={book} c={current} open={open} />
          ) : page === "Anomalies" ? (
            <Exceptions book={book} open={open} />
          ) : (
            <Review
              key={page + current.id}
              investigation={page === "Investigations"}
              book={book}
              invoice={current}
              open={open}
              report={page === "Reports"}
            />
          )}
        </div>
      )}
    </>
  );
}
function Scope({ invoice, buyer }: { invoice: string; buyer: string }) {
  useSelection({ invoice, buyer });
  return null;
}
