"""Recoverable workflow with SQLite checkpoints and atomic decisions."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import logging
import sqlite3
import time
import uuid

from .domain import KINDS, Decision, Findings, Packet, Review


logger = logging.getLogger(__name__)


class Conflict(Exception):
    pass


class Store:
    def __init__(self, path):
        self.path = path
        with self.connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS cases (
                    id TEXT PRIMARY KEY, packet TEXT NOT NULL, model TEXT NOT NULL,
                    stage TEXT NOT NULL DEFAULT 'extract', findings TEXT, review TEXT,
                    decision TEXT, lease TEXT, lease_until REAL, failures INTEGER DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS events (
                    seq INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id),
                    at TEXT NOT NULL, event TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS events_by_case ON events(case_id, seq);
            """)

    @contextmanager
    def connection(self, write=False):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            if write:
                db.execute("BEGIN IMMEDIATE")
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _event(db, case_id, event):
        db.execute("INSERT INTO events(case_id, at, event) VALUES (?, ?, ?)",
                   (case_id, datetime.now(timezone.utc).isoformat(), event))

    def create(self, packet, model):
        case_id = uuid.uuid4().hex
        with self.connection(write=True) as db:
            db.execute("INSERT INTO cases(id, packet, model) VALUES (?, ?, ?)",
                       (case_id, packet.model_dump_json(), model))
            self._event(db, case_id, "Packet ingested")
        return self.get(case_id)

    def list(self):
        with self.connection() as db:
            return [dict(id=row["id"], title=json.loads(row["packet"])["title"],
                         stage=row["stage"], model=row["model"]) for row in db.execute(
                "SELECT id, packet, stage, model FROM cases ORDER BY rowid DESC LIMIT 50"
            )]

    def get(self, case_id):
        with self.connection() as db:
            db.execute("BEGIN")
            row = db.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
            if row is None:
                raise KeyError(case_id)
            record = {key: row[key] for key in ("id", "model", "stage", "failures")}
            for key in ("packet", "findings", "review", "decision"):
                record[key] = json.loads(row[key]) if row[key] is not None else None
            record["events"] = [dict(event) for event in db.execute(
                "SELECT at, event FROM events WHERE case_id=? ORDER BY seq", (case_id,)
            )]
        return record

    def _claim(self, case_id, model, expected_stage):
        with self.connection(write=True) as db:
            row = db.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
            if row is None:
                raise KeyError(case_id)
            if expected_stage is not None and row["stage"] != expected_stage:
                if row["stage"] == "extract":
                    raise Conflict("Evidence extraction must finish before review.")
                return None
            if row["stage"] not in ("extract", "review"):
                return None
            if row["model"] != model:
                raise Conflict("Use the model configuration recorded at intake.")
            if row["lease"] and row["lease_until"] > time.time():
                raise Conflict("This case already has a running stage.")
            token = uuid.uuid4().hex
            db.execute("UPDATE cases SET lease=?, lease_until=? WHERE id=?",
                       (token, time.time() + 90, case_id))
            started = "Extraction started" if row["stage"] == "extract" else "Review started"
            self._event(db, case_id, started)
            return row, token

    def advance(self, case_id, model, expected_stage=None):
        claimed = self._claim(case_id, model.label, expected_stage)
        if claimed is None:
            return self.get(case_id)
        row, token = claimed
        try:
            packet = Packet.model_validate_json(row["packet"])
            if row["stage"] == "extract":
                findings = model.extract(packet)
                sources = {source.kind: source.text for source in packet.sources}
                if {item.kind for item in findings.findings} != set(KINDS):
                    raise ValueError("Duplicate or missing categories.")
                for item in findings.findings:
                    if item.signal != "unknown" and (
                        not item.quote or item.quote not in sources.get(item.kind, "")
                    ):
                        raise ValueError("Ungrounded citation.")
                result = findings
                stage = "review"
                event = "Evidence checkpoint saved"
            else:
                findings = Findings.model_validate_json(row["findings"])
                result = model.review(packet, findings)
                if any(item.signal != "clear" for item in findings.findings):
                    result = Review(verdict="hold", reason="Release evidence is incomplete or flagged.")
                stage = "ready" if result.verdict == "recommend" else "held"
                event = "Review checkpoint saved"
        except Exception as error:
            logger.warning(
                "Case %s failed during %s (%s)",
                case_id, row["stage"], type(error).__name__,
            )
            with self.connection(write=True) as db:
                changed = db.execute(
                    """UPDATE cases SET failures=failures+1, lease=NULL, lease_until=NULL
                       WHERE id=? AND lease=?""", (case_id, token)
                ).rowcount
                if changed:
                    self._event(db, case_id, "Stage failed. Retry available.")
            return self.get(case_id)
        with self.connection(write=True) as db:
            column = "findings" if row["stage"] == "extract" else "review"
            changed = db.execute(
                f"""UPDATE cases SET {column}=?, stage=?, lease=NULL, lease_until=NULL
                    WHERE id=? AND lease=?""", (result.model_dump_json(), stage, case_id, token)
            ).rowcount
            if not changed:
                raise Conflict("A newer attempt owns this stage.")
            self._event(db, case_id, event)
        return self.get(case_id)

    def decide(self, case_id, decision: Decision):
        with self.connection(write=True) as db:
            row = db.execute("SELECT stage, decision FROM cases WHERE id=?", (case_id,)).fetchone()
            if row is None:
                raise KeyError(case_id)
            if row["decision"] != decision.model_dump_json():
                if row["stage"] not in ("ready", "held"):
                    raise Conflict("This case cannot accept a decision.")
                if decision.action == "approve" and row["stage"] != "ready":
                    raise Conflict("A held case cannot be approved.")
                stage = "approved" if decision.action == "approve" else "rejected"
                db.execute("UPDATE cases SET stage=?, decision=? WHERE id=?",
                           (stage, decision.model_dump_json(), case_id))
                self._event(db, case_id, f"Operator {stage} the case")
        return self.get(case_id)
