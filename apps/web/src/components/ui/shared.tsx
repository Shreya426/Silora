import type { ReactNode } from "react";
import {
  Layers,
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  FolderOpen,
} from "lucide-react";
import {
  priorities,
  statuses,
  type Status,
  type Priority,
} from "@/lib/api/contracts";
import { cn } from "@/lib/utils";
export function Title({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle: string;
  children?: ReactNode;
}) {
  return (
    <header className="page-title">
      <div>
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>
      {children}
    </header>
  );
}
export function Empty({
  title,
  detail,
  children,
}: {
  title: string;
  detail: string;
  children?: ReactNode;
}) {
  return (
    <div className="empty">
      <FolderOpen size={27} />
      <h3>{title}</h3>
      <p>{detail}</p>
      {children}
    </div>
  );
}
export function LoadingDesk({ name = "Silora" }: { name?: string }) {
  const variant = [
    "Overview",
    "Financial overview",
    "Reconciliation",
    "Transactions",
    "Evidence graph",
  ].includes(name)
    ? "chart"
    : ["Documents", "Cases", "Reports"].includes(name)
      ? "files"
      : "rows";
  return (
    <div className={"loading-desk " + variant} role="status">
      <b>
        <Layers size={20} />
        Loading {name}…
      </b>
      <i />
      <i />
      <i />
      <i />
    </div>
  );
}
export function Feedback({
  name,
  error,
  reload,
}: {
  name?: string;
  error?: string;
  reload: () => void;
}) {
  if (error)
    return (
      <div className="notice" role="alert">
        <AlertCircle size={18} />
        {error}{" "}
        <button className="text-link" onClick={reload}>
          Retry
        </button>
      </div>
    );
  return <LoadingDesk name={name} />;
}
export function Badge({ status }: { status: Status | Priority }) {
  return (
    <span className={cn("badge", status)}>
      {{ ...statuses, ...priorities }[status]}
    </span>
  );
}
export function Pagination({
  result,
  onPage,
}: {
  result: { total: number; page: number; page_size: number };
  onPage: (page: number) => void;
}) {
  const { total, page, page_size: size } = result;
  if (total <= size && page === 1) return null;
  return (
    <footer className="pager">
      <span>
        {total} records · Page {page} of {Math.max(1, Math.ceil(total / size))}
      </span>
      <button
        aria-label="Previous page"
        disabled={page === 1}
        onClick={() => onPage(page - 1)}
      >
        <ArrowLeft size={17} />
      </button>
      <button
        aria-label="Next page"
        disabled={page * size >= total}
        onClick={() => onPage(page + 1)}
      >
        <ArrowRight size={17} />
      </button>
    </footer>
  );
}
