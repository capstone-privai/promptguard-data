"""infra-config dataset: spec coverage, labels, file validity, determinism, conversion and split."""
from collections import Counter, defaultdict
import configparser
import json
from pathlib import Path
import pickle
import re
import tempfile
import tomllib
import unittest
import xml.etree.ElementTree as ET

import yaml

import build_infra_config as B
import convert_infra_config as C
import infra_config_catalog
import infra_config_generic as G
import infra_config_grammar as GR
from label_rules import exclusion_kind, expected_type, normalize_span


class _Loader(yaml.SafeLoader):
    pass


_Loader.add_multi_constructor("!", lambda loader, suffix, node: None)  # !vault and other tags


def parses(fmt: str, text: str):
    if fmt == "yaml":
        list(yaml.load_all(text, Loader=_Loader))
    elif fmt == "json":
        json.loads(text)
    elif fmt == "toml":
        tomllib.loads(text)
    elif fmt == "xml":
        ET.fromstring(text.encode())
    elif fmt == "ini":
        cp = configparser.ConfigParser(interpolation=None, strict=False, allow_no_value=True, delimiters=("=",))
        cp.read_string(text if text.lstrip().startswith("[") else "[top]\n" + text)
    elif fmt == "pickle":
        pickle.loads(text.encode("latin-1"))


class InfraConfigTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.raw = Path(cls.tmp.name) / "raw"
        B.write(cls.raw)
        cls.spec = B.parse_spec()
        cls.examples = C.read_jsonl(cls.raw / "examples.jsonl")
        cls.annotations = C.read_jsonl(cls.raw / "annotations.jsonl")
        cls.texts = {e["session_id"]: (cls.raw / "files" / e["session_id"] / e["path"]).read_text() for e in cls.examples}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    # ---- the spec and the catalog ----

    def test_spec_parse_counts_every_bullet(self):
        lines = B.SPEC.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(self.spec), sum(line.startswith("### ") for line in lines))
        bullets = sum(line.startswith("- ") and not line.startswith("- 출처") for line in lines)
        self.assertEqual(sum(len(s.items) for s in self.spec), bullets)
        # indented bullets are evidence lines of the item above, not items
        self.assertTrue(all(re.match(r"\s+- 근거:", line) for line in lines if re.match(r"\s+- ", line)))
        self.assertEqual((len(self.spec), bullets), (104, 751))

    def test_catalog_matches_spec_one_to_one(self):
        self.assertEqual(B.check_catalog(self.spec, infra_config_catalog.SECTIONS), [])

    def test_every_item_has_exactly_five_labeled_examples(self):
        per_item = Counter((e["section_no"], e["item_no"]) for e in self.examples if e["part"] == 1)
        want = {(s.number, i.number): B.EXAMPLES for s in self.spec for i in s.items}
        self.assertEqual(dict(per_item), want)
        labeled = Counter(a["session_id"] for a in self.annotations)
        self.assertTrue(all(labeled[e["session_id"]] for e in self.examples))
        self.assertEqual(B.verify(self.raw)["items"], 751)

    # ---- labels ----

    def test_spans_match_files(self):
        for a in self.annotations:
            C.check_annotation(self.texts[a["session_id"]], a)

    def test_gold_follows_labeling(self):
        for a in self.annotations:
            if not a["gold"]:
                continue
            text = self.texts[a["session_id"]]
            self.assertEqual(normalize_span(text, a["start"], a["end"]), (a["start"], a["end"]))
            if a["type"] != "PRIVATE_KEY":
                self.assertIsNone(exclusion_kind(text, a["start"], a["end"]), a)
            want = expected_type(text[a["start"]:a["end"]])
            self.assertTrue(want is None or want == a["type"], a)

    def test_known_doc_examples_never_appear(self):
        doc = ("AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI/K7MDENG", "hvs.CvmS4c0DPTvHv5eJgXWMJg9r", "open sesame")
        self.assertFalse([sid for sid, t in self.texts.items() if any(x in t for x in doc)])

    def test_gold_values_are_unique(self):
        values = Counter()
        for a in self.annotations:
            if a["gold"]:
                values[a["value_sha256"]] += 1
        self.assertEqual(max(values.values()), 1)

    def test_not_gold_kinds_are_known(self):
        kinds = {a["kind"] for a in self.annotations if not a["gold"]}
        self.assertLessEqual(kinds, {"reference", "identifier", "hash", "setting", "public_key", "encrypted", "code",
                                     "non_credential", "descriptor", "template", "redaction", "empty"})

    def test_structured_files_parse(self):
        bad = []
        for e in self.examples:
            try:
                parses(e["format"], self.texts[e["session_id"]])
            except Exception as exc:  # noqa: BLE001
                bad.append((e["session_id"], str(exc)[:80]))
        self.assertEqual(bad, [])

    # ---- part 2: generic-key pairs embedded in part 1 files ----

    def p2(self):
        return [a for a in self.annotations if a["part"] == 2]

    def test_part2_lives_in_part1_files(self):
        self.assertTrue(all(e["session_id"].startswith("ic-p1-") and e["part"] == 1 for e in self.examples))
        carriers = [e for e in self.examples if "p2" in e]
        per_item = Counter((e["section_no"], e["item_no"]) for e in carriers)
        self.assertEqual(max(per_item.values()), 1)  # one carrying example per item
        self.assertEqual({a["session_id"] for a in self.p2()}, {e["session_id"] for e in carriers})
        self.assertEqual(Counter(e["p2"]["pairs"] for e in carriers).keys(), {1, 2, 3})
        sections = {e["section_no"] for e in carriers}
        self.assertEqual(set(range(1, 105)) - sections, {41, 42, 43, 63, 64, 75, 76, 84, 89, 91, 92, 93, 94, 100, 101, 102, 103, 104})
        self.assertEqual({e["p2"]["style"] for e in carriers}, set(G.HOSTS))  # every host style is used

    def test_part2_balance(self):
        p2 = self.p2()
        roles = Counter(a["role"] for a in p2)
        self.assertEqual(roles["positive"], roles["trap"])
        self.assertGreaterEqual(roles["positive"], 608)  # at least the volume of the former standalone part 2
        self.assertEqual(roles["near_miss"], sum("p2" in e for e in self.examples))
        for role in ("positive", "trap"):
            keys = Counter(a["key"] for a in p2 if a["role"] == role)
            self.assertEqual(set(keys), set(G.KEYS))
            self.assertLessEqual(max(keys.values()) - min(keys.values()), 1, role)
        self.assertEqual({a["pair_value_kind"] for a in p2 if a["role"] == "positive"}, {p[0] for p in G.POSITIVE})
        self.assertEqual({a["pair_value_kind"] for a in p2 if a["role"] == "trap"}, {t[0] for t in G.TRAPS})
        self.assertEqual({a["trap_category"] for a in p2 if a["role"] == "trap"},
                         {"numeric_id", "hash_checksum", "setting_name", "identifier", "placeholder_redaction"})
        self.assertTrue(all(a["gold"] == (a["role"] == "positive") for a in p2))
        by_file = defaultdict(Counter)
        for a in p2:
            by_file[a["session_id"]][(a["key"], a["role"])] += 1
        for sid, c in by_file.items():  # each positive key has its same-key trap in the same file
            for (key, role), n in c.items():
                if role == "positive":
                    self.assertEqual(c[(key, "trap")], n, (sid, key))

    def test_part2_traps_fit_their_keys(self):
        for a in self.p2():
            if a["role"] == "trap" and a["key"] in G.CRED_WORD_KEYS:
                self.assertNotIn(a["trap_category"], {"hash_checksum", "identifier"})

    def test_part2_values_read_back_in_the_host_grammar(self):
        rows = defaultdict(list)
        for a in self.p2():
            rows[a["session_id"]].append(a)
        for e in self.examples:
            if "p2" in e:
                GR.check(e["format"], self.texts[e["session_id"]], rows[e["session_id"]], tuple(e["p2"]["block"]))

    def test_part2_grammar_rejects_a_broken_line(self):
        """A stray quote before a value, or a separator from another format, fails every host's check."""
        rows = defaultdict(list)
        for a in self.p2():
            rows[a["session_id"]].append(a)
        done = set()
        for e in self.examples:
            if "p2" not in e or e["p2"]["style"] in done:
                continue
            done.add(e["p2"]["style"])
            text, mine = self.texts[e["session_id"]], sorted(rows[e["session_id"]], key=lambda a: a["start"])
            a = next(r for r in mine if r["role"] == "positive")
            broken = text[:a["start"]] + '"' + text[a["start"]:]
            moved = [dict(r, start=r["start"] + (r["start"] >= a["start"]), end=r["end"] + (r["start"] >= a["start"])) for r in mine]
            block = (e["p2"]["block"][0], e["p2"]["block"][1] + 1)
            with self.assertRaises(GR.GrammarError, msg=e["p2"]["style"]):
                GR.check(e["format"], broken, moved, block)
        self.assertEqual(done, set(G.HOSTS))
        t = "A=1\nKEY: 1234\n"  # .env takes KEY=VALUE only
        with self.assertRaises(GR.GrammarError):
            GR.check("dotenv", t, [{"start": 10, "end": 14, "locator": ["KEY"]}], (4, len(t)))

    # ---- determinism, conversion, split ----

    def test_build_is_deterministic(self):
        with tempfile.TemporaryDirectory() as d:
            again = B.write(Path(d) / "raw")
        self.assertEqual(again["files_sha256"], json.loads((self.raw / "manifest.json").read_text())["files_sha256"])

    def test_convert_and_split(self):
        sessions, gold, labels, _ = C.convert(self.raw)
        self.assertEqual(len(sessions), len(self.examples))
        self.assertEqual(len(labels), len(self.annotations))
        self.assertEqual(len(gold), sum(a["gold"] for a in self.annotations))
        texts = {s["session_id"]: s["items"][0]["text"] for s in sessions}
        for g in gold:
            self.assertLess(g["span"]["start"], g["span"]["end"])
            self.assertLessEqual(g["span"]["end"], len(texts[g["session_id"]]))
        self.assertTrue(all(s["meta"]["origin"] == "authored" and s["meta"]["source"] == "infra-config" for s in sessions))
        files = C.make_split(sessions, gold)
        train = set(files["train.txt"].decode().split())
        test = set(files["test.txt"].decode().split())
        self.assertFalse(train & test)
        self.assertEqual(train | test, set(texts))
        split_of = {}
        group = {s["session_id"]: s["meta"]["group_id"] for s in sessions}
        for sid in train | test:
            split_of.setdefault(group[sid], set()).add("test" if sid in test else "train")
        self.assertTrue(all(len(v) == 1 for v in split_of.values()))  # no group straddles
        manifest = json.loads(files["manifest.json"])
        self.assertEqual(set(manifest["splits"]["test"]), {"part1"})  # part 2 lives in part 1 files and groups
        share = manifest["splits"]["test"]["part1"]["examples"] / sum(manifest["splits"][s]["part1"]["examples"] for s in ("train", "test"))
        self.assertTrue(0.1 < share <= 0.2, share)
        self.assertEqual(files, C.make_split(sessions, gold))

    def test_convert_rejects_a_tampered_file(self):
        a = next(a for a in self.annotations if a["gold"] and a["part"] == 1)
        path = self.raw / a["file"]
        text = path.read_text()
        try:
            path.write_text(text[:a["start"]] + ("Y" if text[a["start"]] == "Z" else "Z") + text[a["start"] + 1:])
            with self.assertRaises(C.Invalid):
                C.convert(self.raw)
        finally:
            path.write_text(text)


if __name__ == "__main__":
    unittest.main()
