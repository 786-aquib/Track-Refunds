import test from "node:test";
import assert from "node:assert/strict";
import { bankStatus, pendingMail, homeQueue, mailTime } from "./homeMail.ts";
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

test("Gmail receipt follows the device timezone across midnight and never invents a time", () => {
  const instant = "2026-12-25T18:35:44.123Z";
  assert.match(mailTime(Date.parse(instant), "Asia/Kolkata"), /26 Dec 2026.*12:05 am/i);
  assert.match(mailTime(instant, "America/New_York"), /25 Dec 2026.*1:35 pm/i);
  for (const missing of [undefined, null, "", "2026-12-25", "invalid"]) assert.equal(mailTime(missing), "");
});

test("bank confirmation counts only matched bank messages, including split credits", () => {
  const row = { expected_paise: 900, received_paise: 0 };
  assert.match(bankStatus(row).label, /Awaiting/);
  const manual = { ...row, received_paise: 900, credits: [{ source: "Gmail", amount_paise: 900 }] };
  assert.match(bankStatus(manual).label, /without/);
  const part = { amount_paise: 450, bank_email_match: true };
  assert.equal(bankStatus({...manual, credits: [part, {amount_paise:450}]}).matched, 450);
  assert.match(bankStatus({...manual, credits: [part]}).label, /Partial/);
  assert.match(bankStatus({...manual, credits: [part, part]}).label, /Full/);
});
