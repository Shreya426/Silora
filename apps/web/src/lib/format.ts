export function money(amount: string | null, currency = "INR") {
  if (amount === null) return "—";
  const [whole, fraction = ""] = amount.split(".");
  return (
    (currency === "INR" ? "₹" : currency + " ") +
    BigInt(whole).toLocaleString("en-IN") +
    (fraction && Number(fraction) !== 0 ? "." + fraction.padEnd(2, "0") : "")
  );
}
export function dateLabel(timestamp: string, time = false) {
  return new Intl.DateTimeFormat("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    ...(time ? { hour: "2-digit", minute: "2-digit" } : {}),
  }).format(new Date(timestamp));
}
