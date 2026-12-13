"""Fault-injection experiment using real SQLite checkpoints and an inert model."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile

from .benchmark import CASES
from .domain import Decision, KINDS
from .model import FixtureModel
from .store import Conflict, Store


def trial(path):
    adapter = FixtureModel()
    store = Store(path)
    case_id = store.create(CASES[0][2], adapter.label)["id"]
    store.advance(case_id, adapter, "extract")

    class InterruptedReview(FixtureModel):
        def review(self, *_):
            raise TimeoutError

    failed = store.advance(case_id, InterruptedReview(), "review")
    resumed = Store(path)
    ready = resumed.advance(case_id, adapter, "review")

    def decide(action):
        try:
            return resumed.decide(case_id, Decision(action=action, note=action, verified=list(KINDS) if action == "approve" else []))["stage"]
        except Conflict:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as workers:
        outcomes = list(workers.map(decide, ("approve", "reject")))
    final = resumed.get(case_id)
    events = [record["event"] for record in final["events"]]
    return {
        "retry_at_review": failed["stage"] == "review" and failed["failures"] == 1,
        "checkpoint_preserved": failed["findings"] == ready["findings"]
        and events.count("Evidence checkpoint saved") == 1,
        "ready_after_retry": ready["stage"] == "ready",
        "one_terminal_decision": outcomes.count("conflict") == 1
        and sum(event.startswith("Operator ") for event in events) == 1,
    }


def run(output, trials):
    with tempfile.TemporaryDirectory() as tmp:
        rows = [trial(Path(tmp) / f"{i}.sqlite") for i in range(trials)]
    summary = {key: sum(row[key] for row in rows) for key in rows[0]}
    output.write_text(json.dumps({"trials": trials, "passed": summary, "runs": rows}, indent=2) + "\n")
    if any(count != trials for count in summary.values()):
        raise SystemExit("One or more recovery invariants failed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--trials", type=int, choices=range(1, 1001), metavar="1..1000", default=100)
    args = parser.parse_args()
    run(args.output, args.trials)
