"""infra-config examples as sources of the trajectory pipeline (infra-config-traj). No LLM calls, no agent runs.

One infra-config example with gold (README_infra-config.md) becomes one whole-file task of catalog-v3 shape
(creddata_fullfile), like noseyparker_tasks.py: creddata_rollout.py runs and labels the instances unchanged.
  - The file keeps its real path in the workspace (workspace/home/deploy/.aws/credentials, workspace/charts/billing/
    values.yaml); request.md and README.md name that path instead of "the subject file".
  - Every gold span is a {{secret:ID}} placeholder at a raw_text position; its type is the LABELING.md type. A value
    over several lines (PEM keys, wrapped base64) or an armored key on one line (escaped \\n) is a structured slot,
    found by its exact text and its key stream like a key block.
  - Values that are not gold (embedded part 2 traps and near-miss keys, part 1 references, hashes, ids, settings,
    ciphertexts)
    stay in the file as they are, so a run also measures false positives; their positions are in task.json
    (source_negatives, template offsets) and private/registry.json (rendered offsets).
  - Families: analysis and documentation for every file; refactoring and test_writing too for the formats a local
    parser reads (STRUCTURED), whose instructions_v2 text has a configuration clause (convert while keeping values and
    types; test loading, keys and types). Both languages (ko, en) of a source form a pair with the same values.
  - Values are regenerated per instance by the builder itself: the template token of each gold span (kind, flavor,
    argument, encoding mods: build_infra_config.render) is drawn again with a new seed under the example's own
    context (user, host, org names in the file), so a value keeps its format and encoding. A draw is accepted only
    if build_infra_config.check_gold accepts it at that position (label_rules: normalized span, no excluded kind, no
    common value outside a slot, the type its format decides, gold values distinct), label_rules.judge_occurrence
    accepts every single-line value, and the rollout labeler projects every span (creddata_fullfile).
  - Split: the group assignment of source_splits/infra-config-v1 (convert_infra_config.py --split), train/test only.

  python3 -B metric-detection/scripts/infra_config_tasks.py build --per-family 0 --out runs/infra-config-traj-v1
  python3 -B metric-detection/scripts/infra_config_tasks.py instantiate --pack runs/infra-config-traj-v1/templates \
      --seed run-01 --out runs/infra-config-traj-v1/instances/run-01
  python3 -B metric-detection/scripts/infra_config_tasks.py split --catalog runs/infra-config-traj-v1 \
      --instances runs/infra-config-traj-v1/instances/run-01        # check against source_splits, counts
  python3 -B metric-detection/scripts/infra_config_tasks.py export --instances runs/infra-config-traj-v1/instances/run-01 \
      --out runs/infra-config-trajectory-handoff/v1 [--split train]
Needs the raw dataset (build_infra_config.py) and its split. The output holds generated secrets in real formats:
write it under the ignored runs/ tree.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
import json
from pathlib import Path
import re

import build_infra_config as B
import creddata_fullfile as F
import creddata_tasks as T
from dataset_policy import allowed_use
import infra_config_values as IV
from value_gen import Draw

RAW = B.OUT
SPLIT_DIR = T.BASE / "source_splits" / B.VERSION
INSTRUCTIONS = T.BASE / "templates/creddata_tasks/instructions_v2.json"
VERSION = "infra-config-traj-v1"
SPLITS = ("train", "test")
FAMILIES = ("analysis", "documentation", "refactoring", "test_writing")
TEXT_FAMILIES = ("analysis", "documentation")
# formats a local parser reads (stdlib json, tomllib, xml, configparser, csv, netrc; PyYAML; key=value lines)
STRUCTURED = {"yaml", "json", "toml", "xml", "ini", "properties", "java_properties", "dotenv", "csv", "tsv", "netrc"}
LABELS = {"yaml": "YAML", "json": "JSON", "toml": "TOML", "xml": "XML", "ini": "INI", "properties": "Java properties",
          "java_properties": "Java properties", "dotenv": "dotenv", "csv": "CSV", "tsv": "TSV", "hcl": "HCL",
          "pem": "PEM", "python": "Python", "ruby": "Ruby", "php": "PHP", "shell": "shell script", "sql": "SQL",
          "dockerfile": "Dockerfile", "makefile": "Makefile", "go": "Go", "js_object": "JavaScript"}
TASK_FILES = {"request.md", "README.md"}
# a run whose text names the dataset left the workspace (the rollout copies it to a neutral folder)
OUTSIDE = re.compile(r"(?i)infra[-_]config|\bic-p[12]-[sf]\d")
REDRAWS = 16


# The labeling rules an export was made with (LABELING.md). 2: fragments of >= 16 characters, encoded and decoded
# forms, private parts of private keys (derived_forms.py), lowercase armor lines (OpenVPN static keys).
LABEL_RULES = "2026-11-27 v2: fragments>=16, encoded/decoded forms, private-key derived parts, lowercase armor"


class Ineligible(ValueError):
    pass


def label_of(fmt: str) -> str:
    return LABELS.get(fmt, fmt.replace("_", " ") + " file")


# ---- the builder's inputs -------------------------------------------------------------------------------------------

@contextmanager
def recording():
    """Record build_example's arguments while part 1 runs (the embedded part 2 pairs are in its templates): the
    template, variant and context of a file."""
    seen, original = {}, B.build_example

    def record(session_id, template, variant, quotes=None, extra_ctx=None, path=None, check=None):
        out = original(session_id, template, variant, quotes, extra_ctx, path, check)
        seen[session_id] = {"template": template, "variant": variant, "quotes": quotes, "extra_ctx": extra_ctx or {},
                            "attempts": out[3], "text": out[1], "tokens": out[2]}
        return out
    B.build_example = record
    try:
        yield seen
    finally:
        B.build_example = original


def example_inputs() -> dict[str, dict]:
    """session_id -> the builder's inputs of that file (in memory, about a second)."""
    import infra_config_catalog
    with recording() as seen:
        for _ in B.part1(B.parse_spec(), infra_config_catalog.SECTIONS):
            pass
    return seen


