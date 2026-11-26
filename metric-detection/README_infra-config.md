# infra-config: 인프라 설정 파일 비밀값 데이터

CredData, Nosey Parker에 이은 세 번째 소스다. 기존 데이터가 비어 있던 곳을 채운다. 탐지기가 놓치거나 잘못 잡는 경우를 일부러 만든다.

- **1부, 스펙 커버리지.** [infra-config-secret-keys.md](../infra-config-secret-keys.md)(인프라 설정 파일 104종의 비밀값 key 목록)의 모든 `###` 절과 모든 항목마다 그 파일 형식의 실제 같은 파일을 **정확히 5개**씩 만든다. 항목이 말하는 인코딩(평문, base64, JSON 안 base64, PEM, 해시, 경로, 참조, 암호문)을 그대로 쓴다.
- **2부, 일반 key (1부 파일 안에 섞음).** `key`, `value`, `data`, `k`, `blob`처럼 이름만으로는 비밀인지 알 수 없는 key의 쌍을 1부 파일 안, 그 형식이 원래 중첩 map·절·확장 필드·환경변수를 쓰는 자리에 넣는다. 같은 파일에 같은 key의 비밀값과 비밀이 아닌 값(체크섬, id, 설정 이름, 경로, 자리표시자 등)이 함께 있다. 읽는 프로그램이 참조를 해석하는 형식에서는 같은 key의 참조 함정(`${VAR}`, `${{ secrets.X }}`, `var.x` 등, 그 형식의 문법)도 함께 있다. 구분자와 따옴표는 그 파일 형식의 문법을 따른다(`.env`는 `KEY=VALUE`, YAML은 `key: value`, INI는 `=`·`:`, Java properties는 `=`·`:`·공백 등). 따로 떨어진 2부 파일은 없다. 하나의 데이터셋이다.

모든 값은 시드로 만든 합성 난수다. 실제 키가 아니고, 문서에 실린 유명한 예시 값(`AKIAIOSFODNN7EXAMPLE` 등)도 쓰지 않는다. 이 저장소가 만든 데이터이므로 `meta.origin`은 `authored`, `allowed_use`는 `["rule_eval", "ml_eval", "ml_train"]`이다. 정답 기준은 [LABELING.md](LABELING.md) 하나를 따르고, 아래에는 이 데이터에 적용한 점만 적는다.

## 다시 만들기

실제 형식의 가짜 자격증명이 들어 있어 git에는 올리지 않는다(push protection). 결과는 바이트 단위로 같게 다시 만들어진다. 저장소 루트에서:

```bash
python3 metric-detection/scripts/build_infra_config.py            # 원본 파일: metric-detection/infra-config/infra-config-v1/
python3 metric-detection/scripts/build_infra_config.py --verify   # 스펙 대비 커버리지, span, 정답 규칙 검사
python3 metric-detection/scripts/convert_infra_config.py --split  # sessions/gold/labels + source_splits/infra-config-v1/
python3 metric-detection/scripts/dataset_verify.py metric-detection/data_test/sessions_from_infra-config.jsonl \
    --infra-config metric-detection/infra-config/infra-config-v1
python3 -m pytest -q metric-detection/scripts/test_infra_config.py   # 2부 문법 되읽기·깨진 줄 거부 포함
python3 -m pytest -q metric-detection/scripts/test_infra_config_reference.py   # 참조 함정 (음성 테스트 포함)
```

| 파일 | 내용 |
|---|---|
| `scripts/build_infra_config.py` | 생성기와 검사(`--verify`). 스펙을 파싱해 카탈로그와 1:1로 맞춰 본다 |
| `scripts/infra_config_catalog.py` | 1부 카탈로그: 절마다 파일 형식·경로, 항목마다 템플릿 |
| `scripts/infra_config_generic.py` | 2부: key, 값 종류, 함정 종류, 형식(host)별로 쌍을 1부 파일에 넣는 writer |
| `scripts/infra_config_grammar.py` | 2부 문법 검사: 쌍을 품은 파일을 그 형식으로 읽어 key마다 값을 되읽는다(빌드·`--verify`·테스트). 참조 함정은 `infra_config_reference.validate`로 한 번 더 검사 |
| `scripts/infra_config_reference.py` | 참조 함정: 절마다 쓰는 문법·형식·자리(`POLICY`), 넣지 않는 절과 이유(`SKIP`), 이름 slot → shape 표(`SLOTS`), 다른 도구 문법(`FOREIGN`), 검사(`validate`) |
| `infra-config/reference_syntax.json`, `.md` | 절·host style마다 읽는 프로그램이 해석하는 참조 문법(조사 결과). `scripts/reference_syntax/`가 만든다 |
| `scripts/wordlists/reference_names.json`, `.md` | 비밀이 있는 곳의 이름 34가지 모양(약 2.8만 개, hint-free 목록 포함). `scripts/reference_names/`가 만든다 |
| `scripts/infra_config_values.py` | 값 종류(합성 값과 그 판정). `value_gen.Draw`를 쓴다 |
| `scripts/convert_infra_config.py` | 세션 변환과 train/test 분할 |
| `infra-config/infra-config-v1/files/<session_id>/<경로>` | 원본 파일. 예: `home/deploy/.aws/credentials`, `charts/billing/values.yaml`, `var/lib/jenkins/credentials.xml` |
| `infra-config/infra-config-v1/annotations.jsonl` | 라벨 하나가 한 줄: 파일, 줄, 열, span, 정답 여부, kind, type, 값 종류, 절·항목 번호, `part`(1 또는 2). `part: 2`이면 `key`, `qualified_key`, `separator`, `syntax`, `role`(positive/trap/near_miss), `pair_value_kind`, `trap_category`, `group`, `host_style`, `locator`(파서가 값을 찾는 경로). 값의 sha256(값 자체는 없음) |
| `infra-config/infra-config-v1/examples.jsonl` | 파일 하나가 한 줄: 경로, 형식, 절·항목, group_id. 쌍을 품은 파일은 `p2`(host style, 쌍 수, 넣은 블록의 offset) |
| `infra-config/infra-config-v1/coverage.csv`, `coverage.md` | 1부 커버리지 표: 항목별(csv), 절별(md). 값은 없어 git에 둔다 |
| `data_test/sessions_from_infra-config.jsonl` | 파일 하나가 세션 하나, item 하나(channel `tool_output`, 에이전트가 읽은 파일 전체). `meta.path`에 경로 |
| `data_answer/gold_from_infra-config.jsonl` | 정답 span |
| `labels_from_infra-config.jsonl` | 모든 라벨과 판정(값 없음) |
| `source_splits/infra-config-v1/` | `train.txt`, `test.txt`, `groups.jsonl`, `manifest.json` |

## 규모

| | 파일(세션) | 정답 있는 파일 | 라벨 | 정답 | 정답 아님 |
|---|---|---|---|---|---|
| 1부 라벨 | 3,755 (절 104 × 항목 751 × 5) | 2,449 | 5,850 | 3,150 | 2,700 |
| 2부 라벨 (같은 파일 안) | 그중 679 (18.1%) | 679 | 4,087 | 1,357 | 2,730 (같은 key 함정 1,357, 근접 key 679, 같은 key 참조 함정 694) |
| 합계 | 3,755 | 2,685 | 9,937 | 4,507 | 5,430 |

정답 type: SECRET 2,027 / PASSWORD 1,391 / TOKEN 700 / PRIVATE_KEY 243 / ACCESS_KEY 146.

## 1부: 스펙 커버리지

- 스펙의 `###` 제목이 절(파일 형식), 그 아래 `- `로 시작하는 줄이 항목이다. `- 출처:` 줄은 항목이 아니고, 들여쓴 `- 근거:` 줄은 바로 위 항목의 근거라 항목으로 세지 않는다. 이렇게 세면 절 104개, 항목 751개다. "고정 스키마 없음", "참고:"로 시작하는 항목도 항목이라 그 내용을 보여 주는 예시를 만든다.
- 생성기는 카탈로그를 스펙 파싱 결과와 맞춰 본다: 절 제목과 순서, 절마다 항목 수, 항목마다 카탈로그의 anchor 문자열이 그 스펙 줄에 들어 있는지. 하나라도 어긋나면 만들지 않는다. `--verify`와 테스트가 디스크의 결과로 다시 확인한다(항목마다 예시가 정확히 5개, 예시마다 라벨이 1개 이상, coverage.csv가 스펙 항목과 같은 순서로 일치).
- 예시 5개는 값, 문맥(앱·사용자·호스트 이름), 앞뒤 설정 줄, 따옴표 방식, 파일 경로를 바꾸고, 항목에 따라 하위 형식도 바꾼다(예: Spring Boot는 `application.yml`과 `application.properties`를 번갈아, `X` / `X_file` 항목은 값과 파일 경로를 번갈아, Jenkins `credentials.xml`은 암호문과 평문 레거시 값을 섞음).
- 비밀값 옆의 다른 비밀값도 모두 라벨한다. 예를 들어 `~/.aws/credentials`의 액세스 키 항목 예시에도 시크릿 키가 있으면 정답으로 들어 있다. 그래서 항목별 정답 수는 그 항목 key의 값보다 많을 수 있다.
- YAML, JSON, TOML, XML, INI 형식과 pickle(`msal_http_cache.bin`) 파일은 모두 파서로 읽힌다(테스트).
- 2부 쌍을 넣어도 1부의 보장은 같다: 항목마다 예시 5개, 1부 라벨 수(5,850)와 kind별 수가 쌍을 넣기 전과 같다. 쌍을 품은 파일에서는 1부 값도 새로 뽑힌다(토큰 순번이 시드에 들어가므로).

