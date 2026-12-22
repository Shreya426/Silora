"use client";
import { useState, useMemo } from "react";
import Link from "next/link";
import { Download, FileText } from "lucide-react";
import { Feedback, Empty, Pagination } from "@/components/ui/shared";
import { useWorkspace } from "@/features/workspace/context";
import { useResource } from "@/lib/api/use-resource";
import { download, errorMessage } from "@/lib/api/client";
import { dateLabel } from "@/lib/format";
import type { Evidence, Page } from "@/lib/api/contracts";
import { ProcessingControls } from "./processing-controls";
import { useProcessing } from "./use-processing";
import "./review.css";
import { UploadOriginal } from "./upload";
export function DocumentLibrary({
  caseId,
  writable,
  locked,
  onSaved,
}: {
  caseId?: string;
  writable?: boolean;
  locked?: boolean;
  onSaved?: () => void;
}) {
  const { base, userId } = useWorkspace();
  const [search, find] = useState("");
  const [page, setPage] = useState(1);
  const [problem, setProblem] = useState(""),
    [busy, setBusy] = useState("");
  const path = base + (caseId ? "/cases/" + caseId : "") + "/documents";
  const result = useResource<Page<Evidence>>(path + "?page=" + page);
  const processing = useProcessing(
    base,
    result.value?.items.map((file) => file.id).join(",") ?? "",
  );
  const byDocument = useMemo(
    () => Map.groupBy(processing.rows ?? [], (row) => row.document_id),
    [processing.rows],
  );
  const [category, selectCategory] = useState("");
  const files = (result.value?.items ?? [])
    .filter(
      (f) => !category || (f.document_type ?? "Unclassified") === category,
    )
    .filter((f) =>
      [
        f.original_name,
        f.document_type,
        f.status,
        ...(byDocument.get(f.id) ?? []).flatMap((row) => [
          row.category,
          row.result_status,
          row.status,
        ]),
      ]
        .join(" ")
        .toLowerCase()
        .replaceAll("_", " ")
        .includes(search.trim().toLowerCase().replaceAll("_", " ")),
    );
  async function retrieve(file: Evidence) {
    setBusy(file.id);
    setProblem("");
    try {
      await download(
        base + "/documents/" + file.id + "/download",
        file.original_name,
      );
    } catch (error) {
      setProblem(errorMessage(error));
    } finally {
      setBusy("");
    }
  }
  return (
    <section id={caseId ? "case-files" : undefined} className="card">
      <header className="section-head">
        <h2>{caseId ? "Documents" : "Original files"}</h2>
        <small>{result.value ? result.value.total + " files" : ""}</small>
      </header>
      {result.value?.items.length ? (
        <div className="file-types">
          {[
            "",
            ...new Set(
              result.value.items.map((f) => f.document_type ?? "Unclassified"),
            ),
          ].map((t) => (
            <button
              key={t}
              className="filter-chip"
              aria-pressed={t === category}
              onClick={() => selectCategory(t)}
            >
              {t ? t.replaceAll("_", " ") : "All types"} ·{" "}
              {
                result.value?.items.filter(
                  (f) => !t || (f.document_type ?? "Unclassified") === t,
                ).length
              }
            </button>
          ))}
        </div>
      ) : null}
      {Boolean(result.value?.items.length) && (
        <div className="toolbar">
          <input
            type="search"
            aria-label="Find a file on this page"
            placeholder="File name, category or status"
            value={search}
            onChange={(e) => find(e.target.value)}
          />
          <small>
            Review processing, extracted fields and source evidence.
          </small>
        </div>
      )}
      {writable && (
        <UploadOriginal
          path={path}
          onSaved={() => {
            setPage(1);
            result.reload();
            onSaved?.();
          }}
        />
      )}
      {problem && (
        <p role="alert" className="notice">
          {problem}
        </p>
      )}
      {!result.value ? (
        <Feedback name="Documents" {...result} />
      ) : (
        <>
          {processing.error && (
            <p role="alert">
              Processing unavailable. {processing.error}{" "}
              <button className="text-link" onClick={processing.refresh}>
                Retry
              </button>
            </p>
          )}
          {!result.value.items.length ? (
            <Empty
              title="No evidence uploaded"
              detail={
                caseId
                  ? "Original documents attached to this case will appear here."
                  : "Open a case to upload the first original document."
              }
            >
              {!caseId && (
                <Link className="text-link" href="/cases">
                  Browse cases
                </Link>
              )}
            </Empty>
          ) : !files.length ? (
            <p className="pad">
              No matching files on this page.{" "}
              <button
                className="text-link"
                onClick={() => {
                  find("");
                  selectCategory("");
                }}
              >
                Clear search
              </button>
            </p>
          ) : (
            files.map((file) => (
              <article className="file-row" key={file.id}>
                <FileText size={20} />
                <div>
                  <b>{file.original_name}</b>
                  <small>
                    {file.document_type || "Uncategorised"} ·{" "}
                    {file.size_bytes.toLocaleString("en-IN")} bytes ·{" "}
                    {dateLabel(file.created_at, true)}
                  </small>
                  <details>
                    <summary>File details</summary>
                    <p>
                      {file.media_type} · Uploaded by{" "}
                      {file.uploaded_by === userId ? "you" : file.uploaded_by}
                    </p>
                    <small>SHA-256 · {file.sha256}</small>
                  </details>
                  {byDocument.get(file.id)?.map((summary) => (
                    <ProcessingControls
                      key={file.id}
                      file={file}
                      summary={summary}
                      refresh={processing.refresh}
                      writable={!locked}
                    />
                  ))}
                  {!caseId && (
                    <Link href={"/cases/" + file.case_id} className="text-link">
                      View case
                    </Link>
                  )}
                </div>
                <span className="badge">{file.status}</span>
                <button
                  className="icon"
                  title="Download original"
                  aria-label={"Download " + file.original_name}
                  disabled={!!busy}
                  onClick={() => retrieve(file)}
                >
                  {busy === file.id ? "…" : <Download size={18} />}
                </button>
              </article>
            ))
          )}
          <Pagination
            result={result.value}
            onPage={(next) => {
              find("");
              setPage(next);
            }}
          />
        </>
      )}
    </section>
  );
}
