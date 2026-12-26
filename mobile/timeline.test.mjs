import test from "node:test";
import assert from "node:assert/strict";
import { timeline } from "./timeline.ts";
const refund = {
  merchant: "Amazon",
  created_at: "2026-12-19",
  initiated_on: "2026-12-14",
  expected_paise: 249900,
  received_paise: 249900,
  expected_by: "2026-12-22",
  milestones: {
    "Return requested": "2026-12-12",
    "Payment successful": "2026-12-10",
  },
  credits: [
    {
      source: "Gmail",
      posted_on: "2026-12-19",
      amount_paise: 149900,
      bank_reference: "B",
    },
    {
      source: "Statement",
      posted_on: "2026-12-16",
      amount_paise: 100000,
      bank_reference: "A",
    },
  ],
};
test("orders mixed sources without a stale deadline", () => {
  const events = timeline(refund);
  assert.deepEqual(
    events.map((x) => x.date.slice(-2)),
    ["10", "12", "14", "16", "19"],
  );
  assert.equal(events[3].detail, "Statement · A");
  assert.equal(events[4].detail, "Gmail · B");
});
test("manual adjustments and legacy totals stay distinct", () => {
  const events = timeline({
    ...refund,
    credits: [],
    received_paise: 900,
    manual_log: [{ day: "2026-12-17", delta: -100 }],
  });
  assert.equal(events[0].delta, 1000);
  assert.equal(events.at(-1).label, "Expected by");
});
