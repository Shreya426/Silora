"use client";
import { createContext, useContext } from "react";
import type { Workspace } from "@/lib/api/contracts";
export const WorkspaceContext = createContext<{
  workspace: Workspace;
  userId: string;
  displayName?: string;
  refresh: () => void;
} | null>(null);
export function useWorkspace() {
  const context = useContext(WorkspaceContext);
  if (!context) throw Error("Missing workspace context");
  const { workspace } = context;
  return {
    ...context,
    base: "/" + workspace.id,
    canManage: ["admin", "owner"].includes(workspace.role),
    canCreate: workspace.role !== "reviewer",
  };
}
export function preferenceKey(userId: string) {
  return "silora:workspace:" + userId;
}
