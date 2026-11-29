const inr = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});

export function formatInr(n: number | null | undefined): string {
  if (n === null || n === undefined) {
    return "—";
  }

  return inr.format(n);
}
