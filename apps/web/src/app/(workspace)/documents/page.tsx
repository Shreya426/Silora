import { Title } from "@/components/ui/shared";
import { DocumentLibrary } from "@/features/documents/library";
import Link from "next/link";
export default function DocumentsPage() {
  return (
    <>
      <Title
        title="Documents"
        subtitle="Private originals across this workspace. Upload from a case."
      >
        <Link href="/cases" className="btn">
          Browse cases
        </Link>
      </Title>
      <DocumentLibrary />
    </>
  );
}
