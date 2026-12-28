"""Reproduce a synthetic CSV regression with the Python standard library.

No files, packages, credentials, services, or models are required.
The check exercises the example export function, not the hosted API.
"""
from itertools import product


def export_ids(rows, page_size=1):
    overdue = sorted(row["id"] for row in rows if row["state"] == "overdue")
    return overdue[:page_size]


def main():
    total = filtered = complete = 0
    omissions = []
    for flags in product((True, False), repeat=3):
        rows = [
            {"id": label, "state": "overdue" if flag else "paid"}
            for label, flag in zip("ABC", flags)
        ]
        expected = sorted(r["id"] for r in rows if r["state"] == "overdue")
        for size in (1, 2, 3):
            actual = export_ids(rows, size)
            total += 1
            filtered += all(label in expected for label in actual)
            complete += sorted(actual) == expected
            if sorted(actual) != expected:
                missing = "".join(label for label in expected if label not in actual)
                omissions.append(("".join(expected), size, "".join(actual), missing))
    print("Due  Size  Exported  Missing")
    for due, size, actual, missing in omissions:
        print(f"{due:<4} {size:>4}  {actual:<8}  {missing}")
    print(f"Filter passed: {filtered}/{total}. Complete: {complete}/{total}.")
    if (total, filtered, complete) != (24, 24, 19):
        raise SystemExit("Different from the recorded result.")


if __name__ == "__main__":
    main()
