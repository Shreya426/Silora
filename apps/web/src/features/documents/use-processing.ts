import { useEffect, useState, useCallback } from "react";
import { api, errorMessage } from "@/lib/api/client";
import type { Summary } from "./intelligence";
export function useProcessing(base: string, ids: string, interval = 5000) {
  const [generation, setGeneration] = useState(0);
  const refresh = useCallback(() => setGeneration((v) => v + 1), []);
  const key = base + "#" + ids;
  const [result, setResult] = useState<{
    key: string;
    rows?: Summary[];
    error?: string;
  }>();
  useEffect(() => {
    if (!ids) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>,
      delay = interval;
    async function update() {
      if (document.hidden) {
        timer = setTimeout(update, delay);
        return;
      }
      try {
        const rows = await api<Summary[]>(
          base + "/document-summaries",
          "POST",
          { documents: ids.split(",") },
          AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]),
        );
        if (controller.signal.aborted) return;
        setResult({ key, rows });
        if (
          rows.some((r) => r.status === "pending" || r.status === "processing")
        ) {
          timer = setTimeout(update, delay);
          delay = Math.min(30000, delay * 1.5);
        }
      } catch (e) {
        if (!controller.signal.aborted)
          setResult((previous) => ({
            key,
            rows: previous?.key === key ? previous.rows : undefined,
            error: errorMessage(e),
          }));
      }
    }
    void update();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [key, ids, base, generation, interval]);
  return { ...(result?.key === key ? result : {}), refresh };
}
