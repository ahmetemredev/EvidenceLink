// SPDX-License-Identifier: MIT
import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { EvidenceError, EvidenceLink, verifyOptimization } from "../node/evidence-link.mjs";

const sample = JSON.parse(readFileSync(new URL("../examples/prepare.json", import.meta.url)));
const apiKey = "el_test_" + "z".repeat(43);
const baseUrl = "https://pilot.evidencelink.dev";
const client = new EvidenceLink({apiKey, baseUrl});
const ref = "req_" + "0".repeat(32);
const call = "call_" + "2".repeat(32);
const sha = value => createHash("sha256").update(value).digest("hex");

function transport(t, replies) {
  const records = [];
  t.mock.method(globalThis, "fetch", async (url, options) => {
    records.push({url, options});
    assert.ok(replies.length);
    const [status, payload, headers] = replies.shift();
    return Response.json(payload, {status, headers});
  });
  return records;
}

test("fixed HTTPS origin and bounded attempts", () => {
  for (const url of ["http://pilot.evidencelink.dev", "https://example.invalid", baseUrl + "/other"]) {
    assert.throws(() => new EvidenceLink({apiKey, baseUrl:url}));
  }
  for (const n of [0, false, 4, 1.5]) assert.throws(() => new EvidenceLink({apiKey, baseUrl, attempts:n}));
});

test("read operations send no body", async t => {
  const calls = transport(t, [[200, {remaining:1000}]]);
  await client.get();
  const {url,options} = calls[0];
  assert.equal(url,baseUrl + "/v1/usage");
  assert.equal(options.body, undefined);
  assert.equal(options.method, "GET");
  assert.equal(options.headers["X-Evidence-Key"], apiKey);
  assert.ok(!Object.hasOwn(options.headers,"Idempotency-Key"));
});

test("a retry keeps the bytes and idempotency key", async t => {
  const calls = transport(t, [[409, {error:{code:"in_progress"}}],
    [200, {ok:true},{"X-Request-ID":ref, "X-Call-ID":call, "X-Quota-Remaining":"999"}]]);
  const response = await client.post("prepare", sample, {idempotencyKey:"offline-retry"});
  assert.equal(calls.length, 2);
  for (const {url,options} of calls) {
    assert.equal(url,baseUrl + "/v1/prepare");
    assert.equal(options.redirect,"manual");
    assert.equal(options.headers["Idempotency-Key"],"offline-retry");
    assert.equal(options.body,JSON.stringify(sample));
  }
  assert.equal(response.remaining,999);
  assert.equal(response.requestId,ref);
  assert.equal(response.callId,call);
});

test("redirects, conflicts and long Retry-After delays stop", async t => {
  const statuses = [302,409,429];
  const calls = transport(t, statuses.map(code=>[code,{error:{code:"conflict"}},{
    "Retry-After":"9", Location:"https://example.invalid/"}]));
  for(const code of statuses) {
    await assert.rejects(client.post("prepare",sample), err=>err instanceof EvidenceError && err.status===code);
  }
  assert.equal(calls.length,3);
});

test("do not expose invalid identifiers or error codes", async t => {
  transport(t,[[401,{error:{code:apiKey}},{"X-Request-ID":apiKey}],
    [200,{},{"X-Call-ID":apiKey,"X-Quota-Remaining":"bad"}]]);
  await assert.rejects(client.get(),e=>e instanceof EvidenceError && !e.message.includes(apiKey));
  const reply = await client.post("prepare",sample);
  assert.equal(reply.remaining,null);
  assert.equal(reply.callId,null);
});

test("invalid and oversized JSON fails before any HTTP request", t => {
  const calls = transport(t,[]);
  for(const invalid of [{field:undefined},{n:2**53},{n:NaN},{toJSON(){return 1}},{arr:[,2]}]) {
    assert.throws(()=>client.post("prepare",invalid));
  }
  for(const [op,limit] of [["estimate",8192],["batch",65536],["prepare",196608]]) {
    assert.throws(()=>client.post(op,{data:"é".repeat(limit/2)}));
  }
  assert.equal(calls.length,0);
});

test("receipts must match the request, text, view and counters",()=>{
  const input={reads:[{path:"a.txt",text:"abc"}],counters:["demo"]};
  const result={model_calls:0,basis:"tool_result_content",route:"optimized",
    request_sha256:sha(JSON.stringify(input)),outputs:["a"],decisions:["shorter"],
    evidence:[{id:"a.txt",view:"excerpt",sha256:sha("abc"),output_sha256:sha("a")}],
    measurements:[{counter:"demo",before:3,after:1,saved:2}]};
  assert.ok(verifyOptimization(input,result));
  for(const [key,field,value] of [["outputs",null,"b"],["decisions",null,null],["evidence","view",null],
      ["measurements","counter","other"],["measurements","saved",3]]) {
    const broken = structuredClone(result);
    if(field===null)broken[key][0]=value;
    else broken[key][0][field]=value;
    assert.equal(verifyOptimization(input,broken),false);
  }
});