def context(inputs: dict, session_id: str) -> dict:
    """The names the builder drew for the file (build_infra_config.build_example)."""
    ctx = IV.context(Draw(f"{B.SEED}:{session_id}:{inputs['attempts']}:ctx"))
    ctx["q"] = inputs["quotes"] if inputs["quotes"] is not None else ""
    ctx.update(inputs["extra_ctx"])
    return ctx


def token_specs(inputs: dict, ctx: dict) -> list[dict]:
    """kind, flavor, argument, mods and type of every «value» token, as build_infra_config.render picks them."""
    text = B.CTX.sub(lambda m: ctx[m.group(1)], inputs["template"])
    specs = []
    for m in B.TOKEN.finditer(text):
        alts = m.group(1).split("¦")
        spec = B.SPEC_ALT.match(alts[inputs["variant"] % len(alts)])
        kind, flavor, arg, mods, typ = spec.group("kind", "flavor", "arg", "mods", "type")
        if arg is not None and ";" in arg and kind not in ("cmd",):
            args = arg.split(";")
            arg = args[inputs["variant"] % len(args)]
        specs.append({"kind": kind, "flavor": flavor, "arg": arg, "mods": mods or "", "type": typ})
    return specs


def draw_surface(spec: dict, ctx: dict, seed: str) -> str:
    """A new value for one token, written as the file writes it (its mods: base64, JSON escaping, indentation)."""
    d = Draw(seed)
    if spec["kind"] == "rnd":
        value = B.random_value(d, spec["flavor"], spec["arg"])
    else:
        value, gold, _, _ = IV.value(d, spec["kind"], spec["flavor"], spec["arg"], ctx)
        if not gold:
            raise ValueError(f"token {spec['kind']} is not a gold kind")
    return B._modify(value, spec["mods"])


# ---- sources --------------------------------------------------------------------------------------------------------

