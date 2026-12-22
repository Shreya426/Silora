import { useSearchParams, useRouter } from "next/navigation";
import Link from "next/link";
import { useWorkspace } from "../workspace/context";
import { useResource } from "@/lib/api/use-resource";
import { Feedback, LoadingDesk } from "@/components/ui/shared";
import { FinancialDesk } from "./study";
import { sections, type Ledger, type Section, type Open } from "./ledger";
const defaults: Record<string, Section> = {
  transactions: "Transactions",
  parties: "Counterparties",
  anomalies: "Anomalies",
  finance: "Overview",
};
export default function FinancialCase({
  caseId,
  view,
}: {
  caseId: string;
  view: string;
}) {
  const { base } = useWorkspace(),
    params = useSearchParams(),
    router = useRouter();
  const data = useResource<Ledger>(
    base + "/cases/" + caseId + "/reconciliation/financial-view",
  );
  const page =
    sections.find((s) => s === params.get("section")) || defaults[view];
  const url = "/cases/" + caseId;
  const open: Open = (name, id, entry) => {
    const route = new URLSearchParams({ view: "finance", section: name });
    if (id) route.set("invoice", id);
    if (entry) route.set("entry", entry);
    if (name === "Evidence graph") router.push(url + "?view=graph");
    else router.push(url + "?" + route);
  };
  return (
    <>
      <div className="actions">
        <Link href={url} className="text-link">
          Case overview
        </Link>
        <Link
          href={url + "?view=reconciliation#case-reconciliation"}
          className="text-link"
        >
          Review transactions
        </Link>
        <Link href={url + "?view=investigations"} className="text-link">
          Open notebook
        </Link>
      </div>
      {!data.value ? (
        data.error ? (
          <Feedback {...data} />
        ) : (
          <LoadingDesk name={page} />
        )
      ) : (
        <FinancialDesk
          book={data.value}
          page={page}
          open={open}
          invoice={params.get("invoice") || ""}
          entry={params.get("entry") || ""}
        />
      )}
    </>
  );
}
