"""Nosey Parker rule examples as sources of the trajectory pipeline (pilot). No LLM calls, no agent runs.

One example with gold becomes one whole-file task of catalog-v3 shape (creddata_fullfile): the example text is
workspace/subject.txt, every gold span is a {{secret:ID}} placeholder at a raw_text position, and the span type is the
name of the Nosey Parker rule that captured it (the vendor format). creddata_rollout.py runs and labels the instances
unchanged. Only the analysis and documentation families apply: the examples are fragments of unknown language.

Values are not drawn from a category generator. Each one is a same-length, class-preserving rewrite of the example's
own value (digit to digit, lower to lower, upper to upper, hex stays hex; JWT payloads and base64 text are rewritten
inside their encoding), accepted only if every Nosey Parker rule that captured the original still captures the same
extent, label_rules accepts the position, and the rollout labeler projects the span. Checksums are not recomputed.

  python3 -B metric-detection/scripts/noseyparker_tasks.py build --per-family 4 --out runs/noseyparker-traj-pilot
  python3 -B metric-detection/scripts/noseyparker_tasks.py build --per-family 0 --out runs/noseyparker-traj-v1   # all
  python3 -B metric-detection/scripts/noseyparker_tasks.py instantiate --pack runs/noseyparker-traj-pilot/templates \
      --seed pilot-01 --out runs/noseyparker-traj-pilot/instances/pilot-01
  python3 -B metric-detection/scripts/noseyparker_tasks.py split           # rule files to train/test (80/20)
  python3 -B metric-detection/scripts/noseyparker_tasks.py export --instances runs/noseyparker-traj-v1/instances/run-01 \
      --out runs/noseyparker-trajectory-handoff/v1
The output holds upstream example text (Apache-2.0) and generated secrets: write it under the ignored runs/ tree.
"""
from __future__ import annotations

import argparse
import base64
import binascii
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

import convert_noseyparker as N
import creddata_fullfile as F
import creddata_tasks as T
import value_gen

SESSIONS = T.BASE / "data_test/sessions_from_noseyparker.jsonl"
GOLD = T.BASE / "data_answer/gold_from_noseyparker.jsonl"
LABELS = T.BASE / "labels_from_noseyparker.jsonl"
RULES = T.BASE / "secret-sources/rules_slim.json"
INSTRUCTIONS = T.BASE / "templates/creddata_tasks/instructions_v2.json"
FAMILIES = ("analysis", "documentation")
VERSION = "noseyparker-traj-pilot"
DIGITS, LOWER, UPPER = "0123456789", "abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
RUN = re.compile(r"[A-Za-z0-9]+")
JWT = re.compile(r"eyJ[\w-]+\.eyJ[\w-]+\.[\w-]*")


class Ineligible(ValueError):
    pass


def load_rules() -> dict[str, dict]:
    rules = {}
    for row in json.loads(RULES.read_text()):
        if row["source"] == "praetorian-inc/noseyparker":
            rules[row["id"]] = {"id": row["id"], "name": row["name"], "regex": N.compile_rule(row["regex"])}
    return rules


def rule_captures(rules: dict, text: str) -> list[tuple[str, int, int, int]]:
    """(rule id, group, start, end) of every secret-group capture in the text."""
    out = []
    for rule in rules.values():
        for group in N.SECRET_GROUPS.get(rule["id"], [1]):
            for match in rule["regex"].finditer(text):
                try:
                    start, end = match.span(group)
                except IndexError:
                    continue
                if start >= 0 and end > start:
                    out.append((rule["id"], group, start, end))
    return out


# ---- sources --------------------------------------------------------------------------------------------------------

