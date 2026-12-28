# SPDX-License-Identifier: MIT
"""Evidence Link API client. Python 3.10+, standard library only. Server use only."""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import ssl
import time
import uuid
from dataclasses import dataclass
from urllib.parse import urlsplit
from urllib.request import getproxies, proxy_bypass

_WRITES = {
    "optimize",
    "batch",
    "context",
    "prepare",
    "read",
    "aggregate",
    "lookup",
    "portfolio",
    "replay",
    "estimate",
    "plan",
}
_READS = {"prices", "usage", "activity"}


def _validate_json(value, depth=0):
    if depth > 80:
        raise ValueError("JSON is nested too deeply.")
    if value is None or type(value) in (bool, str):
        return
    if type(value) is int and abs(value) <= 9_007_199_254_740_991:
        return
    if type(value) is dict and all(type(key) is str for key in value):
        children = value.values()
    elif type(value) is list:
        children = value
    else:
        raise ValueError("Use plain JSON objects, arrays, strings, safe integers, booleans or null.")
    for child in children:
        _validate_json(child, depth + 1)


def _receipt_id(value, prefix):
    if isinstance(value, str) and re.fullmatch(prefix + r"_[0-9a-f]{32}", value):
        return value
    return None


class EvidenceError(Exception):
    """A safe summary. No request content, response body or credentials."""

    def __init__(self, status, code, request_id=None, retry_after=None, idempotency_key=None):
        self.status, self.code, self.request_id = status, code, request_id
        self.retry_after, self.idempotency_key = retry_after, idempotency_key
        super().__init__(f"Evidence Link {status} {code} (request {request_id or 'unavailable'})")


@dataclass(frozen=True, repr=False)
class Reply:
    data: dict
    request_id: str | None
    call_id: str | None
    remaining: int | None
    replayed: bool
    idempotency_key: str | None


