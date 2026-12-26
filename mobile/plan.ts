import type { Refund } from "./data";

export function plan(records: Refund[], now = Date.now()) {
  return records
    .flatMap((r) => {
      const balance = r.expected_paise - r.received_paise;
      if (!r.expected_by || balance <= 0) return [];
      const due = Date.parse(r.expected_by + "T10:00:00+05:30");
      return [-1, 0, 2, 7]
        .map((offset) => ({
          id: "refundradar-" + r.id + "-" + offset,
          time: due + offset * 86400000,
          merchant: r.merchant,
          balance,
          offset,
        }))
        .filter((item) => item.time > now);
    })
    .sort((a, b) => a.time - b.time)
    .slice(0, 60);
}