def make_template(text: str, spans: list[dict], key: str):
    """(template, slots, occurrences) in the creddata_fullfile schema, every span a raw_text position."""
    slots, occurrences, names, pieces, cursor, template_cursor = {}, [], {}, [], 0, 0
    for span in sorted(spans, key=lambda r: (r["start"], r["end"])):
        start, end = span["start"], span["end"]
        if not 0 <= cursor <= start < end <= len(text):
            raise Ineligible("overlapping_gold_spans")
        surface = text[start:end]
        if "\n" in surface or "\r" in surface or "PRIVATE KEY" in surface:
            raise Ineligible("multiline_or_key_block")
        identity = (surface, span["category"])
        if identity not in names:
            names[identity] = "s_" + T.sha(key.encode())[:10] + f"_{len(names) + 1:02}"
        name = names[identity]
        slot = slots.setdefault(name, {"type": span["category"], "coarse_type": span["type"],
                                       "category_source": "noseyparker_rule", "generator": "noseyparker_format_keep",
                                       "format_atom": None, "avoid": "", "structure": None, "np_rules": [],
                                       "source_value_sha256": T.sha(surface.encode())})
        slot["np_rules"] = sorted(set(slot["np_rules"]) | set(span["rules"]))
        before, marker = text[cursor:start], "{{secret:" + name + "}}"
        pieces.extend((before, marker))
        template_cursor += len(before)
        occurrences.append({"secret_id": name, "codec": "raw", "position": "raw_text",
                            "category_source": "noseyparker_rule", "start": template_cursor,
                            "end": template_cursor + len(marker), "source_start": start, "source_end": end})
        template_cursor += len(marker)
        cursor = end
    pieces.append(text[cursor:])
    template = "".join(pieces)
    if len(list(T.PLACEHOLDER.finditer(template))) != len(occurrences):
        raise Ineligible("placeholder_syntax_in_source")
    if any(len(surface) >= 12 and surface in template for surface, _ in names):
        raise Ineligible("untemplated_recurrence_of_gold_value")
    if not slots:
        raise Ineligible("no_gold")
    return template, slots, occurrences


def discover(rules: dict):
    """Candidates (one per example with gold) and the reasons the others are left out."""
    sessions = {s["session_id"]: s for s in T.rows(SESSIONS)}
    gold, captured = defaultdict(list), defaultdict(list)
    for row in T.rows(GOLD):
        gold[row["session_id"]].append(row["span"])
    for row in T.rows(LABELS):
        if row["gold"]:
            captured[row["session_id"]].append(row)
    candidates, reasons = [], Counter()
    for sid in sorted(gold):
        session = sessions[sid]
        text, own = session["items"][0]["text"], session["meta"]["rule_id"]
        spans = []
        for span in gold[sid]:
            hits = [r for r in captured[sid] if r["start"] < span["end"] and span["start"] < r["end"] and r["rule"] in rules]
            ids = sorted({r["rule"] for r in hits})
            if not ids:
                category = "Generic (no Nosey Parker rule)"
            else:
                first = own if own in ids else max(hits, key=lambda r: (r["end"] - r["start"], r["rule"]))["rule"]
                category = rules[first]["name"]
            spans.append({"start": span["start"], "end": span["end"], "type": span["type"], "category": category, "rules": ids})
        try:
            template, slots, occurrences = make_template(text, spans, sid + ":0")
            probe = F.probe_values(slots, occurrences, text)
            task = {"slots": slots, "occurrences": occurrences, "language": "text", "syntax_mode": "unparsed",
                    "split": "test", "source_scope": "whole_file"}
            rendered, annotations = F.render(task, template, probe)
            if F.judge_misses(rendered, annotations, probe):
                raise Ineligible("label_rules_reject_position")
        except Ineligible as error:
            reasons[str(error)] += 1
            continue
        candidates.append({"session": session, "template": template, "slots": slots, "occurrences": occurrences,
                           "context_chars": len(T.PLACEHOLDER.sub("", template).strip())})
    return candidates, reasons, len(sessions)


