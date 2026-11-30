# 탐지 지연 시간 표 1: 구성별 탐지기 호출 1회 지연 (4 KB, CPU)

| 구성 | F2(v3) | 4KB p50 | 4KB p90 | ML·검증기만 p90 |
|---|---:|---:|---:|---:|
| 프로토타입 (CredSweeper 단독) | 0.843 | 6.00 | 8.90 | - |
| ML 끔 (기본값) | 0.859 | 77.2 | 89.3 | - |
| ML 끔 + 검증기 (mmBERT-small) | 0.914 | 80.1 | 1170.3 | 1083.0 |
| v10 | 0.839 | 761.0 | 2416.6 | 2400.7 |
| v10 + 검증기 | 0.892 | 836.3 | 2797.7 | 2782.7 |
| token-span mmbert + 검증기 † | 0.918 | 825.2 | 2845.0 | 2830.6 |
| token-span qwen (causal) + 검증기 † | 0.920 | 3231.9 | 6241.1 | 6220.9 |

† 모델이 실패(`ADAPTER_FAILURE:ml-span`·`verifier`, 시스템에서는 fail-closed로 막힘)한 호출이 있다: token-span mmbert + 검증기 200회 중 1회; token-span qwen (causal) + 검증기 200회 중 68회. timeout을 60초로 늘린 참고 행에서는 실패가 0회이므로 timeout으로 끊긴 것이다. 끊긴 호출은 timeout까지의 시간만 들어가, 이 행의 값은 모델이 끝까지 돌 때보다 짧다.

참고: 모델이 실패한 구성을 timeout만 늘려 같은 실행에서 다시 잰 값(같은 텍스트).

| 구성 | F2(v3) | 4KB p50 | 4KB p90 | ML·검증기만 p90 |
|---|---:|---:|---:|---:|
| token-span mmbert + 검증기 (`PG_ML_TIMEOUT_SECONDS=60`) | 0.918 | 840.4 | 2800.0 | 2764.1 |
| token-span qwen (causal) + 검증기 (`PG_ML_TIMEOUT_SECONDS=60`) | 0.920 | 2501.5 | 8002.3 | 7987.7 |

- 단위 ms, 백분위는 nearest rank. 호출 하나는 `detector.scan(text, source)` 한 번(프로토타입은 채점기의 CredSweeper 어댑터 `detect`). 구성마다 워밍업 20회(같은 평가 텍스트의 다른 창) 뒤 200회, 호출 앞마다 0.5초를 쉰다. 전부 CPU.
- ML·검증기만: 호출마다 ml-span 어댑터의 `scan_many` 시간과 검증기 `score`(판정) 시간을 바깥에서 감싸 재서 더한 값. 모델이 읽을 것이 없던 호출(단서 줄이 없거나 애매한 후보가 없음)도 그 짧은 시간 그대로 들어간다. 따로 본 값은 아래 표.
- F2: Notion Mosaic-Credential 탐지 성능 표 "참고: F2"(v3)의 390a004 행. 프로토타입은 같은 표의 "1차 프로토타입" 행. "v10 + 검증기"는 그 표에 열이 없어 Notion "탐지 지연 시간 (11-24)" 표 1에 적힌 값(metric-detection/results/creddata-trajectory/summary.md의 390a004 행과 같다). 지연을 잰 시스템은 아래 "조건"의 커밋이다.

## detector.scan 전체 시간

| 구성 | 호출 | p50 | p90 | p95 | p99 | 최대 | 5,000ms 초과 | 탐지기 실패 | fail-closed 합 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 프로토타입 (CredSweeper 단독) | 200 | 6.00 | 8.90 | 13.9 | 344.0 | 633.0 | 0 | 0 | 0 |
| ML 끔 (기본값) | 200 | 77.2 | 89.3 | 97.9 | 375.8 | 658.6 | 0 | 0 | 0 |
| ML 끔 + 검증기 (mmBERT-small) | 200 | 80.1 | 1170.3 | 1796.7 | 2700.0 | 2985.6 | 0 | 0 | 0 |
| v10 | 200 | 761.0 | 2416.6 | 2700.8 | 3160.1 | 3581.5 | 0 | 0 | 0 |
| v10 + 검증기 | 200 | 836.3 | 2797.7 | 3321.3 | 3743.4 | 3916.0 | 0 | 0 | 0 |
| token-span mmbert + 검증기 | 200 | 825.2 | 2845.0 | 3196.5 | 3527.7 | 5114.1 | 1 | 1 | 1 |
| token-span qwen (causal) + 검증기 | 200 | 3231.9 | 6241.1 | 7242.9 | 8027.0 | 10112.2 | 37 | 68 | 71 |
| token-span mmbert + 검증기 (`PG_ML_TIMEOUT_SECONDS=60`) | 200 | 840.4 | 2800.0 | 3221.7 | 4324.5 | 4672.7 | 0 | 0 | 0 |
| token-span qwen (causal) + 검증기 (`PG_ML_TIMEOUT_SECONDS=60`) | 200 | 2501.5 | 8002.3 | 9994.7 | 11868.7 | 18678.5 | 55 | 0 | 55 |

