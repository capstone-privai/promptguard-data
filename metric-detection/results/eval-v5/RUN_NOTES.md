# 평가 데이터 v5: 실행 조건 (2026-11-30~12-01)

v5 = v4(CredData-trajectory test + Nosey Parker trajectory test, 정답 span 2,053개) + InfraConfig-trajectory test(infra-config, 세션 1,064개, item 17,155개, 채점 정답 span 1,938개). v4 표에 있는 칸은 infra-config에서만 새로 재고 v4 개수에 더했다. 새 마지막 행 5013f28은 v4 개수가 없어서 칸마다 세 세트를 모두 쟀다. 칸마다 세트의 개수를 더한 뒤 지표를 다시 계산했다. 다시 만들 때는 `python3 metric-detection/scripts/eval_v5_combine.py`를 쓴다. 온프레미스 모델(Qwen 1.5B/7B/14B span 모델과 검증기)은 사용자 결정으로 v5에서 뺐다. v5에는 로컬 표만 있다.

| 세트 | sessions sha256 | gold sha256 | item | 채점 정답 span |
|---|---|---|---:|---:|
| infra-config (`runs/infra-config-traj-eval/data/`, handoff v1 test split) | `a3a8ed884552161b…` | `d01465e934c9d9da…` | 17,155 | 1,938 (handoff 정답 2,190개 중 tool_input 252개는 채점 대상이 아님) |
| CredData-trajectory (`metric-detection/data_test`, v3 파일) | `2c856d91c0aa8cde…` | `26816234764107ae…` | 7,844 | 1,893 |
| nosey-traj (`runs/noseyparker-traj-eval/data/`) | `e67b5accf0897f26…` | `da1252aa59078438…` | 2,061 | 160 |

## 합치는 방법

- v4와 같은 식이다. recall = (exact + over) / gold, precision = masked_gold_chars / masked_chars, F2 = 5PR/(4P+R), 못 찾은 정답 = partial + missed다. 개수(exact, over, partial, missed, edits, 가린 글자 등)는 더하고, 세트별 지표의 평균은 쓰지 않는다.
- v4 칸(424df6a … 73282b9) = v4 개수(`eval-v4/summary.csv`) + 그 칸의 infra-config 개수.
- 5013f28 칸 = CredData-trajectory + nosey-traj + infra-config 개수.
- `eval_v5_combine.py`는 매번 v4 csv의 지표를 v4 개수로 다시 계산해 v4 값이 재현되는지 확인한다. 이번 실행에서도 모두 재현됐다.
- csv의 `nosey_*`와 `infra_*` 열은 세트 하나만의 값이다.
- 세트별 표: `per-set/{infra,creddata,nosey}.csv`는 각 세트에서 `creddata_matrix.py report`가 쓴 `out/summary.csv`의 사본이다.
- `prototype`과 `gitleaks` 행은 v4 행에 infra-config의 기준선 실행을 더한 값이다.
  - prototype은 `evaluate.py run --system credsweeper --ml off`다.
  - gitleaks는 8.30.1 단독, 기본 설정이다. `run_gitleaks.py`로 찾고 `evaluate.py run --system gitleaks`로 채점했다.

## 실행 환경

모든 칸을 한 머신에서 돌리고 같은 머신에서 채점했다. 그래서 `rescore`는 하지 않았다. Colab, Drive, Oracle 서버는 쓰지 않았다(준비 단계는 아래 "준비" 참고).

