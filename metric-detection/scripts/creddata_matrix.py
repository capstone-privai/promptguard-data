"""Score selected PromptGuard main-branch commits combined with ML span models on the CredData-trajectory test set.

The matrix is fixed here: COMMITS are the systems, MODELS the span models with their publish times. A commit gets
`base` (the commit as shipped, ML adapters off) and every model published before the next selected commit; the last
commit (current main) gets every model. A commit without ML adapters gets `base` only.

Each commit is unpacked once (git archive, no worktree). For a model, a copy of the commit gets a detector.json in
which exactly one ML adapter is enabled (`required: true`, so a model that fails to load stops the run) and pointed at
the model: ml-span, or ml-v9 before ml-span existed. Its other options are the commit's defaults; `--device` overrides
the device of that adapter only. Each copy is scored by the dashboard's shard runner (same scorer, shared gitleaks
cache). The CredData-trajectory token classifiers are ml-span bundles built from their training output; they are
looked up under $MATRIX_BUNDLES (default runs/creddata-traj-eval/bundles).

  python3 metric-detection/scripts/creddata_matrix.py plan
  python3 metric-detection/scripts/creddata_matrix.py run --jobs 3 [--models base v10] [--commits e9089c2] [--device cuda]
  python3 metric-detection/scripts/creddata_matrix.py report
  python3 metric-detection/scripts/creddata_matrix.py rescore --from-detections [--models base] [--commits 668c2c1]

`run` also saves every scanned item's detector result (the ensemble's final findings, or its failure) under
runs/creddata-traj-eval/detections/<sha7>/<model>/<shard>.jsonl.gz, with cell.json (the cell's identity). `rescore
--from-detections` scores those again with each commit's own Mod and the current scorer, without running any
detector (no GPU, no model weights): a Mod or metric change needs no new detection run. It replaces the cell's result.

Each commit is scored with its own detector and its own Native Mod (register.mjs under Node, see
metric-detection/evaluation/adapters/node_mod.py), so placeholder, remask and fail-closed rules are the commit's.

Work files, detections and results are under runs/creddata-traj-eval (git-ignored); report writes
metric-detection/results/creddata-trajectory/summary.{csv,md}, with the CredSweeper-only prototype
(`evaluate.py run --system credsweeper --ml off --out runs/creddata-traj-eval/results/credsweeper-mloff`) as first row.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# MATRIX_WORK, MATRIX_STEM and MATRIX_DATA (absolute paths) point the runner at another test set in the same format:
# its own work folder, the stem of its sessions file, and the data_test folder holding it. Unset: CredData-trajectory.
WORK = Path(os.environ.get("MATRIX_WORK") or ROOT / "runs/creddata-traj-eval")
SYSTEM_REPO = ROOT.parent / "promptguard-claude-demoV0"
MODEL_REPO = ROOT.parent / "promptguard-model"
BUNDLES = Path(os.environ.get("MATRIX_BUNDLES") or WORK / "bundles")
DETECTIONS = WORK / "detections"
STEM = os.environ.get("MATRIX_STEM") or "sessions_from_CredData-trajectory"
DATA = Path(os.environ.get("MATRIX_DATA") or ROOT / "metric-detection/data_test")
OUT = Path(os.environ.get("MATRIX_OUT") or ROOT / "metric-detection/results/creddata-trajectory")
# torch, transformers and the pinned credsweeper
PYTHON = Path(os.environ.get("MATRIX_PYTHON") or ROOT / "runs/e2e-20261106/env/bin/python")
COMMITS = ["424df6a", "d7072b4", "ca858be", "ff87b4c", "f07bbfb", "9e80dc4", "e9089c2", "668c2c1", "390a004", "73282b9", "5013f28"]
# name -> (model folder, published). A relative folder is in the model repository. For a model in SINCE the time is
# nominal (it only has to precede the commit that introduces it).
MODELS = {
    "v9": ("models/span-detector-v9", "2026-10-29T00:00+09:00"),
    "qwen-span-v2": ("models/qwen-span-v2", "2026-10-29T00:00+09:00"),
    "qwen-span-v3": ("models/qwen-span-v3", "2026-10-29T00:00+09:00"),
    "v10": ("models/span-detector-v10", "2026-11-02T16:10+09:00"),
    "pilot-a-seed110": ("models/span-pilot-step0-a-seed110", "2026-11-10T22:38+09:00"),
    "pilot-a-seed112": ("models/span-pilot-step0-a-seed112", "2026-11-10T22:53+09:00"),
    "pilot-b-seed110": ("models/span-pilot-step0-b-seed110", "2026-11-10T22:38+09:00"),
    "pilot-b-seed112": ("models/span-pilot-step0-b-seed112", "2026-11-10T22:53+09:00"),
    "pilot-bv10-seed112": ("models/span-pilot-step0-bv10-seed112", "2026-11-10T22:53+09:00"),
    "mmbert-traj": (str(BUNDLES / "token-span-creddata-mmbert"), "2026-11-16T23:01+09:00"),
    "qwen-traj": (str(BUNDLES / "token-span-creddata-qwen"), "2026-11-16T23:01+09:00"),
    "qwen-bidir-traj": (str(BUNDLES / "token-span-creddata-qwen-bidir"), "2026-11-20T00:00+09:00"),
    "mmbert-base-traj": ("models/span-creddata-mmbert-base", "2026-11-22T00:00+09:00"),
    "bv10-mmbert-base-seed112": (str(BUNDLES / "span-mmbert-base-pilot-step0-bv10-seed112"), "2026-11-22T00:00+09:00"),
    "qwen1.5b-bidir-traj": (str(BUNDLES / "token-span-creddata-qwen1.5b-bidir"), "2026-11-22T00:00+09:00"),
    "qwen7b-bidir-traj": (str(BUNDLES / "token-span-creddata-qwen7b-bidir"), "2026-11-22T00:00+09:00"),
    "qwen14b-bidir-traj": (str(BUNDLES / "token-span-creddata-qwen14b-bidir"), "2026-11-22T00:00+09:00"),
    # v5 span model: mmBERT-base trained on Trajectory-train-combined v1 (epoch 4), only on Drive
    # (promptguard-runs/publish-tc/span-traj-combined-mmbert-base.tar, 2026-11-28 11:39), not in the model repository.
    # Nominal time (SINCE: 5013f28 only).
    "mmbert-base-tc": (str(BUNDLES / "span-traj-combined-mmbert-base"), "2026-11-27T00:00+09:00"),
}
# MATRIX_V6=1 (eval-v6, 2026-12-09): the span model trained on Trajectory-train-combined v6 (promptguard-model branch
# claude/traj-combined-v6, 2255442; float16 weights from Drive promptguard-runs/publish-v6/, not in the model repository).
V6 = bool(os.environ.get("MATRIX_V6"))
if V6:
    os.environ.setdefault("MATRIX_V5", "1")  # the v6 table extends the v5 one
    MODELS["mmbert-base-v6"] = (str(BUNDLES / "span-traj-combined-v6-mmbert-base"), "2026-12-08T00:00+09:00")
# Models that joined the matrix with a later commit get cells from that commit on only (earlier rows are not
# backfilled): everything the 390a004 run added.
SINCE = {name: "390a004" for name in (
    "v9", "qwen-span-v2", "qwen-span-v3", "pilot-a-seed110", "pilot-a-seed112", "qwen-bidir-traj", "mmbert-base-traj",
    "bv10-mmbert-base-seed112", "qwen1.5b-bidir-traj", "qwen7b-bidir-traj", "qwen14b-bidir-traj")}
SINCE["mmbert-base-tc"] = "5013f28"  # the v5 span model: the 5013f28 row only
SINCE["mmbert-base-v6"] = "5013f28"  # the v6 span model: the 5013f28 row only (system main after it adds only the demo UI)
# Commits that get only some of the models (and those with the local verifier): 5013f28 (#33-#35, PG_ML_SHORT_VALUES
# strong and PG_GITLEAKS_PRESPAWN on by default) was scored for the token-span models only.
ONLY = {"5013f28": ("mmbert-traj", "qwen-traj", "qwen-bidir-traj", "mmbert-base-traj")}
# The commit's ML adapter a model is attached to; the others go to ml-span (ml-v9 before ml-span existed).
ADAPTER = {"v9": "ml-v9", "qwen-span-v2": "ml-qwen", "qwen-span-v3": "ml-qwen"}
# Back-end verifier bundles (candidate_policy "verifier", from 390a004 on): key -> bundle folder under $MATRIX_BUNDLES.
# A configuration "<model>+<key>" is <model> with the policy switched to "verifier" and this bundle.
VERIFIERS = {
    "vmmbert-small": "verifier-creddata-mmbert-small",
    "vqwen1.5b": "verifier-creddata-qwen1.5b-bidir",
    "vqwen7b": "verifier-creddata-qwen7b-bidir",
    "vqwen14b": "verifier-creddata-qwen14b-bidir",
    # v5: verifier trained on Trajectory-train-combined v1 (promptguard-model origin/main, ce4ccd3)
    "vtraj-combined": "verifier-traj-combined-mmbert-small",
    # v6: verifier trained on Trajectory-train-combined v6 (promptguard-model claude/traj-combined-v6, 2255442)
    "vtraj-v6": "verifier-traj-combined-v6-mmbert-small",
}
# MATRIX_V5=1: current main (5013f28, added to v5 on 2026-11-30) gets the columns 73282b9 has in the v4 table (V5_LATEST_MODELS,
# each without and, except v10, with the local verifier; ONLY does not apply) and V5_MODELS with the v5 verifier (column
# "<title> +verifier v5"). 73282b9 keeps its v4 columns only.
V5_LATEST = "5013f28"
V5_LATEST_MODELS = ("v10", "pilot-b-seed110", "pilot-b-seed112", "pilot-bv10-seed112", "mmbert-traj", "qwen-traj",
                    "qwen-bidir-traj", "mmbert-base-traj", "mmbert-base-tc")
V5_VERIFIER = "vtraj-combined"
V5_MODELS = ("base", "pilot-b-seed110", "pilot-b-seed112", "pilot-bv10-seed112", "mmbert-traj", "qwen-traj",
             "qwen-bidir-traj", "mmbert-base-traj", "mmbert-base-tc")
# MATRIX_V6=1: 5013f28 also gets the v6 span model (alone, +local verifier, +v5 verifier) and V6_MODELS with the v6
# verifier (column "<title> +verifier v6"); the user's choice of 2026-12-09.
V6_VERIFIER = "vtraj-v6"
V6_MODELS = ("base", "mmbert-base-tc", "mmbert-base-v6")  # mmbert-base-tc: the v5 span with the v6 verifier (added 2026-12-09)
if V6:
    V5_LATEST_MODELS += ("mmbert-base-v6",)
    V5_MODELS += ("mmbert-base-v6",)
# Not used any more from v5 on (the user's decision, 2026-11-30): no cells and no column under MATRIX_V5.
V5_DROPPED = ("bv10-mmbert-base-seed112",)
# The two report tables. Local: models under Qwen 1.5B, each without and with the local verifier. On-premise: Qwen
# 1.5B and larger for both the span model and the verifier.
LOCAL_MODELS = {
    "base": "ML 끔", "v9": "span-detector-v9", "qwen-span-v2": "qwen-span-v2", "qwen-span-v3": "qwen-span-v3",
    "v10": "span-detector-v10", "pilot-a-seed110": "span-pilot-step0-a-seed110",
    "pilot-a-seed112": "span-pilot-step0-a-seed112", "pilot-b-seed110": "span-pilot-step0-b-seed110",
    "pilot-b-seed112": "span-pilot-step0-b-seed112", "pilot-bv10-seed112": "span-pilot-step0-bv10-seed112",
    "mmbert-traj": "token-span mmbert", "qwen-traj": "token-span qwen (causal)",
    "qwen-bidir-traj": "token-span qwen-bidir", "mmbert-base-traj": "token-span mmbert-base",
    "bv10-mmbert-base-seed112": "B+v10 mmBERT-base seed112",
}
if os.environ.get("MATRIX_V5"):  # the v5 table: the v5 span model in, B+v10 out (v3/v4 tables unchanged without it)
    LOCAL_MODELS["mmbert-base-tc"] = "token-span mmbert-base v5"
    if V6:
        LOCAL_MODELS["mmbert-base-v6"] = "token-span mmbert-base v6"
    for _name in V5_DROPPED:
        LOCAL_MODELS.pop(_name)
LOCAL_VERIFIER = "vmmbert-small"
ONPREM_MODELS = {"qwen1.5b-bidir-traj": "token-span qwen1.5b-bidir", "qwen7b-bidir-traj": "token-span qwen7b-bidir",
                 "qwen14b-bidir-traj": "token-span qwen14b-bidir"}
ONPREM_VERIFIERS = {"vqwen1.5b": "+verifier qwen1.5b", "vqwen7b": "+verifier qwen7b", "vqwen14b": "+verifier qwen14b"}
ONPREM_UNFINISHED = ("qwen14b-bidir-traj",)  # not trained to the end: one blank column, no verifier pairs
ONPREM_COMMITS = ("390a004", "73282b9")
# Why a column of the matrix has no result (written under the tables).
BLANK_REASONS = {
    "qwen14b-bidir-traj": "학습이 끝나지 않았다(Drive에 선택된 epoch이 없다).",
    "qwen1.5b-bidir-traj+vqwen14b": "두 모델이 함께 약 35 GB를 쓴다. 얻을 수 있었던 가장 큰 런타임(L4 23 GB)에 들어가지 않는다.",
    "qwen7b-bidir-traj+vqwen7b": "두 모델이 함께 약 30 GB를 쓴다. L4 23 GB에 들어가지 않는다.",
    "qwen7b-bidir-traj+vqwen14b": "두 모델이 함께 약 44 GB를 쓴다. L4 23 GB에 들어가지 않는다.",
}
PROTOTYPE = "credsweeper-mloff"
RESULTS = WORK / "results"  # --results replaces it (the v3 results are in results-v3)


def split_config(config: str) -> tuple[str, str | None]:
    """A configuration name as (model, verifier key or None)."""
    model, _, verifier = config.partition("+")
    return model, verifier or None


def verifier_folder(key: str) -> Path:
    return BUNDLES / VERIFIERS[key]

sys.path.insert(0, str(ROOT / "dashboard"))


def git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True).stdout


def ml_adapters(sha: str) -> list[str]:
    config = json.loads(git(SYSTEM_REPO, "show", f"{sha}:src/detector/detector.json"))
    return [a["name"] for a in config.get("adapters", []) if str(a.get("name", "")).startswith("ml-")]


def has_verifier(sha: str) -> bool:
    return "verifier" in json.loads(git(SYSTEM_REPO, "show", f"{sha}:src/detector/detector.json"))


def commits() -> list[dict]:
    """COMMITS oldest first, each with its ML adapters and the configurations the matrix gives it."""
    found = []
    for prefix in COMMITS:
        sha, when, subject = git(SYSTEM_REPO, "log", "-1", "--format=%H %cI %s", prefix).decode().strip().split(" ", 2)
        found.append({"sha": sha, "time": datetime.fromisoformat(when), "date": when[:10], "subject": subject,
                      "ml_adapters": ml_adapters(sha)})
    found.sort(key=lambda c: c["time"])
    for index, commit in enumerate(found):
        later = found[index + 1]["time"] if index + 1 < len(found) else None
        since = lambda name: name not in SINCE or any(
            c["sha"].startswith(SINCE[name]) for c in found[:index + 1])
        models = [name for name, (_, published) in MODELS.items()
                  if (later is None or datetime.fromisoformat(published) < later) and since(name)
                  ] if commit["ml_adapters"] else []
        v5_latest = bool(os.environ.get("MATRIX_V5")) and commit["sha"].startswith(V5_LATEST)
        if os.environ.get("MATRIX_V5"):
            models = [name for name in models if name not in V5_DROPPED]
        if v5_latest:
            models = [name for name in models if name in V5_LATEST_MODELS]
        elif commit["sha"][:7] in ONLY:
            models = [name for name in models if name in ONLY[commit["sha"][:7]]]
        commit["models"] = ["base", *models]
        if has_verifier(commit["sha"]):  # the local table's verifier on every local model, the on-premise pairs
            commit["models"] += [f"{m}+{LOCAL_VERIFIER}" for m in commit["models"]
                                 if m in LOCAL_MODELS and not (v5_latest and m == "v10")]
            commit["models"] += [f"{m}+{v}" for m in models if m in ONPREM_MODELS and m not in ONPREM_UNFINISHED
                                 for v in ONPREM_VERIFIERS]
        if v5_latest:
            commit["models"] += [f"{m}+{V5_VERIFIER}" for m in V5_MODELS if m in commit["models"]]
            if V6:
                commit["models"] += [f"{m}+{V6_VERIFIER}" for m in V6_MODELS if m in commit["models"]]
    return found


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def model_folder(name: str) -> Path:
    return MODEL_REPO / MODELS[name][0]  # an absolute folder stays as it is


def weights_file(folder: Path) -> Path:
    return next((folder / n for n in ("model.safetensors", "adapter_model.safetensors") if (folder / n).is_file()),
                folder / "model.safetensors")


def weights_digest(folder: Path) -> str:
    """sha256 of the bundle's weights: the one file, or the shards (model-0000N-of-0000M.safetensors) read in order."""
    single = weights_file(folder)
    shards = sorted(folder.glob("model-*-of-*.safetensors"))
    if single.is_file() or not shards:
        return digest(single)
    h = hashlib.sha256()
    for shard in shards:
        with shard.open("rb") as stream:
            for block in iter(lambda: stream.read(1 << 20), b""):
                h.update(block)
    return h.hexdigest()