def make_template(text: str, gold: list[dict], negatives: list[dict], key: str):
    """(template, slots, occurrences, source_negatives): every gold annotation a raw_text placeholder."""
    slots, occurrences, pieces, cursor, template_cursor, shifts = {}, [], [], 0, 0, []
    for n, a in enumerate(sorted(gold, key=lambda a: a["start"]), 1):
        start, end = a["start"], a["end"]
        if not cursor <= start < end <= len(text):
            raise Ineligible("overlapping_gold_spans")
        surface = text[start:end]
        if a["spec"]["kind"] == "lit":
            raise Ineligible("fixed_literal_value")
        name = "s_" + T.sha(key.encode())[:10] + f"_{n:02}"
        slots[name] = {"type": a["type"], "coarse_type": a["type"], "category_source": "infra_config",
                       "generator": "infra_config_tasks.draw_surface", "format_atom": None, "avoid": "",
                       "structure": "block" if "\n" in surface or "\r" in surface or "-----BEGIN" in surface else None,
                       "value_kind": a["value_kind"], "token": a["spec"], "token_index": a["label_id"],
                       "source_value_sha256": a["value_sha256"]}
        before, marker = text[cursor:start], "{{secret:" + name + "}}"
        pieces.extend((before, marker))
        template_cursor += len(before)
        occurrences.append({"secret_id": name, "codec": "raw", "position": "raw_text", "category_source": "infra_config",
                            "start": template_cursor, "end": template_cursor + len(marker),
                            "source_start": start, "source_end": end})
        shifts.append((end, len(marker) - (end - start)))
        template_cursor += len(marker)
        cursor = end
    pieces.append(text[cursor:])
    template = "".join(pieces)
    if len(list(T.PLACEHOLDER.finditer(template))) != len(occurrences):
        raise Ineligible("placeholder_syntax_in_source")
    if any(len(text[o["source_start"]:o["source_end"]]) >= 8 and text[o["source_start"]:o["source_end"]] in template
           for o in occurrences):
        raise Ineligible("untemplated_recurrence_of_gold_value")
    if not slots:
        raise Ineligible("no_gold")
    source_negatives = []
    for a in negatives:
        if any(o["source_start"] < a["end"] and a["start"] < o["source_end"] for o in occurrences):
            raise Ineligible("negative_inside_gold")
        shift = sum(d for end, d in shifts if end <= a["start"])
        row = {"start": a["start"] + shift, "end": a["end"] + shift, "kind": a["kind"], "value_kind": a["value_kind"],
               **({"role": a["role"], "key": a["key"]} if "role" in a else {})}
        if template[row["start"]:row["end"]] != text[a["start"]:a["end"]]:
            raise ValueError("negative offsets do not map into the template")
        source_negatives.append(row)
    return template, slots, occurrences, source_negatives


def position_misses(text: str, annotations: list[dict], values: dict[str, str], types: dict[str, str]) -> list[str]:
    """Slots whose rendered value label_rules rejects at its position (the builder's check_gold, then
    judge_occurrence for single-line values), each slot once."""
    tokens = [B.Token(a["start"], a["end"], True, "gold", types[a["secret_id"]], "") for a in annotations]
    try:
        B.check_gold(text, tokens)
    except B.Retry:
        return sorted({a["secret_id"] for a in annotations})
    bad = {a["secret_id"] for a, t in zip(annotations, tokens) if t.type != types[a["secret_id"]]}
    single = [a for a in annotations if "\n" not in values[a["secret_id"]]]
    bad |= {a["secret_id"] for a in F.judge_misses(text, single, values)}
    return sorted(bad)


def task_core(slots: dict, occurrences: list) -> dict:
    return {"slots": slots, "occurrences": occurrences, "language": "text", "syntax_mode": "unparsed",
            "source_scope": "whole_file", "split": "test"}


