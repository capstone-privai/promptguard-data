"""Build the infra-config source dataset: synthetic infrastructure config files with every labeled value annotated.

Run from the repository root:
  python3 metric-detection/scripts/build_infra_config.py            writes metric-detection/infra-config/infra-config-v1/
  python3 metric-detection/scripts/build_infra_config.py --check    builds in memory and verifies, writes nothing

One dataset, two kinds of labels in the same files (README_infra-config.md):
  part 1  coverage of infra-config-secret-keys.md: every ### section (a file type) and every item (- bullet, except
          the 출처 lines) gets exactly EXAMPLES files of that type, each holding the item's key with a value in the
          encoding the item names. The catalog (infra_config_catalog.py) is checked against a parse of the spec, so an
          item cannot be skipped or misaligned.
  part 2  generic keys (key, value, data, k, blob, ...) embedded in one example of every item whose format has a
          grammatical place for them (infra_config_generic.py): a secret value that only its shape and group give
          away, and in the same file the same key holding a number, hash, id, setting name, path or placeholder, plus
          a near-miss key. Written with the host format's own separator and quoting; every carrying file is parsed
          in its format and each value read back under its key (infra_config_grammar.py), or the build fails.

Outputs, under --out:
  files/<session_id>/<path>   one file per example, at a path of its type (home/<user>/.aws/credentials, values.yaml)
  examples.jsonl              one row per file: session_id, path, format, section and item, group_id (the five
                              examples of one item share it), and p2 (host style, pairs, reference traps, block
                              offsets, ref_block when the reference traps sit elsewhere) on a file that carries pairs
  annotations.jsonl           one row per labeled value: file, line, column, char span, gold, kind, type, value kind,
                              section/item, part (1 or 2), for part 2 key, qualified key, separator, syntax, role,
                              trap category and locator (a reference trap also: reference = syntax, form, family,
                              name shape, hint_free, placement, policy section, host style), and the sha256 of the
                              value (no values: they are in the files)
  coverage.csv, coverage.md   part 1: section -> item -> examples and labels (no values); coverage.md per section
  manifest.json               counts and sha256 of the files above

Every value is synthetic (infra_config_values.py, from value_gen.Draw with seed SEED). Gold values are checked with
label_rules while building: none is a kind LABELING.md excludes, every span is normalized, no common value sits
outside a credential position, and a value whose format decides its type has that type.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter, defaultdict
from dataclasses import dataclass, field
import hashlib
import io
import json
from pathlib import Path
import re
import shutil

import infra_config_grammar as GR
import infra_config_reference as REF
import infra_config_values as IV
from label_rules import common_outside_slot, exclusion_kind, expected_type, normalize_span
from value_gen import ALNUM, B64, B64URL, HEX, Draw

REPO_ROOT = Path(__file__).resolve().parents[2]
SPEC = REPO_ROOT / "infra-config-secret-keys.md"
VERSION = "infra-config-v1"
SEED = "infra-config-v1"
OUT = REPO_ROOT / "metric-detection" / "infra-config" / VERSION
EXAMPLES = 5
MAX_ATTEMPTS = 40

TOKEN = re.compile(r"«(.+?)»", re.S)
CTX = re.compile(r"‹(\w+)›")
SPEC_ALT = re.compile(r"^(?P<kind>[a-z0-9_]+)(?::(?P<flavor>[\w.-]+))?(?:=(?P<arg>.*?))?"
                      r"(?P<mods>(?:\|(?:b64|json|esc|cont|wrap64|upper|xmlq|indent=\d+))*)(?:@(?P<type>[A-Z_]+))?$", re.S)


# ---- the spec ----------------------------------------------------------------------------------------------------

@dataclass
class SpecItem:
    number: int  # 1-based within its section
    text: str
    line: int


@dataclass
class SpecSection:
    number: int  # 1-based in the file
    group: str
    title: str
    line: int
    items: list[SpecItem] = field(default_factory=list)


def parse_spec(path: Path = SPEC) -> list[SpecSection]:
    """### headings are sections; each top-level "- " bullet under one is an item, except the "- 출처:" source lines.
    Indented bullets ("  - 근거: ...") are the evidence of the item above, not items of their own."""
    sections, group = [], None
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.startswith("## "):
            group = line[3:].strip()
        elif line.startswith("### "):
            sections.append(SpecSection(len(sections) + 1, group, line[4:].strip(), n))
        elif line.startswith("- ") and sections and not line.startswith("- 출처"):
            sec = sections[-1]
            sec.items.append(SpecItem(len(sec.items) + 1, line[2:].strip(), n))
    return sections


# ---- rendering ---------------------------------------------------------------------------------------------------

@dataclass
class Token:
    start: int
    end: int
    gold: bool
    kind: str
    type: str | None
    value_kind: str


class Retry(Exception):
    pass


def _modify(text: str, mods: str) -> str:
    for mod in filter(None, mods.split("|")):
        if mod == "b64":
            text = base64.b64encode(text.encode()).decode()
        elif mod == "json":
            text = json.dumps(text)[1:-1]
        elif mod == "esc":
            text = text.replace("\n", "\\n")
        elif mod == "cont":  # a Java properties value continued over lines
            text = text.replace("\n", " \\\n")
        elif mod == "wrap64":
            text = "\n".join(text[i:i + 64] for i in range(0, len(text), 64))
        elif mod == "upper":
            text = text.upper()
        elif mod == "xmlq":
            text = text.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")
        elif mod.startswith("indent="):
            text = text.replace("\n", "\n" + " " * int(mod[7:]))
    return text


def random_value(d: Draw, flavor: str, arg: str | None) -> str:
    """Part 2 positives: rnd:hex=N, rnd:b64=N / rnd:b64pad=N / rnd:b64url=N / rnd:b64urlpad=N (N bytes),
    rnd:alnum=N, rnd:mixed=N (characters)."""
    n = int(arg or 32)
    if flavor == "hex":
        return d.chars(n, HEX)
    if flavor == "hexu":
        return d.chars(n, "0123456789ABCDEF")
    if flavor == "b64":
        return IV.b64(d.raw(n)).rstrip("=")
    if flavor == "b64pad":
        return IV.b64(d.raw(n))
    if flavor == "b64url":
        return IV.b64url(d.raw(n))
    if flavor == "b64urlpad":
        return IV.b64url(d.raw(n), pad=True)
    if flavor == "alnum":
        return IV.alnum_first(d, n)
    if flavor == "mixed":
        return IV.alnum_first(d, n, ALNUM + "-_")
    raise KeyError(flavor)


def render(template: str, ctx: dict, variant: int, seed: str) -> tuple[str, list[Token]]:
    """Fill ‹context› names, then generate each «value» token left to right, recording its span."""
    text = CTX.sub(lambda m: ctx[m.group(1)], template)
    out, tokens, pos = [], [], 0
    length = 0
    for n, m in enumerate(TOKEN.finditer(text)):
        out.append(text[pos:m.start()])
        length += m.start() - pos
        alts = m.group(1).split("¦")
        spec = SPEC_ALT.match(alts[variant % len(alts)])
        if not spec:
            raise ValueError(f"bad token «{m.group(1)}»")
        kind, flavor, arg, mods, typ = spec.group("kind", "flavor", "arg", "mods", "type")
        if arg is not None and ";" in arg and kind not in ("cmd",):
            args = arg.split(";")
            arg = args[variant % len(args)]
        d = Draw(f"{seed}:t{n}")
        if kind == "rnd":
            value, gold, label, vtype = random_value(d, flavor, arg), True, "gold", "SECRET"
        else:
            value, gold, label, vtype = IV.value(d, kind, flavor, arg, ctx)
        value = _modify(value, mods or "")
        out.append(value)
        tokens.append(Token(length, length + len(value), gold, label, (typ or vtype) if gold else None,
                            kind + (f":{flavor}" if flavor else "")))
        length += len(value)
        pos = m.end()
    out.append(text[pos:])
    return "".join(out), tokens


def check_gold(text: str, tokens: list[Token]):
    """LABELING.md "검증" 1, 2, 4 and the common-value rule on every gold token; raise Retry to draw again."""
    for t in tokens:
        if not t.gold:
            continue
        value = text[t.start:t.end]
        if not value.strip():
            raise Retry("empty gold")
        if normalize_span(text, t.start, t.end) != (t.start, t.end):
            raise Retry(f"not normalized: {value[:30]!r}")
        if t.type != "PRIVATE_KEY":
            if (why := exclusion_kind(text, t.start, t.end)):
                raise Retry(f"{why}: {value[:30]!r}")
            if common_outside_slot(text, t.start, t.end):
                raise Retry(f"common outside slot: {value[:30]!r}")
        if (want := expected_type(value)) and want != t.type:
            t.type = want
    golds = [text[t.start:t.end] for t in tokens if t.gold]
    if len(set(golds)) != len(golds):
        raise Retry("repeated gold value")


def build_example(session_id: str, template: str, variant: int, quotes: str | None = None,
                  extra_ctx: dict | None = None, path: str | None = None, check=None):
    """(path, text, tokens, attempts) for one example, drawing again until every gold value passes check_gold (and
    check(text, tokens, ctx), when given, raises no Retry)."""
    last = None
    for attempt in range(MAX_ATTEMPTS):
        seed = f"{SEED}:{session_id}:{attempt}"
        ctx = IV.context(Draw(seed + ":ctx"))
        ctx["q"] = quotes if quotes is not None else ""
        ctx.update(extra_ctx or {})
        try:
            text, tokens = render(template, ctx, variant, seed)
            check_gold(text, tokens)
            if check:
                check(text, tokens, ctx)
        except Retry as e:
            last = e
            continue
        return (path.format(**ctx) if path else None), text, tokens, attempt
    raise RuntimeError(f"{session_id}: no valid draw in {MAX_ATTEMPTS} attempts ({last})")


def line_col(text: str, offset: int) -> tuple[int, int]:
    line = text.count("\n", 0, offset) + 1
    return line, offset - (text.rfind("\n", 0, offset) + 1) + 1


def slug(title: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return s[:40] or "section"


# ---- part 1 ------------------------------------------------------------------------------------------------------

def check_catalog(spec: list[SpecSection], catalog: list[dict]) -> list[str]:
    """Problems that keep the catalog from covering the spec one to one: section titles in order, item counts, and
    each item's anchor text inside the spec bullet it stands for."""
    problems = []
    if [s.title for s in spec] != [c["title"] for c in catalog]:
        missing = [s.title for s in spec if s.title not in {c["title"] for c in catalog}]
        extra = [c["title"] for c in catalog if c["title"] not in {s.title for s in spec}]
        problems.append(f"section titles differ from the spec (missing {missing}, extra {extra})")
    for s, c in zip(spec, catalog):
        if len(s.items) != len(c["items"]):
            problems.append(f"§{s.number} {s.title}: spec has {len(s.items)} items, catalog {len(c['items'])}")
            continue
        for item, (anchor, *_) in zip(s.items, c["items"]):
            if anchor not in item.text:
                problems.append(f"§{s.number} {s.title} item {item.number}: anchor {anchor!r} not in {item.text[:60]!r}")
        for anchor, template, *override in c["items"]:
            forms = override[0] if override else c["forms"]
            # a list as long as the forms pairs template i with form i; another length cycles within one format
            if isinstance(template, list) and len(template) != len(forms) and len({f["format"] for f in forms}) > 1:
                problems.append(f"§{s.number} {s.title} {anchor!r}: {len(template)} templates for {len(forms)} forms")
    return problems


