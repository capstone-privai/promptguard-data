"""Evaluation data v5 = v4 (CredData-trajectory test + Nosey Parker trajectory test) + InfraConfig-trajectory test, by summed counts.

Local table only (the on-premise table is not part of v5). Reads
  metric-detection/results/eval-v4/summary.csv                        v4 counts per cell (CredData + nosey, summed; unchanged)
  runs/infra-config-traj-eval/out/summary.csv                         infra-config test, written by
        `. runs/eval-v5/env.sh infra; python3 metric-detection/scripts/creddata_matrix.py report`
  runs/eval-v5/work-creddata/out/summary.csv, work-nosey/out/...      the 5013f28 cells (all of them, plus the v5 verifier) on the other two sets
and writes metric-detection/results/eval-v5/summary.{csv,md}. A v4 cell (up to 73282b9) = its v4 counts + its infra-config counts; a 5013f28 cell
(the new last row, no v4 counts) = its CredData + nosey-traj + infra-config counts. Every metric is computed again from the summed counts with the v4
formulas (recall = (exact + over) / gold, precision = masked_gold_chars / masked_chars, F2 = 5PR / (4P + R), ...).
Columns nosey_* and infra_* are the per-set values. A cell without an infra-config result (or, for a v5-model cell, without
one of its three results) stays `-`. The cells that were blank in v4 stay blank. Commit 5013f28 (after v4, added to v5 on 2026-11-30) has only cells with their own three sets (nosey_*, infra_* filled).

The real output is refused while a cell that should have a result has none, unless --partial is given.

  python3 metric-detection/scripts/eval_v5_combine.py [--partial] [--out DIR] [--infra-work DIR] [--creddata-work DIR] [--nosey-work DIR]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

os.environ["MATRIX_V5"] = "1"  # the matrix module then lists the "+verifier v5" columns

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "metric-detection/scripts"))
import creddata_matrix as cm  # noqa: E402
import eval_v4_combine as v4  # noqa: E402

V4_CSV = ROOT / "metric-detection/results/eval-v4/summary.csv"
V4_MD = ROOT / "metric-detection/results/eval-v4/summary.md"
DEFAULT_OUT = ROOT / "metric-detection/results/eval-v5"
WORKS = {"infra": ROOT / "runs/infra-config-traj-eval", "creddata": ROOT / "runs/eval-v5/work-creddata",
         "nosey": ROOT / "runs/eval-v5/work-nosey"}
V5_SUFFIX = "+" + cm.V5_VERIFIER
SUMMED = v4.SUMMED
FIELDS = [*v4.FIELDS, "infra_recall", "infra_precision", "infra_f2", "infra_gold"]


def read_v4() -> dict:
    rows = {}
    for raw in csv.DictReader(V4_CSV.open(encoding="utf-8")):
        row = {k: (v4.num(v) if k in SUMMED or k in ("recall", "precision", "f2", "exact_recall", "edit_precision",
                                                     "exact_f2", "nosey_recall", "nosey_precision", "nosey_f2",
                                                     "nosey_gold") else v) for k, v in raw.items()}
        rows[(raw["commit"], raw["model"])] = row
    return rows


def read_set(work: Path) -> dict:
    """The rows of one set's `report` csv (summed-count fields), edits_tp from the result folders."""
    return v4.read(work / "out/summary.csv", work)


def infra_gitleaks(work: Path) -> dict | None:
    folders = sorted((work / "results/gitleaks-stock-check").glob("*/metrics.json"))
    if not folders:
        return None
    sessions = work / "data/data_test/sessions_from_infra-config-trajectory.jsonl"
    cm.DATA, cm.STEM = sessions.parent, sessions.stem
    data = json.loads(folders[-1].read_text())
    counts = data["counts"]
    row = {"commit": "gitleaks", "date": "", "model": "base", "column": "ML 끔", "ml_adapter": "", "verifier": "",
            "candidate_policy": "", **{k: counts.get(k) for k in ("exact", "over", "partial", "missed", "edits_fp",
                                                                 "masked_chars", "masked_gold_chars", "excluded_spans",
                                                                 "excluded_chars", "excluded_masked_chars", "edits_tp")},
            "gold": counts["gold_total"], **cm.prototype_values(folders[-1].parent / "per_span.jsonl"),
            "edits": counts["edits_total"], "items": data.get("items"), "excluded_values": None,
            "result": os.path.relpath(folders[-1].parent, work), "blocked": 0, "failed_open": 0,
            "adapter_failure_items": 0, "seconds": None}
    return {**row, **v4.metrics(row)}


