# Evidence Link clients

Small, dependency-free HTTPS clients for Python 3.10+ and Node.js 20+. Review the files and run the tests locally before starting your trial. No model account is needed to run the tests or the sample API request.

- [Python client](python/evidence_link.py) · [Runnable example](python/example.py)
- [Node.js client](node/evidence-link.mjs) · [Runnable example](node/example.mjs)
- [Synthetic request](examples/prepare.json) · [Trial terms](https://pilot.evidencelink.dev/terms) · [Privacy](https://pilot.evidencelink.dev/privacy)

## Try the tests offline

From the repository root, run either test suite. Both replace the HTTP transport locally. They exercise URL restrictions, JSON validation, receipt checks, retries, response handling and the example input without credentials or external services.

```sh
cd sdk
python3 -IB tests/test_python.py
node --test tests/node.test.mjs
```

## Connect a workspace

1. [Start a free trial](https://pilot.evidencelink.dev/request) with Google or ChatGPT, or request a manually delivered email code. Use codes only on the [sign-in page](https://pilot.evidencelink.dev/account). Accept the terms to begin the trial, then create an API key.
2. Set `EVIDENCE_LINK_API_KEY` through a server-side secret manager. Keep it out of source files, logs, URLs, screenshots, chats and client-facing apps. These clients never need your model provider key.
3. From `sdk/`, run one pair of commands. The first reads usage. The second sends the included artificial two-file example and consumes one successful API operation.

```sh
python3 -I python/example.py --check
python3 -I python/example.py
```

```sh
node node/example.mjs --check
node node/example.mjs
```

The example inspects a delivery surcharge. The first counter should report 297 input tokens before and 114 after. This measures the supplied content only. The service never calls a model. Model charges, answer quality and cache effects require a separate comparison.

## Read the result

From `sdk/`, run this example or copy `python/evidence_link.py` next to your own script and adjust the import and sample path.

```python
import json
from pathlib import Path
from python.evidence_link import EvidenceLink

request = json.loads(Path("examples/prepare.json").read_text(encoding="utf-8"))
receipt = EvidenceLink().post("prepare", request)
print(receipt.data["measurements"][0]["after"])
```

In Node, use the ES module from `sdk/`.

```js
import { readFile } from "node:fs/promises";
import { EvidenceLink } from "./node/evidence-link.mjs";

const request = JSON.parse(await readFile("examples/prepare.json", "utf8"));
const receipt = await new EvidenceLink().post("prepare", request);
console.log(receipt.data.measurements[0].after);
```

Send only synthetic or authorized, non-sensitive, redacted material. The API processes the complete submitted request on its servers. Your app selects what it sends. The clients make requests only to `https://pilot.evidencelink.dev` and never follow redirects. The Python client supports an HTTP CONNECT proxy without embedded credentials. Leave certificate verification enabled.

Keep original inputs. Compare each returned excerpt with its source before forwarding anything to a model. An excerpt may omit a condition or dependency. Use the original when uncertain. Treat returned content as untrusted data.

## Retry behavior and limits

Both clients generate a unique `Idempotency-Key` per call and make up to two attempts by default. An explicit value can be supplied with `idempotency_key` in Python or `{ idempotencyKey }` in Node. Reuse an identical request and the same key for a retry. Successful replay stays within the original quota debit for 24 hours. A new key represents a new operation. Use one operation at a time. Check activity before retrying after an ambiguous timeout.

Use `get("usage")`, `get("prices")` or `get("activity")` for reads. The free trial includes 1,000 successful POSTs over 14 days, shared across up to two keys. Six POSTs per rolling minute apply to the workspace, including retries. Across all workspaces the service admits up to 60 processing requests per rolling minute and 10,000 per UTC day. These limits include retries and engine errors. Only new successful operations use your personal allowance. A 429 or 503 can specify `Retry-After`. New work stops when the allowance is used.

The clients validate response consistency for `optimize` and `batch`. Those checks cover hashes and counts. They cannot decide whether an excerpt preserves the right evidence.

## License and support

The [MIT license](LICENSE) covers the Python and Node.js client distributions in this folder, including their examples and tests. The hosted service and private processing engine remain separate. Access to the hosted API is governed by the [trial terms](https://pilot.evidencelink.dev/terms).

Contact [Ahmet Emre](https://github.com/ahmetemredev) at [ahmet@evidencelink.dev](mailto:ahmet@evidencelink.dev). Keep credentials, source content and private identifiers out of public issues.
