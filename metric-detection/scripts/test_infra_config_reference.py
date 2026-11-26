"""infra-config reference traps (infra_config_reference.py): policy coverage, labels, validation (with negative
tests: a foreign syntax, a quote that makes it literal, a place where the reader does not resolve it) and the
converter / trajectory chain keeping them as traps.

  python3 -m pytest -q metric-detection/scripts/test_infra_config_reference.py
"""
from collections import Counter, defaultdict
import json
import re
import unittest

import build_infra_config as B
import convert_infra_config as C
import infra_config_grammar as GR
import infra_config_reference as REF
from label_rules import exclusion_kind
from value_gen import Draw

TRAJ = B.REPO_ROOT / "runs" / "infra-config-traj-v1"


def row(text, value, locator, section, style, syntax, path="x", nth=0):
    start = [m.start() for m in re.finditer(re.escape(value), text)][nth]
    return {"start": start, "end": start + len(value), "locator": locator,
            "reference": {"policy": section, "host_style": style, "syntax": syntax, "path": path}}


class ReferencePolicyTest(unittest.TestCase):
    def test_policy_syntaxes_are_free_references_of_the_research(self):
        db = REF.syntax_db()
        for pol in REF._P:
            for f in pol.forms:
                x = db[f.syntax]
                self.assertEqual(x["kind"], "reference", f.syntax)  # no ciphertext, no ${random.*}
                self.assertFalse(x.get("key_bound"), f.syntax)
            self.assertTrue(set(pol.foreign) <= set(REF.FOREIGN), pol.section)
            self.assertTrue(set(pol.allowed) <= {"", '"', "'"})
        shapes = set(REF.names_db()["shapes"])
        for slot in REF.SLOTS.values():
            self.assertTrue(set(slot.shapes) <= shapes, slot)

    def test_every_form_makes_valid_values(self):
        for pol in REF._P:
            for n in range(len(pol.forms) * 5):
                ref = REF.make(pol, Draw(f"t:{pol.section}:{n}"), n, set(), ("billing",))
                self.assertEqual(REF.check_value(pol, ref["syntax"], ref["value"], pol.wrap or ref["quote"]), [], ref)
                self.assertEqual(ref["form"], pol.forms[n % len(pol.forms)].text)

    def test_policy_and_skip_cover_every_carrying_host(self):
        examples = [json.loads(x) for x in (B.OUT / "examples.jsonl").read_text().splitlines()]
        for e in (e for e in examples if "p2" in e):
            key = (e["section_no"], e["p2"]["style"])
            pol = REF.policy_for(*key, e["path"])
            self.assertTrue(pol is not None or key in REF.SKIP, key)
            self.assertEqual(e["p2"].get("references", 0), e["p2"]["pairs"] if pol else 0, e["session_id"])


class ReferenceLabelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = [json.loads(x) for x in (B.OUT / "examples.jsonl").read_text().splitlines()]
        cls.annotations = [json.loads(x) for x in (B.OUT / "annotations.jsonl").read_text().splitlines()]
        cls.texts = {e["session_id"]: (B.OUT / "files" / e["session_id"] / e["path"]).read_text() for e in cls.examples}

    def test_one_same_key_reference_per_pair(self):
        by_file = defaultdict(Counter)
        for a in self.annotations:
            if a["part"] == 2:
                by_file[a["session_id"]][(a["role"], a["key"])] += 1
        refs = 0
        for e in self.examples:
            if not e.get("p2", {}).get("references"):
                continue
            c = by_file[e["session_id"]]
            pos = Counter({k: n for (r, k), n in c.items() if r == "positive"})
            self.assertEqual(Counter({k: n for (r, k), n in c.items() if r == "reference"}), pos, e["session_id"])
            refs += sum(pos.values())
        self.assertGreater(refs, 600)

    def test_references_are_labeled_reference_and_kept_verbatim(self):
        for a in self.annotations:
            if a.get("role") != "reference":
                continue
            text = self.texts[a["session_id"]]
            self.assertFalse(a["gold"])
            self.assertEqual((a["kind"], a["trap_category"]), ("reference", "reference"))
            self.assertTrue(a["value_kind"].startswith("xref:"), a["value_kind"])
            self.assertEqual(exclusion_kind(text, a["start"], a["end"]), "reference", text[a["start"]:a["end"]])
            self.assertNotIn("«", text[a["start"]:a["end"]])

    def test_converter_keeps_references_as_traps(self):
        _, gold, labels, _ = C.convert(B.OUT)
        refs = [r for r in labels if r.get("role") == "reference"]
        self.assertEqual(len(refs), sum(a.get("role") == "reference" for a in self.annotations))
        self.assertTrue(all(not r["gold"] and r["kind"] == "reference" and r["reference"]["syntax"] for r in refs))
        spans = {(g["session_id"], g["span"]["start"]) for g in gold}
        self.assertFalse(any((r["session_id"], r["start"]) in spans for r in refs))

    @unittest.skipUnless((TRAJ / "templates").is_dir(), "no trajectory pack (infra_config_tasks.py build)")
    def test_trajectory_templates_keep_references_verbatim(self):
        by_sid = {a["session_id"]: [] for a in self.annotations}
        for a in self.annotations:
            by_sid[a["session_id"]].append(a)
        kept = 0
        for task_file in sorted((TRAJ / "templates").glob("*/task.json")):
            task = json.loads(task_file.read_text())
            template = (task_file.parent / "workspace" / task["source_filename"]).read_text()
            source = self.texts[task["source_session_id"]]
            want = sorted(source[a["start"]:a["end"]] for a in by_sid[task["source_session_id"]] if a.get("role") == "reference")
            got = sorted(template[n["start"]:n["end"]] for n in task["source_negatives"] if n.get("role") == "reference")
            self.assertEqual(got, want, task["task_id"])
            self.assertFalse(any("{{secret:" in v for v in got))
            kept += len(got)
        self.assertGreater(kept, 0)


