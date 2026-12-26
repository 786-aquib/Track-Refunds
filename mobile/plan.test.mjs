import test from "node:test";
import assert from "node:assert/strict";
import { plan } from "./plan.ts";

const now = Date.parse("2026-12-01T00:00:00Z");
const refund = {
  id: "1",
  expected_by: "2026-12-25",
  merchant: "Test",
  expected_paise: 50000,
  received_paise: 20000,
};
test("schedule four IST reminders for the remaining balance", () => {
  const alerts = plan([refund], now);
  assert.deepEqual(
    alerts.map((a) => new Date(a.time).toISOString()),
    ["2026-12-24", "2026-12-25", "2026-12-27", "2027-01-01"].map(
      (d) => d + "T04:30:00.000Z",
    ),
  );
  assert.ok(alerts.every((a) => a.balance === 30000));
  assert.deepEqual(plan([refund], alerts[1].time), alerts.slice(2));
});
test("clear paid, expired and undated refunds", () => {
  assert.deepEqual(
    plan(
      [
        { ...refund, received_paise: 50000 },
        { ...refund, expected_by: null },
      ],
      now,
    ),
    [],
  );
  assert.deepEqual(plan([refund], Date.parse("2027-01-02")), []);
});
test("keep nearest alerts first", () => {
  const many = Array.from({ length: 20 }, (_, i) => ({
    ...refund,
    id: String(i),
  }));
  const result = plan(many, now);
  assert.equal(result.length, 60);
  assert.equal(new Set(result.map((r) => r.id)).size, 60);
  assert.equal(result.at(-1).offset, 2);
});
