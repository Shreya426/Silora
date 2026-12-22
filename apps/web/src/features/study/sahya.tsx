import { useResource } from "@/lib/api/use-resource";
import { Feedback } from "@/components/ui/shared";
import type { Ledger } from "./ledger";
import { FinancialDesk, type DeskProps } from "./study";
export default function Sahya(props: DeskProps) {
  const edition = useResource<Ledger>("/sahya");
  if (!edition.value) return <Feedback name={props.page} {...edition} />;
  return <FinancialDesk book={edition.value} {...props} />;
}