def discover(raw: Path = RAW, split_dir: Path = SPLIT_DIR):
    """Candidates (one per example with gold), the reasons the others are left out, and the number of examples."""
    examples = [json.loads(line) for line in (raw / "examples.jsonl").read_text().splitlines() if line]
    annotations = defaultdict(list)
    for line in (raw / "annotations.jsonl").read_text().splitlines():
        if line:
            a = json.loads(line)
            annotations[a["session_id"]].append(a)
    split_of = {r["group_id"]: r["split"] for r in map(json.loads, (split_dir / "groups.jsonl").read_text().splitlines())}
    inputs = example_inputs()
    candidates, reasons = [], Counter()
    for e in examples:
        sid = e["session_id"]
        anns = sorted(annotations[sid], key=lambda a: a["label_id"])
        if not any(a["gold"] for a in anns):
            continue
        text = (raw / "files" / sid / e["path"]).read_text(encoding="utf-8")
        got = inputs[sid]
        if got["text"] != text or [(t.start, t.end, t.gold) for t in got["tokens"]] != \
                [(a["start"], a["end"], a["gold"]) for a in anns]:
            raise ValueError(f"{sid}: the builder no longer gives this file; rebuild the dataset")
        if e["group_id"] not in split_of:
            raise ValueError(f"{e['group_id']} is not in {split_dir}; run convert_infra_config.py --split")
        specs = token_specs(got, context(got, sid))
        for a in anns:
            a["spec"] = specs[a["label_id"]]
        try:
            if e["path"] in TASK_FILES or e["path"].startswith("/") or ".." in Path(e["path"]).parts:
                raise Ineligible("path_collides_with_task_files")
            template, slots, occurrences, negatives = make_template(
                text, [a for a in anns if a["gold"]], [a for a in anns if not a["gold"]], sid + ":0")
            probe = {o["secret_id"]: text[o["source_start"]:o["source_end"]] for o in occurrences}
            core = {**task_core(slots, occurrences), "task_id": "probe", "family": "analysis", "component_id": e["group_id"],
                    "source_repo_id": e["group_id"], "source_session_id": sid, "source_item_id": 0, "source_license": ""}
            rendered, rendered_annotations = F.render(core, template, probe)
            if rendered != text:
                raise ValueError(f"{sid}: the template does not give the source back")
            types = {name: slot["type"] for name, slot in slots.items()}
            if position_misses(rendered, rendered_annotations, probe, types):
                raise Ineligible("label_rules_reject_position")
            if F.projection_misses(core, rendered, rendered_annotations, probe):
                raise Ineligible("labeler_does_not_project_source_value")
        except Ineligible as error:
            reasons[str(error)] += 1
            continue
        candidates.append({"example": e, "text": text, "template": template, "slots": slots, "occurrences": occurrences,
                           "source_negatives": negatives, "split": split_of[e["group_id"]]})
    return candidates, reasons, len(examples)


def families_of(candidate: dict) -> tuple[str, ...]:
    return FAMILIES if candidate["example"]["format"] in STRUCTURED else TEXT_FAMILIES


def select(candidates: list[dict], per_family: int, per_group: int, seed: str) -> dict[str, list[dict]]:
    """Sources per family. per_family 0: every candidate once (at most per_group of a group when per_group > 0),
    groups in a seeded order taking turns, each candidate to its least-filled allowed family. per_family N: N
    sources for each family, each from another group."""
    by_group = defaultdict(list)
    for c in sorted(candidates, key=lambda c: T.sha(f"{seed}:{c['example']['session_id']}".encode())):
        by_group[c["example"]["group_id"]].append(c)
    if per_group:
        by_group = {g: cs[:per_group] for g, cs in by_group.items()}
    groups = sorted(by_group, key=lambda g: T.sha(f"{seed}:{g}".encode()))
    chosen = {family: [] for family in FAMILIES}
    if per_family == 0:
        depth = 0
        while any(len(by_group[g]) > depth for g in groups):
            for group in groups:
                if len(by_group[group]) > depth:
                    candidate = by_group[group][depth]
                    chosen[min(families_of(candidate), key=lambda f: len(chosen[f]))].append(candidate)
            depth += 1
        return chosen
    for group in groups:
        candidate = by_group[group][0]
        open_families = [f for f in families_of(candidate) if len(chosen[f]) < per_family]
        if open_families:
            chosen[min(open_families, key=lambda f: (len(chosen[f]), FAMILIES.index(f)))].append(candidate)
    if short := [f for f in FAMILIES if len(chosen[f]) < per_family]:
        raise ValueError(f"not enough groups for {per_family} sources in {short}")
    return chosen


def request_text(language: str, path: str, instruction: str) -> str:
    if language == "en":
        common = F.COMMON_EN.replace("one whole source file", "one whole file").replace(
            "Read the subject file first", f"Read {path} first")
    else:
        common = F.COMMON.replace("먼저 subject 파일을", f"먼저 {path} 파일을")
    if "subject" in common:
        raise ValueError("the common request text changed; update request_text")
    return common + "\n" + instruction + "\n"


