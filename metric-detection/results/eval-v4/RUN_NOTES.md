# 평가 데이터 v4: 실행 조건 (2026-11-25~26)

v4 = CredData-trajectory test(v3, 정답 span 1,893개) + Nosey Parker trajectory test(nosey-traj, 세션 144개, item 2,061개, 정답 span 160개). v3 표(`metric-detection/results/creddata-trajectory/summary{,-onprem}.csv`)에 있는 칸만 nosey-traj에서 새로 재고, 칸마다 두 세트의 개수를 더해 지표를 다시 계산했다. 다시 만들 때는 `python3 metric-detection/scripts/eval_v4_combine.py`.

## 합치는 방법

- recall = (exact + over) / gold, precision = masked_gold_chars / masked_chars, F2 = 5PR/(4P+R), 못 찾은 정답 = partial + missed. 나머지 개수(gold, gold_values, unfound_values, blocked, failed_open, adapter_failure_items, items, edits, excluded_* 등)는 더했다. `seconds`도 두 실행 시간의 합이다(장치가 달라 비교용은 아니다).
- 이 식으로 v3 csv 84행(로컬 74, 온프레미스 10)의 recall, precision, F2, 못 찾은 정답을 v3 개수에서 다시 계산하면 모두 같다(스크립트가 매번 확인한다).
- 예전 지표도 다시 계산했다: exact_recall = exact / gold, edit_precision = edits_tp / edits, exact_f2. edits_tp는 csv에 없어 각 칸의 결과 폴더(summary.json, 프로토타입과 gitleaks는 metrics.json)에서 읽었고, 이 식으로 v3 값이 모두 재현된다. csv에 `edits_tp` 열을 더했다.
- gold_values(고유 값 수)는 두 세트의 합이다. 두 세트에 같은 값이 있으면 두 번 센다.
- csv의 `nosey_recall`, `nosey_precision`, `nosey_f2`, `nosey_gold`는 nosey-traj만의 값이다. nosey-traj만의 표는 `runs/noseyparker-traj-eval/out/summary{,-onprem}.{csv,md}`(`creddata_matrix.py report`, MATRIX_* 환경 변수).
- `gitleaks` 행(새로 넣은 기준선): gitleaks 8.30.1 단독, 기본 설정. `run_gitleaks.py`로 찾고 `evaluate.py run --system gitleaks`로 채점했다. v3 쪽은 v3 결과 `runs/creddata-traj-eval/results-v3/gitleaks-stock-check`가 저장한 gitleaks findings(sha256 `19b81ebe…`)를 지금의 정답 파일(1,893개, sha256 `26816234…4b923`)로 다시 채점한 `results-v3/gitleaks-stock-check-gold1893`이다(탐지는 다시 하지 않았다. 예전 결과는 1,889개로 채점되어 있었고 recall 0.304, precision 0.989, F2 0.353이며 지우지 않았다). 다시 채점한 v3 값은 recall 0.303, precision 0.989, F2 0.352이고, 이 행의 v4 정답은 다른 행과 같은 2,053개다. summary.csv와 summary.md에 프로토타입 다음 행으로 넣었다.

## nosey-traj에서 칸을 잰 방법

v3와 같은 채점기와 같은 설정이다: 칸마다 커밋 사본의 detector.json만 고쳤고(ML 어댑터 하나, `required` true, `+verifier`는 `candidate_policy` `verifier`와 검증기 번들), `PG_*` 환경 변수는 지웠다(73282b9 온프레미스만 onprem.env 값). Mod는 각 커밋의 것(Node v22.23.1). `MATRIX_WORK=runs/noseyparker-traj-eval`. 데이터는 `runs/noseyparker-traj-eval/data/`: sessions sha256 `e67b5acc…`, gold `da1252aa…`.

