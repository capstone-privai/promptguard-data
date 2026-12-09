"""Re-label training handoffs under label policy A (v6): a literal in a credential position is gold, however weak.

The labeler leaves a literal in a credential position that nothing injected as non-gold `undeclared` (flagged for
review). Under policy A it is gold unless it is not a value: a type name printed in place of a value, a placeholder or
stand-in, a format specifier or regex, code around the value, or a number that is a constant rather than a credential.
Every distinct `undeclared` value of the three v5 training handoffs was reviewed in context on 2026-12-06; REVIEWED
lists the ones that stay negative although the general rules would make them gold. Values not reviewed fall to the
rules.

Refinement (2026-12-06, user-approved): a single character, an HTTP auth scheme word (bearer, basic, digest, negotiate,
ntlm, token) and the GitHub user marker x-oauth-basic are not secret values even in a credential slot. They are never
flipped to gold, and gold rows that already hold such a value (planted single-character values included) are turned
negative (`relabel` = {"policy": "A-refined", "was": "gold"}) and leave gold_train.jsonl.

Writes a new handoff version next to each input (sessions copied; labels with the flipped rows as gold, kind
`slot_literal`; gold rows added; manifest with the change counts). The input handoffs are not changed.

  python3 -B metric-detection/scripts/relabel_policy_a.py            # all three
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parents[2]
HANDOFFS = {  # input -> output version
    "runs/creddata-trajectory-handoff/v2": "runs/creddata-trajectory-handoff/v2.1-policyA",
    "runs/noseyparker-trajectory-handoff/v2": "runs/noseyparker-trajectory-handoff/v2.1-policyA",
    "runs/infra-config-trajectory-handoff/v1-train": "runs/infra-config-trajectory-handoff/v1.1-train-policyA",
}
TYPE_NAMES = {"str", "string", "int", "integer", "bool", "boolean", "float", "number", "dict", "list", "object",
              "nonetype", "none", "null", "undefined", "bytes", "any"}
PLACEHOLDER = re.compile(r"(?i)^(password|passwd|secret|token|key|changeme|change_me|changeit|xxx+|\*+|<[^>]*>|"
                         r"your[_-].*|example|placeholder|todo|dummy|redacted)$")
NOT_VALUE = re.compile(r"%[sdr]|\{\}|^\(.*\)$|[*+?]\)|^\+|,$")
# Reviewed in context: negative although the rules above would keep them.
REVIEWED = {
    "hours": "unit of a token validity setting (tokenValidityUnits AccessToken)",
    "10": "a count constant (keys per org), not a key",
    "-1": "a count constant, not a key",
    "3": "enum constant AUTH_REQUIRED_PASSWORD = 3",
    "16": "a length printed by awk length($2) under db_password, not the value",
}
AUTH_SCHEMES = {"bearer", "basic", "digest", "negotiate", "ntlm", "token", "x-oauth-basic"}


def not_secret(value: str) -> str | None:
    """The refinement classes: never gold, whatever the position or origin."""
    v = value.strip()
    if len(v) == 1:
        return "single_character"
    if v.lower() in AUTH_SCHEMES:
        return "auth_scheme"
    return None


def decide(value: str) -> tuple[bool, str]:
    v = value.strip()
    if not v:
        return False, "empty"
    if not_secret(v):
        return False, not_secret(v)
    if v.lower() in TYPE_NAMES:
        return False, "type_name"
    if PLACEHOLDER.match(v):
        return False, "placeholder"
    if NOT_VALUE.search(v):
        return False, "code_or_format"
    if v in REVIEWED:
        return False, "reviewed: " + REVIEWED[v]
    return True, "literal"


def span_type(text: str, start: int, source_type: str | None) -> str:
    if source_type:
        return source_type
    left = text[max(0, start - 60):start].lower()
    for word, name in (("pass", "Password"), ("pwd", "Password"), ("token", "Token"), ("secret", "Secret"),
                       ("key", "Key"), ("auth", "Auth")):
        if word in left:
            return name
    return "Secret"


def relabel(src: Path, dst: Path) -> dict:
    sessions = {}
    with (src / "sessions_train.jsonl").open() as stream:
        for line in stream:
            s = json.loads(line)
            sessions[s["session_id"]] = {it["item_id"]: it["text"] for it in s["items"]}
    gold_rows = [json.loads(l) for l in (src / "gold_train.jsonl").open()]
    types = {g["span"]["type"] for g in gold_rows}
    one_type = types.pop() if len(types) == 1 else None  # InfraConfig: every span is SECRET
    next_id = defaultdict(int)
    for g in gold_rows:
        key = (g["session_id"], g["item_id"])
        next_id[key] = max(next_id[key], g["span_id"] + 1)
    have = {(g["session_id"], g["item_id"], g["span"]["start"], g["span"]["end"]) for g in gold_rows}
    labels, changes, kept, demoted = [], Counter(), Counter(), Counter()
    demoted_keys = set()
    for g in gold_rows:
        cls = not_secret(sessions[g["session_id"]][g["item_id"]][g["span"]["start"]:g["span"]["end"]])
        if cls:
            demoted_keys.add((g["session_id"], g["item_id"], g["span"]["start"], g["span"]["end"]))
            demoted[cls] += 1
    gold_rows = [g for g in gold_rows
                 if (g["session_id"], g["item_id"], g["span"]["start"], g["span"]["end"]) not in demoted_keys]
    have -= demoted_keys
    for line in (src / "labels_train.jsonl").open():
        r = json.loads(line)
        if r.get("gold") and (r["session_id"], r["item_id"], r["start"], r["end"]) in demoted_keys:
            r = {**r, "gold": False, "relabel": {"policy": "A-refined", "was": "gold",
                                                 "reason": not_secret(sessions[r["session_id"]][r["item_id"]][r["start"]:r["end"]])}}
        if r.get("kind") == "undeclared" and not r.get("gold"):
            text = sessions[r["session_id"]][r["item_id"]]
            value = text[r["start"]:r["end"]]
            gold, reason = decide(value)
            if gold:
                r = {**r, "gold": True, "kind": "slot_literal", "relabel": {"policy": "A", "was": "undeclared"}}
                r.pop("review", None)
                changes[r["channel"]] += 1
                key = (r["session_id"], r["item_id"], r["start"], r["end"])
                if key not in have:
                    have.add(key)
                    sid = next_id[(r["session_id"], r["item_id"])]
                    next_id[(r["session_id"], r["item_id"])] += 1
                    gold_rows.append({"session_id": r["session_id"], "item_id": r["item_id"], "span_id": sid,
                                      "span": {"start": r["start"], "end": r["end"],
                                               "type": one_type or span_type(text, r["start"], r.get("type"))}})
            else:
                kept[reason.split(":")[0]] += 1
        labels.append(r)
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src / "sessions_train.jsonl", dst / "sessions_train.jsonl")
    order = {sid: n for n, sid in enumerate(sessions)}
    gold_rows.sort(key=lambda g: (order[g["session_id"]], g["item_id"], g["span"]["start"], g["span"]["end"]))
    for name, rows in (("labels_train.jsonl", labels), ("gold_train.jsonl", gold_rows)):
        with (dst / name).open("w") as out:
            for row in rows:
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
    manifest = json.loads((src / "manifest.json").read_text())
    note = {"policy": "A (v6): a literal in a credential position is gold, however weak",
            "source": str(src.relative_to(ROOT)), "script": "metric-detection/scripts/relabel_policy_a.py",
            "undeclared_to_gold_by_channel": dict(changes), "undeclared_kept_negative": dict(kept),
            "refinement": "single characters, auth scheme words and x-oauth-basic are never gold (2026-12-06)",
            "gold_removed_by_refinement": dict(demoted),
            "gold_rows": len(gold_rows),
            "files_sha256": {name: hashlib.sha256((dst / name).read_bytes()).hexdigest()
                             for name in ("sessions_train.jsonl", "labels_train.jsonl", "gold_train.jsonl")}}
    manifest["policy_a_relabel"] = note
    (dst / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    return note


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.parse_args()
    for src, dst in HANDOFFS.items():
        note = relabel(ROOT / src, ROOT / dst)
        print(json.dumps({"out": dst, **{k: note[k] for k in ("undeclared_to_gold_by_channel",
                                                              "undeclared_kept_negative", "gold_removed_by_refinement",
                                                              "gold_rows")}},
                         ensure_ascii=False))


if __name__ == "__main__":
    main()
