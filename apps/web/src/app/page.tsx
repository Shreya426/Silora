import { Layers } from "lucide-react";
import { apiUrl } from "@/lib/env";
export default function Home() {
  return (
    <main className="mx-auto flex min-h-screen max-w-xl flex-col items-start justify-center gap-5 px-8">
      <Layers aria-hidden className="size-10 text-primary" />
      <h1 className="text-5xl font-semibold tracking-tight">Silora</h1>
      <p>Transaction intelligence for Indian MSMEs</p>
      <a
        className="rounded-lg bg-primary px-4 py-2 text-primary-foreground hover:underline"
        href={apiUrl + "/health"}
      >
        Check API health
      </a>
    </main>
  );
}
