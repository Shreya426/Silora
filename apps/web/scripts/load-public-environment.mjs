import { readFileSync } from "node:fs";
import { parseEnv } from "node:util";

// Load before Next compiles client modules. Never export arbitrary root settings.
const webSettings = [
  "NEXT_PUBLIC_API_URL",
  "FRONTEND_ORIGIN", // server-only, fixes the OAuth return origin independently of Host
  "NEXT_PUBLIC_SUPABASE_URL",
  "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY",
];

if (process.env.SILORA_E2E !== "1") {
  const rootEnvironment = new URL("../../../.env", import.meta.url);
  try {
    const values = parseEnv(readFileSync(rootEnvironment, "utf8"));
    for (const name of webSettings) {
      if (values[name]) process.env[name] ??= values[name];
    }
  } catch (error) {
    if (error.code !== "ENOENT") throw error;
  }
}
