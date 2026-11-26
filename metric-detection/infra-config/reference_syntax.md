# 인프라 설정 파일별 "값이 참조인" 문법

조사일: 2026-11-26. 공식 문서/업스트림 소스 기준. 대상: infra-config-secret-keys.md의 104개 ### section + 생성기(infra_config_generic.py) host style 36개.
용도: 같은 generic key에 값이 비밀이 아니라 "다른 곳의 비밀을 가리키는 참조"인 함정(gold 아님)을 넣기 위함.
기계용 데이터: reference_syntax.json (form마다 regex, Python re fullmatch로 검사함).
표기: [참조] 참조 문법, [암호문] 값이 파일 안에 암호화돼 있음(참조 아님), [생성] 로드 시 생성되는 값. "key 한정"은 지정 key 아래에서만 참조라는 뜻.
"생성기 위치"는 part 2가 generic pair를 넣는 자리에서 그 참조가 실제로 해석되는지 적은 것.

## 컨테이너 / 오케스트레이션

### `.env` / `.env.production` / `.env.local`
- 읽는 프로그램: docker compose (프로젝트 .env, --env-file, env_file), python-dotenv, dotenv (Node, 확장 없음), dotenv-expand / dotenvx (Node), Next.js (@next/env), Vite (dotenv-expand), Ruby dotenv gem, 1Password CLI `op run --env-file`
- 생성기 host style: dotenv
- [참조, docker compose] compose_envfile_interpolation: `$API_TOKEN` / `${API_TOKEN}` / `${API_TOKEN:-dev}` / `${API_TOKEN-dev}` / `${API_TOKEN:?missing}` / `${API_TOKEN?missing}` …
  - 위치: 따옴표 없는 값과 큰따옴표 값
  - 해석 시점: docker compose가 .env/--env-file/env_file을 읽을 때. 이름 모양: `[_a-z][_a-z0-9]*` 대소문자 무시. 따옴표: 작은따옴표 값은 리터럴 (`VAR='${OTHER}'` → `${OTHER}`)
  - 주의: 작은따옴표 안 `${X}`는 compose에서 참조 아님
  - 주의: 구분자는 `=` 또는 `:`
  - 참조 아님: `$$API_TOKEN`
  - 출처: https://github.com/docker/docs/blob/main/content/manuals/compose/how-tos/environment-variables/variable-interpolation.md#L40-L56 , https://github.com/docker/docs/blob/main/content/manuals/compose/how-tos/environment-variables/variable-interpolation.md#L130-L165 , https://github.com/compose-spec/compose-spec/blob/main/spec.md#L1362-L1390
- [참조, python-dotenv] python_dotenv_expansion: `${API_TOKEN}` / `${API_TOKEN:-dev}`
  - 위치: 값 안
  - 해석 시점: load_dotenv()/dotenv_values() 호출 시 (interpolate=True 기본). 이름 모양: 이름 `[^}:]*`, 기본값 `[^}]*` (variables.py 정규식). 따옴표: 중괄호 필수
  - 주의: `$API_TOKEN`(중괄호 없음)은 python-dotenv에서 확장 안 됨 (리터럴)
  - 주의: `:-` 외 `-`, `:?`, `:+` 형식은 문서에 없음
  - 참조 아님: `$API_TOKEN`
  - 출처: https://github.com/theskumar/python-dotenv/blob/main/README.md#L60-L71 , https://github.com/theskumar/python-dotenv/blob/main/README.md#L215-L233 , https://github.com/theskumar/python-dotenv/blob/main/src/dotenv/variables.py#L5-L15
- [참조, dotenv-expand / dotenvx / Vite / Next.js] dotenv_expand: `${API_TOKEN}` / `$API_TOKEN` / `${API_TOKEN:-dev}` / `${API_TOKEN:+alt}`
  - 위치: 값 안
  - 해석 시점: dotenv-expand expand() 호출 시 (Vite, Next.js는 자동). 이름 모양: 환경변수 이름. 따옴표: `\$`로 이스케이프 (Vite/Next.js 문서)
  - 주의: plain `dotenv`(motdotla) 단독은 확장 안 함: README가 확장/명령 치환은 dotenvx 사용하라고 함
  - 주의: Vite는 뒤에 정의된 변수도 확장(역순) 허용, compose/셸은 불가
  - 주의: `\$API_TOKEN`은 리터럴
  - 참조 아님: `\$API_TOKEN`
  - 출처: https://github.com/motdotla/dotenv-expand/blob/master/README.md#L138-L146 , https://github.com/motdotla/dotenv/blob/master/README.md#L214-L245 , https://github.com/vitejs/vite/blob/main/docs/guide/env-and-mode.md#L91-L117 , https://nextjs.org/docs/app/guides/environment-variables#referencing-other-variables
- [참조, dotenvx, Ruby dotenv] dotenv_command_substitution: `$(op read op://prod/api/token)` / `$(cat /run/secrets/api_token)`
  - 위치: 따옴표 없음/큰따옴표 값
  - 해석 시점: dotenvx run, Ruby dotenv 로드 시 (명령 실행). 이름 모양: 셸 명령. 따옴표: 작은따옴표면 리터럴 (Ruby dotenv)
  - 주의: compose, python-dotenv, plain dotenv는 `$(...)`를 실행하지 않음 (compose에선 `$(` 는 리터럴)
  - 출처: https://github.com/motdotla/dotenv/blob/master/README.md#L236-L245 , https://github.com/bkeepers/dotenv/blob/main/README.md#L209-L228
- [참조, Ruby dotenv] ruby_dotenv_substitution: `${API_TOKEN}` / `$API_TOKEN`
  - 위치: 따옴표 없음/큰따옴표 값
  - 해석 시점: Dotenv.load 시. 이름 모양: 환경변수 이름. 따옴표: 작은따옴표 값은 리터럴 (`PASSWORD='pas$word'`)
  - 주의: 기본값 `:-` 형식은 README에 없음
  - 출처: https://github.com/bkeepers/dotenv/blob/main/README.md#L217-L228
- [참조, 1Password CLI] onepassword_secret_reference: `op://prod/stripe/api_key` / `op://app-dev/db/password` / `op://development/GitHub/credentials/personal_token` / `op://$APP_ENV/mysql/password` / `op://prod/github/one-time password?attribute=otp`
  - 위치: 값 전체 (op run이 값이 secret reference인 변수를 치환)
  - 해석 시점: `op run --env-file=...` / `op inject` 실행 시. 이름 모양: `op://<vault>/<item>/[<section>/]<field>`; 이름 또는 ID, 공백 포함 가능 (따옴표 필요), `?attribute=` 쿼리. 따옴표: 공백 있으면 큰따옴표
  - 주의: op 없이 읽으면 그냥 문자열 `op://...`
  - 주의: op 파서는 `$VAR`/`${VAR}`도 치환 (vault 이름에 사용 가능)
  - 출처: https://developer.1password.com/docs/cli/secret-references/ , https://developer.1password.com/docs/cli/secrets-environment-variables/
- 생성기 위치: 생성기 host dotenv: `GROUP_KEY=value` 줄. 위 형식 모두 이 줄 값으로 자연스러움

### `docker-compose.yml`
- 읽는 프로그램: docker compose (compose-go), docker stack deploy (swarm)
- 생성기 host style: yaml_compose
- [참조, docker compose (compose-go)] compose_interpolation: `$API_TOKEN` / `${API_TOKEN}` / `${API_TOKEN:-dev}` / `${API_TOKEN-dev}` / `${API_TOKEN:?API_TOKEN is required}` / `${API_TOKEN?unset}` …
  - 위치: 모든 YAML 값(문자열 안 일부 포함, 최상위 x- 확장 필드 포함). key는 대상 아님 (labels/environment는 리스트 `KEY=VAL` 형식일 때만 key 부분도 치환)
  - 해석 시점: docker compose가 파일 로드 시 (머지 전, 파일별). 이름 모양: `[_a-z][_a-z0-9]*` 대소문자 무시. 보통 대문자+`_`. 따옴표: 따옴표 없음/큰따옴표/작은따옴표 모두 YAML 값이면 치환됨 (YAML 따옴표는 compose 치환과 무관)
  - 주의: `$$`는 리터럴 `$` (치환 안 됨): `$$API_TOKEN`은 참조 아님
  - 주의: `${VAR/foo/bar}` 등 다른 bash 확장은 미지원(오류)
  - 주의: `${{ secrets.X }}`(GitHub Actions)는 compose 문법 아님 → invalid template 오류
  - 주의: 미설정 변수는 경고 후 빈 문자열
  - 참조 아님: `$$API_TOKEN` / `${{ secrets.API_TOKEN }}` / `$(API_TOKEN)` / `%API_TOKEN%`
  - 출처: https://github.com/compose-spec/compose-spec/blob/main/12-interpolation.md , https://github.com/docker/docs/blob/main/content/manuals/compose/how-tos/environment-variables/variable-interpolation.md#L40-L56 , https://github.com/compose-spec/compose-go/blob/main/template/template.go#L30-L48 , https://github.com/compose-spec/compose-go/blob/main/interpolation/interpolation.go#L54-L77
- [참조] compose_secret_mount_path: `/run/secrets/db_password` / `/run/secrets/api_token`
  - 위치: services.*.environment 의 `*_FILE` 값 (이미지 규약), command/healthcheck 문자열
  - 해석 시점: 컨테이너 시작 후 앱/이미지 entrypoint가 파일 읽음. 이름 모양: secret 이름 (services.*.secrets의 source/target). 따옴표: 평문 경로
  - 주의: `_FILE` 접미사 읽기는 compose가 아니라 이미지(mysql/postgres 등 공식 이미지)의 규약
  - 주의: Windows 컨테이너는 기본 경로 없음
  - 출처: https://github.com/compose-spec/compose-spec/blob/main/spec.md#L2115-L2152 , https://github.com/docker/docs/blob/main/content/manuals/compose/how-tos/use-secrets.md#L50-L96
- [참조, key 한정] compose_secret_source_env_name: `OAUTH_TOKEN` / `API_TOKEN`
  - 위치: top-level `secrets.<name>.environment` / `configs.<name>.environment` 값만
  - 해석 시점: compose up 시 해당 환경변수 값으로 secret 생성. 이름 모양: 환경변수 이름 (값 아님). 따옴표: 따옴표 무관
  - 주의: 이 key 밖에서는 그냥 문자열
  - 주의: `secrets.<name>.file`은 경로 참조, `external: true`+`name:`은 플랫폼 secret 이름 참조
  - 출처: https://github.com/compose-spec/compose-spec/blob/main/09-secrets.md
- [참조, key 한정] compose_secret_source_file: `./secrets/api_token.txt` / `./server.cert`
  - 위치: top-level `secrets.<name>.file`, `configs.<name>.file`, `services.*.env_file`
  - 해석 시점: compose up 시 파일 내용 로드. 이름 모양: 상대/절대 경로. 따옴표: 따옴표 무관
  - 주의: 경로 문자열이 일반 key 값으로 오면 참조가 아니라 그냥 경로
  - 출처: https://github.com/compose-spec/compose-spec/blob/main/09-secrets.md , https://github.com/compose-spec/compose-spec/blob/main/spec.md#L1362-L1390
- 생성기 위치: 생성기 host yaml_compose: 최상위 `x-<group>:` 확장 필드. compose-go는 최상위 key 전부(x- 포함)를 치환함 (interpolation.go Interpolate가 config 전체 순회)

### `Dockerfile`
- 읽는 프로그램: BuildKit / docker build (Dockerfile frontend), RUN/CMD/ENTRYPOINT shell form은 /bin/sh
- 생성기 host style: dockerfile
- [참조] dockerfile_env_replacement: `$API_TOKEN` / `${API_TOKEN}` / `${API_TOKEN:-dev}` / `${API_TOKEN-dev}` / `${API_TOKEN:+set}` / `${API_TOKEN+set}`
  - 위치: ADD, COPY, ENV, EXPOSE, FROM, LABEL, STOPSIGNAL, USER, VOLUME, WORKDIR, ONBUILD 인자 (ARG/ENV로 정의된 변수)
  - 해석 시점: 빌드 시 builder가 치환. 이름 모양: ARG/ENV 이름. 따옴표: `\$foo` / `\${foo}`는 리터럴
  - 주의: RUN/CMD/ENTRYPOINT의 `$VAR`는 builder가 아니라 셸이 치환 (exec form JSON 배열은 셸 없음 → 리터럴)
  - 주의: `${var#pat}` `${var%pat}` `${var/a/b}` 등은 dockerfile-upstream:master 전용
  - 주의: ARG로 받은 비밀값은 docker history에 남음 (참조여도 값이 남는 경로)
  - 참조 아님: `\$API_TOKEN`
  - 출처: https://docs.docker.com/reference/dockerfile/#environment-replacement
- [참조] dockerfile_secret_mount: `--mount=type=secret,id=api_token` / `--mount=type=secret,id=aws,target=/root/.aws/credentials` / `--mount=type=secret,id=API_KEY,env=API_KEY` / `--mount=type=secret,id=npmrc,required=true`
  - 위치: `RUN` 명령의 플래그만
  - 해석 시점: 빌드 중 해당 RUN 단계에만 파일/환경변수로 주입. 이름 모양: secret id (기본은 target basename). 따옴표: 따옴표 없음
  - 주의: 기본 마운트 경로는 `/run/secrets/<id>`
  - 주의: 공급은 `docker build --secret id=...,src=|env=` (Dockerfile 밖)
  - 출처: https://docs.docker.com/reference/dockerfile/#run---mounttypesecret
- [참조] dockerfile_secret_path: `/run/secrets/api_token` / `$(cat /run/secrets/npm_token)`
  - 위치: secret mount를 둔 RUN 셸 명령 안
  - 해석 시점: 빌드 RUN 실행 시. 이름 모양: secret id. 따옴표: 셸 인용 규칙
  - 주의: ENV 값에 `/run/secrets/x` 경로를 넣으면 그냥 경로 문자열
  - 출처: https://docs.docker.com/reference/dockerfile/#run---mounttypesecret
- 생성기 위치: 생성기 host dockerfile: `ENV NAME=value`/`ENV NAME value`/`ARG NAME=value`. ENV 값의 `${OTHER}`는 builder가 치환 (ENV는 지원 목록에 있음). ARG 기본값 치환은 문서 목록에 없음

### `~/.docker/config.json`
- 읽는 프로그램: Docker CLI (cli/config/configfile), credential helpers docker-credential-*
- 생성기 host style: json
- [참조, key 한정] docker_creds_store: `osxkeychain` / `desktop` / `secretservice` / `pass` / `wincred` / `ecr-login` …
  - 위치: `credsStore` 값, `credHelpers.<registry>` 값만
  - 해석 시점: docker login/pull 시 `docker-credential-<값>` 실행. 이름 모양: helper 실행 파일 접미사 (`docker-credential-` 뒤 부분). 따옴표: JSON 문자열
  - 주의: config.json은 json.Decode만 하고 `${VAR}` 같은 치환을 하지 않음 → `"auth": "${DOCKER_AUTH}"`는 리터럴(base64 디코드 실패)
  - 주의: DOCKER_AUTH_CONFIG 환경변수는 파일 밖 (같은 JSON 형식)
  - 출처: https://github.com/docker/cli/blob/master/docs/reference/commandline/login.md#credential-stores , https://github.com/docker/cli/blob/master/cli/config/configfile/file.go#L62-L63 , https://github.com/docker/cli/blob/master/cli/config/configfile/file.go#L127-L140 , https://github.com/docker/cli/blob/master/cli/config/configfile/file.go#L318-L335
- 생성기 위치: 생성기 host json: 최상위에 임의 객체 추가. Docker CLI는 알 수 없는 key 무시, 치환 없음 → 참조 문법은 credsStore/credHelpers 값뿐

### Kubernetes Secret 매니페스트
- 읽는 프로그램: kube-apiserver / kubectl apply (치환 없음), kubelet (Pod env 확장), argocd-vault-plugin (선택), helm-secrets/vals (선택)
- 생성기 host style: yaml_k8s
- [참조] k8s_dependent_env_var: `$(API_TOKEN)` / `$(DB_PASSWORD)`
  - 위치: Pod/Deployment 컨테이너 `env[].value`, `command[]`, `args[]`만
  - 해석 시점: kubelet이 컨테이너 생성 시 (앞서 정의된 env 기준). 이름 모양: 환경변수 이름. 따옴표: YAML 문자열
  - 주의: `$$(VAR)`는 리터럴 `$(VAR)`
  - 주의: Secret/ConfigMap `data`/`stringData` 값에서는 확장 안 됨 (리터럴)
  - 주의: `${VAR}`/`$VAR`는 k8s가 확장 안 함 (셸 command일 때만 셸이 확장)
  - 주의: 해석 못 하면 그대로 남음
  - 참조 아님: `$$(API_TOKEN)` / `${API_TOKEN}`
  - 출처: https://github.com/kubernetes/api/blob/master/core/v1/types.go#L2768-L2778 , https://github.com/kubernetes/api/blob/master/core/v1/types.go#L3256-L3277 , https://github.com/kubernetes/website/blob/main/content/en/docs/tasks/inject-data-application/define-interdependent-environment-variables.md
- [참조] k8s_secret_key_ref: `valueFrom: {secretKeyRef: {name: app-secrets, key: api-token}}` / `secretKeyRef: {name: db, key: password, optional: true}` / `envFrom: [{secretRef: {name: app-secrets}}]` / `valueFrom: {configMapKeyRef: {name: app-config, key: api-url}}`
  - 위치: 컨테이너 `env[].valueFrom` / `envFrom[]` (구조로 표현, 문자열 값 아님)
  - 해석 시점: kubelet이 Pod 시작 시. 이름 모양: Secret 이름: DNS subdomain (소문자, `-`, `.`); key: `[-._a-zA-Z0-9]+`. 따옴표: YAML 매핑 (flow/block 둘 다)
  - 주의: `valueFrom`과 `value`는 동시 사용 불가
  - 주의: Secret 매니페스트 자체 안에는 이런 참조가 없음 (Pod 쪽 문법)
  - 주의: fileKeyRef는 EnvFiles feature gate 필요
  - 출처: https://github.com/kubernetes/api/blob/master/core/v1/types.go#L2784-L2806 , https://github.com/kubernetes/api/blob/master/core/v1/types.go#L2874-L2920 , https://github.com/kubernetes/website/blob/main/content/en/docs/tasks/inject-data-application/distribute-credentials-secure.md
- [참조, argocd-vault-plugin] argocd_vault_plugin_placeholder: `<api-token>` / `<path:secret/data/app#api_token>` / `<path:secret/data/app#api_token#3>` / `<path:secrets/data/my-db#username | base64encode>`
  - 위치: 매니페스트의 어떤 문자열 값 (Secret stringData 등)
  - 해석 시점: ArgoCD 동기화 때 argocd-vault-plugin이 치환. 이름 모양: generic은 vault key 이름 + `avp.kubernetes.io/path` 주석, inline은 `path:<경로>#<key>[#<version>]`. 따옴표: YAML에서 `<`로 시작해도 plain 가능, 보통 따옴표
  - 주의: kubectl apply 직접이면 리터럴 `<api-token>` 문자열이 Secret에 들어감
  - 주의: plugin이 쓰일 때만 참조
  - 출처: https://github.com/argoproj-labs/argocd-vault-plugin/blob/main/docs/howitworks.md#types-of-placeholders
- 생성기 위치: 생성기 host yaml_k8s: 추가 문서 `kind: Secret` stringData / `kind: ConfigMap` data. 이 위치에서 `$(VAR)`·`${VAR}`는 확장 안 되는 리터럴. 참조로 해석되는 것은 AVP `<...>`/vals `ref+` 같은 도구 전처리뿐. 같은 파일의 Deployment `env`에 secretKeyRef/`$(VAR)`를 넣는 편이 문법상 진짜 참조

### Kubernetes ConfigMap
- 읽는 프로그램: kube-apiserver / kubectl apply (치환 없음), kubelet (Pod env 확장), argocd-vault-plugin (선택)
- 생성기 host style: yaml_k8s
- [참조] k8s_dependent_env_var: `$(API_TOKEN)` / `$(DB_PASSWORD)`
  - 위치: Pod/Deployment 컨테이너 `env[].value`, `command[]`, `args[]`만
  - 해석 시점: kubelet이 컨테이너 생성 시 (앞서 정의된 env 기준). 이름 모양: 환경변수 이름. 따옴표: YAML 문자열
  - 주의: `$$(VAR)`는 리터럴 `$(VAR)`
  - 주의: Secret/ConfigMap `data`/`stringData` 값에서는 확장 안 됨 (리터럴)
  - 주의: `${VAR}`/`$VAR`는 k8s가 확장 안 함 (셸 command일 때만 셸이 확장)
  - 주의: 해석 못 하면 그대로 남음
  - 참조 아님: `$$(API_TOKEN)` / `${API_TOKEN}`
  - 출처: https://github.com/kubernetes/api/blob/master/core/v1/types.go#L2768-L2778 , https://github.com/kubernetes/api/blob/master/core/v1/types.go#L3256-L3277 , https://github.com/kubernetes/website/blob/main/content/en/docs/tasks/inject-data-application/define-interdependent-environment-variables.md
- [참조] k8s_secret_key_ref: `valueFrom: {secretKeyRef: {name: app-secrets, key: api-token}}` / `secretKeyRef: {name: db, key: password, optional: true}` / `envFrom: [{secretRef: {name: app-secrets}}]` / `valueFrom: {configMapKeyRef: {name: app-config, key: api-url}}`
  - 위치: 컨테이너 `env[].valueFrom` / `envFrom[]` (구조로 표현, 문자열 값 아님)
  - 해석 시점: kubelet이 Pod 시작 시. 이름 모양: Secret 이름: DNS subdomain (소문자, `-`, `.`); key: `[-._a-zA-Z0-9]+`. 따옴표: YAML 매핑 (flow/block 둘 다)
  - 주의: `valueFrom`과 `value`는 동시 사용 불가
  - 주의: Secret 매니페스트 자체 안에는 이런 참조가 없음 (Pod 쪽 문법)
  - 주의: fileKeyRef는 EnvFiles feature gate 필요
  - 출처: https://github.com/kubernetes/api/blob/master/core/v1/types.go#L2784-L2806 , https://github.com/kubernetes/api/blob/master/core/v1/types.go#L2874-L2920 , https://github.com/kubernetes/website/blob/main/content/en/docs/tasks/inject-data-application/distribute-credentials-secure.md
