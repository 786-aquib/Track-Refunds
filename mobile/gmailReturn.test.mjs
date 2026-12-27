import test from "node:test";
import assert from "node:assert/strict";
import { returnedPin, gmailScheme } from "./gmailReturn.ts";

test("only a matching flow and exact app URI can complete pairing", () => {
  const flow = "a".repeat(32);
  const url = gmailScheme + "#" + flow + ".01234567";
  assert.equal(returnedPin(url, flow), "01234567");
  for (const input of [url+"x", url.slice(0,-1), "https://x/" + url, url.replace("gmail","other")]) {
    assert.equal(returnedPin(input, flow), null);
  }
  assert.equal(returnedPin(url, "b".repeat(32)), null);
  assert.equal(returnedPin(url, ""), null);
});
