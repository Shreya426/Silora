import { useEffect, useRef, useState } from "react";
import { useWorkspace } from "@/features/workspace/context";
import { api, errorMessage } from "@/lib/api/client";
import { useResource } from "@/lib/api/use-resource";
import type { Evidence } from "@/lib/api/contracts";
import { Feedback } from "@/components/ui/shared";
import { PrivacyPreview } from "./privacy-preview";
import { StandardizationPanel } from "./standardization";
import { SourceViewer } from "./source-viewer";
import { ExtractionPanel } from "./extraction-panel";
import type { Fact, Version, ReviewData } from "./intelligence";
function Pager({
  label,
  page,
  next,
  move,
}: {
  label: string;
  page: number;
  next: boolean;
  move: (page: number) => void;
}) {
  return page > 1 || next ? (
    <div className="review-actions">
      <button disabled={page === 1} onClick={() => move(page - 1)}>
        Previous {label}
      </button>
      {page}
      <button disabled={!next} onClick={() => move(page + 1)}>
        Next {label}
      </button>
    </div>
  ) : null;
}
export function ExtractionReview({
  file,
  path,
  close,
  latest,
  writable,
}: {
  file: Evidence;
  path: string;
  close: () => void;
  latest: number;
  writable: boolean;
}) {
  const { canManage, workspace } = useWorkspace();
  const [tab, setTab] = useState("Extraction");
  const dialog = useRef<HTMLDialogElement>(null);
  const [batch, setBatch] = useState(1),
    [selected, setSelected] = useState("");
  const versions = useResource<Version[]>(path + "/extractions?page=" + batch);
  const current =
    versions.value?.find((v) => v.id === selected) ?? versions.value?.[0];
  const [dirty, setDirty] = useState(false);
  useEffect(() => {
    const el = dialog.current!;
    el.showModal();
    return () => el.close();
  }, []);
  useEffect(() => {
    if (!dirty) return;
    function warn(e: BeforeUnloadEvent) {
      e.preventDefault();
      e.returnValue = true;
    }
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  function leave() {
    return !dirty || window.confirm("Discard the unsaved correction?");
  }
  return (
    <dialog
      ref={dialog}
      aria-label="Extraction review"
      className="review-dialog"
      onCancel={(e) => {
        e.preventDefault();
        if (leave()) close();
      }}
    >
      <header className="review-actions">
        <h2>{tab === "Privacy" ? "Protected preview" : file.original_name}</h2>
        {(canManage || workspace.role === "reviewer") &&
          ["Extraction", "Privacy", "Standardization"].map((name) => (
            <button
              key={name}
              className="text-link"
              disabled={dirty}
              aria-pressed={name === tab}
              onClick={() => setTab(name)}
            >
              {name}
            </button>
          ))}
        {current && (
          <select
            aria-label="Extraction version"
            disabled={dirty}
            value={current.id}
            onChange={(e) => setSelected(e.target.value)}
          >
            {versions.value?.map((v) => (
              <option key={v.id} value={v.id}>
                Version {v.version}
              </option>
            ))}
          </select>
        )}
        {!dirty && (
          <Pager
            label="versions"
            page={batch}
            next={versions.value?.length === 50}
            move={setBatch}
          />
        )}
        <button
          className="btn secondary"
          onClick={() => {
            if (leave()) close();
          }}
        >
          Close review
        </button>
      </header>
      {!versions.value ? (
        <Feedback {...versions} />
      ) : current ? (
        tab === "Privacy" ? (
          <PrivacyPreview
            key={current.id}
            path={path + "/extractions/" + current.id}
          />
        ) : tab === "Standardization" ? (
          <StandardizationPanel
            key={current.id}
            path={path + "/extractions/" + current.id}
            editable={writable && current.version === latest}
          />
        ) : (
          <VersionPanel
            key={current.id}
            file={file}
            path={path}
            id={current.id}
            editable={writable && current.version === latest}
            dirty={setDirty}
          />
        )
      ) : (
        <p>No extraction available.</p>
      )}
    </dialog>
  );
}
function VersionPanel({
  file,
  path,
  id,
  editable,
  dirty,
}: {
  file: Evidence;
  path: string;
  id: string;
  editable: boolean;
  dirty: (v: boolean) => void;
}) {
  const { canManage, workspace } = useWorkspace();
  const [page, setPage] = useState(1),
    [history, setHistory] = useState(1),
    [source, setSource] = useState(1);
  const result = useResource<ReviewData>(
    path + "/extractions/" + id + "?page=" + page + "&history_page=" + history,
  );
  const [draft, setDraft] = useState<{ field: Fact; value: string }>(),
    [problem, setProblem] = useState(""),
    [busy, setBusy] = useState(false);
  const data = result.value;
  const permitted = editable && (canManage || workspace.role === "reviewer");
  function clear() {
    setDraft(undefined);
    dirty(false);
    setProblem("");
  }
  async function save(action: "confirmed" | "rejected" | "corrected") {
    if (!data || busy) return;
    setBusy(true);
    setProblem("");
    try {
      const revision = await api<number>(path + "/reviews", "POST", {
        action,
        extraction_id: id,
        expected_revision: data.extraction.review_revision,
        ...(draft ? { fact_id: draft.field.id, new_value: draft.value } : {}),
      });
      if (revision !== data.extraction.review_revision + 1)
        throw Error("Unexpected revision. Reload to check the review.");
      clear();
      setHistory(1);
      result.reload();
    } catch (e) {
      setProblem(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="review-layout">
      <SourceViewer
        file={file}
        path={path}
        page={source}
        count={data?.page_methods.length ?? 0}
        go={setSource}
      />
      <section className="review-fields">
        {problem && (
          <div role="alert" className="notice">
            {problem}
            <button
              onClick={() => {
                setProblem("");
                result.reload();
              }}
            >
              Reload review
            </button>
          </div>
        )}
        {!data ? (
          <Feedback {...result} />
        ) : (
          <>
            {draft ? (
              <form
                key={draft.field.id}
                className="review-editor"
                onSubmit={(e) => {
                  e.preventDefault();
                  void save("corrected");
                }}
              >
                <label>
                  Correction for {draft.field.fact_type}
                  <input
                    autoFocus
                    required
                    maxLength={256}
                    value={draft.value}
                    onChange={(e) =>
                      setDraft({ ...draft, value: e.target.value })
                    }
                  />
                </label>
                <div className="review-actions">
                  <button
                    className="btn"
                    disabled={busy || !draft.value.trim()}
                  >
                    Save correction
                  </button>
                  <button type="button" disabled={busy} onClick={clear}>
                    Discard
                  </button>
                </div>
              </form>
            ) : permitted ? (
              <div className="review-actions">
                <button
                  className="btn"
                  disabled={busy}
                  onClick={() => save("confirmed")}
                >
                  Confirm extraction
                </button>
                <button
                  className="btn secondary"
                  disabled={busy}
                  onClick={() => save("rejected")}
                >
                  Reject extraction
                </button>
              </div>
            ) : (
              <p>Read-only extraction</p>
            )}
            <ExtractionPanel
              data={data}
              select={setSource}
              edit={
                permitted && !draft && !busy
                  ? (field) => {
                      dirty(true);
                      setDraft({
                        field,
                        value:
                          data.corrections[field.id] ??
                          field.normalized_value ??
                          field.raw_value,
                      });
                    }
                  : undefined
              }
            />
            {!draft && (
              <Pager
                label="fields"
                page={page}
                next={data.fields.length === 100}
                move={setPage}
              />
            )}
            <h3>Review history</h3>
            {!data.history.length && <p>No decisions on this page.</p>}
            {data.history.map((e) => (
              <article className="fact" key={e.revision}>
                #{e.revision} · {e.action}{" "}
                {e.fact_id && (
                  <p>
                    {data.fields.find((f) => f.id === e.fact_id)?.fact_type ??
                      e.fact_id}{" "}
                    · {e.prior_value} → {e.new_value}
                  </p>
                )}
                <small>
                  {e.reviewer_id} · {new Date(e.created_at).toLocaleString()}
                </small>
                {e.note}
              </article>
            ))}
            {!draft && (
              <Pager
                label="decisions"
                page={history}
                next={data.more_history}
                move={setHistory}
              />
            )}
          </>
        )}
      </section>
    </div>
  );
}
