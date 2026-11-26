# reference_names.json — 참조 대상 이름 카탈로그

합성 config 파일에서 "비밀이 아닌 함정"으로 쓰는 **참조 값의 대상 이름** 모음이다. 이름은 비밀이 저장된 위치를 가리킬 뿐 비밀 값이 아니다(`${AUTH_TOKEN}`, `var.stripe_api_key`, `${{ secrets.DEPLOY_TOKEN }}`, `{{resolve:ssm-secure:/prod/payments/db-password}}` 등). 비밀 값은 하나도 들어 있지 않다.

- 구조: `shapes.<id>` = {description, charset_rule, examples, names, hint_free_names}, `parts` = 조합용 토큰, `compose_rules.<id>` = 조합 방법.
- `hint_free_names`: 이름 자체에 key/secret/token/pass 같은 단서어가 없는 부분집합(`CONFIG_A`, `UPSTREAM_VAL`, `X1`). 대상 이름에 단서가 항상 붙지 않도록 섞어 쓰는 용도다.
- parts 토큰은 `_`로 단어를 나눈다(`new_relic`). 각 형태의 표기법에 맞춰 바꿔 쓴다.
- 정렬·중복 제거가 되어 있고 결정적이다. 같은 시드로 두 번 생성한 결과의 sha1이 같다.

## 형태별 개수 (전체 28,900개, 서로 다른 이름 27,857개, hint-free 7,075개)

| shape | names | hint-free |
|---|---:|---:|
| `env_upper_snake` | 2500 | 568 |
| `env_mixed_case` | 600 | 152 |
| `env_dunder_nested` | 700 | 189 |
| `lower_snake` | 1500 | 333 |
| `camel_case` | 1000 | 215 |
| `pascal_case` | 800 | 205 |
| `kebab_case` | 1200 | 279 |
| `dotted` | 1200 | 318 |
| `dotnet_colon_key` | 500 | 138 |
| `terraform_identifier` | 900 | 238 |
| `github_actions_secret` | 1200 | 276 |
| `gitlab_ci_variable` | 700 | 172 |
| `circleci_env_var` | 600 | 124 |
| `doppler_secret_name` | 600 | 121 |
| `qualified_secret_key` | 500 | 131 |
| `k8s_secret_name` | 1200 | 383 |
| `k8s_secret_data_key` | 800 | 200 |
| `jenkins_credential_id` | 1000 | 208 |
| `aws_secretsmanager_name` | 1200 | 305 |
| `aws_secretsmanager_arn` | 700 | 126 |
| `aws_ssm_parameter_name` | 1200 | 324 |
| `aws_ssm_secretsmanager_ref` | 250 | 69 |
| `aws_ssm_parameter_arn` | 600 | 162 |
| `gcp_secret_id` | 800 | 200 |
| `gcp_secret_version_path` | 700 | 196 |
| `azure_keyvault_secret_name` | 900 | 242 |
| `azure_keyvault_secret_uri` | 600 | 154 |
| `azure_keyvault_secret_uri_versioned` | 150 | 40 |
| `vault_kv_path` | 1200 | 378 |
| `vault_path_with_field` | 400 | 42 |
| `onepassword_ref` | 800 | 134 |
| `docker_secret_name` | 600 | 160 |
| `docker_secret_path` | 400 | 85 |
| `secret_file_path` | 900 | 208 |

parts: services 415, purposes 212, envs 53, apps 189(로마자 앱 이름 12개는 덜 뽑히도록 가중치를 낮춤), teams 62, suffixes 49, generic_words 39, hint_free_words 73, aws_regions 27(GovCloud·중국 리전 포함), well_known_env 158, 그 밖의 보조 목록(dotnet_roots, dotted_roots, k8s_file_keys, vault_dynamic_engines, onepassword_vaults/fields, doppler_configs, infisical_folders, abbreviations).

## 플랫폼 문자 규칙 (공식 문서에서 확인)

