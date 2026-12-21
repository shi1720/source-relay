"""Exercise 12 labeled synthetic requests and a versioned policy replay."""

import argparse
import json
from pathlib import Path

from relay import Relay

ROOT = Path(__file__).resolve().parent


def verify_audit(relay, report):
    audit = relay.audit(report["id"])
    turns = audit.pop("recorded_turns")
    assert audit == report
    assert [turn["agent"] for turn in turns] == ["Intake", "Policy", "Review"]
    assert len({turn["message_id"] for turn in turns}) == 3
    assert all(turn["message_id"] and turn["recorded_at"] for turn in turns)
    assert turns[0]["input"] == report["case"]["message"]
    assert json.loads(turns[-1]["output"]) == report["decision"]
    assert turns[-1]["prior_run"] == report["prior_run"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ".runtime" / "benchmark.json")
    args = parser.parse_args()
    relay = Relay()
    if "birch-r2.md" in relay.state["documents"]:
        raise SystemExit("Use a fresh Source Relay state directory to rerun revision 1 → 2.")
    relay.seed()
    cases = json.loads((ROOT / "fixtures.json").read_text())
    results = []
    first = None
    for case in cases:
        report = relay.run(case)
        decision = report["decision"]
        assert relay.get(report["id"]) == report
        assert len({step["conversation_id"] for step in report["steps"]}) == 3
        verify_audit(relay, report)
        if first is None:
            first = report
        outcome = {"case": case["id"], "expected": case["expected"], "actual": decision["action"],
                   "matched": decision["action"] == case["expected"],
                   "prompt_tokens": report["steps"][0]["tokens"]}
        results.append(outcome)
        print(json.dumps(outcome), flush=True)
    if first["decision"]["action"] != "extend_hold":
        raise SystemExit("The correction fixture was not classified as a hold extension.")
    relay.seed(correction=True)
    replay = relay.replay(first["id"])
    verify_audit(relay, replay)
    verify_audit(relay, first)
    change = {"prior_revision": first["decision"]["revision"], "prior_days": first["decision"]["days"],
              "replay_revision": replay["decision"]["revision"], "replay_days": replay["decision"]["days"],
              "trace_linked": replay["prior_run"] == first["id"],
              "decision_unchanged_in_prior_snapshot": relay.get(first["id"]) == first}
    print(json.dumps(change), flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"cases": results, "correction": change}, indent=2) + "\n")
    assert all(result["matched"] for result in results)
    assert change == {"prior_revision": 1, "prior_days": 3, "replay_revision": 2, "replay_days": 5,
                      "trace_linked": True, "decision_unchanged_in_prior_snapshot": True}


if __name__ == "__main__":
    main()
