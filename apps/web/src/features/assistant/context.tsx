"use client";
import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import dynamic from "next/dynamic";
import { Layers } from "lucide-react";
import "./assistant.css";
export type Selection = {
  invoice?: string;
  entry?: string;
  document?: string;
  buyer?: string;
  run?: string;
  node?: string;
  session?: string;
};
const Context = createContext<(value: Selection) => void>(() => {});
export function useSelection({
  invoice,
  entry,
  document,
  buyer,
  run,
  node,
  session,
}: Selection) {
  const update = useContext(Context);
  useEffect(() => {
    update({ invoice, entry, document, buyer, run, node, session });
    return () => update({});
  }, [invoice, entry, document, buyer, run, node, session, update]);
}
const Panel = dynamic(() => import("./panel"), {
  loading: () => (
    <p role="status" className="ai-launch" aria-label="Opening Silora AI">
      <Layers size={25} />
      <span>Opening Silora AI…</span>
    </p>
  ),
});
export function AssistantLayer({
  children,
  workspace,
  caseId,
  workspaceName,
  fictional,
  page,
  navigate,
  canCreate,
}: {
  children: ReactNode;
  workspace: string;
  caseId?: string;
  workspaceName: string;
  fictional: boolean;
  page: string;
  navigate: (section: string, invoice?: string, entry?: string) => void;
  canCreate: boolean;
}) {
  const [scope, set] = useState<Selection>({}),
    [shown, toggle] = useState(false),
    [mounted, mount] = useState(false);
  return (
    <Context.Provider value={set}>
      {children}
      {!shown && (
        <button
          aria-label="Open Silora AI"
          title="Ask Silora"
          className="ai-launch"
          onClick={() => {
            mount(true);
            toggle(true);
          }}
        >
          <Layers size={25} />
          <span>Ask Silora</span>
        </button>
      )}
      {mounted && (
        <Panel
          key={caseId || workspace}
          {...{
            workspace,
            caseId,
            workspaceName,
            fictional,
            page,
            navigate,
            scope,
            shown,
            canCreate,
          }}
          close={() => toggle(false)}
        />
      )}
    </Context.Provider>
  );
}
