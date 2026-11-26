"""Convert the infra-config source dataset (build_infra_config.py) into our session format, and split it.

Run from the repository root:
  python3 metric-detection/scripts/build_infra_config.py                 the raw files, if not built yet
  python3 metric-detection/scripts/convert_infra_config.py               sessions, gold, labels
  python3 metric-detection/scripts/convert_infra_config.py --split       also source_splits/infra-config-v1/
  python3 metric-detection/scripts/dataset_verify.py metric-detection/data_test/sessions_from_infra-config.jsonl \
      --infra-config metric-detection/infra-config/infra-config-v1
  python3 metric-detection/scripts/convert_infra_config.py --ml          also the ML training input (below)

Synthetic data written for this repository: origin=authored, allowed_use=[rule_eval, ml_eval, ml_train].

Writes, under --out (default metric-detection/):
  data_test/sessions_from_infra-config.jsonl  one session per file, one tool_output item holding the whole file (as
                                              an agent sees it after reading it), meta.path is the file's path
  data_answer/gold_from_infra-config.jsonl    gold spans (same schema as gold.jsonl)
  labels_from_infra-config.jsonl              every labeled value with our verdict, its section/item and, for the
                                              embedded part 2 pairs, key/separator/role (no values)
With --ml, also, under --ml-out (default metric-detection/ml_build/, kept out of data_test/):
  data_test/sessions_ml_infra-config.jsonl    the input of ml_train_export.py: every session with meta.split (train or
  data_answer/gold_ml_infra-config.jsonl      test, from source_splits/infra-config-v1, no val), meta.allowed_use for
  labels_ml_infra-config.jsonl                that split (dataset_policy.allowed_use) and meta.service_kinds; labels
                                              holds the values that are not gold only
  A training-side group with a service format the ML plan keeps for the shifted test (README_ml-train-plan.md 5.1:
  Twilio, Datadog, Hugging Face, Azure storage keys) is left out of the ML input; meta.service_kinds names the
  value_gen kinds of a session's gold so ml_train_export.py can check the rest.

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
import re

from dataset_build import write_jsonl
from dataset_policy import ALLOWED_USE, allowed_use
from label_rules import (common_outside_slot, exclusion_kind, expected_type, is_common, judge_occurrence, normalize_span,
                         occurrences)

REPO_ROOT = Path(__file__).resolve().parents[2]
NAME = "infra-config"
VERSION = "infra-config-v1"
RAW = REPO_ROOT / "metric-detection" / "infra-config" / VERSION
SPLIT_DIR = REPO_ROOT / "metric-detection" / "source_splits" / VERSION
ML_OUT = REPO_ROOT / "metric-detection" / "ml_build"
ML_SPLITS = ("train", "test")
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
            row.update(section_no=a["section_no"], item_no=a["item_no"])
            if a["part"] == 2:
                row.update(format=e["format"], key=a["key"], qualified_key=a["qualified_key"], separator=a["separator"],
                           syntax=a["syntax"], role=a["role"], pair_value_kind=a["pair_value_kind"],
                           trap_category=a["trap_category"], **({"reference": a["reference"]} if "reference" in a else {}))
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
    """Groups (meta.group_id: one spec item, its five examples, the embedded part 2 pairs with them) to train or
    test, per part (all sessions are part 1 files since part 2 lives in them): groups in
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
        "version": VERSION, "assignment_unit": "one spec item (its 5 examples, part 2 pairs embedded in one of them)",
        "seed": seed, "test_share_target": test_share, "per_part": True,
        "inputs": {"sessions": sha(sessions_blob), "gold": sha(gold_blob)},
        "splits": {split: {f"part{p}": {"groups": sum(r["split"] == split and r["part"] == p for r in rows),
                                        "examples": count(split, p, "examples"), "examples_with_gold": count(split, p, "examples_with_gold")}
                           for p in sorted(set(part_of.values()))} for split in ("train", "test")},
        "artifacts": {name: {"sha256": sha(blob)} for name, blob in sorted(files.items())},
    }, indent=2, sort_keys=True) + "\n").encode()
    return files


# ---- ML training input (ml_train_export.py) ---------------------------------------------------------------------

def read_split(split_dir: Path, sessions: list[dict]) -> dict[str, str]:
    """session_id -> split from source_splits, after checking that its groups are exactly the sessions' group_ids:
    the same groups, the same members, and train.txt / test.txt listing every session once."""
    groups = {r["group_id"]: r for r in read_jsonl(split_dir / "groups.jsonl")}
    members = defaultdict(list)
    for s in sessions:
        members[s["meta"]["group_id"]].append(s["session_id"])
    if set(groups) != set(members):
        raise Invalid(f"{split_dir}: groups differ from the sessions' group_ids "
                      f"({sorted(set(groups) ^ set(members))[:3]}); run --split again")
    split_of = {}
    for name in ML_SPLITS:
        for sid in (split_dir / f"{name}.txt").read_text().split():
            if sid in split_of:
                raise Invalid(f"{split_dir}: {sid} is listed twice")
            split_of[sid] = name
    for g, row in groups.items():
        if row["split"] not in ML_SPLITS or len(members[g]) != row["examples"] \
                or {split_of.get(sid) for sid in members[g]} != {row["split"]}:
            raise Invalid(f"{split_dir}: group {g} does not match the sessions (split, members); run --split again")
    if set(split_of) != {s["session_id"] for s in sessions}:
        raise Invalid(f"{split_dir}: train.txt and test.txt do not list exactly the sessions")
    return split_of