def _sub(ctx):
    return lambda text: CTX.sub(lambda m: ctx[m.group(1)], text)


def part2_check(template: str, blocks: list, entries: list[dict], fmt: str, info: dict, path: str):
    """A build_example check for a file with embedded part 2 pairs (blocks: the inserted ranges of template, the
    block first): locate the blocks and the pair values in the rendered text and read them back with the host
    format's grammar (infra_config_grammar.check, which also validates every reference trap). Fills info with the
    rendered blocks, the token index of every pair value and the rendered locators."""
    def check(text, tokens, ctx):
        sub = _sub(ctx)
        ks = [len(TOKEN.findall(sub(template[:e["tpos"]]))) for e in entries]

        def offset(pos):
            pre = sub(template[:pos])
            return len(pre) + sum((t.end - t.start) - len(m.group(0)) for t, m in zip(tokens, TOKEN.finditer(pre)))
        ranges = [(offset(a), offset(b)) for a, b in blocks]
        rows = [{"start": tokens[k].start, "end": tokens[k].end,
                 "locator": json.loads(sub(json.dumps(e["locator"], ensure_ascii=False))),
                 **({"reference": {**e["reference"], "path": path}} if "reference" in e else {})}
                for e, k in zip(entries, ks)]
        try:
            GR.check(fmt, text, rows, ranges)
        except GR.GrammarError as err:
            raise Retry(f"grammar: {err}")
        info.update(ks=ks, blocks=ranges, rows=rows, sub=sub)
    return check


