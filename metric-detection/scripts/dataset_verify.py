"""Verify a sessions/gold pair written by dataset_build.py or one of the convert_*.py converters.

Run from the repository root:
  python metric-detection/scripts/dataset_verify.py                                               data_test/sessions.jsonl + data_answer/gold.jsonl
  python metric-detection/scripts/dataset_verify.py metric-detection/data_test/sessions_from_example.jsonl  + data_answer/gold_from_example.jsonl
  python metric-detection/scripts/dataset_verify.py metric-detection/data_test/sessions_from_CredData.jsonl --creddata ../CredData
  python metric-detection/scripts/dataset_verify.py metric-detection/data_test/sessions_from_privesc-llm-data.jsonl --privesc ../privesc-llm-data
  python metric-detection/scripts/dataset_verify.py metric-detection/data_test/sessions_from_Nemotron-PII.jsonl --nemotron ../Nemotron-PII
  python metric-detection/scripts/dataset_verify.py metric-detection/data_test/sessions_from_openhands-feedback.jsonl --openhands ../openhands-feedback
  python metric-detection/scripts/dataset_verify.py metric-detection/data_test/sessions_from_SWE-Gym.jsonl --swe-gym ../SWE-Gym-OpenHands-SFT-Trajectories
  python metric-detection/scripts/dataset_verify.py metric-detection/data_test/sessions_from_noseyparker.jsonl --noseyparker ../noseyparker
  python metric-detection/scripts/dataset_verify.py metric-detection/data_test/sessions_from_infra-config.jsonl --infra-config metric-detection/infra-config/infra-config-v1
  python metric-detection/scripts/dataset_verify.py metric-detection/data_test/sessions_from_trajectory.jsonl --trajectory runs/metric-task/<batch> [...]

Checks:
  1. sessions schema: unique session_id, item_id = 0..n-1, known channel, no gold fields
  2. meta: one source per file; allowed_use matches dataset_policy.allowed_use(origin, split)
  3. gold schema: one span per row, span_id = 0..k-1 per item, items without spans omitted
  4. span bounds: 0 <= start < end <= len(text), no overlap within an item, known type
  5. LABELING.md "검증" (every dataset):
     a. no gold value is a kind label_rules.exclusion_kind names (private keys aside)
     b. every gold span is normalized: label_rules.normalize_span leaves it as it is
     c. coverage: within the session a gold value belongs to, an occurrence outside every gold span is one the
        propagation rule leaves out (a common value outside a credential position, an identifier position), or
        one the converter's labels file records as identifier or not_propagated
     d. a value whose format decides its type (label_rules.expected_type) has that type
     e. a common value (label_rules.is_common) that is gold sits in a credential position (label_rules.classify)
  6. reproduction: regenerating from the recorded source yields byte-identical files
     (built-in corpus, meta.template, or the converter's source folder flag; skipped without the flag).
     A trajectory file is regenerated from every batch given to --trajectory, which must be exactly the batches its
     sessions name in meta.batch: a missing or extra batch is an error.
Exits 1 and lists every problem found if any check fails.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
import tempfile

from dataset_build import CHANNELS, REPO_ROOT, TYPES, build, from_template, write_jsonl
from dataset_policy import ALLOWED_USE, allowed_use
from label_rules import (classify, common_outside_slot, exclusion_kind, expected_type, is_common, judge_occurrence,
                         normalize_span, occurrences, path_components, path_tokens)

SESSION_KEYS = {"session_id", "items", "meta"}
ITEM_KEYS = {"item_id", "turn_id", "channel", "text"}
GOLD_KEYS = {"session_id", "item_id", "span_id", "span"}
SPAN_KEYS = {"start", "end", "type"}


def read_jsonl(path: Path, errors: list[str]) -> list[dict]:
    rows = []
    # Split on "\n" only: str.splitlines() also breaks on U+2028 etc., which JSON leaves unescaped.
    for n, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as e:
            errors.append(f"{path.name}:{n}: invalid JSON ({e})")
    return rows


def check_sessions(sessions: list[dict], name: str, errors: list[str]) -> dict[tuple[str, int], str]:
    texts = {}
    seen = set()
    for n, s in enumerate(sessions, 1):
        where = f"{name}:{n}"
        if set(s) != SESSION_KEYS:
            errors.append(f"{where}: keys {sorted(s)} != {sorted(SESSION_KEYS)}")
            continue
        sid = s["session_id"]
        if sid in seen:
            errors.append(f"{where}: duplicate session_id {sid}")
        seen.add(sid)
        for i, item in enumerate(s["items"]):
            if set(item) != ITEM_KEYS:
                errors.append(f"{where}: item {i} keys {sorted(item)} != {sorted(ITEM_KEYS)}")
                continue
            if item["item_id"] != i:
                errors.append(f"{where}: item at index {i} has item_id {item['item_id']!r}")
            if item["channel"] not in CHANNELS:
                errors.append(f"{where}: item {i} unknown channel {item['channel']!r}")
            if not isinstance(item["text"], str):
                errors.append(f"{where}: item {i} text is not a string")
                continue
            texts[(sid, item["item_id"])] = item["text"]
    return texts


def check_meta(sessions: list[dict], name: str, errors: list[str]) -> tuple[str | None, str | None]:
    """Returns the file's single (source, origin)."""
    sources = Counter()
    for n, s in enumerate(sessions, 1):
        meta = s.get("meta")
        if not isinstance(meta, dict):
            errors.append(f"{name}:{n}: meta is not an object")
            continue
        origin = meta.get("origin")
        if origin not in ALLOWED_USE:
            errors.append(f"{name}:{n}: meta.origin {origin!r} not in {sorted(ALLOWED_USE)}")
        elif meta.get("allowed_use") != (want := allowed_use(origin, meta.get("split"))):
            errors.append(f"{name}:{n}: meta.allowed_use {meta.get('allowed_use')!r} != {want!r} for origin {origin}, "
                          f"split {meta.get('split')!r}")
        sources[(meta.get("source"), origin, meta.get("template"))] += 1
    if len(sources) > 1:
        errors.append(f"{name}: mixes sources/origins {sorted(sources, key=str)}; keep one per file")
    if not sources:
        return None, None
    (source, origin, _), _ = sources.most_common(1)[0]
    return source, origin


