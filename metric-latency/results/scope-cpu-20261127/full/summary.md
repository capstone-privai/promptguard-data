# 탐지 지연 시간 표 1: 구성별 탐지기 호출 1회 지연 (4 KB, CPU)

| 구성 | F2(v3) | 4KB p50 | 4KB p90 | ML·검증기만 p90 |
|---|---:|---:|---:|---:|
| 프로토타입 (CredSweeper 단독) | 0.843 | 재지 않음 | - | - |
| ML 끔 (기본값) | 0.859 | 재지 않음 | - | - |
| ML 끔 + 검증기 (mmBERT-small) | 0.914 | 재지 않음 | - | - |
| v10 | 0.839 | 재지 않음 | - | - |
| v10 + 검증기 | 0.892 | 재지 않음 | - | - |
| token-span mmbert + 검증기 | 0.918 | 재지 않음 | - | - |
| token-span qwen (causal) + 검증기 | 0.920 | 재지 않음 | - | - |
| token-span mmbert-base + 검증기 † | - | 8452.9 | 13145.2 | 13129.1 |

† 모델이 실패한 호출: token-span mmbert-base + 검증기 100회 중 1회.

- 단위 ms, 백분위는 nearest rank. 호출 하나는 `detector.scan(text, source)` 한 번(프로토타입은 채점기의 CredSweeper 어댑터 `detect`). 구성마다 워밍업 10회(같은 평가 텍스트의 다른 창) 뒤 100회, 호출 앞마다 0.5초를 쉰다. 전부 CPU.
- ML·검증기만: 호출마다 ml-span 어댑터의 `scan_many` 시간과 검증기 `score`(판정) 시간을 바깥에서 감싸 재서 더한 값. 모델이 읽을 것이 없던 호출(단서 줄이 없거나 애매한 후보가 없음)도 그 짧은 시간 그대로 들어간다. 따로 본 값은 아래 표.
- F2: Notion Mosaic-Credential 탐지 성능 표 "참고: F2"(v3)의 390a004 행. 프로토타입은 같은 표의 "1차 프로토타입" 행. "v10 + 검증기"는 그 표에 열이 없어 Notion "탐지 지연 시간 (11-24)" 표 1에 적힌 값(metric-detection/results/creddata-trajectory/summary.md의 390a004 행과 같다). 지연을 잰 시스템은 아래 "조건"의 커밋이다.

## detector.scan 전체 시간

| 구성 | 호출 | p50 | p90 | p95 | p99 | 최대 | 5,000ms 초과 | 탐지기 실패 | fail-closed 합 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 프로토타입 (CredSweeper 단독) | 재지 않음 | - | - | - | - | - | - | - | - |
| ML 끔 (기본값) | 재지 않음 | - | - | - | - | - | - | - | - |
| ML 끔 + 검증기 (mmBERT-small) | 재지 않음 | - | - | - | - | - | - | - | - |
| v10 | 재지 않음 | - | - | - | - | - | - | - | - |
| v10 + 검증기 | 재지 않음 | - | - | - | - | - | - | - | - |
| token-span mmbert + 검증기 | 재지 않음 | - | - | - | - | - | - | - | - |
| token-span qwen (causal) + 검증기 | 재지 않음 | - | - | - | - | - | - | - | - |
| token-span mmbert-base + 검증기 | 100 | 8452.9 | 13145.2 | 14528.7 | 17463.4 | 19286.0 | 95 | 1 | 95 |

- 5,000ms 초과: `PG_DETECTOR_TIMEOUT_MS` 기본값(브리지)을 넘은 호출 수. 탐지기 실패: `detector.scan`이 `ok: false`(`ADAPTER_FAILURE:*` 등)를 돌려주거나 예외로 끝난 호출 수. 둘 다 시스템에서는 DETECTOR_FAILURE로 막힌다(fail-closed). 합은 둘 중 하나라도 해당하는 호출 수. 실패한 호출의 시간도 잰 그대로 백분위에 들어 있다.
- 실패 코드: token-span mmbert-base + 검증기: ADAPTER_FAILURE:verifier 1

## ML·검증기만 걸린 시간