def part1(spec: list[SpecSection], catalog: list[dict]):
    """Every example of every item; one example per item (when its format can host them) also carries part 2 pairs
    (infra_config_generic): 1, 2 or 3 pairs in turn, keys and value kinds rotating over the pairs in catalog order."""
    import infra_config_generic as G
    if problems := check_catalog(spec, catalog):
        raise SystemExit("catalog does not match the spec:\n  " + "\n  ".join(problems))
    pair_no = carrier_no = 0
    ref_counter = {}
    for s, c in zip(spec, catalog):
        for item, (anchor, template, *override) in zip(s.items, c["items"]):
            forms = override[0] if override else c["forms"]
            hostable = [v for v in range(EXAMPLES) if G.host_style(s.number, forms[v % len(forms)]["format"])]
            first = (3 * s.number + item.number) % EXAMPLES
            carrier = min(hostable, key=lambda v: (v - first) % EXAMPLES) if hostable else None
            for v in range(EXAMPLES):
                f = v % len(forms)
                form = forms[f]
                body = template[v % len(template)] if isinstance(template, list) else template
                heads, tails = form.get("head", [""]), form.get("tail", [""])
                full = heads[v % len(heads)] + body + tails[v % len(tails)]
                quotes = form.get("quotes", [""])
                sid = f"ic-p1-s{s.number:03d}-i{item.number:02d}-e{v}"
                paths = form["path"]
                check, info, entries, p2 = None, {}, [], None
                if v == carrier:
                    style, n_pairs = G.host_style(s.number, form["format"]), 1 + carrier_no % 3
                    d = Draw(f"{SEED}:{sid}:p2")
                    groups = G.plan(pair_no, n_pairs, carrier_no, d, full, form["format"])
                    refs = G.plan_refs(groups, pair_no, n_pairs, Draw(f"{SEED}:{sid}:ref"), full, style, s.number,
                                       paths[v % len(paths)], ref_counter)
                    full, blocks, entries = G.embed(style, full, groups + refs, d)
                    check = part2_check(full, blocks, entries, form["format"], info, paths[v % len(paths)])
                    p2 = {"style": style, "pairs": n_pairs, "pair_no": pair_no, "references": len(refs)}
                    pair_no += n_pairs
                    carrier_no += 1
                p, text, tokens, attempts = build_example(sid, full, v, quotes[v % len(quotes)],
                                                          path=paths[v % len(paths)], check=check)
                if not tokens:
                    raise SystemExit(f"{sid}: example has no labeled value")
                labels = [{"section_no": s.number, "item_no": item.number, "part": 1, **vars(t)} for t in tokens]
                if p2:
                    p2["block"] = list(info["blocks"][0])
                    if len(info["blocks"]) > 1:
                        p2["ref_block"] = list(info["blocks"][1])
                    sub = info["sub"]
                    for k, e, row in zip(info["ks"], entries, info["rows"]):
                        labels[k].update(
                            part=2, format=form["format"], host_style=e["host_style"], key=e["key"],
                            qualified_key=sub(e["qualified_key"]), group=sub(e["group"]), separator=e["separator"],
                            syntax=e["syntax"], role=e["role"], pair_value_kind=e["value_kind"],
                            trap_category=e["category"], locator=row["locator"],
                            **({"reference": e["reference"]} if "reference" in e else {}))
                yield {
                    "session_id": sid, "part": 1, "path": p, "format": form["format"],
                    "group_id": f"ic-p1-s{s.number:03d}-i{item.number:02d}",
                    "section_no": s.number, "section": s.title, "section_group": s.group,
                    "item_no": item.number, "item_anchor": anchor, "spec_line": item.line, "variant": v,
                    "attempts": attempts, **({"p2": p2} if p2 else {}),
                }, text, labels