| 그룹 | 절 | 항목 | 파일 |
|---|---|---|---|
| 컨테이너 / 오케스트레이션 | 9 | 76 | 380 |
| IaC | 11 | 61 | 305 |
| CI/CD | 11 | 70 | 350 |
| 클라우드 CLI 자격증명 | 12 | 79 | 395 |
| 패키지 레지스트리 / 모니터링 | 17 | 163 | 815 |
| 앱 프레임워크 | 13 | 106 | 530 |
| DB / 메시징 / 웹서버 | 15 | 120 | 600 |
| 네트워크 / 키 파일 / OS | 16 | 76 | 380 |
| 합계 | 104 | 751 | 3,755 |

절별 수는 `coverage.md`, 항목별 수는 `coverage.csv`에 있다.

라벨 kind(1부): 정답 3,150, reference 1,034, identifier 738, setting 640, encrypted 110, public_key 82, hash 52, code 24, non_credential 15, descriptor 5.

## 2부: 일반 key (1부 파일에 섞음)

### 설계

- **key 16개**: `key`, `auth`, `value`, `secret`, `credentials`, `data`, `token`, `k`, `val`, `blob`, `payload`, `v`, `entry`, `item`, `content`, `x`.
- **어느 파일에 넣나.** 항목마다 예시 하나(쌍을 받을 수 있는 형식인 예시 가운데, 절·항목 번호로 돌아가는 위치)가 쌍을 품는다. 쌍 수는 1, 2, 3을 차례로 돌린다(파일 227 / 226 / 226개). 쌍을 품은 파일은 3,755개 중 679개(18.1%), 쌍은 1,357개다. 그 예시는 자기 항목의 group에 그대로 속한다.
- **쌍 하나 = 양성 1 + 같은 key 함정 1**, 같은 파일 안 서로 다른 묶음(group)에 둔다. 양성은 용도를 말하는 묶음 이름(`stripe`, `webhook_signing`, `vault`, `smtp_relay` 등 32개) 아래, 함정은 값이 무엇인지 말하는 묶음 이름과 옆 값(`release_tarball` + `file = billing-1.4.2.tar.gz`, `build_info` + `ref = main`, `base_image` + `repository = …`) 아래에 둔다. 같은 64자 hex라도 `[signing]` 아래면 정답, 파일 이름 옆 `[release_tarball]` 아래면 체크섬이다. 묶음 이름의 4분의 1에는 `_‹env›`(prod, staging 등)를 붙이고, 1부 텍스트에 이미 있는 이름은 피한다. 쌍마다 양성과 함정 중 무엇이 먼저 오는지 바꾼다.
- **근접 key 함정**은 파일마다 하나, 첫 양성의 묶음 안에 둔다(`key_id`, `auid`, `token_ttl`, `secret_name`, `auth_type`, `credentials_file`, `data_dir`, `value_type`, `token_url`, `key_alias`, `blob_sha256`, `payload_size`, `item_id`, `content_md5`, `request_id`, `key_version`; 각 42~43개).
- **묶음을 쓰는 방법은 형식이 정한다.** 중첩이 있는 형식은 묶음이 컨테이너다(YAML/JSON/TOML map, INI 절, XML 요소, HCL object, PHP 배열, Ruby·Groovy·Python map, Logstash `mutate { id => … add_field => {…} }`, JAAS 항목). 점 key 형식은 `group.key`(Java properties, rabbitmq.conf, `.npmrc`, kibana/elasticsearch/filebeat/logstash.yml). 환경변수만 있는 자리는 `GROUP_KEY`다(`.env`, `export`, Dockerfile `ENV`/`ARG`, systemd `Environment=`, crontab, nginx `env`, haproxy `setenv`, Apache `SetEnv`, OpenVPN `setenv`). annotation의 `key`는 일반 key, `qualified_key`는 파일에 쓰인 이름이다.
- **자연스러운 자리.** docker-compose는 `x-<group>:` 확장 필드, Kubernetes Secret/ConfigMap 파일은 문서를 더해(양성은 `Secret` `stringData`, 함정은 `ConfigMap` `data`), kubeconfig는 `extensions:`, Pulumi는 `config:` 아래 `group:key`, CloudFormation은 `Mappings`, GitLab CI는 숨은 key `.group:`, Terraform·Packer는 `locals { }`, tfvars·`.terraformrc`는 최상위 object, Vagrantfile은 `Vagrant.configure` 앞 Ruby hash, `knife.rb`는 `knife[:group] = {…}`, Jenkinsfile은 `pipeline {` 앞 Groovy map, `wp-config.php`는 `$table_prefix` 앞 PHP 배열, Django는 `GROUP = {…}`/`dict(…)`, systemd는 `[Service]` 첫 줄, haproxy는 `global`, nginx는 main context 맨 위, OpenVPN은 inline 블록 앞, crontab은 작업 줄 앞, shell은 `set -e` 뒤, Dockerfile은 첫 `FROM` 다음의 `COPY`/`RUN`/`CMD` 앞, JSON은 루트 object(루트가 배열이면 마지막 object) 끝, XML은 루트 닫는 태그 앞이다.
- **값 쓰기도 형식이 정한다.** 따옴표는 그 형식이 받는 것만(YAML `"`, `'`, 없음 / TOML `"`, `'` / JSON·HCL·JAAS `"` / PHP `'` / `.env` `"`, `'`, 없음 / INI·properties·rabbitmq·`.npmrc`는 따옴표 없음). 숫자 함정은 숫자가 있는 형식(YAML, JSON, TOML, HCL, PHP, Ruby, Groovy, Python, Logstash, shell)에서 4번 중 3번 맨 숫자로, `true`/`false`는 YAML·JSON·TOML·HCL·Ruby·Groovy에서 맨 값으로 쓴다. YAML에서 따옴표 없이 쓰면 다른 값으로 읽히는 함정(`****`, `[REDACTED]`)은 따옴표를 쓴다. XML에는 `<`, `&`가 든 함정을 넣지 않는다.
- 체크섬·커밋·UUID 같은 함정은 `auth`, `secret`, `credentials`, `token` 아래에는 두지 않는다. 이 key들의 함정은 이름, 참조, 스위치, enum, 경로, URL, 자리표시자, 가린 값, 숫자다.
- key·양성 값 종류·함정 종류·묶음 이름은 카탈로그 순서의 쌍 번호로 돌린다. 그래서 16개 key가 양성과 같은 key 함정 양쪽에 84~85번씩 나오고, key마다 맞는 함정 종류를 차례로 모두 쓴다(테스트로 확인).
- 정답 type: `auth`, `token` 아래는 TOKEN, 나머지는 SECRET(LABELING.md 유형: key로 정할 수 없으면 SECRET).

### 양성 값 종류 (20종, 각 67~69개)

hex 16/32/40/48/64자, 대문자 hex 32자, base64 패딩 있음(20/32/64바이트), 패딩 없음(24/32바이트), url-safe base64 패딩 있음(32바이트)·없음(16/48바이트), 영숫자 12/20/32/48/64자, 영숫자+`-_` 40자.

### 함정 종류 (22종, 범주 5개)

