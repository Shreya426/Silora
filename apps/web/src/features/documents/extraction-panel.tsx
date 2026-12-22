import {
  confidence,
  validity,
  readable,
  type ReviewData,
  type Fact,
} from "./intelligence";
export function ExtractionPanel({
  data,
  select,
  edit,
}: {
  data: ReviewData;
  select: (n: number) => void;
  edit?: (f: Fact) => void;
}) {
  const { extraction: v, classification: c } = data;
  return (
    <>
      <section className="review-summary">
        <h2>
          {readable(c.category || c.decision)} · {c.decision}
        </h2>
        <small>{confidence(c)}</small>
        <small>
          Version {v.version} · Revision {v.review_revision} · Job {v.job_id}
        </small>
        {v.missing_fields.length > 0 && (
          <p>Missing · {v.missing_fields.map(readable).join(", ")}</p>
        )}
        {v.validation_errors.map((item, i) => (
          <p key={i} className="warning">
            {item.field_path}{" "}
            {item.row_index != null && "row " + (item.row_index + 1)} ·{" "}
            {item.explanation || readable(item.code)}
          </p>
        ))}
      </section>
      <h3>Machine extraction</h3>
      {!data.fields.length && <p>No extracted fields on this page.</p>}
      {data.fields.map((f) => {
        const l = f.source_locator;
        return (
          <article className="fact" key={f.id}>
            <header className="section-head">
              <strong>
                {readable(f.fact_type.split(".").slice(1).join(" · "))}{" "}
                {f.row_index != null &&
                  !f.fact_type.endsWith(".candidate") &&
                  " · " + (f.row_index + 1)}
              </strong>
              <span className="badge">{validity(f, v.validation_errors)}</span>
            </header>
            <dl>
              <dt>Original</dt>
              <dd>{f.raw_value}</dd>
              <dt>Normalized</dt>
              <dd>{f.normalized_value ?? "Unavailable"}</dd>
              {data.corrections[f.id] != null && (
                <>
                  <dt>Reviewer</dt>
                  <dd className="human">{data.corrections[f.id]}</dd>
                </>
              )}
            </dl>
            <small>{confidence(f)}</small>
            <div className="review-actions">
              {l.page ? (
                <button className="text-link" onClick={() => select(l.page!)}>
                  Show page {l.page}
                </button>
              ) : !l.row && !l.paragraph ? (
                "Page unavailable"
              ) : null}
              {l.table != null && "Table " + l.table}{" "}
              {l.row && "Row " + l.row + " · Column " + l.column}
              {l.paragraph && "Paragraph " + l.paragraph}
              {edit && !f.fact_type.endsWith(".candidate") && (
                <button className="text-link" onClick={() => edit(f)}>
                  Correct
                </button>
              )}
            </div>
            <details>
              <summary>Source details</summary>
              {f.extraction_method} ·{" "}
              {l.engine_version || "Engine version unavailable"} ·{" "}
              {f.extractor_version}
              <br />
              Normalization · {l.normalization || "Unavailable"}
              {l.box && <p>Box · {l.box.join(", ")}</p>}
              {l.span && <p>Offsets · {l.span.join("–")}</p>}
            </details>
          </article>
        );
      })}
    </>
  );
}
