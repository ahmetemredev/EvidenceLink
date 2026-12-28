// SPDX-License-Identifier: MIT
import { readFile } from "node:fs/promises";
import { EvidenceError, EvidenceLink } from "./evidence-link.mjs";

const help = {
  401: "Check the key, workspace and end date. Use the HTTPS address from Docs.",
  402: "The allowance is used. No additional charge. Keep your original input.",
  403: "Access changed. Sign in again or contact support.",
  429: "Wait for the next rate window and try again."
};

async function main() {
  const args = process.argv.slice(2);
  if (args.length > 1 || (args.length && args[0] !== "--check")) {
    console.error("Usage: node node/example.mjs [--check]. Set EVIDENCE_LINK_API_KEY privately.");
    return 2;
  }
  try {
    const api = new EvidenceLink();
    if (args.length) {
      const { data } = await api.get("usage");
      if (!["remaining","limit","rpm"].every(k => Number.isSafeInteger(data[k]) && data[k] >= 0)) throw new TypeError();
      console.log("Access verified. No POST sent.");
      console.log("Calls remaining", data.remaining, "of", data.limit);
      console.log("Requests per minute", data.rpm);
      return 0;
    }
    const input = await readFile(new URL("../examples/prepare.json", import.meta.url), "utf8");
    const receipt = await api.post("prepare", JSON.parse(input));
    const first = receipt.data.measurements[0];
    if (first.before !== 297 || first.after !== 114 || receipt.data.model_calls !== 0) {
      console.error("Unexpected sample result. Review the call in Overview before retrying.");
      return 1;
    }
    console.log("Call", receipt.callId);
    console.log("Token counts", first.before, "to", first.after, "on the first counter");
    console.log("Calls remaining", receipt.remaining);
    return 0;
  } catch (e) {
    if (e instanceof EvidenceError) {
      console.error(help[e.status] ?? "Check HTTPS and service status. Inspect Overview before retrying.");
      if (/^req_[0-9a-f]{32}$/.test(e.requestId)) console.error("Support reference", e.requestId);
    } else {
      console.error("Check EVIDENCE_LINK_BASE_URL, EVIDENCE_LINK_API_KEY and the extracted starter files.");
    }
    return 1;
  }
}

process.exitCode = await main();
