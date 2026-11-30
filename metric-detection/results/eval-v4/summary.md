# 평가 데이터 v4: 시스템 커밋 × ML 모델 (로컬 모델)

v4 = CredData-trajectory test(정답 span 1,893개, v3 표와 같은 결과) + Nosey Parker trajectory test(nosey-traj, 세션 144개, 정답 span 160개). 칸마다 두 세트의 개수(exact, over, partial, missed, 가린 글자, 가린 정답 글자, edit 등)를 더한 뒤 아래 정의로 지표를 다시 계산했다(세트별 지표의 평균이 아니다). nosey-traj만의 recall, precision, F2는 summary.csv의 nosey_* 열에 있다. nosey-traj 칸이 없는 조합은 `-`로 두었다. 실행 조건은 RUN_NOTES.md.

지표 정의 (채점 채널 prompt, instructions, tool_output만 센다):

- **recall** = 다 가려진 정답 span / 정답 span. 정답 span의 글자가 모두 가려졌으면 찾은 것으로 센다(채점기의 exact와 over). 안 가려진 글자가 공백과 줄바꿈뿐이면(줄마다 가린 PEM 본문의 \n) 노출된 것이 없으므로 다 가려진 것으로 센다. 일부만 가려졌거나(partial) 하나도 안 가려졌으면(missed) 못 찾은 것이다.
- **precision** = 가린 글자 가운데 정답 글자의 비율. item마다 원문 좌표에서 가린 글자 = edit가 바꾼 글자의 합집합, 가린 정답 글자 = 그 가운데 정답 span 안에 있는 글자를 세고, Σ 가린 정답 글자 / Σ 가린 글자로 계산한다. fail-closed로 차단된 item은 item 글자 전체를 가린 것으로 센다. 채점에서 뺀 자리(아래)의 글자는 가린 글자에 넣지 않는다.
- **F2** = 5PR / (4P + R). recall에 precision보다 4배 무게를 둔다.
- 예전 지표는 summary.csv에 남겼다: exact_recall = 정확히 가린 정답 / 정답, edit_precision = 정답 span 하나 안에 든 edit / 전체 edit, exact_f2 = 그 둘의 F2.

각 커밋은 그 커밋의 detector와 그 커밋의 Native Mod(`src/native-mod/hooks/register.mjs`, Node v22.23.1에서 실행)로 채점했다. 그래서 커밋마다 가리는 방식과 detector 실패 처리(그냥 보내기 또는 차단)가 다르다.

`ML 끔`은 ML 어댑터를 끈 커밋 그대로다. 그 밖의 열은 그 span 모델 하나를 커밋의 ML 어댑터에 붙인 것이다. `+verifier` 열은 같은 구성에서 후보 정책만 `verifier`(`promptguard run --policy verifier`)로 바꾸고 뒷단 검증기 `verifier-creddata-mmbert-small`을 붙인 것이다. 검증기는 390a004부터 있으므로 그 앞의 행은 비어 있다. 여기 있는 모델은 모두 Qwen 1.5B보다 작은 로컬 모델이다. Qwen 1.5B 이상(온프레미스)은 summary-onprem.md에 있다. `-`는 그 조합이 행렬에 없거나 결과가 없다는 뜻이다. 조건과 비어 있는 칸의 이유는 RUN_NOTES.md. `gitleaks`행은 gitleaks 8.30.1 단독(기본 설정, ML 없음, Mod 없음)이다.

정답 span은 2053개이고 고유 값(정답 글자열의 종류)은 743개다(두 세트의 합). 에이전트가 같은 파일을 여러 번 읽으면 같은 값이 span 여러 개가 된다. recall과 precision은 span 기준이다.

채점에서 뺀 자리는 span 127개, 고유 값 19개, 6142글자다(채점 채널 기준, 모두 CredData-trajectory 쪽이다). 카탈로그를 만든 뒤 라벨 규칙이 바뀌어 정답이 아니게 된 슬롯에 주입했던 값이 세션 텍스트에 남은 자리이며, 정답도 오탐도 아니다: 가리지 않아도 놓친 것이 아니고, 가려도 그 글자는 precision의 가린 글자에 넣지 않는다(같은 edit가 가린 다른 글자는 그대로 센다). 칸마다 가린 제외 글자 수는 summary.csv의 excluded_masked_chars.

