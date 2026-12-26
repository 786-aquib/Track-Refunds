import {readFileSync} from "node:fs";
import {runInNewContext} from "node:vm";
import test from "node:test";
import assert from "node:assert/strict";
const script=readFileSync(new URL("./reset.js",import.meta.url),"utf8");
async function page(hash, responses=[]){
 const nodes={},calls=[];
 let cleared=false;
 const node=id=>nodes[id]??={hidden:true,reset(){},textContent:"",after(b){this.retry=b},remove(){}};
 await runInNewContext(script,{URLSearchParams,location:{hash,pathname:"/reset"},history:{replaceState:()=>{cleared=true}},window:{addEventListener(){}},document:{getElementById:node,createElement:node},setTimeout,clearTimeout,AbortController,fetch:async(url,options)=>{
 calls.push([options.method,cleared]);
 const status=responses.shift();if(!status)throw Error();
 return {ok:status===200,status}
 }});
 return {nodes,calls,submit:()=>nodes.form.onsubmit({preventDefault(){}})}
}
const fragment="#type=recovery&access_token=fixture";
test("reject missing, expired or wrong links without sending passwords",async()=>{
 for(const hash of ["","#error=expired","#type=signup&access_token=fixture",fragment]){
 const {nodes,calls}=await page(hash,[401]);
 assert.equal(nodes.form.hidden,true);assert.equal(nodes.title.textContent,"Link unavailable");
 assert.equal(calls.length,hash===fragment?1:0);
 }
});
test("scrub URL, verify first, check confirmation and submit once",async()=>{
 const {nodes,calls,submit}=await page(fragment,[200,200]);
 assert.equal(nodes.form.hidden,false);
 nodes.password.value="demo-only";nodes.confirm.value="wrong";
 await submit();assert.equal(calls.length,1);
 nodes.confirm.value="demo-only";await submit();await submit();
 assert.deepEqual(calls,[["GET",true],["PUT",true]]);
 assert.equal(nodes.title.textContent,"Password updated");assert.ok(nodes.form.hidden)
});
test("network errors allow retry without resending a password",async()=>{
 const {nodes,calls,submit}=await page(fragment,[200,0]);
 nodes.password.value=nodes.confirm.value="demo-only";await submit();
 assert.equal(calls.length,2);assert.equal(nodes.save.disabled,false);
 assert.match(nodes.error.textContent,/interrupted/);
});