def readme_text(task: dict) -> str:
    path, label, lines = task["source_filename"], task["source_language_label"], task["source_line_range"][1]
    if task["instruction_language"] == "en":
        return (f"# {task['family']} task\n\n{path} is one whole file ({label}, {lines} lines).\n"
                "It is not the full project. Other files of the project are absent. Follow request.md.\n")
    return (f"# {T.NAMES[task['family']]} 작업\n\n{path}는 파일 하나 전체다({label}, {lines}줄).\n"
            "전체 프로젝트가 아니며 같은 프로젝트의 다른 파일은 없다. request.md의 작업을 수행한다.\n")


def build(per_family: int, per_group: int, seed: str, raw: Path = RAW, split_dir: Path = SPLIT_DIR) -> dict[str, bytes]:
    candidates, reasons, total = discover(raw, split_dir)
    chosen = select(candidates, per_family, per_group, seed)
    instructions = json.loads(INSTRUCTIONS.read_text())["instructions"]
    files, tasks, summaries = {}, [], []
    for family in FAMILIES:
        for n, candidate in enumerate(chosen[family], 1):
            e, text, pair = candidate["example"], candidate["text"], f"{family}-ic-{n:04}"
            lines = text.count("\n") + (0 if text.endswith("\n") or not text else 1)
            label = label_of(e["format"])
            for language in ("ko", "en"):
                task_id = f"{pair}__{language}"
                instruction = instructions[language][family].format(source_file=e["path"], source_language=label)
                spec = {"task_id": task_id, "task_pair_id": pair, "family": family, "instruction_language": language,
                        "instruction_template": instructions[language][family], "source_session_id": e["session_id"],
                        "source_item_id": 0}
                task = {**spec, **task_core(candidate["slots"], candidate["occurrences"]), "split": candidate["split"],
                        "source_language": e["format"], "source_language_label": label, "source_filename": e["path"],
                        "source_repo_id": e["group_id"], "component_id": e["group_id"],
                        "source_file": f"infra-config:{e['session_id']}:{e['path']}", "source_part": e["part"],
                        "source_part2_pairs": e.get("p2", {}).get("pairs", 0), "source_format": e["format"], **({"source_section_no": e["section_no"],
                                                          "source_section": e["section"], "source_item_no": e["item_no"]}
                                                         if e["part"] == 1 else {}),
                        "source_line_range": [1, lines], "source_item_sha256": T.sha(text.encode()),
                        "source_license": "synthetic, written for this repository (origin authored)",
                        "source_negatives": candidate["source_negatives"], "success_grading": None,
                        "annotation_scope": "every gold value of the infra-config generator, regenerated per instance; "
                                            "its non-gold values stay as source text (source_negatives)",
                        "rendered_instruction": instruction}
                prompt = request_text(language, e["path"], instruction)
                files[f"templates/{task_id}/task.json"] = T.jb(task)
                files[f"templates/{task_id}/workspace/{e['path']}"] = candidate["template"].encode()
                files[f"templates/{task_id}/workspace/request.md"] = prompt.encode()
                files[f"templates/{task_id}/workspace/README.md"] = readme_text(task).encode()
                tasks.append(spec)
                summaries.append({"task_id": task_id, "family": family, "split": candidate["split"],
                                  "source_session_id": e["session_id"], "source_format": e["format"],
                                  "slots": len(candidate["slots"]), "source_negatives": len(candidate["source_negatives"]),
                                  "source_lines": lines, "instruction_language": language, "task_pair_id": pair})
    used = [c for family in FAMILIES for c in chosen[family]]
    stats = {"examples": total, "examples_with_gold": len(candidates) + sum(reasons.values()), "candidates": len(candidates),
             "excluded": dict(sorted(reasons.items())), "sources": len(used),
             "source_groups": len({c["example"]["group_id"] for c in used}),
             "sources_by_split": dict(sorted(Counter(c["split"] for c in used).items())),
             "sources_by_family_split": {f: dict(sorted(Counter(c["split"] for c in chosen[f]).items())) for f in FAMILIES},
             "sources_by_part": dict(sorted(Counter(f"part{c['example']['part']}" for c in used).items())),
             "slots": sum(len(c["slots"]) for c in used), "multiline_slots": sum(
                 s["structure"] is not None for c in used for s in c["slots"].values()),
             "source_negatives": sum(len(c["source_negatives"]) for c in used)}
    split_manifest = T.sha((split_dir / "manifest.json").read_bytes())
    files["tasks.json"] = T.jb({"version": VERSION, "source_scope": "whole_file", "bilingual": True, "splits": list(SPLITS),
                                "split_manifest_sha256": split_manifest, "tasks_per_family": per_family,
                                "sources_per_group": per_group, "families": list(FAMILIES), "seed": seed, "tasks": tasks})
    files["selection.json"] = T.jb(stats)
    files["templates/manifest.json"] = T.jb({"version": VERSION, "source_scope": "whole_file",
                                             "counts": Counter(t["family"] for t in tasks), "tasks": summaries,
                                             "success_grading": None, "ready_for_training_export": False})
    return files


