"""Write the scorer's files for the CredData-trajectory test set from an exported handoff folder.

creddata_export.py keeps the CredData Category as span.type. The scorer (metric-detection/evaluation) reads the five
gold types, so each span gets convert_creddata.gold_type(category) as span.type and keeps the Category as
span.category. Sessions are copied as they are. Only a test-split handoff is accepted.

The handoff's excluded_test.jsonl (occurrences of a planted value whose slot is no longer gold) is appended to the
gold file as rows with "excluded": "<reason>" and the span_ids after the item's gold spans. Such a row is not gold:
the scorer leaves its span out (unmasked is not a miss, masked is not a false positive).

reviews/CredData-trajectory.jsonl adds gold the handoff does not have: a manual verdict (reviews/README.md format, one
row per place) on a credential-slot value of a line CredData did not label. A `credential` row becomes a gold row after
the excluded rows, with "review": "manual"; the value at `where` must match its sha256 and must not already be gold.

  python3 metric-detection/scripts/creddata_eval_set.py --handoff runs/creddata-trajectory-handoff/test-v1
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil

from convert_creddata import gold_type

BASE = Path(__file__).resolve().parents[1]
NAME = "from_CredData-trajectory"
REVIEWS = BASE / "reviews" / "CredData-trajectory.jsonl"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--handoff", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=BASE, help="folder holding data_test/ and data_answer/")
    args = parser.parse_args()
    manifest = json.loads((args.handoff / "manifest.json").read_text())
    if manifest["split"] != "test" or manifest["variants_per_session"]:
        parser.error("the evaluation set is the recorded test split only")
    sessions, gold = args.out / "data_test" / f"sessions_{NAME}.jsonl", args.out / "data_answer" / f"gold_{NAME}.jsonl"
    for path in (sessions, gold):
        path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.handoff / "sessions_test.jsonl", sessions)
    types, next_id, excluded, reviewed = Counter(), Counter(), 0, 0
    places = set()
    with (args.handoff / "gold_test.jsonl").open(encoding="utf-8") as source, gold.open("w", encoding="utf-8") as out:
        for line in source:
            row = json.loads(line)
            category = row["span"]["type"]
            row["span"] = {**row["span"], "type": gold_type(category, ""), "category": category}
            types[row["span"]["type"]] += 1
            key = (row["session_id"], row["item_id"])
            next_id[key] = max(next_id[key], row["span_id"] + 1)
            places.add((row["session_id"], row["item_id"], row["span"]["start"], row["span"]["end"]))
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
        left_out = args.handoff / "excluded_test.jsonl"
        for line in left_out.read_text(encoding="utf-8").splitlines() if left_out.is_file() else ():
            row = json.loads(line)
            key = (row["session_id"], row["item_id"])
            out.write(json.dumps({"session_id": row["session_id"], "item_id": row["item_id"], "span_id": next_id[key],
                                  "span": {"start": row["start"], "end": row["end"], "type": gold_type(row["type"], ""),
                                           "category": row["type"]},
                                  "excluded": row["reason"]}, ensure_ascii=False) + "\n")
            next_id[key] += 1
            excluded += 1
        texts = {}
        for line in sessions.read_text(encoding="utf-8").splitlines():
            session = json.loads(line)
            texts.update(((session["session_id"], item["item_id"]), item["text"]) for item in session["items"])
        for line in REVIEWS.read_text(encoding="utf-8").splitlines() if REVIEWS.is_file() else ():
            row = json.loads(line)
            if row["verdict"] != "credential":
                continue
            session_id, item_id, start, end = row["where"]
            value = texts[(session_id, item_id)][start:end]
            if hashlib.sha256(value.encode()).hexdigest() != row["sha256"] or (session_id, item_id, start, end) in places:
                raise SystemExit(f"review {row['where']}: the value moved or is already gold; review it again")
            key = (session_id, item_id)
            out.write(json.dumps({"session_id": session_id, "item_id": item_id, "span_id": next_id[key],
                                  "span": {"start": start, "end": end, "type": gold_type(row["category"], ""),
                                           "category": row["category"]},
                                  "review": row["reviewed_by"]}, ensure_ascii=False) + "\n")
            next_id[key] += 1
            types[gold_type(row["category"], "")] += 1
            reviewed += 1
    print(json.dumps({"sessions": str(sessions), "gold": str(gold), "session_count": manifest["sessions"],
                      "gold_spans": sum(types.values()), "by_type": dict(sorted(types.items())),
                      "excluded_spans": excluded, "reviewed_spans": reviewed}, ensure_ascii=False))


if __name__ == "__main__":
    main()