def check_gold(gold: list[dict], texts: dict[tuple[str, int], str], name: str, errors: list[str]) -> list[tuple]:
    spans = []  # (session_id, item_id, start, end, type)
    next_span_id = {}
    for n, g in enumerate(gold, 1):
        where = f"{name}:{n}"
        if set(g) != GOLD_KEYS:
            errors.append(f"{where}: keys {sorted(g)} != {sorted(GOLD_KEYS)}")
            continue
        key = (g["session_id"], g["item_id"])
        if key not in texts:
            errors.append(f"{where}: no item {key}")
            continue
        span = g["span"]
        if not isinstance(span, dict) or set(span) != SPAN_KEYS:
            errors.append(f"{where}: span must be an object with keys {sorted(SPAN_KEYS)}, got {span!r}")
            continue
        expected = next_span_id.get(key, 0)
        if g["span_id"] != expected:
            errors.append(f"{where}: span_id {g['span_id']!r}, expected {expected}")
        next_span_id[key] = expected + 1
        start, end, kind = span["start"], span["end"], span["type"]
        if not (isinstance(start, int) and isinstance(end, int) and 0 <= start < end <= len(texts[key])):
            errors.append(f"{where}: bad bounds [{start}, {end}) for text length {len(texts[key])}")
            continue
        if kind not in TYPES:
            errors.append(f"{where}: unknown type {kind!r}")
        value = texts[key][start:end]
        if value != value.strip():
            errors.append(f"{where}: span has leading/trailing whitespace {value!r}")
        spans.append((*key, start, end, kind))

    # Rows must follow sessions.jsonl order, then item_id, then span_id.
    order = {key: i for i, key in enumerate(texts)}
    keys = [order[(s[0], s[1])] for s in spans]
    if keys != sorted(keys):
        errors.append(f"{name}: rows are not in session/item order")

    by_item = {}
    for sid, iid, start, end, _ in spans:
        by_item.setdefault((sid, iid), []).append((start, end))
    for key, ranges in by_item.items():
        if ranges != sorted(ranges):
            errors.append(f"{name}: spans of {key} are not ordered by start")
        ranges = sorted(ranges)
        for (_, prev_end), (start, _) in zip(ranges, ranges[1:]):
            if start < prev_end:
                errors.append(f"{name}: overlapping spans in {key} at {start}")
    return spans


