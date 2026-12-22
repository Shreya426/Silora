import { useState, useEffect } from "react";
import { originalBlob, errorMessage } from "@/lib/api/client";
import type { Evidence } from "@/lib/api/contracts";
export function SourceViewer({
  file,
  path,
  page,
  count,
  go,
}: {
  file: Evidence;
  path: string;
  page: number;
  count: number;
  go: (n: number) => void;
}) {
  const [source, setSource] = useState<{
    url?: string;
    text?: string;
    error?: string;
  }>({});
  const mime = file.media_type;
  useEffect(() => {
    const controller = new AbortController();
    let url = "";
    originalBlob(
      path + "/download",
      AbortSignal.any([controller.signal, AbortSignal.timeout(45000)]),
    )
      .then(async (blob) => {
        if (controller.signal.aborted) return;
        if (mime === "text/csv") {
          const text = await blob.slice(0, 100000).text();
          if (!controller.signal.aborted)
            setSource({
              text: text + (blob.size > 100000 ? "\n… Preview truncated" : ""),
            });
          return;
        }
        if (!["application/pdf", "image/png", "image/jpeg"].includes(mime)) {
          setSource({ error: "Unsupported preview" });
          return;
        }
        url = URL.createObjectURL(blob.slice(0, blob.size, mime));
        setSource({ url });
      })
      .catch((e) => {
        if (!controller.signal.aborted) setSource({ error: errorMessage(e) });
      });
    return () => {
      controller.abort();
      if (url) URL.revokeObjectURL(url);
    };
  }, [mime, path]);
  return (
    <section className="source-view">
      <header className="review-actions">
        <h3>Original evidence</h3>
        {count > 0 && (
          <>
            <button disabled={page <= 1} onClick={() => go(page - 1)}>
              Previous page
            </button>
            <span>
              {page} / {count}
            </span>
            <button disabled={page >= count} onClick={() => go(page + 1)}>
              Next page
            </button>
          </>
        )}
      </header>
      {source.error ? (
        <p role="alert">{source.error}</p>
      ) : source.text != null ? (
        <pre>{source.text}</pre>
      ) : !source.url ? (
        <p role="status">Loading original…</p>
      ) : mime === "application/pdf" ? (
        <iframe
          key={page}
          title="Original PDF"
          src={source.url + "#page=" + page + "&view=FitH"}
        />
      ) : (
        <picture>
          <img src={source.url} alt="Original evidence" />
        </picture>
      )}
      <small>
        If the preview is unavailable, close review and download the original.
      </small>
    </section>
  );
}
