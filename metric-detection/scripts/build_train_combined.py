"""Concatenate the train splits of several trajectory handoffs (plus the val split of CredDataWeak) into one training set.

v1 (2026-11-27) was assembled by hand from CredData v2, Nosey Parker v2 and infra-config v1-train. This script makes
the v6 set reproducibly: the policy-A re-labeled versions of those three plus the weak-value CredData catalog and the
novel-files source. Sessions, gold and label rows are copied unchanged; the manifest records per source the handoff,
its manifest sha256, session, gold, label-row and group counts, gold counts by rule, and the share of gold whose value
looks weak (short digits, dictionary words with digits, six characters or fewer...). Group ids must not collide across
sources, except between CredData and CredDataWeak, which share CredData repository components (verified against
creddata-v1 repositories.jsonl and recorded in the manifest). A leftover scan looks for strings that must never ship (API key prefix, account names).

  python3 -B metric-detection/scripts/build_train_combined.py --out runs/trajectory-train-combined/Trajectory-train-combined-v6
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from creddata_category_profiles import PUBLIC_WORDS  # noqa: E402

V6 = [  # (name, handoff folder, splits taken)
    ("CredData", "runs/creddata-trajectory-handoff/v2.1-policyA", ("train",)),
    ("NoseyParker", "runs/noseyparker-trajectory-handoff/v2.1-policyA", ("train",)),
    ("InfraConfig", "runs/infra-config-trajectory-handoff/v1.1-train-policyA", ("train",)),
    # val too: every CredDataWeak group is a CredData group, and the model team splits by group (2026-12-06)
    ("CredDataWeak", "runs/creddata-weak-trajectory-handoff/v1", ("train", "val")),
    ("NovelFiles", "runs/novel-files-trajectory-handoff/v1", ("train",)),
]
LEFTOVER = ("sk-ant-", "capstonedesign")
# The only pair of sources allowed to share group ids: CredDataWeak re-runs whole CredData train files, so its
# group_id is the CredData repository component of the same source file. A weak copy must take its original's split.
SHARED_OK = {frozenset({"CredData", "CredDataWeak"})}
REPOSITORIES = ROOT / "metric-detection/source_splits/creddata-v1/repositories.jsonl"


def verify_shared_components(shared: set[str], repos_by_group: dict[str, dict[str, set[str]]]) -> dict:
    """Every shared group id must be one CredData train component, and the source repositories of the sessions on
    both sides must belong to it (creddata-v1 repositories.jsonl). Returns counts; exits on a mismatch."""
    members: dict[str, set[str]] = {}
    split: dict[str, set[str]] = {}
    for line in REPOSITORIES.open():
        r = json.loads(line)
        members.setdefault(r["component_id"], set()).add(r["repo_id"])
        split.setdefault(r["component_id"], set()).add(r["split"])
    for group in sorted(shared):
        if group not in members:
            raise SystemExit(f"shared group {group} is not a creddata-v1 component")
        if split[group] != {"train"}:
            raise SystemExit(f"shared group {group} is not a train component: {sorted(split[group])}")
        for name, repos in repos_by_group.items():
            if not repos.get(group) or not repos[group] <= members[group]:
                raise SystemExit(f"shared group {group}: {name} sessions come from repositories outside the component")
    return {"shared_groups": len(shared), "verified_against": str(REPOSITORIES.relative_to(ROOT)),
            "check": "each shared group_id is a creddata-v1 train component and the source_repo_id of every "
                     "session on both sides is a member of it"}


def entropy(v: str) -> float:
    counts = Counter(v)
    return -sum(c / len(v) * math.log2(c / len(v)) for c in counts.values()) if v else 0.0


def weak_kind(v: str) -> str | None:
    """The shape classes used in the v5 -> v6 analysis; type names and placeholders are not values (excluded)."""
    if re.fullmatch(r"\d{1,8}", v):
        return "short_digits"
    words = re.findall(r"[A-Za-z]+", v)
    if words and all(w.lower() in PUBLIC_WORDS for w in words) and \
            re.fullmatch(r"[A-Za-z]+([_\-. ]?[A-Za-z]+)*[_\-.]?\d{0,4}[!@#$%.]?", v):
        return "dictionary_word"
    if len(v) <= 6:
        return "six_or_fewer"
    if re.fullmatch(r"[a-z]{7,12}", v) and entropy(v) < 3.2:
        return "lowercase_word"
    if entropy(v) < 2.5:
        return "low_entropy"
    return None


def read_jsonl(path: Path):
    with path.open() as stream:
        for line in stream:
            yield json.loads(line)


def source_stats(name: str, folder: Path, sessions: dict, splits=("train",)) -> dict:
    gold = [g for sp in splits for g in read_jsonl(folder / f"gold_{sp}.jsonl")]
    labels = [r for sp in splits for r in read_jsonl(folder / f"labels_{sp}.jsonl")]
    weak = Counter()
    for g in gold:
        text = sessions[g["session_id"]][g["item_id"]]
        weak[weak_kind(text[g["span"]["start"]:g["span"]["end"]]) or "not_weak"] += 1
    rows = Counter(f"gold_rule/{r.get('rule')}" for r in labels if r.get("gold"))
    manifest = folder / "manifest.json"
    return {"handoff": str(folder.relative_to(ROOT)), "splits_taken": list(splits),
            "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest() if manifest.exists() else None,
            "sessions": len(sessions), "gold_spans": len(gold), "label_rows": len(labels),
            "weak_gold": sum(v for k, v in weak.items() if k != "not_weak"),
            "weak_gold_share": round(sum(v for k, v in weak.items() if k != "not_weak") / max(1, len(gold)), 4),
            **{f"weak/{k}": v for k, v in sorted(weak.items())}, **dict(sorted(rows.items()))}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--version", default="trajectory-train-combined-v6")
    parser.add_argument("--skip-missing", action="store_true", help="leave out sources whose handoff does not exist")
    args = parser.parse_args()
    out = args.out if args.out.is_absolute() else ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    groups_by_source, manifest_sources, totals = {}, {}, Counter()
    streams = {n: (out / f"{n}_train.jsonl").open("w") for n in ("sessions", "gold", "labels")}
    leftovers = Counter()
    repos_by_source: dict[str, dict[str, set[str]]] = {}
    shared_report = {}
    for name, rel, splits in V6:
        folder = ROOT / rel
        if not (folder / "sessions_train.jsonl").exists():
            if args.skip_missing:
                print(f"skip {name}: {rel} missing", file=sys.stderr)
                continue
            raise SystemExit(f"{name}: {rel}/sessions_train.jsonl missing")
        sessions, groups, origin, repos = {}, set(), Counter(), {}
        for split, line in ((sp, line) for sp in splits for line in (folder / f"sessions_{sp}.jsonl").open()):
            s = json.loads(line)
            if split != "train":  # a handoff val split taken into training: marked, so it is not read as eval data
                s["meta"].update(split="train", allowed_use=["ml_train"], handoff_split=split)
                line = json.dumps(s, ensure_ascii=False) + "\n"
                origin[f"handoff_split/{split}"] += 1
            sessions[s["session_id"]] = {it["item_id"]: it["text"] for it in s["items"]}
            meta = s.get("meta", {})
            groups.add(meta.get("group_id"))
            repos.setdefault(meta.get("group_id"), set()).add(meta.get("source_repo_id"))
            origin[meta.get("origin", "recorded")] += 1
            for word in LEFTOVER:
                if word in line:
                    leftovers[f"{name}:{word}"] += 1
            streams["sessions"].write(line if line.endswith("\n") else line + "\n")
        for other, seen in groups_by_source.items():
            overlap = groups & seen - {None}
            if not overlap:
                continue
            if frozenset({name, other}) not in SHARED_OK:
                raise SystemExit(f"group ids of {name} overlap with {other}")
            report = verify_shared_components(overlap, {name: repos, other: repos_by_source[other]})
            report.update({f"groups_only_in/{name}": len(groups - seen - {None}),
                           f"groups_only_in/{other}": len(seen - groups - {None})})
            shared_report[f"{other}+{name}"] = report
        groups_by_source[name] = groups
        repos_by_source[name] = repos
        for kind in ("gold", "labels"):
            for line in (line for sp in splits for line in (folder / f"{kind}_{sp}.jsonl").open()):
                streams[kind].write(line if line.endswith("\n") else line + "\n")
        stats = source_stats(name, folder, sessions, splits)
        stats["groups"] = len(groups - {None})
        stats.update({f"origin/{k}": v for k, v in sorted(origin.items())})
        manifest_sources[name] = stats
        for key in ("sessions", "gold_spans", "label_rows", "groups", "weak_gold"):
            totals[key] += stats[key]
    for stream in streams.values():
        stream.close()
    totals["weak_gold_share"] = round(totals["weak_gold"] / max(1, totals["gold_spans"]), 4)
    # groups counted once: a group shared by CredData and CredDataWeak is one group
    totals["groups_distinct"] = len(set().union(*groups_by_source.values()) - {None})
    manifest = {"version": args.version, "split": "train", "label_policy": "A (v6)", "sources": manifest_sources,
                "totals": dict(totals), "shared_groups": shared_report,
                "leftover_scan": {"patterns": list(LEFTOVER), "hits": dict(leftovers)}}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n")
    # every file in the folder (README.md and TRAINING.md too when they are there)
    sums = [f"{hashlib.sha256((out / n).read_bytes()).hexdigest()}  {n}" for n in
            sorted(p.name for p in out.iterdir() if p.is_file() and p.name != "SHA256SUMS")]
    (out / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    print(json.dumps({"out": str(out), "totals": manifest["totals"],
                      "by_source": {k: {x: v[x] for x in ("sessions", "gold_spans", "weak_gold_share", "groups")}
                                    for k, v in manifest_sources.items()},
                      "shared_groups": shared_report, "leftovers": dict(leftovers)}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
