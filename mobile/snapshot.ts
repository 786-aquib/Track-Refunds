import type { Refund } from "./data";
export function snapshot(owner: string, records: Refund[], at = Date.now()) {
  let outstanding = 0,
    received = 0,
    openCount = 0;
  for (const r of records) {
    const balance = r.expected_paise - r.received_paise;
    received += r.received_paise;
    if (balance > 0) {
      openCount++;
      outstanding += balance;
    }
  }
  return { owner, at, outstanding, received, openCount };
}
export type Snapshot = ReturnType<typeof snapshot>;
export function restore(
  raw: string | null,
  owner: string,
  now = Date.now(),
): Snapshot | null {
  if (!owner || !raw) return null;
  try {
    const s = JSON.parse(raw);
    if (
      s.owner !== owner ||
      s.at > now ||
      now - s.at >= 86400000 ||
      ![s.at, s.outstanding, s.received, s.openCount].every(
        (v) => Number.isSafeInteger(v) && v >= 0,
      )
    )
      return null;
    return s;
  } catch {
    return null;
  }
}