- 5,000ms 초과: `PG_DETECTOR_TIMEOUT_MS` 기본값(브리지)을 넘은 호출 수. 탐지기 실패: `detector.scan`이 `ok: false`(`ADAPTER_FAILURE:*` 등)를 돌려주거나 예외로 끝난 호출 수. 둘 다 시스템에서는 DETECTOR_FAILURE로 막힌다(fail-closed). 합은 둘 중 하나라도 해당하는 호출 수. 실패한 호출의 시간도 잰 그대로 백분위에 들어 있다.
- 실패 코드: token-span mmbert + 검증기: ADAPTER_FAILURE:ml-span 1; token-span qwen (causal) + 검증기: ADAPTER_FAILURE:ml-span 67, ADAPTER_FAILURE:ml-span;ADAPTER_FAILURE:verifier 1

## ML·검증기만 걸린 시간

| 구성 | ml-span p50 | ml-span p90 | 모델이 읽은 호출 | 검증기 p50 | 검증기 p90 | 검증기가 판정한 호출 | 합 p50 | 합 p90 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ML 끔 + 검증기 (mmBERT-small) | - | - | - | 0.00 | 1083.0 | 71/200 | 0.00 | 1083.0 |
| v10 | 747.6 | 2400.7 | 163/200 | - | - | - | 747.6 | 2400.7 |
| v10 + 검증기 | 779.6 | 2410.5 | 163/200 | 0.00 | 638.9 | 61/200 | 823.0 | 2782.7 |
| token-span mmbert + 검증기 | 731.5 | 2386.3 | 163/200 | 0.00 | 704.3 | 62/200 | 814.6 | 2830.6 |
| token-span qwen (causal) + 검증기 | 3213.2 | 4305.0 | 163/200 | 0.00 | 1637.4 | 62/200 | 3219.4 | 6220.9 |
| token-span mmbert + 검증기 (`PG_ML_TIMEOUT_SECONDS=60`) | 736.6 | 2440.7 | 163/200 | 0.00 | 753.2 | 62/200 | 827.1 | 2764.1 |
| token-span qwen (causal) + 검증기 (`PG_ML_TIMEOUT_SECONDS=60`) | 2280.3 | 7714.0 | 163/200 | 0.00 | 684.8 | 59/200 | 2489.9 | 7987.7 |

- ml-span: 앙상블이 부르는 어댑터의 `scan_many` 한 번(단서 줄 고르기, 모델 호출, 결과 정리). 다른 탐지기와 같은 때에 스레드로 돌므로 전체 시간에는 gitleaks 대기와 겹쳐 들어간다. 검증기: 투표 뒤에 따로 도는 `score` 한 번이라 전체 시간에 그대로 더해진다.
- 모델이 읽은 호출 / 검증기가 판정한 호출: 모델이 실제로 돈 호출 수. 나머지는 읽을 것이 없어 바로 끝났다.

## 조건

- 시스템: promptguard-claude-demoV0 `7dba99d` (2026-11-24, perf(gitleaks): size sweep (a) on and off re-measured on AC power), tree `0f507faca4db`. `detector.json`은 커밋 그대로(sha256 `8932a0b3a3e0`)이고 구성은 환경 변수로만 바꿨다. gitleaks 미리 띄우기(`PG_GITLEAKS_PRESPAWN`)는 기본값: on.
- 데모 저장소 origin/main은 측정 시점(2026-11-25)에 73282b9이고 PR #33·#34는 병합 전이었다. 잰 커밋 7dba99d는 PR #34(perf/gitleaks-prespawn)의 head로, main 73282b9 위에 #33과 #34의 커밋만 있어서 두 PR을 병합한 main과 tree가 같다(git merge-tree 73282b9 7dba99d = 0f507faca4db).
- 모델 저장소: promptguard-model `20151cf`. 번들 sha256: verifier-creddata-mmbert-small `27361368e846`, span-detector-v10 `027fd9f24ed7`, token-span-creddata-mmbert `75373e30b8cb`, token-span-creddata-qwen `e2400a76d5d0`.
- 입력: creddata-trajectory 평가 텍스트에서 자른 4096바이트 창 200개(seed 0, 지문 `2deb85251b11`). 모든 구성이 같은 텍스트를 같은 순서로 받는다. 텍스트와 찾은 값은 어디에도 남기지 않는다.
- 구성마다 프로세스 하나. 불러오기와 워밍업은 시간에 넣지 않는다. Mod, HTTP, MCP 브리지는 들어가지 않는다.
- 모델 timeout: 검증기 4.0초; ml-span 4.0초 (detector.json 기본값, `PG_ML_TIMEOUT_SECONDS` 없음). 참고 행만 `PG_ML_TIMEOUT_SECONDS`를 주었고, 그 값은 ml-span과 검증기 둘 다에 적용된다.
- 워밍업에서 모델이 돈 횟수: ML 끔 + 검증기 (mmBERT-small) 검증기 12; v10 ml-span 20; v10 + 검증기 ml-span 20, 검증기 12; token-span mmbert + 검증기 ml-span 20, 검증기 10; token-span qwen (causal) + 검증기 ml-span 20, 검증기 11; token-span mmbert + 검증기 (`PG_ML_TIMEOUT_SECONDS=60`) ml-span 20, 검증기 10; token-span qwen (causal) + 검증기 (`PG_ML_TIMEOUT_SECONDS=60`) ml-span 20, 검증기 10.

