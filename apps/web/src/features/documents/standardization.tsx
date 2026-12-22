import { useState } from "react";
import { Feedback } from "@/components/ui/shared";
import { api, errorMessage } from "@/lib/api/client";
import { useResource } from "@/lib/api/use-resource";
import {
  type Standardization,
  type Pair,
  type Decision,
  unavailable,
} from "./governance";
function Candidate({
  pair,
  path,
  editable,
  reload,
}: {
  pair: Pair;
  path: string;
  editable: boolean;
  reload: () => void;
}) {
  const [busy, setBusy] = useState(false),
    [problem, setProblem] = useState("");
  async function resolve(decision: Decision) {
    setBusy(true);
    setProblem("");
    try {
      const revision = await api<number>(path + "/resolutions", "POST", {
        left_id: pair.left_id,
        right_id: pair.right_id,
        expected_revision: pair.revision,
        decision,
      });
      if (revision !== pair.revision + 1)
        throw Error("Reload to check the current decision.");
      reload();
    } catch (e) {
      setProblem(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <article className="fact">
      <strong>
        {pair.source} ↔ {pair.candidate}
      </strong>
      <p>
        {pair.reason === "conflict"
          ? "Conflicting identifiers"
          : pair.reason === "identifier"
            ? "Shared identifier"
            : "Matching alias"}
      </p>
      <small>
        Document {pair.document_id} · Version ID {pair.extraction_id}
      </small>
      <small>
        {pair.decision
          ? pair.decision +
            " · Revision " +
            pair.revision +
            " · " +
            pair.reviewer_id
          : "Awaiting human review"}
      </small>
      {editable && (
        <div className="review-actions">
          {(["same", "distinct", "defer"] as const).map((action) => (
            <button
              disabled={busy}
              key={action}
              onClick={() => resolve(action)}
            >
              {action === "same"
                ? "Same entity"
                : action === "distinct"
                  ? "Different entities"
                  : "Defer"}
            </button>
          ))}
        </div>
      )}
      {problem && (
        <p role="alert">
          {problem} <button onClick={reload}>Reload candidates</button>
        </p>
      )}
    </article>
  );
}
export function StandardizationPanel({
  path,
  editable,
}: {
  path: string;
  editable: boolean;
}) {
  const result = useResource<Standardization>(path + "/standardization");
  const [limit, setLimit] = useState(50);
  if (!result.value) return <Feedback {...result} />;
  const data = result.value;
  if (data.status !== "ready")
    return <p className="notice">{unavailable(data.status)}</p>;
  return (
    <div className="review-layout">
      <section className="review-fields">
        <h2>Canonical values</h2>
        <p>
          {data.projection === "ready"
            ? "Regenerated from corrected fields."
            : "Restricted machine snapshot."}{" "}
          See Extraction for original values and corrections.
        </p>
        {data.corrected && (
          <p className="notice">
            The source has corrections. Revision {data.revision} ·{" "}
            {data.projection}. Entity decisions are paused for this snapshot.
          </p>
        )}
        {!data.canonical.length && <p>No normalized fields available.</p>}
        {data.canonical.slice(0, limit).map((field, i) => (
          <article key={i} className="fact">
            <strong>
              {field.path} {field.row != null && " · Row " + (field.row + 1)}
            </strong>
            <p>
              {field.value ?? "Unavailable"} · {field.status}
            </p>
            <small>
              {field.reason} {field.transformation} · {field.version}
            </small>
          </article>
        ))}
        {data.canonical.length > limit && (
          <button className="text-link" onClick={() => setLimit(limit + 50)}>
            Show more values
          </button>
        )}
      </section>
      <section className="review-fields">
        <h2>Entity candidates</h2>
        <p>Decisions link observations. No records are merged.</p>
        {!data.pairs.length && <p>No candidate pairs found.</p>}
        {data.pairs.slice(0, 100).map((pair) => (
          <Candidate
            key={pair.left_id + pair.right_id}
            pair={pair}
            path={path}
            editable={editable && !data.corrected}
            reload={result.reload}
          />
        ))}
        {data.pairs.length > 100 && <p>Showing the first 100 candidates.</p>}
        <h3>Observed entities</h3>
        {data.entities.map((entity, i) => (
          <article key={i} className="fact">
            <strong>{entity.display}</strong> · {entity.kind}
            <small>
              Alias · {entity.alias}{" "}
              {data.duplicates.includes(entity.alias) && " · Repeated"}
            </small>
            <small>
              {entity.path} {entity.identifier}
            </small>
          </article>
        ))}
      </section>
    </div>
  );
}
