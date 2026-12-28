// SPDX-License-Identifier: MIT
// Evidence Link API client. Node.js 20+, no dependencies. Server use only.
import { createHash, randomUUID } from "node:crypto";
import { setTimeout as pause } from "node:timers/promises";

const writes = new Set(["optimize", "batch", "prepare", "context", "read", "aggregate", "lookup", "portfolio", "replay", "estimate", "plan"]);
const reads = new Set(["usage", "activity", "prices"]);

function validateJSON(value, depth = 0) {
  if (depth > 80) throw new TypeError("JSON is nested too deeply.");
  if (value === null || typeof value === "boolean" || Number.isSafeInteger(value)) return;
  if (typeof value === "string" && !/[\ud800-\udfff]/u.test(value)) return;
  if (typeof value !== "object" || typeof value.toJSON === "function" ||
      (!Array.isArray(value) && ![null, Object.prototype].includes(Object.getPrototypeOf(value)))) {
    throw new TypeError("Use plain JSON objects, arrays, strings, safe integers, booleans or null.");
  }
  const keys = Object.keys(value);
  if (Object.getOwnPropertySymbols(value).length ||
      (Array.isArray(value) && (keys.length !== value.length || keys.some((k, i) => k !== String(i))))) {
    throw new TypeError("Use JSON properties and dense arrays.");
  }
  for (const key of keys) {
    if (/[\ud800-\udfff]/u.test(key)) throw new TypeError("Invalid JSON key.");
    const field = Object.getOwnPropertyDescriptor(value, key);
    if (!Object.hasOwn(field, "value") || !field.enumerable) throw new TypeError("Use JSON values.");
    validateJSON(field.value, depth + 1);
  }
}
function receiptId(value, pattern) {
  return typeof value === "string" && pattern.test(value) ? value : null;
}

export class EvidenceError extends Error {
  constructor(status, code, requestId = null, retryAfter = null, idempotencyKey = null) {
    super(`Evidence Link ${status} ${code} (request ${requestId || "unavailable"})`);
    this.name = "EvidenceError";
    Object.assign(this, { status, code, requestId, retryAfter, idempotencyKey });
  }
}

const sha = value => createHash("sha256").update(value, "utf8").digest("hex");
const fields = ["outputs", "decisions", "evidence"];

// Check consistency against the original request in its original property order.
// Verify relevance separately. A digest cannot judge the meaning of an excerpt.
export function verifyOptimization(request, result) {
  try {
    validateJSON(request);
    return verifyBody(JSON.stringify(request), result);
  } catch {
    return false;
  }
}

function verifyBody(body, result) {
  try {
    const { reads, counters } = JSON.parse(body);
    if (result.request_sha256 !== sha(body) || result.basis !== "tool_result_content" ||
        result.model_calls !== 0 || !Array.isArray(reads) || reads.length < 1 || reads.length > 8 ||
        fields.some(f => !Array.isArray(result[f]) || result[f].length !== reads.length)) return false;
    const shorter = result.decisions.includes("shorter");
    if (result.route !== (shorter ? "optimized" : "original")) return false;
    for (const [i, row] of reads.entries()) {
      const { id, view, sha256, output_sha256 } = result.evidence[i];
      const text = result.outputs[i], changed = result.decisions[i] === "shorter";
      if (typeof result.decisions[i] !== "string" || !result.decisions[i].trim() ||
          typeof view !== "string" || !view.trim() || typeof text !== "string" || !text || row.path !== id ||
          sha(row.text) !== sha256 || sha(text) !== output_sha256 ||
          (text !== row.text) !== changed || (view === "full") === changed) return false;
    }
    const metrics = result.measurements;
    return Array.isArray(metrics) && metrics.length > 0 && metrics.length <= 3 &&
      new Set(metrics.map(m => m.counter)).size === metrics.length &&
      (counters === undefined || (Array.isArray(counters) && counters.length === metrics.length)) &&
      metrics.every(({ counter, before, after, saved }, i) =>
        typeof counter === "string" && counter.trim() && (counters === undefined || counters[i] === counter) &&
        [before, after, saved].every(Number.isSafeInteger) && before >= after && after > 0 &&
        saved === before - after && (saved > 0) === shorter);
  } catch {
    return false;
  }
}

function verifyBatch(body, result) {
  try {
    const { items } = JSON.parse(body);
    if (result.request_sha256 !== sha(body) || result.basis !== "tool_result_content" ||
        result.model_calls !== 0 || !Array.isArray(items) || items.length < 2 || items.length > 4 ||
        !Array.isArray(result.items) || result.items.length !== items.length ||
        !Array.isArray(result.measurements)) return false;
    if (!items.every((q,i) => verifyOptimization(q,result.items[i]))) return false;
    const rows = result.items.map(r => r.measurements);
    return rows.every(row => row.length === result.measurements.length) &&
      result.measurements.every((entry,i) =>
        rows.every(row => row[i].counter === entry.counter) &&
        ["before","after","saved"].every(k =>
          entry[k] === rows.reduce((n,row) => n + row[i][k],0)));
  } catch {
    return false;
  }
}