def model_identity(name: str) -> dict:
    folder = model_folder(name)
    identity = {"model": name, "path": str(folder), "weights_sha256": weights_digest(folder)}
    if folder.is_relative_to(MODEL_REPO):
        identity["model_repo_commit"] = git(MODEL_REPO, "rev-parse", "HEAD").decode().strip()
    return identity


def checkout(commit: dict, model: str, device: str | None) -> tuple[Path, str | None]:
    """A copy of the commit configured for the model; returns it and the ML adapter that must run (None for base)."""
    if model not in commit["models"]:
        raise ValueError(f"{model} is not in the matrix for {commit['sha'][:7]}")
    config_name = model
    model, verifier = split_config(config_name)
    wanted = None if model == "base" else (
        ADAPTER.get(model) or ("ml-span" if "ml-span" in commit["ml_adapters"] else "ml-v9"))
    edited = wanted is not None or verifier is not None
    root = WORK / "systems" / commit["sha"][:7] / (config_name if device is None or not edited else f"{config_name}-{device}")
    target = root / "src/detector/detector.json"
    if not target.is_file():
        root.mkdir(parents=True, exist_ok=True)
        with tarfile.open(fileobj=io.BytesIO(git(SYSTEM_REPO, "archive", commit["sha"]))) as archive:
            archive.extractall(root, filter="data")
    shipped = git(SYSTEM_REPO, "show", f"{commit['sha']}:src/detector/detector.json")
    if not edited:
        target.write_bytes(shipped)
        return root, None
    config = json.loads(shipped)
    for adapter in config["adapters"]:
        if wanted is None:
            break
        if adapter["name"] == wanted:
            adapter["enabled"] = True
            adapter["required"] = True
            adapter["options"]["repository"] = str(MODEL_REPO)
            adapter["options"]["bundle" if wanted == "ml-qwen" else "checkpoint"] = str(model_folder(model))
            if device:
                adapter["options"]["device"] = device
        elif adapter["name"].startswith("ml-"):
            adapter["enabled"] = False
    if verifier is not None:
        # What `promptguard run --policy verifier` and PG_VERIFIER_BUNDLE set, written into the copy's detector.json:
        # the detector runs in the scorer's process and reads this file, so no environment variable is involved.
        config["candidate_policy"] = "verifier"
        config["verifier"]["repository"] = str(MODEL_REPO)
        config["verifier"]["bundle"] = str(verifier_folder(verifier))
        if device:
            config["verifier"]["device"] = device
    target.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    return root, wanted


