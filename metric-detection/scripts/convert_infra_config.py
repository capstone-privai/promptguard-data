"""Convert the infra-config source dataset (build_infra_config.py) into our session format, and split it.

Run from the repository root:
  python3 metric-detection/scripts/build_infra_config.py                 the raw files, if not built yet
  python3 metric-detection/scripts/convert_infra_config.py               sessions, gold, labels
  python3 metric-detection/scripts/convert_infra_config.py --split       also source_splits/infra-config-v1/
  python3 metric-detection/scripts/dataset_verify.py metric-detection/data_test/sessions_from_infra-config.jsonl \
      --infra-config metric-detection/infra-config/infra-config-v1

Synthetic data written for this repository: origin=authored, allowed_use=[rule_eval, ml_eval, ml_train].

Writes, under --out (default metric-detection/):
  data_test/sessions_from_infra-config.jsonl  one session per file, one tool_output item holding the whole file (as
                                              an agent sees it after reading it), meta.path is the file's path
  data_answer/gold_from_infra-config.jsonl    gold spans (same schema as gold.jsonl)
  labels_from_infra-config.jsonl              every labeled value with our verdict, part 1 section/item and part 2
                                              key/separator (no values)

Gold is what the generator labeled gold, checked again here with label_rules (LABELING.md): no gold value is a kind
"정답이 아닌 것" names, every span is normalized, a value whose format decides its type has that type. Another occurrence
of a gold value in the same file follows the propagation rule (label_rules.judge_occurrence): gold, or recorded as
identifier / not_propagated. Values are random, so this does not happen in v1; the code is here so a later
version with repeated values stays correct.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

from dataset_build import write_jsonl
from dataset_policy import ALLOWED_USE
from label_rules import (common_outside_slot, exclusion_kind, expected_type, is_common, judge_occurrence, normalize_span,
                         occurrences)

REPO_ROOT = Path(__file__).resolve().parents[2]
NAME = "infra-config"
VERSION = "infra-config-v1"
RAW = REPO_ROOT / "metric-detection" / "infra-config" / VERSION
SPLIT_DIR = REPO_ROOT / "metric-detection" / "source_splits" / VERSION
META_KEYS = ("part", "path", "format", "group_id", "section_no", "section", "section_group", "item_no", "item_anchor",
             "spec_line", "variant")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line]


class Invalid(ValueError):
    pass


def check_annotation(text: str, a: dict):
    """The annotation's span is the value it hashes, at the line and column it names."""
    value = text[a["start"]:a["end"]]
    if len(value) != a["length"] or sha(value.encode()) != a["value_sha256"]:
        raise Invalid(f"{a['session_id']} label {a['label_id']}: span text does not match its hash")
    line = text.count("\n", 0, a["start"]) + 1
    col = a["start"] - (text.rfind("\n", 0, a["start"]) + 1) + 1
    if (line, col) != (a["line"], a["column"]):
        raise Invalid(f"{a['session_id']} label {a['label_id']}: at {line}:{col}, annotated {a['line']}:{a['column']}")
    if a["gold"]:
        if normalize_span(text, a["start"], a["end"]) != (a["start"], a["end"]):
            raise Invalid(f"{a['session_id']} label {a['label_id']}: gold span is not normalized")
        if a["type"] != "PRIVATE_KEY":
            if why := exclusion_kind(text, a["start"], a["end"]):
                raise Invalid(f"{a['session_id']} label {a['label_id']}: gold value is {why} (LABELING.md)")
            if common_outside_slot(text, a["start"], a["end"]):
                raise Invalid(f"{a['session_id']} label {a['label_id']}: common value outside a credential position")
        if (want := expected_type(value)) and want != a["type"]:
            raise Invalid(f"{a['session_id']} label {a['label_id']}: type {a['type']}, its format says {want}")


def convert(raw: Path = RAW):
    """(sessions, gold, labels, stats) from the raw dataset folder."""
    manifest = json.loads((raw / "manifest.json").read_text())
    examples = read_jsonl(raw / "examples.jsonl")
    by_session = defaultdict(list)
    for a in read_jsonl(raw / "annotations.jsonl"):
        by_session[a["session_id"]].append(a)
    version = f"{VERSION}@{manifest['files_sha256'][:12]}"
    sessions, gold, labels, stats = [], [], [], Counter()
    for e in examples:
        sid = e["session_id"]
        text = (raw / "files" / sid / e["path"]).read_text(encoding="utf-8")
        anns = sorted(by_session.get(sid, []), key=lambda a: (a["start"], a["end"]))
        for a in anns:
            check_annotation(text, a)
        positive = [{"start": a["start"], "end": a["end"], "type": a["type"]} for a in anns if a["gold"]]
        extra = []
        for value, typ in sorted({(text[p["start"]:p["end"]], p["type"]) for p in positive}):
            common = is_common(value)
            for m in occurrences(text, value):
                if any(p["start"] <= m.start() and m.end() <= p["end"] for p in positive):
                    continue
                is_gold, kind, rule = judge_occurrence(text, m.start(), m.end(), common)
                if is_gold:
                    positive.append({"start": m.start(), "end": m.end(), "type": typ})
                    stats["gold_repeated_value"] += 1
                extra.append({"start": m.start(), "end": m.end(), "gold": is_gold, "kind": "repeated_value" if is_gold else kind})
        positive.sort(key=lambda p: (p["start"], p["end"]))
        for (a, b) in zip(positive, positive[1:]):
            if b["start"] < a["end"]:
                raise Invalid(f"{sid}: overlapping gold spans at {b['start']}")
        for n, p in enumerate(positive):
            gold.append({"session_id": sid, "item_id": 0, "span_id": n, "span": p})
        for a in anns:
            row = {"session_id": sid, "item_id": 0, "start": a["start"], "end": a["end"], "gold": a["gold"], "kind": a["kind"],
                   **({"type": a["type"]} if a["gold"] else {}), "value_kind": a["value_kind"], "part": a["part"]}
            if a["part"] == 1:
                row.update(section_no=a["section_no"], item_no=a["item_no"])
            else:
                row.update(format=e["format"], key=a["key"], separator=a["separator"], role=a["role"], pair_value_kind=a["pair_value_kind"])
            labels.append(row)
            stats[f"part{a['part']}_{'gold' if a['gold'] else a['kind']}"] += 1
        for x in extra:
            labels.append({"session_id": sid, "item_id": 0, **x, "part": e["part"]})
        sessions.append({"session_id": sid,
                         "items": [{"item_id": 0, "turn_id": "t0", "channel": "tool_output", "text": text}],
                         "meta": {"dataset_version": version, "source": NAME, "origin": "authored",
                                  "allowed_use": ALLOWED_USE["authored"],
                                  **{k: e[k] for k in META_KEYS if k in e},
                                  "generator": "metric-detection/scripts/build_infra_config.py",
                                  "spec_sha256": manifest["spec"]["sha256"]}})
        stats[f"part{e['part']}_sessions"] += 1
        stats[f"part{e['part']}_sessions_with_gold"] += bool(positive)
    return sessions, gold, labels, stats


