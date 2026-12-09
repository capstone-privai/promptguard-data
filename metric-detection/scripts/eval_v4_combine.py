"""Evaluation data v4 = CredData-trajectory test (v3) + Nosey Parker trajectory test (nosey-traj), by summed counts.

Reads the v3 tables (metric-detection/results/creddata-trajectory/summary{,-onprem}.csv, results under
runs/creddata-traj-eval) and the nosey-traj tables written by
  MATRIX_WORK=runs/noseyparker-traj-eval ... creddata_matrix.py report   (runs/noseyparker-traj-eval/out/)
and writes metric-detection/results/eval-v4/summary{,-onprem}.{csv,md} with the v3 rows and columns. Every metric of a
cell is computed again from the summed counts of its v3 row and its nosey-traj row:
  recall = (exact + over) / gold, precision = masked_gold_chars / masked_chars, F2 = 5PR / (4P + R),
  unfound = partial + missed, exact_recall = exact / gold, edit_precision = edits_tp / edits (edits_tp from the
  result folders), exact_f2 = F2 of those two. The other counts are sums. A cell without a nosey-traj row is blank.
It first checks that these formulas give the v3 csv values from the v3 counts (stops if not).
Extra baseline row: `gitleaks` = gitleaks 8.30.1 alone, built-in config (run_gitleaks.py + evaluate.py --system gitleaks;
v3 result runs/creddata-traj-eval/results-v3/gitleaks-stock-check-gold1893 = the saved
gitleaks-stock-check findings scored again against the current gold (1,893 spans), nosey-traj runs/noseyparker-traj-eval/results/
gitleaks-stock-check), placed after the prototype row.

  python3 metric-detection/scripts/eval_v4_combine.py
"""
from __future__ import annotations

import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
V3_OUT = ROOT / "metric-detection/results/creddata-trajectory"
V3_WORK = ROOT / "runs/creddata-traj-eval"
NP_WORK = ROOT / "runs/noseyparker-traj-eval"
NP_OUT = NP_WORK / "out"
OUT = ROOT / "metric-detection/results/eval-v4"
DATA = {"v3": (ROOT / "metric-detection/data_test/sessions_from_CredData-trajectory.jsonl", V3_WORK),
        "np": (NP_WORK / "data/data_test/sessions_from_noseyparker-trajectory.jsonl", NP_WORK)}
GITLEAKS = {"v3": V3_WORK / "results-v3/gitleaks-stock-check-gold1893", "np": NP_WORK / "results/gitleaks-stock-check"}

sys.path.insert(0, str(ROOT / "metric-detection/scripts"))
import creddata_matrix as cm  # noqa: E402  (tables, columns, commit labels; its env-driven paths are not used here)

SUMMED = ["exact", "over", "partial", "missed", "edits_fp", "masked_chars", "masked_gold_chars", "gold", "gold_values",
          "unfound", "unfound_values", "edits", "edits_tp", "items", "blocked", "failed_open", "adapter_failure_items",
          "seconds", "excluded_spans", "excluded_values", "excluded_chars", "excluded_masked_chars"]
FIELDS = [*cm.HEADER_FIELDS[:cm.HEADER_FIELDS.index("result")], "edits_tp", "result",
          "nosey_recall", "nosey_precision", "nosey_f2", "nosey_gold"]


def num(value):
    if value in (None, ""):
        return None
    number = float(value)
    return int(number) if number.is_integer() and "." not in str(value) else number


def metrics(row: dict) -> dict:
    gold, mc = row["gold"], row["masked_chars"]
    recall = (row["exact"] + row["over"]) / gold
    precision = row["masked_gold_chars"] / mc if mc else None
    exact_recall = row["exact"] / gold
    edit_precision = row["edits_tp"] / row["edits"] if row.get("edits_tp") is not None and row["edits"] else None
    return {"recall": recall, "precision": precision, "f2": cm.f2(precision, recall), "exact_recall": exact_recall,
            "edit_precision": edit_precision, "exact_f2": cm.f2(edit_precision, exact_recall)}


def edits_tp(work: Path, result: str) -> int | None:
    folder = work / result
    if (folder / "summary.json").is_file():
        return json.loads((folder / "summary.json").read_text())["totals"]["counts"].get("edits_tp")
    if (folder / "metrics.json").is_file():
        return json.loads((folder / "metrics.json").read_text())["counts"].get("edits_tp")
    return None


