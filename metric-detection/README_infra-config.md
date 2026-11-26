# infra-config: 인프라 설정 파일 비밀값 데이터

CredData, Nosey Parker에 이은 세 번째 소스다. 기존 데이터가 비어 있던 곳을 채운다. 탐지기가 놓치거나 잘못 잡는 경우를 일부러 만든다.

- **1부, 스펙 커버리지.** [infra-config-secret-keys.md](../infra-config-secret-keys.md)(인프라 설정 파일 104종의 비밀값 key 목록)의 모든 `###` 절과 모든 항목마다 그 파일 형식의 실제 같은 파일을 **정확히 5개**씩 만든다. 항목이 말하는 인코딩(평문, base64, JSON 안 base64, PEM, 해시, 경로, 참조, 암호문)을 그대로 쓴다.
- **2부, 일반 key.** `key`, `value`, `data`, `k`, `blob`처럼 이름만으로는 비밀인지 알 수 없는 key에 여러 구분자(`=`, `:`, `=>`, `->`, `:=`, `==`, 공백, 탭, `,`, `|`, `<key>…</key>` 등)와 파일 형식 38종을 섞는다. 같은 key에 비밀값과 비밀이 아닌 값(체크섬, id, 이름, 경로 등)을 같은 파일 안에 함께 둔다.

모든 값은 시드로 만든 합성 난수다. 실제 키가 아니고, 문서에 실린 유명한 예시 값(`AKIAIOSFODNN7EXAMPLE` 등)도 쓰지 않는다. 이 저장소가 만든 데이터이므로 `meta.origin`은 `authored`, `allowed_use`는 `["rule_eval", "ml_eval", "ml_train"]`이다. 정답 기준은 [LABELING.md](LABELING.md) 하나를 따르고, 아래에는 이 데이터에 적용한 점만 적는다.

## 다시 만들기

실제 형식의 가짜 자격증명이 들어 있어 git에는 올리지 않는다(push protection). 결과는 바이트 단위로 같게 다시 만들어진다. 저장소 루트에서:

```bash
python3 metric-detection/scripts/build_infra_config.py            # 원본 파일: metric-detection/infra-config/infra-config-v1/
python3 metric-detection/scripts/build_infra_config.py --verify   # 스펙 대비 커버리지, span, 정답 규칙 검사
python3 metric-detection/scripts/convert_infra_config.py --split  # sessions/gold/labels + source_splits/infra-config-v1/
python3 metric-detection/scripts/dataset_verify.py metric-detection/data_test/sessions_from_infra-config.jsonl \
    --infra-config metric-detection/infra-config/infra-config-v1
python3 -m pytest -q metric-detection/scripts/test_infra_config.py
```

| 파일 | 내용 |
|---|---|
| `scripts/build_infra_config.py` | 생성기와 검사(`--verify`). 스펙을 파싱해 카탈로그와 1:1로 맞춰 본다 |
| `scripts/infra_config_catalog.py` | 1부 카탈로그: 절마다 파일 형식·경로, 항목마다 템플릿 |
| `scripts/infra_config_generic.py` | 2부: key, 값 종류, 함정 종류, 구분자, 형식별 writer |
| `scripts/infra_config_values.py` | 값 종류(합성 값과 그 판정). `value_gen.Draw`를 쓴다 |
| `scripts/convert_infra_config.py` | 세션 변환과 train/test 분할 |
| `infra-config/infra-config-v1/files/<session_id>/<경로>` | 원본 파일. 예: `home/deploy/.aws/credentials`, `charts/billing/values.yaml`, `var/lib/jenkins/credentials.xml` |
| `infra-config/infra-config-v1/annotations.jsonl` | 라벨 하나가 한 줄: 파일, 줄, 열, span, 정답 여부, kind, type, 값 종류, 1부 절·항목 번호, 2부 key·구분자·역할, 값의 sha256(값 자체는 없음) |
| `infra-config/infra-config-v1/examples.jsonl` | 파일 하나가 한 줄: 경로, 형식, 절·항목, group_id |
| `infra-config/infra-config-v1/coverage.csv`, `coverage.md` | 1부 커버리지 표: 항목별(csv), 절별(md). 값은 없어 git에 둔다 |
| `data_test/sessions_from_infra-config.jsonl` | 파일 하나가 세션 하나, item 하나(channel `tool_output`, 에이전트가 읽은 파일 전체). `meta.path`에 경로 |
| `data_answer/gold_from_infra-config.jsonl` | 정답 span |
| `labels_from_infra-config.jsonl` | 모든 라벨과 판정(값 없음) |
| `source_splits/infra-config-v1/` | `train.txt`, `test.txt`, `groups.jsonl`, `manifest.json` |