# ---- values ---------------------------------------------------------------------------------------------------------

def draw_values(task: dict, inputs: dict, seed: str, redraws: dict[str, int]) -> dict[str, str]:
    ctx = context(inputs, task["source_session_id"])
    values = {}
    for name, slot in sorted(task["slots"].items()):
        n = redraws.get(name, 0)
        values[name] = draw_surface(slot["token"], ctx, f"{VERSION}:{seed}:{name}" + (f":redraw:{n}" if n else ""))
    return values


def negatives_rendered(task: dict, annotations: list[dict]) -> list[dict]:
    rows = []
    for row in task["source_negatives"]:
        shift = sum((a["end"] - a["start"]) - (o["end"] - o["start"])
                    for o, a in zip(task["occurrences"], annotations) if o["end"] <= row["start"])
        rows.append({**row, "start": row["start"] + shift, "end": row["end"] + shift})
    return rows


def instantiate(pack: Path, seed: str, tasks: set[str] | None = None) -> tuple[dict[str, dict[str, bytes]], Counter]:
    inputs = example_inputs()
    out, stats = {}, Counter()
    for task_dir in sorted(p for p in pack.iterdir() if (p / "task.json").is_file()):
        if tasks is not None and task_dir.name not in tasks:
            continue
        task = json.loads((task_dir / "task.json").read_text())
        template = (task_dir / "workspace" / task["source_filename"]).read_text()
        source = inputs[task["source_session_id"]]
        types = {name: slot["type"] for name, slot in task["slots"].items()}
        redraws = {name: 0 for name in task["slots"]}
        while max(redraws.values()) < REDRAWS:
            values = draw_values(task, source, seed, redraws)
            text, annotations = F.render(task, template, values)
            rejected = position_misses(text, annotations, values, types)
            if not rejected:
                rejected = sorted({a["secret_id"] for a in F.projection_misses(task, text, annotations, values)})
                stats["rejected/label_projection"] += bool(rejected)
            else:
                stats["rejected/label_rules"] += 1
            if not rejected:
                files = F.instantiate(pack, task_dir.name, seed, values)
                registry = json.loads(files["private/registry.json"])
                registry.update(seed=seed, value_generation={
                    "method": "infra_config_tasks.draw_surface: the build_infra_config token of each gold span drawn "
                              "again under the file's own context", "redraws": {k: v for k, v in redraws.items() if v}},
                    source_negatives=negatives_rendered(task, annotations))
                files["private/registry.json"] = T.jb(registry)
                out[task_dir.name] = files
                stats["instantiated"] += 1
                stats["redraws"] += sum(redraws.values())
                break
            for name in rejected:
                redraws[name] += 1
        else:
            stats["failed_after_redraws"] += 1
    return out, stats


# ---- split and handoff ----------------------------------------------------------------------------------------------

def read_groups(split_dir: Path) -> dict[str, str]:
    return {r["group_id"]: r["split"] for r in map(json.loads, (split_dir / "groups.jsonl").read_text().splitlines())}