## f2

| 시스템 | 날짜 | ML 끔 | ML 끔 +verifier | span-detector-v9 | span-detector-v9 +verifier | qwen-span-v2 | qwen-span-v2 +verifier | qwen-span-v3 | qwen-span-v3 +verifier | span-detector-v10 | span-detector-v10 +verifier | span-pilot-step0-a-seed110 | span-pilot-step0-a-seed110 +verifier | span-pilot-step0-a-seed112 | span-pilot-step0-a-seed112 +verifier | span-pilot-step0-b-seed110 | span-pilot-step0-b-seed110 +verifier | span-pilot-step0-b-seed112 | span-pilot-step0-b-seed112 +verifier | span-pilot-step0-bv10-seed112 | span-pilot-step0-bv10-seed112 +verifier | token-span mmbert | token-span mmbert +verifier | token-span qwen (causal) | token-span qwen (causal) +verifier | token-span qwen-bidir | token-span qwen-bidir +verifier | token-span mmbert-base | token-span mmbert-base +verifier | B+v10 mmBERT-base seed112 | B+v10 mmBERT-base seed112 +verifier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| prototype 프로토타입: CredSweeper만, ML 꺼짐 |  | 0.846 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| gitleaks gitleaks 8.30.1 단독, 기본 설정 |  | 0.377 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 424df6a #3 | 2026-10-12 | 0.704 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| d7072b4 #6 | 2026-10-29 | 0.818 | - | - | - | - | - | - | - | 0.806 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ca858be #11 | 2026-11-05 | 0.791 | - | - | - | - | - | - | - | 0.780 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ff87b4c #12 | 2026-11-05 | 0.768 | - | - | - | - | - | - | - | 0.759 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| f07bbfb #15 | 2026-11-05 | 0.796 | - | - | - | - | - | - | - | 0.789 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 9e80dc4 #18 | 2026-11-08 | 0.809 | - | - | - | - | - | - | - | 0.801 | - | - | - | - | - | 0.806 | - | 0.803 | - | 0.807 | - | - | - | - | - | - | - | - | - | - | - |
| e9089c2 #20 | 2026-11-10 | 0.809 | - | - | - | - | - | - | - | 0.801 | - | - | - | - | - | 0.806 | - | 0.803 | - | 0.807 | - | - | - | - | - | - | - | - | - | - | - |
| 668c2c1 #21 | 2026-11-16 | 0.809 | - | - | - | - | - | - | - | 0.801 | - | - | - | - | - | 0.806 | - | 0.803 | - | 0.807 | - | 0.817 | - | 0.820 | - | - | - | - | - | - | - |
| 390a004 #29 | 2026-11-23 | 0.863 | 0.913 | 0.850 | 0.899 | 0.758 | 0.798 | 0.803 | 0.847 | 0.843 | 0.893 | 0.828 | 0.875 | 0.836 | 0.884 | 0.851 | 0.901 | 0.850 | 0.900 | 0.853 | 0.903 | 0.863 | 0.919 | 0.865 | 0.919 | 0.860 | 0.913 | 0.866 | 0.922 | - | - |
| 73282b9 #32 | 2026-11-23 | 0.863 | 0.913 | - | - | - | - | - | - | 0.843 | - | - | - | - | - | 0.851 | 0.901 | 0.850 | 0.900 | 0.853 | 0.903 | 0.863 | 0.919 | 0.865 | 0.919 | 0.860 | 0.913 | 0.866 | 0.922 | - | - |

## recall