def read(path: Path, work: Path) -> dict:
    rows = {}
    if not path.is_file():
        return rows
    for raw in csv.DictReader(path.open(encoding="utf-8")):
        row = {k: (num(v) if k in SUMMED or k in ("recall", "precision", "f2", "exact_recall", "edit_precision",
                                                  "exact_f2") else v) for k, v in raw.items()}
        row["edits_tp"] = edits_tp(work, raw["result"])
        rows[(raw["commit"], raw["model"])] = row
    return rows


def gitleaks_row(part: str) -> dict:
    """The gitleaks-alone result of one part as a summary row (counts from metrics.json, values as the prototype's)."""
    sessions, work = DATA[part]
    run = sorted(p.parent for p in GITLEAKS[part].glob("*/metrics.json"))[-1]
    data = json.loads((run / "metrics.json").read_text())
    counts = data["counts"]
    cm.DATA, cm.STEM = sessions.parent, sessions.stem  # prototype_values reads the sessions file through these
    row = {"commit": "gitleaks", "date": "", "model": "base", "column": "ML 끔", "ml_adapter": "", "verifier": "",
           "candidate_policy": "", **{k: counts.get(k) for k in ("exact", "over", "partial", "missed", "edits_fp",
                                                                "masked_chars", "masked_gold_chars", "excluded_spans",
                                                                "excluded_chars", "excluded_masked_chars", "edits_tp")},
           "gold": counts["gold_total"], **cm.prototype_values(run / "per_span.jsonl"), "edits": counts["edits_total"],
           "items": data.get("items"), "excluded_values": None, "result": os.path.relpath(run, work)}
    row.update({k: data[k] for k in ("recall", "precision", "f2", "exact_recall", "edit_precision", "exact_f2")})
    return row


def check_v3(rows: dict):
    bad = []
    for key, row in rows.items():
        again = metrics(row)
        for name, value in again.items():
            if value is None or row.get(name) is None or abs(value - row[name]) > 1e-12:
                bad.append(f"{key} {name}: {value} != {row.get(name)}")
        if row["partial"] + row["missed"] != row["unfound"]:
            bad.append(f"{key} unfound")
    if bad:
        raise SystemExit("formulas do not reproduce v3:\n" + "\n".join(bad[:20]))


def combine(v3: dict, np_rows: dict) -> list[dict]:
    out = []
    for key, a in v3.items():
        b = np_rows.get(key)
        if b is None:  # no nosey-traj result: the cell stays blank in the v4 tables
            out.append({"commit": a["commit"], "date": a["date"], "model": a["model"], "column": a["column"],
                        "ml_adapter": a["ml_adapter"], "verifier": a["verifier"],
                        "candidate_policy": a["candidate_policy"], "result": f"v3:{a['result']} + nosey:-",
                        "missing": True})
            continue
        row = {k: a[k] for k in ("commit", "date", "model", "column", "ml_adapter", "verifier", "candidate_policy")}
        for name in SUMMED:
            x, y = a.get(name), b.get(name)
            row[name] = None if x is None or y is None else round(x + y, 1) if name == "seconds" else x + y
        row.update(metrics(row))
        row["result"] = f"v3:{a['result']} + nosey:{b['result']}"
        row.update(nosey_recall=b["recall"], nosey_precision=b["precision"], nosey_f2=b["f2"], nosey_gold=b["gold"])
        out.append(row)
    return out


