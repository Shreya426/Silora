"use client";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { useState } from "react";
import { api, errorMessage } from "@/lib/api/client";
import type { Workspace } from "@/lib/api/contracts";
import { preferenceKey } from "./context";
const fields = [
  ["business_type", "Business type", "Private limited, partnership…"],
  ["industry", "Industry", "e.g. Manufacturing"],
  ["country", "Country", "India"],
  ["state", "State", "State or territory"],
  ["city", "City", "City"],
  ["gstin", "GSTIN", "15-character tax number"],
  ["contact_email", "Business email", "Accounts team"],
  ["contact_phone", "Phone", "Business contact"],
] as const;
const schema = z.object({
  name: z.string().trim().min(1, "Enter a business name").max(160),
  business_type: z.string().max(100),
  industry: z.string().max(100),
  country: z.string().trim().min(1).max(80),
  state: z.string().max(80),
  city: z.string().max(80),
  gstin: z
    .string()
    .trim()
    .toUpperCase()
    .regex(
      /^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z]$/,
      "Enter a valid GSTIN",
    )
    .or(z.literal("")),
  contact_email: z.email().max(254).or(z.literal("")),
  contact_phone: z
    .string()
    .regex(/^[+0-9() -]{7,24}$/, "Check the phone number")
    .or(z.literal("")),
});
export function BusinessForm({
  workspace,
  userId,
  refresh,
}: {
  workspace?: Workspace;
  userId: string;
  refresh?: () => void;
}) {
  const {
    register,
    handleSubmit,
    formState: { isSubmitting },
  } = useForm<z.input<typeof schema>>();
  const [error, setError] = useState("");
  const save = handleSubmit(async (input) => {
    setError("");
    const parsed = schema.safeParse(input);
    if (!parsed.success) {
      setError(parsed.error.issues[0].message);
      return;
    }
    const details = Object.fromEntries(
      Object.entries(parsed.data).map(([key, value]) => [
        key,
        value.trim() || null,
      ]),
    );
    try {
      const result = await api<Workspace>(
        workspace ? "/" + workspace.id : "",
        workspace ? "PATCH" : "POST",
        details,
      );
      localStorage.setItem(preferenceKey(userId), result.id);
      if (workspace) refresh?.();
      else window.location.replace("/dashboard?workspace=business");
    } catch (e) {
      setError(errorMessage(e));
    }
  });
  return (
    <form className="form-grid" onSubmit={save}>
      <label className="full">
        Business name
        <input
          {...register("name")}
          required
          maxLength={160}
          defaultValue={workspace?.name}
          placeholder="Your registered or trading name"
        />
      </label>
      {fields.map(([key, label, hint]) => (
        <label key={key}>
          {label}
          <input
            {...register(key)}
            placeholder={hint}
            required={key === "country"}
            type={key === "contact_email" ? "email" : "text"}
            defaultValue={
              workspace?.[key] ?? (key === "country" ? "India" : "")
            }
          />
        </label>
      ))}
      {error && (
        <p role="alert" className="full notice">
          {error}
        </p>
      )}
      <div className="form-actions full">
        <small>Only business name and country are required.</small>
        <button disabled={isSubmitting} className="btn">
          {isSubmitting
            ? "Saving…"
            : workspace
              ? "Save details"
              : "Create workspace"}
        </button>
      </div>
    </form>
  );
}