## 규모

| | 파일(세션) | 정답 있는 파일 | 라벨 | 정답 | 정답 아님 |
|---|---|---|---|---|---|
| 1부 | 3,755 (절 104 × 항목 751 × 5) | 2,449 | 5,850 | 3,150 | 2,700 |
| 2부 | 152 (형식 38 × 4) | 152 | 1,368 | 608 | 760 |
| 합계 | 3,907 | 2,601 | 7,218 | 3,758 | 3,460 |

정답 type: PASSWORD 1,391 / SECRET 1,372 / TOKEN 606 / PRIVATE_KEY 243 / ACCESS_KEY 146.

## 1부: 스펙 커버리지

- 스펙의 `###` 제목이 절(파일 형식), 그 아래 `- `로 시작하는 줄이 항목이다. `- 출처:` 줄은 항목이 아니고, 들여쓴 `- 근거:` 줄은 바로 위 항목의 근거라 항목으로 세지 않는다. 이렇게 세면 절 104개, 항목 751개다. "고정 스키마 없음", "참고:"로 시작하는 항목도 항목이라 그 내용을 보여 주는 예시를 만든다.
- 생성기는 카탈로그를 스펙 파싱 결과와 맞춰 본다: 절 제목과 순서, 절마다 항목 수, 항목마다 카탈로그의 anchor 문자열이 그 스펙 줄에 들어 있는지. 하나라도 어긋나면 만들지 않는다. `--verify`와 테스트가 디스크의 결과로 다시 확인한다(항목마다 예시가 정확히 5개, 예시마다 라벨이 1개 이상, coverage.csv가 스펙 항목과 같은 순서로 일치).
- 예시 5개는 값, 문맥(앱·사용자·호스트 이름), 앞뒤 설정 줄, 따옴표 방식, 파일 경로를 바꾸고, 항목에 따라 하위 형식도 바꾼다(예: Spring Boot는 `application.yml`과 `application.properties`를 번갈아, `X` / `X_file` 항목은 값과 파일 경로를 번갈아, Jenkins `credentials.xml`은 암호문과 평문 레거시 값을 섞음).
- 비밀값 옆의 다른 비밀값도 모두 라벨한다. 예를 들어 `~/.aws/credentials`의 액세스 키 항목 예시에도 시크릿 키가 있으면 정답으로 들어 있다. 그래서 항목별 정답 수는 그 항목 key의 값보다 많을 수 있다.
- YAML, JSON, TOML, XML, INI 형식과 pickle(`msal_http_cache.bin`) 파일은 모두 파서로 읽힌다(테스트).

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

## 2부: 일반 key

### 설계