- [참조, argocd-vault-plugin] argocd_vault_plugin_placeholder: `<api-token>` / `<path:secret/data/app#api_token>` / `<path:secret/data/app#api_token#3>` / `<path:secrets/data/my-db#username | base64encode>`
  - 위치: 매니페스트의 어떤 문자열 값 (Secret stringData 등)
  - 해석 시점: ArgoCD 동기화 때 argocd-vault-plugin이 치환. 이름 모양: generic은 vault key 이름 + `avp.kubernetes.io/path` 주석, inline은 `path:<경로>#<key>[#<version>]`. 따옴표: YAML에서 `<`로 시작해도 plain 가능, 보통 따옴표
  - 주의: kubectl apply 직접이면 리터럴 `<api-token>` 문자열이 Secret에 들어감
  - 주의: plugin이 쓰일 때만 참조
  - 출처: https://github.com/argoproj-labs/argocd-vault-plugin/blob/main/docs/howitworks.md#types-of-placeholders
- 생성기 위치: ConfigMap data 값은 리터럴. `$(VAR)`는 Pod env/command/args에서만 확장

### `~/.kube/config`
- 읽는 프로그램: kubectl / client-go clientcmd
- 생성기 host style: yaml_kubeconfig
- [참조, key 한정] kubeconfig_file_refs: `/var/run/secrets/kubernetes.io/serviceaccount/token` / `/home/dev/.kube/certs/dev.key` / `certs/client.key`
  - 위치: `users[].user.tokenFile`, `client-key`, `client-certificate`, `clusters[].cluster.certificate-authority`
  - 해석 시점: kubectl 실행 시 파일 읽음 (tokenFile은 주기적 재읽기). 이름 모양: 파일 경로. 따옴표: 따옴표 무관
  - 주의: kubeconfig 값에는 `${VAR}` 확장이 정의돼 있지 않음 (types.go 필드는 literal string) → `token: ${K8S_TOKEN}`은 리터럴 토큰
  - 출처: https://github.com/kubernetes/client-go/blob/master/tools/clientcmd/api/v1/types.go#L113-L131
- [참조] kubeconfig_exec_plugin: `exec: {apiVersion: client.authentication.k8s.io/v1, command: aws, args: [eks, get-token, --cluster-name, prod]}` / `exec: {apiVersion: client.authentication.k8s.io/v1beta1, command: gke-gcloud-auth-plugin}`
  - 위치: `users[].user.exec` (command/args/env)
  - 해석 시점: kubectl 요청 시 명령 실행, stdout ExecCredential의 토큰 사용. 이름 모양: 실행 파일 이름/경로. 따옴표: YAML 매핑
  - 주의: `auth-provider`(oidc/gcp)는 구형, config 맵 안 값은 실제 토큰일 수 있음
  - 출처: https://github.com/kubernetes/client-go/blob/master/tools/clientcmd/api/v1/types.go#L205-L230 , https://github.com/kubernetes/website/blob/main/content/en/docs/reference/access-authn-authz/authentication.md#client-go-credential-plugins
- 생성기 위치: 생성기 host yaml_kubeconfig: `extensions[].extension` 맵. extension은 runtime.RawExtension(types.go L198-L203)으로 보관만 함 → 참조 해석 없음

### Helm `values.yaml`
- 읽는 프로그램: helm (values는 평문 YAML), chart 템플릿의 `tpl` 함수, helm-secrets / vals (선택), helmfile (values.yaml.gotmpl 일 때만)
- 생성기 host style: yaml
- [참조] helm_tpl_string_in_values: `{{ .Release.Name }}-db` / `{{ .Values.global.secretName }}` / `{{ include "app.fullname" . }}-secret`
  - 위치: chart가 `tpl`로 렌더하는 값만 (예: bitnami `existingSecret`, `extraEnvVars`)
  - 해석 시점: helm template/install 시 tpl 호출 위치에서. 이름 모양: Go template 경로 `.Values.*`, `.Release.*`. 따옴표: `{`로 시작하므로 YAML에서 반드시 따옴표
  - 주의: values.yaml 자체는 템플릿이 아님: tpl 안 쓰는 key의 `{{ }}`는 리터럴 문자열
  - 주의: `{{ }}` 앞이 따옴표 없으면 YAML flow mapping으로 파싱 오류
  - 출처: https://helm.sh/docs/chart_template_guide/values_files/ , https://helm.sh/docs/howto/charts_tips_and_tricks/#using-the-tpl-function , https://github.com/ansible/ansible-documentation/blob/devel/docs/docsite/rst/reference_appendices/YAMLSyntax.rst#L215-L220
- [참조, key 한정] helm_existing_secret_name: `existingSecret: app-postgresql` / `secretKeys: {adminPasswordKey: postgres-password}`
  - 위치: chart가 정의한 key (bitnami `auth.existingSecret`, `auth.secretKeys.*`)
  - 해석 시점: chart 템플릿이 secretKeyRef로 변환, Pod 시작 시 kubelet. 이름 모양: Secret 이름(DNS subdomain) / Secret 안 key 이름. 따옴표: 따옴표 무관
  - 주의: chart마다 key 이름이 다름 (공식 규약 아님)
  - 출처: https://github.com/bitnami/charts/blob/main/bitnami/postgresql/values.yaml
- [참조, vals / helm-secrets / helmfile] vals_ref: `ref+vault://secret/data/app#/api_token` / `ref+awsssm://prod/app/api_token` / `ref+awssecrets://myteam/mydoc#/foo/bar` / `ref+gcpsecrets://my-project/api-token` / `ref+azurekeyvault://my-vault/api-token` / `ref+sops://secrets.enc.yaml#/api_token` …
  - 위치: 값 문자열 안 어디든 (값 위치)
  - 해석 시점: helm-secrets(--backend vals / --evaluate-templates) 또는 vals eval 실행 시. 이름 모양: `ref+BACKEND://PATH[?PARAMS][#FRAGMENT][+]`; backend: vault, awsssm, awssecrets, s3, gcs, gcpsecrets, azurekeyvault, sops, file, envsubst, op, doppler, k8s, tfstate 등. 따옴표: 따옴표 무관
  - 주의: helm 단독이면 리터럴 문자열
  - 주의: 끝 `+`는 문자열 중간 삽입용 종료 표시
  - 출처: https://github.com/helmfile/vals/blob/main/README.md#expression-syntax , https://github.com/helmfile/vals/blob/main/pkg/expansion/expand_match.go#L16 , https://github.com/jkroepke/helm-secrets/blob/main/README.md#cloud-support
- [참조, helm-secrets] helm_secrets_protocol: `secrets://secrets.yaml` / `secrets+gpg-import://key.asc?secrets.yaml`
  - 위치: helm `-f`/`--values` 인자 (values 파일 안 값 아님)
  - 해석 시점: helm downloader plugin이 sops로 복호화. 이름 모양: values 파일 경로. 따옴표: -
  - 주의: values.yaml 안 값으로 쓰면 의미 없음 (명령행 문법)
  - 출처: https://github.com/jkroepke/helm-secrets/blob/main/README.md#decrypt-secrets-via-protocol-handler
- 생성기 위치: 생성기 host yaml: 최상위 `<group>:` 맵. chart가 참조하지 않는 key라 tpl도 적용 안 됨 → `{{ }}`/`ref+`는 리터럴이지만 실제 values 파일에서 흔한 모양

### `kustomization.yaml`
- 읽는 프로그램: kustomize / kubectl -k
- 생성기 host style: yaml
- [참조] kustomize_generator_file_ref: `files: [api-token.txt]` / `files: [token=secrets/api-token.txt]` / `envs: [secrets.env]` / `env: secrets.env`
  - 위치: `secretGenerator[]`/`configMapGenerator[]`의 `files`, `envs`, `env`
  - 해석 시점: kustomize build 시 파일 읽어 Secret 생성. 이름 모양: `[key=]경로` (kustomization 디렉터리 기준). 따옴표: YAML 리스트
  - 주의: `literals: [k=v]`는 평문 값 (참조 아님)
  - 주의: kustomization.yaml 값에는 `${VAR}` 치환 없음
  - 출처: https://github.com/kubernetes/website/blob/main/content/en/docs/tasks/manage-kubernetes-objects/kustomization.md#secretgenerator
- [참조] kustomize_var_ref: `$(MYSQL_SERVICE)` / `$(WORDPRESS_SERVICE)`
  - 위치: 리소스의 container command/args/env value 등 varReference 필드 (kustomization.yaml 값 자체 아님)
  - 해석 시점: kustomize build 시 `vars[]`(objref/fieldref) 값으로 치환. 이름 모양: var 이름. 따옴표: YAML 문자열
  - 주의: `vars`는 deprecated, `replacements` 권장
  - 주의: 치환 안 되면 kubelet의 `$(VAR)` 확장과 같은 모양으로 남음
  - 출처: https://github.com/kubernetes-sigs/kustomize/blob/master/api/types/var.go#L15-L33 , https://github.com/kubernetes-sigs/kustomize/blob/master/examples/wordpress/README.md
- 생성기 위치: 생성기 host yaml: 최상위 임의 key. 참조 모양은 generator 항목(files/envs)과 리소스의 varReference 필드에서만 의미

## IaC

### `*.tf`
- 읽는 프로그램: terraform / OpenTofu (HCL native syntax)
- 생성기 host style: hcl_locals
- [참조] tf_expression_reference: `var.api_key` / `local.api_token` / `var.secrets["stripe"]` / `data.aws_secretsmanager_secret_version.app.secret_string` / `data.aws_ssm_parameter.api_key.value` / `data.vault_kv_secret_v2.app.data["api_token"]` …
  - 위치: 인자 값 위치 (따옴표 없는 표현식). locals/resource/provider/module/output 블록 어디든
  - 해석 시점: plan/apply 시 평가 (data는 refresh/plan 때 provider가 조회, ephemeral은 state에 안 남음). 이름 모양: 이름: 문자/숫자/`_`/`-`, 숫자로 시작 불가. data/ephemeral: `<TYPE>.<NAME>.<ATTR>`. 따옴표: 따옴표 밖에 써야 표현식. `"var.api_key"`는 리터럴 문자열
  - 주의: `"var.x"`(따옴표 안, `${}` 없이)는 그냥 문자열
  - 주의: `env("X")`, `${env.X}`는 Terraform에 없음 (Packer 함수/다른 도구); 환경변수는 TF_VAR_<name>으로 변수에 주입
  - 참조 아님: `"var.api_key"` / `env("API_KEY")` / `${env.API_KEY}`
  - 출처: https://developer.hashicorp.com/terraform/language/expressions/references , https://developer.hashicorp.com/terraform/language/values/variables , https://github.com/hashicorp/terraform-provider-aws/blob/main/website/docs/d/secretsmanager_secret_version.html.markdown#L40 , https://github.com/hashicorp/terraform-provider-aws/blob/main/website/docs/d/ssm_parameter.html.markdown , https://github.com/hashicorp/terraform-provider-vault/blob/main/website/docs/d/kv_secret_v2.html.md#L80 , https://developer.hashicorp.com/terraform/language/resources/ephemeral , https://developer.hashicorp.com/terraform/language/functions/file
- [참조] tf_string_interpolation: `"${var.api_key}"` / `"Bearer ${var.api_token}"` / `"${data.aws_ssm_parameter.api_key.value}"` / `"${local.secrets.stripe}"`
  - 위치: 따옴표 문자열과 heredoc 안
  - 해석 시점: plan/apply 시. 이름 모양: 위 표현식과 동일. 따옴표: `$${`는 리터럴 `${`, `%%{`는 리터럴 `%{`
  - 주의: `"$${var.api_key}"`는 참조 아님
  - 주의: `$VAR`(중괄호 없음)는 HCL에서 리터럴
  - 참조 아님: `"$${var.api_key}"` / `"$API_KEY"`
  - 출처: https://developer.hashicorp.com/terraform/language/expressions/strings#interpolation , https://developer.hashicorp.com/terraform/language/expressions/strings#escape-sequences
- 생성기 위치: 생성기 host hcl_locals: `locals { group = { key = "v" } }`. locals 값에는 var./data./함수 표현식 모두 가능 → `key = var.api_key`는 실제로 해석되는 참조

### `terraform.tfvars`, `*.auto.tfvars`
- 읽는 프로그램: terraform (internal/command/arguments/vars.go)
- 생성기 host style: hcl_top, json
- 참조 문법 없음: tfvars(.json 포함) 값은 `expr.Value(nil)`로 평가됨: 함수 호출과 변수 참조가 허용되지 않음("Variables not allowed"). `var.x`, `"${var.x}"`, `file()` 모두 오류. 참조를 쓰려면 TF_VAR_ 환경변수나 .tf 쪽에서 처리
  - 근거: https://github.com/hashicorp/terraform/blob/main/internal/command/arguments/vars.go#L268-L338
- 생성기 위치: 함정용으로 `key = var.api_key`를 넣으면 terraform이 거부하는 비현실적 파일이 됨. `"$${x}"`는 리터럴 `${x}`

### `terraform.tfstate`
- 읽는 프로그램: terraform (state 파일, JSON)
- 생성기 host style: json
- 참조 문법 없음: state는 평가가 끝난 결과값을 평문 JSON으로 저장함(문서: 설정에 정의한 비밀값을 포함한 평문 파일). data source/ephemeral 참조도 해석된 값으로만 남거나(ephemeral은 제외) 저장되지 않음. 파일 안에 참조 문법이 없음
  - 근거: https://developer.hashicorp.com/terraform/language/state/sensitive-data
- 생성기 위치: state 안 `"value": "var.x"` 같은 문자열은 그냥 문자열

### `credentials.tfrc.json`, `.terraformrc`
- 읽는 프로그램: terraform CLI config (internal/command/cliconfig)
- 생성기 host style: hcl_top, json
- [참조] tf_credentials_helper: `credentials_helper "example" { args = [] }` / `credentials_helper "vault" { args = ["--path", "secret/tfe"] }`
  - 위치: .terraformrc 최상위 블록 (최대 1개)
  - 해석 시점: credentials 블록에 없는 host 토큰이 필요할 때 helper 실행. 이름 모양: helper 이름 (terraform-credentials-<name> 실행 파일). 따옴표: HCL
  - 주의: 명시 credentials 블록이 helper보다 우선
  - 주의: TF_TOKEN_<host> 환경변수가 설정 파일보다 우선 (파일 밖)
  - 출처: https://developer.hashicorp.com/terraform/cli/config/config-file#credentials-helpers
- [참조] tf_cliconfig_expandenv: `$HOME/.terraform.d/plugin-cache` / `${HOME}/.terraform.d/plugin-cache`
  - 위치: `plugin_cache_dir`, 구형 `providers`/`provisioners` 맵 값만 (os.ExpandEnv)
  - 해석 시점: terraform 실행 시 설정 로드. 이름 모양: 환경변수 이름. 따옴표: HCL 문자열 안
  - 주의: `credentials "host" { token = "$TFE_TOKEN" }`의 token은 ExpandEnv 대상 아님 → 리터럴 토큰 `$TFE_TOKEN`
  - 주의: credentials.tfrc.json(terraform login이 씀)은 credentials만 담음
  - 출처: https://github.com/hashicorp/terraform/blob/main/internal/command/cliconfig/cliconfig.go#L184-L196 , https://developer.hashicorp.com/terraform/cli/config/config-file#environment-variable-credentials
- 생성기 위치: 생성기 host hcl_top(.terraformrc) / json(credentials.tfrc.json): 최상위 임의 객체. ExpandEnv는 위 3개 필드에만 적용되므로 그 밖의 `$VAR`는 리터럴

### `Pulumi.<stack>.yaml`
- 읽는 프로그램: pulumi CLI (stack settings file), Pulumi ESC (environment 블록)
- 생성기 host style: yaml_pulumi
- [참조] pulumi_esc_environment_import: `environment: [my-project/common, my-project/dev]` / `environment: {imports: [shared-config]}`
  - 위치: 최상위 `environment` key
  - 해석 시점: pulumi up/preview 시 ESC 환경을 열어 pulumiConfig 값을 config로 병합. 이름 모양: ESC 환경 이름 `[<project>/]<env>`. 따옴표: YAML 리스트
  - 주의: config: 아래 값은 그대로 config 값 (치환 문법 없음). `${...}`는 config 값에서 리터럴
  - 출처: https://www.pulumi.com/docs/iac/concepts/projects/stack-settings-file/ , https://www.pulumi.com/docs/esc/integrations/infrastructure/pulumi-iac/
- [참조, Pulumi ESC] pulumi_esc_inline_syntax: `${aws.secrets.api-key}` / `${stripeApiKey}` / `fn::secret: sk_live_abc123` / `fn::open::aws-secrets:`
  - 위치: 인라인 `environment.values` 블록 안만 (ESC 환경 정의 문법)
  - 해석 시점: 환경 open 시 ESC가 평가. 이름 모양: `${경로}`: values 안 속성 경로; `fn::open::<provider>`: aws-login, aws-secrets 등 provider별. 따옴표: YAML
  - 주의: `config:` 아래에 쓰면 리터럴
  - 주의: fn::secret 평문은 저장 시 ciphertext로 바뀜
  - 출처: https://www.pulumi.com/docs/esc/environments/syntax/ , https://www.pulumi.com/docs/esc/integrations/dynamic-secrets/aws-secrets/
- [암호문] pulumi_secure_value: `secure: AAABAJcNQDPX5IKQc3Tn` / `secure: v1:LToJ+3kqSG30mW3P:6F1Gm7QFBUwKOBPBz`
  - 위치: config 값 자리 (`<ns>:<key>: {secure: ...}`)
  - 해석 시점: pulumi가 secretsprovider 키로 복호화. 이름 모양: 암호문 (passphrase는 `v1:<nonce>:<ct>`, 클라우드 KMS/서비스는 base64). 따옴표: YAML 매핑
  - 주의: 참조가 아니라 암호문 (값이 파일에 있음)
  - 주의: `secretsprovider: awskms://alias/x` / `hashivault://path`는 키 위치 URL (참조)
  - 출처: https://www.pulumi.com/docs/iac/concepts/projects/stack-settings-file/#secretsprovider , https://www.pulumi.com/docs/iac/concepts/secrets/
- 생성기 위치: 생성기 host yaml_pulumi: `config:` 아래 `<ns>:<key>: value`. 이 위치의 `${X}`는 리터럴 config 문자열 (치환 없음)