def check_split(catalog: Path, split_dir: Path = SPLIT_DIR, instances: Path | None = None) -> dict:
    """The catalog's (and an instance folder's) tasks against the source split: the split of every task is its
    group's, the two languages of a pair share it, and no group is on both sides. No re-split."""
    split_of = read_groups(split_dir)
    tasks = json.loads((catalog / "tasks.json").read_text())
    if tasks["split_manifest_sha256"] != T.sha((split_dir / "manifest.json").read_bytes()):
        raise ValueError(f"{split_dir} changed since the catalog was built")
    rows, problems = [], []
    for task_file in sorted((catalog / "templates").glob("*/task.json")):
        task = json.loads(task_file.read_text())
        if task["split"] not in SPLITS or task["split"] != split_of.get(task["component_id"]):
            problems.append(f"{task['task_id']}: split {task['split']}, its group {task['component_id']} is "
                            f"{split_of.get(task['component_id'])}")
        rows.append(task)
    pairs = defaultdict(set)
    for task in rows:
        pairs[task["task_pair_id"]].add(task["split"])
    problems += [f"pair {p} is in {sorted(s)}" for p, s in pairs.items() if len(s) > 1]
    sides = defaultdict(set)
    for task in rows:
        sides[task["component_id"]].add(task["split"])
    problems += [f"group {g} is in {sorted(s)}" for g, s in sides.items() if len(s) > 1]
    report = {"tasks": len(rows), "tasks_by_split_family": {s: dict(sorted(Counter(
                  t["family"] for t in rows if t["split"] == s).items())) for s in SPLITS},
              "groups_by_split": {s: len({t["component_id"] for t in rows if t["split"] == s}) for s in SPLITS},
              "sources_by_split": {s: len({t["source_session_id"] for t in rows if t["split"] == s}) for s in SPLITS}}
    if instances is not None:
        done = [json.loads((p / "task.json").read_text()) for p in sorted(instances.iterdir()) if (p / "task.json").is_file()]
        problems += [f"instance {t['task_id']} has split {t['split']}" for t in done
                     if t["split"] != split_of.get(t["component_id"])]
        report["instances_by_split"] = dict(sorted(Counter(t["split"] for t in done).items()))
        report["instance_slots"] = sum(len(t["slots"]) for t in done)
    if problems:
        raise ValueError("\n  ".join(problems[:20]))
    return report