| 범주 (`trap_category`) | 함정 (`pair_value_kind`, 수) | 예 | kind |
|---|---|---|---|
| `hash_checksum` 373 | sha256 47 / md5 46 / sha1 45 / sha512 46 체크섬(옆에 파일 이름이나 알고리즘), SRI integrity 47 | `key: 9f86…`(64 hex), `sha512-…` | `hash` |
| | git 커밋 48, HTTP ETag 47, 이미지 digest 47(`sha256:…`) | `payload = d972a0…`(40 hex) | `identifier` |
| `numeric_id` 191 | 숫자 id 73, 작은 수 73, 포트 45 | `"key_id": 4821`, `auth: 0`, `v = 8443` | `identifier` / `setting` |
| `identifier` 46 | UUID id | `value: 3c7a0df2-…` | `identifier` |
| `setting_name` 598 | 이름 74, 불리언 74, enum 75, 버전 74, 비밀의 이름 76, 프로필 이름 74, 경로 75, 자격증명 없는 URL 76 | `key = default`, `auth = false`, `secret = my-app-secret`, `data = /var/lib/orders/blob.bin` | `setting` / `reference` |
| `placeholder_redaction` 149 | 자리표시자 75, 가린 값 74 | `YOUR_API_KEY`, `<token>`, `********`, `[REDACTED]` | `template` / `redaction` |

이전 독립 2부의 환경변수 참조 함정(모든 host에 같은 `${API_TOKEN}`)은 없앴다. 같은 글자가 형식마다 뜻이 달라서다. 대신 아래 참조 함정이 host마다 그 형식이 실제로 해석하는 문법만 쓴다.

라벨 kind(2부): 정답 1,357(SECRET 1,187, TOKEN 170), reference 1,089(함정 395 + 참조 함정 694), setting 746, identifier 431, hash 315, template 75, redaction 74.

### 참조 함정 (같은 key, 값이 다른 곳의 비밀을 가리키는 참조)

[infra_config_reference.py](scripts/infra_config_reference.py). 참조 함정 694개: 쌍을 품은 파일 347개, 절·host 44개(host style 27개), 쌍 1,357개 중 694개(51.1%)가 하나씩 받는다. 나머지 663쌍(파일 332개, 절·host 48개)은 그 형식이 일반 key 자리의 참조를 해석하지 않아 받지 않는다(아래 표).

- **쌍마다 하나.** 그 쌍 양성과 같은 key를 다른 묶음에 한 번 더 쓰고 값을 참조로 둔다. 묶음 이름이 참조 대상을 말한다: `from_env`·`env_ref`·`runtime_env`·`env_injected`(환경변수), `secret_store`·`vault_ref`·`external_secret`·`store_ref`(비밀 저장소), `ci_secret`·`pipeline_secret`·`ci_vars`(CI 변수), `sys_prop`·`property_ref`·`resolved_prop`(속성), `template_var`·`var_ref`·`input_var`(템플릿·입력 변수), `secret_file`·`mounted_secret`·`credential_file`(파일). 구조가 있는 형식에서는 절반에 옆 값 `source`(`env`, `vault`, `ssm`, `secretsmanager`, `1password`, `github` 등)를 둔다. 정답 아님, kind `reference`, annotation `role: reference`, `trap_category: reference`, `pair_value_kind` = syntax id, `reference` = {syntax, form, family, name_shape, hint_free, placement, policy(절 번호), host_style}. 기존 양성·함정·근접 key의 수와 종류는 그대로다: 참조 함정 묶음은 모든 묶음 뒤에 두고 따로 시드(`…:ref`)를 써서 기존 쌍의 값·따옴표·순서가 바뀌지 않는다(그 뒤 1부 값만 토큰 순번이 밀려 새로 뽑힌다).
- **문법 출처.** [reference_syntax.json](infra-config/reference_syntax.json)에서 그 절·host의 kind=reference 문법만 쓴다. 암호문(Ansible vault, Pulumi `secure`, eyaml, Jenkins, Travis `secure`, Maven `{…}`)과 Spring `${random.*}`(로드 시 생성)는 참조가 아니라 쓰지 않는다. key 한정 문법(`credsStore`, compose secrets `file`/`environment`, kubeconfig `*-file`, CodeBuild `parameter-store`/`secrets-manager`, Helm `existingSecret`)은 정해진 key 아래에서만 참조라 일반 key에는 쓰지 않는다. `allowed_in`과 `host_note`를 따른다: 쌍 자리가 해석되지 않으면 같은 파일에서 해석되는 자리에 넣고, 그런 자리가 없으면 넣지 않는다.
- **다른 자리에 넣는 형식.** Kubernetes Secret/ConfigMap(`data`/`stringData` 값은 리터럴) → Pod 문서를 더해 container `env`에 `valueFrom.secretKeyRef`로 비밀을 정의하고 다음 항목이 `$(VAR)`로 가리킨다. GitHub Actions(최상위 임의 key는 평가 안 됨) → `jobs:` 아래 job을 더해 `env:`에. CloudFormation(`Mappings`에는 동적 참조 불가) → Lambda 함수 리소스의 `Properties.Environment.Variables`에(`Resources:`가 있으면 그 첫 자리, 없으면 블록 끝에 `Resources:`). GitLab CI(숨은 key는 확장 안 됨) → 실제 job의 `variables:`(stage는 파일의 마지막 stage). Dockerfile → `ENV`만(ARG 기본값 치환은 문서 목록에 없음), 절반은 앞에 `ARG NAME`. Terraform·Packer `locals`의 식은 필요한 `variable`/`data` 블록을 함께 쓴다(Packer `env()`는 locals에서 오류라 쓰지 않음). systemd `Environment=`는 `$` 확장이 없어 `%d/<id>`와 `LoadCredential=<id>:<경로>`. Kafka `${alias:…}`는 같은 파일에 `config.providers` 선언을 넣는다. Hiera는 데이터 파일에만(설정 파일 `hiera.yaml`에서는 함수 보간 불가).
- **따옴표.** YAML은 다시 읽어 같은 값이 되는 따옴표만 쓴다(`{`·`%`로 시작하면 따옴표). `.env`·shell·haproxy·Ruby·Groovy에서는 작은따옴표 금지(리터럴이 됨). haproxy, HCL `"${var.x}"`, Groovy GString `"${env.X}"`은 큰따옴표 필수. 식(`var.x`, `data.…`, `vault(…)`, `ENV['X']`, `os.environ[…]`, `getenv(…)`, `env.X`)은 따옴표 밖. compose의 `$$`, HCL의 `$${`, Kafka의 별칭 없는 `${X}` 같은 리터럴 형태는 쓰지 않는다.
- **이름.** [reference_names.json](scripts/wordlists/reference_names.json)에서 문법의 이름 모양에 맞는 shape(`SLOTS`, 아래 표)로 뽑고, 그 플랫폼 규칙(`NAME_RX`)도 맞춘다. 5개 중 2개는 hint-free 이름(이름의 단어에 비밀 힌트가 없는 것)이다: 694개 중 281개(40.5%). 파일에 이미 있는 단어와 같은 이름은 피한다. 형식(`${VAR}`, `${VAR:-dev}`, `$VAR`, `${VAR-dev}` 등)은 절마다 차례로 돌린다. 기본값은 `dev`, `local`, `none`, `unset`, `fallback`(또는 빈 값).
- **검사.** `infra_config_grammar.check`가 파일을 그 형식으로 읽은 뒤 참조 함정마다 `infra_config_reference.validate`를 돌린다(빌드·`--verify`·테스트). (a) 그 key 아래 값이 span과 정확히 같다(식은 소스 텍스트로 되읽음: HCL·Ruby·Groovy·PHP 블록 문법과 Python ast). (b) 그 절이 허용한 문법의 regex에 맞고(앞뒤 따옴표를 포함해 판정), 허용한 따옴표와 자리(placement)에 있다. (c) 그 host의 pitfalls가 말하는 다른 도구 문법(`FOREIGN`: `${{ }}`, `%VAR%`, `$$`, `$(`, `{{ }}`, 중괄호 없는 `$VAR` 등)과 그 문법의 `not_forms`가 없다. (d) label_rules가 그 자리에서 `reference`라고 본다. 하나라도 어긋나면 빌드가 멈춘다. 결과: 694개 모두 첫 시도에 통과. 음성 테스트(`test_infra_config_reference.py`): compose의 `${{ secrets.X }}`·`$$X`, YAML의 `%VAR%`, GitHub Actions 최상위 map, Dockerfile `ARG`, ConfigMap `data`, CFN `Mappings`, `hiera.yaml`, `.env` 작은따옴표, HCL `"var.x"`, 따옴표 없는 haproxy, systemd `${X}`, rabbitmq `${X}`(그 절이 허용하지 않는 문법), 만든 파일의 참조 함정을 다른 자리로 옮긴 것이 모두 거부된다.
- **label_rules.** `EXCLUDED_VALUE`에 "값 전체가 설정 파일의 참조 문법" 규칙(kind `reference`)을 `template`·`redaction` 앞에 더했다(`{{ x }}`, `{{resolve:…}}`, `${{ … }}`가 `template`로 가지 않게). 기존 정답(모든 `data_answer/gold_*.jsonl`, 29,144개) 중 이 규칙에 걸리는 값은 없다.
- **변환·ML·궤적.** 변환기 labels에 `role: reference`와 `reference`가 그대로 간다. ML labels에서는 정답 아님 kind `reference`다. 궤적 작업에서는 자리표시자가 되지 않고 `source_negatives`(role `reference`)로 파일에 그대로 남는다(테스트가 템플릿과 원본을 비교).