def check_labels(spans: list[tuple], texts: dict[tuple[str, int], str], errors: list[str]):
    """LABELING.md checks 1, 2 and 4 on every gold span."""
    for sid, iid, start, end, kind in spans:
        text = texts[(sid, iid)]
        value = text[start:end]
        where = f"{sid}/{iid} at {start}"
        if kind != "PRIVATE_KEY" and (excluded := exclusion_kind(text, start, end)):
            errors.append(f"gold {value[:20]!r}... in {where} is {excluded} (LABELING.md 정답이 아닌 것)")
        if normalize_span(text, start, end) != (start, end):
            a, b = normalize_span(text, start, end)
            errors.append(f"gold span {value[:20]!r}... in {where} is not normalized (expected {text[a:b][:20]!r}...)")
        if (want := expected_type(value)) and want != kind:
            errors.append(f"gold {value[:20]!r}... in {where} is {kind}, its format says {want}")
        if kind != "PRIVATE_KEY" and common_outside_slot(text, start, end):
            errors.append(f"gold {value[:20]!r}... in {where} is a common value outside a credential position "
                          f"(LABELING.md 퍼뜨림 기준)")


def used_as_identifier(value: str, keys: list, texts: dict[tuple[str, int], str], *,
                       source: str | None = None) -> bool:
    """Use whole path components for trajectory; preserve legacy path matching for existing datasets."""
    return any(any(classify(texts[k], m.start(), m.end())[0] == "ident" for m in occurrences(texts[k], value))
               or (value in path_components(texts[k]) if source == "agent-trajectory"
                   else any(value in t for t in path_tokens(texts[k]))) for k in keys)


def check_coverage(spans: list[tuple], texts: dict[tuple[str, int], str], errors: list[str],
                   exempt: dict[tuple[str, int], list[tuple[int, int, str]]] | None = None, *,
                   source: str | None = None):
    # A value is searched only in the session it is gold in: gold comes from that session's own source, and
    # the same username or common password can appear in another session where nothing was planted.
    # Part of a longer string is not an occurrence (label_rules.occurrences, LABELING.md).
    covered, per_session = {}, {}
    for sid, iid, start, end, _ in spans:
        covered.setdefault((sid, iid), []).append((start, end))
        per_session.setdefault(sid, set()).add(texts[(sid, iid)][start:end])
    exempt = exempt or {}
    items_of_session: dict[str, list] = {}
    for key in texts:
        items_of_session.setdefault(key[0], []).append(key)
    for sid, values in per_session.items():
        for value in values:
            common = is_common(value)
            keys = items_of_session.get(sid, [])
            for key in keys:
                for m in occurrences(texts[key], value):
                    # overlapping a gold span counts: the converters skip occurrences that overlap gold
                    if any(s < m.end() and m.start() < e for s, e in covered.get(key, [])):
                        continue
                    recorded = [k for s, e, k in exempt.get(key, []) if s <= m.start() and m.end() <= e]
                    # not_propagated is for a common value; a converter's record does not make a distinct value common
                    if "identifier" in recorded or (recorded and (common or used_as_identifier(
                            value, keys, texts, source=source))):
                        continue
                    if recorded or judge_occurrence(texts[key], m.start(), m.end(), common)[0]:
                        errors.append(f"uncovered occurrence of {value[:20]!r}... in {key} at {m.start()}")


def excluded_on_purpose(sessions_path: Path) -> dict[tuple[str, int], list[tuple[int, int, str]]]:
    """Ranges a converter recorded as deliberately not gold, from its labels file.

    Only occurrences of a value that is gold elsewhere: identifier (a username, path, host name) and
    not_propagated (a common value outside a credential position). The coverage check would otherwise flag
    every such occurrence.
    """
    name = sessions_path.name
    labels = sessions_path.parents[1] / ("labels" + name[len("sessions"):]) if name.startswith("sessions") else None
    if labels is None or not labels.is_file():
        return {}
    out: dict[tuple[str, int], list[tuple[int, int, str]]] = {}
    for row in read_jsonl(labels, []):
        kind = row.get("kind") if row.get("kind") in ("identifier", "not_propagated") else row.get("reason")
        if not row.get("gold") and kind in ("identifier", "not_propagated"):
            out.setdefault((row["session_id"], row["item_id"]), []).append((row["start"], row["end"], kind))
    return out


