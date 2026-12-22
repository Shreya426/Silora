"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { Title } from "@/components/ui/shared";
import { useWorkspace } from "@/features/workspace/context";
import { type CaseRecord, priorities } from "@/lib/api/contracts";
import { api, errorMessage } from "@/lib/api/client";
import { caseSchema, statusOptions } from "./validation";
export function CaseForm({
  record,
  invoiceDraft,
  cancel,
  saved,
}: {
  record?: CaseRecord;
  invoiceDraft?: string;
  cancel?: () => void;
  saved?: () => void;
}) {
  const { base, workspace, canCreate, canManage } = useWorkspace();
  const router = useRouter();
  const {
    register,
    handleSubmit,
    formState: { isSubmitting },
  } = useForm<z.input<typeof caseSchema>>();
  const [problem, setProblem] = useState("");
  const save = handleSubmit(async (input) => {
    setProblem("");
    const parsed = caseSchema.safeParse(input);
    if (!parsed.success) {
      setProblem(parsed.error.issues[0].message);
      return;
    }
    const fields = Object.fromEntries(
      Object.entries(parsed.data).map(([key, value]) => [key, value || null]),
    );
    if (!fields.reference) {
      if (record) fields.reference = record.reference;
      else delete fields.reference;
    }
    try {
      const result = await api<CaseRecord>(
        base + "/cases" + (record ? "/" + record.id : ""),
        record ? "PATCH" : "POST",
        fields,
      );
      if (saved) saved();
      else router.replace("/cases/" + result.id);
    } catch (error) {
      setProblem(errorMessage(error));
    }
  });
  if (!canCreate || (record && !canManage))
    return <p role="alert">Your role cannot change this case.</p>;
  return (
    <>
      <Title
        title={record ? "Edit case" : "New case"}
        subtitle="Start with what you know. You can attach original evidence after saving."
      />
      <form className="card pad form-grid" onSubmit={save}>
        <h2 className="full">Case information</h2>
        <label>
          Case title
          <input
            {...register("title")}
            required
            maxLength={180}
            defaultValue={
              record?.title ??
              (invoiceDraft
                ? ("Review invoice " + invoiceDraft).slice(0, 180)
                : "")
            }
            placeholder="e.g. Outstanding invoice for April"
          />
        </label>
        <label>
          Case reference
          <input
            {...register("reference")}
            maxLength={64}
            defaultValue={record?.reference}
            placeholder="Generated if left blank"
          />
        </label>
        <label>
          Status
          <select
            {...register("status")}
            defaultValue={record?.status || "open"}
          >
            {statusOptions(record?.status).map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Priority
          <select
            {...register("priority")}
            defaultValue={record?.priority || "medium"}
          >
            {Object.entries(priorities).map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label className="full">
          Description
          <textarea
            {...register("description")}
            rows={3}
            maxLength={4000}
            defaultValue={record?.description || ""}
          />
        </label>
        <h2 className="full">Parties and transaction</h2>
        <label>
          Buyer name
          <input
            {...register("buyer_name")}
            defaultValue={record?.buyer_name || ""}
          />
        </label>
        <label>
          Supplier name
          <input
            {...register("supplier_name")}
            defaultValue={record ? record.supplier_name || "" : workspace.name}
          />
        </label>
        <label className="full">
          Buyer business details
          <textarea
            {...register("buyer_details")}
            rows={2}
            defaultValue={record?.buyer_details || ""}
          />
        </label>
        <label>
          Disputed amount
          <input
            inputMode="decimal"
            {...register("disputed_amount")}
            defaultValue={record?.disputed_amount || ""}
            placeholder="0.00"
          />
        </label>
        <label>
          Currency
          <input
            {...register("currency")}
            maxLength={3}
            required
            defaultValue={record?.currency || "INR"}
          />
        </label>
        <label>
          Transaction type
          <input
            {...register("transaction_type")}
            defaultValue={record?.transaction_type || ""}
            placeholder="e.g. Supply of goods"
          />
        </label>
        <label>
          Transaction date
          <input
            type="date"
            {...register("transaction_date")}
            defaultValue={record?.transaction_date || ""}
          />
        </label>
        <label>
          Invoice reference
          <input
            {...register("invoice_reference")}
            defaultValue={record?.invoice_reference || invoiceDraft || ""}
          />
        </label>
        <label>
          Purchase order reference
          <input
            {...register("purchase_order_reference")}
            defaultValue={record?.purchase_order_reference || ""}
          />
        </label>
        {problem && (
          <p role="alert" className="full notice">
            {problem}
          </p>
        )}
        <div className="form-actions full">
          {cancel ? (
            <button type="button" className="text-link" onClick={cancel}>
              Cancel
            </button>
          ) : (
            <Link href="/cases" className="text-link">
              Cancel
            </Link>
          )}
          <button className="btn" disabled={isSubmitting}>
            {isSubmitting ? "Saving…" : record ? "Save changes" : "Create case"}
          </button>
        </div>
      </form>
    </>
  );
}