def add(parts: list[dict]) -> dict | None:
    """Metrics of the summed counts of several rows (None if one is missing)."""
    if any(p is None for p in parts):
        return None
    row = {}
    for name in SUMMED:
        values = [p.get(name) for p in parts]
        row[name] = None if any(v is None for v in values) else (
            round(sum(values), 1) if name == "seconds" else sum(values))
    row.update(v4.metrics(row))
    return row


def build(args) -> tuple[list[dict], list[str], list[str]]:
    old = read_v4()
    infra = read_set(args.infra_work)
    infra[("gitleaks", "base")] = infra_gitleaks(args.infra_work)
    creddata, nosey = read_set(args.creddata_work), read_set(args.nosey_work)
    rows, missing, blank = [], [], []
    for key, a in old.items():
        if cm.split_config(key[1])[0] in cm.V5_DROPPED:  # B+v10 mmBERT-base: not used from v5 on, no column
            continue
        if a["items"] in (None, ""):  # blank in v4: stays blank
            rows.append({**{k: a[k] for k in ("commit", "date", "model", "column", "ml_adapter", "verifier",
                                              "candidate_policy")}, "result": "v4 blank", "missing": True})
            blank.append("/".join(key))
            continue
        b = infra.get(key)
        total = add([a, b]) if b else None
        if total is None:
            missing.append("/".join(key))
            rows.append({**{k: a[k] for k in ("commit", "date", "model", "column", "ml_adapter", "verifier",
                                              "candidate_policy")}, "result": f"v4:{a['result']} + infra:-",
                         "missing": True})
            continue
        row = {k: a[k] for k in ("commit", "date", "model", "column", "ml_adapter", "verifier", "candidate_policy")}
        row.update(total)
        row.update(nosey_recall=a["nosey_recall"], nosey_precision=a["nosey_precision"], nosey_f2=a["nosey_f2"],
                   nosey_gold=a["nosey_gold"], infra_recall=b["recall"], infra_precision=b["precision"],
                   infra_f2=b["f2"], infra_gold=b["gold"], result=f"v4:{a['result']} + infra:{b['result']}")
        rows.append(row)
    column_title = dict(cm.local_columns())
    latest = next(c for c in cm.commits() if c["sha"].startswith(cm.V5_LATEST))
    for model in latest["models"]:  # the new last row: every cell has its own three sets, no v4 counts
        key = (cm.V5_LATEST, model)
        parts = [creddata.get(key), nosey.get(key), infra.get(key)]
        label = f"{cm.V5_LATEST}/{model}"
        sample = next((r for r in (infra.get(key), creddata.get(key), nosey.get(key)) if r), None)
        total = add(parts)
        if total is None:
            missing.append(label)
            have = [name for name, p in zip(("creddata", "nosey", "infra"), parts) if p]
            rows.append({"commit": cm.V5_LATEST, "date": latest["date"], "model": model, "column": column_title.get(model, model),
                         "ml_adapter": "", "verifier": "", "candidate_policy": "",
                         "result": "v5 cell, has: " + ",".join(have), "missing": True})
            continue
        row = {k: sample[k] for k in ("commit", "date", "ml_adapter", "verifier", "candidate_policy")}
        row.update(total, model=model, column=column_title.get(model, model),
                   nosey_recall=parts[1]["recall"], nosey_precision=parts[1]["precision"], nosey_f2=parts[1]["f2"],
                   nosey_gold=parts[1]["gold"], infra_recall=parts[2]["recall"], infra_precision=parts[2]["precision"],
                   infra_f2=parts[2]["f2"], infra_gold=parts[2]["gold"],
                   result="creddata:{} + nosey:{} + infra:{}".format(*(p["result"] for p in parts)))
        rows.append(row)
    return rows, missing, blank


