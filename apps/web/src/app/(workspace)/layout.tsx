import { requireAccount } from "@/lib/supabase/account";
import { Shell } from "@/components/layout/shell";
export default async function WorkspaceLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const account = await requireAccount();
  return <Shell account={account}>{children}</Shell>;
}