PROBE = """
import json, sys
sys.path.insert(0, sys.argv[1])
from evaluation.adapters.system_root import load_worker
detector = load_worker(sys.argv[2]).load_detector()
info = detector.describe()
out = {"adapters": [a["name"] for a in info["adapters"]], "skipped": info.get("skipped"),
       "candidate_policy": info.get("candidate_policy"), "verifier": info.get("verifier"),
       "filter_settings": info.get("filter_settings")}
stage = getattr(detector, "verifier", None)
if stage is not None:
    out["verifier"] = {**info["verifier"], "timeout": stage.timeout, "device": str(stage.model.bundle.device),
                       "bundle": stage.bundle.name}
for adapter in detector.adapters:
    if adapter.name.startswith("ml-"):
        model = getattr(adapter, "model", None)
        device = getattr(model, "device", None)
        if device is None:  # QwenSecretScanner keeps the model one level down
            inner = getattr(getattr(model, "detector", None), "model", None)
            device = getattr(inner, "device", None)
        out["ml"] = {"name": adapter.name, "model_id": getattr(adapter, "model_id", None),
                     "threshold": getattr(model, "threshold", None), "timeout": getattr(adapter, "timeout", None),
                     "device": str(device)}
print(json.dumps(out))
"""


def probe(root: Path) -> dict:
    result = subprocess.run([str(PYTHON), "-c", PROBE, str(ROOT / "metric-detection"), str(root)],
                            capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "probe failed")
    return json.loads(result.stdout.strip().splitlines()[-1])


