import { useState } from "react";
import { api, errorMessage } from "@/lib/api/client";
import type { Evidence } from "@/lib/api/contracts";
import { ExtractionReview } from "@/features/documents/extraction-review";
import { useWorkspace } from "@/features/workspace/context";
import { type Proof, readable } from "./types";
export function Sources({ proofs }: { proofs: Proof[] }) {
  const { base } = useWorkspace();
  const [open, setOpen] = useState<{
      file: Evidence;
      path: string;
      version: number;
    }>(),
    [error, setError] = useState("");
  async function show(p: Proof) {
    const path = base + "/documents/" + p.document;
    try {
      setOpen({ file: await api<Evidence>(path), path, version: p.version });
    } catch (e) {
      setError(errorMessage(e));
    }
  }
  return (
    <div className="atlas-proofs">
      <h3>Supporting records · {proofs.length}</h3>
      {error && <p role="alert">{error}</p>}
      {proofs.map((p) => (
        <article key={p.record} className="fact">
          <b>
            {readable(p.category)} · {p.day}
          </b>{" "}
          {p.currency} {p.amount}
          <p>
            Extraction v{p.version} · review {p.revision} · {p.facts.length}{" "}
            facts
          </p>
          <button className="text-link" onClick={() => show(p)}>
            Open original and fields
          </button>
        </article>
      ))}
      {open && (
        <ExtractionReview
          path={open.path}
          file={open.file}
          latest={open.version}
          close={() => setOpen(undefined)}
          writable={false}
        />
      )}
    </div>
  );
}
