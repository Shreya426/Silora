import type { Proof } from "../intelligence/types";
export type Session = {
  session: string;
  objective: string;
  at: string;
  status: string;
};
export type Turn = {
  at: string;
  stale: boolean;
  version: number;
  digest: string;
  review_count: number;
  request: {
    session: string;
    objective: string;
    question: string;
    note: string;
    focus: string;
    target: string;
    run: string | null;
    action: string;
  };
  answer: {
    subject: string;
    destination: string;
    intent: string;
    status: string;
    period: string;
    claims: {
      kind: string;
      source: string;
      text: string;
      references: string[];
    }[];
    citations: (Proof & { excerpt: string })[];
    gaps: string[];
    trace: string[];
    provider: string;
    workflow: string;
    prompt: string;
    tokens: number;
    elapsed_ms: number;
  };
};
const headings = {
  fact: "Verified ledger and documented facts",
  finding: "Analytical findings",
  candidate: "Unconfirmed candidates",
  contradiction: "Contradictions",
  decision: "Reviewer decisions",
  interpretation: "AI interpretations",
};
export function report(scope: string, turns: Turn[]) {
  const lines = [
    "SILORA  /  INVESTIGATION RECORD",
    "For review only. This is not an independent financial opinion.",
    scope,
    "Objective · " + turns[0].request.objective,
    "Session · " + turns[0].request.session,
  ];
  for (const [index, t] of turns.entries()) {
    const a = t.answer;
    lines.push(
      "",
      "TURN " +
        (index + 1) +
        " · " +
        t.at +
        " · " +
        (t.stale ? "HISTORICAL / STALE" : "current at export"),
      "Question · " + t.request.question,
      "Scope · " +
        [
          a.intent,
          t.answer.subject || t.request.focus,
          t.answer.destination || t.request.target,
          t.request.run,
          a.period,
        ]
          .filter(Boolean)
          .join(" · "),
      "Status · " +
        a.status +
        " · reconciliation v" +
        t.version +
        " · digest " +
        t.digest,
      "Workflow · " +
        a.workflow +
        " · " +
        a.prompt +
        " · " +
        a.provider +
        " · " +
        a.tokens +
        " tokens",
    );
    for (const [k, title] of Object.entries(headings)) {
      const rows = a.claims
        .filter((c) => c.kind === k)
        .map(
          (c) => c.text + " [" + c.references.join(", ") + "] · " + c.source,
        );
      lines.push(title, ...(rows.length ? rows : ["None recorded"]));
    }
    lines.push(
      "Reviewer note · " + (t.request.note || "None"),
      "Unresolved questions",
      ...(a.gaps.length ? a.gaps : ["None recorded"]),
      "Evidence reviewed and source references",
      ...a.citations.map(
        (c) =>
          c.record +
          " · " +
          c.excerpt +
          " · document " +
          c.document +
          " · extraction " +
          c.extraction +
          " v" +
          c.version +
          " revision " +
          c.revision +
          " · fields " +
          c.facts.join(", "),
      ),
    );
  }
  return lines
    .map((line) => line.replace(/[\r\n\u202a-\u202e\u2066-\u2069]/g, " "))
    .join("\n");
}
export function download(text: string) {
  const url = URL.createObjectURL(
    new Blob([text], { type: "text/plain;charset=utf-8" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = "silora-investigation.txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
