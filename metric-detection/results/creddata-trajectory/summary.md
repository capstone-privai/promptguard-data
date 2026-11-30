# CredData-trajectory test: 시스템 커밋 × ML 모델 (로컬 모델)

지표 정의 (채점 채널 prompt, instructions, tool_output만 센다):

- **recall** = 다 가려진 정답 span / 정답 span. 정답 span의 글자가 모두 가려졌으면 찾은 것으로 센다(채점기의 exact와 over). 안 가려진 글자가 공백과 줄바꿈뿐이면(줄마다 가린 PEM 본문의 \n) 노출된 것이 없으므로 다 가려진 것으로 센다. 일부만 가려졌거나(partial) 하나도 안 가려졌으면(missed) 못 찾은 것이다.
- **precision** = 가린 글자 가운데 정답 글자의 비율. item마다 원문 좌표에서 가린 글자 = edit가 바꾼 글자의 합집합, 가린 정답 글자 = 그 가운데 정답 span 안에 있는 글자를 세고, Σ 가린 정답 글자 / Σ 가린 글자로 계산한다. fail-closed로 차단된 item은 item 글자 전체를 가린 것으로 센다. 채점에서 뺀 자리(아래)의 글자는 가린 글자에 넣지 않는다.
- **F2** = 5PR / (4P + R). recall에 precision보다 4배 무게를 둔다.
- 예전 지표는 summary.csv에 남겼다: exact_recall = 정확히 가린 정답 / 정답, edit_precision = 정답 span 하나 안에 든 edit / 전체 edit, exact_f2 = 그 둘의 F2.

각 커밋은 그 커밋의 detector와 그 커밋의 Native Mod(`src/native-mod/hooks/register.mjs`, Node v22.23.1에서 실행)로 채점했다. 그래서 커밋마다 가리는 방식과 detector 실패 처리(그냥 보내기 또는 차단)가 다르다.

`ML 끔`은 ML 어댑터를 끈 커밋 그대로다. 그 밖의 열은 그 span 모델 하나를 커밋의 ML 어댑터에 붙인 것이다. `+verifier` 열은 같은 구성에서 후보 정책만 `verifier`(`promptguard run --policy verifier`)로 바꾸고 뒷단 검증기 `verifier-creddata-mmbert-small`을 붙인 것이다. 검증기는 390a004부터 있으므로 그 앞의 행은 비어 있다. 여기 있는 모델은 모두 Qwen 1.5B보다 작은 로컬 모델이다. Qwen 1.5B 이상(온프레미스)은 summary-onprem.md에 있다. `-`는 그 조합이 행렬에 없거나 결과가 없다는 뜻이다. 조건과 비어 있는 칸의 이유는 RUN_NOTES.md.

정답 span은 1893개이고 고유 값(정답 글자열의 종류)은 664개다. 에이전트가 같은 파일을 여러 번 읽으면 같은 값이 span 여러 개가 된다. recall과 precision은 span 기준이다.

채점에서 뺀 자리는 span 127개, 고유 값 19개, 6142글자다(채점 채널 기준). 카탈로그를 만든 뒤 라벨 규칙이 바뀌어 정답이 아니게 된 슬롯에 주입했던 값이 세션 텍스트에 남은 자리이며, 정답도 오탐도 아니다: 가리지 않아도 놓친 것이 아니고, 가려도 그 글자는 precision의 가린 글자에 넣지 않는다(같은 edit가 가린 다른 글자는 그대로 센다). 칸마다 가린 제외 글자 수는 summary.csv의 excluded_masked_chars.

## f2