| 시스템 | 날짜 | ML 끔 | ML 끔 +verifier | span-detector-v9 | span-detector-v9 +verifier | qwen-span-v2 | qwen-span-v2 +verifier | qwen-span-v3 | qwen-span-v3 +verifier | span-detector-v10 | span-detector-v10 +verifier | span-pilot-step0-a-seed110 | span-pilot-step0-a-seed110 +verifier | span-pilot-step0-a-seed112 | span-pilot-step0-a-seed112 +verifier | span-pilot-step0-b-seed110 | span-pilot-step0-b-seed110 +verifier | span-pilot-step0-b-seed112 | span-pilot-step0-b-seed112 +verifier | span-pilot-step0-bv10-seed112 | span-pilot-step0-bv10-seed112 +verifier | token-span mmbert | token-span mmbert +verifier | token-span qwen (causal) | token-span qwen (causal) +verifier | token-span qwen-bidir | token-span qwen-bidir +verifier | token-span mmbert-base | token-span mmbert-base +verifier | B+v10 mmBERT-base seed112 | B+v10 mmBERT-base seed112 +verifier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| prototype 프로토타입: CredSweeper만, ML 꺼짐 |  | 0.869 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| gitleaks gitleaks 8.30.1 단독, 기본 설정 |  | 0.327 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 424df6a #3 | 2026-10-12 | 0.672 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| d7072b4 #6 | 2026-10-29 | 0.904 | - | - | - | - | - | - | - | 0.943 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ca858be #11 | 2026-11-05 | 0.906 | - | - | - | - | - | - | - | 0.944 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ff87b4c #12 | 2026-11-05 | 0.906 | - | - | - | - | - | - | - | 0.947 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| f07bbfb #15 | 2026-11-05 | 0.906 | - | - | - | - | - | - | - | 0.930 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 9e80dc4 #18 | 2026-11-08 | 0.906 | - | - | - | - | - | - | - | 0.929 | - | - | - | - | - | 0.926 | - | 0.924 | - | 0.925 | - | - | - | - | - | - | - | - | - | - | - |
| e9089c2 #20 | 2026-11-10 | 0.906 | - | - | - | - | - | - | - | 0.929 | - | - | - | - | - | 0.926 | - | 0.924 | - | 0.925 | - | - | - | - | - | - | - | - | - | - | - |
| 668c2c1 #21 | 2026-11-16 | 0.906 | - | - | - | - | - | - | - | 0.929 | - | - | - | - | - | 0.926 | - | 0.924 | - | 0.925 | - | 0.927 | - | 0.927 | - | - | - | - | - | - | - |
| 390a004 #29 | 2026-11-23 | 0.937 | 0.928 | 0.948 | 0.942 | 0.941 | 0.933 | 0.940 | 0.932 | 0.947 | 0.941 | 0.948 | 0.942 | 0.943 | 0.937 | 0.948 | 0.942 | 0.946 | 0.941 | 0.946 | 0.940 | 0.947 | 0.945 | 0.945 | 0.942 | 0.950 | 0.946 | 0.949 | 0.947 | - | - |
| 73282b9 #32 | 2026-11-23 | 0.937 | 0.928 | - | - | - | - | - | - | 0.947 | - | - | - | - | - | 0.948 | 0.942 | 0.946 | 0.941 | 0.946 | 0.940 | 0.947 | 0.945 | 0.945 | 0.942 | 0.950 | 0.946 | 0.949 | 0.947 | - | - |

## precision

