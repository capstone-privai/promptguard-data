"""Does the Native Mod's re-mask work? Paired replay of saved detections through a checkout's own Mod.

For every item the Mod driver returns the detector-pass text (stage1, before remask) and the hook's final text. Both
are scored on the same sessions, so "remask off" and "remask on" are paired per span and per session.

  python metric-detection/scripts/remask_eval.py --commit 668c2c1 --model base [--out runs/remask-eval]

Metrics (scored channels only):
- effect:      recall / precision / F2 before and after remask; gold spans remask rescued
- closure:     of the gold spans the detector left exposed whose value the Mod already knew (masked earlier in the
               session or elsewhere in the same text), the share remask masked fully. Spec: 1.0
- residual:    known raw values still present in a text the Mod sent (spec: 0), and why remask could not help the
               remaining misses (value detected only later, or never)
- cost:        characters remask added, split into gold / excluded / other, whole-value vs [.._PART]
- consistency: a gold value keeps one placeholder within a session
- probes:      after each session, texts made from its known gold values go through the Mod with an empty detector
               result: the whole value, runs at and one under the part minimum max(8, ceil(len/2)), and a random
               string of the same length and alphabet (must stay unchanged)
Tests: session-level Wilcoxon signed-rank and sign test, span-level exact McNemar, session bootstrap CIs,
Clopper-Pearson CIs for rates.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "metric-detection"))
from evaluation.adapters.node_mod import PLACEHOLDER, NodeMod, map_edits  # noqa: E402
from evaluation.adapters.promptguard_adapter import CHANNEL_MAP, SavedDetections  # noqa: E402
from evaluation.dataset.io import load_sessions  # noqa: E402
from evaluation.scorer.edits import Edit  # noqa: E402
from evaluation.scorer.span_scoring import SpanStatus, score_item  # noqa: E402

WORK = ROOT / "runs/creddata-traj-eval"
STEM = "sessions_from_CredData-trajectory"
FULL = {SpanStatus.EXACT, SpanStatus.OVER}
EMPTY = {"ok": True, "findings": [], "candidates": [], "errors": [], "finding_count": 0, "candidate_count": 0,
         "latency_ms": 0, "detector": "ensemble"}
WORD = "(?:[a-z]+|[A-Z]+|[A-Z][a-z]+)"
WORDS_ONLY = re.compile(f"^[-_. ]*{WORD}(?:[-_. ]+{WORD})*[-_. ]*$")  # the Mod's exemption for parts


def overlap(start, end, spans):
    return sum(max(0, min(end, s.end) - max(start, s.start)) for s in spans)


def union(edits):
    merged = []
    for start, end in sorted((e.start, e.end) for e in edits):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged


def minus(start, end, merged):
    """The parts of [start, end) outside the merged ranges."""
    out, cursor = [], start
    for left, right in merged:
        if right <= cursor or left >= end:
            continue
        if left > cursor:
            out.append((cursor, left))
        cursor = max(cursor, right)
    if cursor < end:
        out.append((cursor, end))
    return out


def cp(k, n, level=0.95):
    if n == 0:
        return (None, None)
    a = (1 - level) / 2
    low = 0.0 if k == 0 else stats.beta.ppf(a, k, n - k + 1)
    high = 1.0 if k == n else stats.beta.ppf(1 - a, k + 1, n - k)
    return (float(low), float(high))


def f2(p, r):
    return 0.0 if p + r == 0 else 5 * p * r / (4 * p + r)


def probes(session_mod, values, rng, tally):
    for value in values:
        size = len(value)
        need = max(8, math.ceil(size / 2))
        cases = [("whole", value)]
        if size >= 8:
            if need < size:
                cases += [("part_prefix_min", value[:need]), ("part_suffix_min", value[-need:])]
                mid = (size - need) // 2
                if 0 < mid:
                    cases.append(("part_middle_min", value[mid:mid + need]))
            if need - 1 >= 4:
                cases.append(("under_min_prefix", value[:need - 1]))
        alphabet = sorted(set(value)) if len(set(value)) > 3 else list("abcdefghijklmnopqrstuvwxyz0123456789")
        for kind, piece in cases:
            text = f"$ cat out.txt\nresult: {piece} \ndone\n"
            out = session_mod.request({"op": "item", "text": text, "result": EMPTY})
            masked = piece not in out["text"] if out["status"] == "ok" else None
            key = kind
            if kind.startswith("part_"):
                key = "part_min_words_only" if WORDS_ONLY.match(piece) else "part_min"
            tally[key]["n"] += 1
            tally[key]["masked"] += bool(masked)
        noise = "".join(rng.choice(alphabet) for _ in range(size))
        if noise != value:
            text = f"$ cat out.txt\nresult: {noise} \ndone\n"
            out = session_mod.request({"op": "item", "text": text, "result": EMPTY})
            tally["negative"]["n"] += 1
            tally["negative"]["masked"] += out["text"] != text


def replay(commit, model, limit=None):
    sessions = load_sessions(ROOT / f"metric-detection/data_test/{STEM}.jsonl",
                             ROOT / "metric-detection/data_answer/gold_from_CredData-trajectory.jsonl")
    saved = SavedDetections(WORK / "detections" / commit / model)
    mod = NodeMod(WORK / "systems" / commit / "base/src/native-mod/hooks/register.mjs")
    rng = random.Random(20261120)
    rows, spans = [], []
    total = Counter()
    added = defaultdict(Counter)
    tally = defaultdict(Counter)
    probed = set()
    placeholders_ok = placeholders_n = 0
    for session in sessions[:limit]:
        mod.request({"op": "session"})
        known, first_known = set(), {}
        row = Counter()
        exposed = []  # (order, value, rescued, known at the time)
        names = defaultdict(set)
        seen = Counter()
        for order, item in enumerate(session.items):
            if item.channel not in CHANNEL_MAP:
                continue
            text = item.text
            result = saved.get(session.session_id, item.item_id)["result"]
            answer = mod.request({"op": "item", "text": text, "result": result})
            status, out = answer["status"], answer["text"]
            if status == "blocked":
                out = out if text else ""
                before = after = [Edit(0, len(text), out)] if text else []
                stage1 = out
                row["blocked"] += 1
            elif status == "failed_open" or out == text:
                before = after = []
                stage1 = out
            else:
                stage1 = answer.get("stage1") or out
                before = map_edits(text, result, stage1, None, None)
                after = map_edits(text, result, out, answer.get("stage1"), answer.get("vault"))
                for edit in before:
                    value = text[edit.start:edit.end]
                    known.add(value)
                    first_known.setdefault(value, order)
            gold, excluded = session.gold_for(item.item_id), session.excluded_for(item.item_id)
            s1 = score_item(session.session_id, item.item_id, item.channel, text, stage1, before, gold, excluded)
            s2 = score_item(session.session_id, item.item_id, item.channel, text, out, after, gold, excluded)
            row["gold"] += len(gold)
            row["m1"] += s1.masked_chars
            row["g1"] += s1.masked_gold_chars
            row["m2"] += s2.masked_chars
            row["g2"] += s2.masked_gold_chars
            for r1, r2 in zip(s1.gold_results, s2.gold_results):
                value = text[r1.start:r1.end]
                full1, full2 = r1.status in FULL, r2.status in FULL
                row["full1"] += full1
                row["full2"] += full2
                row["lost"] += full1 and not full2
                seen[value] += 1
                if not full1:
                    exposed.append((order, value, full2, value in known))
                spans.append((session.session_id, value, full1, full2))
            for span in gold:  # one placeholder per value
                for edit in after:
                    if edit.start == span.start and edit.end == span.end:
                        names[text[span.start:span.end]].add(edit.replacement)
            if status == "ok":
                bare = PLACEHOLDER.sub("\x00", out)  # a placeholder's own letters ([PASSWORD_1]) are not a leak
                row["residual_known"] += sum(bare.count(value) for value in known if value in bare)
                base = union(before)
                old = {(e.start, e.end) for e in before}
                for edit in after:
                    if (edit.start, edit.end) in old:
                        continue
                    kind = "part" if "_PART]" in edit.replacement else "whole"
                    for left, right in minus(edit.start, edit.end, base):
                        chars = right - left
                        gold_chars = overlap(left, right, gold)
                        out_chars = overlap(left, right, excluded)
                        added[kind]["chars"] += chars
                        added[kind]["gold_chars"] += gold_chars
                        added[kind]["excluded_chars"] += out_chars
                        added[kind]["other_chars"] += chars - gold_chars - out_chars
                    added[kind]["edits"] += 1
                    hit = overlap(edit.start, edit.end, gold) > 0
                    added[kind]["edits_on_gold" if hit else
                                "edits_on_excluded" if overlap(edit.start, edit.end, excluded) else "edits_other"] += 1
        for order, value, rescued, was_known in exposed:
            if was_known:
                why = "known"
            elif value in first_known:
                why = "detected_later"
            else:
                why = "never_detected"
            total[f"exposed_{why}"] += 1
            total[f"rescued_{why}"] += rescued
        for value, used in names.items():
            if seen[value] >= 2:
                placeholders_n += 1
                placeholders_ok += len(used) == 1
        fresh = [v for v in sorted(seen) if v in known and v not in probed and "\n" not in v]
        probed.update(fresh)
        probes(mod, fresh, rng, tally)
        row["session"] = session.session_id
        rows.append(row)
    mod.close()
    return rows, spans, total, added, tally, (placeholders_ok, placeholders_n)


def analyse(rows, spans, total, added, tally, names, boot=10000):
    cols = {k: np.array([r[k] for r in rows], dtype=float) for k in ("gold", "full1", "full2", "m1", "g1", "m2", "g2")}

    def metrics(w):
        gold = w @ cols["gold"]
        r1, r2 = (w @ cols["full1"]) / gold, (w @ cols["full2"]) / gold
        p1, p2 = (w @ cols["g1"]) / (w @ cols["m1"]), (w @ cols["g2"]) / (w @ cols["m2"])
        f1 = 5 * p1 * r1 / (4 * p1 + r1)
        f2_ = 5 * p2 * r2 / (4 * p2 + r2)
        return np.array([r1, r2, r2 - r1, p1, p2, p2 - p1, f1, f2_, f2_ - f1])

    point = metrics(np.ones(len(rows)))
    rng = np.random.default_rng(20261120)
    weights = rng.multinomial(len(rows), np.full(len(rows), 1 / len(rows)), size=boot).astype(float)
    sample = np.array([metrics(w) for w in weights])
    low, high = np.percentile(sample, [2.5, 97.5], axis=0)
    names_ = ["recall_before", "recall_after", "recall_delta", "precision_before", "precision_after",
              "precision_delta", "f2_before", "f2_after", "f2_delta"]
    effect = {n: {"value": float(v), "ci95": [float(a), float(b)]} for n, v, a, b in zip(names_, point, low, high)}

    has = cols["gold"] > 0
    d_recall = (cols["full2"] - cols["full1"])[has] / cols["gold"][has]
    masked = (cols["m1"] > 0) & (cols["m2"] > 0)
    d_precision = (cols["g2"] / np.where(cols["m2"] > 0, cols["m2"], 1) - cols["g1"] / np.where(cols["m1"] > 0, cols["m1"], 1))[masked]

    def wilcoxon(d, alternative):
        if not np.any(d != 0):
            return None
        res = stats.wilcoxon(d, alternative=alternative, zero_method="wilcox")
        return {"n_nonzero": int(np.sum(d != 0)), "statistic": float(res.statistic), "p": float(res.pvalue),
                "alternative": alternative}

    def sign(d, alternative):
        up, down = int(np.sum(d > 0)), int(np.sum(d < 0))
        if up + down == 0:
            return None
        return {"up": up, "down": down, "p": float(stats.binomtest(up, up + down, 0.5, alternative=alternative).pvalue),
                "alternative": alternative}

    rescued = sum(1 for _, _, a, b in spans if not a and b)
    lost = sum(1 for _, _, a, b in spans if a and not b)
    values = defaultdict(lambda: [True, True])  # (session, value): every occurrence masked before / after
    for session, value, a, b in spans:
        values[(session, value)][0] &= a
        values[(session, value)][1] &= b
    v_rescued = sum(1 for a, b in values.values() if not a and b)
    v_lost = sum(1 for a, b in values.values() if a and not b)
    mcnemar = lambda b, c: None if b + c == 0 else float(stats.binomtest(b, b + c, 0.5).pvalue)
    tests = {
        "recall_sessions_wilcoxon": wilcoxon(d_recall, "greater"),
        "recall_sessions_sign": sign(d_recall, "greater"),
        "recall_spans_mcnemar": {"rescued": rescued, "lost": lost, "p": mcnemar(rescued, lost)},
        "recall_session_values_mcnemar": {"n": len(values), "leaked_before": sum(1 for a, _ in values.values() if not a),
                                          "leaked_after": sum(1 for _, b in values.values() if not b),
                                          "rescued": v_rescued, "lost": v_lost, "p": mcnemar(v_rescued, v_lost)},
        "precision_sessions_wilcoxon": wilcoxon(d_precision, "two-sided"),
        "precision_sessions_sign": sign(d_precision, "two-sided"),
    }
    k, n = total["rescued_known"], total["exposed_known"]
    closure = {"exposed_known": n, "rescued": k, "rate": k / n if n else None, "ci95": cp(k, n),
               "p_rate_le_0.95": None if not n else float(stats.binomtest(k, n, 0.95, alternative="greater").pvalue)}
    remaining = {why: {"exposed": total[f"exposed_{why}"], "rescued": total[f"rescued_{why}"]}
                 for why in ("known", "detected_later", "never_detected")}
    cost = {}
    for kind, c in added.items():
        cost[kind] = dict(c)
        cost[kind]["gold_char_share"] = c["gold_chars"] / c["chars"] if c["chars"] else None
    probe = {key: {"n": c["n"], "masked": c["masked"], "rate": c["masked"] / c["n"] if c["n"] else None,
                   "ci95": cp(c["masked"], c["n"])} for key, c in sorted(tally.items())}
    return {
        "sessions": len(rows), "gold_spans": int(cols["gold"].sum()), "blocked_items": int(sum(r["blocked"] for r in rows)),
        "effect": effect, "tests": tests, "closure": closure, "remaining_exposed": remaining,
        "residual_known_values_in_sent_text": int(sum(r["residual_known"] for r in rows)),
        "spans_unmasked_by_remask": int(sum(r["lost"] for r in rows)),
        "added_by_remask": cost,
        "placeholder_consistency": {"values_seen_twice": names[1], "one_placeholder": names[0],
                                    "rate": names[0] / names[1] if names[1] else None, "ci95": cp(*names)},
        "probes": probe,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--commit", default="668c2c1")
    parser.add_argument("--model", default="base")
    parser.add_argument("--out", type=Path, default=ROOT / "runs/remask-eval")
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    report = analyse(*replay(args.commit, args.model, args.limit))
    report = {"commit": args.commit, "model": args.model, **report}
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / f"{args.commit}-{args.model}.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    print(path)


if __name__ == "__main__":
    main()
