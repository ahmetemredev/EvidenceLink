![Evidence Link — Source context for coding agents](assets/cover.png)

# Evidence Link

Evidence Link takes a question and a small set of files or tool results. It returns excerpts, source references and token counts. Your application checks the text and decides what goes to your model.

[Try five examples](https://evidencelink.dev/demo/) · [API quick start](https://evidencelink.dev/docs/) · [Security](https://evidencelink.dev/security/) · [Trial guide](https://pilot.evidencelink.dev/pilot)

## Look at the evidence first

[Why did the CSV skip invoice B?](research/invoice-check.md) A three-line export passes a filter test in 24 cases and misses required rows in five. [Run the check](research/export_check.py) offline or [change the page size in your browser](https://evidencelink.dev/research/invoices/).

The [interactive demo](https://evidencelink.dev/demo/) includes a cross-file import, an exception in a second document, a product lookup and a log that stays unchanged. It uses recorded synthetic inputs without uploads, credentials or model calls.

## Inspect the clients

| Client | Example | Offline tests |
|---|---|---|
| [Python 3.10+](sdk/python/evidence_link.py) | [Python example](sdk/python/example.py) | `python3 -IB sdk/tests/test_python.py` |
| [Node.js 20+](sdk/node/evidence-link.mjs) | [Node example](sdk/node/example.mjs) | `node --test sdk/tests/node.test.mjs` |

Both clients use their standard libraries. The tests replace HTTP locally. See [the client guide](sdk/) for the synthetic two-file request and retry behavior.

## What the measurements say

In an internal Evidence Link 1.1 study, ten OpenRouter routes each answered 32 synthetic questions twice. Input tokens fell from 335,735 to 160,695. Reported model fees fell from about $0.23334 to $0.12560. Fourteen answers improved and nine regressed. The change in accuracy was inconclusive.

[Inspect the route totals, methods and limitations](https://evidencelink.dev/benchmarks/). The hosted API runs version 1.2. It has not repeated the full 320-pair evaluation. Test your own workload before estimating savings.

## Access and license

The [MIT license](sdk/LICENSE) applies only to the Python and Node.js client distributions inside `sdk/`, including their examples and tests. The hosted engine remains private. [Start a free trial](https://pilot.evidencelink.dev/request) with Google or ChatGPT, or request an email code. Each verified account can start one 14-day trial with 1,000 successful API calls. [Shared limits](https://pilot.evidencelink.dev/pilot) apply. No credit card is required. The hosted service receives the full input you submit. Never send it credentials or confidential files. Keep your model key with your own application.

Built by [Ahmet Emre](https://github.com/ahmetemredev) · [evidencelink.dev](https://evidencelink.dev/) · [Contact](mailto:ahmet@evidencelink.dev) · [Report a security issue privately](SECURITY.md)