절·host별 문법과 수(예의 이름은 설명용, 실제 이름은 reference_names.json에서 뽑음):

| 절 | host | 자리 | syntax id: 예 (수) | 합 |
|---|---|---|---|---|
| 1 `.env` | dotenv | 쌍 자리 | `compose_envfile_interpolation`: `${API_TOKEN}` 2, `${API_TOKEN:-dev}` 2, `$API_TOKEN` 2, `${API_TOKEN-dev}` 2; `onepassword_secret_reference`: `op://prod/stripe/api_key` 1; `python_dotenv_expansion`: `${API_TOKEN}` 2, `${API_TOKEN:-dev}` 1 | 12 |
| 2 `docker-compose.yml` | yaml_compose | 쌍 자리 | `compose_interpolation`: `${API_TOKEN}` 4, `${API_TOKEN:-dev}` 4, `$API_TOKEN` 4, `${API_TOKEN-dev}` 4, `${API_TOKEN:?API_TOKEN is required}` 3 | 19 |
| 3 `Dockerfile` | dockerfile | ENV 줄만 | `dockerfile_env_replacement`: `${API_TOKEN}` 3, `$API_TOKEN` 3, `${API_TOKEN:-dev}` 3, `${API_TOKEN-dev}` 3 | 12 |
| 5 Kubernetes Secret 매니페스트 | yaml_k8s | Pod env | `k8s_dependent_env_var`: `$(API_TOKEN)` 24 | 24 |
| 6 Kubernetes ConfigMap | yaml_k8s | Pod env | `k8s_dependent_env_var`: `$(API_TOKEN)` 5 | 5 |
| 10 `*.tf` | hcl_locals | locals (+variable/data) | `tf_expression_reference`: `var.api_token` 8, `data.aws_secretsmanager_secret_version.api_token.secret_string` 8, `data.aws_ssm_parameter.api_token.value` 8; `tf_string_interpolation`: `${var.api_token}` 8 | 32 |
| 15 CloudFormation 템플릿 | yaml_cfn | Lambda 환경변수 | `cfn_dynamic_reference_secretsmanager`: `{{resolve:secretsmanager:prod/app/api}}` 2, `{{resolve:secretsmanager:prod/app/api:SecretString:password}}` 2, `{{resolve:secretsmanager:arn:aws:secretsmanager:…:secret:prod/app-AbC123:SecretString:password}}` 1; `cfn_dynamic_reference_ssm`: `{{resolve:ssm:/prod/app/api-token}}` 2, `{{resolve:ssm:/prod/app/api-token:2}}` 2 | 9 |
| 16 Ansible inventory/hosts, `group_vars/`, `host_vars/` | ini_ansible | 쌍 자리 | `ansible_jinja_var`: `{{db_password}}` 2; `ansible_lookup`: `{{lookup('env','API_TOKEN')}}` 1 | 3 |
| 16 Ansible inventory/hosts, `group_vars/`, `host_vars/` | yaml | 쌍 자리 | `ansible_jinja_var`: `{{ db_password }}` 1, `{{ vault_db_password }}` 1; `ansible_lookup`: `{{ lookup('env', 'API_TOKEN') }}` 1, `{{ lookup('ansible.builtin.env', 'API_TOKEN') }}` 1 | 4 |
| 17 `*.pkr.hcl` | hcl_locals | locals (+variable/data) | `packer_expression_reference`: `var.api_token` 4; `packer_secret_functions`: `vault("secret/data/app", "db_password")` 4, `aws_secretsmanager("prod/app/api", null)` 4 | 12 |
| 18 `Vagrantfile` | ruby_vagrant | 쌍 자리 | `ruby_env`: `ENV['API_TOKEN']` 2, `ENV["API_TOKEN"]` 2, `ENV.fetch('API_TOKEN')` 2, `ENV.fetch('API_TOKEN', 'dev')` 2 | 8 |
| 19 `knife.rb` | ruby_knife | 쌍 자리 | `ruby_env_knife`: `ENV['API_TOKEN']` 4, `ENV["API_TOKEN"]` 4, `ENV.fetch('API_TOKEN')` 4 | 12 |
| 20 Puppet Hiera yaml | yaml | 쌍 자리 | `hiera_interpolation`: `%{lookup('profile::app::db_password')}` 1, `%{alias('profile::app::db_password')}` 1 | 2 |
| 21 `.github/workflows/*.yml` | yaml | job env | `gha_expression_context`: `${{ secrets.DEPLOY_TOKEN }}` 6, `${{secrets.DEPLOY_TOKEN}}` 5, `${{ secrets['DEPLOY_TOKEN'] }}` 5 | 16 |
| 22 `.gitlab-ci.yml` | yaml_gitlab | job variables | `gitlab_variable_expansion`: `$DEPLOY_TOKEN` 10, `${DEPLOY_TOKEN}` 10 | 20 |
| 23 `Jenkinsfile` | groovy | 쌍 자리 | `groovy_env_interpolation`: `env.API_TOKEN` 3, `params.API_TOKEN` 3, `${env.API_TOKEN}` 3 | 9 |
| 27 `bitbucket-pipelines.yml` | yaml | 쌍 자리 | `bitbucket_yaml_template`: `${{API_TOKEN}}` 12 | 12 |
| 28 `azure-pipelines.yml` | yaml | 쌍 자리 | `azure_template_expression`: `${{ variables.apiToken }}` 4, `${{ variables['apiToken'] }}` 4, `${{ parameters.apiToken }}` 4 | 12 |
| 44 `~/.npmrc` | npmrc | 쌍 자리 | `npmrc_env_replace`: `${API_TOKEN}` 7, `${API_TOKEN?}` 6 | 13 |
| 45 `.yarnrc.yml` | yaml | 쌍 자리 | `yarnrc_env_expansion`: `${NPM_TOKEN}` 5, `${NPM_TOKEN:-dev}` 4, `${NPM_TOKEN-dev}` 4, `${NPM_TOKEN:-}` 4 | 17 |
| 48 `~/.m2/settings.xml` | xml | 쌍 자리 | `maven_settings_interpolation`: `${env.API_TOKEN}` 6, `${app.api-key}` 6 | 12 |
| 55 `grafana.ini` | ini | 쌍 자리 | `grafana_variable_expansion`: `$__env{API_TOKEN}` 12, `${API_TOKEN}` 12, `$__file{/run/secrets/api_token}` 12 | 36 |
| 56 `datadog.yaml` | yaml | 쌍 자리 | `datadog_enc_secret`: `ENC[prod/app/api]` 4, `ENC[/prod/app/api-token]` 4, `ENC[file@/run/secrets/api_token]` 4 | 12 |
| 57 `newrelic.yml` | yaml | 쌍 자리 | `newrelic_ruby_erb`: `<%= ENV['API_TOKEN'] %>` 3, `<%= ENV.fetch('API_TOKEN') %>` 2 | 5 |
| 58 `filebeat.yml` | yaml_dotted | 쌍 자리 | `beats_env_keystore`: `${API_TOKEN}` 10, `${API_TOKEN:dev}` 9 | 19 |
| 59 `logstash.conf` | logstash | 쌍 자리 | `logstash_env_keystore`: `${API_TOKEN}` 16, `${API_TOKEN:dev}` 16 | 32 |
| 60 `logstash.yml` | yaml_dotted | 쌍 자리 | `logstash_yml_env_keystore`: `${API_TOKEN}` 5, `${API_TOKEN:dev}` 5 | 10 |
| 61 `application.yml` | properties | 쌍 자리 | `spring_property_placeholder`: `${API_TOKEN:}` 10, `${API_TOKEN}` 10, `${API_TOKEN:dev}` 9, `${app.api-key}` 8 | 37 |
| 61 `application.yml` | yaml | 쌍 자리 | `spring_property_placeholder`: `${app.api-key}` 14, `${API_TOKEN}` 13, `${API_TOKEN:dev}` 13, `${API_TOKEN:}` 12 | 52 |
| 62 `config/database.yml` | yaml | 쌍 자리 | `rails_erb`: `<%= ENV['API_TOKEN'] %>` 2, `<%= ENV.fetch('API_TOKEN') %>` 2, `<%= ENV["API_TOKEN"] %>` 1, `<%= Rails.application.credentials.dig(:db_password, :db_password) %>` 1 | 6 |
| 65 `settings.py` | python | 쌍 자리 | `python_env_lookup`: `os.environ['API_TOKEN']` 5, `os.environ["API_TOKEN"]` 5, `os.environ.get('API_TOKEN')` 4, `os.getenv('API_TOKEN', 'dev')` 4 | 18 |
| 66 `wp-config.php` | php | 쌍 자리 | `php_getenv`: `getenv('API_TOKEN')` 5, `$_ENV['API_TOKEN']` 4, `$_SERVER['API_TOKEN']` 4 | 13 |
| 68 `serverless.yml` | yaml | 쌍 자리 | `serverless_variable`: `${env:API_TOKEN}` 6, `${env:API_TOKEN, 'dev'}` 6, `${ssm:/prod/app/api-token}` 6, `${ssm:/aws/reference/secretsmanager/prod/app}` 5 | 23 |
| 78 `elasticsearch.yml` | yaml_dotted | 쌍 자리 | `es_env_substitution`: `${API_TOKEN}` 13, `${API_TOKEN:dev}` 12 | 25 |
| 79 `kibana.yml` | yaml_dotted | 쌍 자리 | `kibana_env_substitution`: `${API_TOKEN}` 15, `${API_TOKEN:dev}` 15 | 30 |
| 80 `rabbitmq.conf` | sysctl | 쌍 자리 | `rabbitmq_env_interpolation`: `$(API_TOKEN)` 17 | 17 |
| 81 Kafka `server.properties` | properties | 쌍 자리 + config.providers | `kafka_config_provider`: `${env:API_TOKEN}` 7, `${file:/etc/kafka/secrets/api_token.properties:app.api-key}` 6, `${dir:/etc/kafka/secrets:api-token}` 6 | 19 |
| 82 JAAS `.conf` | jaas | 쌍 자리 | `jaas_system_property_expansion`: `${app.api-key}` 12 | 12 |
| 85 `haproxy.cfg` | haproxy | 쌍 자리 | `haproxy_env_var`: `${API_TOKEN}` 4, `$API_TOKEN` 4, `${API_TOKEN-dev}` 4 | 12 |
| 88 `httpd.conf` | apache | 쌍 자리 | `httpd_define_env_var`: `${API_TOKEN}` 19 | 19 |
| 95 `*.p12`, `*.pfx` | shell | 쌍 자리 | `posix_shell_expansion`: `${API_TOKEN}` 1, `${API_TOKEN:-dev}` 1, `$API_TOKEN` 1 | 3 |
| 96 `*.jks` | shell | 쌍 자리 | `posix_shell_expansion`: `${API_TOKEN}` 2, `${API_TOKEN:-dev}` 1, `$API_TOKEN` 1, `${API_TOKEN-dev}` 1, `$(cat /run/secrets/api_token)` 1 | 6 |
| 97 systemd 유닛 파일 | systemd | Environment= + LoadCredential= | `systemd_specifier`: `%d/api_token` 13 | 13 |
| 99 `supervisord.conf` | ini_tight | 쌍 자리 | `supervisor_env_expansion`: `%(ENV_API_TOKEN)s` 10 | 10 |

