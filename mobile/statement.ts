import Papa from "papaparse";
import type { Refund } from "./data";

export type Credit = {
  bank_email_match?: boolean;
  gmail_received_at?: string | null;
  source?: string | null;
  bank_reference: string;
  posted_on: string;
  amount_paise: number;
};
export type Entry = Credit & {
  description: string;
  matches?: { id: string; reason: string; score: number }[];
};
const clean = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, "");

function postedDate(value: string) {
  const indian = value.match(/^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$/);
  const iso = indian
    ? indian[3] +
      "-" +
      indian[2].padStart(2, "0") +
      "-" +
      indian[1].padStart(2, "0")
    : value;
  if (
    !/^\d{4}-\d{2}-\d{2}$/.test(iso) ||
    !Number.isFinite(Date.parse(iso)) ||
    new Date(iso).toISOString().slice(0, 10) !== iso
  )
    throw Error("Use DD/MM/YYYY or YYYY-MM-DD.");
  return iso;
}

function money(raw: string) {
  const value = raw.replace(/^₹\s*/, "");
  if (
    !/^(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3})(?:\.\d{1,2})?$/.test(
      value,
    )
  )
    throw Error("Invalid credit amount.");
  const [rupees, fraction = ""] = value.replace(/,/g, "").split(".");
  const amount = Number(rupees + fraction.padEnd(2, "0"));
  if (!Number.isSafeInteger(amount)) throw Error("Amount too large.");
  return amount;
}

export function parseStatement(raw: string) {
  const parsed = Papa.parse<string[]>(raw, { skipEmptyLines: "greedy" });
  const [headers, ...rows] = parsed.data;
  if (parsed.errors.length || !headers || !rows.length || rows.length > 5000)
    throw Error("Choose a valid CSV with 1–5,000 data rows.");
  const column = (...labels: string[]) =>
    headers.findIndex((h) => labels.includes(clean(h)));
  const date = column(
    "date",
    "transactiondate",
    "txndate",
    "postedon",
    "valuedate",
  );
  const desc = column(
    "description",
    "narration",
    "particulars",
    "remarks",
    "transactionremarks",
  );
  const ref = column(
    "reference",
    "refno",
    "referenceno",
    "utr",
    "transactionid",
    "bankreference",
    "chqrefno",
    "chequerefno",
  );
  const credit = column(
    "credit",
    "creditamount",
    "deposit",
    "depositamt",
    "depositamount",
    "creditinr",
    "creditamtinr",
    "creditamt",
  );
  const amount = column("amount", "amountinr");
  const type = column("type", "direction", "drcr", "crdr", "transactiontype");
  if (
    Math.min(date, desc, ref) < 0 ||
    (credit < 0 && Math.min(amount, type) < 0)
  )
    throw Error(
      "Include date, description, reference and credit, or amount with type.",
    );
  const credits = new Map<string, Entry>();
  let skipped = 0,
    duplicates = 0;
  rows.forEach((cells, index) => {
    try {
      if (cells.length !== headers.length)
        throw Error("Column count differs from the header.");
      const get = (i: number) => cells[i].trim();
      if (credit < 0) {
        const kind = clean(get(type));
        if (["debit", "dr", "d"].includes(kind)) {
          skipped++;
          return;
        }
        if (!["credit", "cr", "c"].includes(kind))
          throw Error("Expected CR or DR.");
      }
      const value = get(credit >= 0 ? credit : amount);
      if (credit >= 0 && (!value || value === "-")) {
        skipped++;
        return;
      }
      const amount_paise = money(value);
      if (!amount_paise) {
        skipped++;
        return;
      }
      const bank_reference = get(ref).trim().toUpperCase();
      if (
        !bank_reference ||
        bank_reference.length > 120 ||
        /^(NA|N\/A|0+|-+)$/.test(bank_reference)
      )
        throw Error("A unique bank reference is required.");
      const entry = {
        bank_reference,
        posted_on: postedDate(get(date)),
        description: get(desc),
        amount_paise,
      };
      const previous = credits.get(bank_reference);
      if (previous) {
        if (JSON.stringify(previous) !== JSON.stringify(entry))
          throw Error("Conflicting entries use the same reference.");
        duplicates++;
        return;
      }
      credits.set(bank_reference, entry);
    } catch (error) {
      throw Error("Row " + (index + 2) + ": " + (error as Error).message);
    }
  });
  return { entries: [...credits.values()], skipped, duplicates };
}

export function suggestions(entry: Entry, refunds: Refund[]) {
  if (entry.matches)
    return entry.matches.flatMap((match) => {
      const refund = refunds.find((r) => r.id === match.id);
      if (!refund) return [];
      const balance = refund.expected_paise - refund.received_paise;
      if (entry.amount_paise > balance) return [];
      const reason =
        match.reason +
        " · " +
        (balance === entry.amount_paise ? "full balance" : "partial amount") +
        " · score " +
        match.score +
        "/100";
      return [{ refund, reason, score: match.score }];
    });
  const narration = clean(entry.description);
  return refunds
    .flatMap((refund) => {
      const balance = refund.expected_paise - refund.received_paise;
      if (entry.amount_paise > balance) return [];
      const merchant = clean(refund.merchant);
      const ref = clean(refund.reference || "");
      const byRef =
        ref.length >= 4 &&
        (ref === clean(entry.bank_reference) || narration.includes(ref));
      const byName = merchant.length >= 3 && narration.includes(merchant);
      if (!byRef && !byName) return [];
      const exact = balance === entry.amount_paise;
      const reason =
        (byRef ? "Reference" : "Merchant") +
        " · " +
        (exact ? "full balance" : "partial amount");
      return [{ refund, reason, score: (byRef ? 2 : 0) + Number(exact) }];
    })
    .sort((a, b) => b.score - a.score);
}
