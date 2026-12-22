"use client";
import { requestError } from "./errors";
export { errorMessage } from "./errors";
import { apiUrl } from "@/lib/env";
import { bearer, expireSession } from "./session";

function endpoint(path: string) {
  return apiUrl + "/api/v1/workspaces" + path;
}
function failure(status: number, message?: unknown, reference?: string | null) {
  if (status === 401) expireSession();
  return requestError(status, message, reference);
}
export async function request(
  path: string,
  method: string,
  body?: unknown,
  signal?: AbortSignal,
) {
  signal?.throwIfAborted();
  const auth = await bearer();
  signal?.throwIfAborted();
  const response = await fetch(endpoint(path), {
    method,
    signal: signal
      ? AbortSignal.any([signal, AbortSignal.timeout(45000)])
      : AbortSignal.timeout(45000),
    headers: {
      Authorization: auth,
      ...(body ? { "Content-Type": "application/json" } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
    cache: "no-store",
    redirect: "error",
  }).catch((error: unknown) => {
    throw failure(
      error instanceof DOMException && error.name === "TimeoutError" ? 504 : 0,
    );
  });
  if (!response.ok) {
    const issue = await response.json().catch(() => null);
    throw failure(
      response.status,
      issue?.detail,
      response.headers.get("X-Request-ID"),
    );
  }
  return response;
}
export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  return (await request(path, method, body, signal)).json();
}
export async function originalBlob(path: string, signal: AbortSignal) {
  return (await request(path, "GET", undefined, signal)).blob();
}
export async function download(path: string, name: string) {
  const response = await request(path, "GET");
  const url = URL.createObjectURL(await response.blob());
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = name;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 15000);
}
export async function upload(
  path: string,
  form: FormData,
  progress: (value: number) => void,
) {
  const auth = await bearer();
  return new Promise<void>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", endpoint(path));
    xhr.setRequestHeader("Authorization", auth);
    xhr.timeout = 120000;
    xhr.responseType = "json";
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable)
        progress(Math.round((100 * event.loaded) / event.total));
    };
    xhr.onerror = () => reject(failure(0));
    xhr.ontimeout = () => reject(failure(504));
    xhr.onload = () =>
      xhr.status === 201 && xhr.response?.id
        ? resolve()
        : reject(
            failure(
              xhr.status,
              xhr.response?.detail,
              xhr.getResponseHeader("X-Request-ID"),
            ),
          );
    xhr.send(form);
  });
}

export async function reportRenderFailure(signal: AbortSignal) {
  const auth = await bearer();
  const response = await fetch(apiUrl + "/api/v1/render-failure", {
    method: "POST",
    headers: { Authorization: auth, "Content-Type": "application/json" },
    body: "{}",
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.any([signal, AbortSignal.timeout(5000)]),
  });
  const reference = response.headers.get("X-Request-ID");
  return response.ok && reference && /^[0-9a-f-]{36}$/i.test(reference)
    ? reference
    : "";
}
