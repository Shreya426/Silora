"use client";
import { useState } from "react";
import { Archive, Pencil, RotateCcw } from "lucide-react";
import { Badge, Feedback, Title } from "@/components/ui/shared";
import { useWorkspace } from "@/features/workspace/context";
import { DocumentLibrary } from "@/features/documents/library";
import { Timeline } from "@/features/activity/timeline";
import { useResource } from "@/lib/api/use-resource";
import { api, errorMessage } from "@/lib/api/client";
import type { CaseRecord } from "@/lib/api/contracts";
import { money, dateLabel } from "@/lib/format";
import dynamic from "next/dynamic";
const Intelligence = dynamic(
  () => import("@/features/intelligence/panel").then((m) => m.Intelligence),
  { loading: () => <p role="status">Opening analysis…</p> },
);
const Reconciliation = dynamic(
  () =>
    import("@/features/reconciliation/workspace").then((m) => m.Reconciliation),
  { loading: () => <p role="status">Opening transactions…</p> },
);
import { CaseForm } from "./form";

const FinancialCase = dynamic(() => import("../study/live"), {
  loading: () => <p role="status">Preparing financial records…</p>,
});
export function CaseDetail({
  caseId,
  view,
}: {
  caseId: string;
  view?: string;
}) {
  const { base, canCreate, canManage, workspace } = useWorkspace();
  const path = base + "/cases/" + caseId;
  const result = useResource<CaseRecord>(path);
  const [analysis, setAnalysis] = useState(
    view === "graph" || view === "investigations" || view === "reports",
  );
  const [showReview, setShowReview] = useState(view === "reconciliation");
  const [editing, setEditing] = useState(false),
    [problem, setProblem] = useState(""),
    [busy, setBusy] = useState(false),
    [revision, setRevision] = useState(0);
  async function change(action: "archive" | "reopen") {
    if (
      action === "archive" &&
      !confirm(
        "Archive this case? It will become read-only and its evidence will be retained.",
      )
    )
      return;
    setBusy(true);
    setProblem("");
    try {
      await api(path + "/" + action, "POST", {});
      result.reload();
    } catch (error) {
      setProblem(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }
  if (!result.value) return <Feedback {...result} />;
  const record = result.value;
  if (
    view &&
    ["finance", "transactions", "parties", "anomalies"].includes(view) &&
    workspace.role !== "member"
  )
    return <FinancialCase key={caseId} caseId={caseId} view={view} />;
  if (editing)
    return (
      <CaseForm
        record={record}
        cancel={() => setEditing(false)}
        saved={() => {
          setEditing(false);
          result.reload();
        }}
      />
    );
  const locked = ["resolved", "archived"].includes(record.status);
  const facts = [
    ["Buyer", record.buyer_name],
    ["Supplier", record.supplier_name],
    ["Buyer details", record.buyer_details],
    ["Transaction type", record.transaction_type],
    ["Invoice", record.invoice_reference],
    ["Purchase order", record.purchase_order_reference],
    ["Transaction date", record.transaction_date],
    ["Updated", dateLabel(record.updated_at, true)],
  ];
  return (
    <>
      <Title title={record.title} subtitle={record.reference}>
        {canManage && record.status !== "archived" && (
          <div className="actions">
            <button
              disabled={busy}
              className="btn secondary"
              onClick={() => change("archive")}
            >
              <Archive />
              Archive
            </button>
            {locked ? (
              <button
                disabled={busy}
                className="btn"
                onClick={() => change("reopen")}
              >
                <RotateCcw />
                Reopen
              </button>
            ) : (
              <button className="btn" onClick={() => setEditing(true)}>
                <Pencil />
                Edit case
              </button>
            )}
          </div>
        )}
      </Title>
      <nav className="case-jumps" aria-label="Case sections">
        <a href="#case-overview">Overview</a>
        <a href="#case-files">Documents</a>
        {(canManage || workspace.role === "reviewer") && (
          <>
            <a href="#case-reconciliation">Reconciliation</a>
            <a href="#case-analysis">Financial intelligence</a>
          </>
        )}
      </nav>
      {problem && (
        <p role="alert" className="notice">
          {problem}
        </p>
      )}
      {(canManage || workspace.role === "reviewer") && (
        <section className="card pad stack">
          <div className="row">
            <h2 id="case-analysis">Financial intelligence</h2>
            <button
              className="btn secondary"
              onClick={() => setAnalysis(!analysis)}
            >
              {analysis ? "Close intelligence" : "Explore relationships"}
            </button>
          </div>
          {analysis && (
            <Intelligence
              notebook={view === "investigations" || view === "reports"}
              key={path}
              path={path + "/intelligence"}
              locked={locked}
              reconcile={() => {
                setShowReview(true);
                document
                  .getElementById("case-reconciliation")
                  ?.scrollIntoView();
              }}
            />
          )}
        </section>
      )}
      <div className="split case-layout">
        <div className="stack">
          <section className="card pad">
            <div className="row">
              <h2 id="case-overview">Overview</h2>
              <div className="actions">
                <Badge status={record.priority} />
                <Badge status={record.status} />
              </div>
            </div>
            <small className="spaced">Disputed amount</small>
            <strong className="amount">
              {money(record.disputed_amount, record.currency)}
            </strong>
            {record.description && (
              <p className="description">{record.description}</p>
            )}
            <dl className="facts">
              {facts.map(([label, value]) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>{value || "—"}</dd>
                </div>
              ))}
            </dl>
          </section>
          <DocumentLibrary
            caseId={caseId}
            locked={locked}
            writable={!locked && canCreate}
            onSaved={() => setRevision((v) => v + 1)}
          />
          <section className="card pad">
            <div className="row">
              <h2 id="case-reconciliation">Reconciliation</h2>
              {(canManage || workspace.role === "reviewer") && (
                <button
                  className="btn secondary"
                  onClick={() => setShowReview(!showReview)}
                >
                  {showReview ? "Close review" : "Review transactions"}
                </button>
              )}
            </div>
            {showReview && (canManage || workspace.role === "reviewer") ? (
              <Reconciliation
                key={path}
                path={path + "/reconciliation"}
                locked={locked}
              />
            ) : (
              <p>
                Reviewers can compare evidence, allocate payments and inspect
                outstanding balances.
              </p>
            )}
          </section>
        </div>
        <div className="stack">
          <section className="card pad">
            <h2>Evidence summary</h2>
            <p>
              Original files are stored privately. Review extraction results
              alongside each document.
            </p>
          </section>
          <Timeline key={revision} caseId={caseId} />
        </div>
      </div>
    </>
  );
}