문법 계열(`family`): 환경변수 472, 비밀 저장소 60(1Password, SSM, Secrets Manager, Vault, Datadog secret backend, Rails credentials, Hiera), CI 변수 60, 속성 40, 파일 38, 템플릿·입력 변수 24. 자리: 쌍 자리 532, `locals` 44, Pod env 29, GitLab job 20, Kafka 19, GitHub Actions job 16, systemd 13, Dockerfile ENV 12, CFN 리소스 9. key마다 41~45개.

이름 slot → shape(`SLOTS`; 수는 각 참조의 첫 이름):

| slot | shape | 이름 규칙 | 쓰는 문법 | 수 |
|---|---|---|---|---|
| `n` | env_upper_snake, doppler_secret_name, circleci_env_var | `[A-Z_][A-Z0-9_]{2,}` | 대부분의 환경변수 참조 | 173 / 138 / 147 (다른 slot 몫 포함) |
| `x` | env_upper_snake, env_mixed_case, env_dunder_nested | `[A-Za-z_][A-Za-z0-9_]{2,}` | `.env`, compose, shell | 16 (mixed) / 15 (dunder) |
| `y` | env_upper_snake, env_mixed_case | 영문자로 시작 | `.yarnrc.yml` | |
| `g` | github_actions_secret | `GITHUB_` 접두사 불가 | `${{ secrets.X }}` | 16 |
| `l` | gitlab_ci_variable | | GitLab `$X` | 20 |
| `a` | camel_case, env_upper_snake | | Azure `${{ variables.x }}` | 7 (camel) |
| `t` | terraform_identifier | `[a-z_][a-z0-9_]{2,}` | `var.x`, `data.t.x.attr`, Packer `var.x` | 36 |
| `w` | lower_snake | | Ansible 변수, Packer vault field, Rails credentials key | 7 |
| `p` | dotted | 점이 하나 이상 | Spring·Maven·JAAS 속성, Kafka file key | 40 |
| `o` | onepassword_ref | `op://vault/item/[section/]field` | 1Password | 1 |
| `s` / `r` | aws_ssm_parameter_name / aws_ssm_secretsmanager_ref | `/`로 시작 | CFN, Serverless, Datadog | 14 / 5 |
| `m` / `M` | aws_secretsmanager_name / aws_secretsmanager_arn | | CFN, Packer, Datadog | 12 / 1 |
| `v` | vault_kv_path | | Packer `vault()` | 4 |
| `c`, `k` | k8s_secret_name, k8s_secret_data_key | DNS 이름 / `[-._A-Za-z0-9]+` | Pod `secretKeyRef`(라벨 없음), Kafka dir key | 6 (key) |
| `i` | docker_secret_name | | systemd credential id, Kafka 파일 이름 | 19 |
| `f` / `F` | docker_secret_path / secret_file_path | 절대 경로 | grafana `$__file{}`, shell `$(cat …)`, Datadog `file@`, Ansible `lookup('file')` | 17 / 0 |
| `h` | lower_snake | `profile::<app>::<이름>`으로 씀 | Hiera | |

참조 함정을 받지 않는 절·host(쌍 수):

| 이유 | 절·host (쌍) |
|---|---|
| 그 파일 형식에 참조 문법이 없다 | `~/.aws/credentials`(7), GCP 서비스 계정 키(15), `~/.azure/` JSON(7), `terraform.tfstate`(12), `credentials.tfrc.json`(2), `~/.pypirc`(6), `pip.conf`(9), Composer `auth.json`(17), `~/.gem/credentials`(6), `google-services.json`(11), `acme.json`(12), grafana `ldap.toml`(1, reference_syntax.json에 없음) |
| 값이 리터럴이다(읽는 프로그램이 치환하지 않음) | Pulumi `config:`(9), Jenkins `credentials.xml`(13), `gradle.properties`(24), `appsettings.json`(18, `@Microsoft.KeyVault()`는 App Service 설정 기능), GAE `app.yaml`(6), nginx `env`(14, nginx 변수는 환경변수가 아님), OpenVPN `setenv`(26), crontab 환경 줄(2), tfvars(3, 식 불가), traefik 정적 설정(33, `{{ env }}`는 동적 파일만), Helm `values.yaml`(18, `{{ }}`는 chart가 tpl로 넘기는 key만, `ref+`는 vals/helmfile 전처리만: host_note가 리터럴로 봄) |
| 참조가 정해진 key에서만 된다(key 한정) | `~/.docker/config.json`(18), kubeconfig(30), `.terraformrc`(4), `buildspec.yml`(9), `~/.aws/config`(11), ADC JSON `credential_source`(33), `~/.oci/config`(15), `~/.s3cfg`(9), `rclone.conf`(11), `prometheus.yml`(39, `external_labels`·`*_file`), `alertmanager.yml`(51, `*_file`), `netlify.toml`(13, `signed`), `NuGet.config`(16, 정해진 절의 `<add>`만) |
| 참조가 일반 key의 값이 될 수 없는 구조·자리 | `kustomization.yaml`(13), CircleCI(12, config 값은 보간 안 됨, `<< pipeline.parameters >>`는 선언이 필요하고 비밀용이 아님), `.travis.yml`(14, `env:` 안 `KEY=VALUE` 문자열·스크립트만), `cloudbuild.yaml`(12, steps·images 문자열만), `.drone.yml`(12, `from_secret`은 매핑), `vercel.json`(6, 최상위 key를 스키마가 막음), `firebase.json`(6, 훅 명령만), `my.cnf`(6, `!include`는 줄 지시어), `mongod.conf`(18, `__exec`/`__rest`는 매핑이고 `--configExpand` 필요) |
| 같은 파일 안 다른 옵션을 가리킬 뿐(외부 비밀 아님) | `~/.boto`(22), `~/.azure/config`(2) — configparser `%(x)s` |
| 설정 파일이라 함수 보간 불가 | Hiera `hiera.yaml`(10) — 같은 절의 데이터 파일(`data/nodes/*.yaml`)에는 넣음 |

