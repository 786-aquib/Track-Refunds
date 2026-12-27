import test from "node:test";
import assert from "node:assert/strict";
import { weeklyActivity } from "./weekly.ts";

test("weekly changes combine credits and corrections without counting older totals", () => {
  const rows = [
    { received_paise: 100000, credits: [
      { posted_on: "2026-12-20", amount_paise: 5000 },
      { posted_on: "2026-12-21", amount_paise: 75000 },
      { posted_on: "2026-12-28", amount_paise: 9000 },
    ], manual_log: [{day: "2026-12-27", delta: 10000}] },
    { manual_log: [{day: "2026-12-25", delta: -2000}] },
    { received_paise: 15000 },
  ];
  assert.deepEqual(weeklyActivity(rows, "2026-12-21", "2026-12-27"), { received: 83000, count: 2 });
  assert.deepEqual(weeklyActivity([], "2026-12-21", "2026-12-27"), { received: 0, count: 0 });
});