- 머신: Windows의 WSL2(커널 6.18.58.1-microsoft-standard-WSL2, Ubuntu 26.04.1), Intel i9-12900K(24 스레드), WSL 메모리 23 GB, NVIDIA GeForce RTX 3060 12 GB, 드라이버 610.60(CUDA UMD 13.3, `nvidia-smi`는 `/usr/lib/wsl/lib/nvidia-smi`).
- Python env(`runs/e2e-20261106/env`, 행렬의 `MATRIX_PYTHON`):
  - Python 3.12.16(uv 0.13.6).
  - 패키지는 Oracle 서버가 채점에 쓴 env의 pip freeze와 같다. torch만 다르다.
  - **torch 2.14.1+cu130**(CUDA 13.0, cuDNN 9.24). v3/v4의 Colab과 같은 빌드이고, 이 드라이버에서 그대로 돌았다.
  - transformers 4.57.6, peft 0.21.2, credsweeper 1.19.0, tokenizers 0.22.2, safetensors 0.8.0, numpy 2.5.4. torchao는 없다.
  - 모델 저장소는 editable로 설치했다(`privai-credential-model`, 20151cf).
  - 행렬 실행기(`creddata_matrix.py`, `check_cell.py`)는 시스템 python3 3.14.4로 돌았다(표준 라이브러리만 씀). 칸의 shard 프로세스는 위 env를 쓴다.
- 도구:
  - gitleaks 8.30.1(release tarball, sha256 `551f6fc8…`, 릴리스 checksums와 일치).
  - Node v22.23.1(tarball sha256 `9749e988…`).
  - git-lfs 3.8.1.
  - 모두 `~/.local`에 설치했다.
- 채점 코드와 데이터:
  - 칸의 `benchmark.code`는 `b01cb8a29e6803c4…`다.
  - benchmark fingerprint는 CredData-trajectory `e5e7fcb8e943…`, nosey-traj `30b1667b9312…`다. v3/v4의 73282b9 칸과 같다. 즉 같은 세션, 같은 정답, 같은 채점 코드, 같은 gitleaks다.
  - infra-config는 `9ddaa4d9da07…`다.
  - 모든 칸 summary.json에 gitleaks 8.30.1과 Node v22.23.1이 남아 있다.
- 시스템 저장소: promptguard-claude-demoV0. `cells.tsv`의 11개 커밋을 fetch 뒤 확인했고, 체크아웃은 바꾸지 않았다. 칸마다 `git archive`한 사본의 detector.json만 고쳤다(v3/v4와 같다). `PG_*` 환경 변수는 지웠다.
- 모델 저장소: promptguard-model을 `20151cf`(v3/v4와 같음)에 detached로 두고, 아래 11개 모델만 LFS pull했다. 가중치 sha256은 v3/v4 표(`model_weights_20151cf.sha256`)와 모두 같다.
  - 모델: span-detector-v9, qwen-span-v2/v3, span-detector-v10, span-pilot-step0-{a,b}-seed{110,112}, span-pilot-step0-bv10-seed112, span-creddata-mmbert-base, verifier-creddata-mmbert-small.
  - qwen-span-v2/v3의 기반 모델 `Qwen/Qwen2.5-Coder-0.5B-Instruct`는 번들이 고정한 revision(`ea3f2471…`)으로 미리 받았다.
- 번들(`runs/eval-v5/bundles/`, 가중치 sha256):

  | 번들 | sha256 |
  |---|---|
  | token-span-creddata-mmbert | `75373e30…` |
  | token-span-creddata-qwen | `e2400a76…` |
  | token-span-creddata-qwen-bidir | `1672e1f3…` |
  | verifier-creddata-mmbert-small | `27361368…` |
  | verifier-traj-combined-mmbert-small | `920e57df…` |
  | span-traj-combined-mmbert-base | `809d7376…` |

  앞의 다섯 개는 v3/v4와 같다.

## 칸과 실행

- 칸 목록: `runs/eval-v5/cells.tsv`. 실행한 칸은 155개다(CPU 13, GPU 142).
  - v4 칸의 infra-config가 71(`ML 끔` 11, ML과 검증기 60)개다.
  - 5013f28 칸은 세 세트에 걸쳐 82(구성 28개 × 3세트 − 다시 쓴 2칸)개다. CredData-trajectory와 nosey-traj의 `ML 끔`(5013f28)은 v3/v4 결과를 다시 썼다. 같은 세션과 정답이고 benchmark fingerprint가 같으며, `check_cell.py`가 VALID다.
