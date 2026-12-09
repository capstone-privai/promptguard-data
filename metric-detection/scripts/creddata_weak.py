"""Weak-value CredData catalog (v6 training data): whole CredData train files whose credential slots get weak values.

Theme: a position that is clearly a credential (password=, secret:, token, URL userinfo, -- Password: ...) holding a
value that looks weak. Three value shapes, one per slot, in equal shares:
  number      short digit strings, 3-8 digits (4567, 01234, 1987, 121212)
  word        public dictionary words with 0-4 digits and an optional symbol (summer2024, Dragon7, bluefox!)
  underscore  a number or word value with one or two "_" put at random interior points (summ_er2024, 45_67)
Values equal to a CredData-trajectory test gold value are never drawn.

Minimal-pair negatives are written into the template next to a slot whose line reads `key <sep> value`:
  near        a key that is not a credential with a value of the same shape (port: 4568, name: rele_ase7)
  stand-in    a credential-like key with a non-value (${DB_PASSWORD}, <password>, ********)
The pair values are fixed at build time and are never registered, so they stay unlabeled (negative) text. A pair
never reuses its slot's value: a non-common weak value is labeled wherever it appears (propagated).

Slots of a fixed-format category (JWT, PEM, AWS, Basic Authorization, ...) keep their usual generator. A weak slot
whose value the label rules reject at its position (a common value outside a slot reading) is redrawn; after 12
weak draws it falls back to the usual generator, recorded per instance.

  build        select tasks (creddata_fullfile.generate over files with a weak-capable slot), write the catalog, then
               mark weak slots and insert pairs into each template
  instantiate  render instances with weak values (the bulk driver then runs them)
No LLM calls.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
import tempfile

import creddata_tasks as T
import creddata_fullfile as FF
import creddata_category_formats as F
import creddata_category_profiles as P
import value_gen

# derived_forms.pem_targets turns DER integers of large keys into decimal strings (over the 4300-digit default).
sys.set_int_max_str_digits(0)

VERSION = "creddata-weak-v1"
ROOT = T.ROOT
DEFAULT_OUT = ROOT / "runs/creddata-weak-v1"
SCANNER_EXCLUDE = ROOT / "runs/creddata-source-fullfile/scanner_filter/exclude.txt"
TEST_SESSIONS = ROOT / "metric-detection/data_test/sessions_from_CredData-trajectory.jsonl"
TEST_GOLD = ROOT / "metric-detection/data_answer/gold_from_CredData-trajectory.jsonl"

SHAPES = ("number", "word", "underscore")
WEAK_TYPE = re.compile(r"password|secret|token|key|auth|credential|api", re.I)
CREDENTIAL_KEY = re.compile(r"pass|pwd|secret|token|key|auth|cred|api", re.I)
MAX_WEAK_DRAWS = 12
MAX_PAIR_LINES = 6
WORDS = sorted(w for w in P.PUBLIC_WORDS if w.isascii() and w.isalpha() and w.islower() and 3 <= len(w) <= 9)
NEAR_KEYS = {
    "number": ("port", "timeout", "retries", "max_connections", "pool_size", "build", "count", "limit", "ttl", "workers"),
    "word": ("name", "tag", "release", "label", "theme", "profile", "codename", "channel", "flavor", "site"),
    "underscore": ("table", "queue", "topic", "index_name", "schema", "bucket_prefix", "job_name", "view", "alias",
                   "group_name"),
}
STAND_IN_PREFIX = ("old", "default", "example", "sample", "backup")
JSONISH = {"json", "javascript", "typescript", "python", "php", "ruby", "go", "java", "kotlin", "csharp", "rust"}
LINE = re.compile(
    r"^(?P<pre>[ \t]*(?:[-*#/;]+[ \t]*)?(?:export[ \t]+|set[ \t]+|const[ \t]+|let[ \t]+|var[ \t]+|\$)?)"
    r"(?P<q1>[\"']?)(?P<key>[A-Za-z_][\w.\-]*)(?P=q1)"
    r"(?P<sep>[ \t]*(?:=>|:=|:|=)[ \t]*)"
    r"(?P<q2>[\"'`]?)\{\{secret:(?P<id>[^}]+)\}\}(?P=q2)(?P<post>[^\n]*)$")


# ---- values -----------------------------------------------------------------------------------------------------

def test_values() -> frozenset[str]:
    texts = {}
    for line in TEST_SESSIONS.open():
        s = json.loads(line)
        texts[s["session_id"]] = {it["item_id"]: it["text"] for it in s["items"]}
    out = set()
    for line in TEST_GOLD.open():
        g = json.loads(line)
        t, sp = texts[g["session_id"]][g["item_id"]], g["span"]
        out.add(t.encode("utf-16-le")[2 * sp["start"]:2 * sp["end"]].decode("utf-16-le", "replace"))
    return frozenset(out)


_TEST = None


def excluded_values() -> frozenset[str]:
    global _TEST
    if _TEST is None:
        _TEST = test_values()
    return _TEST


def number(d: value_gen.Draw) -> str:
    n = d.between(3, 8)
    style = d.weighted([("sequence", 3), ("random", 4), ("year", 2), ("repeat", 1)])
    if style == "sequence":
        start, step = d.between(0, 9), d.weighted([(1, 4), (-1, 1)])
        return "".join(str((start + step * i) % 10) for i in range(n))
    if style == "year":
        year = str(d.between(1960, 2029))
        return year + d.chars(d.between(0, 2), "0123456789")
    if style == "repeat":
        unit = d.chars(d.between(1, 3), "0123456789")
        return (unit * 8)[:max(n, len(unit) * 2)]
    return d.chars(n, "0123456789")


def word(d: value_gen.Draw) -> str:
    words = [d.choice(WORDS) for _ in range(d.weighted([(1, 3), (2, 1)]))]
    case = d.weighted([("lower", 5), ("capital", 3), ("upper", 1), ("camel", 1)])
    if case == "capital":
        words = [words[0].capitalize()] + words[1:]
    elif case == "upper":
        words = [w.upper() for w in words]
    elif case == "camel":
        words = [words[0]] + [w.capitalize() for w in words[1:]]
    digits = d.weighted([("", 2), ("short", 3), ("year", 2), ("run", 1)])
    tail = {"": "", "short": d.chars(d.between(1, 2), "0123456789"), "year": str(d.between(1970, 2029)),
            "run": "123"[:d.between(2, 3)]}[digits]
    symbol = d.choice("!@#$.") if d.int(5) == 0 else ""
    return ("".join(words) + tail + symbol)[:20]


def underscore(d: value_gen.Draw) -> str:
    base = number(d) if d.int(10) < 3 else word(d)
    while len(base) < 4:
        base += d.chars(1, "0123456789")
    points = sorted({d.between(1, len(base) - 1) for _ in range(d.weighted([(1, 7), (2, 3)]))})
    points = [p for i, p in enumerate(points) if i == 0 or p - points[i - 1] > 1]
    for p in reversed(points):
        base = base[:p] + "_" + base[p:]
    return base


DRAW = {"number": number, "word": word, "underscore": underscore}


def weak_value(shape: str, seed: str, avoid: str, taken: frozenset[str] = frozenset()) -> str:
    for attempt in range(64):
        value = DRAW[shape](value_gen.Draw(seed if attempt == 0 else f"{seed}:weak-redraw:{attempt}"))
        if not set(value) & set(avoid) and value not in excluded_values() and value not in taken:
            return value
    raise ValueError("cannot draw a weak value outside the avoided characters")


def weak_slot(slot: dict) -> bool:
    return (slot.get("structure") is None and slot.get("generator") != "category_format"
            and F.generator_for(slot["type"]) is None and bool(WEAK_TYPE.search(slot["type"])))


def install_generator():
    """creddata_fullfile.generate_slot draws weak values for slots marked weak_shape (first MAX_WEAK_DRAWS draws)."""
    if getattr(FF.generate_slot, "weak", False):
        return
    original = FF.generate_slot

    def generate_slot(slot: dict, seed: str) -> str:
        k = int(seed.rsplit(":source-rule-redraw:", 1)[1]) if ":source-rule-redraw:" in seed else 0
        if slot.get("weak_shape") and k < MAX_WEAK_DRAWS:
            return weak_value(slot["weak_shape"], f"{VERSION}:{seed}", slot["avoid"],
                              frozenset(slot.get("weak_pair_values", ())))
        return original(slot, seed)

    generate_slot.weak = True
    FF.generate_slot = generate_slot


# ---- pairs ------------------------------------------------------------------------------------------------------

def styled(key: str, words: list[str]) -> str:
    """words joined in the style of key (UPPER_SNAKE, camelCase, kebab, dotted, snake)."""
    sep = "." if "." in key else "-" if "-" in key and "_" not in key else "_"
    if key.isupper():
        return "_".join(w.upper() for w in words)
    if re.search(r"[a-z][A-Z]", key) and sep == "_":
        return words[0] + "".join(w.capitalize() for w in words[1:])
    return sep.join(words)


def key_words(key: str) -> list[str]:
    key = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", key.split(".")[-1])
    return [w.lower() for w in re.split(r"[_\-]+", key) if w]


def pair_lines(m: re.Match, shape: str, language: str, seed: str, avoid: str) -> list[tuple[str, str, str]]:
    """(kind, line, value) for the pairs of one slot line."""
    d = value_gen.Draw(seed)
    pre = m["pre"]
    if pre.strip().startswith("-") and not pre.strip().startswith("--"):
        pre = pre.replace("-", " ", 1)
    post = m["post"].strip()
    tail = post[0] if post[:1] in (",", ";") else ("," if language in JSONISH else "")
    q1, sep, q2 = m["q1"], m["sep"], m["q2"]
    out = []
    near_key = styled(m["key"], d.choice(NEAR_KEYS[shape]).split("_"))
    near_value = weak_value(shape, seed + ":near", avoid)
    quote = q2 if (q2 or shape != "number") else ""
    if not q2 and shape != "number" and language in JSONISH:
        quote = '"'
    out.append(("near", f"{pre}{q1}{near_key}{q1}{sep}{quote}{near_value}{quote}{tail}", near_value))
    if d.int(2) == 0:
        words = [d.choice(STAND_IN_PREFIX)] + key_words(m["key"])
        stand_key = styled(m["key"], words)
        env = "_".join(w.upper() for w in key_words(m["key"])) or "PASSWORD"
        form = d.weighted([("env", 3), ("angle", 2), ("mask", 2), ("x", 1)])
        stand = {"env": "${" + env + "}", "angle": "<" + "_".join(key_words(m["key"])) + ">",
                 "mask": "*" * d.between(6, 10), "x": "x" * d.between(6, 10)}[form]
        squote = q2 or ('"' if language in JSONISH else "")
        out.append(("stand_in", f"{pre}{q1}{stand_key}{q1}{sep}{squote}{stand}{squote}{tail}", stand))
    return out


def add_pairs(task: dict, template: str, seed: str) -> tuple[dict, str, list[dict]]:
    """Insert pair lines before slot lines (bottom up), shifting occurrence offsets. Returns the new task, template
    and the pairs written."""
    lines_done, inserts = set(), []
    for occ in task["occurrences"]:
        slot = task["slots"][occ["secret_id"]]
        if not slot.get("weak_shape") or occ["codec"] != "raw":
            continue
        line_start = template.rfind("\n", 0, occ["start"]) + 1
        line_end = template.find("\n", occ["end"])
        line_end = len(template) if line_end < 0 else line_end
        line = template[line_start:line_end]
        if line_start in lines_done or line.count("{{secret:") != 1:
            continue
        m = LINE.match(line)
        if not m or not CREDENTIAL_KEY.search(m["key"]):
            continue
        lines_done.add(line_start)
        inserts.append((line_start, occ["secret_id"], m, slot))
    inserts = inserts[:MAX_PAIR_LINES]
    pairs, task = [], json.loads(json.dumps(task))
    for line_start, sid, m, slot in sorted(inserts, key=lambda x: -x[0]):
        made = pair_lines(m, slot["weak_shape"], task["language"], f"{VERSION}:pairs:{task['task_id']}:{sid}:{seed}",
                          slot["avoid"])
        block = "".join(line + "\n" for _, line, _ in made)
        template = template[:line_start] + block + template[line_start:]
        for occ in task["occurrences"]:
            if occ["start"] >= line_start:
                occ["start"] += len(block)
                occ["end"] += len(block)
        task["slots"][sid].setdefault("weak_pair_values", []).extend(v for kind, _, v in made if kind == "near")
        pairs += [{"secret_id": sid, "kind": kind, "line": line, "value": v} for kind, line, v in made]
    return task, template, pairs


def dummy_render(task: dict, template: str) -> str:
    values = {name: ("Qz7Kp1Xw4Rm9" if not s.get("weak_shape") else "abc_123") for name, s in task["slots"].items()}
    try:
        return FF.render(task, template, values)[0]
    except ValueError:
        return FF.render(task, template, {n: FF.generate_slot(s, "dummy") for n, s in task["slots"].items()})[0]


def mark_template(task_dir: Path) -> dict:
    task = json.loads((task_dir / "task.json").read_text())
    path = task_dir / "workspace" / task["source_filename"]
    template = path.read_text()
    shapes = Counter()
    for name, slot in sorted(task["slots"].items()):
        if weak_slot(slot):
            shape = SHAPES[value_gen.Draw(f"{VERSION}:shape:{task['source_session_id']}:{name}").int(3)]
            slot["weak_shape"] = shape
            shapes[shape] += 1
    new_task, new_template, pairs = add_pairs(task, template, task["task_id"])
    pair_note = "inserted"
    if pairs and not FF.still_valid(dummy_render(new_task, new_template), task["language"], task["syntax_mode"]):
        new_task, new_template, pairs, pair_note = task, template, [], "dropped: syntax"
    new_task["weak_values"] = {"version": VERSION, "shapes": dict(shapes), "pairs": pairs, "pair_note": pair_note}
    (task_dir / "task.json").write_bytes(T.jb(new_task))
    path.write_text(new_template)
    return {"task_id": task["task_id"], "weak_slots": sum(shapes.values()), "slots": len(task["slots"]),
            "pairs": Counter(p["kind"] for p in pairs), "pair_note": pair_note, "language": task["language"]}


# ---- build / instantiate --------------------------------------------------------------------------------------------

def build(args):
    rows = [json.loads(l) for l in (args.eligibility).open()]
    keep = {r["source_session_id"] for r in rows
            if any(F.generator_for(c) is None and WEAK_TYPE.search(c) for c in r["facts"]["categories"])}
    exclude = set(SCANNER_EXCLUDE.read_text().split()) | {r["source_session_id"] for r in rows} - keep
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write("\n".join(sorted(exclude)) + "\n")
        exclude_path = Path(f.name)
    config, candidates, stats = FF.generate(T.DEFAULT_SPLIT, args.fullfile, args.instructions, args.per_family,
                                            args.seed, args.max_per_repo, exclude_path, "train")
    config["version"] = VERSION
    FF.write_expansion(args.out, config, candidates, stats, T.DEFAULT_SPLIT, args.fullfile)
    marks = [mark_template(d) for d in sorted((args.out / "templates").iterdir()) if (d / "task.json").is_file()]
    summary = {"tasks": len(marks), "weak_slots": sum(m["weak_slots"] for m in marks),
               "slots": sum(m["slots"] for m in marks),
               "tasks_without_weak_slot": sum(1 for m in marks if not m["weak_slots"]),
               "pairs": dict(sum((m["pairs"] for m in marks), Counter())),
               "pair_syntax_drops": sum(1 for m in marks if m["pair_note"] != "inserted"),
               "languages": dict(Counter(m["language"] for m in marks).most_common())}
    (args.out / "weak_build.json").write_bytes(T.jb({"version": VERSION, "seed": args.seed, "summary": summary,
                                                     "tasks": [{**m, "pairs": dict(m["pairs"])} for m in marks]}))
    print(json.dumps({"out": str(args.out), "selected_by_family": stats["selected_by_family"], **summary},
                     ensure_ascii=False, indent=2))


def instantiate(args):
    install_generator()
    pack = args.pack / "templates"
    ids = sorted(p.name for p in pack.iterdir() if (p / "task.json").is_file())
    if args.tasks:
        wanted = set(args.tasks.read_text().split())
        ids = [i for i in ids if i in wanted]
    made, failed, fallback = 0, [], Counter()
    for task_id in ids:
        out = args.out / task_id
        if (out / "private/registry.json").exists():
            continue
        try:
            files = FF.instantiate(pack, task_id, args.seed)
        except ValueError as exc:
            failed.append({"task_id": task_id, "error": str(exc)[:200]})
            continue
        task = json.loads(files["task.json"])
        registry = json.loads(files["private/registry.json"])
        redraws = registry.get("source_rule_redraws_by_slot", {})
        weak = {n: s["weak_shape"] for n, s in task["slots"].items() if s.get("weak_shape")}
        fell = sorted(n for n in weak if redraws.get(n, 0) >= MAX_WEAK_DRAWS)
        fallback.update(weak[n] for n in fell)
        registry["value_generation"]["weak_values"] = {
            "version": VERSION, "method": "creddata_weak.weak_value for slots with weak_shape; usual generator after "
                                          f"{MAX_WEAK_DRAWS} rejected draws", "shapes": weak, "fell_back": fell}
        files["private/registry.json"] = T.jb(registry)
        T.write_tree(out, files)
        made += 1
    print(json.dumps({"out": str(args.out), "made": made, "failed": len(failed), "fell_back": dict(fallback),
                      "errors": failed[:5]}, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--eligibility", type=Path, default=ROOT / "runs/creddata-auto-v3-fullfile-r2/eligibility.jsonl")
    b.add_argument("--instructions", type=Path, default=FF.A.INSTRUCTIONS)
    b.add_argument("--per-family", type=int, default=150)
    b.add_argument("--fullfile", type=Path, default=ROOT / "runs/creddata-weak-v1-inputs",
                   help="whole-file inputs with their own manifest (the v3 one predates the 11-19 label fix)")
    b.add_argument("--max-per-repo", type=int, default=3)
    b.add_argument("--seed", default=VERSION)
    b.add_argument("--out", type=Path, default=DEFAULT_OUT)
    i = sub.add_parser("instantiate")
    i.add_argument("--pack", type=Path, default=DEFAULT_OUT)
    i.add_argument("--seed", default="run-01")
    i.add_argument("--tasks", type=Path, help="task ids, one per line (default: all)")
    i.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    build(args) if args.command == "build" else instantiate(args)


if __name__ == "__main__":
    main()