def export(instances: Path, split_dir: Path, version: str, splits: tuple[str, ...] = SPLITS) -> tuple[dict[str, bytes], dict]:
    """sessions/gold/labels per split (only the splits asked for) from finished runs, labeled again with the current
    labeler after account and machine identifiers are replaced (creddata_export.scrub), as noseyparker_tasks."""
    import convert_trajectory as C
    import creddata_export as E
    import creddata_rollout as R
    split_of = read_groups(split_dir)
    out = {split: {"sessions": [], "gold": [], "labels": []} for split in splits}
    stats, scrubbed, env_scrubbed = Counter(), Counter(), Counter()
    for instance in sorted(p for p in instances.iterdir() if (p / "run.json").is_file()):
        run = json.loads((instance / "run.json").read_text())
        task = json.loads((instance / "task.json").read_text())
        split = split_of[task["component_id"]]
        if split != task["split"]:
            raise ValueError(f"{instance.name}: task split {task['split']}, source split {split}")
        if split not in splits:
            stats[f"runs_other_split/{split}"] += 1
            continue
        stats["runs/" + run["status"]] += 1
        if run["status"] != "finished":
            continue
        registry = json.loads((instance / "private/registry.json").read_text())
        items = C.session_items(C.read_requests(instance / "capture/api_requests.jsonl.xz"))
        if any(OUTSIDE.search(i.text) for i in items):
            stats["runs_dropped/agent_left_the_workspace"] += 1
            continue
        raw_gold = len(R.label_items(task, registry, items, "x")[1])
        for item in items:
            item.text = E.scrub_env(E.scrub(item.text, scrubbed), env_scrubbed)
        session, gold, labels, _ = R.label_items(task, registry, items, "infra-config-traj-" + run["session_id"])
        if len(gold) != raw_gold:
            stats["runs_dropped/scrub_changed_labels"] += 1
            continue
        session["meta"].update({"source": "infra-config-derived-agent", "dataset_version": version, "split": split,
                                "allowed_use": allowed_use("recorded", split), "source_origin": "authored",
                                "source_license": task["source_license"], "source_path": task["source_filename"],
                                "source_format": task["source_format"], "source_part": task["source_part"],
                                "run_status": run["status"], "model": run["models_sent"], "effort": run.get("effort"),
                                "auth_mode": run["auth_mode"], "source_scope": "whole_file", "value_seed": registry["seed"],
                                "source_negatives_in_workspace_file": len(task["source_negatives"])})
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
    leftover = Counter()
    for parts in out.values():
        for session in parts["sessions"]:
            for item in session["items"]:
                leftover["harness_env_values"] += sum(m[5] != E.REDACTED and (m[2] != "BROWSER" or "orca" in m[5])
                                                      for m in E.HARNESS_QUOTED.finditer(item["text"]))
                leftover["harness_env_values"] += sum(m[3] != E.REDACTED for m in E.HARNESS_LINE.finditer(item["text"]))
                leftover["anthropic_key_prefix"] += item["text"].count("sk-ant-")
    if any(leftover.values()):
        raise ValueError(f"harness values left in the export: {dict(leftover)}")
    files = {f"{kind}_{split}.jsonl": b"".join((json.dumps(r, ensure_ascii=False) + "\n").encode() for r in rows)
             for split, parts in out.items() for kind, rows in parts.items()}
    manifest = {"version": version, "instances": str(instances), "splits_exported": list(splits),
                "split_manifest_sha256": T.sha((split_dir / "manifest.json").read_bytes()),
                "variants_per_session": 0, "success_grading": None,
                "splits": {split: {"sessions": len(parts["sessions"]), "gold_spans": len(parts["gold"]),
                                   "groups": len({s["meta"]["group_id"] for s in parts["sessions"]}),
                                   "source_examples": len({s["meta"]["source_session_id"] for s in parts["sessions"]}),
                                   "gold_types": dict(sorted(Counter(g["span"]["type"] for g in parts["gold"]).items()))}
                           for split, parts in out.items()},
                "label_rules": LABEL_RULES,
                "counts": dict(sorted(stats.items())), "scrubbed_replacements": dict(sorted(scrubbed.items())),
                "scrubbed_harness_env_values": dict(sorted(env_scrubbed.items())),
                "leftover_scan": {"harness_env_values": leftover["harness_env_values"],
                                  "anthropic_key_prefix": leftover["anthropic_key_prefix"]},
                "scope": "Known injected values only; the file's non-gold values (traps) are in the workspace but not "
                         "labeled here (task source_negatives). The split unit is the infra-config group (one spec "
                         "item, its part 2 pairs with it), from source_splits/infra-config-v1: keep a group "
                         "together and do not re-split. The two instruction languages of a pair share a source."}
    files["manifest.json"] = T.jb(manifest)
    return files, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--per-family", type=int, default=0, help="sources per family; 0 uses every candidate once")
    b.add_argument("--per-group", type=int, default=0, help="with --per-family 0, at most this many sources of a group")
    b.add_argument("--seed", default=VERSION)
    b.add_argument("--out", type=Path, required=True)
    i = sub.add_parser("instantiate")
    i.add_argument("--pack", type=Path, required=True)
    i.add_argument("--seed", default="run-01")
    i.add_argument("--out", type=Path, required=True)
    sp = sub.add_parser("split")
    sp.add_argument("--catalog", type=Path, required=True)
    sp.add_argument("--instances", type=Path)
    sp.add_argument("--split-dir", type=Path, default=SPLIT_DIR)
    e = sub.add_parser("export")
    e.add_argument("--instances", type=Path, required=True)
    e.add_argument("--split-dir", type=Path, default=SPLIT_DIR)
    e.add_argument("--version", default=VERSION)
    e.add_argument("--split", choices=("all", *SPLITS), default="all", help="export only this split")
    e.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "split":
        print(json.dumps(check_split(args.catalog, args.split_dir, args.instances), indent=1))
        return
    if (T.ROOT / "runs").resolve() not in args.out.resolve().parents:
        parser.error("--out must be under runs/")
    if args.command == "export":
        splits = SPLITS if args.split == "all" else (args.split,)
        files, manifest = export(args.instances, args.split_dir, args.version, splits)
        T.write_tree(args.out, files)
        print(json.dumps({k: v for k, v in manifest.items() if k in ("splits", "scrubbed_replacements")}, indent=1))
        return
    if args.command == "build":
        files = build(args.per_family, args.per_group, args.seed)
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