def result_dir(commit: dict, model: str) -> Path:
    return RESULTS / commit["sha"][:7] / model


def detections_dir(commit: dict, model: str) -> Path:
    return DETECTIONS / commit["sha"][:7] / model


def run_one(commit: dict, model: str, jobs: int, datasets, bench, device: str | None) -> dict:
    from pipeline import runner
    out = result_dir(commit, model)
    if (out / "meta.json").is_file():
        return json.loads((out / "meta.json").read_text())["headline"]
    root, required = checkout(commit, model, device)
    info = probe(root)
    ml = [name for name in info["adapters"] if name.startswith("ml-")]
    if ml != ([required] if required else []):
        raise RuntimeError(f"ML adapters running: {ml}, expected {required}; skipped: {info['skipped']}")
    if required and device and not info["ml"]["device"].startswith(device):
        raise RuntimeError(f"{required} runs on {info['ml']['device']}, not {device}")
    span, verifier = split_config(model)
    identity = {"model": "base"} if span == "base" else {**model_identity(span), "adapter": info["ml"]}
    if verifier is not None:
        if info.get("candidate_policy") != "verifier" or not info.get("verifier"):
            raise RuntimeError(f"candidate policy is {info.get('candidate_policy')}, not verifier")
        if device and not info["verifier"]["device"].startswith(device):
            raise RuntimeError(f"the verifier runs on {info['verifier']['device']}, not {device}")
        folder = verifier_folder(verifier)
        identity["verifier"] = {**info["verifier"], "key": verifier, "path": str(folder),
                                "weights_sha256": weights_digest(folder)}
    elif info.get("verifier"):
        raise RuntimeError("a verifier is loaded in a configuration without one")
    if info.get("candidate_policy") is not None:
        identity["candidate_policy"] = info["candidate_policy"]
    config_hash = digest(root / "src/detector/detector.json")
    fingerprint = (f"{commit['sha'][:12]}:{model}:{config_hash[:12]}:{identity.get('weights_sha256', '')[:12]}"
                   + (f":{identity['verifier']['weights_sha256'][:12]}" if verifier else ""))
    cell = {"sha": commit["sha"], "date": commit["date"], "subject": commit["subject"], "config": model,
            "detector_json_sha256": config_hash, "detector_adapters": info["adapters"], **identity}
    # PG_* variables of this process reach the detector (it runs in the shard processes, which inherit them): the
    # on-premise profile of 73282b9 (src/detector/profiles/onprem.env) is given this way. Recorded with the cell.
    profile = {k: v for k, v in sorted(os.environ.items()) if k.startswith("PG_")}
    if profile:
        cell["env"] = profile
        fingerprint += ":" + hashlib.sha256(json.dumps(profile, sort_keys=True).encode()).hexdigest()[:8]
    saved = detections_dir(commit, model)
    saved.mkdir(parents=True, exist_ok=True)
    (saved / "cell.json").write_text(json.dumps({"commit": cell, "system_fingerprint": fingerprint}, indent=2) + "\n")
    return runner.evaluate(
        root, datasets, out, python=str(PYTHON), jobs=jobs, cache_dir=WORK / "validated", commit=cell,
        system_fingerprint=fingerprint, bench=bench, resume_dir=WORK / "resume" / commit["sha"][:7] / model,
        gitleaks_cache=WORK / "gitleaks-cache.sqlite", detections_dir=saved)


