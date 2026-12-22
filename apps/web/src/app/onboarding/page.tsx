import { Layers } from "lucide-react";
import { requireAccount } from "@/lib/supabase/account";
import { BusinessForm } from "@/features/workspace/business-form";
import { logout } from "../actions";
import Link from "next/link";
export default async function Onboarding() {
  const account = await requireAccount();
  return (
    <main className="setup">
      <header className="row">
        <Link href="/dashboard" className="brand">
          <Layers />
          Silora
        </Link>
        <form action={logout}>
          <button className="text-link">Log out</button>
        </form>
      </header>
      <section className="card pad">
        <span className="eyebrow">Workspace setup</span>
        <h1>Create a business workspace</h1>
        <p>
          Keep cases and original evidence together for one business. You’ll be
          its owner.
        </p>
        <BusinessForm userId={account.id} />
      </section>
    </main>
  );
}
