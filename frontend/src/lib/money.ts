function getCurrency(): string {
  const configured = import.meta.env.VITE_CURRENCY as string | undefined;
  return configured || "INR";
}

/** Format a decimal string (e.g. "1500.00") using Intl.NumberFormat. */
export function formatMoney(amount: string): string {
  const numeric = Number(amount);
  if (Number.isNaN(numeric)) {
    return amount;
  }
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: getCurrency(),
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(numeric);
}

/** Multiply a decimal price string by an integer quantity using integer cents. */
export function multiplyPrice(unitPrice: string, quantity: number): string {
  const trimmed = unitPrice.trim();
  const [wholePart = "0", fracPart = ""] = trimmed.split(".");
  const paddedFrac = `${fracPart}00`.slice(0, 2);
  const cents = Number(wholePart) * 100 + Number(paddedFrac);
  const totalCents = cents * quantity;
  const totalWhole = Math.floor(totalCents / 100);
  const totalFrac = String(totalCents % 100).padStart(2, "0");
  return `${totalWhole}.${totalFrac}`;
}