- **key 16개**: `key`, `auth`, `value`, `secret`, `credentials`, `data`, `token`, `k`, `val`, `blob`, `payload`, `v`, `entry`, `item`, `content`, `x`.
- 한 파일에 쌍 4개가 있고, 쌍마다 **양성 1개와 같은 key의 함정 1개**가 같은 파일에 있다. 여기에 파일마다 **근접 key 함정** 1개(`key_id`, `auid`, `token_ttl`, `secret_name`, `auth_type`, `credentials_file`, `data_dir`, `value_type`, `token_url`, `key_alias`, `blob_sha256`, `payload_size`, `item_id`, `content_md5`, `request_id`, `key_version`)를 더한다. 홀수 번째 파일은 함정을 양성보다 앞에 둬서 순서가 단서가 되지 않게 한다.
- 텍스트만 보고 판정한다는 원칙(LABELING.md)을 지키려고, 쌍마다 작은 묶음(절, 부모 key, 변수 이름, 주석, CSV의 첫 열, URL 경로, 요청 경로) 하나를 붙인다. 양성은 용도를 말하는 이름(`stripe`, `webhook_signing`, `vault`, `smtp_relay` 등), 함정은 그 값이 무엇인지 말하는 이름과 옆 값(`artifact` + `file = billing-1.4.2.tar.gz`, `build_info` + `ref = main`, `image` + `repository = …`)을 쓴다. 같은 64자 hex라도 `[signing]` 아래면 정답, 파일 이름 옆 `[artifact]` 아래면 체크섬이다.
- 체크섬·커밋·UUID 같은 함정은 `auth`, `secret`, `credentials`, `token` 아래에는 두지 않는다(그런 파일은 자연스럽지 않다). 이 key들의 함정은 이름, 참조, 스위치, enum, 경로, URL, 자리표시자, 가린 값, 숫자다.
- 형식마다 쌍 16개(파일 4개)를 두고, key·양성 값 종류·함정 종류·구분자를 형식 번호에 따라 돌려서 **모든 형식이 16개 key를 양성과 함정 양쪽에서 한 번씩** 쓴다(테스트로 확인).
- 정답 type: `auth`, `token` 아래는 TOKEN, 나머지는 SECRET(LABELING.md 유형: key로 정할 수 없으면 SECRET).

### 양성 값 종류 (20종, 돌아가며 사용)

hex 16/32/40/48/64자, 대문자 hex 32자, base64 패딩 있음(20/32/64바이트), 패딩 없음(24/32바이트), url-safe base64 패딩 있음(32바이트)·없음(16/48바이트), 영숫자 12/20/32/48/64자, 영숫자+`-_` 40자.

### 함정 종류 (23종)

| 함정 | 예 | kind |
|---|---|---|
| sha256 / md5 / sha1 / sha512 체크섬 (옆에 파일 이름이나 알고리즘) | `key: 9f86…`(64 hex) | `hash` |
| SRI integrity | `sha512-…` | `hash` |
| git 커밋, HTTP ETag, 이미지 digest(`sha256:…`) | `payload: d972a0…`(40 hex) | `identifier` |
| UUID id, 숫자 id | `value: 3c7a0df2-…`, `key = 1234` | `identifier` |
| 작은 수, 포트, 버전 | `key = 42`, `v: 8443`, `val = 1.4.2` | `setting` |
| 이름, 불리언, enum | `key = default`, `auth = false`, `auth = basic` | `setting` |
| 비밀의 이름, 프로필 이름, 환경변수 참조 | `secret = my-app-secret`, `credentials = aws_profile`, `token = ${API_TOKEN}` | `reference` |
| 경로 | `data = /var/lib/orders/blob.bin` | `reference` |
| 자격증명 없는 URL | `value = https://api.acme.io/v1` | `setting` |
| 자리표시자, 가린 값 | `YOUR_API_KEY`, `********`, `[REDACTED]` | `template`, `redaction` |

### 형식과 구분자 (38종, 형식마다 양성 16 / 같은 key 함정 16 / 근접 key 4)

