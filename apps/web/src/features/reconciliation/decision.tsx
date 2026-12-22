import { useState } from "react";
import type { Decision, Pair } from "./contracts";
export type Save = (command: Decision) => Promise<void>;
export function DecisionForm({
  pair,
  target,
  save,
  disabled,
  fee,
  resolved,
  previous,
}: {
  pair?: Pair;
  target: string;
  save: Save;
  disabled: boolean;
  fee?: string | null;
  resolved?: boolean;
  previous?: Decision;
}) {
  const [note, setNote] = useState(""),
    [amount, setAmount] = useState(previous?.amount || ""),
    [include, setInclude] = useState(previous?.include_fee || false);
  function send(action: Decision["action"]) {
    void save({
      target,
      action,
      note,
      amount: action === "confirm" ? amount : null,
      include_fee: action === "confirm" && include,
    });
  }
  return (
    <fieldset disabled={disabled} className="stack">
      <legend>{pair ? "Review comparison" : "Review finding"}</legend>
      {pair?.eligible && (
        <>
          <label>
            Allocation amount
            <input
              inputMode="decimal"
              placeholder="0.00"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
            />
          </label>
          {fee && (
            <label>
              <input
                type="checkbox"
                checked={include}
                onChange={(e) => setInclude(e.target.checked)}
              />{" "}
              Apply documented deduction of {fee}
            </label>
          )}
        </>
      )}
      <label>
        Reviewer note
        <textarea
          maxLength={1000}
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
      </label>
      {previous?.action === "confirm" && (
        <small>
          A new decision replaces this allocation. Rejecting or deferring
          removes it.
        </small>
      )}
      <div className="actions">
        {pair ? (
          <>
            {pair.eligible && (
              <button
                className="btn"
                disabled={!amount}
                onClick={() => send("confirm")}
              >
                Confirm allocation
              </button>
            )}
            <button className="btn secondary" onClick={() => send("reject")}>
              Reject
            </button>
            <button className="btn secondary" onClick={() => send("defer")}>
              Defer
            </button>
          </>
        ) : (
          <button
            className="btn secondary"
            disabled={!note.trim()}
            onClick={() => send(resolved ? "reopen" : "resolve")}
          >
            {resolved ? "Reopen" : "Resolve with note"}
          </button>
        )}
      </div>
    </fieldset>
  );
}
