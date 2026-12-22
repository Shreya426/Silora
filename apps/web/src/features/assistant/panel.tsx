import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";
import {
  Layers,
  X,
  Maximize2,
  Minimize2,
  Send,
  Square,
  Copy,
} from "lucide-react";
import { errorMessage } from "@/lib/api/client";
import { useResource } from "@/lib/api/use-resource";
import type { Page, CaseRecord } from "@/lib/api/contracts";
import { inr } from "../study/ledger";
import type { Selection } from "./context";
import { ask, type Answer } from "./stream";
import { Approval } from "./proposal";
const CaseDraft = dynamic(() =>
  import("../cases/form").then((m) => m.CaseForm),
);
type Turn = {
  question: string;
  text: string;
  result?: Answer;
  origin?: Selection;
  error?: string;
  scope: Selection;
};
type Props = {
  workspace: string;
  workspaceName: string;
  caseId?: string;
  fictional: boolean;
  shown: boolean;
  close: () => void;
  scope: Selection;
  page: string;
  navigate: (name: string, id?: string, entry?: string) => void;
  canCreate: boolean;
};
export default function Panel(props: Props) {
  const {
    workspace,
    caseId,
    fictional,
    shown,
    close,
    scope,
    page,
    navigate,
    workspaceName,
  } = props;
  const [large, expand] = useState(false),
    [input, setInput] = useState(""),
    [history, setHistory] = useState<Turn[]>([]),
    [stage, status] = useState(""),
    [copied, copy] = useState(-1);
  const controller = useRef<AbortController | null>(null),
    latest = useRef<HTMLElement>(null);
  const path = fictional
    ? ""
    : "/" + workspace + "/cases/" + caseId + "/assistant";
  useEffect(() => () => controller.current?.abort(), []);
  useEffect(() => {
    if (shown) latest.current?.scrollIntoView({ block: "start" });
  }, [history.length, shown]);
  function go(name: string, id?: string, entry?: string) {
    navigate(name, id, entry);
    close();
  }
  const previous = history.at(-1);
  const followup =
    previous?.origin === scope &&
    previous.result?.invoice &&
    previous.result.invoice !== scope.invoice
      ? {
          ...scope,
          invoice: previous.result.invoice,
          buyer: undefined,
          entry: undefined,
          document: undefined,
        }
      : scope;
  async function send(question: string, context: Selection = followup) {
    if (!question.trim() || controller.current || (!fictional && !caseId))
      return;
    const active = new AbortController();
    controller.current = active;
    const turn: Turn = { question, text: "", scope: context, origin: scope };
    setHistory((h) => [...h.slice(-29), turn]);
    setInput("");
    status("Connecting…");
    const update = (patch: Partial<Turn>) =>
      setHistory((h) => [...h.slice(0, -1), { ...h[h.length - 1], ...patch }]);
    let text = "";
    try {
      await ask(path, question, context, active.signal, (m) => {
        if (active.signal.aborted) return;
        if (m.kind === "stage") status(m.text);
        if (m.kind === "text") {
          text += m.text;
          update({ text });
        }
        if (m.kind === "result") update({ text: text + m.text, result: m });
      });
    } catch (e) {
      update({
        text: "",
        error: active.signal.aborted ? "Stopped." : errorMessage(e),
      });
    } finally {
      controller.current = null;
      status("");
    }
  }
  const prompts =
    page === "Evidence graph"
      ? ["Show related records", "Trace the payment evidence"]
      : [
          "Why is this invoice outstanding?",
          "List all outstanding invoices",
          "Show supporting evidence",
          "Propose a payment allocation",
          "Prepare a report",
        ];
  return (
    <aside
      hidden={!shown}
      className={"copilot" + (large ? " expanded" : "")}
      aria-label="Silora AI"
      onKeyDown={(e) => {
        if (e.key === "Escape") close();
      }}
    >
      <header>
        <b>
          <Layers size={20} />
          Silora AI
        </b>
        <button aria-label="Resize assistant" onClick={() => expand(!large)}>
          {large ? <Minimize2 /> : <Maximize2 />}
        </button>
        <button aria-label="Minimize assistant" onClick={close}>
          <X />
        </button>
      </header>
      <div className="ai-context">
        <b>{workspaceName}</b>
        <small>
          {[page, followup.buyer, followup.invoice, followup.node]
            .filter(Boolean)
            .join(" · ")}
        </small>
        <small>
          {fictional
            ? "Fictional case study · Read only"
            : "Private · Current case only"}{" "}
          · Local evidence tools · No live model
        </small>
      </div>
      <div className="ai-thread">
        {!caseId && !fictional ? (
          <CaseChooser workspace={workspace} close={close} />
        ) : (
          <>
            {!history.length && (
              <>
                <h2>What needs a closer look?</h2>
                <p>
                  Ask about a balance, inspect its sources or prepare a decision
                  for review.
                </p>
              </>
            )}
            {history.map((t, i) => (
              <article
                ref={i === history.length - 1 ? latest : undefined}
                key={i}
              >
                <p className="ai-question">{t.question}</p>
                <p>{t.text}</p>
                {t.result && <small>Response complete</small>}
                {t.error && (
                  <p role="alert">
                    {t.error}{" "}
                    <button
                      className="text-link"
                      onClick={() => send(t.question, t.scope)}
                    >
                      Retry
                    </button>
                  </p>
                )}
                {t.result && (
                  <>
                    <Result
                      answer={t.result}
                      go={go}
                      fictional={fictional}
                      canCreate={props.canCreate}
                      workspace={workspace}
                    />
                    {t.result.proposal && !fictional && (
                      <Approval
                        key={t.result.proposal.id}
                        proposal={t.result.proposal}
                        path={path}
                      />
                    )}
                    <button
                      className="text-link"
                      onClick={async () => {
                        try {
                          await navigator.clipboard.writeText(
                            (fictional ? "Fictional case study · " : "") +
                              t.text +
                              "\n" +
                              (t.result?.references || [])
                                .map((r) => r.label)
                                .join("\n"),
                          );
                          copy(i);
                        } catch {
                          copy(-2);
                        }
                      }}
                    >
                      <Copy size={13} />
                      {copied === i
                        ? "Copied"
                        : copied === -2
                          ? "Copy unavailable"
                          : "Copy"}
                    </button>
                  </>
                )}
              </article>
            ))}
            {stage && <p role="status">{stage}</p>}
          </>
        )}
      </div>
      {(caseId || fictional) && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void send(input);
          }}
        >
          <div className="ai-prompts">
            {prompts.map((p) => (
              <button
                type="button"
                disabled={!!stage}
                key={p}
                onClick={() => send(p)}
              >
                {p}
              </button>
            ))}
          </div>
          <div className="ai-input">
            <textarea
              aria-label="Ask Silora"
              placeholder="Ask Silora to investigate…"
              maxLength={600}
              rows={2}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (
                  e.key === "Enter" &&
                  !e.shiftKey &&
                  !e.nativeEvent.isComposing
                ) {
                  e.preventDefault();
                  void send(input);
                }
              }}
            />
            {stage ? (
              <button
                type="button"
                aria-label="Stop response"
                onClick={() => controller.current?.abort()}
              >
                <Square />
              </button>
            ) : (
              <button aria-label="Send question" disabled={!input.trim()}>
                <Send />
              </button>
            )}
          </div>
        </form>
      )}
    </aside>
  );
}
function CaseChooser({
  workspace,
  close,
}: {
  workspace: string;
  close: () => void;
}) {
  const [query, set] = useState(""),
    [term, search] = useState("");
  const result = useResource<Page<CaseRecord>>(
    "/" + workspace + "/cases?search=" + encodeURIComponent(term),
  );
  return (
    <>
      <h2>Choose a case to investigate</h2>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          search(query);
        }}
      >
        <input
          aria-label="Find case"
          placeholder="Buyer, invoice or case"
          value={query}
          onChange={(e) => set(e.target.value)}
        />
        <button className="text-link">Search</button>
      </form>
      {result.error && <p>{result.error}</p>}
      {result.value?.items.map((c) => (
        <a
          className="ai-source"
          key={c.id}
          href={"/cases/" + c.id + "?view=finance"}
          onClick={close}
        >
          {c.title} · {c.reference}
        </a>
      ))}
      {result.value && !result.value.items.length && (
        <p>
          No matching cases. Create a case or select Sahya in the workspace
          switcher.
        </p>
      )}
    </>
  );
}
function Result({
  answer: a,
  go,
  fictional,
  canCreate,
}: {
  answer: Answer;
  go: Props["navigate"];
  fictional: boolean;
  canCreate: boolean;
  workspace: string;
}) {
  const [draft, setDraft] = useState(false);
  return (
    <div className="ai-result">
      {a.outstanding?.map((item) => (
        <button
          className="ai-source"
          key={item.invoice}
          onClick={() => go("Reconciliation", item.invoice)}
        >
          <b>
            {item.invoice} · {inr(item.balance)} ↗
          </b>
          <small>{item.evidence}</small>
        </button>
      ))}
      {a.invoice && <h3>{a.invoice}</h3>}
      {Object.entries(a.amounts || {}).map(([label, value]) => (
        <div key={label} className="row">
          <span>{label}</span>
          <b>{inr(value)}</b>
          <i
            aria-hidden="true"
            style={{
              width:
                (100 * Math.abs(Number(value))) /
                  Math.max(
                    1,
                    ...Object.values(a.amounts || {}).map((v) =>
                      Math.abs(Number(v)),
                    ),
                  ) +
                "%",
            }}
          />
        </div>
      ))}
      {!!a.references?.length && <h4>Supporting evidence</h4>}
      {a.references?.map((r) => (
        <button
          className="ai-source"
          key={r.id}
          onClick={() => go("Documents", a.invoice, r.id)}
        >
          {r.label}
        </button>
      ))}

      {a.destination && (
        <div className="actions">
          <button
            className="btn secondary"
            onClick={() => go(a.destination!, a.invoice)}
          >
            Open {a.destination.toLowerCase()}
          </button>
          {a.invoice && (
            <button
              className="text-link"
              onClick={() => go("Evidence graph", a.invoice)}
            >
              Explore graph
            </button>
          )}
          {a.destination === "Cases" && canCreate && !fictional && (
            <button onClick={() => setDraft(true)} className="text-link">
              Review new case
            </button>
          )}
        </div>
      )}
      {draft &&
        !fictional &&
        canCreate &&
        a.invoice &&
        a.destination === "Cases" && (
          <CaseDraft invoiceDraft={a.invoice} cancel={() => setDraft(false)} />
        )}
    </div>
  );
}