| 구성 | 환경 변수 |
|---|---|
| 프로토타입 (CredSweeper 단독) | (탐지기 없음: CredSweeper 어댑터) |
| ML 끔 (기본값) | `(없음)` |
| ML 끔 + 검증기 (mmBERT-small) | `PG_DETECTOR_CANDIDATE_POLICY=verifier PG_VERIFIER_BUNDLE=models/verifier-creddata-mmbert-small PG_VERIFIER_DEVICE=cpu` |
| v10 | `PG_DETECTOR_ENABLE=ml-span PG_ML_CHECKPOINT=models/span-detector-v10 PG_ML_DEVICE=cpu` |
| v10 + 검증기 | `PG_DETECTOR_ENABLE=ml-span PG_ML_CHECKPOINT=models/span-detector-v10 PG_ML_DEVICE=cpu PG_DETECTOR_CANDIDATE_POLICY=verifier PG_VERIFIER_BUNDLE=models/verifier-creddata-mmbert-small PG_VERIFIER_DEVICE=cpu` |
| token-span mmbert + 검증기 | `PG_DETECTOR_ENABLE=ml-span PG_ML_CHECKPOINT=…/token-span-creddata-mmbert PG_ML_DEVICE=cpu PG_DETECTOR_CANDIDATE_POLICY=verifier PG_VERIFIER_BUNDLE=models/verifier-creddata-mmbert-small PG_VERIFIER_DEVICE=cpu` |
| token-span qwen (causal) + 검증기 | `PG_DETECTOR_ENABLE=ml-span PG_ML_CHECKPOINT=…/token-span-creddata-qwen PG_ML_DEVICE=cpu PG_DETECTOR_CANDIDATE_POLICY=verifier PG_VERIFIER_BUNDLE=models/verifier-creddata-mmbert-small PG_VERIFIER_DEVICE=cpu` |
| token-span mmbert + 검증기 (`PG_ML_TIMEOUT_SECONDS=60`) | `PG_DETECTOR_ENABLE=ml-span PG_ML_CHECKPOINT=…/token-span-creddata-mmbert PG_ML_DEVICE=cpu PG_DETECTOR_CANDIDATE_POLICY=verifier PG_VERIFIER_BUNDLE=models/verifier-creddata-mmbert-small PG_VERIFIER_DEVICE=cpu PG_ML_TIMEOUT_SECONDS=60` |
| token-span qwen (causal) + 검증기 (`PG_ML_TIMEOUT_SECONDS=60`) | `PG_DETECTOR_ENABLE=ml-span PG_ML_CHECKPOINT=…/token-span-creddata-qwen PG_ML_DEVICE=cpu PG_DETECTOR_CANDIDATE_POLICY=verifier PG_VERIFIER_BUNDLE=models/verifier-creddata-mmbert-small PG_VERIFIER_DEVICE=cpu PG_ML_TIMEOUT_SECONDS=60` |

## 기계

- CPU Neoverse-N1 (aarch64), 코어 4개(논리 4개), 메모리 23.4 GB, GPU 없음
- OS Linux-6.17.0-1018-oracle-aarch64-with-glibc2.39
- Python 3.12.3, torch 2.14.1+cpu(스레드 4), transformers 4.57.6, gitleaks 8.30.1, CredSweeper 1.19.0
- 측정 2026-11-25T12:55:25 ~ 2026-11-25T13:57:26, 한 번의 실행. 구성 시작→끝의 1분 load average: 프로토타입 (CredSweeper 단독) 1.51→1.07; ML 끔 (기본값) 1.07→1.71; ML 끔 + 검증기 (mmBERT-small) 1.71→2.59; v10 2.46→1.79; v10 + 검증기 1.73→1.77; token-span mmbert + 검증기 1.77→2.50; token-span qwen (causal) + 검증기 2.38→3.37; token-span mmbert + 검증기 (`PG_ML_TIMEOUT_SECONDS=60`) 3.42→2.27; token-span qwen (causal) + 검증기 (`PG_ML_TIMEOUT_SECONDS=60`) 2.17→3.13.