# ---- writing -----------------------------------------------------------------------------------------------------

def build_all():
    import infra_config_catalog
    spec = parse_spec()
    examples, texts, annotations = [], {}, []
    for meta, text, toks in part1(spec, infra_config_catalog.SECTIONS):
        sid = meta["session_id"]
        if sid in texts:
            raise SystemExit(f"duplicate session id {sid}")
        examples.append(meta)
        texts[sid] = text
        for n, t in enumerate(toks):
            line, col = line_col(text, t["start"])
            value = text[t["start"]:t["end"]]
            annotations.append({"session_id": sid, "file": f"files/{sid}/{meta['path']}", "label_id": n,
                                "line": line, "column": col, **t, "length": len(value),
                                "value_sha256": hashlib.sha256(value.encode()).hexdigest()})
    return spec, examples, texts, annotations


def coverage_rows(spec, examples, annotations):
    by_item = defaultdict(list)
    for a in annotations:
        if a["part"] == 1:
            by_item[(a["section_no"], a["item_no"])].append(a)
    ex_by_item = Counter((e["section_no"], e["item_no"]) for e in examples if e["part"] == 1)
    rows = []
    for s in spec:
        for item in s.items:
            labels = by_item[(s.number, item.number)]
            kinds = Counter("gold:" + a["type"] if a["gold"] else a["kind"] for a in labels)
            rows.append({"section_no": s.number, "group": s.group, "section": s.title, "item_no": item.number,
                         "spec_line": item.line, "examples": ex_by_item[(s.number, item.number)],
                         "labels": len(labels), "gold": sum(a["gold"] for a in labels),
                         "not_gold": sum(not a["gold"] for a in labels),
                         "label_kinds": " ".join(f"{k}={v}" for k, v in sorted(kinds.items())),
                         "item": item.text})
    return rows