def make_split(sessions: list[dict], gold: list[dict], test_share: float = 0.2, seed: str = VERSION) -> dict[str, bytes]:
    """Groups (meta.group_id: one spec item in part 1, one file format in part 2) to train or test, per part: groups in
    a seeded order go to test while they fit the part's share both of the sessions with gold and of all sessions (so
    items without any gold reach the test side too). Every session of a group follows its group, so the five
    examples of an item never straddle the split."""
    with_gold = {g["session_id"] for g in gold}
    members, size, part_of, section_of = defaultdict(list), Counter(), {}, {}
    for s in sessions:
        g = s["meta"]["group_id"]
        members[g].append(s["session_id"])
        size[g] += s["session_id"] in with_gold
        part_of[g] = s["meta"]["part"]
        section_of[g] = s["meta"].get("section")
    test = set()
    for part in sorted(set(part_of.values())):
        groups = [g for g in members if part_of[g] == part]
        want_gold = test_share * sum(size[g] for g in groups)
        want_all = test_share * sum(len(members[g]) for g in groups)
        took_gold = took_all = 0
        for g in sorted(groups, key=lambda g: sha(f"{seed}:{g}".encode())):
            if took_gold + size[g] <= want_gold and took_all + len(members[g]) <= want_all:
                test.add(g)
                took_gold += size[g]
                took_all += len(members[g])
    rows = [{"group_id": g, "part": part_of[g], **({"section": section_of[g]} if section_of[g] else {}),
             "split": "test" if g in test else "train", "examples": len(members[g]), "examples_with_gold": size[g]}
            for g in sorted(members)]
    files = {name + ".txt": ("\n".join(sorted(sid for g in members if (g in test) == (name == "test") for sid in members[g])) + "\n").encode()
             for name in ("train", "test")}
    files["groups.jsonl"] = b"".join((json.dumps(r, ensure_ascii=False) + "\n").encode() for r in rows)
    count = lambda split, part, key: sum(r[key] for r in rows if r["split"] == split and r["part"] == part)  # noqa: E731
    sessions_blob = "".join(json.dumps(s, ensure_ascii=False) + "\n" for s in sessions).encode()
    gold_blob = "".join(json.dumps(g, ensure_ascii=False) + "\n" for g in gold).encode()
    files["manifest.json"] = (json.dumps({
        "version": VERSION, "assignment_unit": "part 1: one spec item (its 5 examples); part 2: one file format (its files)",
        "seed": seed, "test_share_target": test_share, "per_part": True,
        "inputs": {"sessions": sha(sessions_blob), "gold": sha(gold_blob)},
        "splits": {split: {f"part{p}": {"groups": sum(r["split"] == split and r["part"] == p for r in rows),
                                        "examples": count(split, p, "examples"), "examples_with_gold": count(split, p, "examples_with_gold")}
                           for p in sorted(set(part_of.values()))} for split in ("train", "test")},
        "artifacts": {name: {"sha256": sha(blob)} for name, blob in sorted(files.items())},
    }, indent=2, sort_keys=True) + "\n").encode()
    return files


def write_outputs(raw: Path, out: Path, split_dir: Path | None) -> dict:
    sessions, gold, labels, stats = convert(raw)
    for sub in ("data_test", "data_answer"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    write_jsonl(out / "data_test" / f"sessions_from_{NAME}.jsonl", sessions)
    write_jsonl(out / "data_answer" / f"gold_from_{NAME}.jsonl", gold)
    write_jsonl(out / f"labels_from_{NAME}.jsonl", labels)
    result = {"sessions": len(sessions), "gold_spans": len(gold), "labels": len(labels),
              "gold_by_type": dict(sorted(Counter(g["span"]["type"] for g in gold).items())), **dict(sorted(stats.items()))}
    if split_dir is not None:
        split_dir.mkdir(parents=True, exist_ok=True)
        files = make_split(sessions, gold)
        for name, blob in files.items():
            (split_dir / name).write_bytes(blob)
        result["split"] = json.loads(files["manifest.json"])["splits"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", type=Path, default=RAW, help="the folder build_infra_config.py wrote")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--split", action="store_true", help=f"also write the train/test split to {SPLIT_DIR.relative_to(REPO_ROOT)}")
    parser.add_argument("--split-dir", type=Path, default=SPLIT_DIR)
    args = parser.parse_args()
    print(json.dumps(write_outputs(args.raw, args.out, args.split_dir if args.split else None), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