- 실행기: `runs/eval-v5/queue_wsl.py`, detached로 실행했고 중단 뒤 이어서 돈다.
  - 칸마다 `runs/eval-v5/claims/<cell_id>/`(started, finished, lane, jobs, status)를 남긴다.
  - `check_cell.py`가 VALID라고 할 때만 done이다.
  - 자원 기록은 `runs/eval-v5/wsl/resources.log`, 결정 기록은 `runs/eval-v5/wsl/decisions.md`에 있다.
- lane:
  - CPU lane: `ML 끔`과 기준선, `--jobs 6`.
  - GPU lane: `--device cuda`, 처음에는 `--jobs 2`였다. creddata 5013f28 v10을 `--jobs 3`으로 다시 돌려 비교했다. 채점한 item 5,235개의 detector 결과(값 HMAC과 지연 시간 제외)와 개수가 모두 같고 실패가 0이어서, 그 뒤로는 `--jobs 3`으로 돌렸다.
  - 사용자 결정(14:48)으로 같은 머신에 GPU lane을 하나 더 두었다(`gpu2`). 두 칸의 VRAM 합이 11 GB를 넘지 않게 짝을 골랐고, `--jobs 1`로 혼자 도는 칸이 있을 때는 다른 lane이 쉬었다.
  - 순서: gitleaks 캐시를 채우는 칸(infra `424df6a` `ML 끔`)을 먼저 돌리고, 그다음 priority 1, 그다음 2.
- 5013f28은 gitleaks를 미리 띄워 두는 방식(PG_GITLEAKS_PRESPAWN, 기본값 켜짐)이라 공유 gitleaks 캐시를 지나지 않는다. 그래서 5013f28 칸은 캐시 덕을 보지 못한다.
  - infra 칸 하나에 약 23~25분이 걸렸다. 같은 칸이 앞 커밋에서는 3~4분이다.
  - CredData-trajectory는 약 9분, nosey-traj는 약 3분이다.
- 시간:
  - 2026-11-30 04:10 KST부터 2026-12-01 02:13 KST(약 22시간)까지 걸렸다.
  - GPU 칸 실행 시간의 합은 23.6(기록에 쓴 시도만; 버린 시도와 `--jobs 3` 비교 실행이 약 2시간 더) 시간이다(두 lane이 겹친 시간 포함). CPU 칸은 약 25분이다.
  - 10:30~13:47 KST에는 실행기가 멈춰 있었다. qwen-span 칸을 바꾸려고 세웠는데, 재시작을 기다리던 명령이 자기 자신을 기다렸다. 이 때문에 결과가 달라진 칸은 없다.

## detector 실패, 재시도, 비어 있는 칸

- 결과: 155칸 모두 `check_cell.py` VALID. 실패로 남은 칸과 비어 있는 칸은 없다. 다시 돌린 칸(버린 시도는 `runs/eval-v5/wsl/failed-attempts/`):
  - infra 390a004 qwen-span-v2, qwen-span-v3: `--jobs 3` → 혼자 `--jobs 1`(아래 qwen-span). 같은 모델의 +verifier 두 칸은 처음부터 혼자 `--jobs 1`.
  - infra d7072b4 v10: `--jobs 3`과 혼자 `--jobs 1` 모두 gitleaks 어댑터 실패 4개(아래, 허용 규칙을 고친 뒤 `--jobs 1` 결과를 씀).
  - infra 5013f28 pilot-bv10-seed112+vtraj-combined(4개)와 mmbert-traj+vtraj-combined(5개): 두 lane이 함께 5013f28 칸을 돌리던 22:45 무렵(다른 사용자의 24 vCPU VM도 돌던 때) 미리 띄운 gitleaks가 10초 timeout(latency 10.2–10.5초)으로 `ADAPTER_FAILURE:gitleaks`(2개는 ml-span도)를 냈다. 두 칸의 실패 item은 서로 다르고 같은 item이 다른 칸에서는 0.33초쯤 걸려, 부하 때문이다. pilot-bv10-seed112+vtraj-combined는 혼자 `--jobs 1`로, mmbert-traj+vtraj-combined는 (사용자가 "병렬로 최대한 빨리"를 지시한 뒤) `--jobs 3`, 다른 lane과 함께 다시 돌려 둘 다 실패 0이다. 그 뒤 재시도는 혼자 `--jobs 3`으로 바꿨다(다시 쓰이지는 않았다).
  - 이 일로 두 lane이 동시에 "혼자 재시도"를 기다리다 서로 막혔다(22:48–23:16, 실행기 수정 뒤 재시작). 결과에는 영향이 없다.

