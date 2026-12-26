import test from "node:test";
import assert from "node:assert/strict";
import {snapshot,restore} from "./snapshot.ts";
const sample=snapshot("a",[{merchant:"Private",expected_paise:500,received_paise:200},{expected_paise:300,received_paise:300}],100);
const raw=JSON.stringify(sample);
test("only all-time totals and the open count are cached",()=>{
 assert.deepEqual(sample,{owner:"a",at:100,outstanding:300,received:500,openCount:1});
 assert.deepEqual(restore(raw,"a",101),sample);
});
test("reject another account, old snapshots, clock changes and invalid values",()=>{
 assert.equal(restore(raw,"b",101),null);
 for(const now of [99,86400100])assert.equal(restore(raw,"a",now),null);
 for(const v of [null,"broken","{}",JSON.stringify({...sample,received:-1})])assert.equal(restore(v,"a",101),null);
});
