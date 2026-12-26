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
