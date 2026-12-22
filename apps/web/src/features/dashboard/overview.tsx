"use client";
import Link from "next/link";
import {
  Plus,
  ArrowRight,
  RefreshCw,
  Download,
  ArrowUpRight,
  FolderOpen,
  FileClock,
  ClipboardCheck,
  CircleCheck,
  IndianRupee,
} from "lucide-react";
import { type Overview, priorities, statuses } from "@/lib/api/contracts";
import { Feedback, Title } from "@/components/ui/shared";
import { useResource } from "@/lib/api/use-resource";
import { useWorkspace } from "@/features/workspace/context";
import { money } from "@/lib/format";
import { CaseTable } from "@/features/cases/case-table";
import { Events } from "@/features/activity/timeline";

function Distribution({
  labels,
  totals,
}: {
  labels: Record<string, string>;
  totals: Record<string, number>;
}) {
  const sum = Object.values(totals).reduce((a, b) => a + b, 0);
  if (!sum) return <p className="quiet">No cases to display yet.</p>;
  return (
    <div className="distribution">
      {Object.entries(labels).map(([key, name]) => (
        <div key={key}>
          <span>{name}</span>
          <meter
            title={name + " · " + (totals[key] || 0) + " of " + sum}
            aria-label={name}
            min={0}
            max={sum}
            value={totals[key] || 0}
          />
          <b>{totals[key] || 0}</b>
        </div>
      ))}
    </div>
  );
}
export function DashboardOverview() {
  const { base, workspace, canCreate, displayName } = useWorkspace();
  const result = useResource<Overview>(base + "/dashboard");
  if (!result.value) return <Feedback name="Overview" {...result} />;
  const { metrics, recent_cases, activity } = result.value;
  const cards = [
    { title: "Active cases", count: metrics.active, icon: FolderOpen },
    {
      title: "Awaiting evidence",
      count: metrics.statuses.awaiting_evidence || 0,
      icon: FileClock,
    },
    {
      title: "Under review",
      count: metrics.statuses.review || 0,
      icon: ClipboardCheck,
    },
    {
      title: "Resolved",
      count: metrics.statuses.resolved || 0,
      icon: CircleCheck,
    },
  ];
  return (
    <>
      <Title
        title="Silora dashboard"
        subtitle={
          "Welcome, " +
          (displayName?.split(" ")[0] || "reviewer") +
          " · " +
          workspace.name +
          " · All dates"
        }
      >
        {canCreate && (
          <Link className="btn" href="/cases/new">
            <Plus />
            New case
          </Link>
        )}
      </Title>
      <div className="actions overview-actions">
        <small>
          Updated{" "}
          {result.received &&
            new Date(result.received).toLocaleTimeString("en-IN")}
        </small>
        <button className="text-link" onClick={result.reload}>
          <RefreshCw size={14} />
          Refresh overview
        </button>
        <button
          className="text-link"
          onClick={() => {
            const url = URL.createObjectURL(
              new Blob(
                [
                  JSON.stringify(
                    {
                      workspace: workspace.id,
                      exported_at: new Date().toISOString(),
                      metrics,
                    },
                    null,
                    2,
                  ),
                ],
                { type: "application/json" },
              ),
            );
            const a = document.createElement("a");
            a.href = url;
            a.download = "silora-overview.json";
            a.click();
            setTimeout(() => URL.revokeObjectURL(url), 1000);
          }}
        >
          <Download size={14} />
          Export aggregate metrics
        </button>
      </div>
      {!recent_cases.length ? (
        <section className="intro-guide">
          <div>
            <small>GETTING STARTED</small>
            <h2>Build your first evidence trail</h2>
            <p>
              Start a case, attach invoices and bank records, then check the
              extracted fields before allocating payments.
            </p>
            <div className="actions">
              {canCreate && (
                <Link className="btn" href="/cases/new">
                  Create your first case <ArrowRight />
                </Link>
              )}
            </div>
          </div>
          <ol>
            {[
              "Collect evidence",
              "Review extracted fields",
              "Reconcile payments",
              "Trace links and investigate",
              "Export a cited report",
            ].map((step, i) => (
              <li key={step}>
                <span>{i + 1}</span>
                {step}
              </li>
            ))}
          </ol>
        </section>
      ) : null}
      <div className="stats">
        <section className="total">
          <span>
            <IndianRupee />
            Active disputed amount
          </span>
          <strong>
            {Object.entries(metrics.amounts).map(([code, sum]) => (
              <span key={code}>{money(sum, code)}</span>
            ))}
            {!Object.keys(metrics.amounts).length &&
              (metrics.active ? "Not recorded" : "₹0")}
          </strong>
        </section>
        {cards.map(({ title, count, icon: Icon }) => (
          <section key={title}>
            <span>
              <Icon />
              {title}
            </span>
            <strong>{count}</strong>
          </section>
        ))}
      </div>
      <section className="card">
        <header className="section-head">
          <h2>Recent cases</h2>
          <Link className="text-link" href="/cases">
            View all <ArrowUpRight size={15} />
          </Link>
        </header>
        <CaseTable records={recent_cases} />
      </section>
      {recent_cases.some(
        (c) =>
          c.status === "awaiting_evidence" ||
          c.priority === "high" ||
          c.priority === "urgent",
      ) && (
        <section className="card pad stack">
          <h2>Review queue · Recent cases</h2>
          {recent_cases
            .filter(
              (c) =>
                c.status === "awaiting_evidence" ||
                c.priority === "high" ||
                c.priority === "urgent",
            )
            .map((c) => (
              <Link className="row" key={c.id} href={"/cases/" + c.id}>
                <b>{c.title}</b>
                <span>
                  {c.status === "awaiting_evidence"
                    ? "Awaiting evidence"
                    : priorities[c.priority] + " priority"}{" "}
                  ↗
                </span>
              </Link>
            ))}
        </section>
      )}
      <div className="dashboard-grid">
        {recent_cases.length > 0 && (
          <>
            {recent_cases.length > 0 && (
              <section className="card pad stack">
                <h2>Case status</h2>
                <div
                  style={{
                    display: "flex",
                    overflow: "hidden",
                    height: 18,
                    borderRadius: 6,
                  }}
                >
                  {Object.entries(statuses).map(([k, name], i) => (
                    <span
                      key={k}
                      title={
                        name +
                        " · " +
                        (metrics.statuses[k as keyof typeof statuses] || 0)
                      }
                      style={{
                        flex: metrics.statuses[k as keyof typeof statuses] || 0,
                        background: [
                          "#187966",
                          "#c4771c",
                          "#526dc2",
                          "#8552a7",
                          "#65958c",
                        ][i % 5],
                      }}
                    />
                  ))}
                </div>
                <div className="actions">
                  {Object.entries(statuses).map(([k, name], i) => (
                    <span key={k}>
                      <b
                        style={{
                          color: [
                            "#187966",
                            "#a85a0e",
                            "#526dc2",
                            "#8552a7",
                            "#436b62",
                          ][i % 5],
                        }}
                      >
                        ●{" "}
                      </b>
                      {name} ·{" "}
                      {metrics.statuses[k as keyof typeof statuses] || 0}
                    </span>
                  ))}
                </div>
              </section>
            )}
            <section className="card">
              <header className="section-head">
                <h2>Active priorities</h2>
              </header>
              <Distribution labels={priorities} totals={metrics.priorities} />
            </section>
          </>
        )}
        <section className="card">
          <header className="section-head">
            <h2>Recent activity</h2>
          </header>
          <Events events={activity} links />
        </section>
      </div>
    </>
  );
}
