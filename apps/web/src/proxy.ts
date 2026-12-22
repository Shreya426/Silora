import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import { authConfig } from "./lib/supabase/config";

export async function proxy(request: NextRequest) {
  const config = authConfig();
  const response = NextResponse.next({ request });
  response.headers.set("Cache-Control", "private, no-store");
  if (!config) return response;
  const client = createServerClient(config.url, config.key, {
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll(values, headers) {
        for (const { name, value, options } of values) {
          request.cookies.set(name, value);
          response.cookies.set(name, value, options);
        }
        for (const [name, value] of Object.entries(headers))
          response.headers.set(name, value);
      },
    },
  });
  await client.auth.getUser();
  const next = NextResponse.next({ request });
  for (const cookie of response.cookies.getAll()) next.cookies.set(cookie);
  for (const name of ["cache-control", "expires", "pragma"]) {
    const value = response.headers.get(name);
    if (value) next.headers.set(name, value);
  }
  return next;
}
export const config = {
  matcher: [
    "/dashboard/:path*",
    "/cases/:path*",
    "/workspace/:path*",
    "/documents/:path*",
    "/onboarding",
    "/login",
    "/register",
  ],
};