| 시스템 | 날짜 | ML 끔 | ML 끔 +verifier | span-detector-v9 | span-detector-v9 +verifier | qwen-span-v2 | qwen-span-v2 +verifier | qwen-span-v3 | qwen-span-v3 +verifier | span-detector-v10 | span-detector-v10 +verifier | span-pilot-step0-a-seed110 | span-pilot-step0-a-seed110 +verifier | span-pilot-step0-a-seed112 | span-pilot-step0-a-seed112 +verifier | span-pilot-step0-b-seed110 | span-pilot-step0-b-seed110 +verifier | span-pilot-step0-b-seed112 | span-pilot-step0-b-seed112 +verifier | span-pilot-step0-bv10-seed112 | span-pilot-step0-bv10-seed112 +verifier | token-span mmbert | token-span mmbert +verifier | token-span qwen (causal) | token-span qwen (causal) +verifier | token-span qwen-bidir | token-span qwen-bidir +verifier | token-span mmbert-base | token-span mmbert-base +verifier | B+v10 mmBERT-base seed112 | B+v10 mmBERT-base seed112 +verifier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| prototype 프로토타입: CredSweeper만, ML 꺼짐 |  | 0.766 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| gitleaks gitleaks 8.30.1 단독, 기본 설정 |  | 0.989 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 424df6a #3 | 2026-10-12 | 0.866 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| d7072b4 #6 | 2026-10-29 | 0.593 | - | - | - | - | - | - | - | 0.510 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ca858be #11 | 2026-11-05 | 0.524 | - | - | - | - | - | - | - | 0.460 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ff87b4c #12 | 2026-11-05 | 0.477 | - | - | - | - | - | - | - | 0.422 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| f07bbfb #15 | 2026-11-05 | 0.536 | - | - | - | - | - | - | - | 0.491 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 9e80dc4 #18 | 2026-11-08 | 0.567 | - | - | - | - | - | - | - | 0.515 | - | - | - | - | - | 0.530 | - | 0.528 | - | 0.534 | - | - | - | - | - | - | - | - | - | - | - |
| e9089c2 #20 | 2026-11-10 | 0.567 | - | - | - | - | - | - | - | 0.515 | - | - | - | - | - | 0.530 | - | 0.528 | - | 0.534 | - | - | - | - | - | - | - | - | - | - | - |
| 668c2c1 #21 | 2026-11-16 | 0.567 | - | - | - | - | - | - | - | 0.515 | - | - | - | - | - | 0.530 | - | 0.528 | - | 0.534 | - | 0.554 | - | 0.561 | - | - | - | - | - | - | - |
| 390a004 #29 | 2026-11-23 | 0.656 | 0.857 | 0.601 | 0.761 | 0.426 | 0.506 | 0.508 | 0.619 | 0.586 | 0.742 | 0.551 | 0.681 | 0.575 | 0.722 | 0.605 | 0.768 | 0.604 | 0.767 | 0.611 | 0.780 | 0.637 | 0.827 | 0.645 | 0.837 | 0.624 | 0.799 | 0.643 | 0.833 | - | - |
| 73282b9 #32 | 2026-11-23 | 0.656 | 0.857 | - | - | - | - | - | - | 0.586 | - | - | - | - | - | 0.605 | 0.768 | 0.604 | 0.767 | 0.611 | 0.780 | 0.637 | 0.827 | 0.645 | 0.837 | 0.624 | 0.799 | 0.643 | 0.833 | - | - |

## 못 찾은 정답: span 수 / 고유 값 수 (partial과 missed)

| 시스템 | 날짜 | ML 끔 | ML 끔 +verifier | span-detector-v9 | span-detector-v9 +verifier | qwen-span-v2 | qwen-span-v2 +verifier | qwen-span-v3 | qwen-span-v3 +verifier | span-detector-v10 | span-detector-v10 +verifier | span-pilot-step0-a-seed110 | span-pilot-step0-a-seed110 +verifier | span-pilot-step0-a-seed112 | span-pilot-step0-a-seed112 +verifier | span-pilot-step0-b-seed110 | span-pilot-step0-b-seed110 +verifier | span-pilot-step0-b-seed112 | span-pilot-step0-b-seed112 +verifier | span-pilot-step0-bv10-seed112 | span-pilot-step0-bv10-seed112 +verifier | token-span mmbert | token-span mmbert +verifier | token-span qwen (causal) | token-span qwen (causal) +verifier | token-span qwen-bidir | token-span qwen-bidir +verifier | token-span mmbert-base | token-span mmbert-base +verifier | B+v10 mmBERT-base seed112 | B+v10 mmBERT-base seed112 +verifier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| prototype 프로토타입: CredSweeper만, ML 꺼짐 |  | 268 / 85 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| gitleaks gitleaks 8.30.1 단독, 기본 설정 |  | 1382 / 466 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 424df6a #3 | 2026-10-12 | 673 / 244 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| d7072b4 #6 | 2026-10-29 | 197 / 64 | - | - | - | - | - | - | - | 118 / 38 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ca858be #11 | 2026-11-05 | 193 / 60 | - | - | - | - | - | - | - | 114 / 34 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ff87b4c #12 | 2026-11-05 | 193 / 60 | - | - | - | - | - | - | - | 108 / 31 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| f07bbfb #15 | 2026-11-05 | 193 / 60 | - | - | - | - | - | - | - | 143 / 43 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 9e80dc4 #18 | 2026-11-08 | 193 / 60 | - | - | - | - | - | - | - | 145 / 44 | - | - | - | - | - | 151 / 43 | - | 156 / 45 | - | 153 / 44 | - | - | - | - | - | - | - | - | - | - | - |
| e9089c2 #20 | 2026-11-10 | 193 / 60 | - | - | - | - | - | - | - | 145 / 44 | - | - | - | - | - | 151 / 43 | - | 156 / 45 | - | 153 / 44 | - | - | - | - | - | - | - | - | - | - | - |
| 668c2c1 #21 | 2026-11-16 | 193 / 60 | - | - | - | - | - | - | - | 145 / 44 | - | - | - | - | - | 151 / 43 | - | 156 / 45 | - | 153 / 44 | - | 150 / 45 | - | 149 / 46 | - | - | - | - | - | - | - |
| 390a004 #29 | 2026-11-23 | 130 / 37 | 147 / 44 | 107 / 27 | 120 / 32 | 121 / 34 | 137 / 41 | 124 / 34 | 139 / 40 | 108 / 28 | 121 / 33 | 107 / 28 | 120 / 33 | 117 / 31 | 130 / 36 | 107 / 27 | 120 / 32 | 110 / 29 | 121 / 33 | 110 / 29 | 123 / 34 | 108 / 29 | 113 / 32 | 112 / 31 | 119 / 35 | 103 / 26 | 110 / 31 | 105 / 28 | 108 / 30 | - | - |
| 73282b9 #32 | 2026-11-23 | 130 / 37 | 147 / 44 | - | - | - | - | - | - | 108 / 28 | - | - | - | - | - | 107 / 27 | 120 / 32 | 110 / 29 | 121 / 33 | 110 / 29 | 123 / 34 | 108 / 29 | 113 / 32 | 112 / 31 | 119 / 35 | 103 / 26 | 110 / 31 | 105 / 28 | 108 / 30 | - | - |

