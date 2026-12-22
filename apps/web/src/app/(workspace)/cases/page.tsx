import { Cases } from "@/features/cases/list";
export default async function CasesPage({
  searchParams,
}: {
  searchParams: Promise<{ view?: string }>;
}) {
  return <Cases view={(await searchParams).view} />;
}
