"use client";
import { useState } from "react";
import { useWorkspace } from "./context";
import { api, errorMessage } from "@/lib/api/client";
import { useResource } from "@/lib/api/use-resource";
import type { Member } from "@/lib/api/contracts";
import { Feedback } from "@/components/ui/shared";

export function Members() {
  const { workspace, userId, canManage, base } = useWorkspace();
  const result = useResource<Member[]>(base + "/members");
  const [problem, setProblem] = useState(""),
    [pending, setPending] = useState(false);
  async function update(
    member: Member,
    change: { role?: string; active?: boolean },
  ) {
    if (
      change.active === false &&
      !confirm(
        "Deactivate this membership? Access to this workspace will stop.",
      )
    )
      return;
    setPending(true);
    setProblem("");
    try {
      await api(base + "/members/" + member.user_id, "PATCH", change);
      result.reload();
    } catch (e) {
      setProblem(errorMessage(e));
    } finally {
      setPending(false);
    }
  }
  if (!result.value) return <Feedback {...result} />;
  return (
    <section className="card">
      <header className="section-head">
        <h2>Members</h2>
        <small>{result.value.length} total</small>
      </header>
      {problem && (
        <p role="alert" className="notice">
          {problem}
        </p>
      )}
      {result.value.map((m) => {
        const allowed =
          canManage &&
          m.user_id !== userId &&
          m.role !== "owner" &&
          (workspace.role === "owner" || m.role !== "admin");
        return (
          <div className="member" key={m.user_id}>
            <div>
              <b>
                {m.display_name || "Member " + m.user_id.slice(0, 8)}
                {m.user_id === userId ? " (you)" : ""}
              </b>
              <small>{m.active ? "Active" : "Inactive"}</small>
            </div>
            {allowed ? (
              <>
                <select
                  disabled={pending}
                  aria-label="Member role"
                  value={m.role}
                  onChange={(e) => update(m, { role: e.target.value })}
                >
                  {(workspace.role === "owner"
                    ? ["admin", "reviewer", "member"]
                    : ["reviewer", "member"]
                  ).map((role) => (
                    <option key={role}>{role}</option>
                  ))}
                </select>
                <button
                  disabled={pending}
                  className="text-link"
                  onClick={() => update(m, { active: !m.active })}
                >
                  {m.active ? "Deactivate" : "Reactivate"}
                </button>
              </>
            ) : (
              <span className="badge">{m.role}</span>
            )}
          </div>
        );
      })}
    </section>
  );
}