def service_kinds(text: str, start: int, end: int, value_kind: str, section: str | None) -> set[str]:
    """value_gen kinds a gold value stands for, as far as its line, its section and its value kind tell: only the
    services the ML plan keeps for the shifted test (5.1) and their value_gen names."""
    left, right = text.rfind("\n", 0, start) + 1, text.find("\n", end)
    line = (text[left:start] + " " + text[end:right if right >= 0 else len(text)]).lower()
    around, value = line + " " + (section or "").lower(), text[start:end]
    kinds = set()
    if "datadog" in around and re.fullmatch(r"[0-9a-f]{32}|[0-9a-f]{40}", value):  # the Datadog key formats
        kinds.add("datadog_app_key" if len(value) == 40 else "datadog_api_key")
    if "twilio" in line:
        kinds.add("twilio_api_key" if value.startswith("SK") else "twilio_auth_token")
    if "huggingface" in line or "hugging_face" in line or value.startswith("hf_"):
        kinds.add("huggingface_token")
    if value_kind == "azkey" or "accountkey=" in line:
        kinds.add("azure_storage_key")
    return kinds


def ml_input(sessions: list[dict], gold: list[dict], labels: list[dict], split_dir: Path):
    """(sessions, gold, labels, report) for ml_train_export.py; see the module docstring."""
    from ml_train_export import ood_features
    split_of = read_split(split_dir, sessions)
    text_of = {s["session_id"]: s["items"][0]["text"] for s in sessions}
    meta_of = {s["session_id"]: s["meta"] for s in sessions}
    value_kind = {(r["session_id"], r["start"], r["end"]): r.get("value_kind", "") for r in labels if r["gold"]}
    kinds = defaultdict(set)
    for g in gold:
        sid, span = g["session_id"], g["span"]
        kinds[sid] |= service_kinds(text_of[sid], span["start"], span["end"],
                                    value_kind.get((sid, span["start"], span["end"]), ""), meta_of[sid].get("section"))
    held_out = ood_features()["kind"]
    dropped = sorted({meta_of[sid]["group_id"] for sid, k in kinds.items() if k & held_out and split_of[sid] == "train"})
    keep = {s["session_id"] for s in sessions if s["meta"]["group_id"] not in dropped}
    out_sessions = []
    for s in sessions:
        sid = s["session_id"]
        if sid in keep:
            meta = {**s["meta"], "split": split_of[sid], "allowed_use": allowed_use(s["meta"]["origin"], split_of[sid]),
                    "service_kinds": sorted(kinds[sid])}
            out_sessions.append({**s, "meta": meta})
    out_gold = [g for g in gold if g["session_id"] in keep]
    out_labels = [r for r in labels if r["session_id"] in keep and not r["gold"]]
    count = Counter(split_of[s["session_id"]] for s in out_sessions)
    report = {"sessions": dict(sorted(count.items())),
              "gold_spans": dict(sorted(Counter(split_of[g["session_id"]] for g in out_gold).items())),
              "negatives": len(out_labels),
              "groups_left_out_for_the_shifted_test": dropped,
              "sessions_with_held_out_service_kinds": dict(sorted(Counter(
                  split_of[sid] for sid, k in kinds.items() if k & held_out).items()))}
    return out_sessions, out_gold, out_labels, report


def ml_paths(out: Path) -> tuple[Path, Path, Path]:
    return (out / "data_test" / f"sessions_ml_{NAME}.jsonl", out / "data_answer" / f"gold_ml_{NAME}.jsonl",
            out / f"labels_ml_{NAME}.jsonl")


def write_outputs(raw: Path, out: Path, split_dir: Path | None, ml_out: Path | None = None,
                  ml_split_dir: Path = SPLIT_DIR) -> dict:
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
    if ml_out is not None:
        *rows, result["ml"] = ml_input(sessions, gold, labels, split_dir if split_dir is not None else ml_split_dir)
        for path, part in zip(ml_paths(ml_out), rows):
            path.parent.mkdir(parents=True, exist_ok=True)
            write_jsonl(path, part)
        result["ml"]["out"] = str(ml_paths(ml_out)[0])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", type=Path, default=RAW, help="the folder build_infra_config.py wrote")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--split", action="store_true", help=f"also write the train/test split to {SPLIT_DIR.relative_to(REPO_ROOT)}")
    parser.add_argument("--split-dir", type=Path, default=SPLIT_DIR)
    parser.add_argument("--ml", action="store_true", help="also write the ML training input (train/test from the split)")
    parser.add_argument("--ml-out", type=Path, default=ML_OUT)
    args = parser.parse_args()
    print(json.dumps(write_outputs(args.raw, args.out, args.split_dir if args.split else None,
                                   args.ml_out if args.ml else None, args.split_dir), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