- 프로토타입: `evaluate.py run --system credsweeper --ml off`(v3와 같은 env, credsweeper 1.19.0), 이 서버 CPU.
- `ML 끔` 10칸: 이 서버 CPU(`--jobs 3`), v3와 같다. 424df6a, d7072b4, ca858be, ff87b4c는 item 1개에서 gitleaks 어댑터가 실패한다. 424df6a와 d7072b4의 Mod는 그대로 보내고(failed_open 1), ca858be와 ff87b4c의 Mod는 차단한다(blocked 1). v3에서 같은 커밋들이 item 3개로 같은 양상을 보인 것과 같다.
- ML 칸: v3는 모두 cuda에서 돌렸다. 이번에는 로컬 표 61칸과 온프레미스 표 4칸을 채웠다.
  - Colab T4 `pgv4-np2`(`gpu-t4-s-usw4a1-3291qvy9mm3gu`, 2026-11-25 19:09:50Z–22:46:43Z, 이 실행이 만들고 정리함)에서 `--device cuda --jobs 2`로 42칸: Qwen 계열(qwen-span-v2/v3, token-span qwen causal/bidir)과 mmbert-base 전부(±verifier), d7072b4~668c2c1의 모든 ML 칸, 390a004의 pilot-a/b, bv10, mmbert-traj `+verifier` 6칸, 73282b9 pilot-bv10-seed112와 mmbert-traj(아래). 환경은 v3와 같다: torch 2.14.1+cu130, transformers 4.57.6, peft 0.21.2(torchao 제거), credsweeper 1.19.0, gitleaks 8.30.1, Node v22.23.1, 모델 저장소 20151cf(LFS 가중치 sha256이 v3 표와 같다). token-span mmbert와 qwen(causal) 번들은 `runs/creddata-traj-colab/bundles`에서 올렸고, qwen-bidir(0.5B)는 VM에서 `export_token_span_bundle.py`로 다시 내보냈다(가중치 sha256 `1672e1f3e55d96d8…`, v3와 같다). 지표는 v3처럼 내려받은 detector 출력을 서버에서 `rescore --from-detections`로 다시 채점한 값이다(VM에서 채점한 값과 칸마다 개수가 같다). VM의 `ML 끔`(gitleaks 캐시 채우기)도 서버 결과와 같다.
  - 이 서버 CPU(aarch64, `--jobs 2`)에서 19칸: 390a004와 73282b9의 v9, v10, pilot-a/b, bv10, mmbert-traj 칸 일부(±verifier)와 `ML 끔 +verifier`, 그리고 이미 끝나 있던 73282b9 mmbert-traj+verifier(939초). 이 가운데 3칸(73282b9 v10, `ML 끔 +verifier`, pilot-b-seed110 +verifier)을 T4에서도 돌려 보았고 개수가 모두 같다.
  - CPU에서 73282b9 pilot-bv10-seed112와 mmbert-traj는 ml-span이 4초 timeout에 걸린 item이 3개, 4개 생겨(차단) T4에서 다시 돌린 값을 썼다(CPU 결과는 `runs/noseyparker-traj-eval/v4/cpu-with-timeouts/`). 표에 쓴 CPU 칸 19개는 detector 실패가 0이다.
- 온프레미스 4칸(390a004, 73282b9의 `qwen1.5b-bidir`, `+verifier qwen1.5b`): 두 번째 T4 `pgv4-op`(`gpu-t4-s-ass1c3-2k5lt7m3heuu1`, 2026-11-25 23:47:37Z–11-26 00:50:02Z, 이 실행이 만들고 정리함)에서 `--device cuda --jobs 1`. v3와 같이 1.5B 번들은 VM에서 내보냈고(조각 가중치 sha256 `b1c7c56d6d94…`), 390a004에는 조각을 합친 사본(`f2b11b3017057129…`, remote_repack.py), 73282b9에는 조각 그대로 + onprem.env 값(`PG_ML_DEVICE=cuda PG_VERIFIER_DEVICE=cuda PG_ML_TIMEOUT_SECONDS=60`, cell.json `env`에 남음)을 썼다. 390a004는 4초 timeout 그대로. detector 실패 0. 서버에서 다시 채점한 값이 VM 값과 같다.
- 73282b9와 390a004는 nosey-traj에서도 같은 칸끼리 개수가 모두 같다(로컬 17칸, 온프레미스 2칸).
- detector 실패와 차단(nosey-traj): qwen-span-v2 5개, qwen-span-v3 3개(검증기 붙인 칸도 같다, 모두 `ADAPTER_FAILURE:ml-qwen`, Mod가 차단). v3에서도 이 두 모델만 실패가 있었다. 그 밖의 ML 칸은 0이다.