def header(full: dict, left: dict, v3_md: Path, onprem: bool) -> list[str]:
    """The v3 page's text before the tables, with the v4 title, intro and summed gold/exclusion numbers."""
    lines = v3_md.read_text(encoding="utf-8").split("\n")
    lines = lines[:lines.index("## f2")]
    v3_gold, np_gold = full["gold"] - full["nosey_gold"], full["nosey_gold"]
    kind = "온프레미스 모델" if onprem else "로컬 모델"
    lines[0] = f"# 평가 데이터 v4: 시스템 커밋 × ML 모델 ({kind})"
    intro = [f"v4 = CredData-trajectory test(정답 span {v3_gold:,}개, v3 표와 같은 결과) + Nosey Parker trajectory test"
             f"(nosey-traj, 세션 144개, 정답 span {np_gold}개). 칸마다 두 세트의 개수(exact, over, partial, missed, "
             "가린 글자, 가린 정답 글자, edit 등)를 더한 뒤 아래 정의로 지표를 다시 계산했다(세트별 지표의 평균이 아니다). "
             "nosey-traj만의 recall, precision, F2는 summary" + ("-onprem" if onprem else "") + ".csv의 nosey_* 열에 있다. "
             "nosey-traj 칸이 없는 조합은 `-`로 두었다. 실행 조건은 RUN_NOTES.md.", ""]
    for i, line in enumerate(lines):
        if line.startswith("정답 span은 "):
            lines[i] = (f"정답 span은 {full['gold']}개이고 고유 값(정답 글자열의 종류)은 {full['gold_values']}개다(두 세트의 "
                        "합). 에이전트가 같은 파일을 여러 번 읽으면 같은 값이 span 여러 개가 된다. recall과 precision은 span 기준이다.")
        if line.startswith("채점에서 뺀 자리는 "):
            lines[i] = line.split("다(채점 채널 기준).")[0].split("자리는 ")[0] + (
                f"자리는 span {left['excluded_spans']}개, 고유 값 {left['excluded_values']}개, {left['excluded_chars']}글자다"
                "(채점 채널 기준, 모두 CredData-trajectory 쪽이다)." + line.split("다(채점 채널 기준).", 1)[1])
        if line.startswith("`ML 끔`은 ") and not onprem:
            lines[i] = line + " `gitleaks`행은 gitleaks 8.30.1 단독(기본 설정, ML 없음, Mod 없음)이다."
    return [lines[0], "", *intro, *lines[2:]]


def write(name: str, rows: list[dict], labels, columns, v3_md: Path, onprem: bool, full: dict, left: dict):
    with (OUT / f"{name}.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(r for r in rows if not r.get("missing"))
        writer.writerows({**r} for r in rows if r.get("missing"))
    shown = [r for r in rows if not r.get("missing")]
    for row in shown:
        row["unfound_spans_values"] = f"{row['unfound']} / {row['unfound_values']}"
    lines = header(full, left, v3_md, onprem)
    cm.table(lines, shown, labels, columns)
    missing = [f"{r['commit']}/{r['model']}" for r in rows if r.get("missing")]
    if missing:
        lines += ["v3에는 있지만 nosey-traj 결과가 없어 비운 칸: " + ", ".join(missing), ""]
    (OUT / f"{name}.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"{name}: {len(shown)} cells, {len(missing)} blank" + (f" ({', '.join(missing)})" if missing else ""))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    found = cm.commits()
    labels = [(c["sha"][:7], c["date"], c["subject"].split(" from ")[0].replace("Merge pull request ", ""))
              for c in found]
    for name, columns, onprem in (("summary", cm.local_columns(), False), ("summary-onprem", cm.onprem_columns(), True)):
        v3 = read(V3_OUT / f"{name}.csv", V3_WORK)
        check_v3(v3)
        np_rows = read(NP_OUT / f"{name}.csv", NP_WORK)
        head = [("prototype", "", "프로토타입: CredSweeper만, ML 꺼짐")]
        if not onprem:
            g3, gn = gitleaks_row("v3"), gitleaks_row("np")
            check_v3({("gitleaks", "base"): g3})
            items = list(v3.items())
            v3 = dict([items[0], (("gitleaks", "base"), g3), *items[1:]])
            np_rows[("gitleaks", "base")] = gn
            head.append(("gitleaks", "", "gitleaks 8.30.1 단독, 기본 설정"))
        rows = combine(v3, np_rows)
        rows_labels = (head if not onprem else []) + (
            [l for l in labels if l[0] in cm.ONPREM_COMMITS] if onprem else labels)
        if not onprem:  # the gold and exclusion numbers of the page text: the prototype cell (every gold span)
            full = next(r for r in rows if r["commit"] == "prototype" and not r.get("missing"))
            # the excluded slots as the v3 page counts them: the first matrix cell (the prototype has no excluded_values)
            left = next(r for r in rows if not r.get("missing") and r.get("excluded_values") is not None)
        write(name, rows, rows_labels, columns, V3_OUT / f"{name}.md", onprem, full, left)


if __name__ == "__main__":
    main()
