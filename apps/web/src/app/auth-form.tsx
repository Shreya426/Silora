import { Suspense } from "react";
import Link from "next/link";
import { ArrowRight, Layers } from "lucide-react";
import { Password, Submit } from "./credentials";
import { Trail } from "./trail";
import "./entry.css";
import { authenticate, continueWithGoogle } from "./actions";
import { authConfig } from "@/lib/supabase/config";
import { googleAvailable } from "@/lib/supabase/oauth";
export type Params = { searchParams: Promise<{ message?: string }> };
export async function AuthForm({
  register,
  message,
}: {
  register: boolean;
  message?: string;
}) {
  const ready = !!authConfig();
  const title = register ? "Create account" : "Log in";
  const messages: Record<string, string> = {
    oauth:
      "Google sign-in was cancelled or the link expired. Please try again.",
    config:
      "Sign-in is unavailable. Check the Supabase provider configuration.",
    invalid: "Unable to continue. Check your details and try again.",
    expired: "Your session expired. Please log in again.",
    confirm: "Check your email to confirm your account, then log in.",
  };
  return (
    <main className="entry">
      <section className="introduction">
        <Link href="/" className="brand">
          <Layers />
          Silora
        </Link>
        <div>
          <div className="eyebrow">Transaction intelligence</div>
          <h2>
            Follow the money.
            <br />
            <em>Find the evidence.</em>
          </h2>
          <p>
            Reconcile invoices with payments, trace business relationships and
            investigate disputes. Built for Indian MSMEs.
          </p>
        </div>
        <Trail />
      </section>
      <div className="credentials">
        <section className="auth-card">
          <h1>{register ? "Create your account" : "Welcome back"}</h1>
          <p className="muted">
            {register
              ? "Start with your account. You’ll set up your business next."
              : "Log in to your Silora workspace."}
          </p>
          {!ready ? (
            <p role="status">
              Configure the Supabase URL and publishable key to enable
              authentication.
            </p>
          ) : message && Object.hasOwn(messages, message) ? (
            <p
              className="notice"
              role={message === "confirm" ? "status" : "alert"}
            >
              {messages[message]}
            </p>
          ) : null}
          <Suspense
            fallback={
              <button disabled className="btn secondary wide" aria-busy="true">
                Checking sign-in options…
              </button>
            }
          >
            <GoogleSignIn />
          </Suspense>
          <div className="divider">or use email</div>
          <form
            action={authenticate.bind(null, register ? "register" : "login")}
            className="stack"
          >
            <label>
              Email
              <input
                name="email"
                type="email"
                required
                maxLength={254}
                autoComplete="email"
              />
            </label>
            <Password register={register} />
            {register && <small>Use at least 12 characters.</small>}
            <Submit disabled={!ready}>
              {title}
              <ArrowRight size={16} />
            </Submit>
          </form>
          <p>
            {register ? "Already have an account? " : "New to Silora? "}
            <Link
              className="text-link"
              href={register ? "/login" : "/register"}
            >
              {register ? "Log in" : "Create account"}
            </Link>
          </p>
        </section>
      </div>
    </main>
  );
}

async function GoogleSignIn() {
  const google = await googleAvailable();
  return (
    <>
      {" "}
      <form action={continueWithGoogle}>
        <Submit disabled={!google} secondary>
          <svg aria-hidden="true" viewBox="0 0 18 18">
            <path
              fill="#4285f4"
              d="M17.6 9.2c0-.6 0-1.2-.2-1.8H9v3.4h4.8a4 4 0 0 1-1.8 2.7v2.3h3a9 9 0 0 0 2.6-6.6"
            />
            <path
              fill="#34a853"
              d="M9 18c2.4 0 4.5-.8 6-2.2l-3-2.3c-.8.6-1.8.9-3 .9a5.4 5.4 0 0 1-5.1-3.7H1v2.4A9 9 0 0 0 9 18"
            />
            <path
              fill="#fbbc05"
              d="M3.9 10.7a5.4 5.4 0 0 1 0-3.4V5H1a9 9 0 0 0 0 8.1z"
            />
            <path
              fill="#ea4335"
              d="M9 3.6c1.3 0 2.5.5 3.4 1.3L15 2.4A9 9 0 0 0 1 5l2.9 2.3A5.4 5.4 0 0 1 9 3.6"
            />
          </svg>{" "}
          Continue with Google
        </Submit>
      </form>
      {!google && (
        <small>
          {process.env.NODE_ENV === "development"
            ? "Google sign-in unavailable. Enable Google in Supabase Auth and save its client ID and secret."
            : "Google sign-in is currently unavailable."}
        </small>
      )}
    </>
  );
}