class ReferenceValidationTest(unittest.TestCase):
    """infra_config_grammar.check rejects a reference trap that is not a reference where it stands."""

    def ok(self, fmt, text, rows, block=None):
        GR.check(fmt, text, rows, block or (0, len(text)))

    def bad(self, fmt, text, rows, block=None):
        with self.assertRaises(GR.GrammarError):
            GR.check(fmt, text, rows, block or (0, len(text)))

    def test_github_actions_expression_in_compose(self):
        for value, check in (("${API_TOKEN}", self.ok), ("${{ secrets.API_TOKEN }}", self.bad), ("$$API_TOKEN", self.bad)):
            text = f"services: {{}}\nx-from_env:\n  token: {value}\n"
            check("yaml", text, [row(text, value, {"doc": -1, "path": ["x-from_env", "token"]}, 2, "yaml_compose",
                                     "compose_interpolation")])

    def test_percent_var_in_yaml(self):
        for value, check in (("${NPM_TOKEN}", self.ok), ("%NPM_TOKEN%", self.bad)):
            text = f"env_ref:\n  token: '{value}'\n"
            check("yaml", text, [row(text, value, {"doc": -1, "path": ["env_ref", "token"]}, 45, "yaml", "yarnrc_env_expansion")])

    def test_github_actions_reference_outside_a_job_env(self):
        value = "${{ secrets.DEPLOY_TOKEN }}"
        text = f"on: push\njobs:\n  sync:\n    runs-on: ubuntu-latest\n    env:\n      CI_SECRET_TOKEN: {value}\nci_secret:\n  token: {value}\n"
        self.ok("yaml", text, [row(text, value, {"doc": -1, "path": ["jobs", "sync", "env", "CI_SECRET_TOKEN"]}, 21, "yaml",
                                   "gha_expression_context")])
        self.bad("yaml", text, [row(text, value, {"doc": -1, "path": ["ci_secret", "token"]}, 21, "yaml",
                                    "gha_expression_context", nth=1)])

    def test_dockerfile_arg_default_is_not_substituted(self):
        text = "FROM alpine\nENV FROM_ENV_TOKEN=${API_TOKEN}\nARG ENV_REF_TOKEN=${API_TOKEN}\n"
        self.ok("dockerfile", text, [row(text, "${API_TOKEN}", ["ENV", "FROM_ENV_TOKEN"], 3, "dockerfile", "dockerfile_env_replacement")])
        self.bad("dockerfile", text, [row(text, "${API_TOKEN}", ["ARG", "ENV_REF_TOKEN"], 3, "dockerfile",
                                          "dockerfile_env_replacement", nth=1)])

    def test_k8s_configmap_data_is_literal(self):
        text = ("apiVersion: v1\nkind: ConfigMap\ndata:\n  token: $(API_TOKEN)\n---\napiVersion: v1\nkind: Pod\nspec:\n"
                "  containers:\n  - name: app\n    env:\n    - name: API_TOKEN\n      valueFrom: {secretKeyRef: {name: app, key: token}}\n"
                "    - name: FROM_ENV_TOKEN\n      value: $(API_TOKEN)\n")
        self.ok("yaml", text, [row(text, "$(API_TOKEN)", {"doc": -1, "path": ["spec", "containers", 0, "env", 1, "value"]}, 5,
                                   "yaml_k8s", "k8s_dependent_env_var", nth=1)])
        self.bad("yaml", text, [row(text, "$(API_TOKEN)", {"doc": 0, "path": ["data", "token"]}, 5, "yaml_k8s",
                                    "k8s_dependent_env_var")])

    def test_cloudformation_mappings_take_no_dynamic_reference(self):
        value = "{{resolve:ssm:/app/prod/api-token}}"
        text = f"Mappings:\n  Store:\n    Config:\n      token: '{value}'\n"
        self.bad("yaml", text, [row(text, value, {"doc": -1, "path": ["Mappings", "Store", "Config", "token"]}, 15, "yaml_cfn",
                                    "cfn_dynamic_reference_ssm")])

    def test_quote_that_makes_it_literal(self):
        for q, check in (('"', self.ok), ("'", self.bad)):
            text = f"FROM_ENV_TOKEN={q}${{API_TOKEN}}{q}\n"
            check("dotenv", text, [row(text, "${API_TOKEN}", ["FROM_ENV_TOKEN"], 1, "dotenv", "compose_envfile_interpolation")])
        for q, check in (("", self.ok), ('"', self.bad)):
            text = f"locals {{\n  input_var = {{ token = {q}var.api_token{q} }}\n}}\n"
            check("hcl", text, [row(text, "var.api_token", ["locals", "input_var", "token"], 10, "hcl_locals", "tf_expression_reference")])
        for q, check in (('"', self.ok), ("", self.bad)):
            text = f"global\n    setenv FROM_ENV_TOKEN {q}${{API_TOKEN}}{q}\n"
            check("haproxy", text, [row(text, "${API_TOKEN}", ["FROM_ENV_TOKEN"], 85, "haproxy", "haproxy_env_var")])

    def test_no_dollar_expansion_in_systemd_environment(self):
        for value, check in (("%d/api_token", self.ok), ("${API_TOKEN}", self.bad)):
            text = f"[Service]\nLoadCredential=api_token:/etc/app/api_token\nEnvironment=SECRET_FILE_TOKEN={value}\n"
            check("systemd", text, [row(text, value, ["SECRET_FILE_TOKEN"], 97, "systemd", "systemd_specifier")])

    def test_hiera_config_file_takes_no_lookup(self):
        value = "%{lookup('profile::app::db_password')}"
        text = f'store_ref:\n  token: "{value}"\n'
        rows = lambda path: [row(text, value, {"doc": -1, "path": ["store_ref", "token"]}, 20, "yaml", "hiera_interpolation", path)]  # noqa: E731
        self.ok("yaml", text, rows("data/common.yaml"))
        self.bad("yaml", text, rows("environments/prod/hiera.yaml"))

    def test_a_syntax_the_section_does_not_allow(self):
        text = "from_env.token=${API_TOKEN}\n"  # rabbitmq.conf takes $(VAR), not ${VAR}
        self.bad("sysctl", text, [row(text, "${API_TOKEN}", ["from_env.token"], 80, "sysctl", "rabbitmq_env_interpolation")])
        self.bad("sysctl", text, [row(text, "${API_TOKEN}", ["from_env.token"], 80, "sysctl", "compose_interpolation")])

    def test_built_files_with_one_reference_moved_are_rejected(self):
        """Every built reference trap, read back at a top-level group of its own file instead of its policy's place,
        fails where the policy is not the pair location."""
        examples = [json.loads(x) for x in (B.OUT / "examples.jsonl").read_text().splitlines()]
        anns = defaultdict(list)
        for line in (B.OUT / "annotations.jsonl").read_text().splitlines():
            a = json.loads(line)
            if a.get("role") == "reference":
                anns[a["session_id"]].append(a)
        tried = set()
        for e in examples:
            if e["session_id"] not in anns or e["p2"]["style"] in tried:
                continue
            a = anns[e["session_id"]][0]
            if a["reference"]["placement"] in ("pair", "kafka_provider", "systemd_cred"):
                continue
            tried.add(e["p2"]["style"])
            moved = dict(a, locator={"doc": -1, "path": ["moved", "token"]} if e["format"] == "yaml" else ["ARG", "X"])
            with self.assertRaises(REF.ReferenceError):
                REF.validate((B.OUT / a["file"]).read_text(), moved)
        self.assertGreaterEqual(len(tried), 4)


if __name__ == "__main__":
    unittest.main()
