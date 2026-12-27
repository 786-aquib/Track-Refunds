import {readFileSync} from "node:fs";
import {runInNewContext} from "node:vm";
import test from "node:test";
import assert from "node:assert/strict";
const script = readFileSync(new URL("./confirmed.js", import.meta.url), "utf8");
for (const [input, expected] of [
  ["#type=signup&access_token=fixture&refresh_token=private", "Email confirmed"],
  ["#error=access_denied&error_code=otp_expired", "Link unavailable"],
  ["?error=invalid#type=signup&access_token=fixture", "Link unavailable"],
  ["#type=recovery&access_token=fixture", "Email confirmation"],
  ["#type=signup", "Email confirmation"],
  ["", "Email confirmation"]
]) {
  test("confirmation page " + (input || "direct visit"), () => {
    const nodes = {heading:{textContent:"Email confirmation"}, message:{}};
    let clean;
    runInNewContext(script, {
      URLSearchParams, location:new URL("https://example.org/confirmed" + input),
      history:{replaceState:(_, __, path) => {clean = path}},
      document:{getElementById:id => nodes[id]}
    });
    assert.equal(clean, "/confirmed");
    assert.equal(nodes.heading.textContent, expected);
    assert.doesNotMatch(JSON.stringify(nodes), /fixture|private/);
  });
}
