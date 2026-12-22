import { cookies } from "next/headers";
import { createServerClient } from "@supabase/ssr";
import { authConfig } from "./config";

export async function serverClient(writable = false) {
  const config = authConfig();
  if (!config) return null;
  const jar = await cookies();
  return createServerClient(config.url, config.key, {
    cookies: {
      getAll: () => jar.getAll(),
      setAll(values) {
        // Server components are read-only. Proxy handles refresh before rendering.
        if (writable)
          for (const { name, value, options } of values)
            jar.set(name, value, options);
      },
    },
  });
}
