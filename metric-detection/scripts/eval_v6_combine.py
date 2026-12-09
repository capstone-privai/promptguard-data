"""Evaluation table "eval-v6 labels": the eval-v5 cells scored again against the policy-A gold, by summed counts.

On 2026-12-06 the three detection test sets were labelled again by policy A (runs/eval-labels-policyA/CHANGES.md:
scored gold CredData-trajectory 1,893 -> 1,963 -> 1,956 after the refinement, InfraConfig-trajectory 1,938 -> 1,955, Nosey Parker-trajectory 160 -> 162;
sessions unchanged). Every cell with saved detections was scored again on each set (runs/eval-v6/rescore_one.py =
`creddata_matrix.py rescore --from-detections`, no detector run), so every cell, v4 commits included, now has its own
counts on all three sets. Reads, per set, the `report` csv of its v6 work folder
  runs/eval-v6/work-{infra,creddata,nosey}/out/summary.csv
        (`MATRIX_V5=1 MATRIX_WORK=runs/eval-v6/work-<set> ... creddata_matrix.py report`)
and the gitleaks baseline (results/gitleaks-stock-check/*/metrics.json of each work folder), and writes
metric-detection/results/eval-v6-labels/summary.{csv,md} plus per-set/<set>.{csv,md}.

A cell = the sum of its three sets' counts; every metric is computed again from the sums with the v4/v5 formulas
(recall = (exact + over) / gold, precision = masked_gold_chars / masked_chars, F2 = 5PR / (4P + R), exact_recall,
edit_precision, exact_f2). Rows and columns as eval-v5 (local models, MATRIX_V5=1: B+v10 mmBERT-base out). A planned
local cell with no saved detections on any set (never run, as in v4/v5) is not a row; one with results on only some
sets stays blank and is listed. Columns creddata_*, nosey_*, infra_* are the per-set values.

Weak values (added 2026-12-06): runs/eval-v6/weak_spans.py scored each cell's saved detections again span by span
(the scorer's own evaluate_sessions and _per_span, counts checked equal to summary.json) and classed every scored gold
span by weak_kind() of build_train_combined.py; it wrote <work>/weak/<commit>/<config>.json. Columns weak_gold,
weak_found, weak_recall (= found / gold, found = exact + over as recall), strong_gold, strong_found, strong_recall
(not weak), summed over the three sets, and creddata_weak_recall; per-set/weak_by_class.csv has every set, cell and class.

  python3 metric-detection/scripts/eval_v6_combine.py [--out DIR] [--v6 runs/eval-v6]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import sys
from collections import Counter
from pathlib import Path

os.environ["MATRIX_V5"] = "1"  # the eval-v5 matrix: +verifier v5 and mmbert-base v5 columns, B+v10 out
# the v6 models at 5013f28 (2026-12-09): token-span mmbert-base v6 and +verifier v6 columns (creddata_matrix.py MATRIX_V6)
os.environ.setdefault("MATRIX_V6", "1")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "metric-detection/scripts"))
import creddata_matrix as cm  # noqa: E402
import eval_v4_combine as v4  # noqa: E402

SETS = ("creddata", "nosey", "infra")
SESSIONS = {"creddata": ROOT / "metric-detection/data_test/sessions_from_CredData-trajectory.jsonl",
            "nosey": ROOT / "runs/noseyparker-traj-eval/data/data_test/sessions_from_noseyparker-trajectory.jsonl",
            "infra": ROOT / "runs/infra-config-traj-eval/data/data_test/sessions_from_infra-config-trajectory.jsonl"}
TITLES = {"creddata": "CredData-trajectory", "nosey": "Nosey Parker-trajectory", "infra": "InfraConfig-trajectory"}
GOLD = {"creddata": 1956, "nosey": 162, "infra": 1955}  # scored gold spans after policy A (refined 2026-12-06: creddata 1963 -> 1956)
DEFAULT_OUT = ROOT / "metric-detection/results/eval-v6-labels"
SUMMED = v4.SUMMED
NAMES = ("commit", "date", "model", "column", "ml_adapter", "verifier", "candidate_policy")
WEAK_CLASSES = ("short_digits", "dictionary_word", "six_or_fewer", "lowercase_word", "low_entropy")
WEAK_FIELDS = ["weak_gold", "weak_found", "weak_recall", "creddata_weak_recall", "strong_gold", "strong_found",
               "strong_recall"]
FIELDS = [*cm.HEADER_FIELDS[:cm.HEADER_FIELDS.index("result")], "edits_tp", *WEAK_FIELDS, "result",
          *(f"{s}_{m}" for s in SETS for m in ("recall", "precision", "f2", "gold"))]


def gitleaks(name: str, work: Path) -> dict | None:
    runs = sorted((work / "results/gitleaks-stock-check").glob("*/metrics.json"))
    if not runs:
        return None
    data = json.loads(runs[-1].read_text())
    counts = data["counts"]
    cm.DATA, cm.STEM = SESSIONS[name].parent, SESSIONS[name].stem  # prototype_values reads the sessions file
    row = {"commit": "gitleaks", "date": "", "model": "base", "column": "ML 끔", "ml_adapter": "", "verifier": "",
           "candidate_policy": "", **{k: counts.get(k) for k in ("exact", "over", "partial", "missed", "edits_fp",
                                                                "masked_chars", "masked_gold_chars", "excluded_spans",
                                                                "excluded_chars", "excluded_masked_chars", "edits_tp")},
           "gold": counts["gold_total"], **cm.prototype_values(runs[-1].parent / "per_span.jsonl"),
           "edits": counts["edits_total"], "items": data.get("items"), "excluded_values": None, "blocked": 0,
           "failed_open": 0, "adapter_failure_items": 0, "seconds": None,
           "result": os.path.relpath(runs[-1].parent, work)}
    return {**row, **v4.metrics(row)}


def add(parts: list[dict]) -> dict:
    row = {}
    for name in SUMMED:
        values = [p.get(name) for p in parts]
        row[name] = None if any(v is None for v in values) else (
            round(sum(values), 1) if name == "seconds" else sum(values))
    row.update(v4.metrics(row))
    return row


def weak(v6: Path, name: str, key: tuple[str, str]) -> dict | None:
    path = v6 / f"work-{name}/weak/{key[0]}/{key[1]}.json"
    return json.loads(path.read_text())["by_class"] if path.is_file() else None


def weak_columns(parts: dict[str, dict], exact_over: int) -> dict:
    """weak_* and strong_* of a cell from its per-set class counts; checks weak + strong found = exact + over."""
    total = {"weak": [0, 0], "strong": [0, 0]}
    for by_class in parts.values():
        for kind, c in by_class.items():
            side = "strong" if kind == "not_weak" else "weak"
            total[side][0] += c["gold"]
            total[side][1] += c["found"]
    if total["weak"][1] + total["strong"][1] != exact_over:
        raise SystemExit(f"weak + strong found {total['weak'][1] + total['strong'][1]} != exact + over {exact_over}")
    cred = parts["creddata"]
    cw = [sum(c[f] for k, c in cred.items() if k != "not_weak") for f in ("gold", "found")]
    return {"weak_gold": total["weak"][0], "weak_found": total["weak"][1],
            "weak_recall": total["weak"][1] / total["weak"][0] if total["weak"][0] else None,
            "creddata_weak_recall": cw[1] / cw[0] if cw[0] else None,
            "strong_gold": total["strong"][0], "strong_found": total["strong"][1],
            "strong_recall": total["strong"][1] / total["strong"][0] if total["strong"][0] else None}


def build(v6: Path) -> tuple[list[dict], list[str], list[str], dict]:
    per = {}
    for name in SETS:
        work = v6 / f"work-{name}"
        per[name] = v4.read(work / "out/summary.csv", work)
        per[name][("gitleaks", "base")] = gitleaks(name, work)
    bad = [f"{name} {'/'.join(key)} gold {row['gold']}" for name in SETS for key, row in per[name].items()
           if row and row["gold"] != GOLD[name]]
    if bad:
        raise SystemExit("gold counts differ from policy A: " + "; ".join(bad[:10]))
    column_title = dict(cm.local_columns())
    keys = [("prototype", "base"), ("gitleaks", "base")] + [
        (c["sha"][:7], model) for c in cm.commits() for model in c["models"] if model in column_title]
    found = cm.commits()
    dates = {c["sha"][:7]: c["date"] for c in found}
    rows, missing, never = [], [], []
    for key in keys:
        parts = [per[name].get(key) for name in SETS]
        have = [name for name, p in zip(SETS, parts) if p]
        if not have:
            never.append("/".join(key))  # never run on any set (as in v4/v5): no row
            continue
        sample = next(p for p in parts if p)
        if len(have) < len(SETS):
            missing.append(f"{'/'.join(key)} (있음: {', '.join(have)})")
            rows.append({**{k: sample.get(k) for k in NAMES}, "date": dates.get(key[0], ""),
                         "column": column_title.get(key[1], key[1]), "result": "has: " + ",".join(have),
                         "missing": True})
            continue
        row = {k: sample.get(k) for k in NAMES}
        row.update(add(parts), date=dates.get(key[0], ""), column=column_title.get(key[1], key[1]),
                   result=" + ".join(f"{name}:{p['result']}" for name, p in zip(SETS, parts)))
        weak_parts = {name: weak(v6, name, key) for name in SETS}
        if any(w is None for w in weak_parts.values()):
            raise SystemExit(f"{'/'.join(key)}: no weak breakdown on {[n for n, w in weak_parts.items() if w is None]}"
                             " (run runs/eval-v6/weak_all.sh)")
        if sum(p["gold"] for p in parts) != sum(c["gold"] for w in weak_parts.values() for c in w.values()):
            raise SystemExit(f"{'/'.join(key)}: weak breakdown gold differs from the table's gold")
        row.update(weak_columns(weak_parts, row["exact"] + row["over"]), weak_by_class=weak_parts)
        for name, p in zip(SETS, parts):
            row.update({f"{name}_recall": p["recall"], f"{name}_precision": p["precision"], f"{name}_f2": p["f2"],
                        f"{name}_gold": p["gold"]})
        rows.append(row)
    return rows, missing, never, per


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--v6", type=Path, default=ROOT / "runs/eval-v6")
    args = parser.parse_args()
    rows, missing, never, per = build(args.v6)
    args.out.mkdir(parents=True, exist_ok=True)
    shown = [r for r in rows if not r.get("missing")]
    with (args.out / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(shown)
        writer.writerows(r for r in rows if r.get("missing"))
    (args.out / "per-set").mkdir(exist_ok=True)
    with (args.out / "per-set" / "weak_by_class.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["set", "commit", "model", "column", "class", "gold", "found", "recall"])
        for row in shown:
            for name in SETS:
                for kind in (*WEAK_CLASSES, "not_weak"):
                    c = row["weak_by_class"][name].get(kind, {"gold": 0, "found": 0})
                    writer.writerow([name, row["commit"], row["model"], row["column"], kind, c["gold"], c["found"],
                                     c["found"] / c["gold"] if c["gold"] else ""])
    for name in SETS:  # each set's own report table, as written by creddata_matrix.py report
        for part in ("summary.csv", "summary.md", "summary-onprem.csv", "summary-onprem.md"):
            source = args.v6 / f"work-{name}/out/{part}"
            if source.is_file() and (part.startswith("summary.") or name != "infra"):  # infra has no on-premise cells
                shutil.copyfile(source, args.out / "per-set" / part.replace("summary", name))
        g = per[name][("gitleaks", "base")]
        if g:
            with (args.out / "per-set" / f"{name}-gitleaks.csv").open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=[*cm.HEADER_FIELDS, "edits_tp"], extrasaction="ignore")
                writer.writeheader()
                writer.writerow(g)
    for row in shown:
        row["unfound_spans_values"] = f"{row['unfound']} / {row['unfound_values']}"
    full = next(r for r in shown if r["commit"] == "prototype")
    in_table = {r["commit"] for r in rows}
    labels = [("prototype", "", "프로토타입: CredSweeper만, ML 꺼짐"), ("gitleaks", "", "gitleaks 8.30.1 단독, 기본 설정")] + [
        (c["sha"][:7], c["date"], c["subject"].split(" from ")[0].replace("Merge pull request ", ""))
        for c in cm.commits() if c["sha"][:7] in in_table]
    gold = " + ".join(f"{TITLES[s]} {full[f'{s}_gold']:,}" for s in SETS)
    lines = ["# 평가 데이터 eval-v6 labels: 시스템 커밋 × ML 모델 (로컬 모델, 정책 A 정답)", "",
             f"eval-v5와 같은 칸을 정책 A로 다시 라벨링한 정답(2026-12-06)으로 다시 채점했다. 채점 정답 span은 {gold} = "
             f"{full['gold']:,}개이고 고유 값은 {full['gold_values']:,}개다(세 세트의 합). 세션 파일은 바뀌지 않았고, "
             "저장된 detector 출력을 다시 채점했다(detector는 다시 돌리지 않았다). 모든 칸이 세 세트 각각의 결과를 가진다. "
             "칸마다 세 세트의 개수를 더한 뒤 지표를 다시 계산했다(세트별 지표의 평균이 아니다). 세트별 값은 summary.csv의 "
             "creddata_*, nosey_*, infra_* 열과 per-set/에 있다. 실행 조건과 비어 있는 칸은 RUN_NOTES.md.", "",
             "- **recall** = (exact + over) / 정답 span. **precision** = 가린 정답 글자 / 가린 글자. **F2** = 5PR / (4P + R).",
             "- `ML 끔`은 ML 어댑터를 끈 커밋 그대로다. `+verifier`는 `verifier-creddata-mmbert-small`, `+verifier v5`는 "
             "`verifier-traj-combined-mmbert-small`이다. 각 커밋은 그 커밋의 Native Mod로 채점했다.",
             "- `-`는 그 조합이 행렬에 없거나 결과가 없다는 뜻이다.", ""]
    cm.table(lines, shown, labels, cm.local_columns())
    weak_gold = {name: Counter() for name in SETS}
    for name in SETS:
        for kind, c in full["weak_by_class"][name].items():
            weak_gold[name][kind] += c["gold"]
    lines += ["## 약한 값 (weak value)", "",
              "정답 값의 모양으로 나눈다(`build_train_combined.py`의 `weak_kind()`): short_digits(숫자 1~8자리), "
              "dictionary_word(공개 단어 목록의 단어로만 된 값, 끝에 숫자 4자리와 기호 하나까지), six_or_fewer(6자 이하), "
              "lowercase_word(소문자 7~12자, entropy < 3.2), low_entropy(entropy < 2.5). 나머지는 약하지 않은 값(strong)이다. "
              "찾음 = exact + over(recall과 같은 규칙). 세트·칸·class별 값은 per-set/weak_by_class.csv.", "",
              "| 세트 | " + " | ".join(WEAK_CLASSES) + " | 약한 값 합 | 약하지 않은 값 |", "|---|" + "---:|" * 7]
    for name in SETS:
        g = weak_gold[name]
        lines.append(f"| {TITLES[name]} | " + " | ".join(str(g[k]) for k in WEAK_CLASSES)
                     + f" | {sum(g[k] for k in WEAK_CLASSES)} | {g['not_weak']} |")
    lines.append("")
    for metric, title in (("weak_recall", "weak_recall (세 세트 합)"), ("creddata_weak_recall", "creddata_weak_recall"),
                          ("strong_recall", "strong_recall (세 세트 합, 약하지 않은 정답)")):
        lines += [f"## {title}", "", "| 시스템 | 날짜 | " + " | ".join(n for _, n in cm.local_columns()) + " |",
                  "|---|---|" + "---:|" * len(cm.local_columns())]
        for key, date, label in labels:
            cells = {r["model"]: r.get(metric) for r in shown if r["commit"] == key}
            lines.append(f"| {key} {label} | {date} | " + " | ".join(
                "-" if cells.get(m) is None else f"{cells[m]:.3f}" for m, _ in cm.local_columns()) + " |")
        lines.append("")
    if missing:
        lines += [f"일부 세트에만 결과가 있어 비운 칸({len(missing)}개): " + ", ".join(missing), ""]
    (args.out / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"summary: {len(shown)} cells, {len(missing)} blank (some sets only), {len(never)} never run -> {args.out}")
    if missing:
        print("blank:", ", ".join(missing))


if __name__ == "__main__":
    main()
