"use client";
import { useEffect, useState } from "react";
import { reportRenderFailure } from "@/lib/api/client";
export default function ErrorView({ reset }: { reset: () => void }) {
  const [reference, setReference] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    void reportRenderFailure(controller.signal)
      .then(setReference)
      .catch(() => {});
    return () => controller.abort();
  }, []);
  return (
    <section className="card pad">
      <h2>We couldn’t load this view</h2>
      <p>Check your connection, then try again.</p>
      {reference && <p>Support reference {reference}</p>}
      <button className="btn" onClick={reset}>
        Retry
      </button>
    </section>
  );
}
