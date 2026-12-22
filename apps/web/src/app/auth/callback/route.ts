import { NextRequest, NextResponse } from "next/server";
import { serverClient } from "@/lib/supabase/server";
import { applicationOrigin } from "@/lib/supabase/oauth";

export async function GET(request: NextRequest) {
  const params = request.nextUrl.searchParams;
  const code = params.get("code");
  function finish(path: string) {
    const response = NextResponse.redirect(
      new URL(path, applicationOrigin()),
      303,
    );
    response.headers.set("Cache-Control", "private, no-store");
    response.headers.set("Referrer-Policy", "no-referrer");
    return response;
  }
  if (params.has("error") || !code || code.length > 2048)
    return finish("/login?message=oauth");
  try {
    const client = await serverClient(true);
    if (!client) return finish("/login?message=config");
    const { error } = await client.auth.exchangeCodeForSession(code);
    if (!error && (await client.auth.getUser()).data.user)
      return finish("/dashboard");
  } catch {
    /* Never reflect provider errors or the callback code. */
  }
  return finish("/login?message=oauth");
}