reference_syntax.json, reference_names.json 다시 만들기(저장소 루트에서, 결과는 바이트 단위로 같다):

```bash
python3 metric-detection/scripts/reference_syntax/build_reference_syntax.py   # infra-config/reference_syntax.json, .md
python3 metric-detection/scripts/reference_names/build_reference_names.py     # scripts/wordlists/reference_names.json
python3 metric-detection/scripts/reference_names/check_reference_names.py     # 플랫폼 이름 규칙으로 따로 다시 검사
```

`reference_syntax/`: `data/g1.py`~`g8.py`(절마다 조사한 문법: forms, regex, allowed_in, resolved_when, name_shape, quoting, pitfalls, sources, not_forms, host_note), `hosts.py`(host style마다 설명과 추가 문법), `common.py`(`S`/`X` 생성자), `build_reference_syntax.py`(스펙 [infra-config-secret-keys.md](../infra-config-secret-keys.md)의 절 순서·그룹과 생성기의 host style을 붙이고, form마다 regex fullmatch·not_form 불일치를 검사한 뒤 JSON과 md를 쓴다). `reference_names/`: `refnames_parts.py`(서비스·용도·환경·앱·팀 등 조각), `build_reference_names.py`(shape별 시드 생성기와 규칙 검사), `check_reference_names.py`(독립 재검사). `reference_names.md`는 스크립트가 쓰지 않는 설명 문서다.



### 구분자 × host 형식

host 형식 24종, 절 86개, host style 36개(`host_style`). 구분자 계열별 라벨 수(양성+함정+근접 key): `:` 2,121, `=` 819, 공백 209, `=>` 141, `<key>…</key>` 68, XML 속성 `=` 35.

| host 형식 (절) | 쓰는 문법 (라벨 수) | 검사 |
|---|---|---|
| YAML (35절: compose, k8s, kubeconfig, Helm, CI 8종, Pulumi, CloudFormation, monitoring, Spring, Rails, …) | 블록 `key: v` 870, flow `{key: v}` 261, 점 key `a.b: v` 211, k8s `stringData`/`data` 72, kubeconfig `extensions` 75, Pulumi `ns:key` 23, CFN `Mappings` 22 | PyYAML 전체 파싱(블록 안 중복 key 거부) |
| JSON (12절) | `"key": v` 392 | json 전체 파싱(중복 key 거부) |
| INI (12절: `.aws`, `.oci`, `.s3cfg`, `.boto`, rclone, `.pypirc`, pip.conf, grafana.ini, `.my.cnf`, supervisord, Ansible, `~/.azure/config`) | `[group] key = v`/`key=v` 318, `key: v` 50 (configparser 계열 `.boto`·`.pypirc`·pip.conf만), Ansible은 `[group:vars]` | configparser 전체 파싱, 넣은 절이 새 절인지 확인 |
| Java properties (gradle, Spring, Kafka) | `a.b=v` 73, `a.b: v`/`a.b:v` 77, `a.b v` 50 | java.util.Properties.load 규칙 전체 파싱(Java로 교차 확인) |
| HCL (`*.tf`, Packer, tfvars, `.terraformrc`) | `locals { g = { key = "v" } }` 110, 최상위 object 17 | 문자열·heredoc·주석을 아는 괄호 검사(블록이 최상위인지) + 넣은 블록 문법 파싱 |
| XML (Jenkins, Maven, NuGet) | `<key>v</key>` 68, `key="v"` 35 | ElementTree 전체 파싱 |
| Logstash | `"key" => v` 80 | 괄호 검사 + 블록 문법 파싱 |
| OpenVPN / Apache / haproxy | `setenv NAME v` 65 / `SetEnv NAME v` 48 / `setenv NAME v`(global) 30 | 줄 문법 전체 파싱(inline 블록, 컨테이너, 절) |
| Ruby (Vagrantfile, knife.rb) | `key: v` 22, `'key' => v` 28 | 괄호·do/end 검사 + 블록 문법 파싱 |
| Python (Django) | `{"key": v}` 24, `dict(key=v)` 21 | ast 전체 파싱 + literal_eval |
| rabbitmq.conf | `a.b = v` 42 | 줄 문법 전체 |
| TOML (netlify, ldap.toml) | 인라인 테이블 28, `[table] key = v` 8 | tomllib 전체 파싱 |
| nginx | `env NAME=v;` 35 | nginx 토크나이저와 지시어 트리 |
| systemd | `Environment="NAME=v" NAME=v` 33 | 유닛 파일 전체 + Environment 단어 분리 |
| `.npmrc` | `a.b=v` 33 | 줄 문법 전체 |
| PHP (wp-config) | `'key' => v` 33 | 괄호 검사 + 블록 문법 파싱 |
| `.env` | `KEY=VALUE` 30 | python-dotenv 파서(오류 줄 거부) |
| Dockerfile | `ENV K v` 16, `ENV K=v` 7, `ARG K=v` 7 | 명령 문법 전체 |
| JAAS | `key="v"` 30 | ConfigFile 문법 전체 |
| Groovy (Jenkinsfile) | `[key: v]` 22 | 괄호 검사 + 블록 문법 파싱 |
| shell (`*.p12`/`*.jks` 명령 스크립트) | `export NAME="v"` 22 | `bash -n` + export 문법 |
| crontab | `NAME=v` 5 | 모든 줄이 환경변수·작업·주석 |

**문법 검사.** 빌드는 쌍을 품은 파일을 렌더할 때마다 그 형식으로 읽고, 쌍의 값마다 `locator`가 가리키는 자리에서 파서가 읽은 값이 span과 같은지 본다(숫자·불리언은 그 리터럴). 하나라도 어긋나면 그 파일을 다시 뽑고, 40번 안에 안 되면 빌드가 멈춘다. `--verify`와 테스트가 디스크의 파일로 같은 검사를 다시 하고, 테스트는 각 host style마다 값 앞에 따옴표 하나를 넣은 파일과 `.env`의 `KEY: 1234`가 거부되는지도 본다. v1 결과: 679개 파일 모두 첫 시도에 통과, 위반 0(참조 함정 694개 검사 포함).

### 쌍을 넣지 않는 절 (18개)

| 절 | 이유 |
|---|---|
| `~/.netrc`, `~/.git-credentials`, `~/.vault-token`, `config/master.key`, `credentials.yml.enc`, `.pgpass`, `.htpasswd`, `ipsec.secrets`, `id_rsa`/`id_ed25519`, `*.pem`/`*.key`, `sasl_passwd`, `/etc/fstab` | 형식에 자유 key 자리가 없다(토큰 목록, URL 한 줄, 값 하나, 필드 고정 줄, PEM armor, 조회 표) |
| `redis.conf`, `wpa_supplicant.conf`, `.msmtprc`, `.fetchmailrc` | 지시어·필드가 고정이고 읽는 프로그램이 모르는 이름을 오류로 거부한다. 묶음을 나타낼 방법도 없다 |
| `wg0.conf` | wg-quick / `wg setconf`가 모르는 절·key를 거부한다 |
| Samba/CIFS credentials | `username`/`password`/`domain` 줄만 읽고 묶음이 없다 |

`*.p12`/`*.jks` 절은 명령 스크립트(shell) 예시에만 넣고 `openssl`·`keytool` 출력 예시에는 넣지 않는다. `~/.azure/`의 pickle 예시에도 넣지 않는다.

### 이전 독립 2부 형식 중 host가 없는 것

