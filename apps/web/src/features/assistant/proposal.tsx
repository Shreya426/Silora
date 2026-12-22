import { useState } from "react";
import { api } from "@/lib/api/client";
import { inr } from "../study/ledger";
import type { Answer } from "./stream";
export function Approval({
  path,
  proposal: p,
}: {
  path: string;
  proposal: NonNullable<Answer["proposal"]>;
}) {
  const [state, set] = useState("Proposed");
  async function decide(decision: "approve" | "cancel") {
    set(decision === "approve" ? "Approved · Executing" : "Cancelling");
    try {
      const result = await api<{ version: number }>(
        path + "/decision",
        "POST",
        { proposal: p.id, decision },
      );
      if (decision === "cancel") {
        set("Cancelled");
        return;
      }
      if (!(result.version > p.version)) throw Error();
      set("Completed · Version " + result.version + " · Request " + p.id);
      window.dispatchEvent(new Event("silora-ledger-changed"));
    } catch {
      set("Could not verify the decision. Refresh history before retrying.");
    }
  }
  return (
    <section className="ai-proposal">
      <b>Proposed allocation · {inr(p.amount)}</b>
      <p>
        {p.payment} → {p.invoice}
      </p>
      <p>{p.basis}</p>
      {p.before && p.after && (
        <div className="comparison">
          <small>Invoice balance if approved</small>
          <strong>
            {inr(p.before)} → {inr(p.after)}
          </strong>
        </div>
      )}
      <small>Version {p.version} · Expires in five minutes</small>
      <small>
        Approval changes the confirmed allocation. Cancellation leaves the
        ledger unchanged.
      </small>
      <p role="status">{state}</p>
      {state === "Proposed" && (
        <button
          className="btn secondary"
          onClick={() => set("Awaiting approval")}
        >
          Review allocation
        </button>
      )}
      {state === "Awaiting approval" && (
        <button className="btn" onClick={() => decide("approve")}>
          Confirm allocation of {inr(p.amount)}
        </button>
      )}
      {["Proposed", "Awaiting approval"].includes(state) && (
        <button className="text-link" onClick={() => decide("cancel")}>
          Cancel proposal
        </button>
      )}
    </section>
  );
}
