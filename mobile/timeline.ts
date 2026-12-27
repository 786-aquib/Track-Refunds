import type { Refund } from "./data";

export function timeline(r: Refund) {
  const events: {
    date: string;
    label: string;
    detail: string;
    delta?: number;
  }[] = [];
  for (const [label, date] of Object.entries(r.milestones || {}))
    events.push({ label, date, detail: "Gmail · message date" });
  const recorded = new Date(Date.parse(r.created_at) + 19800000)
    .toISOString()
    .slice(0, 10);
  events.push({
    label: r.initiated_on ? "Tracking start" : "Added to tracker",
    date: r.initiated_on || recorded,
    detail: r.reference || r.merchant,
  });
  let untracked = r.received_paise;
  for (const c of r.credits || []) {
    events.push({
      date: c.posted_on,
      label: "Credit confirmed",
      delta: c.amount_paise,
      detail: (c.source || "Linked credit") + " · " + c.bank_reference,
    });
    untracked -= c.amount_paise;
  }
  for (const m of r.manual_log || []) {
    events.push({
      date: m.day,
      label: m.delta < 0 ? "Manual adjustment" : "Manually confirmed",
      detail: "Confirmation date",
      delta: m.delta,
    });
    untracked -= m.delta;
  }
  if (untracked)
    events.push({
      date: "",
      label: "Earlier confirmation",
      detail: "Date unavailable",
      delta: untracked,
    });
  if (r.expected_by && r.received_paise < r.expected_paise)
    events.push({
      date: r.expected_by,
      label: "Expected by",
      detail: "Refund deadline",
    });
  return events.sort((a, b) => a.date.localeCompare(b.date));
}
