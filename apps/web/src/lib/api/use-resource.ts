"use client";
import { useEffect, useState } from "react";
import { api, errorMessage } from "./client";

export function useResource<T>(path: string) {
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    if (
      !path.includes("/reconciliation") &&
      !path.includes("/intelligence") &&
      !path.includes("/investigations")
    )
      return;
    const refresh = () => setRevision((v) => v + 1);
    window.addEventListener("silora-ledger-changed", refresh);
    return () => window.removeEventListener("silora-ledger-changed", refresh);
  }, [path]);
  const key = path + "#" + revision;
  const [result, setResult] = useState<{
    key: string;
    value?: T;
    received?: number;
    error?: string;
  }>();
  useEffect(() => {
    const controller = new AbortController();
    api<T>(path, "GET", undefined, controller.signal)
      .then((value) => {
        if (!controller.signal.aborted)
          setResult({ key, value, received: Date.now() });
      })
      .catch((error) => {
        if (!controller.signal.aborted)
          setResult({ key, error: errorMessage(error) });
      })
      .finally(() => clearTimeout(timeout));
    const timeout = setTimeout(() => {
      controller.abort();
      setResult((current) =>
        current?.key === key
          ? current
          : { key, error: "The request timed out. Please retry." },
      );
    }, 45000);
    return () => {
      clearTimeout(timeout);
      controller.abort();
    };
  }, [path, key]);
  return {
    received: result?.received,
    value: result?.key === key ? result.value : undefined,
    error: result?.key === key ? result.error : undefined,
    reload: () => setRevision((v) => v + 1),
  };
}
