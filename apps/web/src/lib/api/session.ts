"use client";

import { browserClient } from "@/lib/supabase/browser";
import { SafeRequestError } from "./errors";

export function expireSession() {
  window.location.replace("/login?message=expired");
}

export async function bearer() {
  const client = browserClient();
  const token = (await client?.auth.getSession())?.data.session?.access_token;
  if (!token) {
    expireSession();
    throw new SafeRequestError("Log in again.");
  }
  return "Bearer " + token;
}
