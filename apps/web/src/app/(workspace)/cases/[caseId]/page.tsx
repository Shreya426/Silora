import { notFound } from "next/navigation";
import { z } from "zod";
import { CaseDetail } from "@/features/cases/detail";
export default async function CasePage({
  params,
  searchParams,
}: {
  searchParams: Promise<{ view?: string }>;
  params: Promise<{ caseId: string }>;
}) {
  const { caseId } = await params;
  if (!z.uuid().safeParse(caseId).success) notFound();
  return (
    <CaseDetail
      key={(await searchParams).view}
      caseId={caseId}
      view={(await searchParams).view}
    />
  );
}
