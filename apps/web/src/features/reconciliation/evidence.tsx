import { Bridge } from "../study/visuals";
import { useState } from "react";
import { api, errorMessage } from "@/lib/api/client";
import type { Evidence } from "@/lib/api/contracts";
import { ExtractionReview } from "@/features/documents/extraction-review";
import { useWorkspace } from "@/features/workspace/context";
import { label, type Entry, type Result } from "./contracts";

export function EvidenceRecord({
  item,
  balance,
}: {
  item: Entry;
  balance: Result["balances"][number];
}) {
  const { base } = useWorkspace();
  const [file, setFile] = useState<Evidence>(),
    [error, setError] = useState("");
  const path = base + "/documents/" + item.document;
  async function inspect() {
    try {
      setError("");
      setFile(await api<Evidence>(path));
    } catch (e) {
      setError(errorMessage(e));
    }
  }
  return (
    <details className="fact" id={"record-" + item.id}>
      <summary>
        {label(item)} · {balance.status.replaceAll("_", " ")} ·{" "}
        {item.date_value || "Date unavailable"}
      </summary>
      <p>
        Extraction v{item.version} · Review {item.revision} ·{" "}
        {item.direction || "Direction unspecified"}
      </p>
      {item.missing.length > 0 && (
        <p>Missing at extraction · {item.missing.join(", ")}</p>
      )}
      {item.issues.length > 0 && (
        <p className="notice">{item.issues.join(", ").replaceAll("_", " ")}</p>
      )}
      {item.kind === "invoice" &&
        item.currency === "INR" &&
        item.amount &&
        balance.remaining !== null && (
          <Bridge
            invoice={{
              ...balance,
              gross: item.amount,
              remaining: balance.remaining,
            }}
          />
        )}
      {item.kind === "invoice" && (
        <p>
          Original {item.amount || "—"} · Adjustments {balance.adjustments} ·
          Payments {balance.paid} · Fees {balance.fees} · Returned{" "}
          {balance.returned}
        </p>
      )}
      {balance.remaining !== null && (
        <strong>
          {item.kind === "invoice" ? "Signed balance" : "Unallocated"}{" "}
          {item.currency} {balance.remaining}
        </strong>
      )}
      <p>
        <button className="btn secondary" onClick={inspect}>
          Inspect original and extraction
        </button>
      </p>
      {error && <p role="alert">{error}</p>}
      {file && (
        <ExtractionReview
          file={file}
          path={path}
          close={() => setFile(undefined)}
          latest={item.version}
          writable={false}
        />
      )}
      {item.fields.map((f) => (
        <p key={f.id}>
          <b>{f.path}</b> · {f.raw} → {f.value ?? "Unavailable"} · {f.status}{" "}
          {f.correction !== null && " · Correction " + f.correction}
          <br />
          <small>
            {f.method} · {f.extractor} · {f.transformation} ·{" "}
            {JSON.stringify(f.locator)}
          </small>
        </p>
      ))}
    </details>
  );
}
