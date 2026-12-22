import { useState } from "react";
import { Feedback } from "@/components/ui/shared";
import { useResource } from "@/lib/api/use-resource";
import { type Privacy, unavailable } from "./governance";
import { readable } from "./intelligence";
export function PrivacyPreview({ path }: { path: string }) {
  const result = useResource<Privacy>(path + "/privacy");
  const [index, setIndex] = useState(0);
  if (!result.value) return <Feedback {...result} />;
  const data = result.value;
  if (data.status !== "ready")
    return <p className="notice">{unavailable(data.status)}</p>;
  const page = data.pages[index];
  if (!page) return <p>No protected text available.</p>;
  return (
    <div className="review-layout">
      <section className="source-view">
        <h3>Protected text · {data.mode}</h3>
        <div className="review-actions">
          <button disabled={!index} onClick={() => setIndex(index - 1)}>
            Previous page
          </button>
          {page.page} / {data.pages.length}
          <button
            disabled={index + 1 === data.pages.length}
            onClick={() => setIndex(index + 1)}
          >
            Next page
          </button>
        </div>
        <pre className="privacy-preview">{page.preview}</pre>
      </section>
      <section className="review-fields">
        <h2>Sensitive information</h2>
        <p>
          Policy {data.policy} · Unrecognized text is hidden. This preview
          remains confidential.
        </p>
        {!page.detections.length && (
          <p>
            No recognized spans on this page. This does not establish that the
            source is safe.
          </p>
        )}
        {page.detections.map((hit, i) => {
          const span = page.mapping.find(
            (m) => m.source_start <= hit.start && m.source_end >= hit.end,
          );
          return (
            <article className="fact" key={i}>
              <strong>
                {readable(hit.entity)} · {readable(hit.sensitivity)}
              </strong>
              <p>
                {hit.status} · {readable(hit.finding)}
              </p>
              <small>
                Source characters {hit.start}–{hit.end}{" "}
                {span &&
                  " · Preview " + span.output_start + "–" + span.output_end}
              </small>
              <small>{hit.recognizer} · Confidence unavailable</small>
            </article>
          );
        })}
      </section>
    </div>
  );
}
