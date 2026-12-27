import test from "node:test";
import assert from "node:assert/strict";
import { pendingMail, homeQueue } from "./homeMail.ts";
const notice = { kind: "refund", id: "notice", merchant: "PEPPER", reference: "402-881" };
const payment = { kind: "credit", id: "payment", merchant: "PEPPER", reference: "UTR-123" };

test("a saved refund disappears but a new payment stays visible", () => {
  const saved = { id: "saved", merchant: "Pepper ", reference: "402-881" };
  assert.deepEqual(pendingMail([notice, payment], [saved]), [payment]);
  assert.deepEqual(pendingMail([notice, payment], [{ ...saved, credits: [{ bank_reference: "utr-123" }] }]), []);
  assert.deepEqual(pendingMail([notice], [{...saved, merchant: "Another store"}]), [notice]);
});
test("incomplete notices stay visible until saved by ID", () => {
  const partial = {...notice, reference: ""};
  assert.deepEqual(pendingMail([partial], [{ ...partial, id: "other" }]), [partial]);
  assert.deepEqual(pendingMail([partial], [partial]), []);
});
test("one combined card for an order and two partial credits; unmatched mail remains actionable", () => {
  const other = {...payment, id: "other", reference: "UTR-555"};
  const next = {...payment, id: "next", reference: "UTR-456"};
  const groups = new Map([[notice.id, [{item: payment}, {item: next}]]]);
  assert.deepEqual(homeQueue([notice, payment, next, other], groups), [{group: notice.id}, {message: other.id}]);
});
