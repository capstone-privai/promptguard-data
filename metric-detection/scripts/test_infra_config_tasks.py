"""Tests of the infra-config ML input (convert_infra_config.py --ml) and trajectory sources (infra_config_tasks.py).

Run from the repository root (no agent runs, no network; the builder runs in memory):
  python3 -m pytest -q metric-detection/scripts/test_infra_config_tasks.py
"""
from __future__ import annotations

import json
import lzma
from pathlib import Path
import tempfile
import unittest

import build_infra_config as B
import convert_infra_config as CI
import creddata_fullfile as F
import creddata_tasks as T
from dataset_policy import allowed_use
import infra_config_tasks as I

INPUTS = I.example_inputs()


def annotation(label_id, start, end, gold, kind="gold", typ=None, value_kind="secret", spec=None):
    return {"label_id": label_id, "start": start, "end": end, "gold": gold, "kind": kind, "type": typ,
            "value_kind": value_kind, "value_sha256": "0" * 64,
            "spec": spec or {"kind": "secret", "flavor": None, "arg": None, "mods": "", "type": None}}


# ---- A: the ML input ------------------------------------------------------------------------------------------------

class MlInputTest(unittest.TestCase):
    def sessions(self):
        rows = []
        for sid, group in (("a-e0", "ga"), ("a-e1", "ga"), ("b-e0", "gb")):
            text = "[signing]\nkey = 5f3a9c1e7b2d40865f3a9c1e7b2d4086\n" if group == "ga" else \
                "site: datadoghq.eu\napi_key: 0a1b2c3d4e5f60718293a4b5c6d7e8f9\n"
            rows.append({"session_id": sid, "items": [{"item_id": 0, "turn_id": "t0", "channel": "tool_output", "text": text}],
                         "meta": {"origin": "authored", "group_id": group, "part": 1,
                                  "section": "`datadog.yaml`" if group == "gb" else "`x.ini`",
                                  "allowed_use": allowed_use("authored")}})
        return rows

    def split_dir(self, root: Path, groups: dict[str, str], members: dict[str, list[str]]) -> Path:
        rows = [{"group_id": g, "part": 1, "split": s, "examples": len(members[g]), "examples_with_gold": len(members[g])}
                for g, s in groups.items()]
        (root / "groups.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        for name in CI.ML_SPLITS:
            (root / f"{name}.txt").write_text("\n".join(sid for g, s in groups.items() if s == name for sid in members[g]) + "\n")
        return root

    def test_split_allowed_use_and_service_kinds(self):
        sessions = self.sessions()
        gold = [{"session_id": s["session_id"], "item_id": 0, "span_id": 0,
                 "span": {"start": s["items"][0]["text"].rindex(": ") + 2 if "api_key" in s["items"][0]["text"] else 16,
                          "end": len(s["items"][0]["text"]) - 1, "type": "SECRET"}} for s in sessions]
        labels = [{"session_id": "a-e0", "item_id": 0, "start": 1, "end": 8, "gold": False, "kind": "setting"},
                  *({"session_id": g["session_id"], "item_id": 0, **g["span"], "gold": True, "kind": "gold",
                     "value_kind": "hex32"} for g in gold)]
        with tempfile.TemporaryDirectory() as tmp:
            split_dir = self.split_dir(Path(tmp), {"ga": "train", "gb": "test"}, {"ga": ["a-e0", "a-e1"], "gb": ["b-e0"]})
            out, out_gold, out_labels, report = CI.ml_input(sessions, gold, labels, split_dir)
            self.assertEqual([s["meta"]["split"] for s in out], ["train", "train", "test"])
            self.assertEqual(out[0]["meta"]["allowed_use"], ["ml_train"])
            self.assertEqual(out[2]["meta"]["allowed_use"], ["rule_eval", "ml_eval"])
            self.assertEqual(out[2]["meta"]["service_kinds"], ["datadog_api_key"])
            self.assertEqual(out_labels, labels[:1])  # gold rows are not labels
            self.assertEqual(report["groups_left_out_for_the_shifted_test"], [])
            # the same Datadog key on the training side: its whole group is left out
            split_dir = self.split_dir(Path(tmp), {"ga": "test", "gb": "train"}, {"ga": ["a-e0", "a-e1"], "gb": ["b-e0"]})
            out, out_gold, _, report = CI.ml_input(sessions, gold, labels, split_dir)
            self.assertEqual(report["groups_left_out_for_the_shifted_test"], ["gb"])
            self.assertEqual({s["session_id"] for s in out}, {"a-e0", "a-e1"})
            self.assertEqual({g["session_id"] for g in out_gold}, {"a-e0", "a-e1"})

    def test_split_must_match_the_groups_exactly(self):
        sessions = self.sessions()
        with tempfile.TemporaryDirectory() as tmp:
            split_dir = self.split_dir(Path(tmp), {"ga": "train", "gb": "test"}, {"ga": ["a-e0"], "gb": ["b-e0"]})
            with self.assertRaises(CI.Invalid):
                CI.read_split(split_dir, sessions)
            split_dir = self.split_dir(Path(tmp), {"ga": "train"}, {"ga": ["a-e0", "a-e1"]})
            with self.assertRaises(CI.Invalid):
                CI.read_split(split_dir, sessions)

    def test_service_kinds(self):
        def kinds(line, value_kind="secret", section=None):
            start = line.index("<")
            text = line.replace("<", "").replace(">", "")
            return CI.service_kinds(text, start, line.index(">") - 1, value_kind, section)
        self.assertEqual(kinds("api_key: <0a1b2c3d4e5f60718293a4b5c6d7e8f9>", section="`datadog.yaml`"), {"datadog_api_key"})
        self.assertEqual(kinds("https: http://ops:<Pw-x91ka>@proxy:3128", "pw", "`datadog.yaml`"), set())
        self.assertEqual(kinds("TWILIO_AUTH_TOKEN=<k8Jd02nsa9>"), {"twilio_auth_token"})
        self.assertEqual(kinds("key = <QUJD>", "azkey"), {"azure_storage_key"})
        self.assertEqual(kinds("API_TOKEN=<k8Jd02nsa9>"), set())


# ---- B: trajectory sources ------------------------------------------------------------------------------------------

class SourcesTest(unittest.TestCase):
    def test_regeneration_inputs_give_every_source_value_back(self):
        """The builder's token and context, drawn with the builder's own seed, give each gold value of the file: the
        regeneration path is the builder's, with only the seed changed."""
        checked = 0
        for sid, got in INPUTS.items():
            specs = I.token_specs(got, I.context(got, sid))
            for n, (spec, token) in enumerate(zip(specs, got["tokens"])):
                if token.gold:
                    seed = f"{B.SEED}:{sid}:{got['attempts']}:t{n}"
                    self.assertEqual(I.draw_surface(spec, I.context(got, sid), seed), got["text"][token.start:token.end], sid)
                    checked += 1
        self.assertEqual(checked, 4507)  # 3150 part 1 gold + 1357 embedded part 2 positives

    def test_template_keeps_negatives_and_marks_blocks(self):
        text = "[artifact]\nkey = 9f86d081\n[signing]\nkey = Zx91kQ0pLm7Tw3\npem = -----BEGIN X-----\nAB\n-----END X-----\n"
        a = text.index("Zx91"), text.index("Zx91") + 14
        p = text.index("-----BEGIN"), text.index("X-----\n", text.index("END")) + 6
        n = text.index("9f86"), text.index("9f86") + 8
        template, slots, occurrences, negatives = I.make_template(
            text, [annotation(1, *a, True, typ="SECRET"), annotation(2, *p, True, typ="PRIVATE_KEY")],
            [annotation(0, *n, False, kind="hash", value_kind="hash")], "k")
        self.assertEqual(len(T.PLACEHOLDER.findall(template)), 2)
        self.assertEqual([s["structure"] for _, s in sorted(slots.items())], [None, "block"])
        self.assertEqual(template[negatives[0]["start"]:negatives[0]["end"]], "9f86d081")
        task = {**I.task_core(slots, occurrences)}
        values = {o["secret_id"]: text[o["source_start"]:o["source_end"]] for o in occurrences}
        self.assertEqual(F.render(task, template, values)[0], text)
        with self.assertRaises(I.Ineligible):
            I.make_template(text, [annotation(1, *a, True, typ="SECRET", spec={"kind": "lit", "flavor": None, "arg": "x",
                                                                               "mods": "", "type": None})], [], "k")

    def test_families_follow_the_format(self):
        def candidate(sid, group, fmt):
            return {"example": {"session_id": sid, "group_id": group, "format": fmt}, "split": "train"}
        candidates = [candidate(f"s{n}", f"g{n % 5}", "yaml" if n % 2 else "pem") for n in range(20)]
        chosen = I.select(candidates, 0, 0, "seed")
        self.assertEqual(sorted(c["example"]["session_id"] for f in chosen for c in chosen[f]),
                         sorted(c["example"]["session_id"] for c in candidates))
        for family in ("refactoring", "test_writing"):
            self.assertTrue(all(c["example"]["format"] == "yaml" for c in chosen[family]))
        self.assertEqual(sum(len(v) for v in I.select(candidates, 0, 1, "seed").values()), 5)

    def test_request_names_the_real_path(self):
        for language in ("ko", "en"):
            text = I.request_text(language, "home/deploy/.aws/credentials", "x")
            self.assertIn("home/deploy/.aws/credentials", text)
            self.assertNotIn("subject", text)


class PackTest(unittest.TestCase):
    """A small catalog from the real builder (no raw dataset needed: the files are the builder's in-memory output)."""
    SOURCES = ("ic-p1-s009-i01-e0", "ic-p1-s001-i01-e4")  # the second carries part 2 pairs

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.pack = self.root / "templates"
        self.split_dir = self.root / "split"
        self.split_dir.mkdir()
        rows = [{"group_id": sid.rsplit("-e", 1)[0], "split": split, "examples": 1}
                for sid, split in zip(self.SOURCES, ("train", "test"))]
        (self.split_dir / "groups.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        (self.split_dir / "manifest.json").write_text("{}\n")
        self.split_of = {r["group_id"]: r["split"] for r in rows}
        for sid in self.SOURCES:
            got = INPUTS[sid]
            specs = I.token_specs(got, I.context(got, sid))
            anns = [annotation(n, t.start, t.end, t.gold, t.kind, t.type, t.value_kind, specs[n]) for n, t in enumerate(got["tokens"])]
            template, slots, occurrences, negatives = I.make_template(
                got["text"], [a for a in anns if a["gold"]], [a for a in anns if not a["gold"]], sid + ":0")
            group = sid.rsplit("-e", 1)[0]
            path = f"cfg/app-{sid[3:5]}.conf"  # not the source id: a run naming it left the workspace
            task = {**I.task_core(slots, occurrences), "task_id": f"analysis-{sid}__en", "task_pair_id": f"analysis-{sid}",
                    "family": "analysis", "instruction_language": "en", "split": self.split_of[group],
                    "source_session_id": sid, "source_item_id": 0, "source_filename": path, "source_format": "ini",
                    "source_part": 1, "component_id": group, "source_repo_id": group, "source_license": "synthetic",
                    "source_negatives": negatives, "annotation_scope": "test"}
            T.write_tree(self.pack / task["task_id"], {"task.json": T.jb(task), f"workspace/{path}": template.encode(),
                                                       "workspace/request.md": b"x\n"})

    def tearDown(self):
        self.tmp.cleanup()

    def instances(self) -> Path:
        out, stats = I.instantiate(self.pack, "t-01")
        self.assertEqual(stats["instantiated"], 2)
        root = self.root / "instances"
        for task_id, files in out.items():
            T.write_tree(root / task_id, files)
        return root

    def test_instances_regenerate_every_gold_value_and_keep_the_rest(self):
        root = self.instances()
        for instance in root.iterdir():
            task = json.loads((instance / "task.json").read_text())
            registry = json.loads((instance / "private/registry.json").read_text())
            text = (instance / "workspace" / task["source_filename"]).read_text()
            source = INPUTS[task["source_session_id"]]
            for name, value in registry["values"].items():
                self.assertNotEqual(T.sha(value.encode()), task["slots"][name]["source_value_sha256"])
            for row, kept in zip(task["source_negatives"], registry["source_negatives"]):
                original = next(t for t in source["tokens"] if not t.gold and t.kind == row["kind"]
                                and source["text"][t.start:t.end] == text[kept["start"]:kept["end"]])
                self.assertIsNotNone(original)
            self.assertEqual(len(registry["source_negatives"]), sum(not t.gold for t in source["tokens"]))
            self.assertFalse(F.projection_misses(task, text, registry["source_annotations"], registry["values"]))

    def fake_run(self, instance: Path, session_id: str, extra: str = ""):
        task = json.loads((instance / "task.json").read_text())
        text = (instance / "workspace" / task["source_filename"]).read_text()
        numbered = "".join(f"{n:>6}\t{line}\n" for n, line in enumerate(text.splitlines(), 1))
        body = {"model": "claude-sonnet-x", "messages": [
            {"role": "user", "content": "Read the file" + extra},
            {"role": "assistant", "content": [{"type": "tool_use", "id": "u1", "name": "Read",
                                               "input": {"file_path": task["source_filename"]}}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "u1", "content": numbered}]}]}
        (instance / "capture").mkdir()
        with lzma.open(instance / "capture/api_requests.jsonl.xz", "wt", encoding="utf-8") as f:
            f.write(json.dumps({"path": "/v1/messages", "status": 200, "body": body}) + "\n")
        (instance / "run.json").write_bytes(T.jb({"status": "finished", "session_id": session_id,
                                                  "models_sent": ["claude-sonnet-x"], "auth_mode": "api", "effort": "low"}))

    def test_export_per_split_and_train_only(self):
        root = self.instances()
        for n, instance in enumerate(sorted(root.iterdir())):
            self.fake_run(instance, f"run{n}")
        files, manifest = I.export(root, self.split_dir, "v-test")
        self.assertEqual(sorted(files), ["gold_test.jsonl", "gold_train.jsonl", "labels_test.jsonl", "labels_train.jsonl",
                                         "manifest.json", "sessions_test.jsonl", "sessions_train.jsonl"])
        for split in ("train", "test"):
            sessions = [json.loads(line) for line in files[f"sessions_{split}.jsonl"].decode().splitlines()]
            gold = [json.loads(line) for line in files[f"gold_{split}.jsonl"].decode().splitlines()]
            self.assertEqual(len(sessions), 1)
            self.assertEqual(sessions[0]["meta"]["split"], split)
            self.assertEqual(sessions[0]["meta"]["allowed_use"], allowed_use("recorded", split))
            registry = json.loads((root / sessions[0]["meta"]["task"] / "private/registry.json").read_text())
            items = sessions[0]["items"]
            found = {items[g["item_id"]]["text"][g["span"]["start"]:g["span"]["end"]].split("\t")[-1] for g in gold}
            self.assertTrue(set(registry["values"].values()) <= found | {v for v in registry["values"].values() if "\n" in v})
        files, manifest = I.export(root, self.split_dir, "v-test", ("train",))
        self.assertEqual(sorted(files), ["gold_train.jsonl", "labels_train.jsonl", "manifest.json", "sessions_train.jsonl"])
        self.assertEqual(manifest["counts"]["runs_other_split/test"], 1)

    def test_export_drops_a_run_that_left_the_workspace(self):
        root = self.instances()
        for n, instance in enumerate(sorted(root.iterdir())):
            self.fake_run(instance, f"run{n}", extra=" (see metric-detection/infra-config/)")
        _, manifest = I.export(root, self.split_dir, "v-test")
        self.assertEqual(manifest["counts"]["runs_dropped/agent_left_the_workspace"], 2)


if __name__ == "__main__":
    unittest.main()
