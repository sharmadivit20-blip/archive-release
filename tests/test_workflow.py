import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from archive_release.app import create_app
from archive_release.domain import Decision, EXACT_CLEAR, Findings, Packet, Review
from archive_release.model import FixtureModel
from archive_release.store import Conflict, Store


def packet():
    return Packet(title="Recital", sources=[{"kind": k, "text": v} for k, v in EXACT_CLEAR.items()])


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "review.sqlite"
        self.store = Store(self.path)
        self.model = FixtureModel()
        self.case_id = self.store.create(packet(), self.model.label)["id"]

    def test_checkpoint_and_idempotent_approval(self):
        self.assertEqual(self.store.advance(self.case_id, self.model)["stage"], "review")
        restarted = Store(self.path)
        self.assertEqual(restarted.advance(self.case_id, self.model)["stage"], "ready")
        approval = Decision(action="approve", note="Reviewed sources.", verified=list(EXACT_CLEAR))
        self.assertEqual(restarted.decide(self.case_id, approval)["stage"], "approved")
        events = restarted.get(self.case_id)["events"]
        restarted.decide(self.case_id, approval)
        self.assertEqual(restarted.get(self.case_id)["events"], events)
        with self.assertRaises(Conflict):
            restarted.decide(self.case_id, Decision(action="reject", note="Late"))

    def test_concurrent_decisions_commit_once(self):
        self.store.advance(self.case_id, self.model)
        self.store.advance(self.case_id, self.model)

        def decide(action):
            try:
                return self.store.decide(self.case_id, Decision(action=action, note=action, verified=list(EXACT_CLEAR) if action == "approve" else []))["stage"]
            except Conflict:
                return "conflict"

        with ThreadPoolExecutor(2) as executor:
            outcomes = list(executor.map(decide, ("approve", "reject")))
        self.assertEqual(outcomes.count("conflict"), 1)
        self.assertIn(self.store.get(self.case_id)["stage"], ("approved", "rejected"))

    def test_reviewer_cannot_override_missing_evidence(self):
        class Optimist(FixtureModel):
            def review(self, *_):
                return Review(verdict="recommend", reason="Proceed.")

        sparse = Packet(title="Missing rights", sources=packet().sources[:1])
        case = self.store.create(sparse, self.model.label)["id"]
        self.store.advance(case, Optimist())
        self.assertEqual(self.store.advance(case, Optimist())["stage"], "held")
        with self.assertRaises(Conflict):
            self.store.decide(case, Decision(action="approve", note="Try bypass", verified=list(EXACT_CLEAR)))
        self.assertEqual(self.store.decide(case, Decision(action="reject", note="Return"))["stage"], "rejected")

    def test_invalid_citation_stays_retryable(self):
        class Ungrounded(FixtureModel):
            def extract(self, _):
                return Findings(findings=[
                    {"kind": kind, "signal": "clear", "quote": "Made up."} for kind in EXACT_CLEAR
                ])

        with self.assertLogs("archive_release.store", level="WARNING") as logs:
            failed = self.store.advance(self.case_id, Ungrounded())
        self.assertIn("extract (ValueError)", logs.output[0])
        self.assertNotIn("Made up.", logs.output[0])
        self.assertEqual((failed["stage"], failed["failures"]), ("extract", 1))
        self.assertIsNone(failed["findings"])
        self.assertEqual(self.store.advance(self.case_id, self.model)["stage"], "review")

    def test_timeout_retries_review_without_extraction(self):
        class Timeout(FixtureModel):
            def extract(self, _):
                raise AssertionError("Extraction already saved")

            def review(self, *_):
                raise TimeoutError

        self.store.advance(self.case_id, self.model)
        failed = self.store.advance(self.case_id, Timeout())
        self.assertEqual(failed["stage"], "review")
        self.assertIsNotNone(failed["findings"])
        self.assertEqual(Store(self.path).advance(self.case_id, self.model)["stage"], "ready")

    def test_expired_worker_cannot_overwrite_new_attempt(self):
        entered = threading.Event()
        finish = threading.Event()

        class Slow(FixtureModel):
            def extract(self, value):
                entered.set()
                if not finish.wait(5):
                    raise TimeoutError
                return super().extract(value)

        with ThreadPoolExecutor(1) as executor:
            future = executor.submit(self.store.advance, self.case_id, Slow())
            try:
                self.assertTrue(entered.wait(5))
                with self.assertRaises(Conflict):
                    self.store.advance(self.case_id, self.model)
                with sqlite3.connect(self.path) as db:
                    db.execute("UPDATE cases SET lease_until=0 WHERE id=?", (self.case_id,))
                self.assertEqual(self.store.advance(self.case_id, self.model)["stage"], "review")
            finally:
                finish.set()
            with self.assertRaises(Conflict):
                future.result(5)

    def test_replayed_extraction_request_cannot_start_review(self):
        client = TestClient(create_app(self.path), base_url="http://127.0.0.1")
        route = f"/api/cases/{self.case_id}/advance"
        headers = {"X-Archive-Action": "1"}
        premature = client.post(route, json={"stage": "review"}, headers=headers)
        self.assertEqual(premature.status_code, 409)
        first = client.post(route, json={"stage": "extract"}, headers=headers).json()
        replay = client.post(route, json={"stage": "extract"}, headers=headers).json()
        self.assertEqual(first["stage"], "review")
        self.assertEqual(first, replay)
        final = client.post(route, json={"stage": "review"}, headers=headers).json()
        self.assertEqual(final["stage"], "ready")
        incomplete = client.post(f"/api/cases/{self.case_id}/decision", headers=headers,
                                 json={"action": "approve", "note": "Missing attestations"})
        self.assertEqual(incomplete.status_code, 422)
        self.assertEqual(self.store.get(self.case_id)["stage"], "ready")

    def test_local_http_and_body_controls(self):
        client = TestClient(create_app(self.path), base_url="http://127.0.0.1")
        self.assertEqual(client.get("/").status_code, 200)
        request = {"X-Archive-Action": "1"}
        self.assertEqual(client.get("/api/cases", headers={"Host": "example.org"}).status_code, 400)
        self.assertEqual(client.post("/api/cases", json=packet().model_dump()).status_code, 403)
        self.assertEqual(client.post("/api/cases", json=packet().model_dump(),
                                     headers={**request, "Origin": "https://example.org"}).status_code, 403)
        response = client.post("/api/cases", json=packet().model_dump(), headers=request)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(client.post("/api/cases", content="x" * 36001, headers={
            **request, "Content-Type": "application/json"}).status_code, 413)
        self.assertEqual(client.post("/api/cases", json={"title":"no"}, headers=request).status_code, 422)
        self.assertEqual(client.get("/api/cases/missing").status_code, 404)


if __name__ == "__main__":
    unittest.main()