def regenerate(sessions: list[dict], source: str | None, origin: str | None, creddata: Path | None,
               privesc: Path | None = None, upstream: dict[str, Path | None] | None = None):
    """Rows the recorded source would produce now, or None with the reason it cannot be regenerated."""
    if source == "authored_synthetic_injection":
        c = build()
        return (c.sessions, c.gold), None
    if source == "template":
        c = from_template(REPO_ROOT / sessions[0]["meta"]["template"], origin)
        return (c.sessions, c.gold), None
    if source == "creddata":
        if creddata is None:
            return None, "skipped (pass --creddata to regenerate)"
        from convert_creddata import convert
        new_sessions, new_gold, _, _ = convert(creddata, sessions[0]["meta"]["context_lines"])
        return (new_sessions, new_gold), None
    if source == "privesc-llm-data":
        if privesc is None:
            return None, "skipped (pass --privesc to regenerate)"
        from convert_privesc import convert as convert_privesc
        new_sessions, new_gold, _, _ = convert_privesc(privesc)
        return (new_sessions, new_gold), None
    upstream = upstream or {}
    if source == "nemotron-pii":
        if upstream.get("nemotron") is None:
            return None, "skipped (pass --nemotron to regenerate)"
        from convert_nemotron_pii import convert as convert_nemotron
        sample = sessions[0]["meta"]["sample"]
        new_sessions, new_gold, _, _ = convert_nemotron(upstream["nemotron"], sample["positives"],
                                                        sample["negatives"], sample["channel"])
        return (new_sessions, new_gold), None
    if source == "agent-trajectory":
        if not upstream.get("trajectory"):
            return None, "skipped (pass --trajectory to regenerate)"
        from convert_trajectory import convert_batches
        new_sessions, new_gold, _, _ = convert_batches(upstream["trajectory"])
        return (new_sessions, new_gold), None
    converters = {"openhands-feedback": ("openhands", "convert_openhands_feedback"),
                  "swe-gym": ("swe_gym", "convert_swe_gym"),
                  "noseyparker": ("noseyparker", "convert_noseyparker"),
                  "infra-config": ("infra_config", "convert_infra_config")}
    if source in converters:
        flag, module = converters[source]
        if upstream.get(flag) is None:
            return None, f"skipped (pass --{flag.replace('_', '-')} to regenerate)"
        new_sessions, new_gold, _, _ = __import__(module).convert(upstream[flag])
        return (new_sessions, new_gold), None
    return None, f"skipped (unknown source {source!r})"


def check_trajectory_batches(sessions: list[dict], batches: list[Path], errors: list[str]) -> bool:
    """The batches given are exactly those the file's sessions came from; otherwise regenerating proves nothing."""
    recorded = {s["meta"].get("batch") for s in sessions if isinstance(s.get("meta"), dict)}
    given = Counter(b.name for b in batches)
    ok = True
    if repeated := sorted(n for n, k in given.items() if k > 1):
        errors.append(f"--trajectory: batch given more than once: {', '.join(repeated)}")
        ok = False
    if missing := sorted(map(str, recorded - set(given))):
        errors.append(f"--trajectory: sessions come from batches not given: {', '.join(missing)}")
        ok = False
    if extra := sorted(set(given) - recorded):
        errors.append(f"--trajectory: batches given that no session comes from: {', '.join(extra)}")
        ok = False
    return ok


def check_reproduction(paths: tuple[Path, Path], rows, errors: list[str]):
    with tempfile.TemporaryDirectory() as directory:
        for path, new_rows in zip(paths, rows):
            fresh = Path(directory) / path.name
            write_jsonl(fresh, new_rows)
            if fresh.read_bytes() != path.read_bytes():
                errors.append(f"{path.name}: differs from a fresh build (edited or stale)")