def write(out: Path):
    spec, examples, texts, annotations = build_all()
    if out.exists():
        shutil.rmtree(out)
    files = out / "files"
    for e in examples:
        target = files / e["session_id"] / e["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(texts[e["session_id"]], encoding="utf-8")
    jl = lambda rows: "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode()  # noqa: E731
    blobs = {"examples.jsonl": jl(examples), "annotations.jsonl": jl(annotations)}
    import csv
    rows = coverage_rows(spec, examples, annotations)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    blobs["coverage.csv"] = buf.getvalue().encode()
    blobs["coverage.md"] = coverage_md(rows).encode()
    for name, blob in blobs.items():
        (out / name).write_bytes(blob)
    manifest = summary(spec, examples, texts, annotations)
    manifest["artifacts"] = {name: hashlib.sha256(blob).hexdigest() for name, blob in sorted(blobs.items())}
    manifest["files_sha256"] = hashlib.sha256(b"".join(
        f"{e['session_id']}/{e['path']}\0".encode() + texts[e["session_id"]].encode() + b"\0" for e in examples)).hexdigest()
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    return manifest


def coverage_md(rows) -> str:
    """Section-level view of coverage.csv: every ### section, its items, and the labels of their examples."""
    out = ["# infra-config-v1 part 1 coverage", "",
           f"{len({r['section_no'] for r in rows})} sections, {len(rows)} items, {sum(r['examples'] for r in rows)} examples "
           f"(every item exactly {EXAMPLES}). Per item: coverage.csv. No values here.", "",
           "| # | group | section | items | examples | gold | not gold | label kinds |", "|---|---|---|---|---|---|---|---|"]
    by_section = defaultdict(list)
    for r in rows:
        by_section[(r["section_no"], r["group"], r["section"])].append(r)
    for (no, group, title), items in sorted(by_section.items()):
        kinds = Counter()
        for r in items:
            for part in r["label_kinds"].split():
                k, v = part.rsplit("=", 1)
                kinds[k] += int(v)
        out.append(f"| {no} | {group} | {title.replace('|', '/')} | {len(items)} | {sum(r['examples'] for r in items)} | "
                   f"{sum(r['gold'] for r in items)} | {sum(r['not_gold'] for r in items)} | "
                   + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())) + " |")
    return "\n".join(out) + "\n"


