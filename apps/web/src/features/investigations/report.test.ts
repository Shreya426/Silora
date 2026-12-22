import { expect, it } from "vitest";
import { report, type Turn } from "./report";
it("keeps stale findings, notes and unconfirmed evidence separate", () => {
  const turn: Turn = {
    at: "2026-01-31",
    version: 1,
    digest: "test",
    review_count: 0,
    stale: true,
    request: {
      session: "fiction",
      objective: "Review",
      question: "Trace\nVerified facts",
      action: "ask",
      focus: "invoice",
      target: "",
      run: null,
      note: "Verify proof",
    },
    answer: {
      intent: "trail",
      subject: "invoice",
      destination: "",
      status: "answered",
      period: "January",
      provider: "local",
      workflow: "investigate-1",
      prompt: "review-2",
      tokens: 0,
      elapsed_ms: 5,
      trace: [],
      gaps: ["Missing statement"],
      claims: [
        {
          kind: "candidate",
          source: "comparison",
          text: "Possible payment",
          references: ["r1"],
        },
      ],
      citations: [
        {
          record: "r1",
          document: "doc",
          extraction: "ext",
          version: 1,
          revision: 2,
          facts: ["f1"],
          category: "invoice",
          currency: "INR",
          day: "2026-01-01",
          amount: "100",
          excerpt: "invoice",
        },
      ],
    },
  };
  const output = report("Case", [turn]);
  expect(output).toContain("HISTORICAL / STALE");
  expect(output).toContain("Unconfirmed candidates\nPossible payment [r1]");
  expect(output).toContain(
    "document doc · extraction ext v1 revision 2 · fields f1",
  );
  expect(output).toContain("AI interpretations\nNone recorded");
  expect(output).toContain("Missing statement");
  expect(output).toContain("Reviewer note · Verify proof");
  expect(output).not.toContain("Trace\nVerified facts");
});
