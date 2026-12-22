import { useState, useRef } from "react";
import { useWorkspace } from "@/features/workspace/context";
import { api, errorMessage } from "@/lib/api/client";
import { useResource } from "@/lib/api/use-resource";
import { Feedback } from "@/components/ui/shared";
import type { Evidence } from "@/lib/api/contracts";
import { readable, type Summary, type Job } from "./intelligence";
import dynamic from "next/dynamic";
const ExtractionReview = dynamic(
  () => import("./extraction-review").then((m) => m.ExtractionReview),
  { loading: () => <p role="status">Opening evidence…</p> },
);
function Attempts({ path }: { path: string }) {
  const result =
    useResource<
      { attempt_number: number; outcome: string; error_code: string }[]
    >(path);
  return result.value ? (
    <ol>
      {result.value.map((a) => (
        <li key={a.attempt_number}>
          Attempt {a.attempt_number} · {readable(a.outcome || "running")}{" "}
          {a.error_code && readable(a.error_code)}
        </li>
      ))}
    </ol>
  ) : (
    <Feedback {...result} />
  );
}
function History({ path }: { path: string }) {
  const [page, setPage] = useState(1),
    [job, setJob] = useState("");
  const result = useResource<Job[]>(path + "/processing-history?page=" + page);
  return result.value ? (
    <section>
      {result.value.map((j) => (
        <div key={j.id}>
          <button
            className="text-link"
            onClick={() => setJob(j.id === job ? "" : j.id)}
          >
            {new Date(j.created_at).toLocaleString()} · {readable(j.status)} ·{" "}
            {j.attempt_count} attempts {j.error_code && readable(j.error_code)}
          </button>
          {job === j.id && (
            <Attempts path={path + "/processing-jobs/" + j.id + "/attempts"} />
          )}
        </div>
      ))}
      {page > 1 && (
        <button onClick={() => setPage(page - 1)}>Newer jobs</button>
      )}
      {result.value.length === 50 && (
        <button onClick={() => setPage(page + 1)}>Older jobs</button>
      )}
    </section>
  ) : (
    <Feedback {...result} />
  );
}
export function ProcessingControls({
  file,
  summary: s,
  refresh,
  writable,
}: {
  file: Evidence;
  summary: Summary;
  refresh: () => void;
  writable: boolean;
}) {
  const { base, canManage, canCreate, userId } = useWorkspace();
  const path = base + "/documents/" + file.id;
  const [history, setHistory] = useState(false),
    [review, setReview] = useState(false),
    [problem, setProblem] = useState(""),
    [busy, setBusy] = useState(false);
  const request = useRef("");
  const active = s.status === "pending" || s.status === "processing";
  async function run() {
    setBusy(true);
    setProblem("");
    try {
      request.current ||= crypto.randomUUID();
      await api(
        path +
          (active ? "/processing-jobs/" + s.job_id + "/cancel" : "/process"),
        "POST",
        active ? undefined : { request_key: request.current },
      );
      request.current = "";
      refresh();
    } catch (e) {
      setProblem(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  if (!/\.(pdf|png|jpe?g|csv)$/i.test(file.original_name))
    return <small>Storage only</small>;
  return (
    <section className="processing">
      <small role="status">
        {readable(s.status)}{" "}
        {s.job_id && (
          <>
            · Attempt {s.attempt_count}/{s.max_attempts}
          </>
        )}{" "}
        {s.status === "pending" &&
          s.attempt_count > 0 &&
          " · Retry " + new Date(s.next_attempt_at).toLocaleString()}{" "}
        {s.error_code &&
          " · We couldn’t process this document. Check processing history."}
      </small>
      <div className="review-actions">
        {writable &&
          canCreate &&
          (!active || canManage || s.requested_by === userId) && (
            <button className="text-link" disabled={busy} onClick={run}>
              {active
                ? "Cancel processing"
                : s.status === "failed"
                  ? "Retry processing"
                  : s.job_id
                    ? "Process again"
                    : "Process document"}
            </button>
          )}
        {s.version && (
          <button className="text-link" onClick={() => setReview(true)}>
            Review {readable(s.category)} · v{s.version} ·{" "}
            {readable(s.result_status)}
          </button>
        )}
        {s.job_id && (
          <button
            className="text-link"
            aria-expanded={history}
            onClick={() => setHistory(!history)}
          >
            Processing history
          </button>
        )}
        <button className="text-link" onClick={refresh}>
          Refresh
        </button>
      </div>
      {problem && <p role="alert">{problem}</p>}
      {history && (
        <History
          key={String(s.job_id) + s.status + s.attempt_count}
          path={path}
        />
      )}
      {review && (
        <ExtractionReview
          file={file}
          path={path}
          writable={writable}
          latest={s.version!}
          close={() => {
            setReview(false);
            refresh();
          }}
        />
      )}
    </section>
  );
}
