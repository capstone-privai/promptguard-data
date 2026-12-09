"""Export the weak-value CredData runs (creddata-weak-v1) as a training handoff: creddata-weak-trajectory-handoff/v1.

Steps, in one process:
  1. creddata_weak.install_generator(), so the value-substituted variants of creddata_export draw weak values again
     (without it, variant slots would get the usual strong CredData values).
  2. The instance folders (pilot-01, run-01) are merged by symlinks into one folder; their task ids must not overlap.
  3. creddata_export.main --variants 4 writes a staging export.
  4. Session ids get the prefix creddata-weak-traj- and meta.source becomes creddata-weak-derived-agent, so the
     sessions are told apart from CredData v2 (same task-id naming, same CredData components).
  5. relabel_policy_a.relabel applies label policy A (undeclared literals in credential positions become gold).
  6. A group-level val split (about 10 %, seeded hash of group_id); README.md, manifest.json, SHA256SUMS.

  python3 -B metric-detection/scripts/creddata_weak_handoff.py
The output holds licensed source text and generated secrets: it stays under the ignored runs/ tree.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import shutil
import sys

import creddata_weak as W
import creddata_export as E
import relabel_policy_a as RA
from build_train_combined import weak_kind

ROOT = W.ROOT
CATALOG = ROOT / "runs/creddata-weak-v1"
INSTANCES = ("pilot-01", "run-01")
OUT = ROOT / "runs/creddata-weak-trajectory-handoff/v1"
STAGE = ROOT / "runs/creddata-weak-trajectory-handoff/.stage-v1"
SOURCE = "creddata-weak-derived-agent"
PREFIX_OLD, PREFIX_NEW = "creddata-traj-", "creddata-weak-traj-"
VERSION = "creddata-weak-v1"


def rows(path: Path):
    with path.open() as stream:
        for line in stream:
            yield json.loads(line)


def write(path: Path, items):
    with path.open("w", encoding="utf-8") as stream:
        for row in items:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def split_of(group: str) -> str:
    return "val" if int(hashlib.sha256(f"{VERSION}:split:{group}".encode()).hexdigest()[:8], 16) % 10 == 0 else "train"


def merged_instances(stage: Path) -> Path:
    merged = stage / "instances"
    merged.mkdir(parents=True)
    seen = {}
    for name in INSTANCES:
        for task in sorted(p for p in (CATALOG / "instances" / name).iterdir() if (p / "run.json").is_file()):
            if task.name in seen:
                raise SystemExit(f"task id {task.name} in both {seen[task.name]} and {name}")
            seen[task.name] = name
            (merged / task.name).symlink_to(task.resolve())
    return merged


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--variants", type=int, default=4)
    args = parser.parse_args()
    W.install_generator()
    if STAGE.exists():
        shutil.rmtree(STAGE)
    merged = merged_instances(STAGE)
    raw = STAGE / "export"
    sys.argv = ["creddata_export.py", "--catalog", str(CATALOG), "--instances", str(merged), "--out", str(raw),
                "--variants", str(args.variants)]
    E.main()
    export_manifest = json.loads((raw / "manifest.json").read_text())

    # 4. ids and source
    renamed = STAGE / "renamed"
    renamed.mkdir()

    def rid(sid: str) -> str:
        assert sid.startswith(PREFIX_OLD), sid
        return PREFIX_NEW + sid[len(PREFIX_OLD):]
    sessions = []
    for s in rows(raw / "sessions_train.jsonl"):
        s["session_id"] = rid(s["session_id"])
        s["meta"]["source"] = SOURCE
        if "augmented_from" in s["meta"]:
            s["meta"]["augmented_from"] = rid(s["meta"]["augmented_from"])
        sessions.append(s)
    write(renamed / "sessions_train.jsonl", sessions)
    for kind in ("gold", "labels"):
        write(renamed / f"{kind}_train.jsonl", ({**r, "session_id": rid(r["session_id"])}
                                                for r in rows(raw / f"{kind}_train.jsonl")))
    (renamed / "manifest.json").write_text(json.dumps(export_manifest, ensure_ascii=False, indent=2) + "\n")

    # 5. policy A
    relabeled = STAGE / "policyA"
    note = RA.relabel(renamed, relabeled)
    note["source"] = "creddata_export output after step 4 (staging, removed)"

    # 6. split and write
    sessions = list(rows(relabeled / "sessions_train.jsonl"))
    gold = list(rows(relabeled / "gold_train.jsonl"))
    labels = list(rows(relabeled / "labels_train.jsonl"))
    texts = {s["session_id"]: {it["item_id"]: it["text"] for it in s["items"]} for s in sessions}
    split = {}
    for s in sessions:
        sp = split_of(s["meta"]["group_id"])
        s["meta"]["split"] = sp
        s["meta"]["allowed_use"] = ["ml_train"] if sp == "train" else ["ml_eval"]
        split[s["session_id"]] = sp
    # weak shape of every slot, by task id (pilot and run task ids are disjoint)
    shape_of, fell = {}, {}
    for name in INSTANCES:
        for task_dir in (CATALOG / "instances" / name).iterdir():
            if not (task_dir / "task.json").is_file():
                continue
            task = json.loads((task_dir / "task.json").read_text())
            reg = json.loads((task_dir / "private/registry.json").read_text())
            shape_of[task["task_id"]] = {n: sl.get("weak_shape") for n, sl in task["slots"].items()}
            fell[task["task_id"]] = set(reg["value_generation"]["weak_values"]["fell_back"])
    task_of = {s["session_id"]: s["meta"]["task"] for s in sessions}
    origin_of = {s["session_id"]: "augmented" if "augmented_from" in s["meta"] else "recorded" for s in sessions}
    c = Counter()
    for s in sessions:
        sp = split[s["session_id"]]
        c[f"{sp}/sessions"] += 1
        c[f"{sp}/sessions/{origin_of[s['session_id']]}"] += 1
        c[f"{sp}/groups/{s['meta']['group_id']}"] = 1
    for g in gold:
        sp = split[g["session_id"]]
        c[f"{sp}/gold_spans"] += 1
        value = texts[g["session_id"]][g["item_id"]][g["span"]["start"]:g["span"]["end"]]
        c[f"{sp}/{origin_of[g['session_id']]}/weak_kind/{weak_kind(value) or 'not_weak'}"] += 1
    for r in labels:
        if not r.get("gold"):
            continue
        sp = split[r["session_id"]]
        if r.get("kind") == "slot_literal":
            cls = "policyA_slot_literal"
        else:
            shape = shape_of[task_of[r["session_id"]]].get(r.get("entry"))
            cls = ("fell_back_strong" if r.get("entry") in fell[task_of[r["session_id"]]] else shape) if shape \
                else "fixed_format_or_strong"
        c[f"{sp}/gold_label_rows/slot_shape/{cls}"] += 1
        c[f"{sp}/gold_label_rows/channel/{r['channel']}"] += 1
    groups = {sp: sum(1 for k in c if k.startswith(f"{sp}/groups/")) for sp in ("train", "val")}
    counts = {k: v for k, v in sorted(c.items()) if "/groups/" not in k}
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    for sp in ("train", "val"):
        ids = {sid for sid, x in split.items() if x == sp}
        write(OUT / f"sessions_{sp}.jsonl", (s for s in sessions if s["session_id"] in ids))
        write(OUT / f"gold_{sp}.jsonl", (g for g in gold if g["session_id"] in ids))
        write(OUT / f"labels_{sp}.jsonl", (r for r in labels if r["session_id"] in ids))
    manifest = {"version": VERSION, "source": SOURCE, "catalog": "runs/creddata-weak-v1",
                "instances": [f"runs/creddata-weak-v1/instances/{n}" for n in INSTANCES],
                "script": "metric-detection/scripts/creddata_weak_handoff.py",
                "label_policy": "A (v6): a literal in a credential position is gold, however weak",
                "split_rule": f"val if int(sha256('{VERSION}:split:' + group_id)[:8], 16) % 10 == 0",
                "groups": groups, "counts": counts,
                "export": {k: v for k, v in export_manifest.items() if k not in ("instances",)},
                "policy_a_relabel": {k: v for k, v in note.items() if k != "files_sha256"},
                "scope": "Known injected values (plus policy-A slot literals) only. Every group_id is a CredData "
                         "train-partition component (creddata-v1); a group_id shared with the CredData handoff is "
                         "the same component and must take the same split as it. Augmented sessions stay with "
                         "their recorded session (meta.augmented_from). Trajectory-train-combined-v6 takes both splits "
                         "of this handoff."}
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    (OUT / "README.md").write_text(readme(manifest, export_manifest))
    names = sorted(p.name for p in OUT.iterdir() if p.name != "SHA256SUMS")
    (OUT / "SHA256SUMS").write_text("".join(f"{hashlib.sha256((OUT / n).read_bytes()).hexdigest()}  {n}\n"
                                            for n in names))
    shutil.rmtree(STAGE)
    print(json.dumps({"out": str(OUT), "groups": groups, "counts": counts}, ensure_ascii=False, indent=1))


def readme(m: dict, e: dict) -> str:
    c = m["counts"]
    g = lambda k: c.get(k, 0)  # noqa: E731
    lines = ["# creddata-weak-v1 trajectory handoff", "",
             "Claude Code sessions (`claude -p`, Sonnet 5.5, effort high) over whole CredData **train** files whose "
             "credential slots hold weak values (catalog `runs/creddata-weak-v1`, `creddata_weak.py`). Schema as "
             "`runs/creddata-trajectory-handoff/v2.1-policyA` (sessions/gold/labels), plus a group-level `val` split. "
             f"Session ids start with `{PREFIX_NEW}`, `meta.source` is `{SOURCE}`.", "",
             "Weak value shapes, one per slot: number (3-8 digits), word (dictionary words with 0-4 digits and an "
             "optional symbol), underscore (a number or word with one or two `_`). Slots of fixed-format categories "
             "(JWT, PEM, AWS, ...) keep strong values. Minimal-pair lines next to a slot are negative text: a "
             "non-credential key with a value of the same shape (`port: 4568`) and a credential key with a stand-in "
             "(`${DB_PASSWORD}`, `<password>`, `********`).", "",
             "Label policy A: a literal in a credential position is gold, however weak (`relabel_policy_a.py`; "
             "flipped rows have kind `slot_literal`). Type names, placeholders, references, enum constants and "
             "regexes stay negative.", "", "## Splits", "",
             "| split | sessions (recorded + augmented) | gold spans | groups |", "|---|---|---|---|"]
    for sp in ("train", "val"):
        lines.append(f"| {sp} | {g(sp + '/sessions')} ({g(sp + '/sessions/recorded')} + "
                     f"{g(sp + '/sessions/augmented')}) | {g(sp + '/gold_spans')} | {m['groups'][sp]} |")
    lines += ["", "`group_id` is the CredData component (`creddata-component-...`). Many are also in the CredData "
              "handoff (the same source repository component). Put a weak session in the same split as the CredData "
              "sessions of its component, or validation leaks. The val split here is a seeded hash of group_id "
              f"({m['split_rule']}). The v6 combined training set takes train **and** val of this handoff (all its groups are "
              "CredData groups, and the model team splits by group).", "",
              "## Gold label rows by slot shape", "", "| shape | train | val |", "|---|---|---|"]
    shapes = sorted({k.split("/")[-1] for k in c if "/slot_shape/" in k})
    lines += [f"| {s} | {g('train/gold_label_rows/slot_shape/' + s)} | {g('val/gold_label_rows/slot_shape/' + s)} |"
              for s in shapes]
    lines += ["", "## Gold spans by value look (`build_train_combined.weak_kind`), train", "",
              "| class | recorded | augmented |", "|---|---|---|"]
    kinds = sorted({k.split("/")[-1] for k in c if "/weak_kind/" in k})
    lines += [f"| {k} | {g('train/recorded/weak_kind/' + k)} | {g('train/augmented/weak_kind/' + k)} |" for k in kinds]
    lines += ["", "## Build", "",
              f"Runs: {json.dumps({k: v for k, v in e['counts'].items() if k.startswith('runs')})}; variants per "
              f"recorded session with gold: {e['variants_per_session']} (dropped: {json.dumps(e['variants_dropped'])}).",
              f"Policy A relabel: undeclared to gold {json.dumps(m['policy_a_relabel']['undeclared_to_gold_by_channel'])}, "
              f"kept negative {json.dumps(m['policy_a_relabel']['undeclared_kept_negative'])}.", "",
              "Contains realistic fake credentials and licensed CredData source text: do not commit.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    main()
