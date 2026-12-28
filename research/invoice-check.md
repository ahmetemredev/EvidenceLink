# The CSV passed. Where’s invoice B?

*An engineering note by [Ahmet Emre](https://github.com/ahmetemredev), who builds Evidence Link.*

[Change the invoices and page size in your browser](https://evidencelink.dev/research/invoices/) · [Compare the original with the returned text](https://evidencelink.dev/demo/#invoice)

Two invoices are overdue. One is paid. An export with a page size of one returns only invoice A. The test that checks every exported invoice is overdue still passes.

That’s a surprisingly easy mistake to make when testing a coding agent. A reviewer can see a real filter, quote it correctly, and still miss the bug a user cares about.

## A three-line reproduction

```python
def export_ids(rows, page_size=1):
    overdue = sorted(row["id"] for row in rows if row["state"] == "overdue")
    return overdue[:page_size]
```

The slice makes sense on a list screen. The CSV contract requires **all matching invoices**, even the ones on later pages.

There are eight ways to mark A, B and C as overdue or paid. With page sizes 1, 2 and 3 that gives 24 cases. These five have incomplete exports.

| Overdue | Page size | Exported | Missing |
|---|---:|---|---|
| A, B, C | 1 | A | B, C |
| A, B, C | 2 | A, B | C |
| A, B | 1 | A | B |
| A, C | 1 | A | C |
| B, C | 1 | B | C |

Run [the complete check](export_check.py) with Python 3 from the repository root. Read the short script first. It uses only the standard library and needs no account or network.

```sh
python3 -IB research/export_check.py
```

The weak check passes **24/24**. Comparing the sorted lists of expected and exported IDs passes **19/24**. Sorting both lists also catches repeated IDs. Comparing sets would miss duplicates.

## What survives a smaller input?

I put the function in a synthetic Python file alongside unrelated helpers. I asked which invoice was missing and which line explained it. Evidence Link returned the three lines above with a source marker. The original and excerpted functions produced identical results on all 24 cases, including the five failures.

| Counter | Original content | Returned content |
|---|---:|---:|
| DeepSeek V4.1 Flash 1214 | 170 | 47 |
| cl100k_base | 160 | 46 |
| o200k_base | 161 | 46 |

These are recorded counts for this one file, including the returned marker. They exclude the question, model framing, output and retries. The Python script reproduces the invoice behavior only. It does not call the API, recompute token counts or run a model. There is no accuracy or cost estimate here.

The more useful test comes next. Move the slicing into another function or put the export contract in a second document. If the context loses either, the three lines alone may be misleading. Keep the original available and make the downstream checks strong enough to catch a missing exception.

The scenario was inspired by the [Flow-Next documentation](https://github.com/gmickel/flow-next/blob/main/README.md). The invoices, code and measurements here are synthetic. This is not a bug report about Flow-Next.

[Inspect the Python and Node.js clients](../sdk/) · [Read the pilot data policy](https://pilot.evidencelink.dev/privacy)
