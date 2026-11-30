# CredData-trajectory test 행렬: 실행 조건 (2026-11-17, v3 2026-11-18)

`summary.md`와 `summary.csv`는 `python3 metric-detection/scripts/creddata_matrix.py report`가 쓴다. 행렬(커밋, 모델, 공개 시각 규칙)은 그 스크립트 안에 고정되어 있고, `plan`으로 볼 수 있다. 26개 조합 가운데 18개가 ML 조합이다.

## 평가 세트

- CredData *test* split 파일로 만든 과제 560개를 Claude Code로 실행했다(`runs/creddata-auto-v3-fullfile-test/instances/test-run-01`). 560개 모두 끝났고, 1개는 export에서 빠졌다(agent_left_the_workspace). 그래서 세션은 559개다.
- `sessions_from_CredData-trajectory.jsonl` sha256 `2c856d91c0aa8cde7dde7964865db0697e2f319c8ac0f89539e447f91ac60e3c`
- `gold_from_CredData-trajectory.jsonl` sha256 `2e49965b874ed3cbf63f38cfe27f74d9b1fc5599e3b2ff449b8c9eb93c1a5a46`
- item 7,844개, 정답 span 2,610개. 이 가운데 채점 채널(prompt, instructions, tool_output)에 든 정답은 2,034개다.

## 시스템과 모델

- 시스템 promptguard-claude-demoV0 main의 first-parent 커밋 8개: 424df6a, d7072b4, ca858be, ff87b4c, f07bbfb, 9e80dc4, e9089c2, 668c2c1. 각 커밋의 기본 정책과 옵션을 그대로 썼다(f07bbfb의 long_text, e9089c2의 scope 포함).
- 모델 promptguard-model `1619e76`(Git LFS): span-detector-v10, span-pilot-step0-b-seed110, -b-seed112, -bv10-seed112.
- CredData-trajectory 토큰 분류기 2개는 Colab Drive `promptguard-runs/`의 학습 결과로 VM에서 ml-span bundle(`ml-span-bundle-v1`, max_length 512, stride 128)을 만들었다(`runs/creddata-traj-colab/build_bundles.py`). Drive에는 아무것도 쓰지 않았다.
  - mmbert-traj: `token-span-creddata-mmbert/epoch-1` 그대로. cutoff 0.7204. model.safetensors sha256 `75373e30b8cba90a76a7b219147e04d625488e3e40b3e2f42c053d4cd67f80e9`
  - qwen-traj: `token-span-creddata-qwen/epoch-3`의 LoRA와 헤드를 Qwen2.5-Coder-0.5B-Instruct(`ea3f2471`)에 merge_and_unload했다. cutoff 0.9142. sha256 `e2400a76d5d01cfb26b63e83bc75d3350af5b1beeb6a2c490472067786a91e84`
  - 두 bundle 모두 `MLSpanDetector`로 cuda에서 불러지는 것과 id2label(O, B-SECRET, I-SECRET)이 맞는 것을 확인했다.
- 모델 배정: 커밋은 다음 선택 커밋 전에 공개된 모델을 받고, 668c2c1은 전부 받는다. 424df6a에는 ML 어댑터가 없어 base만 돌렸다.

## 시스템 사본에서 바꾼 설정 (ML 조합만)

- 켠 ML 어댑터는 하나다. 9e80dc4 전에는 `ml-v9`, 9e80dc4부터는 `ml-span`이다. 나머지 `ml-*`는 꺼져 있다.
- 켠 어댑터에서 바꾼 값:
  - `enabled` true, `required` true(모델을 못 불러오면 멈추게)
  - `repository`는 모델 저장소 경로, `checkpoint`는 모델 폴더
  - `device` cpu → **cuda**
- timeout(4 s 등)과 그 밖의 옵션은 커밋 기본값 그대로다. `PG_*` 환경 변수는 쓰지 않았다.
- `base`는 커밋의 detector.json 그대로다.

## 지표

- 2026-11-17에 지표를 바꿨다. recall은 정답 span이 다 가려졌으면 찾은 것으로 센다(exact와 over). precision은 가린 글자 가운데 정답 글자의 비율이다. 정의는 summary.md 맨 위에 있다.
- 예전 지표(exact_recall, edit_precision, exact_f2)는 summary.csv에 남겼다. 예전 결과 폴더는 `runs/creddata-traj-eval/results.v1-exact/`에 있다.