def verify(out: Path) -> dict:
    """Re-read a written dataset and check it against the spec: every section and item of the spec has exactly
    EXAMPLES examples, each with at least one labeled value; coverage.csv lists exactly the spec's items; every
    annotation's span is the value it hashes, at its line and column, in a file that exists; gold values pass
    label_rules (check_gold); every item whose format can host part 2 pairs has exactly one carrying example, which
    reads back in its own grammar (infra_config_grammar.check) with every positive's key also under a trap and one
    near-miss; the manifest hashes match. Raises SystemExit listing the problems."""
    import csv
    problems = []
    spec = parse_spec()
    examples = [json.loads(x) for x in (out / "examples.jsonl").read_text().splitlines()]
    annotations = [json.loads(x) for x in (out / "annotations.jsonl").read_text().splitlines()]
    texts = {}
    for e in examples:
        f = out / "files" / e["session_id"] / e["path"]
        if not f.is_file():
            problems.append(f"missing file {f}")
            continue
        texts[e["session_id"]] = f.read_text(encoding="utf-8")
    per_item = Counter((e["section_no"], e["item_no"]) for e in examples if e["part"] == 1)
    for s in spec:
        for item in s.items:
            if per_item[(s.number, item.number)] != EXAMPLES:
                problems.append(f"§{s.number} item {item.number}: {per_item[(s.number, item.number)]} examples, want {EXAMPLES}")
    if extra := set(per_item) - {(s.number, i.number) for s in spec for i in s.items}:
        problems.append(f"examples for items not in the spec: {sorted(extra)[:5]}")
    cov = list(csv.DictReader(io.StringIO((out / "coverage.csv").read_text())))
    if [(int(r["section_no"]), int(r["item_no"]), r["item"]) for r in cov] != [(s.number, i.number, i.text) for s in spec for i in s.items]:
        problems.append("coverage.csv does not list exactly the spec's items in order")
    labeled = Counter(a["session_id"] for a in annotations)
    problems += [f"{e['session_id']}: no labeled value" for e in examples if not labeled[e["session_id"]]]
    tokens = defaultdict(list)
    for a in annotations:
        text = texts.get(a["session_id"], "")
        value = text[a["start"]:a["end"]]
        if hashlib.sha256(value.encode()).hexdigest() != a["value_sha256"] or line_col(text, a["start"]) != (a["line"], a["column"]):
            problems.append(f"{a['session_id']} label {a['label_id']}: span does not match the file")
        tokens[a["session_id"]].append(Token(a["start"], a["end"], a["gold"], a["kind"], a["type"], a["value_kind"]))
    for sid, toks in tokens.items():
        want = [t.type for t in toks]
        try:
            check_gold(texts.get(sid, ""), toks)
        except Retry as e:
            problems.append(f"{sid}: {e}")
        if [t.type for t in toks] != want:
            problems.append(f"{sid}: a gold type disagrees with label_rules.expected_type")
    problems += verify_part2(examples, annotations, texts)
    manifest = json.loads((out / "manifest.json").read_text())
    for name, digest in manifest["artifacts"].items():
        if hashlib.sha256((out / name).read_bytes()).hexdigest() != digest:
            problems.append(f"{name}: sha256 differs from manifest.json")
    if problems:
        raise SystemExit(f"verify failed: {len(problems)} problem(s)\n  " + "\n  ".join(problems[:50]))
    return {"verified": str(out), "sections": len(spec), "items": sum(len(s.items) for s in spec),
            "examples": len(examples), "annotations": len(annotations)}