export class EvidenceLink {
  #base;
  #auth;
  #timeout;
  #attempts;

  constructor({ baseUrl = process.env.EVIDENCE_LINK_BASE_URL ?? "https://pilot.evidencelink.dev", apiKey = process.env.EVIDENCE_LINK_API_KEY,
                timeoutMs = 70000, attempts = 2 } = {}) {
    if (typeof apiKey !== "string" || !/^el_test_[a-zA-Z0-9_-]{43}$/.test(apiKey ?? "")) {
      throw new TypeError("Set EVIDENCE_LINK_API_KEY to an active workspace key.");
    }
    if (!["https://pilot.evidencelink.dev", "https://pilot.evidencelink.dev/"].includes(baseUrl)) {
      throw new TypeError("Only the Evidence Link pilot HTTPS origin is supported.");
    }
    const url = new URL(baseUrl);
    if (![1, 2, 3].includes(attempts) || !Number.isInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 120000) {
      throw new RangeError("Use 1 to 3 attempts and a timeout up to 120 seconds.");
    }
    this.#base = url.origin;
    this.#auth = apiKey;
    this.#timeout = timeoutMs;
    this.#attempts = attempts;
  }

  get(operation = "usage") {
    if (!reads.has(operation)) throw new TypeError("Unknown read operation");
    return this.#call(operation, undefined, null);
  }

  post(operation, data, { idempotencyKey = randomUUID() } = {}) {
    if (!writes.has(operation) || data === null || typeof data !== "object" || Array.isArray(data)) {
      throw new TypeError("Provide a supported operation and a JSON object.");
    }
    if (typeof idempotencyKey !== "string" || !/^[a-zA-Z0-9._-]{8,100}$/.test(idempotencyKey)) {
      throw new TypeError("Invalid idempotency key");
    }
    validateJSON(data);
    const body = JSON.stringify(data);
    if (Buffer.byteLength(body) > ({ estimate: 8192, batch: 65536 }[operation] ?? 196608)) {
      throw new RangeError("Request too large");
    }
    return this.#call(operation, body, idempotencyKey).then(reply => {
      const verify = { optimize: verifyBody, batch: verifyBatch }[operation];
      if (verify && !verify(body, reply.data)) {
        throw new EvidenceError(502, "invalid_receipt", reply.requestId, null, idempotencyKey);
      }
      return reply;
    });
  }

  async #call(operation, body, idempotencyKey) {
    const headers = { "X-Evidence-Key": this.#auth, Accept: "application/json", "User-Agent": "evidencelink-node/1.2" };
    if (body) Object.assign(headers, { "Content-Type": "application/json", "Idempotency-Key": idempotencyKey });
    for (let n = 0; n < this.#attempts; n++) {
      let error;
      let retry;
      try {
        const r = await fetch(this.#base + "/v1/" + operation, {
          method: body ? "POST" : "GET", body, headers, signal: AbortSignal.timeout(this.#timeout), redirect: "manual"
        });
        const requestId = receiptId(r.headers.get("x-request-id"), /^req_[0-9a-f]{32}$/);
        const data = await r.json().catch(e => {
          if (e instanceof SyntaxError) return null;
          throw e;
        });
        if (r.status === 200 && data && typeof data === "object" && !Array.isArray(data)) {
          const value = r.headers.get("x-quota-remaining");
          return { data, requestId, callId: receiptId(r.headers.get("x-call-id"), /^call_[0-9a-f]{32}$/),
                   remaining: /^[0-9]{1,8}$/.test(value ?? "") ? Number(value) : null,
                   replayed: r.headers.get("idempotency-replayed") === "true", idempotencyKey };
        }
        const raw = r.headers.get("retry-after");
        const retryAfter = raw && /^\d{1,8}$/.test(raw) ? Number(raw) : null;
        const code = typeof data?.error?.code === "string" && /^(?!el_(?:live|test)_)[a-z][a-z0-9_]{0,39}$/.test(data.error.code)
          ? data.error.code : "unexpected_response";
        error = new EvidenceError(r.status, code, requestId, retryAfter, idempotencyKey);
        retry = [408, 429, 502, 503, 504].includes(r.status) || (r.status === 409 && code === "in_progress");
      } catch {
        error = new EvidenceError(0, "connection_failed", null, null, idempotencyKey);
        retry = true;
      }
      const seconds = error.retryAfter ?? 0.5 * 2 ** n;
      if (!retry || seconds > 5 || n + 1 === this.#attempts) throw error;
      await pause(Math.max(250, seconds * 1000));
    }
  }
}
