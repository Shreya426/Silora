import { authConfig } from "./config";
export function applicationOrigin() {
  const configured =
    process.env.FRONTEND_ORIGIN?.split(",")[0].trim() ||
    "http://localhost:3000";
  const origin = new URL(configured);
  if (
    origin.protocol !== "https:" &&
    !(
      origin.protocol === "http:" &&
      ["localhost", "127.0.0.1"].includes(origin.hostname)
    )
  )
    throw new Error("Invalid site origin");
  return origin.origin;
}
export async function googleAvailable() {
  const config = authConfig();
  if (!config) return false;
  try {
    const response = await fetch(config.url + "/auth/v1/settings", {
      headers: { apikey: config.key },
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    return response.ok && (await response.json()).external?.google === true;
  } catch {
    return false;
  }
}
