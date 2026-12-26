import type { Refund } from "./data";

export function summarize(records: Refund[], period: string, today: string) {
  const month = today.slice(0, 7);
  const visible =
    period === "All time"
      ? records
      : records.filter((r) => r.created_at.startsWith(month));
  const merchants = new Map<string, number>();
  let outstanding = 0,
    received = 0,
    lateAmount = 0,
    lateCount = 0,
    openCount = 0;
  for (const r of visible) {
    received += r.received_paise;
    const balance = r.expected_paise - r.received_paise;
    if (balance <= 0) continue;
    openCount++;
    outstanding += balance;
    if (r.expected_by && r.expected_by < today) {
      lateAmount += balance;
      lateCount++;
    }
    merchants.set(r.merchant, (merchants.get(r.merchant) ?? 0) + balance);
  }
  return {
    visible,
    merchants,
    outstanding,
    received,
    lateAmount,
    lateCount,
    openCount,
  };
}
