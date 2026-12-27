import type { Refund } from "./data";

// Dates use the same India calendar boundaries as the ledger.
export function weeklyActivity(records: Refund[], start: string, today: string) {
  const within = (date: string) => date >= start && date <= today;
  let received = 0;
  let count = 0;
  for (const record of records) {
    let delta = 0;
    for (const credit of record.credits ?? []) {
      if (within(credit.posted_on)) delta += credit.amount_paise;
    }
    for (const change of record.manual_log ?? []) {
      if (within(change.day)) delta += change.delta;
    }
    if (delta !== 0) count++;
    received += delta;
  }
  return { received, count };
}