1부 104종 가운데 문법이 맞는 host가 없어 쌍으로 남기지 못한 형식·구분자다(억지로 다른 형식에 넣지 않았다): Makefile(`:=`, `?=`), CSV·TSV·`|` 표(`,`, 탭, `|`), JavaScript/TypeScript(`:`, `===`), Go(`:=`, map `:`), Lua 테이블, SQL(`SET @k`, `UPDATE … SET`), URL query string, HTTP 헤더, logfmt, Scala `->`, Kotlin `to`, Perl hash, Elixir, PowerShell, R `<-`, EDN, Erlang terms, CLI 인자(`--k v`), Windows `.reg`, BIND/unbound식 `key "v";` 블록. Python의 `==` 비교도 설정 파일 문법이 아니라 뺐다. 함께 쓰던 `.env`의 `KEY: value`는 `.env` 문법이 아니라 없앴다.

## LABELING.md를 이 데이터에 적용한 점

| 결정 | 내용 |
|---|---|
| 체크섬은 `hash` | LABELING.md의 `hash`(비밀번호 해시와 같은 단방향 해시)를 파일·패키지 체크섬(sha256/md5/sha1/sha512 hex, SRI `sha512-…`, rclone `sse_customer_key_md5`, redis ACL `#<sha256>`, htpasswd·haproxy·traefik 해시, NTLM 해시)에도 쓴다. 새 kind를 만들지 않았다 |
| 커밋·ETag·이미지 digest는 `identifier` | LABELING.md가 커밋 해시를 `identifier`로 둔다. ETag, `sha256:` digest도 내용을 가리키는 id로 보고 같게 둔다(value_gen의 `neg_identifier`와 같음) |
| 이 데이터가 더한 kind | LABELING.md 표에 없는 정답 아님 kind 셋을 쓴다. `setting`(불리언, enum, 수, 리전, 자격증명 없는 URL, 이름. value_gen의 `setting`과 같은 이름), `public_key`(인증서, 공개키, CA 번들. value_gen과 같은 이름), `encrypted`(새로 만듦: Ansible vault, eyaml `ENC[PKCS7,…]`, Jenkins `{AQAAABAA…}`, Maven `{…}`, NuGet/DPAPI, Pulumi `secure`·`encryptionsalt`, Travis `secure`, drone 암호문, Cloud Build KMS 암호문, RabbitMQ `encrypted:`, systemd `SetCredentialEncrypted=`, Rails `credentials.yml.enc`). 암호문은 커밋해도 되도록 만든 값이고 텍스트에 복호화 키가 없으므로 정답이 아니다 |
| PEM으로 싼 암호화 개인키는 정답 | `-----BEGIN ENCRYPTED PRIVATE KEY-----`, `Proc-Type: 4,ENCRYPTED`, bcrypt kdf OpenSSH 키는 LABELING.md 형식 규칙(`expected_type`)대로 PRIVATE_KEY 정답이다. 위의 `encrypted`와 다르게 둔 이유다 |
| 경로·참조·이름은 `reference` | 파일 경로, `${VAR}`, `${{ secrets.X }}`, `$(Var)`, `credentials('id')`, `from_secret`, Kubernetes Secret 이름, Vault/SSM/Secrets Manager 경로·ARN 참조, 환경변수 이름 |
| 사용자명, 계정·리소스 id, OCID, 이메일, 지문, DN, principal은 `identifier` | LABELING.md `identifier` |
| PIN, MFA 코드는 `non_credential` | LABELING.md가 PIN을 `non_credential`로 둔다. Packer `mfa_code`(1회용 6자리)도 같게 둔다 |
| Firebase `AIza…` 키는 정답(SECRET) | 스펙은 "비밀 아님"이라고 하지만 LABELING.md 형식 규칙(`AIza`는 형식만으로 자격증명)을 따른다 |
| rclone `obscure` 값은 정답(PASSWORD) | 스펙대로 보안 암호화가 아니고 rclone이 되돌릴 수 있다 |
| `user:password`, `id:api_key`, `elastic:<pw>` | 비밀번호·키 부분만 span (LABELING.md 경계). ES API key의 id 부분은 `identifier` |
| 접두어 | `0x`/`0s`(ipsec PSK), `base64:`(Spring), `{noop}`(Spring)은 span에서 뺀다. `{bcrypt}$2a$…`는 통째로 `hash` |
| Netlify `template.environment` | 값이 배포 화면의 설명문이라 `descriptor` |

## 스펙을 그대로 옮기지 못한 항목

- **바이너리 형식**(`*.p12`/`*.pfx`, `*.jks`): 세션이 텍스트라 파일 자체 대신 `openssl pkcs12 -info` / `keytool -list -v` 출력과, 비밀번호를 넣는 `openssl`·`keytool` 명령 스크립트로 나타냈다. `keyBag`·`pkcs8ShroudedKeyBag`는 PEM 출력(정답), `secretBag`는 `Bag Value` hex(정답), `certBag`·`trustedCertEntry`는 정답 아님.
- **`msal_http_cache.bin`**: pickle 프로토콜 0(ASCII) 파일로 만들었다. 실제 MSAL은 이진 프로토콜을 쓴다.
- **elasticsearch `*.secure_*`**: keystore 전용 설정이라 원래 yml에 쓰지 않는다. 예시는 실수로 yml에 쓴 경우로 만들었고, 텍스트만 보면 자격증명이라 정답이다.
- **`gdch_service_account`**: 스펙이 필드를 조사하지 않았다. google-auth의 GDCH 키 형식(`format_version`, `project`, `private_key_id`, `private_key`, `name`, `ca_cert_path`, `token_uri`)으로 만들었다.
- **절 하나에 파일이 여럿인 경우**(`~/.azure/`, Hiera 데이터 파일, `ldap.toml`, `.firebaserc`, keytool 명령): 항목마다 그 파일 이름과 형식을 따로 쓴다.
- traefik `http.middlewares`, `providers.docker.username/password` 등은 스펙에 적힌 대로 정적 설정 파일에 두었다.

## 분할

`source_splits/infra-config-v1/`. 단위는 `meta.group_id`, 곧 스펙 항목 하나(예시 5개)다. 2부 쌍은 자기를 품은 예시의 group을 따른다. 그래서 같은 항목의 예시가 train과 test에 나뉘지 않는다. 시드 순서로 묶음을 test에 넣되, 정답 있는 파일과 전체 파일 양쪽 모두 20%를 넘지 않게 한다(정답 없는 항목도 test에 들어간다). 2부만의 묶음은 이제 없다.

| | 묶음 | 파일 (정답 있음) |
|---|---|---|
| train | 601 | 3,005 (2,148) |
| test | 150 | 750 (537) |

같은 절의 다른 항목은 train과 test에 나뉠 수 있다(머리말·파일 형식이 같다). 절 단위로 막아야 하면 `groups.jsonl`의 `section`으로 다시 묶으면 된다. 2부 값은 파일마다 새로 뽑고 묶음 이름·옆 값도 파일 문맥에 따라 달라서, 같은 쌍 텍스트가 train과 test에 그대로 되풀이되지 않는다(ML 내보내기의 근접 중복 검사 결과는 아래).

## 정적 ML 학습 데이터 (train/test, val 없음)

`convert_infra_config.py --ml`이 [ml_train_export.py](scripts/ml_train_export.py)의 입력을 쓴다. 분할은 위 `source_splits/infra-config-v1`을 그대로 쓰고(다시 나누지 않음, group_id가 `groups.jsonl`과 정확히 같은지 먼저 확인), 세션마다 `meta.split`(train/test), `meta.allowed_use`(`dataset_policy.allowed_use`), `meta.service_kinds`를 넣는다. labels에는 정답이 아닌 값만 둔다. 출력은 git에 올리지 않는 `ml_build/` 아래에 둔다(data_test/에 두면 train 세션이 평가에 들어간다).

- ML 계획 5.1절의 분포 이동 test 서비스(Twilio, Datadog, Hugging Face, Azure 저장소 키)는 학습 쪽에 있으면 안 된다. 이 데이터에 템플릿이 없으므로 정답 값이 그 서비스인지(줄·절·값 종류로 판정)를 `meta.service_kinds`에 value_gen kind 이름으로 적고, ml_train_export가 이것으로 검사한다. 그런 train group 9개(`TWILIO_AUTH_TOKEN` 4, `datadog.yaml` 4, `~/.azure/` 저장소 키 1, 45세션)는 ML 입력에서 뺐다. test 쪽은 그대로 둔다.
- val 분할이 없으므로 handoff의 `*_val.jsonl`은 빈 파일이다(ml_train_export의 기존 동작).

```bash
python3 metric-detection/scripts/convert_infra_config.py --ml     # ml_build/data_test/sessions_ml_infra-config.jsonl 등
python3 metric-detection/scripts/ml_train_export.py metric-detection/ml_build/data_test/sessions_ml_infra-config.jsonl \
    --handoff metric-detection/ml_build/handoff-infra-config-v1 --eval-out metric-detection/ml_build/eval-infra-config-v1
```