| 시스템 | 날짜 | ML 끔 | ML 끔 +verifier | span-detector-v9 | span-detector-v9 +verifier | qwen-span-v2 | qwen-span-v2 +verifier | qwen-span-v3 | qwen-span-v3 +verifier | span-detector-v10 | span-detector-v10 +verifier | span-pilot-step0-a-seed110 | span-pilot-step0-a-seed110 +verifier | span-pilot-step0-a-seed112 | span-pilot-step0-a-seed112 +verifier | span-pilot-step0-b-seed110 | span-pilot-step0-b-seed110 +verifier | span-pilot-step0-b-seed112 | span-pilot-step0-b-seed112 +verifier | span-pilot-step0-bv10-seed112 | span-pilot-step0-bv10-seed112 +verifier | token-span mmbert | token-span mmbert +verifier | token-span qwen (causal) | token-span qwen (causal) +verifier | token-span qwen-bidir | token-span qwen-bidir +verifier | token-span mmbert-base | token-span mmbert-base +verifier | B+v10 mmBERT-base seed112 | B+v10 mmBERT-base seed112 +verifier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| prototype 프로토타입: CredSweeper만, ML 꺼짐 |  | 0.843 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 424df6a #3 | 2026-10-12 | 0.700 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| d7072b4 #6 | 2026-10-29 | 0.811 | - | - | - | - | - | - | - | 0.800 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ca858be #11 | 2026-11-05 | 0.783 | - | - | - | - | - | - | - | 0.774 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ff87b4c #12 | 2026-11-05 | 0.760 | - | - | - | - | - | - | - | 0.751 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| f07bbfb #15 | 2026-11-05 | 0.788 | - | - | - | - | - | - | - | 0.782 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 9e80dc4 #18 | 2026-11-08 | 0.801 | - | - | - | - | - | - | - | 0.794 | - | - | - | - | - | 0.795 | - | 0.792 | - | 0.797 | - | - | - | - | - | - | - | - | - | - | - |
| e9089c2 #20 | 2026-11-10 | 0.801 | - | - | - | - | - | - | - | 0.794 | - | - | - | - | - | 0.795 | - | 0.792 | - | 0.797 | - | - | - | - | - | - | - | - | - | - | - |
| 668c2c1 #21 | 2026-11-16 | 0.801 | - | - | - | - | - | - | - | 0.794 | - | - | - | - | - | 0.795 | - | 0.792 | - | 0.797 | - | 0.809 | - | 0.813 | - | - | - | - | - | - | - |
| 390a004 #29 | 2026-11-23 | 0.859 | 0.914 | 0.845 | 0.897 | 0.750 | 0.794 | 0.796 | 0.843 | 0.839 | 0.892 | 0.820 | 0.869 | 0.828 | 0.878 | 0.843 | 0.895 | 0.841 | 0.895 | 0.846 | 0.899 | 0.858 | 0.918 | 0.860 | 0.920 | 0.854 | 0.911 | 0.861 | 0.920 | 0.835 | 0.886 |
| 73282b9 #32 | 2026-11-23 | 0.859 | 0.914 | - | - | - | - | - | - | 0.839 | - | - | - | - | - | 0.843 | 0.895 | 0.841 | 0.895 | 0.846 | 0.899 | 0.858 | 0.918 | 0.860 | 0.920 | 0.854 | 0.911 | 0.861 | 0.920 | - | - |
| 5013f28 #34 | 2026-11-27 | 0.859 | 0.217 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |

## recall