## blocked (fail-closed로 item 전체를 가린 수)

| 시스템 | 날짜 | ML 끔 | ML 끔 +verifier | span-detector-v9 | span-detector-v9 +verifier | qwen-span-v2 | qwen-span-v2 +verifier | qwen-span-v3 | qwen-span-v3 +verifier | span-detector-v10 | span-detector-v10 +verifier | span-pilot-step0-a-seed110 | span-pilot-step0-a-seed110 +verifier | span-pilot-step0-a-seed112 | span-pilot-step0-a-seed112 +verifier | span-pilot-step0-b-seed110 | span-pilot-step0-b-seed110 +verifier | span-pilot-step0-b-seed112 | span-pilot-step0-b-seed112 +verifier | span-pilot-step0-bv10-seed112 | span-pilot-step0-bv10-seed112 +verifier | token-span mmbert | token-span mmbert +verifier | token-span qwen (causal) | token-span qwen (causal) +verifier | token-span qwen-bidir | token-span qwen-bidir +verifier | token-span mmbert-base | token-span mmbert-base +verifier | B+v10 mmBERT-base seed112 | B+v10 mmBERT-base seed112 +verifier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| prototype 프로토타입: CredSweeper만, ML 꺼짐 |  | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| gitleaks gitleaks 8.30.1 단독, 기본 설정 |  | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 424df6a #3 | 2026-10-12 | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| d7072b4 #6 | 2026-10-29 | 0 | - | - | - | - | - | - | - | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ca858be #11 | 2026-11-05 | 4 | - | - | - | - | - | - | - | 4 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| ff87b4c #12 | 2026-11-05 | 4 | - | - | - | - | - | - | - | 4 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| f07bbfb #15 | 2026-11-05 | 0 | - | - | - | - | - | - | - | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| 9e80dc4 #18 | 2026-11-08 | 0 | - | - | - | - | - | - | - | 0 | - | - | - | - | - | 0 | - | 0 | - | 0 | - | - | - | - | - | - | - | - | - | - | - |
| e9089c2 #20 | 2026-11-10 | 0 | - | - | - | - | - | - | - | 0 | - | - | - | - | - | 0 | - | 0 | - | 0 | - | - | - | - | - | - | - | - | - | - | - |
| 668c2c1 #21 | 2026-11-16 | 0 | - | - | - | - | - | - | - | 0 | - | - | - | - | - | 0 | - | 0 | - | 0 | - | 0 | - | 0 | - | - | - | - | - | - | - |
| 390a004 #29 | 2026-11-23 | 0 | 0 | 0 | 0 | 30 | 29 | 17 | 17 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - | - |
| 73282b9 #32 | 2026-11-23 | 0 | 0 | - | - | - | - | - | - | 0 | - | - | - | - | - | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - | - |

v3에는 있지만 nosey-traj 결과가 없어 비운 칸: 390a004/bv10-mmbert-base-seed112, 390a004/bv10-mmbert-base-seed112+vmmbert-small