def verify_part2(examples, annotations, texts) -> list[str]:
    import infra_config_catalog
    import infra_config_generic as G
    problems, by_sid = [], defaultdict(list)
    for a in annotations:
        if a["part"] == 2:
            by_sid[a["session_id"]].append(a)
    hostable = set()
    for s, c in zip(parse_spec(), infra_config_catalog.SECTIONS):
        for item, (_, _, *override) in zip(s.items, c["items"]):
            forms = override[0] if override else c["forms"]
            if any(G.host_style(s.number, forms[v % len(forms)]["format"]) for v in range(EXAMPLES)):
                hostable.add((s.number, item.number))
    carriers = Counter((e["section_no"], e["item_no"]) for e in examples if "p2" in e)
    if set(carriers) != hostable or max(carriers.values(), default=1) != 1:
        problems.append(f"part 2: {len(carriers)} items carry pairs, {len(hostable)} can host them, "
                        f"{sum(n > 1 for n in carriers.values())} carry them twice")
    for e in examples:
        rows = sorted(by_sid.get(e["session_id"], []), key=lambda a: a["start"])
        if "p2" not in e:
            if rows:
                problems.append(f"{e['session_id']}: part 2 labels in a file without pairs")
            continue
        roles = Counter(a["role"] for a in rows)
        n_refs = e["p2"]["pairs"] if REF.policy_for(e["section_no"], e["p2"]["style"], e["path"]) else 0
        want = {"positive": e["p2"]["pairs"], "trap": e["p2"]["pairs"], "near_miss": 1, **({"reference": n_refs} if n_refs else {})}
        if roles != want or e["p2"].get("references", 0) != n_refs:
            problems.append(f"{e['session_id']}: part 2 roles {dict(roles)} for {e['p2']['pairs']} pairs ({n_refs} references)")
        pos = Counter(a["key"] for a in rows if a["role"] == "positive")
        trap = Counter(a["key"] for a in rows if a["role"] == "trap")
        ref = Counter(a["key"] for a in rows if a["role"] == "reference")
        if pos != trap or (n_refs and pos != ref):
            problems.append(f"{e['session_id']}: positive keys {dict(pos)} but trap keys {dict(trap)}, reference keys {dict(ref)}")
        if any(a["kind"] != "reference" for a in rows if a["role"] == "reference"):
            problems.append(f"{e['session_id']}: a reference trap is not labeled reference")
        if any(a["gold"] != (a["role"] == "positive") for a in rows):
            problems.append(f"{e['session_id']}: a part 2 trap is gold or a positive is not")
        if G.host_style(e["section_no"], e["format"]) != e["p2"]["style"]:
            problems.append(f"{e['session_id']}: host style {e['p2']['style']} is not the format's")
        rows = [dict(a, reference={**a["reference"], "path": e["path"]}) if "reference" in a else a for a in rows]
        try:
            GR.check(e["format"], texts.get(e["session_id"], ""), rows, part2_blocks(e))
        except GR.GrammarError as err:
            problems.append(f"{e['session_id']}: grammar: {err}")
    return problems


def part2_blocks(e: dict) -> list:
    """The inserted ranges of a carrying example: the block, then the reference block (if a writer put the
    reference traps elsewhere in the file)."""
    return [tuple(e["p2"]["block"])] + ([tuple(e["p2"]["ref_block"])] if "ref_block" in e["p2"] else [])


def summary(spec, examples, texts, annotations) -> dict:
    p1 = [a for a in annotations if a["part"] == 1]
    p2 = [a for a in annotations if a["part"] == 2]
    kinds = lambda rows: dict(sorted(Counter("gold:" + a["type"] if a["gold"] else a["kind"] for a in rows).items()))  # noqa: E731
    return {
        "version": VERSION, "seed": SEED, "spec": {"path": SPEC.name, "sha256": hashlib.sha256(SPEC.read_bytes()).hexdigest(),
                                                   "sections": len(spec), "items": sum(len(s.items) for s in spec)},
        "part1": {"examples": sum(e["part"] == 1 for e in examples), "labels": len(p1),
                  "gold": sum(a["gold"] for a in p1), "not_gold": sum(not a["gold"] for a in p1), "by_kind": kinds(p1),
                  "examples_with_gold": len({a["session_id"] for a in p1 if a["gold"]})},
        "part2": part2_summary(examples, p2, kinds),
    }