def verify_optimization(request, result):
    """Check the receipt against the submitted JSON object and returned text.

    Use the original property order. These hashes check consistency under TLS.
    They cannot establish the relevance of an excerpt.
    """
    try:
        _validate_json(request)
        encoded = json.dumps(request, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        return _verify(encoded.encode(), result)
    except (TypeError, ValueError, OverflowError):
        return False


def _verify(body, result):
    def sha(text):
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    try:
        request = json.loads(body)
        reads = request["reads"]
        if (
            result["request_sha256"] != hashlib.sha256(body).hexdigest()
            or result["basis"] != "tool_result_content"
            or type(result["model_calls"]) is not int
            or result["model_calls"] != 0
            or not isinstance(reads, list)
            or not 1 <= len(reads) <= 8
            or any(
                type(result[f]) is not list or len(result[f]) != len(reads)
                for f in ("outputs", "decisions", "evidence")
            )
        ):
            return False
        shorter = "shorter" in result["decisions"]
        if result["route"] != ("optimized" if shorter else "original"):
            return False
        for i, row in enumerate(reads):
            evidence, text, decision = (result[f][i] for f in ("evidence", "outputs", "decisions"))
            if (
                not isinstance(decision, str) or not decision.strip()
                or not isinstance(evidence["view"], str) or not evidence["view"].strip()
                or not isinstance(text, str)
                or not text
                or row["path"] != evidence["id"]
                or sha(row["text"]) != evidence["sha256"]
                or sha(text) != evidence["output_sha256"]
                or (text != row["text"]) != (decision == "shorter")
                or (evidence["view"] == "full") != (decision != "shorter")
            ):
                return False
        metrics = result["measurements"]
        if not isinstance(metrics, list) or not 1 <= len(metrics) <= 3:
            return False
        names = [entry["counter"] for entry in metrics]
        if not all(isinstance(name, str) and name.strip() for name in names):
            return False
        if len(set(names)) != len(names) or names != request.get("counters", names):
            return False
        for entry in metrics:
            a, b, s = (entry[k] for k in ("before", "after", "saved"))
            if not (
                all(type(n) is int for n in (a, b, s))
                and a >= b > 0
                and s == a - b
                and (s > 0) == shorter
            ):
                return False
        return True
    except (ValueError, TypeError, KeyError, IndexError, AttributeError):
        return False


def _verify_batch(body, result):
    try:
        items = json.loads(body)["items"]
        responses = result["items"]
        if (
            result["request_sha256"] != hashlib.sha256(body).hexdigest()
            or result["basis"] != "tool_result_content"
            or type(result["model_calls"]) is not int
            or result["model_calls"] != 0
            or not isinstance(items, list)
            or not isinstance(responses, list)
            or not 2 <= len(items) == len(responses) <= 4
            or not all(verify_optimization(q, r) for q, r in zip(items, responses))
        ):
            return False
        totals = result["measurements"]
        names = [m["counter"] for m in totals]
        if any([m["counter"] for m in r["measurements"]] != names for r in responses):
            return False
        for i, m in enumerate(totals):
            for key in ("before", "after", "saved"):
                if type(m[key]) is not int or m[key] != sum(
                    r["measurements"][i][key] for r in responses
                ):
                    return False
        return True
    except (ValueError, TypeError, KeyError, IndexError, AttributeError):
        return False


class EvidenceLink:
    def __init__(self, base_url=None, api_key=None, *, timeout=70, attempts=2):
        raw = base_url or os.getenv("EVIDENCE_LINK_BASE_URL", "https://pilot.evidencelink.dev")
        url = urlsplit(raw)
        key = api_key or os.getenv("EVIDENCE_LINK_API_KEY", "")
        match = re.fullmatch(r"el_test_[a-zA-Z0-9_-]{43}", key)
        if not match:
            raise ValueError("Set EVIDENCE_LINK_API_KEY to an active workspace key.")
        if raw not in ("https://pilot.evidencelink.dev", "https://pilot.evidencelink.dev/"):
            raise ValueError("Only the Evidence Link pilot HTTPS origin is supported.")
        if (type(attempts) is not int or attempts not in (1, 2, 3)
                or type(timeout) not in (int, float) or not 0 < timeout <= 120):
            raise ValueError("Use 1 to 3 attempts and a timeout between 0 and 120 seconds.")
        self._factory = http.client.HTTPSConnection
        proxy = getproxies().get("https") if not proxy_bypass(url.hostname) else None
        self._proxy = urlsplit(proxy) if proxy else None
        if self._proxy and (self._proxy.scheme != "http" or not self._proxy.hostname or self._proxy.username is not None
                            or self._proxy.password is not None or self._proxy.path not in ("", "/")
                            or self._proxy.query or self._proxy.fragment):
            raise ValueError("This client supports an HTTP CONNECT proxy without user credentials.")
        self._host, self._port, self._key = url.hostname, url.port, key
        self._timeout, self._attempts = timeout, attempts

    def get(self, operation="usage"):
        if operation not in _READS:
            raise ValueError("Unknown read operation")
        return self._call(operation, None, None)

    def post(self, operation, data, *, idempotency_key=None):
        if operation not in _WRITES or not isinstance(data, dict):
            raise ValueError("Provide a supported operation and a JSON object.")
        ident = str(uuid.uuid4()) if idempotency_key is None else idempotency_key
        if not isinstance(ident, str) or not re.fullmatch(r"[a-zA-Z0-9._-]{8,100}", ident):
            raise ValueError("Invalid idempotency key")
        _validate_json(data)
        body = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
        if len(body) > {"estimate": 8192, "batch": 65536}.get(operation, 196_608):
            raise ValueError("Request too large")
        reply = self._call(operation, body, ident)
        verify = {"optimize": _verify, "batch": _verify_batch}.get(operation)
        if verify and not verify(body, reply.data):
            raise EvidenceError(502, "invalid_receipt", reply.request_id, idempotency_key=ident)
        return reply

    def _call(self, operation, body, ident):
        headers = {
            "X-Evidence-Key": self._key,
            "Accept": "application/json",
            "User-Agent": "evidencelink-python/1.2",
        }
        if body is not None:
            headers.update({"Content-Type": "application/json", "Idempotency-Key": ident})
        for attempt in range(self._attempts):
            if self._proxy:
                conn = self._factory(self._proxy.hostname, self._proxy.port or 80, timeout=self._timeout)
                conn.set_tunnel(self._host, self._port or 443)
            else:
                conn = self._factory(self._host, self._port, timeout=self._timeout)
            try:
                conn.request("GET" if body is None else "POST", "/v1/" + operation, body, headers)
                r = conn.getresponse()
                ref = _receipt_id(r.getheader("X-Request-ID"), "req")
                wait = r.getheader("Retry-After", "")
                delay = int(wait) if re.fullmatch(r"\d{1,8}", wait) else None
                try:
                    obj = json.loads(r.read())
                except ValueError:
                    obj = None
                if r.status == 200 and isinstance(obj, dict):
                    quota = r.getheader("X-Quota-Remaining")
                    return Reply(
                        obj,
                        ref,
                        _receipt_id(r.getheader("X-Call-ID"), "call"),
                        int(quota) if isinstance(quota, str) and re.fullmatch("[0-9]{1,8}", quota) else None,
                        r.getheader("Idempotency-Replayed") == "true",
                        ident,
                    )
                reason = obj.get("error") if isinstance(obj, dict) else None
                code = reason.get("code") if isinstance(reason, dict) else None
                if (not isinstance(code, str) or not re.fullmatch("[a-z][a-z0-9_]{0,39}", code)
                        or code.startswith(("el_test_", "el_live_"))):
                    code = "unexpected_response"
                error = EvidenceError(r.status, code, ref, delay, ident)
                retry = r.status in (408, 429, 502, 503, 504) or (
                    r.status == 409 and code == "in_progress"
                )
            except ssl.SSLError:
                raise EvidenceError(0, "tls_error", idempotency_key=ident) from None
            except (OSError, http.client.HTTPException):
                error = EvidenceError(0, "connection_failed", idempotency_key=ident)
                retry = True
            finally:
                conn.close()
            pause = error.retry_after if error.retry_after is not None else 0.5 * 2**attempt
            if not retry or pause > 5 or attempt + 1 == self._attempts:
                raise error
            time.sleep(max(0.25, pause))
