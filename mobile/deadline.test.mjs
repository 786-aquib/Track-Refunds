import test from "node:test";
import assert from "node:assert/strict";
import {bounded} from "./deadline.ts";
test("a stalled load ends and aborts its network request",async()=>{
 let signal;
 await assert.rejects(bounded(s=>{signal=s;return new Promise(()=>{})},10),/timed out/);
 assert.equal(signal.aborted,true);
 assert.deepEqual(await bounded(async()=>[],100),[]);
});
test("a network failure is never rendered as zero refunds",async()=>{
 await assert.rejects(bounded(async()=>{throw Error("offline")},100),/offline/);
});

import { readWithRecovery, TransientReadError } from "./deadline.ts";
test("cold start allows a 55 second read without reloading", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const result = readWithRecovery(() => new Promise(resolve =>
    setTimeout(() => resolve(["refund"]), 55000)), () => true);
  t.mock.timers.tick(55000);
  assert.deepEqual(await result, ["refund"]);
});
test("aborts a hung connection then recovers once", async () => {
  let first;
  const result = await readWithRecovery(async signal => {
    if (first) return first.aborted;
    first = signal;
    return new Promise(() => {});
  }, () => true, [5, 50], 1);
  assert.equal(result, true);
});
test("only transient errors retry, with a hard cap", async () => {
  for (const [error, count] of [[new Error("401"), 1], [new TransientReadError("503"), 2]]) {
    let calls = 0;
    await assert.rejects(readWithRecovery(async () => {
      calls++;
      throw error;
    }, () => true, [50, 50], 1), error);
    assert.equal(calls, count);
  }
});
test("changing accounts prevents replay", async () => {
  let current = true, calls = 0;
  await assert.rejects(readWithRecovery(async () => {
    calls++;
    current = false;
    throw new TransientReadError();
  }, () => current));
  assert.equal(calls, 1);
});