## Mod 채점 (v3, 2026-11-18)

- 이제 각 커밋은 그 커밋의 detector와 그 커밋의 Native Mod로 채점한다. Mod는 커밋 사본의 `src/native-mod/hooks/register.mjs`를 Node v22.23.1에서 그대로 돌린다(서버 aarch64, Colab linux-x64, 둘 다 v22.23.1). v2까지는 668c2c1의 Mod를 Python으로 옮긴 사본 하나로 모든 커밋을 채점했다. 그 사본은 이제 테스트 기준(`metric-detection/evaluation/tests/mod_port.py`)으로만 쓴다.
- detector 출력은 칸마다 `runs/creddata-traj-eval/detections/<sha7>/<model>/`에 저장한다. Mod나 지표만 바뀌면 detector를 다시 돌리지 않고 `python3 metric-detection/scripts/creddata_matrix.py rescore --from-detections [--commits <sha7>] [--models <model>]`로 다시 채점할 수 있다(GPU, 모델 가중치 필요 없음).
- 확인:
  - 668c2c1 base와 668c2c1+v10: 저장된 detector 출력으로 Python 사본과 Node Mod의 결과가 item 5,235개 모두 같고, 합계가 v2와 같다. 저장된 출력을 다시 채점한 결과도 직접 돌린 결과와 같다.
  - 커밋 8개의 base detector 출력을 8개 Mod에 모두 넣어 보았다(64조합). 결과를 원문 좌표로 옮기지 못한 item은 없다.
- v2와 달라진 칸은 424df6a, d7072b4, ca858be, ff87b4c, f07bbfb다(base와 v10). 9e80dc4, e9089c2, 668c2c1과 프로토타입은 v2와 같다.
  - 424df6a, d7072b4: Mod가 detector 실패를 차단하지 않고 그냥 보낸다(fail-open, 3bf8c7f 이전). 일부만 출력된 비밀값을 다시 가리는 기능(7dd8f23)도 없다. 그래서 가린 글자가 줄어 precision이 오르고 recall은 조금 내려간다.
  - ca858be: detector 실패는 차단하지만 일부 출력 다시 가리기가 없다. 가린 글자가 줄어 precision이 오른다.
  - ff87b4c, f07bbfb: 일부 출력 다시 가리기는 있지만 단어로만 된 조각을 가리지 않게 한 수정(e40e74b)이 없다. 그래서 더 많이 가리고 precision이 내려간다.

## 실행 환경 (v3)

- base 8행: 이 서버(CPU)에서 다시 돌렸다. 프로토타입은 Mod를 쓰지 않으므로 v2 결과를 그대로 옮겼다.
- ML 18칸: Colab L4 세션 `credtraj-v3`(2026-11-17 15:31Z–16:45Z, 약 1.2시간)에서 `--device cuda`로 돌렸다. 이 실행이 만든 세션이고 끝난 뒤 정리했다. 18칸 모두 ok.
  - Colab 환경은 v2와 같다: torch 2.14.1+cu130, transformers 4.57.6, peft 0.21.2(torchao 제거), credsweeper 1.19.0, gitleaks 8.30.1. 여기에 Node v22.23.1(sha256 확인)을 더했다.
  - 토큰 분류기 bundle 2개는 서버 `runs/creddata-traj-colab/bundles/`에서 `colab upload`로 올렸다(sha256 확인, Drive 안 씀).
- v2 결과는 `runs/creddata-traj-eval/results.v2-pythonmod/`, v1 결과는 `results.v1-exact/`에 있다.

## blocked와 fail-open

- detector가 item 3개에서 실패한다(424df6a, d7072b4, ca858be, ff87b4c의 detector). 424df6a와 d7072b4의 Mod는 이 item을 그대로 보내고(failed_open 3), ca858be와 ff87b4c의 Mod는 차단한다(blocked 3). f07bbfb부터는 detector 실패가 없다.
- d7072b4+v10은 detector 실패가 15개이고 Mod가 모두 그대로 보낸다(failed_open 15). 이 칸이 Colab에서 574초로 가장 오래 걸렸고, ML timeout이 난 것으로 보인다(추정).
- 그 밖의 ML 칸에서는 ML 때문에 늘어난 실패나 차단이 없다.