| 대상 | 규칙 | 출처 |
|---|---|---|
| GitHub Actions secret | 영숫자·`_`만, 공백 금지, `GITHUB_`로 시작 금지, 숫자로 시작 금지, 대소문자 무시(대문자로 저장) | https://docs.github.com/en/actions/reference/security/secrets |
| GitLab CI/CD 변수 키 | 한 줄, 공백 없음, 영문자·숫자·`_`만 (여기서는 `CI_`/`GITLAB_` 접두어도 피함) | https://docs.gitlab.com/ci/variables/ |
| CircleCI 환경 변수 | 영문 대소문자·숫자·`_`, 첫 글자는 영문자나 `_` (여기서는 `CIRCLE_` 접두어도 피함) | https://circleci.com/docs/guides/security/env-vars/ |
| k8s Secret 이름 | DNS subdomain: 253자 이하, 소문자 영숫자·`-`·`.`, 처음과 끝은 영숫자 (라벨당 63자 이하로 함께 검사) | https://kubernetes.io/docs/concepts/overview/working-with-objects/names/ |
| k8s Secret data 키 | 영숫자, `-`, `_`, `.` | https://kubernetes.io/docs/concepts/configuration/secret/ |
| AWS Secrets Manager 이름 | ASCII 영숫자와 `/_+=.@-`, 1–512자, `-`+6글자로 끝나면 안 됨. ARN에는 `-`+6자 랜덤 접미사가 붙음 | https://docs.aws.amazon.com/secretsmanager/latest/apireference/API_CreateSecret.html |
| AWS SSM 파라미터 이름 | `a-zA-Z0-9_.-`와 계층 구분 `/`, 계층 경로는 `/`로 시작, 깊이 15단계 이하, `aws`/`ssm` 접두어 금지(대소문자 무시), ARN 포함 1011자 이하 | https://docs.aws.amazon.com/systems-manager/latest/APIReference/API_PutParameter.html |
| GCP Secret Manager ID | 영문 대소문자·숫자·`-`·`_`, 255자 이하 | https://docs.cloud.google.com/secret-manager/docs/reference/rest/v1/projects.secrets/create |
| Azure Key Vault | vault 이름: 3–24자, 영숫자와 `-`, 영문자로 시작, 영숫자로 끝, `--` 금지. secret 이름: 1–127자, 영숫자와 `-` | https://learn.microsoft.com/en-us/azure/azure-resource-manager/management/resource-name-rules |
| Azure App Service 참조 | `@Microsoft.KeyVault(SecretUri=https://<vault>.vault.azure.net/secrets/<name>[/<version>])`, 또는 `VaultName=..;SecretName=..` | https://learn.microsoft.com/en-us/azure/app-service/app-service-key-vault-references |
| HashiCorp Vault KV v2 | `/:mount/data/:path`, 메타데이터는 `/:mount/metadata/:path` | https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2 |
| 1Password | `op://<vault>/<item>/[section/]<field>`. 영숫자, `-`, `_`, `.`, 공백 허용(공백이 들어가면 따옴표 필요). 여기서는 공백을 쓰지 않음 | https://www.1password.dev/cli/secret-reference-syntax/ |
| Doppler | classic: 대문자·숫자·`_`, 숫자로 시작 금지, 200자 이하. 참조 형태 `${NAME}`, `${config.NAME}`, `${project.config.NAME}` | https://docs.doppler.com/docs/secrets |
| Infisical | 참조 형태 `${KEY}`, `${env.KEY}`, `${env.folder.KEY}`. 키 문자 규칙은 문서에 명시되어 있지 않음 | https://infisical.com/docs/documentation/platform/secret-reference |
| Docker secret | `/run/secrets/<name>`에 마운트(Windows는 `C:\ProgramData\Docker\secrets`). 이름: `[a-zA-Z0-9-_.]` 64자 이하, 처음과 끝은 영숫자(swarmkit 코드 기준) | https://docs.docker.com/engine/swarm/secrets/ , https://github.com/moby/swarmkit/blob/master/manager/controlapi/common.go |
| Jenkins credential ID | 기본 provider는 영문 대소문자와 구분자 문자를 허용 (여기서는 보수적으로 `[A-Za-z0-9._-]`, 처음과 끝은 영숫자) | https://www.jenkins.io/doc/book/using/using-credentials/ |
| Terraform 식별자 | 영문자·숫자·`_`·`-`, 숫자로 시작 금지 | https://developer.hashicorp.com/terraform/language/syntax/configuration |

GCP 프로젝트 ID 규칙(6–30자, 소문자로 시작, `-`로 끝나지 않음)은 공식 문서에서 다시 확인하지 않고 알고 있던 규칙을 그대로 적용했다.

## 검증

생성기에 형태별 정규식 검사가 들어 있고, 별도로 작성한 검사 스크립트로 한 번 더 확인했다. 두 검사 모두 위반 0건이다. 확인 항목은 위 플랫폼 규칙, 정렬·중복, 공백, 비밀처럼 보이는 문자열이다. 비밀처럼 보이는 문자열은 숫자와 영문자가 섞인 20자 이상 연속 문자열, 그리고 `AKIA…`, `ghp_…`, `sk_live_`, `xoxb-`, `AIza`, `glpat-` 패턴을 뜻한다. 예외는 Azure 버전 ID(32자리 hex)와 ARN의 6자 접미사뿐이다. 계정 ID 12자리와 Azure 버전 hex는 실제 형태를 흉내 낸 무작위 값이다.