| 구성 | ml-span p50 | ml-span p90 | 모델이 읽은 호출 | 검증기 p50 | 검증기 p90 | 검증기가 판정한 호출 | 합 p50 | 합 p90 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ML 끔 + 검증기 (mmBERT-small) | 재지 않음 | - | - | - | - | - | - | - |
| v10 | 재지 않음 | - | - | - | - | - | - | - |
| v10 + 검증기 | 재지 않음 | - | - | - | - | - | - | - |
| token-span mmbert + 검증기 | 재지 않음 | - | - | - | - | - | - | - |
| token-span qwen (causal) + 검증기 | 재지 않음 | - | - | - | - | - | - | - |
| token-span mmbert-base + 검증기 | 8157.9 | 13113.7 | 100/100 | 0.00 | 509.8 | 23/100 | 8436.6 | 13129.1 |

- ml-span: 앙상블이 부르는 어댑터의 `scan_many` 한 번(단서 줄 고르기, 모델 호출, 결과 정리). 다른 탐지기와 같은 때에 스레드로 돌므로 전체 시간에는 gitleaks 대기와 겹쳐 들어간다. 검증기: 투표 뒤에 따로 도는 `score` 한 번이라 전체 시간에 그대로 더해진다.
- 모델이 읽은 호출 / 검증기가 판정한 호출: 모델이 실제로 돈 호출 수. 나머지는 읽을 것이 없어 바로 끝났다.

## 조건

- 시스템: promptguard-claude-demoV0 `30ac119` (2026-11-26, Merge pull request #35 from capstone-privai/feat/ml-short-values), tree `b270b0cea291`. `detector.json`은 커밋 그대로(sha256 `9e3f439df9aa`)이고 구성은 환경 변수로만 바꿨다. gitleaks 미리 띄우기(`PG_GITLEAKS_PRESPAWN`)는 기본값: None.
- 모델 저장소: promptguard-model `20151cf`. 번들 sha256: verifier-creddata-mmbert-small `27361368e846`, span-creddata-mmbert-base `653b2a196208`.
- 입력: creddata-trajectory 평가 텍스트에서 자른 4096바이트 창 100개(seed 0, 지문 `28a604911d1b`). 모든 구성이 같은 텍스트를 같은 순서로 받는다. 텍스트와 찾은 값은 어디에도 남기지 않는다.
- 구성마다 프로세스 하나. 불러오기와 워밍업은 시간에 넣지 않는다. Mod, HTTP, MCP 브리지는 들어가지 않는다.
- 모델 timeout: ml-span 25.0초; 검증기 4.0초 (detector.json 기본값, `PG_ML_TIMEOUT_SECONDS` 없음).
- ml-span이 읽는 범위: `PG_ML_SCOPE=full` (`cue`: 2,000자 넘는 글은 단서 줄 주변만, `full`: 20,000자까지 통째로. `full`이면 ml-span timeout이 25초가 되고 시스템의 탐지기 대기도 30초가 된다).
- 워밍업에서 모델이 돈 횟수: token-span mmbert-base + 검증기 ml-span 11, 검증기 3.

| 구성 | 환경 변수 |
|---|---|
| 프로토타입 (CredSweeper 단독) | (탐지기 없음: CredSweeper 어댑터) |
| ML 끔 (기본값) | `(없음)` |
| ML 끔 + 검증기 (mmBERT-small) | `(없음)` |
| v10 | `(없음)` |
| v10 + 검증기 | `(없음)` |
| token-span mmbert + 검증기 | `(없음)` |
| token-span qwen (causal) + 검증기 | `(없음)` |
| token-span mmbert-base + 검증기 | `PG_DETECTOR_ENABLE=ml-span PG_ML_CHECKPOINT=models/span-creddata-mmbert-base PG_ML_DEVICE=cpu PG_ML_SCOPE=full PG_DETECTOR_CANDIDATE_POLICY=verifier PG_VERIFIER_BUNDLE=models/verifier-creddata-mmbert-small PG_VERIFIER_DEVICE=cpu` |

## 기계

- CPU Neoverse-N1 (aarch64), 코어 4개(논리 4개), 메모리 23.4 GB, GPU 없음
- OS Linux-6.17.0-1018-oracle-aarch64-with-glibc2.39
- Python 3.12.3, torch 2.14.1+cpu(스레드 4), transformers 4.57.6, gitleaks 8.30.1, CredSweeper 1.19.0
- 측정 2026-11-27T01:19:40 ~ 2026-11-27T01:37:10, 한 번의 실행. 구성 시작→끝의 1분 load average: token-span mmbert-base + 검증기 2.61→4.34.