def rescore_one(commit: dict, model: str, jobs: int, datasets, bench, results: Path) -> dict:
    """Score a cell's saved detections again with the commit's own Mod; writes results/<sha7>/<model>."""
    from pipeline import runner
    saved = detections_dir(commit, model)
    cell = json.loads((saved / "cell.json").read_text())
    if not list(saved.glob("*.jsonl.gz")):
        raise FileNotFoundError(f"no saved detections in {saved}")
    root, _ = checkout(commit, "base", None)  # the Mod is the commit's, whatever model the detections came from
    return runner.evaluate(
        root, datasets, results / commit["sha"][:7] / model, python=str(PYTHON), jobs=jobs,
        cache_dir=WORK / "validated", commit={**cell["commit"], "replayed_from": str(saved.relative_to(WORK))},
        system_fingerprint=cell["system_fingerprint"] + ":replay", bench=bench, replay_detections=saved)


def f2(precision, recall):
    if precision is None or recall is None:
        return None
    return 0.0 if precision + recall == 0 else 5 * precision * recall / (4 * precision + recall)


def prototype_row() -> dict | None:
    runs = sorted((RESULTS / PROTOTYPE).glob("*/metrics.json"))
    if not runs:
        return None
    metrics = json.loads(runs[-1].read_text())
    counts = metrics.get("counts", {})
    return {"commit": "prototype", "date": "", "model": "base", "ml_adapter": "",
            "recall": metrics["recall"], "precision": metrics["precision"], "f2": metrics["f2"],
            "exact_recall": metrics["exact_recall"], "edit_precision": metrics["edit_precision"],
            "exact_f2": metrics["exact_f2"],
            **{k: counts.get(k) for k in ("exact", "over", "partial", "missed", "edits_fp", "masked_chars",
                                          "masked_gold_chars", "excluded_spans", "excluded_chars",
                                          "excluded_masked_chars")},
            "gold": counts.get("gold_total"), **prototype_values(runs[-1].parent / "per_span.jsonl"),
            "edits": counts.get("edits_total"), "items": metrics.get("items"),
            "result": os.path.relpath(runs[-1].parent, WORK)}


