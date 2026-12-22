const messages: Record<number, string> = {
  0: "Unable to reach Silora. Check your connection and retry.",
  400: "Check the submitted fields and try again.",
  401: "Your session expired. Log in again.",
  403: "You do not have permission for this action.",
  404: "This record is unavailable.",
  409: "The record changed. Reload it before retrying.",
  413: "Check the file size. Files must be at most 25 MB.",
  422: "Check the submitted fields and try again.",
  429: "Too many requests. Wait a minute before retrying.",
  502: "We couldn't verify the original document.",
  503: "This operation is temporarily unavailable.",
  504: "This operation timed out. Refresh before retrying.",
};
export class SafeRequestError extends Error {}
export function requestError(
  status: number,
  detail: unknown,
  reference: string | null = null,
) {
  let text =
    messages[status] ?? "Something went wrong. Please contact support.";
  if (
    status === 422 &&
    detail === "Check eligibility and remaining event amount."
  )
    text = "Check eligibility and remaining event amount.";
  if (status === 503 && !reference) text = "Temporary outage";
  if (status === 409 && detail === "Review state changed. Refresh and retry.")
    text = "Review state changed. Refresh and retry.";
  if (
    reference &&
    /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(reference)
  )
    text += " Reference " + reference;
  return new SafeRequestError(text);
}
export function errorMessage(error: unknown) {
  return error instanceof SafeRequestError
    ? error.message
    : "Unable to complete the request. Please try again.";
}
