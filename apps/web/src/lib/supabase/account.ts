import { redirect } from "next/navigation";
import { serverClient } from "./server";
export async function requireAccount() {
  const client = await serverClient();
  if (!client) redirect("/login");
  const {
    data: { user },
    error,
  } = await client.auth.getUser();
  if (error || !user) redirect("/login");
  const profile = await client
    .from("profiles")
    .select("display_name")
    .eq("id", user.id)
    .single();
  let displayName = profile.data?.display_name;
  const google = user.identities?.find(
    (identity) => identity.provider === "google",
  );
  const providerName = google?.identity_data?.full_name;
  // Display only. Identity and role never come from a name or an email address.
  if (!profile.error && !displayName && typeof providerName === "string") {
    const name = providerName
      .replace(/[\u0000-\u001f]/g, "")
      .trim()
      .slice(0, 100);
    if (name) {
      const saved = await client
        .from("profiles")
        .update({ display_name: name })
        .eq("id", user.id)
        .is("display_name", null)
        .select("display_name")
        .maybeSingle();
      displayName = saved.data?.display_name;
    }
  }
  return {
    id: user.id,
    name: String(displayName || user.email || "Silora user"),
    unavailable: !!profile.error,
  };
}
