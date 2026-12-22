import Link from "next/link";
import type { CaseRecord } from "@/lib/api/contracts";
import { money, dateLabel } from "@/lib/format";
import { Badge, Empty } from "@/components/ui/shared";
export function CaseTable({
  records,
  filtered = false,
  view,
}: {
  records: CaseRecord[];
  filtered?: boolean;
  view?: string;
}) {
  if (!records.length)
    return (
      <Empty
        title={filtered ? "No matching cases" : "No cases yet"}
        detail={
          filtered
            ? "Adjust the search or clear your filters."
            : "Create your first case to track a dispute and attach its evidence."
        }
      />
    );
  return (
    <div className="table-wrap case-list-table">
      <table>
        <thead>
          <tr>
            <th>Case / reference</th>
            <th>Buyer</th>
            <th className="numeric">Disputed</th>
            <th>Priority</th>
            <th>Status</th>
            <th>Updated</th>
          </tr>
        </thead>
        <tbody>
          {records.map((record) => (
            <tr key={record.id}>
              <td>
                <Link
                  className="case-name"
                  href={
                    "/cases/" +
                    record.id +
                    (view
                      ? "?view=" +
                        encodeURIComponent(view) +
                        (view === "reconciliation"
                          ? "#case-reconciliation"
                          : "")
                      : "")
                  }
                >
                  {record.title}
                </Link>
                <small>{record.reference}</small>
              </td>
              <td>{record.buyer_name || "—"}</td>
              <td className="numeric">
                {money(record.disputed_amount, record.currency)}
              </td>
              <td>
                <Badge status={record.priority} />
              </td>
              <td>
                <Badge status={record.status} />
              </td>
              <td>{dateLabel(record.updated_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
