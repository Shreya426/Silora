"use server";
import { applicationOrigin, googleAvailable } from "@/lib/supabase/oauth";
import { authConfig } from "@/lib/supabase/config";
import { redirect } from "next/navigation";
import { z } from "zod";
import { serverClient } from "@/lib/supabase/server";

export async function authenticate(mode: "login" | "register", form: FormData) {
  if (mode !== "login" && mode !== "register") redirect("/login");
  const client = await serverClient(true);
  if (!client) redirect("/login?message=config");
  const input = z
    .object({
      email: z.email().max(254),
      password: z
        .string()
        .min(mode === "register" ? 12 : 1)
        .max(128),
    })
    .safeParse({ email: form.get("email"), password: form.get("password") });
  if (!input.success) redirect("/" + mode + "?message=invalid");
  const { data, error } =
    mode === "register"
      ? await client.auth.signUp(input.data)
      : await client.auth.signInWithPassword(input.data);
  if (error) redirect("/" + mode + "?message=invalid");
  if (!data.session) redirect("/login?message=confirm");
  redirect("/dashboard");
}

export async function logout() {
  const client = await serverClient(true);
  if (client) {
    const { error } = await client.auth.signOut({ scope: "local" });
    if (error) redirect("/dashboard?message=logout");
  }
  redirect("/login");
}

export async function continueWithGoogle() {
  const client = await serverClient(true);
  if (!client || !(await googleAvailable())) redirect("/login?message=config");
  const { data, error } = await client.auth.signInWithOAuth({
    provider: "google",
    options: {
      redirectTo: applicationOrigin() + "/auth/callback",
      skipBrowserRedirect: true,
    },
  });
  if (error || !data.url || new URL(data.url).origin !== authConfig()?.url)
    redirect("/login?message=oauth");
  redirect(data.url);
}