| 시스템 | 날짜 | ML 끔 | ML 끔 +verifier | span-detector-v9 | span-detector-v9 +verifier | qwen-span-v2 | qwen-span-v2 +verifier | qwen-span-v3 | qwen-span-v3 +verifier | span-detector-v10 | span-detector-v10 +verifier | span-pilot-step0-a-seed110 | span-pilot-step0-a-seed110 +verifier | span-pilot-step0-a-seed112 | span-pilot-step0-a-seed112 +verifier | span-pilot-step0-b-seed110 | span-pilot-step0-b-seed110 +verifier | span-pilot-step0-b-seed112 | span-pilot-step0-b-seed112 +verifier | span-pilot-step0-bv10-seed112 | span-pilot-step0-bv10-seed112 +verifier | token-span mmbert | token-span mmbert +verifier | token-span qwen (causal) | token-span qwen (causal) +verifier | token-span qwen-bidir | token-span qwen-bidir +verifier | token-span mmbert-base | token-span mmbert-base +verifier | B+v10 mmBERT-base seed112 | B+v10 mmBERT-base seed112 +verifier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| prototype 프로토타입: CredSweeper만, ML 꺼짐 |  | 0.867 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 424df6a #3 | 2026-10-12 | 0.669 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| d7072b4 #6 | 2026-10-29 | 0.903 | - | - | - | - | - | - | - | 0.942 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ca858be #11 | 2026-11-05 | 0.904 | - | - | - | - | - | - | - | 0.943 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ff87b4c #12 | 2026-11-05 | 0.904 | - | - | - | - | - | - | - | 0.947 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| f07bbfb #15 | 2026-11-05 | 0.904 | - | - | - | - | - | - | - | 0.928 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 9e80dc4 #18 | 2026-11-08 | 0.904 | - | - | - | - | - | - | - | 0.927 | - | - | - | - | - | 0.922 | - | 0.919 | - | 0.922 | - | - | - | - | - | - | - | - | - | - | - |
| e9089c2 #20 | 2026-11-10 | 0.904 | - | - | - | - | - | - | - | 0.927 | - | - | - | - | - | 0.922 | - | 0.919 | - | 0.922 | - | - | - | - | - | - | - | - | - | - | - |
| 668c2c1 #21 | 2026-11-16 | 0.904 | - | - | - | - | - | - | - | 0.927 | - | - | - | - | - | 0.922 | - | 0.919 | - | 0.922 | - | 0.925 | - | 0.927 | - | - | - | - | - | - | - |
| 390a004 #29 | 2026-11-23 | 0.938 | 0.931 | 0.948 | 0.941 | 0.940 | 0.934 | 0.939 | 0.932 | 0.947 | 0.940 | 0.946 | 0.939 | 0.940 | 0.933 | 0.945 | 0.938 | 0.943 | 0.937 | 0.945 | 0.938 | 0.947 | 0.946 | 0.946 | 0.945 | 0.949 | 0.947 | 0.948 | 0.947 | 0.947 | 0.940 |
| 73282b9 #32 | 2026-11-23 | 0.938 | 0.931 | - | - | - | - | - | - | 0.947 | - | - | - | - | - | 0.945 | 0.938 | 0.943 | 0.937 | 0.945 | 0.938 | 0.947 | 0.946 | 0.946 | 0.945 | 0.949 | 0.947 | 0.948 | 0.947 | - | - |
| 5013f28 #34 | 2026-11-27 | 0.938 | 0.956 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |

## precision

| 시스템 | 날짜 | ML 끔 | ML 끔 +verifier | span-detector-v9 | span-detector-v9 +verifier | qwen-span-v2 | qwen-span-v2 +verifier | qwen-span-v3 | qwen-span-v3 +verifier | span-detector-v10 | span-detector-v10 +verifier | span-pilot-step0-a-seed110 | span-pilot-step0-a-seed110 +verifier | span-pilot-step0-a-seed112 | span-pilot-step0-a-seed112 +verifier | span-pilot-step0-b-seed110 | span-pilot-step0-b-seed110 +verifier | span-pilot-step0-b-seed112 | span-pilot-step0-b-seed112 +verifier | span-pilot-step0-bv10-seed112 | span-pilot-step0-bv10-seed112 +verifier | token-span mmbert | token-span mmbert +verifier | token-span qwen (causal) | token-span qwen (causal) +verifier | token-span qwen-bidir | token-span qwen-bidir +verifier | token-span mmbert-base | token-span mmbert-base +verifier | B+v10 mmBERT-base seed112 | B+v10 mmBERT-base seed112 +verifier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| prototype 프로토타입: CredSweeper만, ML 꺼짐 |  | 0.759 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 424df6a #3 | 2026-10-12 | 0.859 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| d7072b4 #6 | 2026-10-29 | 0.577 | - | - | - | - | - | - | - | 0.499 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ca858be #11 | 2026-11-05 | 0.510 | - | - | - | - | - | - | - | 0.450 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ff87b4c #12 | 2026-11-05 | 0.463 | - | - | - | - | - | - | - | 0.412 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| f07bbfb #15 | 2026-11-05 | 0.520 | - | - | - | - | - | - | - | 0.479 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 9e80dc4 #18 | 2026-11-08 | 0.550 | - | - | - | - | - | - | - | 0.504 | - | - | - | - | - | 0.512 | - | 0.511 | - | 0.517 | - | - | - | - | - | - | - | - | - | - | - |
| e9089c2 #20 | 2026-11-10 | 0.550 | - | - | - | - | - | - | - | 0.504 | - | - | - | - | - | 0.512 | - | 0.511 | - | 0.517 | - | - | - | - | - | - | - | - | - | - | - |
| 668c2c1 #21 | 2026-11-16 | 0.550 | - | - | - | - | - | - | - | 0.504 | - | - | - | - | - | 0.512 | - | 0.511 | - | 0.517 | - | 0.538 | - | 0.545 | - | - | - | - | - | - | - |
| 390a004 #29 | 2026-11-23 | 0.642 | 0.850 | 0.590 | 0.758 | 0.415 | 0.497 | 0.495 | 0.611 | 0.578 | 0.742 | 0.535 | 0.669 | 0.560 | 0.711 | 0.588 | 0.757 | 0.588 | 0.757 | 0.596 | 0.771 | 0.623 | 0.820 | 0.631 | 0.832 | 0.609 | 0.792 | 0.629 | 0.827 | 0.567 | 0.720 |
| 73282b9 #32 | 2026-11-23 | 0.642 | 0.850 | - | - | - | - | - | - | 0.578 | - | - | - | - | - | 0.588 | 0.757 | 0.588 | 0.757 | 0.596 | 0.771 | 0.623 | 0.820 | 0.631 | 0.832 | 0.609 | 0.792 | 0.629 | 0.827 | - | - |
| 5013f28 #34 | 2026-11-27 | 0.642 | 0.053 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |

## 못 찾은 정답: span 수 / 고유 값 수 (partial과 missed)

| 시스템 | 날짜 | ML 끔 | ML 끔 +verifier | span-detector-v9 | span-detector-v9 +verifier | qwen-span-v2 | qwen-span-v2 +verifier | qwen-span-v3 | qwen-span-v3 +verifier | span-detector-v10 | span-detector-v10 +verifier | span-pilot-step0-a-seed110 | span-pilot-step0-a-seed110 +verifier | span-pilot-step0-a-seed112 | span-pilot-step0-a-seed112 +verifier | span-pilot-step0-b-seed110 | span-pilot-step0-b-seed110 +verifier | span-pilot-step0-b-seed112 | span-pilot-step0-b-seed112 +verifier | span-pilot-step0-bv10-seed112 | span-pilot-step0-bv10-seed112 +verifier | token-span mmbert | token-span mmbert +verifier | token-span qwen (causal) | token-span qwen (causal) +verifier | token-span qwen-bidir | token-span qwen-bidir +verifier | token-span mmbert-base | token-span mmbert-base +verifier | B+v10 mmBERT-base seed112 | B+v10 mmBERT-base seed112 +verifier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| prototype 프로토타입: CredSweeper만, ML 꺼짐 |  | 252 / 75 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 424df6a #3 | 2026-10-12 | 626 / 219 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| d7072b4 #6 | 2026-10-29 | 184 / 57 | - | - | - | - | - | - | - | 110 / 33 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ca858be #11 | 2026-11-05 | 181 / 54 | - | - | - | - | - | - | - | 107 / 30 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ff87b4c #12 | 2026-11-05 | 181 / 54 | - | - | - | - | - | - | - | 101 / 27 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| f07bbfb #15 | 2026-11-05 | 181 / 54 | - | - | - | - | - | - | - | 136 / 39 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 9e80dc4 #18 | 2026-11-08 | 181 / 54 | - | - | - | - | - | - | - | 138 / 40 | - | - | - | - | - | 148 / 41 | - | 154 / 44 | - | 148 / 41 | - | - | - | - | - | - | - | - | - | - | - |
| e9089c2 #20 | 2026-11-10 | 181 / 54 | - | - | - | - | - | - | - | 138 / 40 | - | - | - | - | - | 148 / 41 | - | 154 / 44 | - | 148 / 41 | - | - | - | - | - | - | - | - | - | - | - |
| 668c2c1 #21 | 2026-11-16 | 181 / 54 | - | - | - | - | - | - | - | 138 / 40 | - | - | - | - | - | 148 / 41 | - | 154 / 44 | - | 148 / 41 | - | 142 / 41 | - | 139 / 41 | - | - | - | - | - | - | - |
| 390a004 #29 | 2026-11-23 | 118 / 31 | 131 / 36 | 99 / 23 | 112 / 28 | 113 / 30 | 125 / 34 | 116 / 30 | 129 / 35 | 101 / 24 | 114 / 29 | 102 / 25 | 115 / 30 | 113 / 29 | 126 / 34 | 104 / 25 | 117 / 30 | 108 / 28 | 119 / 32 | 105 / 26 | 118 / 31 | 100 / 25 | 102 / 26 | 102 / 26 | 104 / 27 | 97 / 22 | 100 / 24 | 99 / 24 | 100 / 25 | 100 / 23 | 113 / 28 |
| 73282b9 #32 | 2026-11-23 | 118 / 31 | 131 / 36 | - | - | - | - | - | - | 101 / 24 | - | - | - | - | - | 104 / 25 | 117 / 30 | 108 / 28 | 119 / 32 | 105 / 26 | 118 / 31 | 100 / 25 | 102 / 26 | 102 / 26 | 104 / 27 | 97 / 22 | 100 / 24 | 99 / 24 | 100 / 25 | - | - |
| 5013f28 #34 | 2026-11-27 | 118 / 31 | 84 / 30 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |

## blocked (fail-closed로 item 전체를 가린 수)

| 시스템 | 날짜 | ML 끔 | ML 끔 +verifier | span-detector-v9 | span-detector-v9 +verifier | qwen-span-v2 | qwen-span-v2 +verifier | qwen-span-v3 | qwen-span-v3 +verifier | span-detector-v10 | span-detector-v10 +verifier | span-pilot-step0-a-seed110 | span-pilot-step0-a-seed110 +verifier | span-pilot-step0-a-seed112 | span-pilot-step0-a-seed112 +verifier | span-pilot-step0-b-seed110 | span-pilot-step0-b-seed110 +verifier | span-pilot-step0-b-seed112 | span-pilot-step0-b-seed112 +verifier | span-pilot-step0-bv10-seed112 | span-pilot-step0-bv10-seed112 +verifier | token-span mmbert | token-span mmbert +verifier | token-span qwen (causal) | token-span qwen (causal) +verifier | token-span qwen-bidir | token-span qwen-bidir +verifier | token-span mmbert-base | token-span mmbert-base +verifier | B+v10 mmBERT-base seed112 | B+v10 mmBERT-base seed112 +verifier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| prototype 프로토타입: CredSweeper만, ML 꺼짐 |  | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 424df6a #3 | 2026-10-12 | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| d7072b4 #6 | 2026-10-29 | 0 | - | - | - | - | - | - | - | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ca858be #11 | 2026-11-05 | 3 | - | - | - | - | - | - | - | 3 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ff87b4c #12 | 2026-11-05 | 3 | - | - | - | - | - | - | - | 3 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| f07bbfb #15 | 2026-11-05 | 0 | - | - | - | - | - | - | - | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 9e80dc4 #18 | 2026-11-08 | 0 | - | - | - | - | - | - | - | 0 | - | - | - | - | - | 0 | - | 0 | - | 0 | - | - | - | - | - | - | - | - | - | - | - |
| e9089c2 #20 | 2026-11-10 | 0 | - | - | - | - | - | - | - | 0 | - | - | - | - | - | 0 | - | 0 | - | 0 | - | - | - | - | - | - | - | - | - | - | - |
| 668c2c1 #21 | 2026-11-16 | 0 | - | - | - | - | - | - | - | 0 | - | - | - | - | - | 0 | - | 0 | - | 0 | - | 0 | - | 0 | - | - | - | - | - | - | - |
| 390a004 #29 | 2026-11-23 | 0 | 0 | 0 | 0 | 25 | 24 | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 73282b9 #32 | 2026-11-23 | 0 | 0 | - | - | - | - | - | - | 0 | - | - | - | - | - | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - | - |
| 5013f28 #34 | 2026-11-27 | 0 | 138 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |

결과가 없는 조합: 73282b9/v9, 73282b9/qwen-span-v2, 73282b9/qwen-span-v3, 73282b9/pilot-a-seed110, 73282b9/pilot-a-seed112, 73282b9/bv10-mmbert-base-seed112, 73282b9/v9+vmmbert-small, 73282b9/qwen-span-v2+vmmbert-small, 73282b9/qwen-span-v3+vmmbert-small, 73282b9/v10+vmmbert-small, 73282b9/pilot-a-seed110+vmmbert-small, 73282b9/pilot-a-seed112+vmmbert-small, 73282b9/bv10-mmbert-base-seed112+vmmbert-small, 5013f28/mmbert-traj, 5013f28/qwen-traj, 5013f28/qwen-bidir-traj, 5013f28/mmbert-base-traj, 5013f28/mmbert-traj+vmmbert-small, 5013f28/qwen-traj+vmmbert-small, 5013f28/qwen-bidir-traj+vmmbert-small, 5013f28/mmbert-base-traj+vmmbert-small
