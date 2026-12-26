import test from "node:test";
import assert from "node:assert/strict";
import { summarize } from "./ledgerSummary.ts";
test("partial, late, settled and current month balances", () => {
  const row = {
    merchant: "Shop",
    expected_paise: 5000,
    received_paise: 1000,
    created_at: "2026-12-01",
    expected_by: "2026-12-10",
  };
  const rows = [
    row,
    { ...row, expected_by: "2026-12-11" },
    { ...row, received_paise: 5000 },
    { ...row, created_at: "2026-11-01" },
  ];
  const s = summarize(rows, "This month", "2026-12-11");
  assert.deepEqual(
    [
      s.openCount,
      s.outstanding,
      s.received,
      s.lateCount,
      s.lateAmount,
      s.merchants.get("Shop"),
    ],
    [2, 8000, 7000, 1, 4000, 8000],
  );
  assert.equal(summarize(rows, "All time", "2026-12-11").outstanding, 12000);
  assert.equal(summarize([], "All time", "2026-12-11").merchants.size, 0);
});