- 옛 커밋의 gitleaks 어댑터: 424df6a, d7072b4, ca858be, ff87b4c는 infra-config의 item 4개에서 `ADAPTER_FAILURE:gitleaks`가 난다. 모든 칸에서 같은 4개다.
  - 424df6a와 d7072b4의 Mod는 그 item을 그대로 보낸다(failed_open 4). ca858be와 ff87b4c의 Mod는 차단한다(blocked 4).
  - v3/v4의 nosey-traj와 CredData에서 같은 커밋이 보인 것과 같은 양상이다.
  - `check_cell.py`는 처음에 이 실패를 `ML 끔` 칸에서만 허용했다. v4에도 이 커밋들의 v10 칸에 같은 실패가 있다(adapter_failure_items: d7072b4 v10 16, ca858be v10 4, ff87b4c v10 4).
  - 그래서 "이 네 커밋은 모든 오류가 `ADAPTER_FAILURE:gitleaks`일 때 어느 칸이든 허용"으로 고쳤다. 그 전에 infra d7072b4 v10은 `--jobs 3`과 혼자 `--jobs 1`에서 모두 같은 4개로 실패 판정을 받았고, 고친 규칙으로 done(`--jobs 1` 결과)이 됐다.
- qwen-span-v2/v3(390a004, ml-qwen, timeout 25초): v3/v4에서도 실패가 있던 칸이다(`ADAPTER_FAILURE:ml-qwen`, Mod가 차단).
  - infra-config에서 `--jobs 3`으로 돌리자 v2는 47개, v3는 29개가 실패했다. 그중 27개와 17개가 25초 timeout이었다.
  - timeout은 GPU를 나눠 쓴 탓일 수 있다. 그래서 timeout 규칙대로 네 칸(v2, v3, 각각 +verifier)을 혼자 `--jobs 1`로 다시 돌렸다.
  - 그 결과 timeout은 0개가 됐다. 남은 실패는 모두 다른 `RuntimeError`였다: v2 41개, v3 27개, v2+verifier 41개, v3+verifier 27개. 표에는 `--jobs 1` 결과를 썼다.
  - `--jobs 3` 결과는 `runs/eval-v5/wsl/failed-attempts/`에 남겨 두었다.
- 그 밖의 ML 칸은 detector 실패가 0이다. 4초 ml-span timeout도 GPU에서는 한 번도 없었다.
- 비어 있는 칸과 뺀 열:
  - `B+v10 mmBERT-base seed112`(390a004, ±verifier): 번들이 Drive에만 있어 v4에서 비어 있었다. 2026-11-30 사용자 결정으로 더 쓰지 않는다. 그래서 v5 표에서 열을 뺐다(`creddata_matrix.py`의 `V5_DROPPED`, `MATRIX_V5`일 때만).
  - v4에서 비어 있던 73282b9 칸(v9, qwen-span, pilot-a 등)은 v5에서도 행렬에 없다.

## 5013f28 행

