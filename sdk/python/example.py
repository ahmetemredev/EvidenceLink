# SPDX-License-Identifier: MIT
"""Run the fixed example or check the connection without using a POST."""

import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence_link import EvidenceError, EvidenceLink  # noqa: E402

HELP = {
    401: "Check the key, workspace and end date. Use the HTTPS address from Docs.",
    402: "The allowance is used. No additional charge. Keep your original input.",
    403: "Access changed. Sign in again or contact support.",
    429: "Wait for the next rate window and try again.",
}


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        print(
            "Usage: python3 -I python/example.py [--check]. Set EVIDENCE_LINK_API_KEY privately.",
            file=sys.stderr,
        )
        return 2
    try:
        api = EvidenceLink()
        if sys.argv[1:]:
            info = api.get("usage").data
            if not all(
                type(info[k]) is int and info[k] >= 0 for k in ("remaining", "limit", "rpm")
            ):
                raise ValueError
            print("Access verified. No POST sent.")
            print("Calls remaining", info["remaining"], "of", info["limit"])
            print("Requests per minute", info["rpm"])
            return 0
        sample = Path(__file__).resolve().parents[1] / "examples" / "prepare.json"
        receipt = api.post("prepare", json.loads(sample.read_text(encoding="utf-8")))
        entry = receipt.data["measurements"][0]
        if (entry["before"], entry["after"], receipt.data["model_calls"]) != (297, 114, 0):
            print(
                "Unexpected sample result. Review the call in Overview before retrying.",
                file=sys.stderr,
            )
            return 1
        print("Call", receipt.call_id)
        print("Token counts", entry["before"], "to", entry["after"], "on the first counter")
        print("Calls remaining", receipt.remaining)
        return 0
    except EvidenceError as exc:
        print(
            HELP.get(
                exc.status, "Check HTTPS and service status. Inspect Overview before retrying."
            ),
            file=sys.stderr,
        )
        if isinstance(exc.request_id, str) and re.fullmatch(r"req_[0-9a-f]{32}", exc.request_id):
            print("Support reference", exc.request_id, file=sys.stderr)
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        print(
            "Check EVIDENCE_LINK_BASE_URL, EVIDENCE_LINK_API_KEY and the extracted starter files.",
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
