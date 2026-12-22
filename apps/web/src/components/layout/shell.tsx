"use client";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import {
  Layers,
  PanelLeft,
  Compass,
  Landmark,
  Users,
  Scale,
  TriangleAlert,
  LockKeyhole,
  LayoutGrid,
  Folder,
  Files,
  ArrowLeftRight,
  Network,
  ScanSearch,
  ChartNoAxesColumn,
  Settings,
  ChevronRight,
  ChevronsUpDown,
  Menu,
  X,
  Plus,
  LogOut,
} from "lucide-react";
import { logout } from "@/app/actions";
import { api, errorMessage } from "@/lib/api/client";
import type { Workspace } from "@/lib/api/contracts";
import { useResource } from "@/lib/api/use-resource";
import { WorkspaceContext, preferenceKey } from "@/features/workspace/context";
import { Feedback } from "@/components/ui/shared";

import { AssistantLayer } from "@/features/assistant/context";
import dynamic from "next/dynamic";
import { sections } from "@/features/study/ledger";
const Sahya = dynamic(() => import("@/features/study/sahya"), {
  loading: () => <p role="status">Opening the read-only ledger…</p>,
});
const example: Workspace = {
  id: "sahya",
  name: "Sahya Industrial Supplies",
  role: "reviewer",
  business_type: null,
  industry: null,
  country: "India",
  city: null,
  state: null,
  gstin: null,
  contact_email: null,
  contact_phone: null,
};
const navigation = [
  { name: "Overview", path: "/dashboard", icon: LayoutGrid },
  { name: "Cases", path: "/cases", icon: Folder },
  { name: "Documents", path: "/documents", icon: Files },
];
const tools = [
  { name: "Financial overview", view: "finance", icon: Landmark },
  { name: "Transactions", view: "transactions", icon: ArrowLeftRight },
  { name: "Reconciliation", view: "reconciliation", icon: Scale },
  { name: "Counterparties", view: "parties", icon: Users },
  { name: "Anomalies", view: "anomalies", icon: TriangleAlert },
  { name: "Evidence graph", view: "graph", icon: Network },
  { name: "Investigations", view: "investigations", icon: ScanSearch },
  { name: "Reports", view: "reports", icon: ChartNoAxesColumn },
];
type Account = { id: string; name: string; unavailable: boolean };
export function Shell({
  account,
  children,
}: {
  account: Account;
  children: ReactNode;
}) {
  const listing = useResource<Workspace[]>("");
  if (!listing.value)
    return (
      <main className="center-state">
        <Feedback {...listing} />
        <form action={logout}>
          <button className="text-link">Log out</button>
        </form>
      </main>
    );
  return (
    <SelectedWorkspace
      account={account}
      workspaces={listing.value}
      refresh={listing.reload}
    >
      {children}
    </SelectedWorkspace>
  );
}
function SelectedWorkspace({
  account,
  workspaces,
  children,
  refresh,
}: {
  account: Account;
  workspaces: Workspace[];
  children: ReactNode;
  refresh: () => void;
}) {
  const params = useSearchParams();
  const view = params.get("view");

  const section =
    sections.find((s) => s === params.get("section")) || "Overview";

  const path = usePathname(),
    router = useRouter();
  const automatic = path === "/dashboard" && !params.has("workspace");
  const [selected, setSelected] = useState(() => {
    const saved = localStorage.getItem(preferenceKey(account.id));
    const savedBusiness = workspaces.find((w) => w.id === saved);
    if (automatic && !savedBusiness?.has_cases)
      return workspaces.find((w) => w.has_cases)?.id ?? saved;
    return saved;
  });
  const preferred = workspaces.find((w) => w.id === selected);
  const populated = preferred?.has_cases
    ? preferred
    : workspaces.find((w) => w.has_cases);
  const fictional =
    params.get("workspace") === "sahya" || (automatic && !populated);
  const workspace = fictional
    ? example
    : ((automatic ? populated : preferred) ?? workspaces[0]);
  const businessUrl = workspaces.length
    ? "/dashboard?workspace=business"
    : "/onboarding";
  const [compact, collapse] = useState(false);
  const [mobile, setMobile] = useState(false);
  const [problem, setProblem] = useState("");
  const [switching, setSwitching] = useState(false);
  useEffect(() => {
    if (!workspace) router.replace("/onboarding");
  }, [workspace, router]);
  useEffect(() => {
    if (automatic && populated) {
      localStorage.setItem(preferenceKey(account.id), populated.id);
    }
  }, [automatic, populated, selected, account.id]);
  if (!workspace)
    return <main className="center-state">Opening workspace setup…</main>;
  const caseId = path.match(/^\/cases\/([a-f0-9-]{36})$/i)?.[1];
  function navigate(name: string, invoice?: string, entry?: string) {
    setMobile(false);
    const query = new URLSearchParams();
    if (invoice) query.set("invoice", invoice);
    if (entry) query.set("entry", entry);
    if (fictional) {
      query.set("workspace", "sahya");
      query.set("section", name);
      const prefix =
        name === "Cases"
          ? "/cases"
          : name === "Documents"
            ? "/documents"
            : "/dashboard";
      if (prefix === window.location.pathname)
        window.history.pushState(null, "", prefix + "?" + query);
      else router.push(prefix + "?" + query);
    } else if (name === "Cases") router.push("/cases");
    else if (name === "Overview") router.push("/dashboard");
    else {
      const tool = tools.find((t) => t.name === name);
      query.set("view", tool?.view || "finance");
      if (name === "Documents") query.set("section", "Documents");
      router.push((caseId ? "/cases/" + caseId : "/cases") + "?" + query);
    }
  }
  async function choose(id: string) {
    if (id === "sahya") {
      setMobile(false);
      router.push("/dashboard?workspace=sahya");
      return;
    }

    setSwitching(true);
    setProblem("");
    try {
      const target = await api<Workspace>("/" + id);
      localStorage.setItem(preferenceKey(account.id), target.id);
      setSelected(target.id);
      setMobile(false);
      router.replace("/dashboard?workspace=business");
      refresh();
    } catch (error) {
      setProblem(errorMessage(error));
      setSwitching(false);
    }
  }
  const tool = path.startsWith("/cases") && tools.find((t) => t.view === view);
  const current = navigation.find((n) => path.startsWith(n.path));
  return (
    <WorkspaceContext.Provider
      value={{
        workspace,
        userId: account.id,
        displayName: account.name,
        refresh,
      }}
    >
      <AssistantLayer
        key={workspace.id}
        workspace={workspace.id}
        workspaceName={workspace.name}
        fictional={fictional}
        canCreate={!fictional && workspace.role !== "reviewer"}
        caseId={fictional ? undefined : caseId}
        page={
          fictional ? section : tool ? tool.name : current?.name || "Settings"
        }
        navigate={navigate}
      >
        <div
          className={
            "shell" + (compact ? " compact" : "") + (fictional ? " study" : "")
          }
        >
          {mobile && (
            <button
              aria-label="Close menu"
              className="scrim"
              onClick={() => setMobile(false)}
            />
          )}
          <aside className={mobile ? "sidebar shown" : "sidebar"}>
            <div className="brand">
              <Layers />
              Silora
              <button
                className="mobile-only"
                aria-label="Close navigation"
                onClick={() => setMobile(false)}
              >
                <X />
              </button>
            </div>
            <div className="switcher">
              <span className="monogram">{workspace.name[0]}</span>
              <div>
                <b>{workspace.name}</b>
                <small>{fictional ? "Read only" : workspace.role}</small>
              </div>
              <ChevronsUpDown size={16} />
              <select
                aria-label="Switch workspace"
                value={workspace.id}
                onChange={(e) => choose(e.target.value)}
                disabled={switching}
              >
                <option value="sahya">Sahya · Fictional case study</option>
                {workspaces.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.name}
                  </option>
                ))}
              </select>
            </div>
            {!fictional && (
              <Link href="/onboarding" className="add-space">
                <Plus size={14} /> Add workspace
              </Link>
            )}
            <nav>
              <small>Workspace</small>
              {navigation.map(({ name, path: href, icon: Icon }) =>
                fictional ? (
                  <button
                    key={name}
                    aria-current={section === name ? "page" : undefined}
                    onClick={() => navigate(name)}
                  >
                    <Icon />
                    {name}
                  </button>
                ) : (
                  <Link
                    key={href}
                    href={
                      href === "/dashboard"
                        ? "/dashboard?workspace=business"
                        : href
                    }
                    aria-current={
                      !tool && current?.path === href ? "page" : undefined
                    }
                    onClick={() => setMobile(false)}
                  >
                    <Icon />
                    {name}
                  </Link>
                ),
              )}
              {workspace.role !== "member" && (
                <>
                  <small>Financial intelligence</small>
                  {tools
                    .filter((t) => !fictional || t.view !== "finance")
                    .map(({ name, view, icon: Icon }) => (
                      <div key={view}>
                        {name === "Investigations" && (
                          <small>Investigation</small>
                        )}
                        {fictional ? (
                          <button
                            aria-current={section === name ? "page" : undefined}
                            onClick={() => navigate(name)}
                          >
                            <Icon />
                            {name}
                          </button>
                        ) : (
                          <Link
                            key={view}
                            aria-current={
                              tool && tool.view === view ? "page" : undefined
                            }
                            prefetch={false}
                            href={
                              (caseId ? "/cases/" + caseId : "/cases") +
                              "?view=" +
                              view
                            }
                            onClick={() => setMobile(false)}
                          >
                            <Icon />
                            {name}
                          </Link>
                        )}
                      </div>
                    ))}
                </>
              )}
            </nav>
            {fictional ? (
              <Link className="settings-link" href={businessUrl}>
                {workspaces.length
                  ? "Open my workspace"
                  : "Create business workspace"}
              </Link>
            ) : (
              <>
                <Link
                  className="settings-link"
                  href="/dashboard?workspace=sahya"
                  prefetch={false}
                >
                  <Compass size={17} />
                  Fictional case study
                </Link>
                <Link
                  href="/workspace"
                  className="settings-link"
                  aria-current={path === "/workspace" ? "page" : undefined}
                  onClick={() => setMobile(false)}
                >
                  <Settings size={17} />
                  Workspace settings
                </Link>
              </>
            )}
          </aside>
          <div className="content">
            <header className="topbar">
              <button
                className="mobile-only"
                aria-label="Open navigation"
                onClick={() => setMobile(true)}
              >
                <Menu />
              </button>
              <button
                className="collapse-nav"
                aria-label="Toggle sidebar"
                aria-expanded={!compact}
                onClick={() => collapse(!compact)}
              >
                <PanelLeft size={18} />
              </button>
              {fictional ? (
                <>
                  <span className="tag">
                    <LockKeyhole size={14} />
                    Fictional case study · Read only
                  </span>
                  <Link href={businessUrl} className="text-link">
                    {workspaces.length ? "My business" : "Set up business"}
                  </Link>
                </>
              ) : (
                <>
                  <nav aria-label="Breadcrumb">
                    <Link href="/dashboard?workspace=business">
                      {workspace.name}
                    </Link>
                    <ChevronRight size={14} />
                    <Link
                      href={
                        tool
                          ? "/cases?view=" + tool.view
                          : current?.path || "/workspace"
                      }
                    >
                      {tool ? tool.name : current?.name || "Workspace settings"}
                    </Link>
                    {path.startsWith("/cases/") && (
                      <>
                        <ChevronRight size={14} />
                        <span>
                          {path.endsWith("/new") ? "New case" : "Case details"}
                        </span>
                      </>
                    )}
                  </nav>
                </>
              )}
              <details className="profile">
                <summary aria-label="Profile menu">
                  {account.name[0]?.toUpperCase()}
                </summary>
                <div>
                  <p>Signed in as {account.name}</p>
                  <form action={logout}>
                    <button>
                      <LogOut size={15} />
                      Log out
                    </button>
                  </form>
                </div>
              </details>
            </header>
            <main key={workspace.id} className="main">
              {account.unavailable && <p role="alert">Profile unavailable.</p>}
              {problem && <p role="alert">{problem}</p>}
              {switching ? (
                <Feedback reload={refresh} />
              ) : fictional ? (
                <Sahya
                  page={section}
                  open={navigate}
                  invoice={params.get("invoice") || ""}
                  entry={params.get("entry") || ""}
                />
              ) : (
                children
              )}
            </main>
          </div>
        </div>
      </AssistantLayer>
    </WorkspaceContext.Provider>
  );
}
