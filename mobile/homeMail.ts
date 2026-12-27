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
