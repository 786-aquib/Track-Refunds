type Notice = { id: string; kind: "credit" | "refund"; merchant: string; reference: string };
type Saved = { id: string; merchant: string; reference?: string | null; credits?: { bank_reference: string }[] };
const normalize = (s: string) => s.trim().toLowerCase();

export function pendingMail<T extends Notice>(items: T[], records: Saved[]): T[] {
  const ids = new Set(records.map((r) => r.id));
  const orders = new Set(records.filter((r) => r.reference).map((r) =>
    JSON.stringify([normalize(r.merchant), normalize(r.reference!)])));
  const credits = new Set(records.flatMap((r) =>
    (r.credits ?? []).map((c) => normalize(c.bank_reference))));
  return items.filter((m) => m.kind === "credit"
    ? !credits.has(normalize(m.reference))
    : !ids.has(m.id) && !(m.reference && orders.has(
      JSON.stringify([normalize(m.merchant), normalize(m.reference)]))));
}

// Present one decision per target. A matched payment and its new notice share a card.
export function homeQueue(items: Notice[], groups: Map<string, { item: Notice }[]>) {
  const grouped = new Set<string>();
  const queue: { group?: string; message?: string }[] = [];
  for (const [id, rows] of groups) {
    grouped.add(id);
    for (const row of rows) grouped.add(row.item.id);
    queue.push({ group: id });
  }
  for (const item of items) {
    if (!grouped.has(item.id)) queue.push({ message: item.id });
  }
  return queue;
}

// Format the Gmail instant on the device. Never parse a date-only field as receipt time.
export function mailTime(value?: number | string | null, timeZone?: string) {
  if (!value || (typeof value === "string" && !value.includes("T"))) return "";
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return "";
  return date.toLocaleString("en-GB", {
    day: "numeric", month: "short", year: "numeric",
    hour: "2-digit", minute: "2-digit", hour12: true, timeZone,
  });
}

export function bankStatus(refund: {
  expected_paise: number;
  received_paise: number;
  credits?: { bank_email_match?: boolean; amount_paise: number }[];
}) {
  const matched = (refund.credits ?? []).reduce(
    (sum, c) => sum + (c.bank_email_match === true ? c.amount_paise : 0), 0,
  );
  const label = matched >= refund.expected_paise ? "Full credit matched"
    : matched > 0 ? "Partial credit matched"
    : refund.received_paise > 0 ? "Recorded without a bank email match"
    : "Initiated · Awaiting bank credit";
  return { label, matched };
}