### CloudFormation 템플릿
- 읽는 프로그램: AWS CloudFormation, AWS SAM / AWS::Include transform (동적 참조는 transform 뒤 해석)
- 생성기 host style: yaml_cfn
- [참조] cfn_dynamic_reference_ssm: `{{resolve:ssm:/app/prod/api-url}}` / `{{resolve:ssm:golden-ami:2}}` / `{{resolve:ssm:/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-6.1-x86_64}}`
  - 위치: 리소스 속성 값 (문자열 안 일부 가능). UserData·CloudFormation::Init 메타데이터는 미지원
  - 해석 시점: 스택 생성/업데이트 시. 이름 모양: 파라미터 이름 `[a-zA-Z0-9_.\-/]+`, 선택 `:<version>`. 따옴표: YAML에서 `{`로 시작하므로 따옴표 필요
  - 주의: 템플릿당 최대 60개
  - 주의: `\`로 끝나면 해석 실패
  - 출처: https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/dynamic-references-ssm.html , https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/dynamic-references.html
- [참조] cfn_dynamic_reference_ssm_secure: `{{resolve:ssm-secure:IAMUserPassword:10}}` / `{{resolve:ssm-secure:/app/prod/db-password}}`
  - 위치: ssm-secure 지원 리소스 속성만 (문서 표: RDS DBInstance/DBCluster MasterUserPassword, IAM User LoginProfile Password, ElastiCache ReplicationGroup AuthToken, DirectoryService Password 등)
  - 해석 시점: 스택 작업 시. 이름 모양: 파라미터 이름 `[a-zA-Z0-9_.\-/]+`. 따옴표: 따옴표 필요
  - 주의: custom resource에서는 secure 동적 참조 불가
  - 주의: 다른 계정 파라미터 불가
  - 출처: https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/dynamic-references-ssm-secure-strings.html
- [참조] cfn_dynamic_reference_secretsmanager: `{{resolve:secretsmanager:MySecret}}` / `{{resolve:secretsmanager:MySecret:SecretString:password}}` / `{{resolve:secretsmanager:MySecret::::}}` / `{{resolve:secretsmanager:MySecret:SecretString:password:AWSPREVIOUS}}` / `{{resolve:secretsmanager:arn:aws:secretsmanager:us-west-2:123456789012:secret:MySecret:SecretString:password}}`
  - 위치: 모든 리소스 속성 (custom resource 제외)
  - 해석 시점: 스택 작업 시 (값 바뀌어도 자동 반영 안 됨). 이름 모양: secret 이름 또는 ARN, `SecretString`, json-key(`:` 불가), version-stage, version-id. 따옴표: 따옴표 필요
  - 주의: `{{resolve:...}}`는 Mappings/Parameters 기본값에서 해석된다는 문서 없음 (리소스 속성용)
  - 출처: https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/dynamic-references-secretsmanager.html , https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/dynamic-references.html
- [참조] cfn_ref_sub: `!Ref DBPassword` / `{"Ref": "DBPassword"}` / `!Sub '${DBPassword}'` / `!Sub 'https://${ApiHost}/v1?key=${ApiKey}'` / `!Sub '${AWS::StackName}-token'`
  - 위치: Resources/Outputs/Conditions 안 값 (Mappings에는 불가)
  - 해석 시점: 스택 작업 시. 이름 모양: 파라미터 논리 ID(영숫자), 의사 파라미터 `AWS::*`, `Res.Attr`. 따옴표: Sub 문자열은 따옴표
  - 주의: `${!Literal}`은 리터럴 `${Literal}`
  - 주의: Mappings 섹션에는 파라미터·의사 파라미터·내장 함수 불가 (문서 명시)
  - 주의: `NoEcho: true` 파라미터 + `AWS::SSM::Parameter::Value<String>` 타입은 SSM 파라미터 이름을 받아 값으로 해석
  - 참조 아님: `!Sub '${!Literal}'`
  - 출처: https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/intrinsic-function-reference-sub.html , https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/intrinsic-function-reference-ref.html , https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/mappings-section-structure.html , https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/cloudformation-supplied-parameter-types.html
- 생성기 위치: 생성기 host yaml_cfn: `Mappings.<Group>.Config.<key>`. Mappings에는 내장 함수(!Ref/!Sub) 불가 → 이 위치의 `!Ref`는 템플릿 검증 오류. 동적 참조 `{{resolve:...}}`는 Mappings 문자열로 넣으면 문서상 해석 대상 아님(리터럴 취급 여부 문서 없음)

### Ansible inventory/hosts, `group_vars/`, `host_vars/`
- 읽는 프로그램: ansible (Jinja2 템플릿, 변수 사용 시점에 평가)
- 생성기 host style: ini_ansible, yaml
- [참조] ansible_jinja_var: `{{ vault_api_token }}` / `{{ api_token }}` / `{{ hostvars['db1'].db_password }}`
  - 위치: 변수 값 어디든 (YAML vars, INI inventory 값)
  - 해석 시점: 변수를 사용하는 task/template 렌더 시 (lazy). 이름 모양: 변수 이름 (문자/숫자/`_`, 문자로 시작). 따옴표: YAML에서 `{`로 시작하면 반드시 따옴표 (`foo: "{{ var }}"`)
  - 주의: `!unsafe` 태그 값은 템플릿 처리 안 됨 (리터럴)
  - 참조 아님: `${API_TOKEN}`
  - 출처: https://github.com/ansible/ansible-documentation/blob/devel/docs/docsite/rst/reference_appendices/YAMLSyntax.rst#L215-L229 , https://github.com/ansible/ansible-documentation/blob/devel/docs/docsite/rst/playbook_guide/playbooks_advanced_syntax.rst#L12-L35
- [참조] ansible_lookup: `{{ lookup('ansible.builtin.env', 'API_TOKEN') }}` / `{{ lookup('env', 'API_TOKEN') }}` / `{{ lookup('file', '/etc/app/token') }}` / `{{ lookup('community.hashi_vault.vault_kv2_get', 'app', engine_mount_point='kv') }}` / `{{ lookup('amazon.aws.aws_ssm', '/app/prod/api_token') }}` / `{{ lookup('amazon.aws.aws_secret', 'DbSecret') }}` …
  - 위치: 변수 값 어디든
  - 해석 시점: 사용 시점에 controller에서 lookup 플러그인 실행. 이름 모양: 플러그인 FQCN 또는 짧은 이름 + 인자 (환경변수 이름, 파일 경로, secret 경로/이름). 따옴표: YAML에서 따옴표 필수, 안쪽 인자는 반대 따옴표
  - 주의: lookup 결과는 unsafe로 표시되어 재템플릿 안 됨
  - 출처: https://github.com/ansible/ansible-documentation/blob/devel/docs/docsite/rst/playbook_guide/playbooks_lookups.rst , https://github.com/ansible/ansible/blob/devel/lib/ansible/plugins/lookup/env.py#L30-L45 , https://github.com/ansible/ansible/blob/devel/lib/ansible/plugins/lookup/file.py , https://github.com/ansible-collections/community.hashi_vault/blob/main/plugins/lookup/vault_kv2_get.py#L50-L70 , https://github.com/ansible-collections/amazon.aws/blob/main/plugins/lookup/ssm_parameter.py#L85-L110 , https://github.com/ansible-collections/amazon.aws/blob/main/plugins/lookup/secretsmanager_secret.py#L80-L110
- [암호문] ansible_vault_inline: `!vault |⏎  $ANSIBLE_VAULT;1.1;AES256⏎  62313365396662343061393464336163383764373764613633653634306231386433626436623361`
  - 위치: YAML 변수 값
  - 해석 시점: 사용 시 vault 비밀번호로 복호화. 이름 모양: -. 따옴표: YAML 태그 + 블록 스칼라
  - 주의: 참조가 아니라 암호문 (값이 파일에 있음)
  - 출처: https://github.com/ansible/ansible-documentation/blob/devel/docs/docsite/rst/vault_guide/vault_using_encrypted_content.rst
- 생성기 위치: 생성기 host ini_ansible(`[group:vars]` key=value) / yaml(group_vars). INI 값 `{{ lookup('env','X') }}`도 사용 시점에 템플릿됨(공백 포함 값은 따옴표)

### `*.pkr.hcl` (Packer)
- 읽는 프로그램: packer (HCL2)
- 생성기 host style: hcl_locals
- [참조] packer_expression_reference: `var.api_key` / `local.api_token` / `data.amazon-secretsmanager.app.value` / `data.amazon-secretsmanager.app.secret_string` / `data.amazon-parameterstore.api_key.value` / `"${var.api_key}"`
  - 위치: locals/source/build 블록 값
  - 해석 시점: packer build 시. 이름 모양: Terraform과 같은 식별자, data는 `data.<type>.<name>.<attr>`. 따옴표: 따옴표 밖 표현식 또는 `"${}"`
  - 주의: PKR_VAR_<name> 환경변수로 변수 주입
  - 출처: https://developer.hashicorp.com/packer/docs/templates/hcl_templates/variables , https://developer.hashicorp.com/packer/integrations/hashicorp/amazon/latest/components/data-source/secretsmanager , https://developer.hashicorp.com/packer/integrations/hashicorp/amazon/latest/components/data-source/parameterstore
- [참조] packer_secret_functions: `vault("/secret/data/hello", "foo")` / `aws_secretsmanager("my_secret", null)` / `aws_secretsmanager("multikey/secret", "shell")` / `env("API_TOKEN")`
  - 위치: vault(), aws_secretsmanager(): locals 값과 variable default; env(): variable `default`에서만
  - 해석 시점: packer build 시 Vault/Secrets Manager 조회. 이름 모양: vault(path, key), aws_secretsmanager(name, key|null), env(NAME). 따옴표: 따옴표 밖 함수 호출
  - 주의: locals 안 `env("X")`는 오류 (env는 variable default 전용)
  - 주의: JSON 템플릿의 `{{env `X`}}`, `{{user `x`}}`, `{{ vault `p` `k`}}`는 legacy JSON 전용, .pkr.hcl에서 리터럴
  - 참조 아님: `` {{env `API_TOKEN`}} ``
  - 출처: https://developer.hashicorp.com/packer/docs/templates/hcl_templates/functions/contextual/env , https://developer.hashicorp.com/packer/docs/templates/hcl_templates/functions/contextual/vault , https://developer.hashicorp.com/packer/docs/templates/hcl_templates/functions/contextual/aws_secretsmanager , https://developer.hashicorp.com/packer/docs/templates/legacy_json_templates/user-variables
- 생성기 위치: 생성기 host hcl_locals: locals 블록 → `vault()`/`aws_secretsmanager()`/`var.x`는 유효, `env()`는 여기서 오류

### `Vagrantfile`
- 읽는 프로그램: vagrant (Ruby로 평가)
- 생성기 host style: ruby_vagrant
- [참조] ruby_env: `ENV['API_TOKEN']` / `ENV["API_TOKEN"]` / `ENV.fetch('API_TOKEN')` / `ENV.fetch('API_TOKEN', 'dev')` / `"Bearer #{ENV['API_TOKEN']}"` / `File.read('/run/secrets/api_token').strip`
  - 위치: Ruby 식이 올 수 있는 모든 값 자리 (따옴표 문자열 대신)
  - 해석 시점: vagrant 명령 실행 시 Vagrantfile 로드할 때. 이름 모양: 환경변수 이름. 따옴표: `#{}` 보간은 큰따옴표 문자열 안만
  - 주의: 작은따옴표 `'#{ENV["X"]}'`는 리터럴
  - 주의: `${VAR}`/`$VAR`는 Ruby 문자열에서 리터럴
  - 참조 아님: `'#{ENV["API_TOKEN"]}'` / `${API_TOKEN}`
  - 출처: https://developer.hashicorp.com/vagrant/docs/vagrantfile , https://docs.ruby-lang.org/en/3.3/ENV.html
- 생성기 위치: 생성기 host ruby_vagrant: `group = { key: 'v' }` 해시. 값 자리를 `ENV['X']`로 바꾸면 그대로 Ruby 식

### `knife.rb` (Chef, config.rb와 동일 설정)
- 읽는 프로그램: knife / chef-config (Config.from_string → instance_eval, Ruby)
- 생성기 host style: ruby_knife
- [참조] ruby_env_knife: `ENV['KNIFE_API_KEY']` / `ENV.fetch('AWS_SECRET_ACCESS_KEY')` / `"#{ENV['HOME']}/.chef/client.pem"` / `"#{current_dir}/user.pem"`
  - 위치: 설정 값 자리 (Ruby 식)
  - 해석 시점: knife 실행 시 config.rb를 Ruby로 평가. 이름 모양: 환경변수 이름. 따옴표: 보간은 큰따옴표만
  - 주의: `client_key`는 PEM 파일 경로 참조
  - 출처: https://github.com/chef/chef/blob/main/chef-config/lib/chef-config/config.rb#L53-L55 , https://github.com/chef/chef/blob/main/chef-config/lib/chef-config/workstation_config_loader.rb#L191-L192 , https://docs.chef.io/workstation/latest/tools/knife/config_rb/ , https://docs.ruby-lang.org/en/3.3/ENV.html
- 생성기 위치: 생성기 host ruby_knife: `knife[:group] = { key: 'v' }`

### Puppet Hiera yaml
- 읽는 프로그램: Hiera 5 (Puppet lookup), hiera-eyaml backend
- 생성기 host style: yaml
- [참조] hiera_interpolation: `%{lookup('profile::db::password')}` / `%{hiera('profile::db::password')}` / `%{alias('profile::api::token')}` / `%{facts.networking.domain}` / `%{trusted.certname}` / `%{::environment}` …
  - 위치: 데이터 소스(.yaml/.eyaml) 값 문자열. hiera.yaml에서는 함수 사용 불가 (변수 보간만)
  - 해석 시점: puppet lookup 시. 이름 모양: Hiera key (`::`로 네임스페이스), 변수/facts 경로. 따옴표: 함수 인자는 바깥 따옴표와 반대 따옴표
  - 주의: `%{literal('%')}`는 리터럴 `%` (참조 아님)
  - 주의: lookup/hiera 결과는 문자열이어야 함, alias는 단독일 때 타입 유지
  - 주의: `${var}`는 Hiera에서 리터럴 (Puppet 매니페스트 문법)
  - 참조 아님: `%{literal('%')}` / `${db_password}`
  - 출처: https://www.puppet.com/docs/puppet/7/hiera_merging.html#interpolation-functions
- [암호문] hiera_eyaml_encrypted: `ENC[PKCS7,MIIBiQYJKoZIhvcNAQcDoIIBejCCAXYCAQAxggEhMIIBHQIBADAFMAACAQEwDQYJ]`
  - 위치: eyaml lookup_key 계층 데이터 파일 값
  - 해석 시점: lookup 시 eyaml 키로 복호화. 이름 모양: -. 따옴표: 블록 스칼라로 여러 줄 가능
  - 주의: 참조가 아니라 암호문
  - 출처: https://github.com/voxpupuli/hiera-eyaml/blob/master/README.md
- 생성기 위치: 생성기 host yaml: 파일이 hiera.yaml(설정 파일)임 → 보간 함수 `%{lookup()}`/`%{alias()}`는 hiera.yaml에서 불가(문서 명시), 변수 보간 `%{trusted.certname}` 등만 가능. 데이터 파일(common.yaml)이라면 함수 보간도 해석됨

## CI/CD

### `.github/workflows/*.yml`
- 읽는 프로그램: GitHub Actions (expressions `${{ }}`), 러너 셸 (run:)
- 생성기 host style: yaml
- [참조] gha_expression_context: `${{ secrets.API_TOKEN }}` / `${{ secrets.GITHUB_TOKEN }}` / `${{ github.token }}` / `${{ vars.API_URL }}` / `${{ env.API_TOKEN }}` / `${{ inputs.api_token }}` …
  - 위치: context 가용 표의 key만: env, jobs.<id>.env, steps[].env, steps[].with, steps[].run, container/services credentials, jobs.<id>.secrets 등. `if:`에는 secrets 불가
  - 해석 시점: 워크플로 실행 시 runner로 보내기 전 평가. 이름 모양: secret 이름: 영숫자+`_`, `GITHUB_` 접두사 불가, 숫자 시작 불가, 대소문자 무시(대문자 저장). 따옴표: YAML 값이 `${{`로 시작해도 plain scalar 가능, 보통 따옴표 없음/큰따옴표
  - 주의: compose/Helm/GitLab에 `${{ }}`를 쓰면 다른 도구 문법
  - 주의: 표에 없는 key(최상위 임의 key 등)의 `${{ }}`는 평가되지 않음
  - 참조 아님: `${ secrets.API_TOKEN }` / `$(secrets.API_TOKEN)`
  - 출처: https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#context-availability , https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#secrets-context , https://docs.github.com/en/actions/reference/security/secrets#naming-your-secrets , https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets
- [참조] gha_secrets_inherit: `secrets: inherit`
  - 위치: reusable workflow 호출 job의 `jobs.<id>.secrets`
  - 해석 시점: 호출 시 모든 secret 전달. 이름 모양: -. 따옴표: -
  - 주의: 값 없음, 참조 방식
  - 출처: https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets
- [참조] shell_var_in_script: `$API_TOKEN` / `${API_TOKEN}` / `"$API_TOKEN"`
  - 위치: script/run/commands 문자열 안 (러너 셸이 해석)
  - 해석 시점: job 실행 시 셸. 이름 모양: 환경변수 이름. 따옴표: 셸 인용 규칙
  - 주의: Windows 러너 cmd는 `%VAR%`, PowerShell은 `$env:VAR`
  - 주의: script가 아닌 key 값의 `$VAR`는 이 CI가 확장하는 key 목록에 있을 때만 참조
  - 출처: https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html#tag_19_06_02
- 생성기 위치: 생성기 host yaml: 최상위 `<group>:` 맵. 최상위 임의 key는 context 가용 표에 없어 `${{ secrets.X }}`가 평가되지 않음 → 문법은 맞지만 해석 안 되는 위치. env:/with: 아래면 진짜 참조

### `.gitlab-ci.yml`
- 읽는 프로그램: GitLab (파이프라인 생성 시 내부 확장), GitLab Runner (os.Expand), job 셸
- 생성기 host style: yaml_gitlab
- [참조] gitlab_variable_expansion: `$API_TOKEN` / `${API_TOKEN}` / `%API_TOKEN%` / `$CI_JOB_TOKEN` / `${VAULT_ID_TOKEN}`
  - 위치: 확장 지원 keyword만 (variables, image, services:name, environment:url, include, tags, artifacts:*, cache:*, id_tokens:aud 등) + script(셸)
  - 해석 시점: GitLab 내부 확장은 job을 runner에 보내기 전, runner 확장은 job 처리 시, script는 셸 실행 시. 이름 모양: CI/CD 변수 이름. 따옴표: 따옴표 무관
  - 주의: `%VAR%`는 GitLab 내부 확장에서만 (runner os.Expand는 `$VAR`/`${VAR}`만)
  - 주의: `variables: {X: {value: '...$Y', expand: false}}`이면 리터럴
  - 주의: `$[[ inputs.x ]]`는 spec inputs 문법 (변수 아님)
  - 주의: 점으로 시작하는 hidden key는 job이 아니라 템플릿 (extends/anchor/!reference로 쓰일 때만 의미)
  - 출처: https://gitlab.com/gitlab-org/gitlab/-/blob/master/doc/ci/variables/where_variables_can_be_used.md , https://gitlab.com/gitlab-org/gitlab/-/blob/master/doc/ci/yaml/_index.md#variablesexpand
- [참조] gitlab_secrets_keyword: `vault: production/db/password` / `vault: production/db/password@ops` / `gcp_secret_manager: {name: api-token, version: 2}` / `azure_key_vault: {name: api-token, version: 00000000000000000000000000000000}` / `gitlab_secrets_manager: {name: api_token}` / `token: $VAULT_ID_TOKEN`
  - 위치: job의 `secrets.<VAR>.vault|gcp_secret_manager|azure_key_vault|gitlab_secrets_manager|token`
  - 해석 시점: job 시작 시 runner가 provider에서 조회 (기본 file 타입 변수). 이름 모양: vault 짧은 형식 `<path>/<field>[@<engine path>]`; name/version. 따옴표: YAML
  - 주의: Premium/Ultimate 기능
  - 주의: token은 id_tokens에 정의한 변수 이름 참조
  - 출처: https://gitlab.com/gitlab-org/gitlab/-/blob/master/doc/ci/yaml/_index.md#secrets , https://gitlab.com/gitlab-org/gitlab/-/blob/master/doc/ci/yaml/_index.md#secretsvault , https://gitlab.com/gitlab-org/gitlab/-/blob/master/doc/ci/yaml/_index.md#secretstoken
- [참조] gitlab_inputs_reference: `$[[ inputs.api_url ]]` / `!reference [.secrets, variables, API_TOKEN]`
  - 위치: `spec:inputs` 있는 파일의 header 아래 아무 값 / `!reference`는 keyword 값
  - 해석 시점: include/파이프라인 생성 시 (inputs가 먼저, 태그는 나중). 이름 모양: input id / [job, keyword, ...] 경로. 따옴표: YAML
  - 주의: !reference 경로에 inputs를 넣으면 리터럴로 취급되어 찾지 못함
  - 출처: https://gitlab.com/gitlab-org/gitlab/-/blob/master/doc/ci/inputs/_index.md , https://gitlab.com/gitlab-org/gitlab/-/blob/master/doc/ci/yaml/yaml_optimization.md#reference-tags
- 생성기 위치: 생성기 host yaml_gitlab: `.group:` hidden key 맵. hidden key 안 값은 job이 아니라 확장되지 않음 (extends로 상속될 때 그 job의 keyword 규칙을 따름)

### `Jenkinsfile`
- 읽는 프로그램: Jenkins Pipeline (Groovy CPS), sh/bat 단계 셸
- 생성기 host style: groovy
- [참조] jenkins_credentials_helper: `credentials('jenkins-aws-secret-key-id')` / `credentials("api-token")`
  - 위치: declarative `environment {}` 블록 값만
  - 해석 시점: 단계 실행 시 credential을 환경변수로 바인딩 (username/password는 _USR/_PSW 추가). 이름 모양: Jenkins credential ID. 따옴표: Groovy 문자열 인자
  - 주의: environment 밖(스크립트 Groovy 변수 등)에서 credentials()는 declarative helper 아님
  - 출처: https://github.com/jenkins-infra/jenkins.io/blob/master/content/doc/book/pipeline/jenkinsfile.adoc#L400-L465 , https://github.com/jenkins-infra/jenkins.io/blob/master/content/doc/book/pipeline/syntax.adoc#L508
- [참조] jenkins_with_credentials: `string(credentialsId: 'api-token', variable: 'TOKEN')` / `usernamePassword(credentialsId: 'db', usernameVariable: 'DB_USER', passwordVariable: 'DB_PASS')` / `file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')` / `sshUserPrivateKey(credentialsId: 'deploy-key', keyFileVariable: 'KEY')`
  - 위치: `withCredentials([...])` 바인딩 목록
  - 해석 시점: 블록 안에서만 환경변수로 바인딩. 이름 모양: credential ID + 바인딩할 변수 이름. 따옴표: Groovy 인자
  - 주의: 바인딩 함수 이름은 credentials-binding 플러그인 정의
  - 출처: https://github.com/jenkins-infra/jenkins.io/blob/master/content/doc/book/pipeline/jenkinsfile.adoc#L550-L660 , https://github.com/jenkinsci/credentials-binding-plugin/blob/master/README.md
- [참조] groovy_env_interpolation: `"${env.API_TOKEN}"` / `"$API_TOKEN"` / `env.API_TOKEN` / `params.API_TOKEN` / `"${params.API_TOKEN}"`
  - 위치: Groovy 식 자리 / 큰따옴표 GString
  - 해석 시점: Groovy 평가 시 (sh에 넘기기 전). 이름 모양: env/params 이름. 따옴표: 보간은 큰따옴표만
  - 주의: `'...$TOKEN'`(작은따옴표) sh 스크립트는 셸이 확장 → 문서 권장
  - 주의: credential을 GString 보간하면 경고 (값이 명령행에 남음)
  - 참조 아님: `'${env.API_TOKEN}'`
  - 출처: https://github.com/jenkins-infra/jenkins.io/blob/master/content/doc/book/pipeline/jenkinsfile.adoc#L684-L771
- 생성기 위치: 생성기 host groovy: `pipeline {` 앞 `def group = [key: 'v']` 맵. `key: env.API_TOKEN`은 유효 Groovy, `credentials('id')`는 environment 블록 밖이라 declarative helper가 아님

### Jenkins `credentials.xml`
- 읽는 프로그램: Jenkins core (XStream, hudson.util.Secret)
- 생성기 host style: xml
- 참조 문법 없음: credentials.xml(XStream 직렬화)에는 외부 참조 문법이 없음. 비밀값은 `{base64}` 암호문으로 파일 안에 있음. `${...}` 치환은 JCasC(jenkins.yaml) 기능이라 이 파일에서는 리터럴
- [암호문] jenkins_secret_ciphertext: `{AQAAABAAAAAQ1/JHKggxIlBcuVqegoa2AdyVaNvjWIFk430/vI4jEBM=}`
  - 위치: Secret 타입 필드 (`<secret>`, `<password>`, `<privateKey>` 등)
  - 해석 시점: Jenkins 로드 시 master key로 복호화. 이름 모양: -. 따옴표: XML 텍스트
  - 주의: 참조가 아니라 암호문 (값이 파일에 있음)
  - 주의: JCasC `${VAR}`, `${file:/path}`, `${readFile:...}`, `^${}` 이스케이프는 jenkins.yaml 문법, credentials.xml에서는 리터럴
  - 출처: https://github.com/jenkinsci/jenkins/blob/master/core/src/main/java/hudson/util/Secret.java#L158-L165 , https://github.com/jenkinsci/configuration-as-code-plugin/blob/master/docs/features/secrets.adoc
- 생성기 위치: 생성기 host xml: 임의 element/attribute. 어떤 위치든 `${VAR}`는 리터럴

### `.circleci/config.yml`
- 읽는 프로그램: CircleCI config processing (2.1 parameters), job 셸 (bash)
- 생성기 host style: yaml
- [참조] circleci_parameters: `<< parameters.api_token >>` / `<< pipeline.parameters.api_url >>` / `<< pipeline.git.branch >>` / `${<< parameters.secret-key >>}`
  - 위치: config 2.1 job/command/executor 안 값 어디든
  - 해석 시점: config 컴파일 시 (job 실행 전). 이름 모양: 파라미터 이름 (`env_var_name` 타입이면 값이 환경변수 이름). 따옴표: YAML
  - 주의: `env_var_name` 파라미터는 `${<< parameters.x >>}`로 셸 변수 참조를 만든다
  - 출처: https://circleci.com/docs/reusing-config/ , https://circleci.com/docs/reference/variables/
- [참조] circleci_env_in_docker_auth: `$DOCKERHUB_PASSWORD` / `${DOCKERHUB_PASSWORD}`
  - 위치: `docker[].auth.username/password` (Private Images 예외)와 `run` 셸 명령
  - 해석 시점: image pull 시 / 셸 실행 시. 이름 모양: project/context 환경변수 이름. 따옴표: 따옴표 무관
  - 주의: 그 밖의 config 값(`working_directory` 등)에서 `$VAR`는 문서상 보간 안 되는 리터럴
  - 주의: `context: <name>`은 context 이름 참조
  - 출처: https://circleci.com/docs/guides/security/env-vars/ , https://circleci.com/docs/guides/security/contexts/
- 생성기 위치: 생성기 host yaml: 최상위 임의 맵. CircleCI는 config 값에서 `$VAR`를 보간하지 않으므로 리터럴. `<< pipeline.parameters.x >>`는 2.1에서 config 어디서나 치환

### `.travis.yml`
- 읽는 프로그램: Travis CI build script 생성기, bash
- 생성기 host style: yaml
- [암호문] travis_secure: `secure: "ABC5OwLpwB7L6Ca...."`
  - 위치: env 항목, deploy/notification 옵션 값
  - 해석 시점: 빌드 시 repo 키로 복호화 후 bash로 평가. 이름 모양: -. 따옴표: 큰따옴표 문자열
  - 주의: 참조가 아니라 암호문
  - 출처: https://github.com/travis-ci/docs-travis-ci-com/blob/master/user/encryption-keys.md#L118-L200
- [참조] travis_env_bash_expansion: `API_URL=https://$API_HOST/v1` / `TOKEN=$GITHUB_TOKEN` / `TOKEN=${GITHUB_TOKEN}`
  - 위치: `env:`/`env.global`/`env.jobs` 항목 (`KEY=VALUE` 문자열), script 명령
  - 해석 시점: 빌드 스크립트에서 bash export 시. 이름 모양: 환경변수 이름 (repo 설정 변수 포함). 따옴표: 값은 그대로 스크립트에 들어가므로 bash 특수문자 이스케이프 필요
  - 주의: deploy 옵션을 생략하면 dpl v2가 `<PROVIDER>_<OPTION>` 환경변수를 읽음 (값 없음)
  - 출처: https://github.com/travis-ci/docs-travis-ci-com/blob/master/user/environment-variables.md#L30-L45 , https://github.com/travis-ci/docs-travis-ci-com/blob/master/_includes/deploy/secrets.md
- 생성기 위치: 생성기 host yaml: 최상위 임의 맵. Travis가 쓰지 않는 key라 `$VAR`는 리터럴

### `bitbucket-pipelines.yml`
- 읽는 프로그램: Bitbucket Pipelines, step 셸
- 생성기 host style: yaml
- [참조] bitbucket_env_var: `$DOCKER_HUB_PASSWORD` / `$AWS_SECRET_KEY` / `${API_KEY}`
  - 위치: step script, pipe variables, `image.username/password/email`, `image.aws.access-key/secret-key`
  - 해석 시점: step 실행/이미지 pull 시. 이름 모양: 영숫자+`_`, 숫자 시작 불가, 대소문자 구분. 따옴표: 따옴표 무관
  - 주의: Windows 러너는 `$env:VAR`
  - 출처: https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/ , https://support.atlassian.com/bitbucket-cloud/docs/use-docker-images-as-build-environments/
- [참조] bitbucket_yaml_template: `${{IMAGE_NAME}}` / `${{ENVIRONMENT}}`
  - 위치: YAML 값 어디든 (image, caches, step name 등)
  - 해석 시점: 파이프라인 YAML 처리 시. 이름 모양: workspace/repository 변수, 일부 BITBUCKET_* 기본 변수. 따옴표: -
  - 주의: Secured 변수와 런타임 변수는 지원 안 됨 → `${{API_KEY}}`(secured)는 해석 안 됨
  - 주의: GitHub Actions의 `${{ secrets.X }}`와 모양이 비슷하지만 다른 문법 (공백·context 없음)
  - 출처: https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/#yaml-templating
- 생성기 위치: 생성기 host yaml: 최상위 임의 맵. `${{VAR}}` 템플릿은 YAML 값 어디든 적용된다고 문서에 있으나 secured 변수는 불가

### `azure-pipelines.yml`
- 읽는 프로그램: Azure Pipelines (template 컴파일 + agent 런타임)
- 생성기 host style: yaml
- [참조] azure_macro: `$(apiToken)` / `$(API_TOKEN)` / `$(Build.SourceBranch)` / `$(my-kv-secret)`
  - 위치: stages/jobs/steps의 task input과 다른 variable 값 (오른쪽 값만, key 불가). resources/trigger 등 컴파일 시 keyword는 불가
  - 해석 시점: 각 task 실행 직전 agent가 치환 (없으면 그대로 남음). 이름 모양: 문자/숫자/`.`/`_` (Key Vault 연결 시 `-` 포함 secret 이름). 따옴표: 따옴표 무관
  - 주의: secret 변수는 env로 자동 노출 안 됨 → `env: {TOKEN: $(apiToken)}`로 매핑
  - 주의: bash 안 `$(cmd)` 명령 치환과 같은 모양 (없는 변수면 그대로 셸로 감)
  - 주의: `endpoint`, `input`, `secret`, `path`, `securefile` 접두사 예약
  - 출처: https://learn.microsoft.com/en-us/azure/devops/pipelines/process/variables?view=azure-devops#understand-variable-syntax , https://learn.microsoft.com/en-us/azure/devops/pipelines/process/variables?view=azure-devops#macro-syntax-variables , https://learn.microsoft.com/en-us/azure/devops/pipelines/process/set-secret-variables?view=azure-devops , https://learn.microsoft.com/en-us/azure/devops/pipelines/release/key-vault-in-own-project?view=azure-devops
- [참조] azure_template_expression: `${{ variables.apiToken }}` / `${{ variables['API_TOKEN'] }}` / `${{ parameters.apiToken }}`
  - 위치: YAML 어디든 (key 포함)
  - 해석 시점: 파이프라인 컴파일 시 (런타임 전). 이름 모양: 변수/파라미터 이름. 따옴표: -
  - 주의: secret 변수는 컴파일 시 값이 없음
  - 주의: GitHub Actions `${{ secrets.X }}`와 모양 비슷, Azure에는 secrets context 없음
  - 출처: https://learn.microsoft.com/en-us/azure/devops/pipelines/process/variables?view=azure-devops#template-expression-syntax
- [참조] azure_runtime_expression: `$[variables.apiToken]` / `$[ variables['API_TOKEN'] ]`
  - 위치: variables 값과 condition 전체 (값 전체를 차지해야 함)
  - 해석 시점: 런타임. 이름 모양: 변수 이름. 따옴표: -
  - 주의: 값 일부로 쓰면 리터럴
  - 출처: https://learn.microsoft.com/en-us/azure/devops/pipelines/process/variables?view=azure-devops#runtime-expression-syntax
- [참조] azure_variable_group: `- group: prod-keyvault-secrets`
  - 위치: `variables:` 리스트 항목
  - 해석 시점: 실행 시 variable group(Key Vault 연결 가능) 값을 변수로 로드. 이름 모양: variable group 이름. 따옴표: -
  - 주의: 값 없음, 참조
  - 출처: https://learn.microsoft.com/en-us/azure/devops/pipelines/release/key-vault-in-own-project?view=azure-devops
- 생성기 위치: 생성기 host yaml: 최상위 임의 맵. 최상위 임의 key는 task input이 아니라 macro 확장 대상 아님. `${{ }}` template 식은 YAML 어디든 컴파일 시 평가

### `buildspec.yml`
- 읽는 프로그램: AWS CodeBuild
- 생성기 host style: yaml
- [참조, key 한정] codebuild_parameter_store: `/myapp/prod/api-token` / `/CodeBuild/dockerLoginPassword` / `api_token`
  - 위치: `env.parameter-store.<KEY>` 값만
  - 해석 시점: 빌드 시작 시 SSM 조회 후 환경변수 <KEY>로 주입. 이름 모양: SSM 파라미터 이름 (경로형 `/a/b`). 따옴표: YAML 문자열
  - 주의: 다른 key에서는 그냥 경로 문자열
  - 출처: https://docs.aws.amazon.com/codebuild/latest/userguide/build-spec-ref.html#build-spec.env.parameter-store
- [참조, key 한정] codebuild_secrets_manager: `TestSecret:MY_SECRET_VAR` / `prod/app:api_token` / `prod/app:api_token:AWSCURRENT` / `arn:aws:secretsmanager:us-east-1:123456789012:secret:prod/app-AbCdEf:api_token`
  - 위치: `env.secrets-manager.<KEY>` 값만
  - 해석 시점: 빌드 시작 시 Secrets Manager 조회. 이름 모양: `<secret-id>:<json-key>:<version-stage>:<version-id>` (뒤 3개 선택). 따옴표: YAML 문자열 (예시는 큰따옴표)
  - 주의: `env.variables`는 평문 (비밀 비권장 문서 명시)
  - 출처: https://docs.aws.amazon.com/codebuild/latest/userguide/build-spec-ref.html#build-spec.env.secrets-manager
- [참조] shell_var_in_script: `$API_TOKEN` / `${API_TOKEN}` / `"$API_TOKEN"`
  - 위치: script/run/commands 문자열 안 (러너 셸이 해석)
  - 해석 시점: job 실행 시 셸. 이름 모양: 환경변수 이름. 따옴표: 셸 인용 규칙
  - 주의: Windows 러너 cmd는 `%VAR%`, PowerShell은 `$env:VAR`
  - 주의: script가 아닌 key 값의 `$VAR`는 이 CI가 확장하는 key 목록에 있을 때만 참조
  - 출처: https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html#tag_19_06_02
- 생성기 위치: 생성기 host yaml: 최상위 임의 맵. 참조 해석은 env.parameter-store / env.secrets-manager 아래에서만

### `cloudbuild.yaml`
- 읽는 프로그램: Cloud Build
- 생성기 host style: yaml
- [참조] gcb_substitution: `$_API_URL` / `${_API_URL}` / `$PROJECT_ID` / `${PROJECT_ID}` / `$COMMIT_SHA` / `$BUILD_ID`
  - 위치: steps(args, env, dir 등)와 images 값
  - 해석 시점: 빌드 시작 시. 이름 모양: 사용자 정의는 `_[A-Z0-9_]+`, built-in은 고정 목록. 따옴표: 따옴표 무관
  - 주의: `$$`는 리터럴 `$` (`$$FOO` → `$FOO`)
  - 주의: dynamicSubstitutions: true일 때 bash 파라미터 확장 적용
  - 참조 아님: `$$API_TOKEN`
  - 출처: https://cloud.google.com/build/docs/configuring-builds/substitute-variable-values
- [참조] gcb_secret_manager: `projects/my-project/secrets/api-token/versions/latest` / `projects/$PROJECT_ID/secrets/mySecret/versions/3` / `$$API_TOKEN`
  - 위치: `availableSecrets.secretManager[].versionName` 값 / step args 안 `$$VAR` + `secretEnv: [VAR]`
  - 해석 시점: 빌드 시 Secret Manager 조회, step 실행 시 셸이 `$VAR` 확장. 이름 모양: secret 리소스 경로 / env 이름. 따옴표: args는 `$$`로 써야 Cloud Build 치환을 피하고 셸로 감
  - 주의: `availableSecrets.inline[].kmsKeyName` + `envMap`은 KMS 암호문 (참조 아님)
  - 출처: https://cloud.google.com/build/docs/securing-builds/use-secrets
- 생성기 위치: 생성기 host yaml: 최상위 임의 맵. 치환은 steps/images 값에 적용되므로 최상위 임의 key의 `$_X`는 해석 위치 아님(문서상 적용 범위가 steps·images)

### `.drone.yml`
- 읽는 프로그램: Drone (envsubst 사전 치환 → YAML 파싱), Drone secret 확장 (vault/k8s/aws)
- 생성기 host style: yaml
- [참조] drone_from_secret: `from_secret: docker_password` / `{from_secret: api_token}`
  - 위치: `steps[].environment.<VAR>` 값, `steps[].settings.<key>` 값
  - 해석 시점: step 시작 시 secret 저장소에서 주입. 이름 모양: secret 이름. 따옴표: YAML 매핑
  - 주의: `image_pull_secrets: [name]`도 secret 이름 참조
  - 출처: https://docs.drone.io/secret/repository/ , https://github.com/drone/drone-yaml/blob/master/yaml/param.go#L21-L23
- [참조] drone_external_secret: `get: {path: secrets/data/docker, name: password}`
  - 위치: `kind: secret` 문서의 `get`
  - 해석 시점: 실행 시 secret 확장이 외부 저장소 조회. 이름 모양: 경로 + key 이름. 따옴표: YAML
  - 주의: 이 문서 `name:`으로 다시 from_secret 참조
  - 출처: https://docs.drone.io/secret/external/vault/ , https://github.com/drone/drone-yaml/blob/master/yaml/secret.go#L25-L42
- [참조] drone_substitution: `${DRONE_COMMIT_SHA}` / `${DRONE_COMMIT_SHA:0:8}` / `${DRONE_TAG##v}` / `${DRONE_BRANCH/\//-}` / `${DRONE_TAG=latest}` / `${DRONE_TAG:-latest}`
  - 위치: 파일 전체 텍스트 (YAML 파싱 전)
  - 해석 시점: 파이프라인 파싱 전. 이름 모양: repo/build 메타데이터 `DRONE_*`. 따옴표: 결과가 YAML 특수문자를 만들면 따옴표 필요
  - 주의: `$${VAR}`는 리터럴 `${VAR}`
  - 주의: secret은 이 치환 대상 아님 (메타데이터만)
  - 참조 아님: `$${GOARCH}`
  - 출처: https://docs.drone.io/pipeline/environment/substitution/ , https://github.com/drone/envsubst/blob/master/readme.md
- 생성기 위치: 생성기 host yaml: 최상위 임의 맵. from_secret은 environment/settings 아래에서만 해석. `${DRONE_*}`는 파일 어디든 치환

## 클라우드 CLI 자격증명

### `~/.aws/credentials`
- 읽는 프로그램: botocore / AWS CLI / AWS SDK (shared credentials file)
- 생성기 host style: ini
- 참조 문법 없음: botocore는 shared 파일을 configparser.RawConfigParser로 읽음 → `%(x)s` 보간 없음, `$VAR`도 리터럴. 키 값(aws_access_key_id 등)은 그대로 사용. credential_process/source_profile/role_arn 같은 간접 지정은 문서상 shared config 파일 설정
  - 근거: https://github.com/boto/botocore/blob/develop/botocore/configloader.py#L136-L150 , https://docs.aws.amazon.com/sdkref/latest/guide/feature-process-credentials.html
- 생성기 위치: 생성기 host ini: `[group]` + `key = value`. 어떤 `$VAR`/`%(x)s`도 리터럴

### `~/.aws/config`
- 읽는 프로그램: botocore / AWS CLI / AWS SDK (shared config file)
- 생성기 host style: ini
- [참조] aws_credential_process: `credential_process = /opt/bin/awscreds-custom --username helen` / `credential_process = "/path/to/credentials.sh" parameterWithoutSpaces "parameter with spaces"` / `credential_process = aws_signing_helper credential-process --certificate /etc/pki/cert.pem`
  - 위치: profile 섹션의 `credential_process`
  - 해석 시점: 자격증명 필요 시 외부 명령 실행 (stdout JSON). 이름 모양: 경로/파일명은 `A-Za-z0-9-_./\` 와 공백만. 따옴표: 공백 있는 경로/인자는 큰따옴표
  - 주의: 문자열에 `$HOME`, `%USERPROFILE%` 같은 환경변수를 넣지 말 것, `~` 불가 (문서 명시)
  - 주의: provider chain에서 뒤쪽 순서
  - 참조 아님: `credential_process = $HOME/bin/creds`
  - 출처: https://docs.aws.amazon.com/sdkref/latest/guide/feature-process-credentials.html
- [참조] aws_profile_indirection: `source_profile = prod-base` / `credential_source = Ec2InstanceMetadata` / `credential_source = Environment` / `credential_source = EcsContainer` / `web_identity_token_file = /var/run/secrets/eks.amazonaws.com/serviceaccount/token` / `sso_session = my-sso`
  - 위치: profile 섹션 (role_arn과 함께)
  - 해석 시점: AssumeRole 시 다른 profile/환경/IMDS/토큰 파일 사용. 이름 모양: profile 이름 / 고정 enum / 파일 경로. 따옴표: 따옴표 없음
  - 주의: credential_source와 source_profile 동시 사용 불가
  - 출처: https://docs.aws.amazon.com/sdkref/latest/guide/feature-assume-role-credentials.html
- 생성기 위치: 생성기 host ini: 임의 `[group]` 섹션. RawConfigParser라 `$VAR`는 리터럴. 위 key들은 profile 섹션에서만 의미

### GCP 서비스 계정 키 JSON
- 읽는 프로그램: google-auth (service_account.Credentials.from_service_account_info)
- 생성기 host style: json
- 참조 문법 없음: type=service_account 키 파일은 private_key, client_email 등을 그대로 읽는 고정 JSON. 치환/참조 문법 없음 (값이 키 자체)
  - 근거: https://github.com/googleapis/google-auth-library-python/blob/main/google/oauth2/service_account.py
- 생성기 위치: 생성기 host json: 추가 객체. 값의 `${X}`는 리터럴

### `application_default_credentials.json`
- 읽는 프로그램: google-auth (ADC: authorized_user / service_account / external_account / impersonated_service_account)
- 생성기 host style: json
- [참조] gcp_external_account_credential_source: `"credential_source": {"file": "/var/run/saml/assertion/token"}` / `"credential_source": {"url": "http://localhost:5000/token", "format": {"type": "json", "subject_token_field_name": "id_token"}}` / `"credential_source": {"environment_id": "aws1", "region_url": "http://169.254.169.254/latest/meta-data/placement/availability-zone", "url": "http://169.254.169.254/latest/meta-data/iam/security-credentials", "regional_cred_verification_url": "https://sts.{region}.amazonaws.com?Action=GetCallerIdentity&Version=2011-06-15"}` / `"credential_source": {"executable": {"command": "/path/to/executable --arg1=value1", "timeout_millis": 5000}}`
  - 위치: type=external_account 파일의 `credential_source` (file / url+headers+format / environment_id aws1 / executable)
  - 해석 시점: 토큰 요청 시 파일 읽기/URL 호출/AWS 서명/명령 실행 후 STS 교환. 이름 모양: 파일 경로, URL, `aws1`, 실행 명령. 따옴표: JSON
  - 주의: executable은 GOOGLE_EXTERNAL_ACCOUNT_ALLOW_EXECUTABLES=1 필요 (pluggable.py)
  - 주의: service_account_impersonation_url은 SA 이메일 참조 (비밀 아님)
  - 출처: https://google.aip.dev/auth/4117 , https://github.com/googleapis/google-auth-library-python/blob/main/google/auth/identity_pool.py , https://github.com/googleapis/google-auth-library-python/blob/main/google/auth/pluggable.py
- 생성기 위치: 생성기 host json: 추가 객체. credential_source 밖 값은 리터럴

### `~/.azure/`
- 읽는 프로그램: Azure CLI (MSAL 캐시 JSON, azureProfile.json), knack config (`~/.azure/config` INI)
- 생성기 host style: json
- 참조 문법 없음: JSON 파일(msal_token_cache.json, azureProfile.json, service_principal_entries.json)은 MSAL/CLI가 쓰는 캐시. 치환·참조 문법 없음
- [참조, knack (az config)] knack_configparser_interpolation: `%(account)s` / `%(storage_key)s`
  - 위치: `~/.azure/config` INI 값만 (JSON 파일 아님)
  - 해석 시점: az 실행 시 configparser.ConfigParser(BasicInterpolation)가 읽을 때. 이름 모양: 같은 섹션 또는 DEFAULT의 옵션 이름. 따옴표: -
  - 주의: `%%`는 리터럴 `%`; 단독 `%`가 든 값은 InterpolationSyntaxError
  - 주의: 같은 파일 안 다른 값 참조일 뿐 외부 비밀 저장소 아님
  - 주의: 환경변수 `AZURE_<SECTION>_<KEY>`가 파일 값을 덮어씀 (파일 밖)
  - 출처: https://github.com/microsoft/knack/blob/dev/knack/config.py#L193 , https://docs.python.org/3/library/configparser.html#configparser.BasicInterpolation , https://learn.microsoft.com/en-us/cli/azure/azure-cli-configuration
- 생성기 위치: 생성기 host json: 이 섹션 파일은 JSON만 생성 → 참조 문법 없음 (INI config의 %(x)s만 예외)

### `~/.oci/config`
- 읽는 프로그램: OCI SDK/CLI (configparser.ConfigParser(interpolation=None))
- 생성기 host style: ini_tight
- [참조] oci_file_path_refs: `key_file = ~/.oci/oci_api_key.pem` / `security_token_file = ~/.oci/sessions/DEFAULT/token`
  - 위치: `key_file`, `security_token_file` 값
  - 해석 시점: SDK 로드 시 파일 읽음 (`~` expanduser). 이름 모양: 파일 경로. 따옴표: 따옴표 없음
  - 주의: interpolation=None이라 `%(x)s`, `$VAR` 모두 리터럴
  - 출처: https://github.com/oracle/oci-python-sdk/blob/master/src/oci/config.py#L105 , https://docs.oracle.com/en-us/iaas/Content/API/Concepts/sdkconfig.htm
- 생성기 위치: 생성기 host ini_tight: `[group]` key=value. 참조 해석 없음

### `~/.s3cfg`
- 읽는 프로그램: s3cmd (자체 ConfigParser, S3/Config.py)
- 생성기 host style: ini
- [참조] s3cmd_env_reference: `$AWS_SECRET_ACCESS_KEY` / `$S3_ACCESS_KEY`
  - 위치: s3cmd가 아는 옵션(option_list)의 값 전체
  - 해석 시점: 설정 로드 시 update_option이 `os.getenv(value[1:])`로 치환. 이름 모양: 환경변수 이름 (`$` 뒤 전부). 따옴표: 값 전체가 `$`로 시작해야 함 (따옴표로 감싼 값도 따옴표 제거 후 판정)
  - 주의: `${VAR}`는 `{VAR}`라는 이름을 찾음 (중괄호 미지원)
  - 주의: `prefix$VAR` 처럼 중간의 `$`는 리터럴
  - 주의: 알 수 없는 key(임의 섹션 key)는 update_option을 거치지 않음
  - 참조 아님: `${AWS_SECRET_ACCESS_KEY}`
  - 출처: https://github.com/s3tools/s3cmd/blob/master/S3/Config.py#L585-L591 , https://github.com/s3tools/s3cmd/blob/master/S3/Config.py#L654-L684
- 생성기 위치: 생성기 host ini: 임의 `[group]` 섹션의 임의 key → s3cmd 옵션이 아니라 env 참조 해석 안 됨 (리터럴)

### `~/.boto`
- 읽는 프로그램: boto 2 / gsutil (boto.pyami.config: py3 configparser.ConfigParser)
- 생성기 host style: ini_colon
- [참조] boto_configparser_interpolation: `%(working_dir)s/keys/app.json` / `%(gs_secret_access_key)s`
  - 위치: 값 어디든
  - 해석 시점: boto Config 로드 시 BasicInterpolation. 이름 모양: 같은 섹션 또는 DEFAULT 옵션 (기본값 working_dir, debug). 따옴표: -
  - 주의: `%%`는 리터럴 `%`
  - 주의: 파일 안 다른 값 참조 (외부 비밀 아님)
  - 주의: `gs_service_key_file`/`gs_service_client_id`는 키 파일 경로 참조
  - 출처: https://github.com/boto/boto/blob/develop/boto/compat.py#L64-L70 , https://github.com/boto/boto/blob/develop/boto/pyami/config.py#L52-L56 , https://docs.python.org/3/library/configparser.html#configparser.BasicInterpolation
- 생성기 위치: 생성기 host ini_colon: `[group]` key: value. BasicInterpolation이라 `%(x)s`는 실제로 해석, 미정의면 오류

### `rclone.conf`
- 읽는 프로그램: rclone
- 생성기 host style: ini
- [참조] rclone_file_option_expansion: `${RCLONE_CONFIG_DIR}/sa.json` / `~/.config/rclone/sa.json` / `$HOME/keys/sa.json`
  - 위치: 파일 경로 옵션(drive `service_account_file` 등 문서에 'environment variables ... expanded'가 적힌 옵션)만
  - 해석 시점: 백엔드 초기화 시. 이름 모양: 환경변수 이름 / `~`. 따옴표: 따옴표 없음
  - 주의: 일반 옵션 값(pass, token 등)은 확장 안 함
  - 주의: `pass`는 `rclone obscure`로 가린 값 (참조 아님)
  - 주의: `env_auth = true`는 env/IMDS 자격증명을 쓰라는 스위치 (값 없음)
  - 출처: https://rclone.org/drive/#drive-service-account-file , https://rclone.org/s3/ , https://rclone.org/docs/
- 생성기 위치: 생성기 host ini: 임의 `[group]` (remote로 해석됨). 임의 key 값의 `${X}`는 리터럴

### `~/.netrc`
- 읽는 프로그램: curl (lib/netrc.c), GNU inetutils ftp
- 생성기 host style: 없음 (NO_HOST)
- 참조 문법 없음: 문법이 machine/login/password/account/macdef 토큰과 LITERAL(공백 없는 문자열 또는 따옴표 문자열)뿐. 치환·참조 문법 없음 (macdef는 ftp 매크로 본문)
  - 근거: https://github.com/curl/curl/blob/master/lib/netrc.c#L48-L70
- 생성기 위치: NO_HOST(netrc)

### `~/.git-credentials`
- 읽는 프로그램: git credential-store
- 생성기 host style: 없음 (NO_HOST)
- 참조 문법 없음: 한 줄에 URL 하나 `https://user:pass@host` 평문. 치환 문법 없음 (helper 지정은 .gitconfig의 credential.helper)
  - 근거: https://git-scm.com/docs/git-credential-store#_storage_format
- 생성기 위치: NO_HOST(git-credentials)

### `~/.vault-token`
- 읽는 프로그램: Vault CLI 내부 token helper
- 생성기 host style: 없음 (NO_HOST)
- 참조 문법 없음: 파일 내용 전체가 토큰 하나(TrimSpace). 참조 문법 없음. 외부 helper는 `~/.vault`의 `token_helper = "/path"`로 지정 (다른 파일)
  - 근거: https://github.com/hashicorp/vault/blob/main/api/tokenhelper/helper_internal.go , https://developer.hashicorp.com/vault/docs/commands/token-helper
- 생성기 위치: NO_HOST(raw)

## 패키지 레지스트리 / 모니터링

### `~/.npmrc`
- 읽는 프로그램: npm (@npmcli/config), pnpm, bun
- 생성기 host style: npmrc
- [참조] npmrc_env_replace: `${NPM_TOKEN}` / `${NPM_TOKEN?}` / `//registry.npmjs.org/:_authToken=${NPM_TOKEN}` / `//${REGISTRY_HOST}/:_authToken=${NPM_TOKEN}`
  - 위치: 값과 key 모두 (npm은 key에도 envReplace 적용)
  - 해석 시점: npm/pnpm/bun이 설정 로드 시. 이름 모양: `${` 와 `}` 사이 `$`/`{`/`}`/`?` 아닌 문자열 (보통 대문자 환경변수). 따옴표: 따옴표 없음
  - 주의: `$NPM_TOKEN`(중괄호 없음)은 치환 안 됨 (리터럴)
  - 주의: 미설정이면 `${X}`가 그대로 남음, `${X?}`는 빈 문자열
  - 주의: `\${X}`는 리터럴 `${X}`
  - 주의: `${X:-default}` 같은 기본값 문법 없음 (`:-`가 이름 일부가 됨)
  - 주의: pnpm tokenHelper(`<URL>:tokenHelper=/abs/path`)는 사용자 수준 파일에서만 읽는 토큰 명령 경로
  - 참조 아님: `$NPM_TOKEN` / `\${NPM_TOKEN}`
  - 출처: https://github.com/npm/cli/blob/latest/docs/lib/content/configuring-npm/npmrc.md#L23-L35 , https://github.com/npm/cli/blob/latest/workspaces/config/lib/env-replace.js , https://github.com/npm/cli/blob/latest/workspaces/config/lib/index.js#L646-L648 , https://github.com/npm/cli/blob/latest/workspaces/config/lib/parse-field.js#L55 , https://pnpm.io/npmrc , https://bun.com/docs/pm/npmrc
- 생성기 위치: 생성기 host npmrc: `group.key=value`. `${X}`는 key/값 모두 실제 치환

### `.yarnrc.yml`
- 읽는 프로그램: Yarn Berry (v2+)
- 생성기 host style: yaml
- [참조] yarnrc_env_expansion: `${NPM_TOKEN}` / `${NPM_TOKEN:-}` / `${NPM_TOKEN:-fallback}` / `${NPM_TOKEN-fallback}` / `${HOME}/.yarn/berry` / `${A:-${B}}`
  - 위치: 설정 값 문자열
  - 해석 시점: yarn이 .yarnrc.yml 로드 시. 이름 모양: `[a-zA-Z]\w*` (영문자로 시작). 따옴표: YAML 문자열 (값이 `${`로 시작해도 plain 가능, 보통 큰따옴표)
  - 주의: `${NAME}`은 미설정이면 오류 (npm과 다름)
  - 주의: `$`, `\`, `}`는 `\`로 이스케이프
  - 주의: `$NAME`(중괄호 없음)은 문법 아님
  - 주의: 인식 못 하는 `${`는 오류
  - 참조 아님: `$NPM_TOKEN`
  - 출처: https://yarnpkg.com/configuration/yarnrc , https://github.com/yarnpkg/berry/blob/master/packages/yarnpkg-core/sources/miscUtils.ts#L473-L478
- 생성기 위치: 생성기 host yaml: 최상위 임의 key. 값 치환은 모든 설정 값 문자열에 적용

### `~/.pypirc`
- 읽는 프로그램: twine (configparser.RawConfigParser), keyring (password 생략 시)
- 생성기 host style: ini_colon
- 참조 문법 없음: twine은 RawConfigParser로 읽어 `%(x)s`/`$VAR` 모두 리터럴. password를 생략하면 keyring 또는 TWINE_PASSWORD 환경변수를 씀(파일 밖)
  - 근거: https://github.com/pypa/twine/blob/main/twine/utils.py#L53-L60 , https://packaging.python.org/en/latest/specifications/pypirc/
- 생성기 위치: 생성기 host ini_colon: 리터럴

### `pip.conf`
- 읽는 프로그램: pip (configparser.RawConfigParser)
- 생성기 host style: ini_colon
- 참조 문법 없음: pip 설정 파일은 RawConfigParser(_RawConfigParser)로 읽음 → 보간 없음. 자격증명은 URL 안 `user:pass@` 평문이거나 keyring 조회. `${VAR}` 확장은 requirements 파일 기능이지 pip.conf 기능 아님(pip.conf 문서에 없음)
  - 근거: https://github.com/pypa/pip/blob/main/src/pip/_internal/configuration.py#L96-L97 , https://pip.pypa.io/en/stable/topics/configuration/ , https://pip.pypa.io/en/stable/topics/authentication/#keyring-support
- 생성기 위치: 생성기 host ini_colon: 리터럴

### `~/.m2/settings.xml`
- 읽는 프로그램: Maven (settings builder)
- 생성기 host style: xml
- [참조] maven_settings_interpolation: `${env.MAVEN_REPO_PASSWORD}` / `${env.NEXUS_TOKEN}` / `${user.home}/.m2/keys/deploy.pem` / `${deploy.password}`
  - 위치: settings.xml 요소 텍스트 (servers/server/password 등)
  - 해석 시점: Maven 실행 시 settings 로드. 이름 모양: `env.<환경변수>` 또는 시스템 속성 (`-Dname=`). 따옴표: XML 텍스트
  - 주의: settings.xml profiles에 정의한 property는 settings.xml 보간에 쓸 수 없음 (문서 명시)
  - 주의: `{...}` 중괄호 base64는 settings-security.xml 마스터 비밀번호로 암호화한 값 (참조 아님)
  - 출처: https://maven.apache.org/settings.html#quick-overview , https://maven.apache.org/guides/mini/guide-encryption.html
- [암호문] maven_encrypted_password: `{jSMOWnoPFgsHVpMvz5VrIt5kRbzGpI8u+9EF1iFQyJQ=}`
  - 위치: server password 텍스트
  - 해석 시점: Maven이 마스터 비밀번호로 복호화. 이름 모양: -. 따옴표: XML 텍스트
  - 주의: 참조가 아니라 암호문
  - 출처: https://maven.apache.org/guides/mini/guide-encryption.html
- 생성기 위치: 생성기 host xml: 임의 element/attribute. settings.xml 보간은 파일 전체 텍스트에 적용되는 것으로 문서화(`contents ... can be interpolated`)

### `gradle.properties`
- 읽는 프로그램: Gradle (java.util.Properties)
- 생성기 host style: properties
- 참조 문법 없음: Gradle은 gradle.properties를 Java Properties로 읽어 프로젝트 속성으로 넣음. 값 보간 문법은 문서에 없음 (`${X}`는 리터럴). 환경변수 주입은 파일 밖 ORG_GRADLE_PROJECT_<name>
  - 근거: https://docs.gradle.org/current/userguide/build_environment.html
- 생성기 위치: 생성기 host properties: 리터럴. 빌드 스크립트에서 `System.getenv(...)`를 쓰는 것은 .gradle 파일 기능

### `NuGet.config`
- 읽는 프로그램: NuGet (dotnet, nuget.exe, MSBuild)
- 생성기 host style: xml
- [참조] nuget_env_var: `%NUGET_FEED_PASSWORD%` / `%ContosoPassword%` / `$NUGET_FEED_PASSWORD`
  - 위치: 모든 value 속성 (`<add key=... value=...>`, packageSourceCredentials의 Username/ClearTextPassword 등)
  - 해석 시점: NuGet이 설정 읽을 때 (3.4+). 이름 모양: 환경변수 이름. 따옴표: XML 속성 값
  - 주의: 문서: Windows `%VAR%`, Mac/Linux `$VAR`
  - 주의: `Password`(ClearText 아님)는 DPAPI 암호문 (Windows 전용)
  - 주의: `${VAR}` 형식은 문서에 없음
  - 출처: https://learn.microsoft.com/en-us/nuget/consume-packages/configuring-nuget-behavior , https://learn.microsoft.com/en-us/nuget/reference/nuget-config-file#packagesourcecredentials
- 생성기 위치: 생성기 host xml: 임의 element. NuGet은 정해진 section의 `<add>`만 읽으므로 임의 element의 `%X%`는 해석 위치 아님

### Composer `auth.json`
- 읽는 프로그램: Composer
- 생성기 host style: json
- 참조 문법 없음: auth.json(http-basic, github-oauth, bearer 등)은 JSON 값 그대로 사용. Composer의 `{$key}` 치환과 `~`/`$HOME` 확장은 문자열 config 값(주로 *-dir)에만 적용되고 auth 배열 값에는 적용 안 됨. 파일 밖 대안은 COMPOSER_AUTH 환경변수
  - 근거: https://github.com/composer/composer/blob/main/src/Composer/Config.php#L636-L645 , https://github.com/composer/composer/blob/main/src/Composer/Config.php#L380-L392 , https://getcomposer.org/doc/articles/authentication-for-private-packages.md
- 생성기 위치: 생성기 host json: 리터럴

### `~/.gem/credentials`
- 읽는 프로그램: RubyGems (Gem::ConfigFile, YAML)
- 생성기 host style: yaml
- 참조 문법 없음: RubyGems는 credentials 파일을 YAML로만 읽음 (ERB/치환 없음). 키 값이 그대로 API key. 대안은 GEM_HOST_API_KEY 환경변수
  - 근거: https://github.com/rubygems/rubygems/blob/master/lib/rubygems/config_file.rb
- 생성기 위치: 생성기 host yaml: 리터럴

### `prometheus.yml`
- 읽는 프로그램: Prometheus server
- 생성기 host style: yaml
- [참조] prometheus_external_labels_env: `${CLUSTER}` / `$CLUSTER` / `${REGION}-prod`
  - 위치: `global.external_labels` 값만
  - 해석 시점: 설정 로드 시 (미정의 변수는 빈 문자열). 이름 모양: 환경변수 이름. 따옴표: YAML 문자열
  - 주의: `$$`는 리터럴 `$`
  - 주의: 그 밖의 필드(password, bearer token 등)의 `${X}`는 리터럴
  - 출처: https://github.com/prometheus/prometheus/blob/main/docs/configuration/configuration.md#L84-L92
- [참조] prometheus_file_fields: `password_file: /etc/prometheus/secrets/password` / `credentials_file: /var/run/secrets/kubernetes.io/serviceaccount/token` / `client_secret_file: /etc/prometheus/oauth2_secret`
  - 위치: `*_file` 필드 (basic_auth.password_file, authorization.credentials_file, oauth2.client_secret_file, tls_config.key_file 등)
  - 해석 시점: scrape/요청 시 파일 읽음. 이름 모양: 파일 경로. 따옴표: -
  - 주의: `<secret>` 필드(password 등)와 짝: 같은 블록에 둘 다 쓰면 안 됨
  - 출처: https://github.com/prometheus/prometheus/blob/main/docs/configuration/configuration.md
- 생성기 위치: 생성기 host yaml: 최상위 임의 맵. external_labels 밖이라 `${X}`는 리터럴

### `alertmanager.yml`
- 읽는 프로그램: Alertmanager
- 생성기 host style: yaml
- [참조] alertmanager_file_fields: `slack_api_url_file: /etc/alertmanager/slack_url` / `smtp_auth_password_file: /run/secrets/smtp` / `opsgenie_api_key_file: /etc/alertmanager/opsgenie` / `telegram_bot_token_file: /run/secrets/tg` / `victorops_api_key_file: /run/secrets/vo` / `wechat_api_secret_file: /run/secrets/wechat`
  - 위치: `global`과 receiver 설정의 `*_file` 필드
  - 해석 시점: 알림 전송 시 파일 읽음. 이름 모양: 파일 경로. 따옴표: -
  - 주의: `{{ .CommonLabels.x }}`는 알림 본문 Go 템플릿(`<tmpl_string>`)이지 비밀 참조 아님
  - 주의: 환경변수 확장 문법 없음 (문서에 없음)
  - 출처: https://github.com/prometheus/alertmanager/blob/main/docs/configuration.md
- 생성기 위치: 생성기 host yaml: 최상위 임의 맵 → 리터럴

### `grafana.ini`
- 읽는 프로그램: Grafana server
- 생성기 host style: ini
- [참조] grafana_variable_expansion: `$__env{GF_DB_PASSWORD}` / `${GF_DB_PASSWORD}` / `$__file{/etc/secrets/gf_sql_password}` / `$__vault{kv:secret/grafana/smtp:password}` / `$__vault{database:database/creds/grafana:username}` / `$__env{LOGDIR}/grafana`
  - 위치: 모든 옵션 값
  - 해석 시점: grafana-server 시작 시. 이름 모양: env: 환경변수 이름; file: 경로(앞뒤 공백 제거); vault: `<engine>:<path>:<field>`. 따옴표: INI 값
  - 주의: `$__vault`는 Enterprise 전용
  - 주의: `$VAR`(중괄호 없음)는 문서에 없음
  - 주의: GF_<SECTION>_<KEY> 환경변수는 파일 밖 덮어쓰기 (`__FILE` 접미사도 있음)
  - 참조 아님: `$GF_DB_PASSWORD`
  - 출처: https://github.com/grafana/grafana/blob/main/docs/sources/setup-grafana/configure-grafana/_index.md#L127-L170 , https://github.com/grafana/grafana/blob/main/docs/sources/setup-grafana/configure-security/configure-database-encryption/integrate-with-hashicorp-vault/index.md#L66-L100
- 생성기 위치: 생성기 host ini: 임의 `[group]` 섹션. 확장은 '모든 옵션'에 적용된다고 문서화 → 임의 key 값도 문법상 해석

### `datadog.yaml`
- 읽는 프로그램: Datadog Agent (secret backend)
- 생성기 host style: yaml
- [참조] datadog_enc_secret: `ENC[datadog_api_key]` / `ENC[/DatadogAgent/Production/ApiKey]` / `ENC[My-Secrets;prodApiKey]` / `ENC[file@/run/secrets/db_prod_password]` / `ENC[k8s_secret@namespace/secret-name/key]` / `ENC[datadog-keys;api_key;1]`
  - 위치: datadog.yaml 과 check 설정 값 (secret_* 설정은 불가)
  - 해석 시점: Agent 시작 시 secret_backend_command / 내장 backend로 조회. 이름 모양: handle 문자열 (backend별: 이름, `secret;key`, `file@/path`, `k8s_secret@ns/name/key`). 따옴표: check 설정 예시는 큰따옴표
  - 주의: `ENC[]` 자체를 secret_backend_command 등 secret_* 에 쓸 수 없음
  - 주의: Autodiscovery `%%env_VAR%%`는 integration 템플릿 문법 (datadog.yaml 값 아님)
  - 출처: https://docs.datadoghq.com/agent/configuration/secrets-management/ , https://docs.datadoghq.com/containers/guide/template_variables/
- 생성기 위치: 생성기 host yaml: 최상위 임의 맵. ENC[]는 Agent 설정 값 전반에 적용 (문서상 secret_* 예외만 명시)

### `newrelic.yml`
- 읽는 프로그램: New Relic Ruby agent (ERB 처리 후 YAML), New Relic Java agent
- 생성기 host style: yaml
- [참조, New Relic Ruby agent] newrelic_ruby_erb: `<%= ENV['NEW_RELIC_LICENSE_KEY'] %>` / `<%= ENV.fetch('NEW_RELIC_LICENSE_KEY') %>` / `'<%= license_key %>'`
  - 위치: YAML 값 어디든 (Ruby agent: ERB 결과를 YAML로 파싱)
  - 해석 시점: Ruby 앱 시작 시 agent가 ERB 평가. 이름 모양: Ruby 식. 따옴표: 결과가 YAML 문자열이 되도록 따옴표 권장
  - 주의: Java agent 기본 newrelic.yml에도 `license_key: '<%= license_key %>'` 자리표시자가 있으나 Java agent가 ERB를 평가한다는 근거는 찾지 못함
  - 주의: 주석 줄의 ERB는 무시 (process_erb가 주석 줄을 지움)
  - 주의: NEW_RELIC_LICENSE_KEY 환경변수는 파일 밖 대안
  - 출처: https://github.com/newrelic/newrelic-ruby-agent/blob/dev/lib/new_relic/agent/configuration/yaml_source.rb#L95-L110 , https://github.com/newrelic/newrelic-java-agent/blob/main/newrelic-agent/src/main/resources/newrelic.yml#L16
- 생성기 위치: 생성기 host yaml: 최상위 임의 맵. Ruby agent라면 ERB는 파일 전체에 적용

### `filebeat.yml`
- 읽는 프로그램: Filebeat / libbeat (go-ucfg)
- 생성기 host style: yaml_dotted
- [참조] beats_env_keystore: `${ES_PWD}` / `${ES_PWD:changeme}` / `${ES_PWD:?You need to set ES_PWD}` / `'${ES_HOSTS}'`
  - 위치: 모든 설정 값
  - 해석 시점: 시작 시 YAML 파싱 전 치환 (keystore key도 같은 문법, keystore가 우선). 이름 모양: 환경변수 이름 또는 keystore key (대소문자 구분). 따옴표: 필요하면 따옴표
  - 주의: `$${`/`$}`로 이스케이프
  - 주의: 기본값 구분자는 `:` (`:-` 아님): `${X:-d}`는 기본값 `-d`
  - 주의: 미정의 + 기본값 없음 → 빈 문자열
  - 참조 아님: `$${ES_PWD}`
  - 출처: https://www.elastic.co/guide/en/beats/filebeat/current/using-environ-vars.html , https://www.elastic.co/guide/en/beats/filebeat/current/keystore.html
- 생성기 위치: 생성기 host yaml_dotted: 최상위 `group.key: value`. 치환은 파일 전체에 적용

### `logstash.conf` (플러그인 옵션)
- 읽는 프로그램: Logstash pipeline config
- 생성기 host style: logstash
- [참조] logstash_env_keystore: `${ES_PWD}` / `${TCP_PORT:54321}` / `"${HOME}/file.log"`
  - 위치: 플러그인 옵션 값 (string, number, boolean, array, hash 모두)
  - 해석 시점: Logstash 시작 시 (keystore 먼저, 그다음 환경변수). 이름 모양: 환경변수/keystore key (대소문자 구분). 따옴표: 보통 큰따옴표 문자열
  - 주의: 미정의 변수는 설정 오류
  - 주의: `%{field}`/`%{[a][b]}`는 이벤트 필드 sprintf (비밀 참조 아님)
  - 주의: config.string 주석 안 `${}`도 평가됨
  - 참조 아님: `%{[api][token]}`
  - 출처: https://www.elastic.co/guide/en/logstash/current/environment-variables.html , https://www.elastic.co/guide/en/logstash/current/keystore.html , https://www.elastic.co/guide/en/logstash/current/event-dependent-configuration.html
- 생성기 위치: 생성기 host logstash: `mutate { add_field => { "key" => "v" } }` — 문서 예시와 같은 위치(add_field hash 값)라 `${X}`는 실제 치환

### `logstash.yml` / keystore (짧게)
- 읽는 프로그램: Logstash settings
- 생성기 host style: yaml_dotted
- [참조] logstash_yml_env_keystore: `${ES_PWD}` / `${BATCH_DELAY:50}` / `"node_${LS_NODE_NAME}"`
  - 위치: setting 값
  - 해석 시점: Logstash 시작 시 (keystore 우선). 이름 모양: 환경변수/keystore key. 따옴표: -
  - 주의: pipelines.yml과 `-e`에서는 keystore 참조 미지원 (문서 명시)
  - 출처: https://www.elastic.co/guide/en/logstash/current/logstash-settings-file.html , https://www.elastic.co/guide/en/logstash/current/keystore.html
- 생성기 위치: 생성기 host yaml_dotted: `group.key: value`. `${X}`는 setting 값에서 치환

## 앱 프레임워크

### `application.yml` / `application.properties` (Spring Boot)
- 읽는 프로그램: Spring Boot Environment (property placeholders, Config Data API), Spring Cloud Vault / AWS / GCP (선택)
- 생성기 host style: properties, yaml
- [참조] spring_property_placeholder: `${API_KEY}` / `${app.api-key}` / `${API_KEY:}` / `${API_KEY:dev-key}` / `${app.api-key:${API_KEY}}` / `Bearer ${API_TOKEN}` …
  - 위치: 값 어디든 (문자열 일부 가능)
  - 해석 시점: Environment에서 속성 값을 꺼낼 때 (앱 시작/바인딩 시). 이름 모양: 속성 이름(kebab-case 권장) 또는 환경변수 이름 (relaxed binding: `${demo.item-price}` → DEMO_ITEMPRICE). 따옴표: YAML에서 `${`로 시작하면 따옴표 권장 (예시는 큰따옴표)
  - 주의: 기본값 구분자는 `:` (`${X:-d}`는 기본값 `-d`)
  - 주의: `@project.version@`은 Maven 리소스 필터링 (빌드 시, Spring 아님)
  - 주의: Jasypt `ENC(...)`는 서드파티 암호문
  - 출처: https://github.com/spring-projects/spring-boot/blob/main/documentation/spring-boot-docs/src/docs/antora/modules/reference/pages/features/external-config.adoc#features.external-config.files.property-placeholders
- [생성] spring_random_value: `${random.value}` / `${random.uuid}` / `${random.int(10)}` / `${random.int[1024,65536]}`
  - 위치: 값 자리
  - 해석 시점: 시작 시 난수 생성. 이름 모양: -. 따옴표: -
  - 주의: 참조가 아니라 생성 값 (비밀값처럼 보이는 key에 흔함)
  - 출처: https://github.com/spring-projects/spring-boot/blob/main/documentation/spring-boot-docs/src/docs/antora/modules/reference/pages/features/external-config.adoc#features.external-config.random-values
- [참조] spring_config_import: `optional:configtree:/etc/config/` / `vault://secret/app` / `aws-secretsmanager:/secrets/database-secrets` / `optional:aws-parameterstore:/config/spring/` / `sm@`
  - 위치: `spring.config.import` 값만
  - 해석 시점: 시작 시 외부 저장소/파일 트리를 property source로 로드. 이름 모양: 저장소별 경로. 따옴표: 쉼표로 여러 개
  - 주의: 다른 key에 쓰면 그냥 문자열
  - 출처: https://github.com/spring-projects/spring-boot/blob/main/documentation/spring-boot-docs/src/docs/antora/modules/reference/pages/features/external-config.adoc#features.external-config.files.configtree , https://docs.spring.io/spring-cloud-vault/reference/config-data.html , https://docs.awspring.io/spring-cloud-aws/docs/3.2.0/reference/html/index.html
- [참조, Spring Cloud GCP] spring_gcp_secret_manager_ref: `${sm@my-secret}` / `${sm@projects/my-gcp-project/secrets/my-secret}` / `${sm@my-gcp-project/my-secret/3}` / `${sm://my-secret}`
  - 위치: 속성 값 (spring.config.import=sm@ 필요)
  - 해석 시점: 시작 시 Secret Manager 조회. 이름 모양: `[projects/<p>/[locations/<l>/]secrets/]<id>[/versions/<v>]` 또는 짧은 형식. 따옴표: -
  - 주의: `sm://`는 구형 (경고)
  - 출처: https://googlecloudplatform.github.io/spring-cloud-gcp/reference/html/index.html#secret-manager-config-data-resource
- 생성기 위치: 생성기 host yaml/properties: 최상위 `group.key`. placeholder는 값 어디든 해석 (속성을 읽는 쪽이 있을 때)

### `config/database.yml` (Rails)
- 읽는 프로그램: Rails (ERB 처리 후 YAML)
- 생성기 host style: yaml
- [참조] rails_erb: `<%= ENV['DATABASE_PASSWORD'] %>` / `<%= ENV.fetch('DATABASE_PASSWORD') { 'dev' } %>` / `<%= ENV["DATABASE_URL"] %>` / `<%= Rails.application.credentials.dig(:db, :password) %>` / `<%= Rails.application.credentials.database_password %>`
  - 위치: YAML 값 어디든
  - 해석 시점: Rails 부팅 시 ERB 평가 후 YAML 파싱. 이름 모양: 환경변수 이름 / credentials key. 따옴표: ERB 결과가 YAML로 유효해야 함
  - 주의: ENV['DATABASE_URL']이 있으면 database.yml과 병합
  - 주의: `${DATABASE_PASSWORD}`는 Rails에서 리터럴
  - 참조 아님: `${DATABASE_PASSWORD}`
  - 출처: https://github.com/rails/rails/blob/main/guides/source/configuring.md#L4097-L4100 , https://github.com/rails/rails/blob/main/guides/source/security.md#L2080-L2130
- 생성기 위치: 생성기 host yaml: 최상위 `<group>:` 맵. ERB는 파일 전체에 적용

### `config/master.key` (Rails)
- 읽는 프로그램: Rails (ActiveSupport::EncryptedConfiguration key)
- 생성기 host style: 없음 (NO_HOST)
- 참조 문법 없음: 파일 전체가 32자 hex 키 하나. 참조 문법 없음 (대안은 RAILS_MASTER_KEY 환경변수)
  - 근거: https://github.com/rails/rails/blob/main/guides/source/security.md#L2080-L2100
- 생성기 위치: NO_HOST(raw)

### `config/credentials.yml.enc` (Rails)
- 읽는 프로그램: Rails (ActiveSupport::EncryptedConfiguration)
- 생성기 host style: 없음 (NO_HOST)
- 참조 문법 없음: 파일은 암호문 blob. 복호화한 내용도 YAML.unsafe_load로만 읽어 ERB/치환 없음 (database.yml과 다름)
  - 근거: https://github.com/rails/rails/blob/main/activesupport/lib/active_support/encrypted_configuration.rb#L201-L206
- 생성기 위치: NO_HOST(raw)

### `settings.py` (Django)
- 읽는 프로그램: Python (Django settings 모듈 import), django-environ / python-decouple (선택)
- 생성기 host style: python
- [참조] python_env_lookup: `os.environ['SECRET_KEY']` / `os.environ["SECRET_KEY"]` / `os.environ.get('SECRET_KEY')` / `os.environ.get('SECRET_KEY', 'dev')` / `os.getenv('SECRET_KEY')` / `env('SECRET_KEY')` …
  - 위치: 값 자리 (Python 식)
  - 해석 시점: settings 모듈 import 시. 이름 모양: 환경변수 이름. 따옴표: 따옴표 문자열 대신 식
  - 주의: env()는 django-environ의 `environ.Env()` 인스턴스, config()는 decouple
  - 주의: `'${SECRET_KEY}'`는 Python 문자열 리터럴
  - 참조 아님: `'${SECRET_KEY}'`
  - 출처: https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/#secret-key , https://docs.python.org/3/library/os.html#os.environ , https://django-environ.readthedocs.io/en/latest/quickstart.html , https://github.com/HBNetwork/python-decouple/blob/master/README.rst
- [참조] python_file_read: `open('/etc/secret_key.txt').read().strip()` / `Path('/run/secrets/django_secret').read_text().strip()`
  - 위치: 값 자리
  - 해석 시점: import 시 파일 읽음. 이름 모양: 파일 경로. 따옴표: -
  - 주의: Django 문서 예시는 with open(...) 블록
  - 출처: https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/#secret-key
- 생성기 위치: 생성기 host python: `GROUP = dict(key='v')` / `{"key": 'v'}`. 값을 `os.environ['X']`로 바꾸면 실제 참조

### `wp-config.php`
- 읽는 프로그램: PHP (WordPress가 include), docker-library/wordpress wp-config-docker.php
- 생성기 host style: php
- [참조] php_getenv: `getenv('WORDPRESS_DB_PASSWORD')` / `getenv_docker('WORDPRESS_DB_PASSWORD', 'example password')` / `$_ENV['DB_PASSWORD']` / `$_SERVER['DB_PASSWORD']`
  - 위치: 값 자리 (PHP 식, define() 두 번째 인자 등)
  - 해석 시점: 요청마다 PHP 실행 시. 이름 모양: 환경변수 이름. 따옴표: 식이므로 따옴표 밖
  - 주의: getenv_docker는 공식 이미지 헬퍼: `<NAME>_FILE` 파일 → `<NAME>` env → 기본값 순
  - 주의: `$_ENV`는 variables_order에 E가 없으면 비어 있음
  - 주의: 작은따옴표 `'$x'`는 변수 확장 안 됨
  - 출처: https://github.com/docker-library/wordpress/blob/master/wp-config-docker.php#L26-L50 , https://www.php.net/manual/en/function.getenv.php , https://www.php.net/manual/en/reserved.variables.environment.php , https://www.php.net/manual/en/language.types.string.php#language.types.string.syntax.single
- 생성기 위치: 생성기 host php: `$group = ['key' => 'v'];` (작은따옴표). 값 자리를 `getenv('X')`로 바꾸면 실제 참조, `'${X}'`는 리터럴

### `appsettings.json` (.NET)
- 읽는 프로그램: Microsoft.Extensions.Configuration (JSON provider), Microsoft.Identity.Web (ClientCredentials)
- 생성기 host style: json
- [참조] identityweb_credential_source: `{"SourceType": "KeyVault", "KeyVaultUrl": "https://myvault.vault.azure.net", "KeyVaultCertificateName": "app-cert"}` / `{"SourceType": "Path", "CertificateDiskPath": "/certs/app.pfx"}` / `{"SourceType": "SignedAssertionFromManagedIdentity"}`
  - 위치: `AzureAd:ClientCredentials[]` 항목
  - 해석 시점: 토큰 획득 시 Key Vault/파일/저장소/관리 ID에서 자격증명 로드. 이름 모양: SourceType enum + 관련 필드. 따옴표: JSON
  - 주의: `SourceType: ClientSecret`은 평문 비밀
  - 주의: JSON 값의 `${X}`/`%X%`는 .NET 구성에서 치환되지 않음 (치환 기능 문서 없음). 환경변수 덮어쓰기는 `Section__Key` 이름(파일 밖)
  - 주의: `@Microsoft.KeyVault(SecretUri=...)`는 App Service 앱 설정 문법, appsettings.json 안에서는 리터럴
  - 출처: https://github.com/AzureAD/microsoft-identity-abstractions-for-dotnet/blob/main/src/Microsoft.Identity.Abstractions/ApplicationOptions/CredentialSource.cs , https://learn.microsoft.com/en-us/aspnet/core/fundamentals/configuration/?view=aspnetcore-9.0 , https://learn.microsoft.com/en-us/azure/app-service/app-service-key-vault-references#source-app-settings-from-key-vault
- [참조, Azure App Service] appservice_keyvault_reference: `@Microsoft.KeyVault(SecretUri=https://myvault.vault.azure.net/secrets/mysecret)` / `@Microsoft.KeyVault(VaultName=myvault;SecretName=mysecret)` / `@Microsoft.KeyVault(VaultName=myvault;SecretName=mysecret;SecretVersion=ec96f02080254f109c51a1f14cdb1931)`
  - 위치: App Service/Functions 앱 설정 값 (환경변수로 앱에 전달)
  - 해석 시점: App Service가 앱 시작 전 해석. 이름 모양: vault 이름, secret 이름(영숫자/`-`). 따옴표: -
  - 주의: appsettings.json에 쓰면 해석 안 되는 리터럴 (App Service 플랫폼 기능)
  - 출처: https://learn.microsoft.com/en-us/azure/app-service/app-service-key-vault-references
- 생성기 위치: 생성기 host json: 추가 최상위 객체. 구성 시스템은 값을 치환하지 않으므로 `${X}`, `@Microsoft.KeyVault(...)` 모두 리터럴 (함정 모양으로는 자연스러움)

### `serverless.yml` (Serverless Framework, AWS)
- 읽는 프로그램: Serverless Framework v4 variable resolver
- 생성기 host style: yaml
- [참조] serverless_variable: `${env:API_KEY}` / `${env:LOG_LEVEL, 'info'}` / `${ssm:/my-service/api-key}` / `${ssm:/my-service/${sls:stage}/db-host}` / `${aws:ssm:/my-service/api-key}` / `${ssm:/aws/reference/secretsmanager/my-service/db-credentials}` …
  - 위치: property 값 (전체 또는 문자열 일부). key에는 불가
  - 해석 시점: serverless 명령이 serverless.yml 로드 시 (배포 전). 이름 모양: `${source:address}`; ssm은 `/` 경로 이름, SecureString은 자동 복호화; 기본값은 쉼표 뒤. 따옴표: 문자열 기본값은 따옴표 필수 (`${env:X, 'd'}`)
  - 주의: key 위치 `${self:x}Bucket:`은 리터럴 (문서 명시)
  - 주의: 값도 기본값도 없으면 Cannot resolve 오류로 중단
  - 주의: `${env.X}`/`$X`/`{{ }}`는 Serverless 문법 아님
  - 참조 아님: `${env.API_KEY}`
  - 출처: https://github.com/serverless/serverless/blob/main/docs/sf/guides/variables/README.md#L48-L83 , https://github.com/serverless/serverless/blob/main/docs/sf/guides/variables/aws/ssm.md#L25-L110 , https://github.com/serverless/serverless/blob/main/docs/sf/guides/variables/env-vars.md , https://github.com/serverless/serverless/blob/main/docs/sf/guides/variables/file.md , https://github.com/serverless/serverless/blob/main/docs/sf/guides/variables/self.md , https://github.com/serverless/serverless/blob/main/docs/sf/guides/variables/hashicorp/vault.md#L16-L46
- [참조] serverless_secretsmanager_arn: `arn:aws:secretsmanager:us-east-1:123456789012:secret:MySecret`
  - 위치: MSK/Kafka/MQ 이벤트의 `saslScram512`, `accessConfigurations.*`, `basicAuthArn`
  - 해석 시점: 배포 시 Lambda 이벤트 소스 매핑에 ARN으로 전달. 이름 모양: Secrets Manager ARN. 따옴표: -
  - 주의: 값이 아니라 ARN (spec 문서에 이미 기록된 key들)
  - 출처: https://github.com/serverless/serverless/blob/main/docs/sf/guides/variables/aws/ssm.md
- 생성기 위치: 생성기 host yaml: 최상위 `<group>:` 맵. 변수 해석은 property 값 전체에 적용 → `${ssm:/x}`는 실제로 조회됨 (값 없으면 배포 실패)

### `app.yaml` (Google App Engine)
- 읽는 프로그램: App Engine (gcloud app deploy)
- 생성기 host style: yaml
- [참조] gae_entrypoint_shell_var: `gunicorn -b :$PORT main:app` / `gunicorn -b :$PORT -b :2222 main:app`
  - 위치: `entrypoint` 명령 문자열만 (셸이 실행)
  - 해석 시점: 인스턴스 시작 시 셸. 이름 모양: 런타임 환경변수 (PORT 등). 따옴표: -
  - 주의: `env_variables` 값에는 치환 문법이 문서에 없음 → `KEY: ${OTHER}`는 리터럴
  - 주의: Secret Manager는 코드에서 조회 (app.yaml 문법 없음)
  - 출처: https://cloud.google.com/appengine/docs/flexible/reference/app-yaml , https://cloud.google.com/appengine/docs/standard/reference/app-yaml
- 생성기 위치: 생성기 host yaml: 최상위 임의 key. app.yaml 값은 리터럴

### `netlify.toml`
- 읽는 프로그램: Netlify build
- 생성기 host style: toml
- [참조] netlify_signed_redirect_env_name: `signed = "API_SIGNATURE_TOKEN"`
  - 위치: `[[redirects]]`의 `signed`만
  - 해석 시점: 프록시 요청 시 Netlify가 해당 환경변수 값으로 JWS 서명. 이름 모양: 환경변수 이름 (값 아님). 따옴표: TOML 문자열
  - 주의: netlify.toml 값에 `$VARIABLENAME`을 써도 주입 안 됨 (문서 명시, signed가 유일한 예외)
  - 주의: `[build] command`는 bash라 그 안의 `${VAR}`는 셸이 확장
  - 출처: https://docs.netlify.com/build/configure-builds/file-based-configuration/#inject-environment-variable-values , https://docs.netlify.com/manage/routing/redirects/rewrites-proxies/#signed-proxy-redirects
- 생성기 위치: 생성기 host toml: 임의 table. `key = "$X"`는 문서상 주입 안 되는 리터럴

### `vercel.json`
- 읽는 프로그램: Vercel CLI/빌드 (스키마 additionalProperties: false)
- 생성기 host style: json
- [참조] vercel_secret_ref: `@a-secret` / `@stripe-api-key`
  - 위치: `env.<NAME>`, `build.env.<NAME>` 값 (둘 다 스키마상 deprecated)
  - 해석 시점: 배포 시 Vercel secret으로 치환 (레거시). 이름 모양: secret 이름 (소문자, `-`). 따옴표: JSON 문자열
  - 주의: 최상위 스키마가 additionalProperties: false → 임의 최상위 key 자체가 스키마 위반
  - 주의: rewrites destination의 `:param`/`$1`은 경로 치환 (비밀 참조 아님)
  - 출처: https://openapi.vercel.sh/vercel.json , https://vercel.com/docs/project-configuration
- 생성기 위치: 생성기 host json: 추가 최상위 객체 → vercel.json 스키마(root additionalProperties: false)에는 맞지 않음. `@name` 참조는 env 아래에서만

### `google-services.json`
- 읽는 프로그램: google-services Gradle plugin
- 생성기 host style: json
- 참조 문법 없음: Firebase가 생성한 고정 JSON. 플러그인이 값을 Android string 리소스로 변환할 뿐 치환·참조 문법 없음
  - 근거: https://developers.google.com/android/guides/google-services-plugin
- 생성기 위치: 생성기 host json: 리터럴

### `firebase.json`
- 읽는 프로그램: Firebase CLI
- 생성기 host style: json
- 참조 문법 없음: firebase.json에는 비밀값을 외부에서 끌어오는 참조 문법이 없음 (훅 셸 변수 3개만 있음)
- [참조] firebase_hook_env: `npm --prefix "$RESOURCE_DIR" run lint` / `"$PROJECT_DIR"/scripts/deploy.sh` / `$GCLOUD_PROJECT`
  - 위치: `predeploy`/`postdeploy` 훅 명령 문자열만
  - 해석 시점: deploy 시 셸 실행. 이름 모양: 고정 3개 변수. 따옴표: JSON 안 셸 인용
  - 주의: 비밀 참조가 아님 (경로/프로젝트 ID)
  - 주의: Functions 비밀은 코드의 defineSecret() (firebase.json 아님)
  - 출처: https://firebase.google.com/docs/cli#hooks , https://firebase.google.com/docs/functions/config-env
- 생성기 위치: 생성기 host json: 리터럴

## DB / 메시징 / 웹서버

### `.my.cnf` / `my.cnf`
- 읽는 프로그램: MySQL client/server option file parser (my_print_defaults 규칙)
- 생성기 host style: ini
- [참조] mysql_include: `!include /etc/mysql/secrets.cnf` / `!includedir /etc/mysql/conf.d/`
  - 위치: 줄 단위 지시자 (값 자리 아님)
  - 해석 시점: 옵션 파일 읽을 때 다른 파일을 포함. 이름 모양: 절대 경로. 따옴표: -
  - 주의: 값 안 `$VAR`/`${VAR}`는 리터럴 (이스케이프는 `\b \t \n \r \\ \s`뿐)
  - 주의: `login-path`는 .mylogin.cnf(암호화) 그룹 이름 지정
  - 출처: https://dev.mysql.com/doc/refman/8.4/en/option-files.html#option-file-inclusions , https://dev.mysql.com/doc/refman/8.4/en/option-files.html
- 생성기 위치: 생성기 host ini: `[group]` + `key = value`. 값의 `${X}`는 리터럴. 알 수 없는 그룹은 프로그램이 읽지 않음

### `.pgpass`
- 읽는 프로그램: libpq
- 생성기 host style: 없음 (NO_HOST)
- 참조 문법 없음: 한 줄 `hostname:port:database:username:password` 평문. 앞 4개 필드는 리터럴 또는 `*` 와일드카드, `:`와 `\`는 `\`로 이스케이프. 치환 문법 없음
  - 근거: https://www.postgresql.org/docs/current/libpq-pgpass.html
- 생성기 위치: NO_HOST(pgpass)

### `redis.conf`
- 읽는 프로그램: redis-server
- 생성기 host style: 없음 (NO_HOST)
- [참조] redis_include_aclfile: `include /etc/redis/secrets.conf` / `aclfile /etc/redis/users.acl`
  - 위치: 최상위 지시자
  - 해석 시점: 서버 시작 시 파일 읽음 (aclfile 안에 user/비밀번호 해시). 이름 모양: 경로 (include는 wildcard 가능). 따옴표: -
  - 주의: redis.conf에는 환경변수 확장이 없음: `requirepass ${REDIS_PASSWORD}`는 리터럴 비밀번호
  - 주의: requirepass와 aclfile은 함께 못 씀
  - 출처: https://github.com/redis/redis/blob/unstable/redis.conf#L22-L44 , https://github.com/redis/redis/blob/unstable/redis.conf#L1160-L1180
- 생성기 위치: NO_HOST(redis: fixed directive set)

### `mongod.conf`
- 읽는 프로그램: mongod / mongos (--configExpand 필요)
- 생성기 host style: yaml
- [참조] mongo_expansion_directive: `certificateKeyFilePassword: {__exec: "python /home/user/getPassword.py", type: "string", trim: "whitespace"}` / `certificateKeyFilePassword: {__rest: "https://myrestserver.example.net/api/config/myCertKeyFilePassword", type: "string"}` / `__exec: "python /home/myUserName/getFullConfig.py"`
  - 위치: 개별 설정 값 자리(맵으로) 또는 파일 전체 최상위
  - 해석 시점: `--configExpand "exec,rest"`로 시작할 때만; 명령 출력/REST 응답으로 치환. 이름 모양: 명령 문자열 / URL; type string|yaml, trim none|whitespace. 따옴표: YAML 매핑
  - 주의: --configExpand 없으면 오류로 종료
  - 주의: __exec 사용 시 파일 쓰기 권한, __rest 사용 시 읽기 권한 제한 필요
  - 주의: `${VAR}` 환경변수 확장은 없음
  - 주의: `security.keyFile`은 키 파일 경로
  - 출처: https://www.mongodb.com/docs/manual/reference/expansion-directives/
- 생성기 위치: 생성기 host yaml: 최상위 임의 맵. 확장 지시자는 --configExpand로 시작할 때만 해석

### `elasticsearch.yml`
- 읽는 프로그램: Elasticsearch node
- 생성기 host style: yaml_dotted
- [참조] es_env_substitution: `${HOSTNAME}` / `${ES_NETWORK_HOST}` / `${MY_ENV_VAR:defaultValue}`
  - 위치: 설정 값 (단순 문자열; 목록은 쉼표 문자열)
  - 해석 시점: 노드 시작 시. 이름 모양: 환경변수 이름. 따옴표: -
  - 주의: 미정의면 검증 실패 (기본값 `:` 문법으로 회피)
  - 주의: secure 설정(비밀번호 등)은 keystore 전용: elasticsearch.yml에 `${}`로 keystore 값을 참조하는 문법 없음
  - 출처: https://www.elastic.co/docs/deploy-manage/deploy/self-managed/configure-elasticsearch#environment-variable-substitution , https://www.elastic.co/guide/en/elasticsearch/reference/current/secure-settings.html
- 생성기 위치: 생성기 host yaml_dotted: `group.key: value`. `${X}`는 값 전체/일부에서 치환

### `kibana.yml`
- 읽는 프로그램: Kibana server
- 생성기 host style: yaml_dotted
- [참조] kibana_env_substitution: `${MY_ENV_VAR}` / `${KIBANA_ENCRYPTION_KEY}` / `${ES_PASSWORD:changeme}`
  - 위치: 설정 값
  - 해석 시점: Kibana 시작 시. 이름 모양: 환경변수 이름. 따옴표: -
  - 주의: 미정의면 검증 실패 (`${X:default}`로 회피)
  - 주의: kibana-keystore 값은 yml에서 참조하지 않고 같은 setting 이름으로 자동 적용
  - 주의: Docker 이미지는 대문자_밑줄 환경변수를 CLI 인자로 바꿈 (파일 밖)
  - 출처: https://www.elastic.co/docs/deploy-manage/deploy/self-managed/configure-kibana , https://www.elastic.co/guide/en/kibana/current/secure-settings.html , https://www.elastic.co/guide/en/kibana/current/docker.html
- 생성기 위치: 생성기 host yaml_dotted. 치환은 모든 설정 값

### `rabbitmq.conf`
- 읽는 프로그램: RabbitMQ (cuttlefish)
- 생성기 host style: sysctl
- [참조] rabbitmq_env_interpolation: `$(SEED_USER_PASSWORD)` / `$(SEED_USERNAME)` / `deployment-$(DEPLOYMENT_ID)`
  - 위치: 값 (전체 또는 일부)
  - 해석 시점: 파일 파싱·검증 전에 문자열로 치환. 이름 모양: 환경변수 이름. 따옴표: -
  - 주의: `${VAR}`는 rabbitmq.conf 문법 아님
  - 주의: `encrypted:<base64>`는 암호화 값 (참조 아님)
  - 주의: advanced.config의 `{encrypted,<<"...">>}`도 암호문
  - 참조 아님: `${SEED_USER_PASSWORD}`
  - 출처: https://github.com/rabbitmq/rabbitmq-website/blob/main/docs/configure.md#env-variable-interpolation , https://github.com/rabbitmq/rabbitmq-website/blob/main/docs/configure.md#configuration-encryption
- 생성기 위치: 생성기 host sysctl: `group.key = value`. `$(X)`는 파싱 전 문자열 치환이라 어떤 값에서도 치환

### Kafka `server.properties`
- 읽는 프로그램: Kafka (AbstractConfig + ConfigTransformer)
- 생성기 host style: properties
- [참조] kafka_config_provider: `${file:/etc/kafka/secrets.properties:ssl.keystore.password}` / `${fileProvider:/path/to/connector-credentials.properties:dbPassword}` / `${envVarProvider:KAFKA_SSL_PASSWORD}` / `${dirProvider:/etc/kafka/secrets:keystore-password}`
  - 위치: 모든 설정 값 (`config.providers=<alias>` + `config.providers.<alias>.class=...` 선언 필요)
  - 해석 시점: 설정 파싱 시 provider가 조회. 이름 모양: `${<alias>:[<path>:]<key>}`; alias는 사용자가 정함 (file/env/dir 고정 아님). 따옴표: -
  - 주의: provider 선언이 없으면 `${...}`는 리터럴
  - 주의: EnvVarConfigProvider는 allowlist.pattern, File/DirectoryConfigProvider는 allowed.paths로 제한
  - 주의: `${VAR}`(콜론 없음)는 provider 문법 아님
  - 참조 아님: `${KAFKA_SSL_PASSWORD}`
  - 출처: https://github.com/apache/kafka/blob/trunk/docs/configuration/configuration-providers.md , https://github.com/apache/kafka/blob/trunk/clients/src/main/java/org/apache/kafka/common/config/ConfigTransformer.java#L35-L58 , https://github.com/apache/kafka/blob/trunk/clients/src/main/java/org/apache/kafka/common/config/provider/EnvVarConfigProvider.java#L36-L37 , https://github.com/apache/kafka/blob/trunk/clients/src/main/java/org/apache/kafka/common/config/provider/FileConfigProvider.java#L47-L53
- 생성기 위치: 생성기 host properties: `group.key=value`. provider 선언이 같은 파일에 있으면 임의 key 값도 변환 대상

### JAAS `.conf`
- 읽는 프로그램: JDK sun.security.provider.ConfigFile (PropertyExpander), Kafka sasl.jaas.config (properties 안)
- 생성기 host style: jaas
- [참조] jaas_system_property_expansion: `${user.home}/kafka.keytab` / `${kafka.client.password}` / `${/}`
  - 위치: LoginModule option 값 (`key="value"`)
  - 해석 시점: JAAS 설정 로드 시 (policy.expandProperties 기본 true). 이름 모양: Java 시스템 속성 이름 (`-Dname=`), `${/}`는 파일 구분자. 따옴표: 큰따옴표 option 값 안
  - 주의: 환경변수가 아니라 시스템 속성
  - 주의: `${{...}}`는 확장 안 함 (리터럴)
  - 주의: 미정의 속성은 오류 또는 빈 문자열 (strict 여부에 따름)
  - 주의: `keyTab="/path"`는 keytab 파일 경로 참조
  - 참조 아님: `${{kafka.client.password}}`
  - 출처: https://docs.oracle.com/en/java/javase/21/docs/api/jdk.security.auth/com/sun/security/auth/login/ConfigFile.html , https://github.com/openjdk/jdk/blob/master/src/java.base/share/classes/sun/security/util/PropertyExpander.java#L78-L130 , https://github.com/openjdk/jdk/blob/master/src/java.base/share/classes/sun/security/provider/ConfigFile.java#L185-L190
- 생성기 위치: 생성기 host jaas: `Name { LoginModule required key="v"; };`. 값의 `${prop}`는 시스템 속성 확장

### `nginx.conf`
- 읽는 프로그램: nginx, docker nginx 이미지 entrypoint (envsubst 템플릿)
- 생성기 host style: nginx
- [참조] nginx_runtime_variable: `$http_authorization` / `$api_token` / `${api_token}` / `"Bearer $api_token"`
  - 위치: 변수를 지원하는 directive 인자만 (proxy_set_header, set, map, auth_basic 등)
  - 해석 시점: 요청 처리 시 (설정 로드 시 아님). 이름 모양: nginx 변수 (`set`/`map`으로 정의하거나 내장 `$http_*` 등). 따옴표: -
  - 주의: nginx 변수는 OS 환경변수가 아님 (env directive는 worker에 환경변수를 넘길 뿐 설정에서 읽지 못함)
  - 주의: FAQ: 변수를 템플릿 매크로로 쓰지 말 것
  - 주의: `env NAME=value;`의 value는 리터럴
  - 출처: https://nginx.org/en/docs/varindex.html , https://nginx.org/en/docs/ngx_core_module.html#env , https://nginx.org/en/docs/faq/variables_in_config.html
- [참조, docker nginx image] nginx_docker_envsubst_template: `${NGINX_PORT}` / `${API_TOKEN}`
  - 위치: `/etc/nginx/templates/*.template` 파일 전체 (nginx.conf 자체 아님)
  - 해석 시점: 컨테이너 시작 시 envsubst가 conf.d로 출력. 이름 모양: 환경변수 이름. 따옴표: -
  - 주의: 템플릿이 아닌 nginx.conf의 `${x}`는 nginx 변수 참조로 해석됨 (미정의면 설정 오류)
  - 출처: https://github.com/docker-library/docs/blob/master/nginx/content.md#L74-L103
- [참조] nginx_file_refs: `auth_basic_user_file conf/htpasswd;` / `include /etc/nginx/secrets/*.conf;`
  - 위치: 지시자
  - 해석 시점: 설정 로드 시 파일 읽음. 이름 모양: 경로. 따옴표: -
  - 출처: https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html#auth_basic_user_file , https://nginx.org/en/docs/ngx_core_module.html#include
- 생성기 위치: 생성기 host nginx: 파일 맨 위 `env NAME=value;` (main context). env 값에는 변수 확장이 없음 → `env X=$api_token;`은 리터럴 `$api_token`

### `.htpasswd`
- 읽는 프로그램: Apache htpasswd / nginx auth_basic
- 생성기 host style: 없음 (NO_HOST)
- 참조 문법 없음: `user:hash` 줄뿐. 참조 문법 없음
  - 근거: https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html#auth_basic_user_file
- 생성기 위치: NO_HOST(htpasswd)

### `haproxy.cfg`
- 읽는 프로그램: HAProxy
- 생성기 host style: haproxy
- [참조] haproxy_env_var: `"$HAPROXY_USER"` / `"${STATS_PASSWORD}"` / `"${LOCAL_SYSLOG-127.0.0.1}:514"` / `"fd@${FD_APP1}"` / `"${BACKENDS[*]}"`
  - 위치: 큰따옴표 안 인자 어디든 (global setenv 포함)
  - 해석 시점: 설정 파싱 시. 이름 모양: 영숫자+`_`, 숫자 시작 불가. 따옴표: 반드시 큰따옴표 (작은따옴표/따옴표 없음은 리터럴)
  - 주의: 기본값 `-`는 미존재만 대체 (빈 값은 아님)
  - 주의: 큰따옴표 안 리터럴 `$`는 `\$`
  - 주의: `userlist`의 `password $6$...`는 crypt 해시 (참조 아님)
  - 참조 아님: `'${STATS_PASSWORD}'` / `${STATS_PASSWORD}`
  - 출처: https://github.com/haproxy/haproxy/blob/master/doc/configuration.txt#L936-L960 , https://github.com/haproxy/haproxy/blob/master/doc/configuration.txt#L750-L765
- 생성기 위치: 생성기 host haproxy: global 섹션 `setenv NAME value` (값은 큰따옴표 또는 없음). 큰따옴표면 `"${OTHER}"`가 실제 확장됨

### `traefik.yml`
- 읽는 프로그램: Traefik (static/install config), Traefik file provider (dynamic config)
- 생성기 host style: yaml
- [참조] traefik_go_template_env: `{{ env "MY_ENV_VAR" }}` / `{{ env "BASIC_AUTH_USERS" }}`
  - 위치: file provider가 읽는 dynamic 설정 파일만
  - 해석 시점: dynamic 설정 로드 시 Go template + sprig. 이름 모양: 환경변수 이름. 따옴표: YAML에서는 따옴표로 감싸기
  - 주의: Traefik 메인 static 설정 파일(traefik.yml)에서는 템플릿이 동작하지 않음 (문서 명시) → 리터럴
  - 출처: https://github.com/traefik/traefik/blob/v3.3/docs/content/providers/file.md#L198-L220
- [참조] traefik_file_refs: `usersFile: /etc/traefik/users` / `storage: /letsencrypt/acme.json` / `CF_API_EMAIL_FILE=/run/secrets/traefik_cf-api-email`
  - 위치: basicAuth/digestAuth `usersFile`, ACME `storage`, lego 환경변수 `_FILE` (파일 밖)
  - 해석 시점: 로드 시 파일 읽음. 이름 모양: 경로. 따옴표: -
  - 주의: `_FILE` 변형은 환경변수 이름이라 traefik.yml 값 아님
  - 출처: https://doc.traefik.io/traefik/reference/routing-configuration/http/middlewares/basicauth/ , https://github.com/traefik/traefik/blob/v3.3/docs/content/https/acme.md#L309-L313
- 생성기 위치: 생성기 host yaml: 최상위 임의 맵 (static 파일). `{{ env "X" }}`는 static 파일에서 리터럴

### `acme.json`
- 읽는 프로그램: Traefik ACME storage
- 생성기 host style: json
- 참조 문법 없음: Traefik이 써 넣는 인증서/계정 키 저장소(JSON). 참조 문법 없음, 값 자체가 키/인증서
  - 근거: https://github.com/traefik/traefik/blob/v3.3/docs/content/https/acme.md
- 생성기 위치: 생성기 host json: 리터럴

### `httpd.conf`
- 읽는 프로그램: Apache httpd
- 생성기 host style: apache
- [참조] httpd_define_env_var: `${DB_PASSWORD}` / `${APACHE_RUN_USER}` / `${SSL_DIR}/server.key`
  - 위치: 설정 줄 어디든
  - 해석 시점: 설정 파싱 시 (Define 값 → 시작 전 셸 환경변수 순). 이름 모양: Define 이름 또는 환경변수 (`:` 불가). 따옴표: -
  - 주의: SetEnv로 정의한 변수는 설정 확장에 못 씀 (너무 늦음)
  - 주의: 못 찾으면 `${VAR}` 그대로 남고 경고
  - 주의: `$VAR`(중괄호 없음)는 리터럴
  - 주의: `%{ENV:VAR}`는 mod_rewrite/ap_expr 요청 시점 문법
  - 참조 아님: `$DB_PASSWORD`
  - 출처: https://httpd.apache.org/docs/2.4/configuring.html#syntax , https://httpd.apache.org/docs/2.4/mod/core.html#define
- [참조] httpd_passphrase_exec: `SSLPassPhraseDialog exec:/usr/local/bin/ssl-pass.sh`
  - 위치: SSLPassPhraseDialog
  - 해석 시점: 시작 시 외부 프로그램으로 개인키 암호문구 획득. 이름 모양: 실행 파일 경로. 따옴표: -
  - 출처: https://httpd.apache.org/docs/2.4/mod/mod_ssl.html#sslpassphrasedialog
- 생성기 위치: 생성기 host apache: `SetEnv NAME value`. SetEnv 값의 `${OTHER}`는 파싱 시 Define/시작 환경변수로 확장됨

## 네트워크 / 키 파일 / OS

### `wg0.conf`
- 읽는 프로그램: wg-quick (bash), wg setconf
- 생성기 host style: 없음 (NO_HOST)
- [참조] wgquick_hook_secret_source: `PreUp = wg set %i private-key <(pass WireGuard/private-keys/%i)` / `PostUp = wg set %i private-key /etc/wireguard/%i.key` / `PostUp = wg set %i peer ABC= preshared-key /etc/wireguard/psk`
  - 위치: `[Interface]`의 PreUp/PostUp (bash로 실행, `%i`는 인터페이스 이름)
  - 해석 시점: wg-quick up 시. 이름 모양: 파일 경로 또는 프로세스 치환. 따옴표: -
  - 주의: PrivateKey/PresharedKey 값 자체에는 참조 문법 없음 (base64 키)
  - 출처: https://github.com/WireGuard/wireguard-tools/blob/master/src/man/wg-quick.8#L95-L100 , https://github.com/WireGuard/wireguard-tools/blob/master/src/man/wg-quick.8#L166-L171 , https://github.com/WireGuard/wireguard-tools/blob/master/src/man/wg.8#L58
- 생성기 위치: NO_HOST(section 89)

### `*.ovpn`
- 읽는 프로그램: OpenVPN
- 생성기 host style: ovpn
- [참조] openvpn_file_refs: `auth-user-pass /etc/openvpn/creds.txt` / `askpass /etc/openvpn/key-pass.txt` / `tls-auth ta.key 1` / `tls-crypt /etc/openvpn/tc.key` / `pkcs12 /etc/openvpn/client.p12`
  - 위치: 지시자 인자
  - 해석 시점: 연결 시 파일 읽음 (auth-user-pass는 user/pass 2줄). 이름 모양: 파일 경로. 따옴표: -
  - 주의: `<auth-user-pass>...</auth-user-pass>` 인라인 블록은 평문 값
  - 주의: 설정 값에 `$VAR` 확장 없음 (문서에 없음)
  - 출처: https://github.com/OpenVPN/openvpn/blob/master/doc/man-sections/client-options.rst#L61-L84 , https://github.com/OpenVPN/openvpn/blob/master/doc/man-sections/tls-options.rst#L33-L40 , https://github.com/OpenVPN/openvpn/blob/master/doc/man-sections/tls-options.rst#L236 , https://github.com/OpenVPN/openvpn/blob/master/doc/man-sections/tls-options.rst#L302-L308 , https://github.com/OpenVPN/openvpn/blob/master/doc/man-sections/tls-options.rst#L483-L526
- 생성기 위치: 생성기 host ovpn: `setenv NAME value` (스크립트에 넘길 환경변수). 값은 리터럴

### `ipsec.secrets`
- 읽는 프로그램: strongSwan (stroke) / ipsec.secrets
- 생성기 host style: 없음 (NO_HOST)
- [참조] ipsec_secrets_refs: `: RSA moonKey.pem` / `: RSA /etc/ipsec.d/private/key.pem %prompt` / `: P12 client.p12 %prompt` / `include ipsec.*.secrets`
  - 위치: RSA/ECDSA/P12 항목과 include 줄
  - 해석 시점: 데몬 시작/재로드 시 파일 읽음, %prompt는 사용자에게 묻기. 이름 모양: 파일 경로 (상대는 ipsec.d/private 기준). 따옴표: 암호문구는 따옴표 가능
  - 주의: PSK/EAP/XAUTH 비밀은 값 자체 (참조 없음)
  - 출처: https://github.com/strongswan/strongswan/blob/master/man/ipsec.secrets.5.in#L115-L160
- 생성기 위치: NO_HOST(ipsec)

### `wpa_supplicant.conf`
- 읽는 프로그램: wpa_supplicant
- 생성기 host style: 없음 (NO_HOST)
- [참조] wpa_ext_password: `psk=ext:home_psk` / `password=ext:eap_password` / `ext_password_backend=file:/etc/wpa_supplicant/passwords.conf`
  - 위치: network 블록 psk/password 값, 전역 ext_password_backend
  - 해석 시점: 연결 시 외부 저장소(backend)에서 조회. 이름 모양: 외부 필드 이름. 따옴표: 따옴표 없음 (따옴표면 평문 passphrase)
  - 주의: private_key="pkcs11:..."/"blob://name"/"hash://..."는 키 위치 참조
  - 출처: https://android.googlesource.com/platform/external/wpa_supplicant_8/+/refs/heads/main/wpa_supplicant/wpa_supplicant.conf#370 , https://android.googlesource.com/platform/external/wpa_supplicant_8/+/refs/heads/main/wpa_supplicant/wpa_supplicant.conf#1094
- 생성기 위치: NO_HOST(wpa)

### `id_rsa`, `id_ed25519`
- 읽는 프로그램: OpenSSH
- 생성기 host style: 없음 (NO_HOST)
- 참조 문법 없음: PEM/OpenSSH armor 키 파일. 파일 전체가 키 값, 참조 문법 없음
  - 근거: https://github.com/openssh/openssh-portable/blob/master/PROTOCOL.key , https://www.rfc-editor.org/rfc/rfc7468.txt
- 생성기 위치: NO_HOST(pem)

### `*.pem`, `*.key`
- 읽는 프로그램: OpenSSL
- 생성기 host style: 없음 (NO_HOST)
- 참조 문법 없음: PEM armor(`-----BEGIN ...-----`) 블록. 참조 문법 없음
  - 근거: https://www.rfc-editor.org/rfc/rfc7468.txt
- 생성기 위치: NO_HOST(pem)

### `*.p12`, `*.pfx` (바이너리, ASN.1 DER)
- 읽는 프로그램: OpenSSL / keytool
- 생성기 host style: 없음 (NO_HOST)
- 참조 문법 없음: 바이너리 DER 컨테이너 (생성기는 openssl 출력 텍스트). 참조 문법 없음
  - 근거: https://www.rfc-editor.org/rfc/rfc7292.txt
- 생성기 위치: NO_HOST(openssl-dump)

### `*.jks` (바이너리)
- 읽는 프로그램: Java keytool
- 생성기 host style: 없음 (NO_HOST)
- 참조 문법 없음: 바이너리 keystore (생성기는 keytool 출력 텍스트). 참조 문법 없음
  - 근거: https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html
- 생성기 위치: NO_HOST(text)

### systemd 유닛 파일
- 읽는 프로그램: systemd (PID 1 / user manager)
- 생성기 host style: systemd
- [참조] systemd_specifier: `%d/api_token` / `%d/db_password` / `%h/.config/app/token` / `%i`
  - 위치: 대부분 설정 값 (Environment=, ExecStart= 등; 지원 여부는 설정별)
  - 해석 시점: 유닛 로드/실행 시. 이름 모양: `%d`=$CREDENTIALS_DIRECTORY, `%h`=홈, `%i`=인스턴스. 따옴표: -
  - 주의: `%%`는 리터럴 `%`
  - 주의: Environment= 값에서는 `$VAR` 확장이 없고 `$`는 특별 의미 없음 → `Environment=TOKEN=${API_TOKEN}`은 리터럴; 자격증명 경로는 `%d/<id>`
  - 참조 아님: `%%d`
  - 출처: https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html#Specifiers , https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#Environment= , https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#Credentials
- [참조] systemd_credentials: `LoadCredential=api_token:/etc/app/token` / `LoadCredentialEncrypted=db_password` / `ImportCredential=app.*` / `SetCredential=api_token:dev-only`
  - 위치: [Service] 섹션
  - 해석 시점: 서비스 시작 시 $CREDENTIALS_DIRECTORY/<id>로 제공. 이름 모양: credential ID (파일명으로 쓸 수 있는 ASCII) + 경로/소켓. 따옴표: -
  - 주의: SetCredential= 값은 평문 (참조 아님)
  - 주의: 상대 경로/ID만 주면 credstore 디렉터리에서 찾음
  - 출처: https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#LoadCredential=ID:PATH
- [참조] systemd_exec_env_expansion: `${CREDENTIALS_DIRECTORY}/api_token` / `$API_TOKEN` / `${API_TOKEN}`
  - 위치: ExecStart=/ExecStartPre= 등 명령줄만
  - 해석 시점: 명령 실행 직전 (Environment=/EnvironmentFile= 값으로). 이름 모양: 환경변수 이름. 따옴표: `$FOO` 단독 단어는 공백으로 분리, `${FOO}`는 한 인자
  - 주의: `$$`는 리터럴 `$`
  - 주의: `:` 접두 실행 파일은 확장 안 함
  - 주의: EnvironmentFile=은 파일 경로 참조
  - 출처: https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html#Command%20lines , https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#EnvironmentFile=
- 생성기 위치: 생성기 host systemd: [Service]의 `Environment=NAME=value`. 이 위치는 `$VAR` 확장 없음, `%d`/`%h` 지정자만 확장

### `crontab`
- 읽는 프로그램: cron (cronie / Debian cron), /bin/sh (명령 부분)
- 생성기 host style: crontab
- [참조] cron_command_shell_var: `$HOME/bin/daily.job` / `curl -H "Authorization: Bearer $API_TOKEN" https://api.example.com/ping`
  - 위치: 명령 필드 (6번째 이후)
  - 해석 시점: 작업 실행 시 SHELL(/bin/sh)이 확장. 이름 모양: 환경변수 (crontab의 `name = value` 포함). 따옴표: 셸 인용
  - 주의: `name = value` 환경 설정 줄의 값 확장은 man page에 정의되지 않음 (값은 따옴표로 공백 보존만)
  - 주의: 명령 안 `%`는 줄바꿈으로 바뀜 → `\%`로 이스케이프
  - 출처: https://man7.org/linux/man-pages/man5/crontab.5.html , https://manpages.debian.org/bookworm/cron/crontab.5.en.html
- 생성기 위치: 생성기 host crontab: 첫 작업 줄 앞 `NAME=value` 환경 설정. 이 값의 `$X` 확장은 문서에 없음 → 리터럴로 취급하는 게 안전

### `supervisord.conf`
- 읽는 프로그램: Supervisor (3.2+)
- 생성기 host style: ini_tight
- [참조] supervisor_env_expansion: `%(ENV_API_TOKEN)s` / `%(ENV_LOGLEVEL)s` / `%(here)s/secrets/token` / `%(program_name)s`
  - 위치: 모든 옵션 (3.2+)
  - 해석 시점: supervisord 시작 시 (시작 시점 환경). 이름 모양: `ENV_<변수명>`, `here` 등 정해진 이름. 따옴표: -
  - 주의: `%%`는 리터럴 `%` (Python 보간)
  - 주의: `${VAR}`/`$VAR`는 리터럴
  - 참조 아님: `${API_TOKEN}`
  - 출처: https://supervisord.org/configuration.html#environment-variables
- 생성기 위치: 생성기 host ini_tight: `[group]` key=value. `%(ENV_X)s`는 실제 확장 (미정의면 오류)

### `sasl_passwd` (Postfix)
- 읽는 프로그램: Postfix postmap lookup table
- 생성기 host style: 없음 (NO_HOST)
- 참조 문법 없음: `[host]:port user:password` lookup table 줄. 참조 문법 없음 (main.cf의 smtp_sasl_password_maps가 이 파일을 가리킴)
  - 근거: https://www.postfix.org/SASL_README.html
- 생성기 위치: NO_HOST(postmap)

### `.msmtprc`
- 읽는 프로그램: msmtp
- 생성기 host style: 없음 (NO_HOST)
- [참조] msmtp_passwordeval: `passwordeval "gpg --no-tty -q -d ~/.msmtp-password.gpg"` / `passwordeval pass show mail/smtp`
  - 위치: account 블록 명령
  - 해석 시점: 인증 시 명령 stdout을 비밀번호로 사용. 이름 모양: 셸 명령. 따옴표: -
  - 주의: password를 쓰지 않으면 시스템 key ring(Gnome key ring, macOS Keychain)에서 찾는 방법이 문서의 첫 번째 방법
  - 주의: 파일 이름 앞 `~`는 $HOME으로 치환 (경로 명령에서)
  - 출처: https://marlam.de/msmtp/msmtp.html#index-passwordeval , https://marlam.de/msmtp/msmtp.html#Authentication
- 생성기 위치: NO_HOST(msmtp)

### `.fetchmailrc`
- 읽는 프로그램: fetchmail
- 생성기 host style: 없음 (NO_HOST)
- 참조 문법 없음: password는 rc 파일의 평문 토큰. 생략하면 ~/.netrc를 찾고 그다음 프롬프트. rc 문법에 치환/명령 참조 없음
  - 근거: https://www.fetchmail.info/fetchmail-man.html#using-netrc-files
- 생성기 위치: NO_HOST(fetchmail)

### `/etc/fstab` (cifs)
- 읽는 프로그램: mount / mount.cifs
- 생성기 host style: 없음 (NO_HOST)
- [참조] cifs_credentials_option: `credentials=/etc/samba/creds/share` / `cred=/root/.smbcred`
  - 위치: 4번째 필드(마운트 옵션) 안
  - 해석 시점: mount 시 파일에서 username/password/domain 읽음. 이름 모양: 파일 경로. 따옴표: 공백은 `\040`
  - 주의: fstab에는 변수 확장 없음
  - 주의: password 옵션 생략 시 환경변수 PASSWD / PASSWD_FILE (mount.cifs, 파일 밖)
  - 출처: https://man7.org/linux/man-pages/man8/mount.cifs.8.html , https://man7.org/linux/man-pages/man5/fstab.5.html
- 생성기 위치: NO_HOST(fstab)

### Samba/CIFS credentials 파일
- 읽는 프로그램: mount.cifs
- 생성기 host style: 없음 (NO_HOST)
- 참조 문법 없음: `username=`, `password=`, `password2=`, `domain=` 줄만 읽는 평문 파일. 참조 문법 없음
  - 근거: https://man7.org/linux/man-pages/man8/mount.cifs.8.html
- 생성기 위치: NO_HOST(section 104)

## 생성기 host style (infra_config_generic.py HOSTS)

### dotenv (dotenv)
- KEY=VALUE 줄. 참조 해석은 읽는 프로그램에 따라 다름 (compose / python-dotenv / dotenv-expand / Ruby dotenv / op run)
- 쓰는 section: `.env` / `.env.production` / `.env.local`

### shell (shell)
- `export NAME=value`. 현재 어떤 section도 shell 형식을 쓰지 않음 (HOSTS에만 있음). POSIX sh 파라미터 확장
- 쓰는 section: 없음
- [참조] posix_shell_expansion: `$API_TOKEN` / `${API_TOKEN}` / `${API_TOKEN:-dev}` / `${API_TOKEN-dev}` / `${API_TOKEN:=dev}` / `${API_TOKEN:?unset}` / `${API_TOKEN:+x}` / `$(cat /run/secrets/api_token)` / `` `cat /run/secrets/api_token` ``
  - 주의: `$$`는 셸에서 PID (리터럴 `$` 아님)
  - 주의: `%VAR%`는 cmd.exe 문법
  - 출처: https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html#tag_19_06_02

### dockerfile (dockerfile)
- ENV/ARG 줄. ENV 값은 builder가 `$VAR`/`${VAR}` 치환
- 쓰는 section: `Dockerfile`

### systemd (systemd)
- [Service] Environment=. `$` 확장 없음, `%d`/`%h` 등 지정자만
- 쓰는 section: systemd 유닛 파일

### crontab (crontab)
- `NAME=value` 환경 줄. 값 확장 문서 없음; 명령 부분만 /bin/sh 확장
- 쓰는 section: `crontab`

### nginx (nginx)
- main context `env NAME=value;`. env 값 확장 없음
- 쓰는 section: `nginx.conf`

### haproxy (haproxy)
- global `setenv NAME value`. 큰따옴표 값 안 `$VAR`/`${VAR}`는 파싱 시 확장
- 쓰는 section: `haproxy.cfg`

### apache (apache)
- `SetEnv NAME value`. `${VAR}`는 Define/시작 환경변수로 파싱 시 확장
- 쓰는 section: `httpd.conf`

### ovpn (ovpn)
- `setenv NAME value`. 확장 문법 없음
- 쓰는 section: `*.ovpn`

### ini (ini)
- `[group]` key = value. 파서마다 다름: RawConfigParser(aws, pip, twine)=없음, interpolation=None(OCI)=없음, BasicInterpolation(boto, knack)=`%(x)s`, Grafana=`$__env{}`/`${}`, supervisord=`%(ENV_X)s`, s3cmd=값 전체 `$VAR`(알려진 옵션만)
- 쓰는 section: `~/.aws/credentials`, `~/.aws/config`, `~/.s3cfg`, `rclone.conf`, `grafana.ini`, `.my.cnf` / `my.cnf`
- [참조] python_configparser_interpolation: `%(home_dir)s` / `%(api_token)s` / `${api_token}` / `${secrets:api_token}`
  - 주의: RawConfigParser / interpolation=None이면 둘 다 리터럴
  - 주의: BasicInterpolation에서 `%%`는 리터럴 `%`, 단독 `%`는 오류
  - 주의: 환경변수가 아니라 같은 파일 안 값 참조
  - 출처: https://docs.python.org/3/library/configparser.html#configparser.BasicInterpolation , https://docs.python.org/3/library/configparser.html#configparser.ExtendedInterpolation

### ini_tight (ini)
- ini와 같음 (key=value 공백 없음)
- 쓰는 section: `~/.oci/config`, `supervisord.conf`
- [참조] python_configparser_interpolation: `%(home_dir)s` / `%(api_token)s` / `${api_token}` / `${secrets:api_token}`
  - 주의: RawConfigParser / interpolation=None이면 둘 다 리터럴
  - 주의: BasicInterpolation에서 `%%`는 리터럴 `%`, 단독 `%`는 오류
  - 주의: 환경변수가 아니라 같은 파일 안 값 참조
  - 출처: https://docs.python.org/3/library/configparser.html#configparser.BasicInterpolation , https://docs.python.org/3/library/configparser.html#configparser.ExtendedInterpolation

### ini_colon (ini)
- ini와 같음 (key: value 허용)
- 쓰는 section: `~/.boto`, `~/.pypirc`, `pip.conf`
- [참조] python_configparser_interpolation: `%(home_dir)s` / `%(api_token)s` / `${api_token}` / `${secrets:api_token}`
  - 주의: RawConfigParser / interpolation=None이면 둘 다 리터럴
  - 주의: BasicInterpolation에서 `%%`는 리터럴 `%`, 단독 `%`는 오류
  - 주의: 환경변수가 아니라 같은 파일 안 값 참조
  - 출처: https://docs.python.org/3/library/configparser.html#configparser.BasicInterpolation , https://docs.python.org/3/library/configparser.html#configparser.ExtendedInterpolation

### ini_ansible (ini)
- `[group:vars]` key=value. Ansible이 사용 시점에 Jinja2 `{{ }}` 템플릿
- 쓰는 section: Ansible inventory/hosts, `group_vars/`, `host_vars/`

### properties (properties)
- `group.key=value`. java.util.Properties 자체는 치환 없음; Spring Boot `${}`, Kafka provider `${alias:path:key}`가 읽는 쪽에서 해석
- 쓰는 section: `gradle.properties`, `application.yml` / `application.properties` (Spring Boot), Kafka `server.properties`

### sysctl (sysctl)
- `group.key = value` (rabbitmq.conf). `$(VAR)` 파싱 전 치환
- 쓰는 section: `rabbitmq.conf`

### npmrc (npmrc)
- `group.key=value`. `${VAR}`/`${VAR?}`는 key와 값 모두 치환
- 쓰는 section: `~/.npmrc`

### yaml (yaml)
- 최상위 `<group>:` 맵. YAML 자체의 `&anchor`/`*alias`는 구조 참조(비밀 참조 아님). 치환 문법은 읽는 프로그램 것
- 쓰는 section: Helm `values.yaml`, `kustomization.yaml`, Ansible inventory/hosts, `group_vars/`, `host_vars/`, Puppet Hiera yaml, `.github/workflows/*.yml`, `.circleci/config.yml`, `.travis.yml`, `bitbucket-pipelines.yml`, `azure-pipelines.yml`, `buildspec.yml`, `cloudbuild.yaml`, `.drone.yml`, `.yarnrc.yml`, `~/.gem/credentials`, `prometheus.yml`, `alertmanager.yml`, `datadog.yaml`, `newrelic.yml`, `application.yml` / `application.properties` (Spring Boot), `config/database.yml` (Rails), `serverless.yml` (Serverless Framework, AWS), `app.yaml` (Google App Engine), `mongod.conf`, `traefik.yml`
- [구조] yaml_alias: `*db_creds` / `<<: *defaults`
  - 주의: 외부 비밀 참조 아님 (같은 문서 안 노드 재사용)
  - 주의: `<<` merge key는 YAML 1.1 관례
  - 출처: https://yaml.org/spec/1.2.2/#692-node-anchors , https://yaml.org/spec/1.2.2/#71-alias-nodes

### yaml_compose (yaml)
- 최상위 `x-<group>:`. compose 치환 적용
- 쓰는 section: `docker-compose.yml`

### yaml_gitlab (yaml)
- `.group:` hidden key. 확장은 keyword 기준이라 hidden key 값은 그대로
- 쓰는 section: `.gitlab-ci.yml`

### yaml_dotted (yaml)
- 최상위 `group.key: value` (filebeat/logstash/ES/kibana). Elastic 계열 `${VAR}`/`${VAR:default}` 치환
- 쓰는 section: `filebeat.yml`, `logstash.yml` / keystore (짧게), `elasticsearch.yml`, `kibana.yml`

### yaml_k8s (yaml)
- 추가 Secret(stringData)/ConfigMap(data) 문서. API server는 치환 없음
- 쓰는 section: Kubernetes Secret 매니페스트, Kubernetes ConfigMap

### yaml_kubeconfig (yaml)
- `extensions[].extension` 맵. 치환 없음
- 쓰는 section: `~/.kube/config`

### yaml_pulumi (yaml)
- `config:` 아래 `ns:key`. 치환 없음 (`secure:`만 특수)
- 쓰는 section: `Pulumi.<stack>.yaml`

### yaml_cfn (yaml)
- `Mappings.<G>.Config.<key>`. 내장 함수 불가 위치
- 쓰는 section: CloudFormation 템플릿

### json (json)
- JSON 객체 추가. JSON(RFC 8259)에는 참조 문법 없음; 해석은 읽는 프로그램 것 (대부분 없음)
- 쓰는 section: `~/.docker/config.json`, `terraform.tfvars`, `*.auto.tfvars`, `terraform.tfstate`, `credentials.tfrc.json`, `.terraformrc`, GCP 서비스 계정 키 JSON, `application_default_credentials.json`, `~/.azure/`, Composer `auth.json`, `appsettings.json` (.NET), `vercel.json`, `google-services.json`, `firebase.json`, `acme.json`

### toml (toml)
- `[group]`/inline table. TOML 사양에 참조/치환 없음 (netlify는 signed만 예외)
- 쓰는 section: `netlify.toml`

### xml (xml)
- element/attribute. XML 엔티티 참조 `&name;`(DTD 정의, 외부 엔티티 SYSTEM)는 XML 문법; Maven `${env.X}`, NuGet `%X%`는 프로그램 것
- 쓰는 section: Jenkins `credentials.xml`, `~/.m2/settings.xml`, `NuGet.config`
- [참조] xml_entity_reference: `&api_token;` / `<!ENTITY api_token SYSTEM "file:///run/secrets/api_token">`
  - 주의: `&amp;` `&lt;` 등 미리 정의된 엔티티는 문자 이스케이프
  - 주의: 많은 파서가 외부 엔티티를 막음 (XXE 방지) → 실제 설정 파일에서는 드묾
  - 출처: https://www.w3.org/TR/xml/#sec-entity-decl , https://www.w3.org/TR/xml/#sec-external-ent

### hcl_locals (hcl)
- `locals { g = { k = v } }` (Terraform/Packer). 값 자리 식 `var.x`, `data.*`, 함수
- 쓰는 section: `*.tf`, `*.pkr.hcl` (Packer)

### hcl_top (hcl)
- 최상위 `g = { k = v }` (tfvars/.terraformrc). tfvars는 식 불가, .terraformrc는 ExpandEnv 3개 필드만
- 쓰는 section: `terraform.tfvars`, `*.auto.tfvars`, `credentials.tfrc.json`, `.terraformrc`

### ruby_vagrant (ruby)
- `g = { k: v }` Ruby 해시. `ENV['X']`, `"#{...}"`
- 쓰는 section: `Vagrantfile`

### ruby_knife (ruby)
- `knife[:g] = { k: v }`. Ruby 식
- 쓰는 section: `knife.rb` (Chef, config.rb와 동일 설정)

### groovy (groovy)
- `def g = [k: v]` Groovy 맵. `env.X`, `"${...}"` GString
- 쓰는 section: `Jenkinsfile`

### python (python)
- `G = dict(k=v)`. Python 식 `os.environ[...]`
- 쓰는 section: `settings.py` (Django)

### php (php)
- `$g = ['k' => 'v'];` 작은따옴표. `getenv('X')`; 작은따옴표 문자열은 변수 확장 없음
- 쓰는 section: `wp-config.php`

### logstash (logstash)
- `mutate { add_field => { "k" => v } }`. `${VAR}`/`${VAR:default}` 치환, `%{field}`는 이벤트 필드
- 쓰는 section: `logstash.conf` (플러그인 옵션)

### jaas (jaas)
- LoginModule option `k="v"`. `${system.property}` 확장
- 쓰는 section: JAAS `.conf`
