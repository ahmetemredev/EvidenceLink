# SPDX-License-Identifier: MIT
"""Standard-library tests. No network, workspace key or account needed."""
import hashlib
import json
import os
from pathlib import Path
import sys
import unittest
from copy import deepcopy
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from evidence_link import EvidenceLink, EvidenceError, verify_optimization

DUMMY = "el_test_" + ("z" * 43)
PATH = "/v1/prepare"
CALL = "call_" + "2" * 32
REF = "req_" + "0" * 32
SAMPLE = json.loads((ROOT / "examples/prepare.json").read_text(encoding="utf-8"))


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


class ReplyStub:
    def __init__(self, status, data, headers=None):
        self.status, self.data, self.headers = status, data, headers or {}

    def getheader(self, name, default=None):
        return self.headers.get(name, default)

    def read(self):
        return json.dumps(self.data).encode()


class Transport:
    def __init__(self):
        self.requests, self.queue = [], []

    def connection(self, host, port, timeout):
        assert host == "pilot.evidencelink.dev"
        assert port in (None, 443)
        return self

    def request(self, method, path, body, headers):
        self.requests.append((method, path, body, headers.copy()))

    def getresponse(self):
        return self.queue.pop(0)

    def close(self):
        pass


class ClientTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        self.transport = Transport()
        connections = patch("http.client.HTTPSConnection", self.transport.connection)
        connections.start()
        self.addCleanup(connections.stop)
        self.client = EvidenceLink(api_key=DUMMY, attempts=2)
        self.success = ReplyStub(200, {"ok": True}, {
            "X-Quota-Remaining": "999", "X-Call-ID": CALL, "X-Request-ID": REF})

    def test_official_origin(self):
        for url in ("http://pilot.evidencelink.dev", "https://example.invalid",
                    "https://pilot.evidencelink.dev/path"):
            with self.assertRaises(ValueError):
                EvidenceLink(base_url=url, api_key=DUMMY)
        for n in (False, 2.0, 0, 4):
            with self.assertRaises(ValueError):
                EvidenceLink(api_key=DUMMY, attempts=n)
        self.assertFalse(self.transport.requests)

    def test_usage_has_no_body(self):
        self.transport.queue = [self.success]
        self.client.get()
        method, path, body, headers = self.transport.requests[0]
        self.assertEqual((method, path, body), ("GET", "/v1/usage", None))
        self.assertNotIn("Idempotency-Key", headers)
        self.assertEqual(headers["X-Evidence-Key"], DUMMY)

    @patch("evidence_link.time.sleep")
    def test_exact_retry(self, sleep):
        self.transport.queue = [ReplyStub(409, {"error":{"code":"in_progress"}}), self.success]
        reply = self.client.post("prepare", SAMPLE, idempotency_key="offline-retry")
        a, b = self.transport.requests
        self.assertEqual(a, b)
        self.assertEqual(a[:2], ("POST", PATH))
        self.assertEqual(json.loads(a[2]), SAMPLE)
        self.assertEqual(a[3]["Idempotency-Key"], "offline-retry")
        self.assertEqual((reply.remaining, reply.call_id, reply.request_id), (999, CALL, REF))
        sleep.assert_called_once()

    def test_not_redirected_or_retried(self):
        for status in (302, 409, 429):
            self.transport.queue = [ReplyStub(status, {"error":{"code":"conflict"}}, {
                "Retry-After":"9","Location":"https://example.invalid/"})]
            with self.assertRaises(EvidenceError) as caught:
                self.client.post("prepare", SAMPLE)
            self.assertEqual(caught.exception.status, status)
        self.assertEqual(len(self.transport.requests), 3)

    def test_error_and_header_safety(self):
        self.transport.queue = [ReplyStub(401, {"error":{"code":DUMMY}}, {"X-Request-ID":DUMMY}),
                                ReplyStub(200, {}, {"X-Call-ID":DUMMY,"X-Quota-Remaining":"bad"})]
        with self.assertRaises(EvidenceError) as caught:
            self.client.get()
        self.assertNotIn(DUMMY, str(caught.exception))
        safe = self.client.post("prepare", SAMPLE)
        self.assertIsNone(safe.call_id)
        self.assertIsNone(safe.remaining)

    def test_invalid_input_is_local(self):
        for value in ({1:"x","1":"y"}, {"value":float("nan")}, {"n":2**53}, {"bad":(1,2)}):
            with self.assertRaises(ValueError):
                self.client.post("prepare", value)
        for op, limit in [("estimate",8192), ("batch",65536), ("prepare",196608)]:
            with self.assertRaises(ValueError):
                self.client.post(op, {"a":"é" * (limit // 2)})
        self.assertFalse(self.transport.requests)

    def test_receipt_consistency(self):
        req = {"reads":[{"path":"a.txt","text":"abc"}],"counters":["demo"]}
        result = {"model_calls":0, "basis":"tool_result_content", "route":"optimized",
                  "request_sha256":sha(json.dumps(req,separators=(",",":"))),
                  "outputs":["a"], "decisions":["shorter"],
                  "evidence":[{"id":"a.txt","view":"excerpt","sha256":sha("abc"),
                               "output_sha256":sha("a")}],
                  "measurements":[{"counter":"demo","before":3,"after":1,"saved":2}]}
        self.assertTrue(verify_optimization(req, result))
        for key, field, value in [("outputs",None,"b"),("decisions",None,None),
                                  ("evidence","view",None),("measurements","counter","other"),
                                  ("measurements","saved",3)]:
            broken = deepcopy(result)
            if field is None:
                broken[key][0] = value
            else:
                broken[key][0][field] = value
            self.assertFalse(verify_optimization(req, broken))


if __name__ == "__main__":
    unittest.main()
