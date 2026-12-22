// Keep financial sums exact. Only chart coordinates may use floating point.
export function paise(value: string | number) {
  const raw = String(value);
  if (!/^-?\d+(?:\.\d{1,2}0*)?$/.test(raw))
    throw new Error("Invalid INR amount");
  const [whole, fraction = ""] = raw.replace("-", "").split(".");
  return (
    BigInt(whole + fraction.slice(0, 2).padEnd(2, "0")) *
    (raw.startsWith("-") ? -1n : 1n)
  );
}
export function displayPaise(value: bigint) {
  const magnitude = value < 0n ? -value : value;
  const fraction = String(magnitude % 100n)
    .padStart(2, "0")
    .replace(/0+$/, "");
  return (
    (value < 0n ? "−" : "") +
    "₹" +
    (magnitude / 100n).toLocaleString("en-IN") +
    (fraction ? "." + fraction : "")
  );
}