| 형식 | 구분자 |
|---|---|
| `dotenv` | `=`, `:` |
| `shell_export` | `=` |
| `dockerfile` | `ENV K=v`, `ENV K v`, `ARG K=v` |
| `makefile` | `:=`, `?=`, `=` |
| `systemd_environment` | `Environment=K=v` |
| `ini` | `=`, `:` |
| `java_properties` | `=`, `:`, 공백 |
| `yaml` | `:`(블록), `{k: v}`(flow) |
| `json` | `:` |
| `toml` | `=`(테이블), 인라인 테이블 |
| `xml` | `<key>…</key>`, 속성 `key="…"` |
| `hcl` | `=` |
| `block_conf` (nginx/BIND 형) | `key "v";` / `key v;` |
| `apache_conf` | 공백 |
| `csv` / `tsv` / `pipe_table` | `,` / 탭 / `\|` |
| `php_array`, `perl_hash` | `=>` |
| `ruby_hash` | `=>`, `key:` |
| `python_dict` | `:`(dict), `==`(비교), `key="v"`(키워드 인자) |
| `python_assign`, `lua_table`, `powershell`, `windows_reg` | `=`(PowerShell은 `@{ k = v }`도) |
| `js_object` | `:`, `===`, `=` |
| `go` | `:=`, `:`(map), `=` |
| `sql` | `SET @k = 'v'`, `UPDATE … SET k = 'v'` |
| `query_string`, `logfmt` | `=` |
| `http_headers` | `:` |
| `scala_map` / `kotlin_map` / `r_assign` | `->` / `to` / `<-` |
| `elixir` | `key:`, `=>` |
| `edn` | 공백(`:k "v"`) |
| `erlang_terms` | `,`(`{k, "v"}`) |
| `cli_args` | `--k v`, `--k=v` |

구분자 계열별 라벨 수(양성+함정+근접 key): `=` 531, `:` 230, 공백 149, `=>` 108, `,` 72, `->` 36, `<-` 36, `to` 36, 탭 36, `|` 36, `:=` 26, `<key>…</key>` 18, xml 속성 `=` 18, `?=` 12, `==` 12, `===` 12.

key별: 16개 key 모두 양성 38개, 같은 key 함정 38개(형식 38종 × 1). 근접 key 152개.
라벨 kind(2부): 정답 608(SECRET 532, TOKEN 76), setting 267, reference 163, identifier 150, hash 116, redaction 33, template 31.
양성:함정 비율은 1:1이고, 근접 key까지 넣으면 양성 608 : 정답 아님 760(4:5)이다. 쌍 하나하나의 key × 구분자 × 형식 × 값 종류는 `annotations.jsonl`(`key`, `separator`, `format`, `role`, `pair_value_kind`)에 있다.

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

`source_splits/infra-config-v1/`. 단위는 `meta.group_id`다: 1부는 스펙 항목 하나(예시 5개), 2부는 파일 형식 하나(파일 4개). 그래서 같은 항목의 예시가 train과 test에 나뉘지 않는다. 부마다 시드 순서로 묶음을 test에 넣되, 정답 있는 파일과 전체 파일 양쪽 모두 20%를 넘지 않게 한다(정답 없는 항목도 test에 들어간다).

| | 1부 묶음 | 1부 파일 (정답 있음) | 2부 묶음 | 2부 파일 |
|---|---|---|---|---|
| train | 601 | 3,005 (1,961) | 31 | 124 |
| test | 150 | 750 (488) | 7 | 28 |

같은 절의 다른 항목은 train과 test에 나뉠 수 있다(머리말·파일 형식이 같다). 절 단위로 막아야 하면 `groups.jsonl`의 `section`으로 다시 묶으면 된다.

## 알려진 한계

- 템플릿으로 만든 파일이라 실제 저장소 파일보다 짧고 깨끗하다. 문맥 이름(앱, 사용자, 조직, 호스트)은 작은 목록에서 뽑는다.
- 2부의 문맥 이름은 저자가 고른 것이라, 이름 목록 자체를 외우는 모델이 생길 수 있다. 평가에서는 분할을 지키고, 학습에 쓸 때는 형식 단위 분할을 유지한다.
- 같은 값이 파일 안에 두 번 나오지 않는다(모든 정답 값이 고유). 퍼뜨림 규칙은 변환기에 구현돼 있지만 v1에서는 쓰이지 않는다.
