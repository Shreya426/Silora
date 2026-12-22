import { z } from "zod";
import { request } from "@/lib/api/client";
import type { Selection } from "./context";
const event = z.object({
  kind: z.enum(["stage", "text", "result", "error"]),
  text: z.string(),
  invoice: z.string().optional(),
  outstanding: z
    .array(
      z.object({
        invoice: z.string(),
        balance: z.string(),
        evidence: z.string(),
      }),
    )
    .max(50)
    .optional(),
  amounts: z.record(z.string(), z.string()).optional(),
  references: z
    .array(
      z.object({
        id: z.string(),
        label: z.string(),
        document: z.string().optional(),
      }),
    )
    .optional(),
  destination: z
    .enum([
      "Transactions",
      "Reconciliation",
      "Cases",
      "Investigations",
      "Reports",
      "Documents",
      "Evidence graph",
      "Counterparties",
    ])
    .optional(),
  proposal: z
    .object({
      id: z.uuid(),
      before: z.string().optional(),
      after: z.string().optional(),
      invoice: z.string(),
      payment: z.string(),
      amount: z.string(),
      basis: z.string(),
      version: z.number(),
    })
    .nullish(),
});
export type Answer = z.infer<typeof event>;
export async function ask(
  path: string,
  question: string,
  scope: Selection,
  signal: AbortSignal,
  receive: (message: Answer) => void,
) {
  const { invoice, entry, run, node, session } = scope;
  const response = path
    ? await request(
        path,
        "POST",
        { question, invoice, entry, run, node, session },
        signal,
      )
    : await fetch("/explore/assistant", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ question, invoice, entry }),
        signal: AbortSignal.any([signal, AbortSignal.timeout(30000)]),
        redirect: "error",
        credentials: "same-origin",
      });
  if (
    !response.ok ||
    !response.body ||
    !response.headers.get("content-type")?.includes("application/x-ndjson")
  )
    throw Error();
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let pending = "",
    bytes = 0,
    done = false;
  try {
    while (!done) {
      const part = await reader.read();
      if (part.done) break;
      pending += part.value;
      bytes += part.value.length;
      if (bytes > 1000000) throw Error();
      const lines = pending.split("\n");
      pending = lines.pop() || "";
      for (const line of lines) {
        const message = event.parse(JSON.parse(line));
        if (message.kind === "error") throw Error();
        receive(message);
        if (message.kind === "result") {
          done = true;
          break;
        }
      }
    }
    if (!done) throw Error();
  } finally {
    await reader.cancel().catch(() => {});
  }
}