def prototype_values(per_span: Path) -> dict:
    """gold_values, unfound and unfound_values of an evaluate.py run, as the pipeline's collect.merge counts them."""
    from pipeline.collect import UNFOUND, value_key
    texts = {}
    with (DATA / f"{STEM}.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            session = json.loads(line)
            for item in session["items"]:
                texts[(session["session_id"], item["item_id"])] = item["text"]
    values: dict[str, bool] = {}
    unfound = 0
    with per_span.open(encoding="utf-8") as stream:
        for line in stream:
            span = json.loads(line)
            if not span.get("scored", True):
                continue
            key = value_key(texts[(span["session_id"], span["item_id"])][span["start"]:span["end"]])
            missed = span["status"] in UNFOUND
            unfound += missed
            values[key] = values.get(key, False) or missed
    return {"gold_values": len(values), "unfound": unfound, "unfound_values": sum(values.values())}


HEADER_FIELDS = ["commit", "date", "model", "column", "ml_adapter", "verifier", "candidate_policy", "recall", "precision",
                 "f2", "exact_recall", "edit_precision", "exact_f2", "exact", "over", "partial", "missed", "edits_fp",
                 "masked_chars", "masked_gold_chars", "gold", "gold_values", "unfound", "unfound_values", "edits",
                 "items", "blocked", "failed_open", "adapter_failure_items", "seconds", "excluded_spans",
                 "excluded_values", "excluded_chars", "excluded_masked_chars", "result"]


def local_columns() -> list[tuple[str, str]]:
    """(configuration, column title) of the local table: every local model without and with the local verifier."""
    return [pair for model, title in LOCAL_MODELS.items()
            for pair in ((model, title), (f"{model}+{LOCAL_VERIFIER}", f"{title} +verifier"),
                         *(((f"{model}+{V5_VERIFIER}", f"{title} +verifier v5"),)
                           if os.environ.get("MATRIX_V5") and model in V5_MODELS else ()),
                         *(((f"{model}+{V6_VERIFIER}", f"{title} +verifier v6"),) if V6 and model in V6_MODELS else ()))]


def onprem_columns() -> list[tuple[str, str]]:
    return [pair for model, title in ONPREM_MODELS.items()
            for pair in ((model, title), *((f"{model}+{v}", f"{title} {name}") for v, name in ONPREM_VERIFIERS.items()
                                           if model not in ONPREM_UNFINISHED))]


def adapter_failures(commit: dict, model: str) -> dict | None:
    """Items of a cell's saved detections whose detector result carries an error, by error code (None: none saved)."""
    import gzip
    files = sorted(detections_dir(commit, model).glob("*.jsonl.gz"))
    if not files:
        return None
    cache = detections_dir(commit, model) / "failures.json"
    if cache.is_file() and cache.stat().st_mtime >= max(f.stat().st_mtime for f in files):
        return json.loads(cache.read_text())
    counts = {"items": 0, "failed_items": 0, "codes": {}, "policies": {}, "verifier_scores": 0}
    for path in files:
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                if "result" not in row:
                    continue
                result = row["result"]
                counts["items"] += 1
                errors = list(result.get("errors") or []) + ([f"EXCEPTION:{result['exception']}"] if result.get("exception") else [])
                counts["failed_items"] += bool(errors)
                for code in errors:
                    counts["codes"][code] = counts["codes"].get(code, 0) + 1
                policy = str(result.get("candidate_policy"))
                counts["policies"][policy] = counts["policies"].get(policy, 0) + 1
                counts["verifier_scores"] += sum("verifier_score" in c for c in result.get("candidates") or [])
    cache.write_text(json.dumps(counts, indent=2) + "\n")
    return counts


def table(lines: list[str], rows: list[dict], labels, columns):
    titles = {"blocked": "blocked (fail-closed로 item 전체를 가린 수)",
              "unfound_spans_values": "못 찾은 정답: span 수 / 고유 값 수 (partial과 missed)"}
    for metric, fmt in (("f2", "{:.3f}"), ("recall", "{:.3f}"), ("precision", "{:.3f}"), ("unfound_spans_values", "{}"),
                        ("blocked", "{}")):
        title = titles.get(metric, metric)
        lines += [f"## {title}", "", "| 시스템 | 날짜 | " + " | ".join(name for _, name in columns) + " |",
                  "|---|---|" + "---:|" * len(columns)]
        for key, date, name in labels:
            cells = {r["model"]: r.get(metric) for r in rows if r["commit"] == key}
            show = lambda m: "-" if cells.get(m) is None else fmt.format(cells[m])
            lines.append(f"| {key} {name} | {date} | " + " | ".join(show(m) for m, _ in columns) + " |")
        lines.append("")


def blank_notes(missing: list[str], titles: dict) -> list[str]:
    """The reasons for the missing configurations that have one (BLANK_REASONS, by configuration or by model)."""
    columns = dict(local_columns() + onprem_columns())
    notes = {}
    for name in missing:
        config = name.split("/", 1)[1]
        model = split_config(config)[0]
        if model not in titles:
            continue
        key = config if config in BLANK_REASONS else model if model in BLANK_REASONS else None
        if key:
            notes[f"- `{columns.get(key, titles.get(key, key))}`: {BLANK_REASONS[key]}"] = None
    return ["비어 있는 칸의 이유:", "", *notes, ""] if notes else []


def report(found: list[dict]):
    column_title = dict(local_columns() + onprem_columns())
    rows, missing = [], []
    prototype = prototype_row()
    if prototype:
        rows.append({**prototype, "column": column_title["base"]})
    for commit in found:
        for model in commit["models"]:
            meta_path = result_dir(commit, model) / "meta.json"
            if not meta_path.is_file():
                missing.append(f"{commit['sha'][:7]}/{model}")
                continue
            meta = json.loads(meta_path.read_text())
            summary = json.loads((meta_path.parent / "summary.json").read_text())
            fact = next(f for f in summary["datasets"] if f["key"] == STEM)
            counts = summary["totals"]["counts"]  # the only dataset, so the totals are its counts
            head = meta["headline"]["datasets"][STEM]
            failures = adapter_failures(commit, model)
            rows.append({"commit": commit["sha"][:7], "date": commit["date"], "model": model,
                         "column": column_title.get(model, model),
                         "ml_adapter": (meta["commit"].get("adapter") or {}).get("name", ""),
                         "verifier": (meta["commit"].get("verifier") or {}).get("version", ""),
                         "candidate_policy": meta["commit"].get("candidate_policy", ""),
                         "recall": head["recall"], "precision": head["precision"],
                         "f2": f2(head["precision"], head["recall"]),
                         "exact_recall": head["exact_recall"], "edit_precision": head["edit_precision"],
                         "exact_f2": f2(head["edit_precision"], head["exact_recall"]),
                         **{k: counts.get(k) for k in ("exact", "over", "partial", "missed", "edits_fp", "masked_chars",
                                                       "masked_gold_chars")},
                         **{k: fact.get(k) for k in ("gold", "gold_values", "unfound", "unfound_values", "edits",
                                                     "items", "blocked", "failed_open", "seconds", "excluded_spans",
                                                     "excluded_values", "excluded_chars", "excluded_masked_chars")},
                         "adapter_failure_items": None if failures is None else failures["failed_items"],
                         "result": os.path.relpath(meta_path.parent, WORK)})
    OUT.mkdir(parents=True, exist_ok=True)
    if not rows:
        print("no results yet")
        return
    onprem = {model for model, _ in onprem_columns()}
    for name, part in (("summary", [r for r in rows if r["model"] not in onprem]),
                       ("summary-onprem", [r for r in rows if r["model"] in onprem])):
        fields = list(dict.fromkeys([*(f for f in HEADER_FIELDS if any(f in row for row in part) or not part),
                                     *(key for row in part for key in row)]))
        with (OUT / f"{name}.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(part)
    labels = [("prototype", "", "프로토타입: CredSweeper만, ML 꺼짐")] + [
        (c["sha"][:7], c["date"], c["subject"].split(" from ")[0].replace("Merge pull request ", "")) for c in found]
    for row in rows:
        if row.get("unfound") is not None:
            row["unfound_spans_values"] = f"{row['unfound']} / {row['unfound_values']}"
    values = next((r for r in rows if r.get("gold_values") is not None), None)
    definitions = [
             "지표 정의 (채점 채널 prompt, instructions, tool_output만 센다):", "",
             "- **recall** = 다 가려진 정답 span / 정답 span. 정답 span의 글자가 모두 가려졌으면 찾은 것으로 센다"
             "(채점기의 exact와 over). 안 가려진 글자가 공백과 줄바꿈뿐이면(줄마다 가린 PEM 본문의 \\n) 노출된 것이 없으므로 "
             "다 가려진 것으로 센다. 일부만 가려졌거나(partial) 하나도 안 가려졌으면(missed) 못 찾은 것이다.",
             "- **precision** = 가린 글자 가운데 정답 글자의 비율. item마다 원문 좌표에서 "
             "가린 글자 = edit가 바꾼 글자의 합집합, 가린 정답 글자 = 그 가운데 정답 span 안에 있는 글자를 세고, "
             "Σ 가린 정답 글자 / Σ 가린 글자로 계산한다. fail-closed로 차단된 item은 item 글자 전체를 가린 것으로 센다. "
             "채점에서 뺀 자리(아래)의 글자는 가린 글자에 넣지 않는다.",
             "- **F2** = 5PR / (4P + R). recall에 precision보다 4배 무게를 둔다.",
             "- 예전 지표는 summary.csv에 남겼다: exact_recall = 정확히 가린 정답 / 정답, edit_precision = 정답 span "
             "하나 안에 든 edit / 전체 edit, exact_f2 = 그 둘의 F2.", "",
             "각 커밋은 그 커밋의 detector와 그 커밋의 Native Mod(`src/native-mod/hooks/register.mjs`, Node v22.23.1에서 "
             "실행)로 채점했다. 그래서 커밋마다 가리는 방식과 detector 실패 처리(그냥 보내기 또는 차단)가 다르다.", ""]
    notes = []
    if values:
        notes += [f"정답 span은 {values['gold']}개이고 고유 값(정답 글자열의 종류)은 {values['gold_values']}개다. 에이전트가 같은 "
                  "파일을 여러 번 읽으면 같은 값이 span 여러 개가 된다. recall과 precision은 span 기준이다.", ""]
    left_out = next((r for r in rows if r.get("excluded_values") is not None), None)
    if left_out and left_out["excluded_spans"]:
        notes += [f"채점에서 뺀 자리는 span {left_out['excluded_spans']}개, 고유 값 {left_out['excluded_values']}개, "
                  f"{left_out['excluded_chars']}글자다(채점 채널 기준). 카탈로그를 만든 뒤 라벨 규칙이 바뀌어 정답이 아니게 된 "
                  "슬롯에 주입했던 값이 세션 텍스트에 남은 자리이며, 정답도 오탐도 아니다: 가리지 않아도 놓친 것이 아니고, "
                  "가려도 그 글자는 precision의 가린 글자에 넣지 않는다(같은 edit가 가린 다른 글자는 그대로 센다). "
                  "칸마다 가린 제외 글자 수는 summary.csv의 excluded_masked_chars.", ""]
    lines = ["# CredData-trajectory test: 시스템 커밋 × ML 모델 (로컬 모델)", "", *definitions,
             "`ML 끔`은 ML 어댑터를 끈 커밋 그대로다. 그 밖의 열은 그 span 모델 하나를 커밋의 ML 어댑터에 붙인 것이다. "
             "`+verifier` 열은 같은 구성에서 후보 정책만 `verifier`(`promptguard run --policy verifier`)로 바꾸고 뒷단 검증기 "
             "`verifier-creddata-mmbert-small`을 붙인 것이다. 검증기는 390a004부터 있으므로 그 앞의 행은 비어 있다. "
             "여기 있는 모델은 모두 Qwen 1.5B보다 작은 로컬 모델이다. Qwen 1.5B 이상(온프레미스)은 summary-onprem.md에 있다. "
             "`-`는 그 조합이 행렬에 없거나 결과가 없다는 뜻이다. 조건과 비어 있는 칸의 이유는 RUN_NOTES.md.", "", *notes]
    table(lines, rows, labels, local_columns())
    local_missing = [m for m in missing if m.split("/", 1)[1] not in onprem]
    if local_missing:
        lines += ["결과가 없는 조합: " + ", ".join(local_missing), ""]
    lines += blank_notes(local_missing, LOCAL_MODELS)
    (OUT / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    lines = ["# CredData-trajectory test: 시스템 커밋 × ML 모델 (온프레미스 모델)", "", *definitions,
             "span 모델과 뒷단 검증기가 모두 Qwen 1.5B 이상인 조합이다. 열 이름의 앞은 커밋의 ML 어댑터에 붙인 span 모델이고, "
             "`+verifier …`는 후보 정책을 `verifier`로 바꾸고 붙인 검증기다. 로컬 모델은 summary.md에 있다. "
             "`-`는 결과가 없다는 뜻이다. 조건과 비어 있는 칸의 이유는 RUN_NOTES.md.", "", *notes]
    table(lines, rows, [label for label in labels if label[0] in ONPREM_COMMITS], onprem_columns())
    onprem_missing = [m for m in missing if m.split("/", 1)[1] in onprem]
    if onprem_missing:
        lines += ["결과가 없는 조합: " + ", ".join(onprem_missing), ""]
    lines += blank_notes(onprem_missing, ONPREM_MODELS)
    (OUT / "summary-onprem.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(rows)} results -> {OUT}" + (f"; missing {', '.join(missing)}" if missing else ""))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("plan", "run", "report", "rescore"))
    parser.add_argument("--from-detections", action="store_true",
                        help="rescore: score the saved detections (the only source rescore has; required)")
    parser.add_argument("--results", type=Path, default=WORK / "results",
                        help="results root holding <sha7>/<configuration> (default %(default)s; v3 is results-v3)")
    parser.add_argument("--models", nargs="*", help="only these configurations of the matrix")
    parser.add_argument("--commits", nargs="*", help="only these commits of the matrix (sha prefixes)")
    parser.add_argument("--device", help="device of the enabled ML adapter (e.g. cuda); default the commit's own")
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    global RESULTS
    RESULTS = args.results.resolve()
    found = commits()
    if args.command == "report":
        report(found)
        return
    if args.commits:
        found = [c for c in found if any(c["sha"].startswith(prefix) for prefix in args.commits)]
    for commit in found:
        commit["run"] = [m for m in commit["models"] if not args.models or m in args.models]
    if args.command == "plan":
        for commit in found:
            print(commit["sha"][:7], commit["time"].isoformat(timespec="minutes"), ",".join(commit["ml_adapters"]) or "-",
                  " ".join(commit["run"]))
        print(f"{sum(len(c['run']) for c in found)} combinations ({sum(len(c['run']) - ('base' in c['run']) for c in found)} with ML)")
        return
    from pipeline import runner
    from pipeline.gitleaks_cache import GitleaksCache
    datasets = [d for d in runner.discover(DATA) if d.stem == STEM]
    if len(datasets) != 1:
        parser.error(f"{STEM}.jsonl and its gold file are not in {DATA}; run creddata_eval_set.py first")
    bench = runner.benchmark(datasets)
    WORK.mkdir(parents=True, exist_ok=True)
    GitleaksCache(WORK / "gitleaks-cache.sqlite").close()  # switch the file to WAL before shards open it
    log = (WORK / "matrix.log").open("a", encoding="utf-8")
    if args.command == "rescore" and not args.from_detections:
        parser.error("rescore needs --from-detections")
    order = dict.fromkeys(m for c in found for m in c["models"])
    for model in order:  # configuration by configuration, so the first pass over the commits fills the gitleaks cache
        for commit in [c for c in found if model in c["run"]]:
            if args.command == "rescore" and not (detections_dir(commit, model) / "cell.json").is_file():
                continue
            started = time.time()
            record = {"at": time.strftime("%FT%TZ", time.gmtime()), "commit": commit["sha"][:7], "model": model,
                      "device": args.device}
            if args.command == "rescore":
                record["replay"] = True
            try:
                headline = (rescore_one(commit, model, args.jobs, datasets, bench, args.results)
                            if args.command == "rescore" else
                            run_one(commit, model, args.jobs, datasets, bench, args.device))
                record.update(status="ok", seconds=round(time.time() - started), **headline["datasets"][STEM])
            except Exception as error:  # one failed combination must not stop the rest; it is listed in the log
                record.update(status="failed", error=f"{type(error).__name__}: {error}"[:500])
            log.write(json.dumps(record) + "\n")
            log.flush()
            print(json.dumps(record), flush=True)
    report(commits())


if __name__ == "__main__":
    main()