결과(2026-11-26, 참조 함정을 넣은 판): 근접 중복으로 test group 2개(`ic-p1-s024-i01`, `ic-p1-s038-i05`, 10세션)가 train으로 옮겨졌다(같은 절의 다른 항목과 유사도 0.88~1.0). 섞어 넣은 2부 쌍과 참조 함정 때문에 새로 생긴 근접 중복은 없다(쌍이 없던 이전 판과 같은 두 group). 세션·정답 수는 참조 함정 전과 같고 정답 아님만 늘었다. 정답 값이 양쪽에 함께 나오는 경우는 없다. 2부 양성의 묶음 이름에는 분포 이동 서비스 이름(twilio, datadog 등)을 쓰지 않아 빠지는 group이 늘지 않는다.

| | 세션 | 정답 | 정답 아님(labels) |
|---|---|---|---|
| train (handoff `sessions_train.jsonl`) | 2,970 | 3,495 | 4,370 (reference 1,712) |
| test (`eval-infra-config-v1/data_test/sessions_mleval_infra-config_test.jsonl`) | 740 | 926 | 1,017 (reference 397) |

ML 학습 전체 말뭉치(LLM·손 템플릿, privesc)와 함께 내보낼 때는 그 입력들과 이 파일을 한 번에 ml_train_export에 넘긴다(근접 중복·값 검사가 입력 사이에서도 돈다).

## 궤적 소스 (infra-config-traj)

[infra_config_tasks.py](scripts/infra_config_tasks.py)가 정답 있는 예시 하나를 whole-file 작업 하나(catalog v3, Nosey Parker 궤적과 같은 모양)로 만든다. `creddata_rollout.py`가 그대로 돌리고 라벨한다. 에이전트 실행과 LLM 호출은 하지 않는다.

- 파일은 실제 경로 그대로 작업 폴더에 둔다(`workspace/home/deploy/.aws/credentials`). request.md·README.md도 "subject 파일" 대신 그 경로를 말한다.
- 정답 span은 `{{secret:ID}}` 자리표시자다. 값은 인스턴스마다 생성기 자체로 다시 뽑는다: 그 span의 템플릿 토큰(종류, 하위 형식, 인자, base64·JSON 이스케이프·들여쓰기)을 파일의 문맥(사용자·호스트·조직 이름)으로 새 시드에서 뽑는다. `check_gold`(label_rules: 정규화, 제외 kind, 흔한 값, 형식이 정하는 type, 값 중복 없음)와 `judge_occurrence`를 통과하고 rollout 라벨러가 모든 span을 찾을 때만 받는다. 여러 줄 값과 한 줄로 쓴 PEM은 key block처럼 정확한 텍스트·키 스트림으로 찾는다.
- 정답이 아닌 값(파일에 섞인 2부 같은 key 함정·근접 key·참조 함정, 1부 참조·해시·id·설정·암호문)은 파일에 그대로 남아 오탐도 잰다. 참조 함정(`${VAR}`, `${{ secrets.X }}`, `{{resolve:…}}` 등)은 `{{secret:ID}}` 자리표시자와 겹치지 않고 role `reference`로 `source_negatives`에 남는다. 2부 양성은 1부 정답과 똑같이 자리표시자가 되고 인스턴스마다 다시 뽑힌다. task.json `source_part2_pairs`가 그 파일의 쌍 수다. 위치는 task.json `source_negatives`(템플릿 기준)와 registry `source_negatives`(실제 파일 기준)에 있다.
- 작업 종류: 모든 파일에 analysis, documentation. 로컬 파서로 읽히는 형식(yaml, json, toml, xml, ini, properties, dotenv, csv, tsv, netrc)에는 refactoring, test_writing도 쓴다(instructions_v2의 설정 파일 문장: 값·자료형을 지키며 변환, 읽기·key·자료형 테스트). ko·en 두 언어가 한 쌍이고 값이 같다.
- 분할: `source_splits/infra-config-v1`의 group 배정을 그대로 쓴다(train/test). `split`은 다시 나누지 않고 맞는지 검사한다.
- 내보내기(`export`): 끝난 실행을 현재 라벨러로 다시 라벨한다. 라벨 규칙 판은 manifest `label_rules`에 적는다(2026-11-27 v2: 16자 이상 조각, 인코딩·디코딩한 값, 개인키의 개인 성분, 소문자 armor; [LABELING.md](LABELING.md#조각-인코딩-개인키에서-나온-값)). 계정·기계 식별자(`creddata_export.scrub`)에 더해, 테스트가 `process.env`를 찍거나 `env`를 실행해 나온 하네스 환경 변수(`CLAUDE_CODE_*`, `CLAUDECODE`, `ANTHROPIC_*`, `ORCA_*`, `AI_AGENT`, orca를 가리키는 `BROWSER`)의 값을 `<redacted>`로 바꾸고(`creddata_export.scrub_env`, 개수는 manifest `scrubbed_harness_env_values`), 내보낸 뒤 남은 값과 `sk-ant-`를 다시 세어 하나라도 있으면 실패한다(`leftover_scan`).

```bash
python3 -B metric-detection/scripts/infra_config_tasks.py build --per-family 0 --out runs/infra-config-traj-v1
python3 -B metric-detection/scripts/infra_config_tasks.py instantiate --pack runs/infra-config-traj-v1/templates \
    --seed run-01 --out runs/infra-config-traj-v1/instances/run-01
python3 -B metric-detection/scripts/infra_config_tasks.py split --catalog runs/infra-config-traj-v1 \
    --instances runs/infra-config-traj-v1/instances/run-01
# 실행(에이전트 사용량을 쓴다, 작업 하나가 실행 하나):
python3 -B metric-detection/scripts/creddata_rollout.py run --instances runs/infra-config-traj-v1/instances/run-01 \
    --tasks all --auth subscription --model sonnet
python3 -B metric-detection/scripts/infra_config_tasks.py export --instances runs/infra-config-traj-v1/instances/run-01 \
    --out runs/infra-config-trajectory-handoff/v1                  # train, test 모두
python3 -B metric-detection/scripts/infra_config_tasks.py export --instances runs/infra-config-traj-v1/instances/run-01 \
    --split train --out runs/infra-config-trajectory-handoff/v1-train   # train만
python3 -m pytest -q metric-detection/scripts/test_infra_config_tasks.py
```

v1(`--per-family 0`, 예시마다 한 번, 2부를 섞은 판): 정답 있는 예시 2,685개 중 2,671개가 후보(11개는 원래 값을 judge_occurrence가 거부, 3개는 라벨러가 원래 값을 못 찾음). 출처 2,671개 × 2언어 = 작업 5,342개, group 730개, 정답 slot 4,484개(2부 양성 포함), 남겨 둔 정답 아님 값 3,815개(같은 key 함정 1,351, 참조 함정 692, 근접 key 676, 1부 1,096; 참조 함정 전 3,123개). 인스턴스 run-01: 5,342개 모두 만들어짐(다시 뽑기 38번). 참조 함정을 넣은 뒤 다시 만들 때 이전 `runs/infra-config-traj-v1`은 build가 덮어쓰기를 거부해 옮겨 두었다(작업·분할 수는 같다). `--per-group 1`이면 group마다 예시 하나만 쓴다.

| | analysis | documentation | refactoring | test_writing | 합계 |
|---|---|---|---|---|---|
| train | 1,086 | 1,062 | 1,068 | 1,062 | 4,278 (출처 2,139, group 594) |
| test | 252 | 274 | 266 | 272 | 1,064 (출처 532, group 136) |

## 알려진 한계

- 템플릿으로 만든 파일이라 실제 저장소 파일보다 짧고 깨끗하다. 문맥 이름(앱, 사용자, 조직, 호스트)은 작은 목록에서 뽑는다.
- 2부의 묶음 이름은 저자가 고른 목록(양성 32개, 함정 종류마다 2~3개)이라, 이름 목록 자체를 외우는 모델이 생길 수 있다. 평가에서는 분할을 지킨다.
- 2부 쌍은 문법(구문)만 맞춘다. 스키마가 엄격한 프로그램(kibana, elasticsearch, Prometheus, Kustomize 등)은 모르는 key로 시작을 거부할 수 있다. 이런 파일에서도 확장 자리(compose `x-`, k8s 문서, kubeconfig `extensions`, CFN `Mappings`, `locals`)가 있으면 그것을 썼다.
- 같은 값이 파일 안에 두 번 나오지 않는다(모든 정답 값이 고유). 퍼뜨림 규칙은 변환기에 구현돼 있지만 v1에서는 쓰이지 않는다.
