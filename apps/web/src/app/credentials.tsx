"use client";
import { useState, type ReactNode } from "react";
import { useFormStatus } from "react-dom";
import { Eye, EyeOff, LoaderCircle } from "lucide-react";
export function Password({ register }: { register: boolean }) {
  const [visible, set] = useState(false);
  return (
    <div>
      <label htmlFor="password">Password</label>
      <div className="password-box">
        <input
          id="password"
          name="password"
          type={visible ? "text" : "password"}
          required
          minLength={register ? 12 : 1}
          maxLength={128}
          autoComplete={register ? "new-password" : "current-password"}
        />
        <button
          type="button"
          aria-label={visible ? "Hide characters" : "Show characters"}
          onClick={() => set(!visible)}
        >
          {visible ? <EyeOff size={18} /> : <Eye size={18} />}
        </button>
      </div>
    </div>
  );
}
export function Submit({
  disabled,
  secondary,
  children,
}: {
  disabled: boolean;
  secondary?: boolean;
  children: ReactNode;
}) {
  const { pending } = useFormStatus();
  return (
    <button
      className={"btn wide" + (secondary ? " secondary" : "")}
      disabled={pending || disabled}
      aria-busy={pending}
    >
      {pending ? (
        <>
          <LoaderCircle className="animate-spin" />
          Please wait…
        </>
      ) : (
        children
      )}
    </button>
  );
}