def gold_path_for(sessions_path: Path) -> Path:
    name = sessions_path.name
    if not name.startswith("sessions"):
        raise ValueError(f"cannot derive the gold file from {name}; pass --gold")
    folder = sessions_path.parent
    if folder.name == "data_test":
        folder = folder.with_name("data_answer")
    return folder / ("gold" + name[len("sessions"):])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("sessions", type=Path, nargs="?", default=Path(__file__).resolve().parents[1] / "data_test" / "sessions.jsonl")
    parser.add_argument("--gold", type=Path, help="default: data_test/sessions*.jsonl -> data_answer/gold*.jsonl")
    parser.add_argument("--creddata", type=Path, help="CredData checkout, to regenerate sessions_from_CredData.jsonl")
    parser.add_argument("--privesc", type=Path, help="privesc-llm-data copy, to regenerate sessions_from_privesc-llm-data.jsonl")
    parser.add_argument("--nemotron", type=Path, help="Nemotron-PII copy, to regenerate sessions_from_Nemotron-PII.jsonl")
    parser.add_argument("--openhands", type=Path, help="openhands-feedback copy, to regenerate sessions_from_openhands-feedback.jsonl")
    parser.add_argument("--swe-gym", type=Path, help="SWE-Gym trajectories copy, to regenerate sessions_from_SWE-Gym.jsonl")
    parser.add_argument("--noseyparker", type=Path, help="noseyparker checkout, to regenerate sessions_from_noseyparker.jsonl")
    parser.add_argument("--infra-config", type=Path, help="build_infra_config.py output folder, to regenerate sessions_from_infra-config.jsonl")
    parser.add_argument("--trajectory", type=Path, nargs="+", metavar="BATCH",
                        help="metric-task batch folders, to regenerate sessions_from_trajectory.jsonl; give every "
                             "batch its sessions name in meta.batch, no more and no fewer")
    parser.add_argument("--skip-rebuild", action="store_true", help="skip the byte-reproduction check")
    args = parser.parse_args()
    gold_path = args.gold or gold_path_for(args.sessions)

    errors: list[str] = []
    sessions = read_jsonl(args.sessions, errors)
    gold = read_jsonl(gold_path, errors)
    texts = check_sessions(sessions, args.sessions.name, errors)
    source, origin = check_meta(sessions, args.sessions.name, errors)
    spans = check_gold(gold, texts, gold_path.name, errors)
    check_labels(spans, texts, errors)
    check_coverage(spans, texts, errors, excluded_on_purpose(args.sessions), source=source)
    reproduction = "skipped"
    if (not args.skip_rebuild and sessions and source == "agent-trajectory" and args.trajectory
            and not check_trajectory_batches(sessions, args.trajectory, errors)):
        reproduction = "failed (batches differ)"
    elif not args.skip_rebuild and sessions:
        rows, reproduction = regenerate(sessions, source, origin, args.creddata, args.privesc,
                                        {"nemotron": args.nemotron, "openhands": args.openhands,
                                         "swe_gym": args.swe_gym, "noseyparker": args.noseyparker,
                                         "infra_config": args.infra_config,
                                         "trajectory": args.trajectory})
        if rows is not None:
            check_reproduction((args.sessions, gold_path), rows, errors)
            reproduction = "passed"

    if errors:
        print(f"FAILED: {len(errors)} problem(s)", file=sys.stderr)
        for e in errors:
            print("  " + e, file=sys.stderr)
        sys.exit(1)

    positive = {(s[0], s[1]) for s in spans}
    print(json.dumps({
        "files": [args.sessions.name, gold_path.name],
        "source": source,
        "origin": origin,
        # one list, or every distinct one when the file mixes splits
        "allowed_use": uses[0] if len(uses := sorted({tuple(s["meta"].get("allowed_use") or [])
                                                       for s in sessions if isinstance(s.get("meta"), dict)})) == 1
        else [list(u) for u in uses],
        "sessions": len(sessions),
        "items": len(texts),
        "items_with_spans": len(positive),
        "items_without_spans": len(texts) - len(positive),
        "spans": len(spans),
        "spans_by_type": dict(sorted(Counter(s[4] for s in spans).items())),
        "labeling": "passed",
        "reproduction": reproduction,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
