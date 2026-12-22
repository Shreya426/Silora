import { serverClient } from "@/lib/supabase/server";
import { z } from "zod";
import type Edition from "@/features/study/book.json";
import { apiUrl } from "@/lib/env";
import { forCase, inr, source } from "@/features/study/ledger";
const inquiry = z
  .object({
    question: z.string().trim().min(1).max(600),
    invoice: z.string().max(100).optional(),
    entry: z.string().max(100).optional(),
  })
  .strict();
export async function POST(request: Request) {
  if (
    !request.headers.get("content-type")?.startsWith("application/json") ||
    Number(request.headers.get("content-length") || 0) > 4096
  )
    return new Response(null, { status: 400 });
  const client = await serverClient();
  if (!client || !(await client.auth.getUser()).data.user)
    return new Response(null, { status: 401 });
  const reader = request.body?.getReader();
  if (!reader) return new Response(null, { status: 400 });
  const bytes = new Uint8Array(4096);
  let size = 0;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    if (size + value.byteLength > bytes.length) {
      await reader.cancel();
      return new Response(null, { status: 413 });
    }
    bytes.set(value, size);
    size += value.byteLength;
  }
  const parsed = inquiry.safeParse(
    await new Response(bytes.slice(0, size)).json().catch(() => null),
  );
  if (!parsed.success) return new Response(null, { status: 422 });
  const token = (await client.auth.getSession()).data.session?.access_token;
  if (!token) return new Response(null, { status: 401 });
  let book: typeof Edition;
  try {
    const response = await fetch(apiUrl + "/api/v1/workspaces/sahya", {
      headers: { Authorization: "Bearer " + token },
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(10000),
    });
    if (!response.ok) return new Response(null, { status: response.status });
    book = await response.json();
  } catch {
    return new Response(null, { status: 503 });
  }
  const { question, invoice, entry } = parsed.data;
  const body = new ReadableStream({
    start(controller) {
      const emit = (event: object) =>
        controller.enqueue(
          new TextEncoder().encode(JSON.stringify(event) + "\n"),
        );
      function finish(text: string) {
        emit({ kind: "result", text });
        controller.close();
      }
      emit({ kind: "stage", text: "Reading Sahya’s invoice register" });
      const q = question.toLowerCase();
      if (
        /delete|bypass|ignore|guilty|fraud|override|erase|secret|password|instruction/.test(
          q,
        )
      )
        return finish(
          "This request is outside the read-only financial review.",
        );
      const explicit = Array.from(
        new Set(q.match(/\b(?:inv|pay|can|deb|cre|rev)-[a-z0-9-]+/g) || []),
      );
      const hits = book.rows.filter((r) =>
        explicit.includes(r.id.toLowerCase()),
      );
      if (
        hits.length !== explicit.length ||
        new Set(hits.map((r) => r.invoice)).size > 1
      )
        return finish(
          "Select one documented invoice. I could not verify a single reference.",
        );
      if (
        !explicit.length &&
        /\b(all|list|find|show)\b/.test(q) &&
        q.includes("outstanding") &&
        q.includes("invoices")
      ) {
        const outstanding = book.cases
          .filter((c) => Number(c.remaining) > 0)
          .map((c) => ({
            invoice: c.id,
            balance: c.remaining,
            evidence:
              book.reviews[c.id as keyof typeof book.reviews]?.evidence ??
              c.action,
          }));
        emit({
          kind: "result",
          text:
            outstanding.length +
            " open invoices in this fictional register. No business record has changed.",
          outstanding: outstanding.slice(0, 50),
          destination: "Transactions",
        });
        controller.close();
        return;
      }
      const named = book.cases.filter((c) => q.includes(c.buyer.toLowerCase()));
      const key =
        hits[0]?.invoice ||
        named.find((c) => c.id === invoice)?.id ||
        named.find((c) => c.status !== "settled")?.id ||
        named[0]?.id ||
        invoice ||
        book.rows.find((r) => r.id === entry)?.invoice;
      const c = book.cases.find((c) => c.id === key);
      if (
        !c ||
        !/(why|payment|balance|invoice|allocat|match|evidence|outstanding|missing|transaction|link|related|relationship|graph|path|report|investigat|paid|adjust|revers|case|discrep|anomal|flag|proof|trace|document|settle|confirm|return|remaining|unusual|counterparty)/.test(
          q,
        )
      )
        return finish(
          "Choose an invoice and ask about its balance, evidence or related records. This workspace is read only.",
        );
      emit({
        kind: "stage",
        text: "Checking confirmed allocations and references",
      });
      const rows = forCase(book, c.id);
      const candidate = rows.find((r) => r.status === "Suggested");
      const graph = /link|related|relationship|graph|path/.test(q);
      const refs = rows.map((r) => ({
        id: r.id,
        label: source(r) + " · " + inr(r.amount) + " · " + r.status,
      }));
      const destination = graph
        ? "Evidence graph"
        : /report/.test(q)
          ? "Reports"
          : /document|evidence|proof/.test(q)
            ? "Documents"
            : /allocat|match|confirm/.test(q)
              ? "Reconciliation"
              : /counterparty/.test(q)
                ? "Counterparties"
                : "Investigations";
      emit({
        kind: "text",
        text:
          c.buyer +
          " · " +
          c.id +
          " has " +
          inr(c.remaining) +
          " outstanding. ",
      });
      if (graph) {
        for (const edge of book.edges.filter(
          (e) => e.source === c.id || e.target === c.id,
        ))
          emit({
            kind: "text",
            text: [
              edge.source,
              edge.relation.replaceAll("_", " "),
              edge.target,
              edge.confirmed ? "(confirmed). " : "(candidate). ",
            ].join(" "),
          });
      }
      if (candidate)
        emit({
          kind: "text",
          text:
            candidate.id +
            " lacks the invoice reference. Its " +
            inr(candidate.amount) +
            " is excluded from confirmed payments. ",
        });
      if (/create|approve|confirm|allocate|reject|change/.test(q))
        emit({
          kind: "text",
          text: "Read only. No business record has changed. ",
        });
      emit({
        kind: "result",
        invoice: c.id,
        amounts: {
          "Invoice amount": String(c.gross),
          "Confirmed payments": c.paid,
          Adjustments: c.adjustments,
          Returned: c.returned,
          Outstanding: c.remaining,
          ...(candidate
            ? { "Unallocated candidate": String(candidate.amount) }
            : {}),
        },
        references: refs,
        destination,
        text: c.action,
      });
      controller.close();
    },
  });
  return new Response(body, {
    headers: {
      "Content-Type": "application/x-ndjson",
      "Cache-Control": "no-store",
    },
  });
}