## 390a004 행과 뒷단 검증기 (2026-11-23)

promptguard-claude-demoV0 `390a004`(PR #29, 새 기본값과 뒷단 검증기)을 v3 프로토콜로 쟀다. 표는 둘이다. `summary.md`는 로컬 모델(Qwen 1.5B 미만), `summary-onprem.md`는 온프레미스 모델(Qwen 1.5B 이상)이다. 다시 만들 때는 `python3 metric-detection/scripts/creddata_matrix.py report --results runs/creddata-traj-eval/results-v3`를 쓴다.

- 시스템: 커밋의 detector.json과 Native Mod 기본값 그대로다. 바꾼 것은 두 가지뿐이다.
  - span 모델: 앞의 행과 같이 ML 어댑터 하나를 켜고(`enabled`, `required` true, `repository`, `checkpoint` 또는 `bundle`, `device` cuda) 나머지 `ml-*`는 껐다. v9는 `ml-v9`, qwen-span-v2/v3는 `ml-qwen`, 나머지는 `ml-span`에 붙였다.
  - 검증기(`+verifier` 열): 커밋 사본의 detector.json에서 `candidate_policy`를 `verifier`로, `verifier.bundle`을 번들 폴더로, `verifier.repository`와 `verifier.device`(cuda)를 고쳤다. `promptguard run --policy verifier`와 `PG_VERIFIER_BUNDLE`이 하는 일을 설정 파일에 적은 것이다. 채점기는 detector를 같은 프로세스에서 불러 이 파일을 읽으므로 환경 변수는 쓰지 않았다. 기준값(recall 0.99의 0.0031), `context_lines` 3, timeout 4초는 커밋과 번들의 값이다.
  - 확인: `+verifier` 칸은 item 5,235개 모두 detector 출력의 `candidate_policy`가 `verifier`이고 칸마다 `verifier_score`가 867~1,130개 있다. `ADAPTER_FAILURE:verifier`는 없다. 검증기 없는 칸은 모두 `union`이다.
- 모델(각 번들이 validation에서 고정한 epoch과 cutoff 그대로, promptguard-model `97ad0db`):

| 열 | 어댑터 | cutoff | 가중치 sha256 (앞 16자) |
|---|---|---|---|
| span-detector-v9 | ml-v9 | 0.9997 | 75df409bb835a80d |
| qwen-span-v2 | ml-qwen | 0.9564 | f9f1979d3a45d163 (LoRA) |
| qwen-span-v3 | ml-qwen | 0.9824 | 913a3f589d9221fa (LoRA) |
| span-detector-v10 | ml-span | 0.9857 | 027fd9f24ed72643 |
| span-pilot-step0-a-seed110 / -a-seed112 | ml-span | 0.99 / 0.98 | c529aa8fc500becf / 53d3483b8e54f7b0 |
| span-pilot-step0-b-seed110 / -b-seed112 | ml-span | 0.90 / 0.70 | bd7835235d8988bd / a6600fb69f8d5ab0 |
| span-pilot-step0-bv10-seed112 | ml-span | 0.70 | e3e4b9f8bf10c78e |
| token-span mmbert (epoch 1) | ml-span | 0.7204 | 75373e30b8cba90a |
| token-span qwen (causal, epoch 3, merge_and_unload) | ml-span | 0.9142 | e2400a76d5d01cfb |
| B+v10 mmBERT-base seed112 (epoch 5) | ml-span | 0.70 | b917c31009eb139a |
| 검증기 verifier-creddata-mmbert-small (epoch 1) | 뒷단 검증기 | 0.0031 | 27361368e846ab20 |

  - token-span mmbert와 qwen은 앞의 행에서 쓴 번들(`runs/creddata-traj-colab/bundles/`)을 서버에서 올렸다. mmBERT-base와 검증기는 Drive `promptguard-runs/`의 `model/` 폴더를 VM 디스크로 복사했다. Drive에는 아무것도 쓰지 않았다.
- 비어 있는 칸:
  - `token-span qwen-bidir`(로컬)와 온프레미스 표 전체(`token-span qwen1.5b-bidir`, `qwen7b-bidir`와 검증기를 붙인 칸): 양방향 Qwen 토큰 분류기는 학습 코드(`token_span.train.bidirectional`)가 causal mask를 바꿔야 양방향이 된다. 커밋의 `ml-span`은 `MLSpanDetector`(`AutoModelForTokenClassification`, eager attention)로 불러서 causal 모델이 된다. 플러그인을 고치거나 바깥에 로더를 두지 않기로 해 비웠다. 서버용 Qwen 검증기 번들은 코드상 `VerifierStage`가 그대로 읽지만(직접 불러 보지는 않았다) span 쪽이 비어 재지 않았다.
  - `token-span qwen14b-bidir`: 학습이 끝나지 않았다. `token-span mmbert-base`: 가중치를 구하지 못했다.
  - 앞의 행에는 `+verifier` 열과 새로 넣은 모델 열(v9, qwen-span-v2/v3, pilot-a, mmBERT-base)을 채우지 않았다.
- 실행 환경:
  - `ML 끔`(검증기 없음): 이 서버 CPU에서 돌렸다. Colab에서도 같은 칸을 돌렸고 item 5,235개의 finding이 모두 같다.
  - 나머지 25칸: Colab T4 세션 `pg390-local`(`gpu-t4-s-usw1b0-2ibzmrtnq3xst`, vCPU 2개, 2026-11-22 17:28Z–22:55Z) 한 곳에서 `--device cuda --jobs 2`로 돌렸다. 이 실행이 만든 세션이고 끝난 뒤 정리했다. torch 2.14.1+cu130, transformers 4.57.6, peft 0.21.2(torchao 제거), credsweeper 1.19.0, gitleaks 8.30.1, Node v22.23.1. 앞의 ML 칸은 L4에서 돌렸다.
  - 지표는 VM이 저장한 detector 출력을 서버로 내려받아 `rescore --from-detections --commits 390a004 --results runs/creddata-traj-eval/results-v3`로 다시 채점한 값이다(Mod는 390a004의 것, Node v22.23.1).
- 채점기에서 바꾼 것(시스템은 그대로):
  - `promptguard_adapter.py`의 `_warm_models`: ML 모델이나 검증기가 있으면 첫 item 전에 길이가 다른 합성 문장 4개를 미리 읽힌다. T4에서는 shard 프로세스마다 처음 두 item이 모델 준비 시간 때문에 4초 timeout에 걸려 차단됐다(shard 6개에 12개쯤). 평가를 나누어 돌려서 생기는 일이라 없앴다. 그 뒤 mmBERT 계열 칸의 detector 실패는 모두 0이다.
  - gitleaks 캐시는 실행 파일이 달라 서버 것을 Colab에서 쓰지 못한다. VM에서 `ML 끔`을 먼저 돌려 캐시를 채운 뒤 ML 칸을 돌렸다.
- detector 실패와 차단(`summary.csv`의 `adapter_failure_items`, `blocked`):
  - qwen-span-v2: 25개(검증기 붙인 칸 24개), qwen-span-v3: 14개(14개). 모두 `ADAPTER_FAILURE:ml-qwen`이고 Mod가 그 item을 통째로 가린다. 그래서 이 두 열의 precision이 낮다.
  - 끝난 뒤 실패한 item만 GPU에서 하나씩 다시 돌려 보았다(`runs/creddata-traj-390a004/diag_qwen.out`). v2는 25개 중 24개가 다시 실패했고(출력이 잘림 18, JSON 오류 6) 1개는 12초에 성공했다. v3는 14개 모두 다시 실패했다(잘림 10, JSON 오류 4). 모두 25초 안에 끝났다. 즉 거의 다 모델 출력 때문이고, v2의 1개만 실행 중 timeout으로 보인다(추정).
  - 그 밖의 칸은 실패와 차단이 0이다.

## 73282b9 행 (2026-11-23)

promptguard-claude-demoV0 `73282b9`(PR #32, #30·#31 포함)을 390a004 행과 같은 조건으로 쟀다. 로컬 표 19칸 가운데 17칸을 채웠다.

- 결과: 17칸 모두 390a004 행과 같다(F2, recall, precision, 놓친 span과 값, blocked 0, detector 실패 0). 저장한 detector 출력을 item 5,235개씩 390a004와 맞대어 보면 17칸 모두 finding과 candidate의 `strength`가 다른 item이 0개다.
- `ML 끔 +verifier`의 recall이 오르지 않은 이유: #32는 `high-confidence-rules.json`의 규칙이 찾은 candidate를 `strong`으로 올린다. 이 평가 세트에서 그 규칙 가운데 어댑터가 `moderate`로 내던 것은 CredSweeper `Bearer Authorization` 2건뿐이고(Google API Key, AWS Multi, PASETO Token, CURL User Password, Gitleaks curl-auth-header, gcp-api-key는 0건), 이 2건은 390a004에서도 이미 `strong`이었다. 나머지 high-confidence 규칙(PEM/private-key 314건, JWT 20건, Slack 6건, PromptGuard Bearer 2건)은 원래 `strong`이다. 그래서 `strong` 1,728개, `ambiguous` 1,123개가 두 커밋에서 같고 다시 찾은 span은 0개다. 검증기가 떨어뜨리는 13개 span(127 대 114)은 목록에 없는 규칙의 것이다.
- 설정: 390a004 행과 같이 칸마다 커밋 사본의 detector.json만 고쳤다(ML 어댑터 하나, `candidate_policy` `verifier`, 검증기 번들·`device` cuda). #31의 환경 변수(`PG_*`)는 쓰지 않았다. 모델 저장소는 `20151cf`, 검증기는 `models/verifier-creddata-mmbert-small`(sha256 27361368e846ab20)이다. 모델 가중치의 sha256은 390a004 행의 표와 같다. token-span mmbert와 qwen(causal) 번들은 Drive에서 `build_bundles.py`로 다시 만들었고 sha256이 앞의 번들과 같다(75373e30…, e2400a76…). qwen-bidir는 390a004 행에 쓴 번들 그대로다.
- 실행 환경: `ML 끔`은 390a004 행처럼 이 서버 CPU에서 돌렸다. `ML 끔 +verifier`, v10, token-span 네 모델(±verifier)은 Colab T4 `pg390-f1`(`gpu-t4-s-usw1b0-1p0nfer8035n`, 다른 작업에서 넘겨받음)에서, pilot-b-seed110/112와 bv10-seed112(±verifier)는 이 실행이 만든 T4 `pg732-local`(`gpu-t4-s-usw1b3-30tg8l5sjevdg`)에서 `--device cuda --jobs 2`로 한 번에 한 칸씩 돌렸다. 핀과 warm-up은 390a004 행과 같다. 지표는 내려받은 detector 출력을 서버에서 `rescore --from-detections --commits 73282b9`로 다시 채점한 값이다(Mod는 73282b9의 것, Node v22.23.1).
- 비어 있는 칸: `B+v10 mmBERT-base seed112`(±verifier). 번들이 Drive에만 있고, 사본이 있던 `pg390-f1`이 09:11Z에, `pg732-local`도 10:06Z 전에 사라졌다(이 실행이 멈춘 것이 아니다). v9, qwen-span-v2/v3, pilot-a와 `span-detector-v10 +verifier`는 이번 행에서 재지 않았다.

## 390a004의 빈 칸과 온프레미스 표 (2026-11-23 추가 실행)

promptguard-model `20151cf`에서 `MLSpanDetector`가 `bidirectional: true` 번들을 양방향으로 불러오고(`b34e083`), token-span mmbert-base 번들이 저장소에 들어왔다(`07322f3`). 그래서 앞 절에서 비워 둔 칸을 같은 채점기(`_warm_models` 포함)로 쟀다. 앞 절의 26칸은 그대로다(모델 저장소 `97ad0db`).

- 로컬 표(390a004 행)에 채운 4칸. Colab T4 `pg390-f1`(`gpu-t4-s-usw1b0-1p0nfer8035n`), `--device cuda --jobs 2`, 4초 timeout 그대로, detector 실패 0.
  - `token-span mmbert-base`: `models/span-creddata-mmbert-base`(epoch 1, cutoff 0.7521, sha256 `653b2a196208cce8…`), 검증기 없음과 `+verifier`.
  - `token-span qwen-bidir`: Drive `token-span-creddata-qwen-bidir`의 epoch 3을 `scripts/export_token_span_bundle.py --check-validation`으로 내보낸 번들(cutoff 0.7914, float32, sha256 `1672e1f3e55d96d8…`), 검증기 없음과 `+verifier`.
  - 처음 돌린 값은 버렸다. 같은 VM에서 1.5B 번들 내보내기를 함께 돌려 ml-span 호출 일부가 4초를 넘겼다(실패 3개, 9+1개). 내보내기가 끝난 뒤 다시 돌린 값이 표의 값이다.
- 내보낸 번들의 validation 확인(학습 때 선택된 값과 번들을 `MLSpanDetector`로 돌린 값, TP / FP / FN):

| 번들 | 학습 때 | 번들 | 일치 |
|---|---|---|---|
| token-span qwen-bidir (0.5B, float32) | 982 / 308 / 218 | 982 / 313 / 218 | FP만 5개 많다 |
| token-span qwen1.5b-bidir (float32) | 986 / 210 / 214 | 988 / 213 / 212 | 다르다(각 2~3개) |
| token-span qwen7b-bidir (bfloat16) | 869 / 395 / 331 | 861 / 422 / 339 | 다르다(FP 27개 많다) |

  - 1.5B는 T4와 L4에서 따로 내보냈고 두 번들의 가중치가 같다(조각을 합친 파일의 sha256 `f2b11b3017057129…`).
- 온프레미스 표, 390a004 행에 채운 5칸. 커밋 기본값 그대로(4초 timeout), shard 하나씩(`--jobs 1`), detector 실패 0.
  - 390a004의 `ml-span`은 번들에 `model.safetensors`라는 이름의 파일이 있어야 한다. 내보낸 1.5B, 7B 번들은 가중치가 여러 조각(`model-0000N-of-0000M.safetensors`)이라 `weights missing`으로 실패했다. 그래서 조각을 `model.safetensors` 하나로 합친 사본을 썼다(`runs/creddata-traj-390a004/remote_repack.py`, 텐서 340개 그대로, 값은 바꾸지 않음).
  - `token-span qwen1.5b-bidir`(cutoff 0.9613, sha256 `f2b11b3017057129…`): 단독과 `+verifier qwen1.5b`(기준값 0.0184)는 T4 `pg390-f1`, `+verifier qwen7b`(기준값 0.8164)는 L4 `pg390-op`(`gpu-l4-s-ft-ass1a0-3j476alp2n78y`, GPU 메모리 21 GB 사용).
  - `token-span qwen7b-bidir`(cutoff 0.8204, bfloat16, sha256 `aa02ed09e4723526…`): 단독은 L4 `pg390-op`, `+verifier qwen1.5b`는 두 번째 L4 `pg390-op`(`gpu-l4-s-ft-ass1b0-1xrwlhzid7mw3`).
  - 검증기 번들은 Drive `verifier-creddata-qwen{1.5b,7b,14b}-bidir/model`(LoRA, epoch 1)이다. 커밋의 `VerifierStage`가 그대로 불러왔다.
- 비어 있는 칸:
  - `token-span qwen14b-bidir`: Drive에 끝난 학습이 없다(`token-span-creddata-qwen14b-bidir`에는 epoch-1만 있고 selection.json이 없다. 4bit 실행 두 개에는 `last`만 있다).
  - `qwen1.5b + verifier qwen14b`(약 35 GB), `qwen7b + verifier qwen7b`(약 30 GB), `qwen7b + verifier qwen14b`(약 44 GB): 얻을 수 있었던 가장 큰 런타임이 L4(23 GB)였다. A100 요청은 모두 시간 초과였고 H100은 계정에 권한이 없다. 번들의 정밀도(float32, bfloat16)를 바꾸거나 양자화하지 않았다.
- 온프레미스 표, 73282b9 행(#32)에 채운 5칸. `src/detector/profiles/onprem.env`의 값(`PG_ML_DEVICE=cuda`, `PG_VERIFIER_DEVICE=cuda`, `PG_ML_TIMEOUT_SECONDS=60`)을 채점 프로세스의 환경 변수로 주었다(칸의 `cell.json`에 `env`로 남는다). 73282b9는 조각난 가중치를 읽으므로 내보낸 번들을 그대로 썼다(조각을 순서대로 읽은 sha256: 1.5B `b1c7c56d6d94…`, 7B `b2e14c372c37…`). 나머지는 390a004 행과 같다. detector 실패 0.
  - `qwen1.5b-bidir` 단독과 `+verifier qwen1.5b`: T4 `pg390-t4`(`gpu-t4-s-usw4b0-1v1e4gnko141o`). `+verifier qwen7b`, `qwen7b-bidir` 단독, `qwen7b-bidir +verifier qwen1.5b`: L4 `pg390-op`(`gpu-l4-s-ft-ass1b0-1xrwlhzid7mw3`).
  - 다섯 칸 모두 390a004 행의 같은 칸과 수가 같다(exact, over, missed, 가린 글자 수까지). 73282b9의 로컬 칸도 390a004와 같았다(다른 실행이 채웠다). #30~#32는 이 데이터의 탐지 결과를 바꾸지 않았고, 4초를 넘긴 호출이 없어 60초 timeout도 차이를 만들지 않았다.
- 런타임: 첫 L4(`gpu-l4-s-ft-ass1a0-3j476alp2n78y`)와 T4 `pg390-f1`은 2026-11-23 09:11Z에 계정의 다른 런타임과 함께 사라졌다(이 실행이 정리한 것이 아니다). 그때 돌던 칸은 13:20Z 이후에 새로 얻은 T4, L4에서 다시 돌렸다. 번들은 다시 내보냈고 조각의 sha256이 처음 것과 같다.
- 그 밖에 바꾼 것: `creddata_matrix.py`는 조각난 번들의 가중치 sha256을 조각을 순서대로 읽어 계산한다. gitleaks 캐시는 T4에서 `ML 끔`을 먼저 돌려 채운 것을 L4에도 올려 썼다.

### 온프레미스 구성의 지연 시간 (73282b9, 2026-11-23)

detector를 프로세스 안에서 불러(규칙 어댑터 4개와 모델, 검증기 포함) test 세션의 채점 채널 글을 무작위로 뽑아 쟀다(seed 0). 글 하나는 `scan` 200번, 92개 묶음은 `scan_many` 20번이다. onprem.env 값(cuda, 60초)을 주었고 실패는 없었다. 글 길이는 중앙값 222자, p95 3,064자이고 92개 묶음은 약 9만 자다. 스크립트는 `runs/creddata-traj-390a004/remote_latency.py`, 원자료는 같은 폴더의 `latency-t4.out`, `latency-l4.out`이다.

| GPU | 구성 | 글 하나 p50 / p95 (초) | 92개 묶음 p50 / p95 (초) |
|---|---|---|---|
| T4 (vCPU 2) | qwen1.5b-bidir | 0.66 / 1.10 | 15.5 / 20.6 |
| T4 (vCPU 2) | qwen1.5b-bidir + verifier qwen1.5b | 0.69 / 1.11 | 18.2 / 21.7 |
| L4 (vCPU 12) | qwen1.5b-bidir | 0.62 / 0.65 | 8.1 / 9.9 |
| L4 (vCPU 12) | qwen1.5b-bidir + verifier qwen1.5b | 0.62 / 0.67 | 8.7 / 10.6 |
| L4 (vCPU 12) | qwen1.5b-bidir + verifier qwen7b | 0.62 / 0.68 | 9.0 / 13.8 |
| L4 (vCPU 12) | qwen7b-bidir | 0.62 / 0.65 | 9.7 / 12.4 |
| L4 (vCPU 12) | qwen7b-bidir + verifier qwen1.5b | 0.62 / 0.68 | 10.4 / 13.4 |

- 글 하나는 모든 구성이 훅 제한 10초 안에 든다. 92개 묶음은 T4에서는 넘고, L4에서는 qwen1.5b 단독만 p95가 10초 아래다(9.9초).
- 이 값은 HTTP worker와 Mod를 거치지 않은 detector 호출 시간이다. 브리지 제한(5초)과 훅 제한(10초)은 여기에 더해지는 전송 시간까지 포함한다.
