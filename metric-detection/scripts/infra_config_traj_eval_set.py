"""Write the scorer's files for the InfraConfig-trajectory test set from the handoff folder (test split only).

Sessions and gold are copied as they are: the handoff's span.type already is one of the five gold types, and its gold
sits in tool_input and tool_output items only (the scorer leaves tool_input out of every metric; no `instructions` gold
in test). Checks the counts of manifest.json and prints sha256 of the two files written.

  python3 metric-detection/scripts/infra_config_traj_eval_set.py \
      --handoff runs/infra-config-trajectory-handoff/v1 --out runs/infra-config-traj-eval/data
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

NAME = "from_infra-config-trajectory"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--handoff", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="folder that gets data_test/ and data_answer/")
    args = parser.parse_args()
    counts = json.loads((args.handoff / "manifest.json").read_text())["counts"]
    sessions, gold = args.out / "data_test" / f"sessions_{NAME}.jsonl", args.out / "data_answer" / f"gold_{NAME}.jsonl"
    for source, target in ((args.handoff / "sessions_test.jsonl", sessions), (args.handoff / "gold_test.jsonl", gold)):
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    n_sessions = sum(1 for _ in sessions.open(encoding="utf-8"))
    n_gold = sum(1 for _ in gold.open(encoding="utf-8"))
    if (n_sessions, n_gold) != (counts["test/sessions"], counts["test/gold_spans"]):
        raise SystemExit(f"counts differ from the manifest: {n_sessions} sessions, {n_gold} gold spans")
    print(json.dumps({"sessions": str(sessions), "gold": str(gold), "session_count": n_sessions, "gold_spans": n_gold,
                      "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (sessions, gold)}}))


if __name__ == "__main__":
    main()