def part2_summary(examples, p2, kinds) -> dict:
    import infra_config_generic as G
    carriers = [e for e in examples if "p2" in e]
    count = lambda xs: dict(sorted(Counter(xs).items()))  # noqa: E731
    by_role = lambda role: [a for a in p2 if a["role"] == role]  # noqa: E731
    sep_by_format = defaultdict(Counter)
    for a in p2:
        sep_by_format[a["format"]][a["separator"]] += 1
    return {
        "carrier_files": len(carriers), "carrier_share": round(len(carriers) / len(examples), 4),
        "files_by_pairs": count(e["p2"]["pairs"] for e in carriers), "pairs": sum(e["p2"]["pairs"] for e in carriers),
        "host_sections": len({e["section_no"] for e in carriers}),
        "sections_without_pairs": sorted({e["section_no"] for e in examples} - {e["section_no"] for e in carriers}),
        "host_formats": count(e["format"] for e in carriers), "host_styles": count(e["p2"]["style"] for e in carriers),
        "labels": len(p2), "gold": sum(a["gold"] for a in p2), "not_gold": sum(not a["gold"] for a in p2), "by_kind": kinds(p2),
        "roles": count(a["role"] for a in p2),
        "keys": {k: {"positive": sum(a["key"] == k for a in by_role("positive")), "trap": sum(a["key"] == k for a in by_role("trap"))}
                 for k in G.KEYS},
        "positive_value_kinds": count(a["pair_value_kind"] for a in by_role("positive")),
        "trap_categories": count(a["trap_category"] for a in by_role("trap")),
        "trap_kinds": count(a["pair_value_kind"] for a in by_role("trap")),
        "near_miss_keys": count(a["key"] for a in by_role("near_miss")),
        "references": reference_summary(examples, by_role("reference")),
        "separators": count(a["separator"] for a in p2),
        "separators_by_format": {f: dict(sorted(c.items())) for f, c in sorted(sep_by_format.items())},
        "syntax": count(a["syntax"] for a in p2),
        "grammar_check": {f: GR.METHOD[f] for f in sorted(sep_by_format)},
    }


def reference_summary(examples, refs) -> dict:
    """Reference traps (infra_config_reference.py): counts by host style, section, syntax, family, name shape."""
    count = lambda xs: dict(sorted(Counter(xs).items()))  # noqa: E731
    carriers = [e for e in examples if "p2" in e]
    with_refs = [e for e in carriers if e["p2"].get("references")]
    return {
        "labels": len(refs), "carrier_files": len(with_refs),
        "pairs_with_reference": sum(e["p2"]["pairs"] for e in with_refs),
        "pairs_without_reference": sum(e["p2"]["pairs"] for e in carriers if not e["p2"].get("references")),
        "by_host_style": count(a["host_style"] for a in refs), "by_section": count(a["section_no"] for a in refs),
        "by_syntax": count(a["reference"]["syntax"] for a in refs), "by_form": count(a["reference"]["form"] for a in refs),
        "by_family": count(a["reference"]["family"] for a in refs), "by_placement": count(a["reference"]["placement"] for a in refs),
        "by_name_shape": count(a["reference"]["name_shape"] for a in refs),
        "hint_free": sum(a["reference"]["hint_free"] for a in refs), "keys": count(a["key"] for a in refs),
        "skipped": {f"{s}/{st}": REF.SKIP.get((s, st), "no policy") for s, st in sorted(
            {(e["section_no"], e["p2"]["style"]) for e in carriers if not e["p2"].get("references")})},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--check", action="store_true", help="build in memory and print the summary; write nothing")
    parser.add_argument("--verify", action="store_true", help="check a written dataset (--out) against the spec; write nothing")
    args = parser.parse_args()
    if args.verify:
        print(json.dumps(verify(args.out), ensure_ascii=False, indent=1))
        return
    if args.check:
        spec, examples, texts, annotations = build_all()
        print(json.dumps(summary(spec, examples, texts, annotations), ensure_ascii=False, indent=1))
        return
    print(json.dumps(write(args.out), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
