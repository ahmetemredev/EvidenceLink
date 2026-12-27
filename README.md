![Evidence Link — Source context for coding agents](assets/cover.png)

# Evidence Link

Evidence Link turns long file reads into focused excerpts for coding agents. Each excerpt points to the original file and line numbers so you can review what goes into the next model call.

**[Explore the interactive example ↗](https://ahmetemredev.github.io/EvidenceLink/)**

This repository hosts a public walkthrough of a private API. The example runs in your browser with two fixed Python files. It accepts no uploads, needs no credentials and calls no model.

## One question, two files

*What extra fee applies when a delivery address is remote?*

The answer depends on both the order and the rate calculation.

| Source | Evidence |
| --- | --- |
| `delivery.py` · lines 1, 11–14 | Pickup orders return zero. Other orders call the imported `delivery_rate` function. |
| `rates.py` · lines 1–8 | The calculation adds `REMOTE_FEE` for remote deliveries. Line 3 sets that amount to `250`. |

The excerpt leaves out address formatting, carrier references and unrelated insurance calculations. Switch to **Full files** to inspect the omitted lines.

## What changed in this example

| Token counter | Full files | Selected text | Reduction |
| --- | ---: | ---: | ---: |
| DeepSeek V4.1 Flash 1214 | 297 | 114 | 61.6% |
| cl100k_base | 274 | 104 | 62.0% |
| o200k_base | 273 | 103 | 62.3% |

These measurements cover the two tool results, including excerpt labels. They exclude the rest of the conversation, tool definitions, output, retries and cache discounts. They measure one example and do not predict an invoice or establish answer quality.

## Design choices

- **Keep source locations.** A developer can review an excerpt against the original lines.
- **Make uncertainty visible.** If a required source is missing, the API can decline to select a partial result.
- **Leave the model call to the client.** The application chooses whether to send the proposed input or retain the original files.

The selection engine and account infrastructure stay private. The public site contains only project information and the recorded example. Please keep private source code, credentials and personal data out of public issues.

Built by [Ahmet Emre](https://github.com/ahmetemredev).