def header(rows: list[dict]) -> list[str]:
    lines = V4_MD.read_text(encoding="utf-8").split("\n")
    lines = lines[:lines.index("## f2")]
    full = next(r for r in rows if r["commit"] == "prototype" and not r.get("missing"))
    infra_gold, other = full["infra_gold"], full["gold"] - full["infra_gold"]
    lines[0] = "# 평가 데이터 v5: 시스템 커밋 × ML 모델 (로컬 모델)"
    intro = [f"v5 = v4(CredData-trajectory test + nosey-traj test, 정답 span {other:,}개, v4 표와 같은 결과) + InfraConfig-trajectory "
             f"test(세션 1,064개, 채점 정답 span {infra_gold:,}개: handoff 정답 2,190개 중 tool_input 252개는 채점 대상이 아니다). "
             "칸마다 세 세트의 개수를 더한 뒤 아래 정의로 지표를 다시 계산했다(세트별 지표의 평균이 아니다). 세트별 값은 "
             "summary.csv의 nosey_*, infra_* 열에 있다. `+verifier v5` 열은 Trajectory-train-combined v1로 학습한 검증기 "
             "(`verifier-traj-combined-mmbert-small`)를 붙인 것이고, 5013f28에만 있다. `token-span mmbert-base v5` 열은 같은 데이터로 "
             "학습한 span 모델(`span-traj-combined-mmbert-base`, epoch 4)을 커밋의 ml-span에 붙인 것이고, 역시 5013f28에만 있다. "
             "`B+v10 mmBERT-base seed112` 열은 더 쓰지 않기로 해(2026-11-30) v5 표에서 뺐다. 5013f28 행은 v4에 없던 커밋이라 칸마다 세 세트를 모두 새로 쟀다(ML 끔 칸은 v3/v4에서 같은 세션·정답으로 잰 결과를 다시 썼다). 온프레미스 모델 표는 v5에 "
             "없다. infra-config 결과가 없는 조합은 `-`로 두었다. 실행 조건과 비어 있는 칸의 이유는 같은 폴더의 RUN_NOTES.md(v4는 eval-v4/RUN_NOTES.md).", ""]
    for i, line in enumerate(lines):
        if line.startswith("정답 span은 "):
            lines[i] = (f"정답 span은 {full['gold']}개이고 고유 값(정답 글자열의 종류)은 {full['gold_values']}개다(세 세트의 합, "
                        "같은 값이 두 세트에 있으면 두 번 센다). 에이전트가 같은 파일을 여러 번 읽으면 같은 값이 span 여러 개가 "
                        "된다. recall과 precision은 span 기준이다.")
        if line.startswith("채점에서 뺀 자리는 "):
            lines[i] = line.replace("모두 CredData-trajectory 쪽이다", "모두 CredData-trajectory 쪽이다, v5에서도 같다")
    return [lines[0], "", *intro, *lines[2:]]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--partial", action="store_true", help="write although cells have no result (they stay `-`)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--infra-work", type=Path, default=WORKS["infra"])
    parser.add_argument("--creddata-work", type=Path, default=WORKS["creddata"])
    parser.add_argument("--nosey-work", type=Path, default=WORKS["nosey"])
    args = parser.parse_args()
    v4.check_v3({k: r for k, r in read_v4().items() if r["items"] not in (None, "")})  # the v4 counts reproduce their metrics
    rows, missing, blank = build(args)
    if missing and not args.partial:
        raise SystemExit(f"{len(missing)} cells have no result, nothing written (use --partial): " + ", ".join(missing[:12])
                         + (" ..." if len(missing) > 12 else ""))
    args.out.mkdir(parents=True, exist_ok=True)
    shown = [r for r in rows if not r.get("missing")]
    with (args.out / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(shown)
        writer.writerows(r for r in rows if r.get("missing"))
    for row in shown:
        row["unfound_spans_values"] = f"{row['unfound']} / {row['unfound_values']}"
    found = cm.commits()
    in_v4 = {r["commit"] for r in rows}
    labels = [("prototype", "", "프로토타입: CredSweeper만, ML 꺼짐"), ("gitleaks", "", "gitleaks 8.30.1 단독, 기본 설정")] + [
        (c["sha"][:7], c["date"], c["subject"].split(" from ")[0].replace("Merge pull request ", ""))
        for c in found if c["sha"][:7] in in_v4]
    lines = header(shown) if any(r["commit"] == "prototype" for r in shown) else ["# 평가 데이터 v5 (부분 결과)", ""]
    cm.table(lines, shown, labels, cm.local_columns())
    notes = [f"v4에서 비어 있어 v5에서도 비운 칸: {', '.join(blank)}" if blank else "",
             f"결과가 없어 비운 칸({len(missing)}개): {', '.join(missing)}" if missing else ""]
    lines += [n for n in notes if n] + [""]
    (args.out / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"summary: {len(shown)} cells, {len(missing)} missing, {len(blank)} blank in v4 -> {args.out}")


if __name__ == "__main__":
    main()
