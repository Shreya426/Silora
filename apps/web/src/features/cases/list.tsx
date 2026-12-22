"use client";
import { useState } from "react";
import Link from "next/link";
import { Plus, Search } from "lucide-react";
import { Feedback, Pagination, Title } from "@/components/ui/shared";
import { useWorkspace } from "@/features/workspace/context";
import {
  type CaseRecord,
  type Page,
  priorities,
  statuses,
} from "@/lib/api/contracts";
import { useResource } from "@/lib/api/use-resource";
import { CaseTable } from "./case-table";
const destinations: Record<string, string> = {
  finance: "Financial overview",
  transactions: "Transactions",
  parties: "Counterparties",
  anomalies: "Anomalies",
  reconciliation: "Transactions and reconciliation",
  graph: "Evidence graph",
  investigations: "Investigations",
  reports: "Investigation reports",
};
export function Cases({ view }: { view?: string }) {
  const destination = view && Object.hasOwn(destinations, view) ? view : "";
  const { base, canCreate } = useWorkspace();
  const [page, setPage] = useState(1),
    [query, setQuery] = useState(""),
    [criteria, setCriteria] = useState({
      search: "",
      priority: "",
      status: "",
      sort: "recent",
    });
  const params = new URLSearchParams({ page: String(page) });
  Object.entries(criteria).forEach(([k, v]) => {
    if (v) params.set(k, v);
  });
  const result = useResource<Page<CaseRecord>>(base + "/cases?" + params);
  function filter(change: Partial<typeof criteria>) {
    setPage(1);
    setCriteria({ ...criteria, ...change });
  }
  return (
    <>
      <Title
        title={destinations[destination] || "Cases"}
        subtitle={
          destination === "reports"
            ? "Choose a case, reopen an investigation from history and select Generate report."
            : destination
              ? "Select a case to continue with its authorized evidence."
              : "Find a dispute, review its evidence or start an investigation."
        }
      >
        {canCreate && (
          <Link className="btn" href="/cases/new">
            <Plus />
            New case
          </Link>
        )}
      </Title>
      <div className="case-filters">
        {[["", "All cases"], ...Object.entries(statuses)].map(([k, name]) => (
          <button
            key={k}
            className="filter-chip"
            aria-pressed={criteria.status === k}
            onClick={() => filter({ status: k })}
          >
            {name}
          </button>
        ))}
      </div>
      <section className="card">
        <div className="toolbar">
          <form
            className="search"
            onSubmit={(event) => {
              event.preventDefault();
              filter({ search: query.trim() });
            }}
          >
            <input
              aria-label="Search cases"
              placeholder="Title, buyer, reference or invoice"
              maxLength={100}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <button aria-label="Run search">
              <Search size={17} />
            </button>
          </form>
          <select
            aria-label="Filter status"
            value={criteria.status}
            onChange={(e) => filter({ status: e.target.value })}
          >
            <option value="">All statuses</option>
            {Object.entries(statuses).map(([value, name]) => (
              <option key={value} value={value}>
                {name}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter priority"
            value={criteria.priority}
            onChange={(e) => filter({ priority: e.target.value })}
          >
            <option value="">All priorities</option>
            {Object.entries(priorities).map(([value, name]) => (
              <option key={value} value={value}>
                {name}
              </option>
            ))}
          </select>
          <select
            aria-label="Sort cases"
            value={criteria.sort}
            onChange={(e) => filter({ sort: e.target.value })}
          >
            <option value="recent">Recently updated</option>
            <option value="oldest">Oldest update</option>
            <option value="amount">Highest amount</option>
            <option value="title">Title A–Z</option>
          </select>
          <button
            className="text-link"
            onClick={() => {
              setQuery("");
              filter({ search: "", status: "", priority: "", sort: "recent" });
            }}
          >
            Reset
          </button>
        </div>
        {result.value ? (
          <>
            <CaseTable
              view={destination}
              records={result.value.items}
              filtered={
                !!(criteria.search || criteria.priority || criteria.status)
              }
            />
            <Pagination result={result.value} onPage={setPage} />
          </>
        ) : (
          <Feedback name="Cases" {...result} />
        )}
      </section>
    </>
  );
}