## 비어 있는 칸

- `B+v10 mmBERT-base seed112`(390a004, ±verifier): 번들이 Drive(`promptguard-runs/span-mmbert-base-pilot-step0-bv10-seed112/model`)에만 있다. `colab drivemount`가 브라우저 동의를 요구해(이 실행에서는 할 수 없다) 재지 못했다. 두 칸은 v4 표에서 `-`다(v3 값만 있다).
- 온프레미스 7B 계열 6칸(390a004, 73282b9 각각 `+verifier qwen7b`, `qwen7b-bidir`, `qwen7b-bidir +verifier qwen1.5b`): L4(또는 그 이상)를 얻지 못했다. T4 VRAM 15 GB에는 7B bf16(약 15 GB)이 들어가지 않는다. 아래 Colab 참고.
- v3에서 비어 있던 칸(qwen14b, 메모리가 모자란 조합, 73282b9의 v9·qwen-span·pilot-a 등)은 v4에서도 비어 있다.

## Colab

- 만든 세션 두 개, 둘 다 `colab new`가 rc 0으로 끝난 것이고 끝난 뒤 `colab stop`으로 정리했다: `pgv4-np2` T4(19:09:50Z 생성, 22:46:43Z 정리), `pgv4-op` T4(23:47:37Z 생성, 00:50:02Z 정리).
- rc 0이 아닌 요청(우리 세션 없음): L4 `pgv4-np`(18:28Z, 7분 timeout), 그 뒤 L4 요청은 매번 CLI의 `Read timed out`(120초), T4 요청은 대부분 `Allocation refused (precondition failed)`. timeout 뒤에 나타난 세션은 우리 것으로 보지 않기로 했고, 그런 세션은 없었다.
- 우리 것이 아닌 세션(손대지 않음): `ntl-v9`(`gpu-t4-s-usw1b0-3otcefs7ysxe3`, T4, 19:09Z 무렵 사라짐), 이름 없는 T4 `gpu-t4-s-usw1b0-2rfnstp08z9sz`(23:23Z 무렵), 이름 없는 L4 `gpu-l4-s-ft-ass1b0-nrv7xwvtn88s`(23:38Z L4 요청이 `Read timed out`으로 끝난 뒤 23:47Z 목록에 보임, 00:50Z에는 없음). 마지막 것은 우리 요청이 남긴 것일 수 있지만 확인되지 않아 우리 것으로 보지 않았다.
- 그래서 L4 요청을 00:50Z에 멈췄다. L4 요청은 매번 CLI가 120초 뒤 `Read timed out`으로 끝났고, 그 뒤 이름 없는 L4가 나타날 수 있어(v3 기록에도 같은 일이 있다) 공유 계정에 정리할 수 없는 세션을 더 만들지 않으려는 것이다. CLI는 0.7.5이고 0.8.0이 나와 있다(업데이트하지 않았다).
- Drive에는 아무것도 쓰지 않았다. 번들과 학습 결과(`drive-src.tar`)는 VM 디스크로 직접 올렸다.
- 첫 T4(RAM 12 GB)에서는 1.5B 번들 내보내기가 메모리 부족으로 멈췄다(번들 3.4 GB를 올린 뒤 파일 업로드 shim이 4.6 GB를 쥐고 있었다). 그래서 그 VM에서는 로컬 칸만 돌리고, 두 번째 T4에는 1.5B 학습 결과와 검증기만(180 MB) 올려 내보냈다. 서버 CPU에서 따로 내보낸 1.5B도 조각 가중치 sha256이 v3와 같다(`b1c7c56d6d94…`, `runs/noseyparker-traj-eval/v4/export/`, 실행에는 쓰지 않음).
