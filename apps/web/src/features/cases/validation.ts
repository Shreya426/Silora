import { z } from "zod";
import { priorities, statuses } from "@/lib/api/contracts";
export const caseSchema = z.object({
  title: z.string().trim().min(1, "Enter a case title").max(180),
  reference: z.string().trim().max(64),
  buyer_name: z.string().trim().max(180),
  buyer_details: z.string().trim().max(1000),
  supplier_name: z.string().trim().max(180),
  description: z.string().trim().max(4000),
  transaction_type: z.string().trim().max(100),
  disputed_amount: z
    .string()
    .regex(
      /^\d{1,16}(\.\d{1,2})?$/,
      "Use a non-negative amount with at most two decimal places",
    )
    .or(z.literal("")),
  currency: z
    .string()
    .trim()
    .toUpperCase()
    .regex(/^[A-Z]{3}$/, "Use a three-letter currency code"),
  invoice_reference: z.string().trim().max(100),
  purchase_order_reference: z.string().trim().max(100),
  transaction_date: z.iso.date().or(z.literal("")),
  priority: z.enum(Object.keys(priorities)),
  status: z.enum(Object.keys(statuses)),
});
export function statusOptions(current?: string) {
  const allowed =
    current === "draft"
      ? ["draft", "open"]
      : current
        ? ["open", "processing", "awaiting_evidence", "review", "resolved"]
        : ["draft", "open", "processing", "awaiting_evidence", "review"];
  return Object.entries(statuses).filter(([key]) => allowed.includes(key));
}