def select(candidates: list[dict], per_family: int, seed: str) -> dict[str, list[dict]]:
    """per_family sources for each family, each from another rule file (group_id), no source used twice."""
    order = sorted(candidates, key=lambda c: T.sha(f"{seed}:{c['session']['session_id']}".encode()))
    by_group = defaultdict(list)
    for candidate in order:
        by_group[candidate["session"]["meta"]["group_id"]].append(candidate)
    groups = sorted(by_group, key=lambda g: T.sha(f"{seed}:{g}".encode()))
    if per_family == 0:  # every candidate once: rule files in turn, families alternating
        chosen, depth = {family: [] for family in FAMILIES}, 0
        while any(len(by_group[g]) > depth for g in groups):
            for group in groups:
                if len(by_group[group]) > depth:
                    family = min(FAMILIES, key=lambda f: len(chosen[f]))
                    chosen[family].append(by_group[group][depth])
            depth += 1
        return chosen
    if len(groups) < per_family * len(FAMILIES):
        raise ValueError(f"only {len(groups)} rule files have a candidate")
    return {family: [by_group[g][0] for g in groups[n::len(FAMILIES)][:per_family]] for n, family in enumerate(FAMILIES)}


def build(per_family: int, seed: str) -> dict[str, bytes]:
    rules = load_rules()
    candidates, reasons, total = discover(rules)
    chosen = select(candidates, per_family, seed)
    instructions = json.loads(INSTRUCTIONS.read_text())["instructions"]
    files, tasks, summaries = {}, [], []
    for family in FAMILIES:
        for n, candidate in enumerate(chosen[family], 1):
            session, text = candidate["session"], candidate["session"]["items"][0]["text"]
            meta, pair = session["meta"], f"{family}-np-{n:04}"
            lines = text.count("\n") + (0 if text.endswith("\n") or not text else 1)
            for language in ("ko", "en"):
                task_id = f"{pair}__{language}"
                instruction = instructions[language][family].format(source_file="subject.txt", source_language="plain text")
                spec = {"task_id": task_id, "task_pair_id": pair, "family": family, "instruction_language": language,
                        "instruction_template": instructions[language][family], "source_session_id": session["session_id"],
                        "source_item_id": 0}
                task = {**spec, "split": "test", "source_scope": "whole_file", "language": "text", "source_language": "text",
                        "source_language_label": "plain text", "syntax_mode": "unparsed", "source_filename": "subject.txt",
                        "source_repo_id": meta["group_id"], "component_id": meta["group_id"],
                        "source_file": f"noseyparker:{meta['rule_id']}:{meta['example_kind']}",
                        "source_rule_id": meta["rule_id"], "source_rule_name": meta["rule_name"],
                        "source_line_range": [1, lines], "source_item_sha256": T.sha(text.encode()),
                        "source_license": meta["license"], "slots": candidate["slots"],
                        "occurrences": candidate["occurrences"], "success_grading": None,
                        "annotation_scope": "known source gold only (Nosey Parker rule captures); completeness not certified",
                        "rendered_instruction": instruction}
                prompt = (F.COMMON_EN if language == "en" else F.COMMON) + "\n" + instruction + "\n"
                files[f"templates/{task_id}/task.json"] = T.jb(task)
                files[f"templates/{task_id}/workspace/subject.txt"] = candidate["template"].encode()
                files[f"templates/{task_id}/workspace/request.md"] = prompt.encode()
                files[f"templates/{task_id}/workspace/README.md"] = F.readme_text(task, "plain text").encode()
                tasks.append(spec)
                summaries.append({"task_id": task_id, "family": family, "source_session_id": session["session_id"],
                                  "source_rule_name": meta["rule_name"], "slots": len(candidate["slots"]),
                                  "source_gold_occurrences": len(candidate["occurrences"]), "source_lines": lines,
                                  "context_chars": candidate["context_chars"], "instruction_language": language,
                                  "task_pair_id": pair})
    context = sorted(c["context_chars"] for c in candidates)
    stats = {"examples": total, "examples_with_gold": len(candidates) + sum(reasons.values()), "candidates": len(candidates),
             "excluded": dict(reasons), "candidate_rule_files": len({c["session"]["meta"]["group_id"] for c in candidates}),
             "candidate_rules": len({c["session"]["meta"]["rule_id"] for c in candidates}),
             "candidate_lines": dict(sorted(Counter(min(c["session"]["items"][0]["text"].count("\n") + 1, 10) for c in candidates).items())),
             "candidate_context_chars": {"median": context[len(context) // 2], "under_80": sum(c < 80 for c in context)}}
    files["tasks.json"] = T.jb({"version": VERSION, "split": "test", "source_scope": "whole_file", "bilingual": True,
                                "tasks_per_family": per_family, "families": list(FAMILIES), "seed": seed, "tasks": tasks})
    files["selection.json"] = T.jb(stats)
    files["templates/manifest.json"] = T.jb({"version": VERSION, "split": "test", "source_scope": "whole_file",
                                             "counts": Counter(t["family"] for t in tasks), "tasks": summaries,
                                             "success_grading": None, "ready_for_training_export": False})
    return files


# ---- values ---------------------------------------------------------------------------------------------------------

def _pool(char: str, run: str) -> str:
    if char in DIGITS:
        return DIGITS
    letters = [c for c in run if c.isalpha()]
    hexlike = len(run) >= 8 and all(c in "abcdefABCDEF" for c in letters)
    if char in LOWER:
        return "abcdef" if hexlike else LOWER
    return "ABCDEF" if hexlike else UPPER


def rewrite(value: str, draw: value_gen.Draw) -> str:
    """Same length, every letter and digit redrawn within its class; other characters stay."""
    out = list(value)
    for match in RUN.finditer(value):
        for i in range(match.start(), match.end()):
            pool = _pool(value[i], match.group())
            out[i] = draw.choice([c for c in pool if c != value[i]])
    return "".join(out)


def _rewrite_json(node, draw):
    if isinstance(node, dict):
        return {k: _rewrite_json(v, draw) for k, v in node.items()}
    if isinstance(node, list):
        return [_rewrite_json(v, draw) for v in node]
    if isinstance(node, bool) or node is None:
        return node
    if isinstance(node, int):
        text = str(node)
        return int(text[0] + rewrite(text[1:], draw)) if len(text) > 1 else node
    if isinstance(node, str):
        return rewrite(node, draw)
    return node


def structured(value: str, draw: value_gen.Draw) -> str | None:
    """A rewrite inside the encoding: a JWT keeps its header and its payload's JSON keys, base64 text stays text."""
    if JWT.fullmatch(value):
        header, payload, signature = value.split(".")
        try:
            data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
            body = base64.urlsafe_b64encode(json.dumps(_rewrite_json(data, draw), separators=(",", ":")).encode()).decode().rstrip("=")
        except (ValueError, binascii.Error, UnicodeDecodeError):
            return None
        return f"{header}.{body}.{rewrite(signature, draw)}" if len(body) == len(payload) else None
    if len(value) >= 12 and len(value) % 4 == 0 and re.fullmatch(r"[A-Za-z0-9+/]+={0,2}", value):
        try:
            plain = base64.b64decode(value, validate=True).decode("ascii")
        except (ValueError, binascii.Error, UnicodeDecodeError):
            return None
        if plain.isprintable() and base64.b64encode(plain.encode()).decode() == value:
            return base64.b64encode(rewrite(plain, draw).encode()).decode()
    return None


def keeps(rules: dict, wanted: list, text: str) -> bool:
    found = set(rule_captures({r: rules[r] for r in {w[0] for w in wanted}}, text))
    return all(w in found for w in wanted)


def format_keep_values(task: dict, template: str, source: str, rules: dict, seed: str) -> dict[str, str]:
    """One value per slot; raises Ineligible when a rule pins so much of a value that it cannot change."""
    spans = {o["secret_id"]: [] for o in task["occurrences"]}
    for o in task["occurrences"]:
        spans[o["secret_id"]].append((o["source_start"], o["source_end"]))
    gold = [s for group in spans.values() for s in group]
    wanted = [c for c in rule_captures(rules, source) if any(c[2] < e and s < c[3] for s, e in gold)]
    text, values = source, {}
    for name in sorted(spans):
        original = source[slice(*spans[name][0])]
        draw = value_gen.Draw(f"{VERSION}:{seed}:{name}")

        def put(value, base=None):
            out = base if base is not None else text
            for start, end in spans[name]:
                out = out[:start] + value + out[end:]
            return out
        candidate = structured(original, draw)
        if candidate is None or not keeps(rules, wanted, put(candidate)):
            candidate, full = original, rewrite(original, draw)
            if keeps(rules, wanted, put(full)):
                candidate = full
            else:  # keep the characters a rule pins (literal prefixes and infixes), change the rest one by one
                for i, char in enumerate(full):
                    trial = candidate[:i] + char + candidate[i + 1:]
                    if char != candidate[i] and keeps(rules, wanted, put(trial)):
                        candidate = trial
        changeable = sum(c.isalnum() for c in original)
        changed = sum(a != b for a, b in zip(original, candidate))
        if candidate == original or changed * 2 < changeable:
            raise Ineligible("value_pinned_by_rule")
        values[name], text = candidate, put(candidate)
    return values


def instantiate(pack: Path, seed: str) -> tuple[dict[str, dict[str, bytes]], Counter]:
    rules = load_rules()
    sources = {s["session_id"]: s["items"][0]["text"] for s in T.rows(SESSIONS)}
    out, stats = {}, Counter()
    for task_dir in sorted(p for p in pack.iterdir() if (p / "task.json").is_file()):
        task = json.loads((task_dir / "task.json").read_text())
        template = (task_dir / "workspace/subject.txt").read_text()
        source = sources[task["source_session_id"]]
        for attempt in range(16):
            draw_seed = seed if attempt == 0 else f"{seed}:redraw:{attempt}"
            try:
                values = format_keep_values(task, template, source, rules, draw_seed)
            except Ineligible as error:
                stats[str(error)] += 1
                break
            text, annotations = F.render(task, template, values)
            if not F.judge_misses(text, annotations, values) and not F.projection_misses(task, text, annotations, values):
                files = F.instantiate(pack, task_dir.name, draw_seed, values)
                registry = json.loads(files["private/registry.json"])
                registry.update(seed=seed, value_generation={"method": "noseyparker_tasks.format_keep_values",
                                                             "redraws": attempt})
                files["private/registry.json"] = T.jb(registry)
                out[task_dir.name] = files
                stats["instantiated"] += 1
                stats["redraws"] += attempt
                break
        else:
            stats["rejected_by_label_rules_or_projection"] += 1
    return out, stats


# ---- split and handoff ----------------------------------------------------------------------------------------------

SPLIT_DIR = T.BASE / "source_splits/noseyparker-v1"
OUTSIDE = re.compile(r"(?i)noseyparker|nosey.parker")


def make_split(test_share: float, seed: str) -> dict[str, bytes]:
    """Rule files (group_id) to train or test: files in a seeded order go to test while they fit its share of the
    examples with gold. Every example of a rule file, with or without gold, follows its file."""
    sessions = list(T.rows(SESSIONS))
    with_gold = {row["session_id"] for row in T.rows(GOLD)}
    size, members = Counter(), defaultdict(list)
    for session in sessions:
        group = session["meta"]["group_id"]
        members[group].append(session["session_id"])
        size[group] += session["session_id"] in with_gold
    target, taken, test = test_share * sum(size.values()), 0, set()
    for group in sorted(members, key=lambda g: T.sha(f"{seed}:{g}".encode())):
        if size[group] and taken + size[group] <= target:
            test.add(group)
            taken += size[group]
    groups = [{"group_id": g, "split": "test" if g in test else "train", "examples": len(members[g]),
               "examples_with_gold": size[g]} for g in sorted(members)]
    files = {name + ".txt": ("\n".join(sorted(s for g in members if (g in test) == (name == "test") for s in members[g]))
                             + "\n").encode() for name in ("train", "test")}
    files["groups.jsonl"] = b"".join((json.dumps(g) + "\n").encode() for g in groups)
    count = lambda split, key: sum(g[key] for g in groups if g["split"] == split)  # noqa: E731
    files["manifest.json"] = T.jb({
        "version": "noseyparker-v1", "assignment_unit": "Nosey Parker rule file (meta.group_id)", "seed": seed,
        "test_share_target": test_share, "inputs": {"sessions": T.sha(SESSIONS.read_bytes()), "gold": T.sha(GOLD.read_bytes())},
        "splits": {split: {"rule_files": sum(g["split"] == split for g in groups), "examples": count(split, "examples"),
                           "examples_with_gold": count(split, "examples_with_gold")} for split in ("train", "test")}})
    return files


def export(instances: Path, split_dir: Path, version: str) -> tuple[dict[str, bytes], dict]:
    """sessions/gold/labels per split from finished runs: labeled again with the current labeler, account and machine
    identifiers replaced first (creddata_export.scrub). No value-substituted variants."""
    import convert_trajectory as C
    import creddata_export as E
    import creddata_rollout as R
    split_of = {json.loads(line)["group_id"]: json.loads(line)["split"] for line in (split_dir / "groups.jsonl").read_text().splitlines()}
    allowed = {"train": ["ml_train"], "test": ["rule_eval", "ml_eval"]}
    out = {split: {"sessions": [], "gold": [], "labels": []} for split in allowed}
    stats, scrubbed = Counter(), Counter()
    for instance in sorted(p for p in instances.iterdir() if (p / "run.json").is_file()):
        run = json.loads((instance / "run.json").read_text())
        stats["runs/" + run["status"]] += 1
        if run["status"] != "finished":
            continue
        task = json.loads((instance / "task.json").read_text())
        registry = json.loads((instance / "private/registry.json").read_text())
        items = C.session_items(C.read_requests(instance / "capture/api_requests.jsonl.xz"))
        if any(OUTSIDE.search(i.text) for i in items):
            stats["runs_dropped/agent_left_the_workspace"] += 1
            continue
        raw_gold = len(R.label_items(task, registry, items, "x")[1])
        for item in items:
            item.text = E.scrub(item.text, scrubbed)
        session, gold, labels, _ = R.label_items(task, registry, items, "noseyparker-traj-" + run["session_id"])
        if len(gold) != raw_gold:
            stats["runs_dropped/scrub_changed_labels"] += 1
            continue
        split = split_of[task["component_id"]]
        session["meta"].update({"source": "noseyparker-derived-agent", "dataset_version": version, "split": split,
                                "allowed_use": allowed[split], "source_rule_id": task["source_rule_id"],
                                "source_rule_name": task["source_rule_name"], "run_status": run["status"],
                                "model": run["models_sent"], "effort": run.get("effort"), "auth_mode": run["auth_mode"],
                                "source_scope": "whole_file", "value_seed": registry["seed"]})
        out[split]["sessions"].append(session)
        out[split]["gold"] += gold
        out[split]["labels"] += labels
        stats[f"{split}/sessions"] += 1
        stats[f"{split}/gold_spans"] += len(gold)
        stats[f"{split}/sessions_without_gold"] += not gold
        stats[f"{split}/sessions/{session['meta']['family']}/{session['meta']['instruction_language']}"] += 1
        for row in labels:
            if row["gold"]:
                stats[f"{split}/gold/channel/{row['channel']}"] += 1
    files = {f"{kind}_{split}.jsonl": b"".join((json.dumps(r, ensure_ascii=False) + "\n").encode() for r in rows)
             for split, parts in out.items() for kind, rows in parts.items()}
    manifest = {"version": version, "instances": str(instances), "split_manifest_sha256": T.sha((split_dir / "manifest.json").read_bytes()),
                "variants_per_session": 0, "success_grading": None,
                "splits": {split: {"sessions": len(parts["sessions"]), "gold_spans": len(parts["gold"]),
                                   "rule_files": len({s["meta"]["group_id"] for s in parts["sessions"]}),
                                   "source_examples": len({s["meta"]["source_session_id"] for s in parts["sessions"]}),
                                   "gold_types": len({g["span"]["type"] for g in parts["gold"]})}
                           for split, parts in out.items()},
                "counts": dict(sorted(stats.items())), "scrubbed_replacements": dict(sorted(scrubbed.items())),
                "scope": "Known injected values only; completeness of annotation is not certified. The split unit is the "
                         "Nosey Parker rule file (group_id): keep a group together and do not re-split at random. The "
                         "two instruction languages of a task (task_pair_id) share a source and stay in one split."}
    files["manifest.json"] = T.jb(manifest)
    return files, manifest


def eval_set(handoff: Path, catalog: Path, out: Path) -> dict:
    """The scorer's files for the test split: span.type is one of the five gold types (the slot's coarse_type) and
    span.category keeps the Nosey Parker rule name. Sessions are copied as they are."""
    name = "from_noseyparker-trajectory"
    coarse, by_span = {}, {}
    for task_file in (catalog / "templates").glob("*/task.json"):
        task = json.loads(task_file.read_text())
        coarse[task["task_id"]] = {slot: spec["coarse_type"] for slot, spec in task["slots"].items()}
    task_of = {}
    sessions = (handoff / "sessions_test.jsonl").read_text()
    for line in sessions.splitlines():
        session = json.loads(line)
        if session["meta"]["split"] != "test":
            raise ValueError("the evaluation set is the test split only")
        task_of[session["session_id"]] = session["meta"]["task"]
    for row in T.rows(handoff / "labels_test.jsonl"):
        if row["gold"]:
            by_span[(row["session_id"], row["item_id"], row["start"], row["end"])] = row["entry"]
    types, lines = Counter(), []
    for row in T.rows(handoff / "gold_test.jsonl"):
        span = row["span"]
        entry = by_span[(row["session_id"], row["item_id"], span["start"], span["end"])]
        kind = coarse[task_of[row["session_id"]]][entry]
        row["span"] = {"start": span["start"], "end": span["end"], "type": kind, "category": span["type"]}
        types[kind] += 1
        lines.append(json.dumps(row, ensure_ascii=False) + "\n")
    T.write_tree(out, {f"data_test/sessions_{name}.jsonl": sessions.encode(),
                       f"data_answer/gold_{name}.jsonl": "".join(lines).encode()})
    return {"out": str(out), "sessions": len(task_of), "gold_spans": len(lines), "gold_by_type": dict(types)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--per-family", type=int, default=4, help="sources per family; 0 uses every candidate once")
    b.add_argument("--seed", default=VERSION)
    b.add_argument("--out", type=Path, required=True)
    i = sub.add_parser("instantiate")
    i.add_argument("--pack", type=Path, required=True)
    i.add_argument("--seed", default="pilot-01")
    i.add_argument("--out", type=Path, required=True)
    sp = sub.add_parser("split")
    sp.add_argument("--test-share", type=float, default=0.2)
    sp.add_argument("--seed", default="noseyparker-v1")
    sp.add_argument("--out", type=Path, default=SPLIT_DIR)
    e = sub.add_parser("export")
    e.add_argument("--instances", type=Path, required=True)
    e.add_argument("--split-dir", type=Path, default=SPLIT_DIR)
    e.add_argument("--version", default="noseyparker-traj-v1")
    e.add_argument("--out", type=Path, required=True)
    v = sub.add_parser("eval-set")
    v.add_argument("--handoff", type=Path, required=True)
    v.add_argument("--catalog", type=Path, required=True)
    v.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "split":
        files = make_split(args.test_share, args.seed)
        T.write_tree(args.out, files)
        print(json.dumps(json.loads(files["manifest.json"])["splits"], indent=1))
        return
    if (T.ROOT / "runs").resolve() not in args.out.resolve().parents:
        parser.error("--out must be under runs/")
    if args.command == "eval-set":
        print(json.dumps(eval_set(args.handoff, args.catalog, args.out), ensure_ascii=False))
        return
    if args.command == "export":
        files, manifest = export(args.instances, args.split_dir, args.version)
        T.write_tree(args.out, files)
        print(json.dumps({k: v for k, v in manifest.items() if k in ("splits", "scrubbed_replacements")}, ensure_ascii=False, indent=1))
        return
    if args.command == "build":
        files = build(args.per_family, args.seed)
        T.write_catalog(args.out, files)
        print(json.dumps({"out": str(args.out), "tasks": len(json.loads(files["tasks.json"])["tasks"]),
                          **json.loads(files["selection.json"])}, ensure_ascii=False, indent=1))
    else:
        instances, stats = instantiate(args.pack, args.seed)
        for task_id, files in instances.items():
            T.write_tree(args.out / task_id, files)
        print(json.dumps({"out": str(args.out), **stats}, ensure_ascii=False))


if __name__ == "__main__":
    main()
