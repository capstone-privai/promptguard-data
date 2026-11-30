"""matrix_latency: 4 KB inputs, percentiles, cell selection, the summary table and table 1. No detector is loaded.

  python3 -m unittest discover -s metric-latency/tests
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import matrix_latency as ml  # noqa: E402


def session(items):
    return json.dumps({"session_id": "s", "items": [{"item_id": i, "turn_id": "t", "channel": c, "text": t}
                                                    for i, (c, t) in enumerate(items)]})


class InputTests(unittest.TestCase):
    def test_cut_utf8_is_exactly_the_size(self) -> None:
        text = "가" * 2000  # 3 bytes each: 4096 is not a multiple of 3
        cut = ml.cut_utf8(text.encode(), 4096)
        self.assertEqual(len(cut.encode("utf-8")), 4096)
        self.assertTrue(cut.startswith("가" * 1365))
        self.assertEqual(ml.cut_utf8(b"a" * 5000, 4096), "a" * 4096)

    def test_eval_windows_scored_channels_only_and_seeded(self) -> None:
        line = "x" * 99 + "\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.jsonl"
            path.write_text("\n".join([
                session([("prompt", "short"), ("tool_output", "가나다\n" + line * 60)]),
                session([("tool_input", line * 80), ("instructions", line * 50)]),
            ]) + "\n", encoding="utf-8")
            texts, info = ml.eval_windows(path, 30, seed=1)
            again, _ = ml.eval_windows(path, 30, seed=1)
            other, _ = ml.eval_windows(path, 30, seed=2)
        self.assertEqual(texts, again)
        self.assertNotEqual(texts, other)
        self.assertEqual(info["eligible_items"], 2)  # tool_input is not scored, the prompt is too short
        self.assertEqual({source for _, source in texts}, {"tool_result", "claude_md"})
        self.assertTrue(all(len(text.encode("utf-8")) == 4096 for text, _ in texts))
        self.assertLessEqual(info["distinct_windows"], 30)

    def test_eval_windows_needs_a_long_item(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.jsonl"
            path.write_text(session([("prompt", "short")]) + "\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                ml.eval_windows(path, 3)

    def test_synthetic_workload(self) -> None:
        texts, info = ml.build_workload("synthetic", 5, 0)
        self.assertEqual(info["kind"], "synthetic")
        self.assertTrue(all(len(t.encode("utf-8")) == 4096 and s == "tool_result" for t, s in texts))
        self.assertEqual(len({t for t, _ in texts}), 5)
        self.assertEqual(info["fingerprint"], ml.build_workload("synthetic", 5, 0)[1]["fingerprint"])
        self.assertNotEqual(info["fingerprint"], ml.build_workload("synthetic", 5, 1)[1]["fingerprint"])

    def test_auto_falls_back_to_synthetic(self) -> None:
        _, info = ml.build_workload("auto", 2, 0, eval_set=Path("/nonexistent/sessions.jsonl"))
        self.assertEqual(info["kind"], "synthetic")


class PercentileTests(unittest.TestCase):
    def test_nearest_rank(self) -> None:
        values = [float(v) for v in range(100, 0, -1)]  # 1..100, unsorted
        self.assertEqual(ml.percentiles(values), {"p50": 50.0, "p90": 90.0, "p95": 95.0, "p99": 99.0})
        self.assertEqual(ml.percentiles([7.0]), {"p50": 7.0, "p90": 7.0, "p95": 7.0, "p99": 7.0})
        self.assertEqual(ml.percentiles(list(range(1, 1001)))["p99"], 990)


def fake_commits():
    def commit(sha, date, models, subject):
        return {"sha": sha * 7 + "abc", "time": datetime.fromisoformat(date + "T00:00+09:00"), "date": date,
                "subject": subject, "ml_adapters": [], "models": models}
    return [commit("1", "2026-10-01", ["base"], "first"),
            commit("2", "2026-11-01", ["base", "v10"], "Merge pull request #9 from x/y")]


def ok(p):
    return {"status": "ok", "calls": 10, "failed_calls": 0,
            "latency_ms": {"p50": p, "p90": p + 1, "p95": p + 2, "p99": p + 3, "mean": p, "min": p, "max": p + 3}}


class TableTests(unittest.TestCase):
    def test_cells_and_selection(self) -> None:
        cells = ml.matrix_cells(fake_commits())
        self.assertEqual([c["key"] for c in cells], ["prototype", "1111111/base", "2222222/base", "2222222/v10"])
        self.assertEqual([c["key"] for c in ml.select_cells(cells, ["prototype", "2222/v10"])], ["prototype", "2222222/v10"])
        self.assertEqual([c["key"] for c in ml.select_cells(cells, ["*/base"])], ["1111111/base", "2222222/base"])
        self.assertEqual([c["key"] for c in ml.select_cells(cells, ["2"])], ["2222222/base", "2222222/v10"])
        with self.assertRaises(ValueError):
            ml.select_cells(cells, ["1111111/v10"])
        self.assertEqual(ml.cell_file("2222222/v10"), "2222222__v10.json")

    def test_table_layout(self) -> None:
        records = {"prototype": ok(0.5), "2222222/base": ok(25.0),
                   "2222222/v10": {"status": "skipped", "reason": "model missing"}}
        md = ml.table(fake_commits(), ["base", "v10", "qwen"], records)
        rows = [line for line in md.splitlines() if line.startswith("| ")]
        self.assertEqual(rows[0], "| 시스템 | 날짜 | base | v10 | qwen |")
        self.assertEqual(rows[1], f"| prototype {ml.PROTOTYPE_LABEL} |  | 0.50 / 1.50 / 2.50 / 3.50 | - | - |")
        self.assertEqual(rows[2], "| 1111111 first | 2026-10-01 | (not run) | - | - |")
        self.assertEqual(rows[3], "| 2222222 #9 | 2026-11-01 | 25.0 / 26.0 / 27.0 / 28.0 | (skipped) | - |")
        self.assertIn("2222222/v10: model missing", md)

    def test_csv_rows_follow_the_matrix(self) -> None:
        records = {"2222222/v10": ok(5.0), "prototype": ok(1.0)}
        rows = ml.csv_rows(fake_commits(), records)
        self.assertEqual([r["cell"] for r in rows], ["prototype", "2222222/v10"])
        self.assertEqual(rows[1]["p99_ms"], 8.0)
        self.assertEqual(rows[1]["date"], "2026-11-01")
        self.assertEqual(set(rows[0]), set(ml.CSV_FIELDS))


def measured(p, **extra):
    record = {**ok(p), "over_timeout": 0, "fail_closed": 0, "errors": {}, "env": {}, "loadavg_start": [1.0, 1.0, 1.0],
              "loadavg_end": [1.5, 1.0, 1.0]}
    record["latency_ms"]["max"] = p + 3
    return {**record, **extra}


def stages(**parts):
    spread = lambda p50, p90: {"p50": p50, "p90": p90, "p95": p90, "p99": p90, "mean": p50, "min": 0.0, "max": p90}
    out = {name: {**spread(p50, p90), "model_ran": ran} for name, (p50, p90, ran) in parts.items()}
    out["models"] = spread(sum(v[0] for v in parts.values()), sum(v[1] for v in parts.values()))
    return out


class Table1Tests(unittest.TestCase):
    """The Notion latency table 1: configurations by environment variable, stage timing, the summary."""

    def config(self, key):
        return next(c for c in ml.TABLE1 if c["key"] == key)

    def test_seven_configurations_in_table_order(self) -> None:
        self.assertEqual([c["key"] for c in ml.TABLE1 if not c.get("extra")], [
            "prototype", "base", "base+verifier", "v10", "v10+verifier", "mmbert-traj+verifier", "qwen-traj+verifier"])

    def test_environment_only_selects_models(self) -> None:
        self.assertEqual(ml.config_env(self.config("base"), None, "cpu", None), {})
        self.assertEqual(ml.config_env(self.config("base"), None, "cpu", "60"), {})  # no model, nothing to time out
        self.assertEqual(ml.config_env(self.config("base+verifier"), None, "cpu", None), {
            "PG_DETECTOR_CANDIDATE_POLICY": "verifier", "PG_VERIFIER_BUNDLE": ml.VERIFIER_BUNDLE, "PG_VERIFIER_DEVICE": "cpu"})
        self.assertEqual(ml.config_env(self.config("v10"), "models/span-detector-v10", "cuda", "60"), {
            "PG_DETECTOR_ENABLE": "ml-span", "PG_ML_CHECKPOINT": "models/span-detector-v10", "PG_ML_DEVICE": "cuda",
            "PG_ML_TIMEOUT_SECONDS": "60"})
        self.assertEqual(ml.config_env(self.config("mmbert-base-traj+verifier"), "models/span-creddata-mmbert-base", "cpu",
                                       None, "full")["PG_ML_SCOPE"], "full")
        self.assertNotIn("PG_ML_SCOPE", ml.config_env(self.config("base+verifier"), None, "cpu", None, "full"))
        both = ml.config_env(self.config("qwen-traj+verifier"), "/bundles/token-span-creddata-qwen", "cpu", None)
        self.assertEqual(both["PG_ML_CHECKPOINT"], "/bundles/token-span-creddata-qwen")
        self.assertEqual(both["PG_DETECTOR_CANDIDATE_POLICY"], "verifier")
        self.assertIn("PG_ML_CHECKPOINT=…/token-span-creddata-qwen", ml.short_env(both))

    def test_stage_clock_wraps_from_outside(self) -> None:
        class Adapter:
            def scan_many(self, texts):
                return [len(t) for t in texts]

        adapter, clock = Adapter(), ml.StageClock()
        clock.wrap(adapter, "scan_many")
        self.assertEqual(adapter.scan_many(["ab", "c"]), [2, 1])
        self.assertEqual(adapter.scan_many([]), [])
        ms, calls = clock.take()
        self.assertEqual(calls, 2)
        self.assertGreaterEqual(ms, 0.0)
        self.assertEqual(clock.take(), (0.0, 0))  # read once per detector call

    def test_bundle_problem(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "verifier-x"
            self.assertEqual(ml.bundle_problem(folder, None, "bundle.json", {})[0], "번들 없음: verifier-x")
            folder.mkdir()
            (folder / "bundle.json").write_text("{}")
            (folder / "model.safetensors").write_bytes(b"pointer")  # a Git LFS pointer is not weights
            self.assertEqual(ml.bundle_problem(folder, None, "bundle.json", {})[0], "번들 없음: verifier-x")
            (folder / "model.safetensors").write_bytes(b"w" * 2048)
            problem, identity = ml.bundle_problem(folder, None, "bundle.json", {})
            self.assertIsNone(problem)
            self.assertIn("채점 때와 다름", ml.bundle_problem(folder, "0" * 64, "bundle.json", {})[0])
            self.assertIsNone(ml.bundle_problem(folder, identity["weights_sha256"], "bundle.json", {})[0])

    def test_summary(self) -> None:
        timeout = {"ADAPTER_FAILURE:ml-span": 4}
        records = {
            "prototype": measured(2.0),
            "base": measured(80.0),
            "base+verifier": {"status": "skipped", "reason": "번들 없음: verifier-creddata-mmbert-small"},
            "v10": measured(400.0, stage_ms=stages(ml=(300.0, 900.0, 6))),
            "qwen-traj+verifier": measured(700.0, failed_calls=4, fail_closed=5, over_timeout=1, errors=timeout,
                                           stage_ms=stages(ml=(1.0, 4000.0, 6), verifier=(0.0, 500.0, 3))),
            "qwen-traj+verifier@ml-timeout-60": measured(900.0, over_timeout=3, fail_closed=3,
                                                          stage_ms=stages(ml=(1.0, 9000.0, 6), verifier=(0.0, 500.0, 3))),
        }
        meta = {"device": "cpu", "calls": 10, "warmup": 2, "gap": 0.5}
        md = ml.table1_md(records, meta).splitlines()
        self.assertEqual(md[2], "| 구성 | F2(v3) | 4KB p50 | 4KB p90 | ML·검증기만 p90 |")  # the first table of the file
        self.assertEqual(md[4:11], [
            "| 프로토타입 (CredSweeper 단독) | 0.843 | 2.00 | 3.00 | - |",
            "| ML 끔 (기본값) | 0.859 | 80.0 | 81.0 | - |",
            "| ML 끔 + 검증기 (mmBERT-small) | 0.914 | 건너뜀: 번들 없음: verifier-creddata-mmbert-small | - | - |",
            "| v10 | 0.839 | 400.0 | 401.0 | 900.0 |",
            "| v10 + 검증기 | 0.892 | 재지 않음 | - | - |",
            "| token-span mmbert + 검증기 | 0.918 | 재지 않음 | - | - |",
            "| token-span qwen (causal) + 검증기 † | 0.920 | 700.0 | 701.0 | 4500.0 |"])
        text = "\n".join(md)
        self.assertIn("token-span qwen (causal) + 검증기 10회 중 4회", text)
        self.assertIn("| token-span qwen (causal) + 검증기 (`PG_ML_TIMEOUT_SECONDS=60`) | 0.920 | 900.0 | 901.0 | 9500.0 |", text)
        self.assertIn("| token-span qwen (causal) + 검증기 | 10 | 700.0 | 701.0 | 702.0 | 703.0 | 703.0 | 1 | 4 | 5 |", text)
        self.assertIn("ADAPTER_FAILURE:ml-span 4", text)
        self.assertNotIn("0.00 | 0.00", md[6])  # a skipped configuration has no numbers
        rows = ml.table1_csv_rows(records, meta)
        self.assertEqual([r["config"] for r in rows], [c["key"] for c in ml.TABLE1 if not c.get("extra")] + ["qwen-traj+verifier@ml-timeout-60"])
        self.assertEqual(set(rows[0]), set(ml.TABLE1_CSV))
        skipped = rows[2]
        self.assertEqual((skipped["status"], skipped["p50_ms"], skipped["calls"]), ("skipped", None, None))
        self.assertEqual((rows[6]["errors"], rows[6]["ml_p90_ms"], rows[6]["models_p90_ms"]), ("ADAPTER_FAILURE:ml-span=4", 4000.0, 4500.0))


class MatrixImportTests(unittest.TestCase):
    def test_uses_the_matrix_definition(self) -> None:
        cm = ml.matrix_module()
        self.assertEqual(set(ml.WEIGHTS_SHA256), set(cm.MODELS))
        self.assertTrue(set(ml.TOKEN_BUNDLES) <= set(cm.MODELS))


if __name__ == "__main__":
    unittest.main()