- 5013f28은 promptguard-claude-demoV0의 main이다(2026-11-27, #33/#34 성능, #35 `PG_ML_SHORT_VALUES` 기본값 `strong`). v5의 새 마지막 행이다.
- 설정은 커밋 그대로다. detector.json은 ML 어댑터와 검증기만 고쳤다.
- 칸은 이렇다:
  - v4 표에서 73282b9가 가진 열: `ML 끔`과 span 모델 8개.
  - 그 각각에 검증기를 붙인 칸. v10에는 붙이지 않는다.
  - `+verifier v5` 열.
  - v5 span 모델 열(아래).
- `ML 끔`은 73282b9와 세 세트 모두 개수가 같다.

## v5에서 학습한 모델

- 검증기 `verifier-traj-combined-mmbert-small`(promptguard-model origin/main `ce4ccd3`, Trajectory-train-combined v1): 행렬 키는 `vtraj-combined`, 열 이름은 `+verifier v5`다. 5013f28에서 `ML 끔`과 span 모델 8개에 붙였다.
- 검증기는 사용자 결정(2026-11-30)으로 RUNBOOK대로 두었다. `+verifier`는 v4와 같은 `verifier-creddata-mmbert-small`이고, `+verifier v5`는 위 검증기다. mmBERT-base 검증기(`verifier-creddata-np-mmbert-base`)는 쓰지 않았다.
- span 모델 `span-traj-combined-mmbert-base`: 행렬 키는 `mmbert-base-tc`, 열 이름은 `token-span mmbert-base v5`다.
  - mmBERT-base를 Trajectory-train-combined v1로 4 epoch 학습했다.
  - threshold 0.9033이다. validation exact-span F2는 0.8681이다(tp 1851, fp 446, fn 240, validation 10,587행).
  - 모델 저장소에는 없다(LFS 한도). Drive `My Drive/promptguard-runs/publish-tc/span-traj-combined-mmbert-base.tar`(수정 2026-11-28 11:39)에만 있다.
  - 2026-11-30에 Oracle 세션이 받아 이 머신에 넘겼다. tar sha256은 `10310bea6da37f83…`, model.safetensors sha256은 `809d7376a4144570…`이다.
  - 형식은 `models/span-creddata-mmbert-base`와 같다(ml-span-bundle-v1).
  - 5013f28에만 칸이 있다: 단독, +verifier, +verifier v5를 세 세트에 걸쳐 돌려 9칸이다. 행렬에는 명목 공개 시각 2026-11-27 00:00과 SINCE=5013f28로 들어간다.
  - `MATRIX_V5` 없이 돌리면 v3/v4 목록은 바뀌지 않는다(`runs/eval-v5/wsl/plan-*-tc.*.txt`로 확인).

## 결과 (요약)

v5 표는 `summary.{csv,md}`(101칸: 프로토타입, gitleaks, v4 칸 71, 5013f28 28). 세트별 값은 csv의 `nosey_*`, `infra_*`와 `per-set/*.csv`.

- 기준선: 프로토타입(CredSweeper만) F2 0.800(R 0.788, P 0.854; infra 0.738), gitleaks 단독 0.442(R 0.389, P 0.984; infra 0.509). `ML 끔`(73282b9 = 5013f28) 0.802(R 0.802, P 0.800; infra 0.703).
- infra-config는 v4 두 세트보다 어렵다. v4 칸은 infra를 더하면 F2가 모두 내려간다(예: 73282b9 mmbert-base +verifier 0.922 → 0.842). 73282b9의 최고 칸은 v5에서 pilot-b-seed112 +verifier 0.876(infra 0.838)이다.
- 5013f28은 같은 구성의 73282b9보다 F2가 −0.001~+0.011 다르다(v10만 −0.001, 나머지는 같거나 높다)(recall이 오르고 precision은 거의 같다; #35 `PG_ML_SHORT_VALUES` `strong`). `ML 끔`은 세 세트 모두 개수가 같다.
- `+verifier v5`(traj-combined 검증기)는 같은 span 모델의 `+verifier`(creddata 검증기)보다 F2가 0~+0.007 높다.
- v5 span 모델 `token-span mmbert-base v5`가 가장 좋다: 단독 0.926, +verifier 0.951, +verifier v5 0.951(R 0.968, P 0.889). infra만 보면 0.964–0.967이고 다른 모델은 0.70–0.84다. v4 두 세트(CredData + nosey)만 보면 기존 mmbert-base보다 조금 낮다(단독 0.871 vs 0.883, +verifier 0.927 vs 0.940, +verifier v5 0.926 vs 0.942): 차이는 infra-config에서 온다. 이 모델과 `+verifier v5` 검증기의 학습 데이터 Trajectory-train-combined v1은 CredData, NoseyParker와 함께 infra-config 궤적의 train 분할을 포함한다(test는 hold-out; promptguard-model `docs/ml_span/TRAJ_COMBINED.md`). 그 밖의 모델과 `+verifier` 검증기는 infra-config를 학습에 쓰지 않았으므로, infra-config 열의 비교는 이 점을 감안해야 한다.

| 열(구성) | 73282b9 v4 | 73282b9 v5 | 5013f28 v5 | 5013f28 infra만 | 5013f28 R / P (v5) |
|---|---:|---:|---:|---:|---:|
| ML 끔 | 0.863 | 0.802 | 0.802 | 0.703 | 0.802 / 0.800 |
| ML 끔 +verifier | 0.913 | 0.817 | 0.817 | 0.699 | 0.795 / 0.918 |
| ML 끔 +verifier v5 | - | - | 0.821 | 0.705 | 0.800 / 0.919 |
| span-detector-v10 | 0.843 | 0.853 | 0.852 | 0.837 | 0.908 / 0.685 |
| pilot-b-seed112 | 0.850 | 0.856 | 0.862 | 0.838 | 0.894 / 0.754 |
| pilot-b-seed112 +verifier | 0.900 | 0.876 | 0.882 | 0.838 | 0.889 / 0.853 |
| pilot-b-seed112 +verifier v5 | - | - | 0.884 | 0.841 | 0.893 / 0.852 |
| token-span mmbert-base | 0.866 | 0.825 | 0.835 | 0.749 | 0.847 / 0.790 |
| token-span mmbert-base +verifier | 0.922 | 0.842 | 0.853 | 0.742 | 0.841 / 0.902 |
| token-span mmbert-base +verifier v5 | - | - | 0.857 | 0.750 | 0.846 / 0.903 |
| token-span mmbert-base v5 | - | - | 0.926 | 0.964 | 0.969 / 0.788 |
| token-span mmbert-base v5 +verifier | - | - | 0.951 | 0.966 | 0.968 / 0.889 |
| token-span mmbert-base v5 +verifier v5 | - | - | 0.951 | 0.967 | 0.968 / 0.889 |

(F2. "73282b9 v4"는 v4 표의 값(CredData + nosey), 나머지는 세 세트의 합. 모든 열은 `summary.md`.)


## 준비 (Oracle 서버, 2026-11-30)

- 5013f28을 v5에 넣은 것은 사용자 결정이다.
  - 25개 구성을 세 세트에 모두 돌린다.
  - `+verifier v5` 8칸은 73282b9에서 5013f28로 옮겼다. 73282b9는 v4 칸과 infra-config만 남는다.
  - 코드: `creddata_matrix.py`(`V5_LATEST*`, `MATRIX_V5=1`일 때만), `eval_v5_combine.py`, `make_cells.py`, RUNBOOK.
- 다시 쓴 결과: CredData-trajectory와 nosey-traj의 5013f28 `ML 끔`(2026-11-26 v3/v4 실행).
  - benchmark fingerprint가 73282b9의 것과 같다.
  - 환경 변수가 없고, 커밋 자신의 Mod로 채점했으며, detector 실패가 0이다.
- 다시 쓰지 않은 결과: v3의 5013f28 `base+vmmbert-small`. 결과 폴더가 남아 있지 않아 다시 돌렸다.
- 준비 단계의 RUNBOOK(`runs/eval-v5/RUNBOOK.md`)은 Colab T4와 Oracle CPU로 나눠 돌리는 계획이었다. 실제로는 모든 칸을 이 WSL 머신에서 돌렸다.
