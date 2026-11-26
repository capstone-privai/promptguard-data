# 인프라 설정 파일별 비밀값 key 목록

조사일: 2026-11-26. 공식 문서/소스 기준. 1차 조사 후 미확인 64건을 소스 코드/스키마/man page 기준으로 재검증해 반영함(59건 확인, 5건 정정). 재검증 항목은 바로 아래 "근거" 줄에 소스 위치를 적음.

## 컨테이너 / 오케스트레이션

### `.env` / `.env.production` / `.env.local`
- 고정 스키마 없음: dotenv는 `KEY=VALUE` 줄 형식 규칙만 정의함 (`#` 주석, 따옴표 값, 큰따옴표 안 `\n` 확장, 여러 줄 값 지원). 비밀값 key는 앱이 정하는 임의 이름.
- `<임의KEY>`: 임의 비밀값 (평문). 여러 줄 개인키는 따옴표 값으로 들어갈 수 있음
- `NEXT_PUBLIC_*`: Next.js에서 브라우저로 노출되는 공개 변수 접두사 (비밀값 부적합, 오탐 구분용) (평문)
- `VITE_*`: Vite에서 클라이언트로 노출되는 접두사. 문서가 비밀값 금지로 명시 (평문)
- `DB_PASSWORD` (Vite 문서 예시): 접두사 없는 변수는 서버/빌드에서만 사용, 비밀값 예시 (평문)
- `DOCKER_AUTH_CONFIG`: Docker CLI가 읽는 환경변수, 값은 `{"auths":{host:{"auth":base64(user:pat)}}}` JSON (JSON 안 base64)
- 출처: https://raw.githubusercontent.com/motdotla/dotenv/master/README.md , https://nextjs.org/docs/app/guides/environment-variables , https://vite.dev/guide/env-and-mode , https://raw.githubusercontent.com/docker/cli/master/cli/config/configfile/file.go

### `docker-compose.yml`
- `services.*.environment`: 컨테이너 환경변수 전체 (map 또는 `KEY=VALUE` 리스트, 평문)
- `services.*.env_file`: 환경변수 파일 경로. 값 자체는 없고 참조 (경로)
- `services.*.build.args`: 빌드 인자, 비밀값이 이미지 기록에 남을 수 있음 (평문)
- `services.*.build.secrets`: 빌드 시 허용할 secret 이름 참조 (참조)
- `services.*.build.ssh`: SSH 인증 `default` 또는 `ID=path` (PEM 파일 경로 또는 agent 소켓 경로)
- `services.*.secrets`: 서비스에 부여할 secret 참조 (`source`, `target`, `uid`, `gid`, `mode`) (참조, `/run/secrets/<name>`)
- `secrets.<name>.file`: 비밀값 파일 경로 (참조)
- `secrets.<name>.environment`: 비밀값을 담은 환경변수 이름 (참조)
- `configs.<name>.content`: 인라인 설정 내용, 비밀값이 섞일 수 있음 (평문)
- `configs.<name>.file` / `configs.<name>.environment`: 설정 파일 경로 / 환경변수 이름 (참조)
- 출처: https://raw.githubusercontent.com/compose-spec/compose-spec/main/spec.md , https://raw.githubusercontent.com/compose-spec/compose-spec/main/09-secrets.md , https://raw.githubusercontent.com/compose-spec/compose-spec/main/08-configs.md , https://raw.githubusercontent.com/compose-spec/compose-spec/main/build.md

### `Dockerfile`
- `ENV <key>=<value>`: 이미지에 남는 환경변수 (평문)
- `ARG <name>[=<default>]`: 빌드 인자, 기본값에 비밀값이 들어갈 수 있음 (평문)
- `RUN --mount=type=secret,id=<id>`: secret 참조 id (참조)
- `RUN --mount=type=secret,target=<path>` / `env=<VAR>` / `required`: 마운트 경로 / 환경변수로 주입 / 필수 여부 (참조)
- `RUN --mount=type=ssh` (`id`, `target`, `required`): SSH agent 소켓 참조 (참조)
- `docker build --secret id=<id>,src=<file>|env=<VAR>`: 빌드 명령 쪽 secret 공급 (Dockerfile 밖, 참조)
- 출처: https://docs.docker.com/reference/dockerfile/ , https://raw.githubusercontent.com/docker/docs/main/content/manuals/build/building/secrets.md

### `~/.docker/config.json`
- `auths.<registry>.auth`: base64(`username:password`) 레지스트리 자격 증명 (base64)
- `auths.<registry>.username` (읽기 시 `auth`를 base64 디코드해 메모리에 채우는 필드. 저장 시에는 `username`을 비우고 `auth`(base64 `user:pass`)로 대체됨. 단 파일을 직접 편집하면 평문 `username`도 읽힘): 사용자명 (평문)
  - 근거: https://github.com/docker/cli/blob/master/cli/config/types/authconfig.go (L5 json:"username,omitempty"), https://github.com/docker/cli/blob/master/cli/config/configfile/file.go (LoadFromReader L134 decodeAuth, SaveToWriter L171-172 Username/Password 비움)
- `auths.<registry>.password` (읽기 시 `auth` 디코드로 채워짐, 저장 시 `auth`로 변환되어 비워짐. 직접 편집한 평문 `password`도 읽힘): 패스워드 (평문)
  - 근거: https://github.com/docker/cli/blob/master/cli/config/types/authconfig.go (L6 json:"password,omitempty"), https://github.com/docker/cli/blob/master/cli/config/configfile/file.go (L134, L171-172)
- `auths.<registry>.identitytoken`: 레지스트리 접근 토큰을 얻는 identity token (평문)
- `auths.<registry>.registrytoken`: 레지스트리 bearer 토큰 (평문)
- `credsStore`: 기본 credential helper 이름 (비밀값 아님, 값이 있으면 자격 증명이 외부 저장소에 있음)
- `credHelpers.<registry>`: 레지스트리별 helper 이름 (비밀값 아님, 위와 동일)
- `HttpHeaders.<헤더명>`: 요청에 붙는 커스텀 헤더, 인증 헤더가 들어갈 수 있음 (평문)
- `proxies.<host>.httpProxy` / `httpsProxy` / `ftpProxy` / `allProxy`: 프록시 URL, `user:pass@` 형태 접속 문자열 가능 (평문)
- 출처: https://raw.githubusercontent.com/docker/cli/master/cli/config/types/authconfig.go , https://raw.githubusercontent.com/docker/cli/master/cli/config/configfile/file.go

### Kubernetes Secret 매니페스트
- `data.<key>`: 비밀값 맵 (base64)
- `stringData.<key>`: 쓰기 전용 평문 비밀값 맵 (평문)
- `type: kubernetes.io/basic-auth` → `username`, `password`: 사용자명, 패스워드 또는 토큰 (data는 base64, stringData는 평문)
- `type: kubernetes.io/ssh-auth` → `ssh-privatekey`: SSH 개인키 (PEM, base64 또는 평문)
- `type: kubernetes.io/tls` → `tls.crt`, `tls.key`: 인증서와 개인키 (둘 다 필수, PEM base64). 비밀값은 `tls.key`
- `type: kubernetes.io/dockerconfigjson` → `.dockerconfigjson`: `~/.docker/config.json` 전체 (필수, base64)
- `type: kubernetes.io/dockercfg` → `.dockercfg`: 구형 `~/.dockercfg` 전체 (base64)
- `type: kubernetes.io/service-account-token` → `token`: 서비스 계정 토큰 (필수, base64). 어노테이션 `kubernetes.io/service-account.name` 필수
- `type: kubernetes.io/service-account-token` → `ca.crt` (소스 주석: "optional root certificate authority", 선택 키), 비밀값 아님 (공개 CA 인증서)
  - 근거: https://github.com/kubernetes/api/blob/master/core/v1/types.go (ServiceAccountRootCAKey = "ca.crt", 약 L8736; ServiceAccountTokenKey = "token"은 required)
- `type: bootstrap.kubernetes.io/token` → `token-id`(6자), `token-secret`(16자): 부트스트랩 토큰 (필수, base64 또는 stringData 평문)
- `type: bootstrap.kubernetes.io/token` → `auth-extra-groups`, `usage-bootstrap-<usage>`: 비밀값 아님 (그룹 목록, 불리언)
- `type: Opaque`: 임의 key, 위 규칙 없음
- 출처: https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/concepts/configuration/secret.md , https://raw.githubusercontent.com/kubernetes/api/master/core/v1/types.go

### Kubernetes ConfigMap
- `data.<key>`: 임의 설정 문자열 맵 (평문). 비밀값 용도 아님이나 실수로 들어갈 수 있음
- `binaryData.<key>`: 바이너리 설정 맵 (base64)
- 출처: https://raw.githubusercontent.com/kubernetes/api/master/core/v1/types.go

### `~/.kube/config`
- `users[].user.token`: bearer 토큰 (평문)
- `users[].user.tokenFile`: 토큰 파일 경로 (참조)
- `users[].user.client-key-data`: PEM 개인키 (base64)
- `users[].user.client-key`: 개인키 파일 경로 (참조)
- `users[].user.client-certificate-data`: 클라이언트 인증서 (base64, 공개 인증서)
- `users[].user.username`: basic 인증 사용자명 (평문)
- `users[].user.password`: basic 인증 패스워드 (평문)
- `users[].user.auth-provider.config.client-secret`: OIDC 클라이언트 시크릿 (평문)
- `users[].user.auth-provider.config.id-token`: OIDC ID 토큰 (평문)
- `users[].user.auth-provider.config.refresh-token`: OIDC 리프레시 토큰 (평문)
- `users[].user.auth-provider.config.<기타>`: map[string]string (AuthProviderConfig.Config). OIDC provider의 키는 `client-secret`(비밀), `id-token`(비밀), `refresh-token`(비밀), 비밀 아님: `idp-issuer-url`, `client-id`, `idp-certificate-authority`, `idp-certificate-authority-data`, `extra-scopes`. 그 외 provider별 키는 provider 구현에 따름
  - 근거: https://github.com/kubernetes/client-go/blob/master/tools/clientcmd/api/v1/types.go (AuthProviderConfig L206-208 `Config map[string]string`), https://github.com/kubernetes/client-go/blob/master/plugin/pkg/client/auth/oidc/oidc.go (L38-47 cfg 키 상수)
- `users[].user.exec.env[].value`: exec 플러그인에 넘길 환경변수 값, 비밀값 가능 (평문)
- `users[].user.exec.args[]`: []string 평문. 스키마상 비밀 필드는 아니나 인자에 토큰을 직접 넣으면 평문 노출
  - 근거: https://github.com/kubernetes/client-go/blob/master/tools/clientcmd/api/v1/types.go (ExecConfig L216-221 `Args []string json:"args"`, 주석 "Arguments to pass to the command")
- `users[].user.as`, `as-uid`, `as-groups`: 가장(impersonation) 대상, 비밀값 아님
- `clusters[].cluster.proxy-url`: `user:pass@` 형태 포함 가능 (평문)
- 출처: https://raw.githubusercontent.com/kubernetes/client-go/master/tools/clientcmd/api/v1/types.go , https://raw.githubusercontent.com/kubernetes/kubernetes/master/staging/src/k8s.io/client-go/plugin/pkg/client/auth/oidc/oidc.go

### Helm `values.yaml`
- 고정 스키마 없음: 차트마다 자유롭게 정의하는 사용자 값 파일. 아래는 대표 차트 예시일 뿐.
- bitnami/postgresql `auth.postgresPassword`: postgres 관리자 패스워드 (평문)
- bitnami/postgresql `auth.password`: 사용자 지정 계정 패스워드 (평문)
- bitnami/postgresql `auth.replicationPassword`: 복제 계정 패스워드 (평문)
- bitnami/postgresql `auth.metricsPassword`: exporter용 계정 패스워드 (평문)
- bitnami/postgresql `auth.username`, `auth.database`: 비밀값 아님 (평문)
- bitnami/postgresql `auth.existingSecret`: 기존 Secret 이름 참조 (참조)
- bitnami/postgresql `auth.secretKeys.adminPasswordKey` / `userPasswordKey` / `replicationPasswordKey` / `metricsPasswordKey`: 기존 Secret 내 key 이름 (참조)
- bitnami/postgresql `global.postgresql.auth.postgresPassword` / `password`: 상위 차트가 덮어쓰는 동일 값 (평문)
- 출처: https://raw.githubusercontent.com/bitnami/charts/main/bitnami/postgresql/values.yaml

### `kustomization.yaml`
- `secretGenerator[].literals[]`: `KEY=VALUE` 비밀값 (평문)
- `secretGenerator[].files[]`: `[key=]파일경로` (참조)
- `secretGenerator[].envs[]`: dotenv 형식 파일 경로 (참조)
- `secretGenerator[].env`: 단일 env 파일 경로, 구형 필드 (참조)
- `secretGenerator[].type`: Secret type, `Opaque`(기본) 또는 `kubernetes.io/tls` (tls면 `tls.key`, `tls.crt` 두 key 필요)
- `secretGenerator[].name`, `namespace`, `behavior`, `options`: 비밀값 아님
- `configMapGenerator[].literals[]` / `files[]` / `envs[]`: 같은 구조, 비밀값이 섞일 수 있음 (평문/참조)
- 출처: https://raw.githubusercontent.com/kubernetes-sigs/kustomize/master/api/types/secretargs.go , https://raw.githubusercontent.com/kubernetes-sigs/kustomize/master/api/types/kvpairsources.go , https://raw.githubusercontent.com/kubernetes-sigs/kustomize/master/api/types/generatorargs.go

## IaC

### `*.tf`
- `provider "aws" { access_key }`: AWS 액세스 키 ID (AKIA.../ASIA... 문자열)
- `provider "aws" { secret_key }`: AWS 시크릿 액세스 키 (40자 문자열)
- `provider "aws" { token }`: AWS 세션 토큰 (임시 자격증명용 긴 문자열)
- 출처: https://raw.githubusercontent.com/hashicorp/terraform-provider-aws/main/website/docs/index.html.markdown
- `provider "azurerm" { client_secret }`: 서비스 프린시펄 클라이언트 시크릿 (문자열)
- `provider "azurerm" { client_certificate_password }`: PKCS#12 인증서 비밀번호
- `provider "azurerm" { client_certificate }`: base64 PKCS#12 번들 (인증서+개인키)
- `provider "azurerm" { oidc_token }`: OIDC ID 토큰 (JWT)
- `provider "azurerm" { oidc_request_token }`: OIDC 요청 베어러 토큰
- 출처: https://raw.githubusercontent.com/hashicorp/terraform-provider-azurerm/main/website/docs/index.html.markdown
- `provider "google" { credentials }`: 서비스 계정 키 JSON 내용 또는 파일 경로
- `provider "google" { access_token }`: OAuth 2.0 액세스 토큰
- `provider "google" { external_credentials.identity_token }`: 외부 IdP ID 토큰
- 출처: https://raw.githubusercontent.com/hashicorp/terraform-provider-google/main/website/docs/guides/provider_reference.html.markdown
- `resource "aws_db_instance" { password }`: DB 마스터 비밀번호 (state에 저장된다고 명시)
- `resource "aws_db_instance" { password_wo }`: write-only DB 마스터 비밀번호
- 출처: https://raw.githubusercontent.com/hashicorp/terraform-provider-aws/main/website/docs/r/db_instance.html.markdown
- `variable "<name>" { default }`: 변수 기본값에 하드코딩된 비밀값 (임의 문자열)
- `variable "<name>" { sensitive }`: 비밀값 변수임을 표시하는 bool (값 자체는 아님, 탐지 단서)
- `variable "<name>" { ephemeral }`: state/plan 제외 표시 bool (단서)
- 출처: https://developer.hashicorp.com/terraform/language/values/variables

### `terraform.tfvars`, `*.auto.tfvars`
- 고정 key 없음: `변수명 = 값` 형식으로 variable 블록에 선언된 이름을 할당. `.tfvars`/`.auto.tfvars`(및 `.json`) 확장자 파일, `terraform.tfvars(.json)`이 자동 로드됨. 민감 값 포함 시 VCS 제외 권고
- 출처: https://developer.hashicorp.com/terraform/language/values/variables

### `terraform.tfstate`
- `resources[].instances[].attributes`: 리소스 속성 전체 (평문 비밀번호, 키 등 포함 가능)
- `resources[].instances[].attributes_flat`: 구버전 평탄화 속성 맵
- `resources[].instances[].sensitive_attributes`: 민감 표시된 속성 경로 목록 (단서)
- `resources[].instances[].private`: provider 내부 비공개 데이터 (base64)
- `outputs.<name>.value`: output 값 (평문 저장)
- `outputs.<name>.sensitive`: output 민감 표시 bool (단서)
- 출처: https://raw.githubusercontent.com/hashicorp/terraform/main/internal/states/statefile/version4.go , https://developer.hashicorp.com/terraform/internals/json-format

### `credentials.tfrc.json`, `.terraformrc`
- `credentials "<host>" { token }`: HCP Terraform/Enterprise API 토큰 (예: xxxxxx.atlasv1.zzzz... 형태)
- 출처: https://developer.hashicorp.com/terraform/cli/config/config-file
- `credentials.tfrc.json`의 `credentials.<host>.token`: API 토큰 (평문). `terraform login`이 이 파일(`credentials.tfrc.json`, 데이터 디렉터리)에 `{"credentials": {"<host>": {"token": "..."}}}` 형태로 저장. `.terraformrc`의 `credentials "<host>" { token = "..." }`와 동일 개념
  - 근거: https://github.com/hashicorp/terraform/blob/main/internal/command/cliconfig/credentials.go (L34 파일명, L351-354 raw["credentials"]), https://github.com/hashicorp/terraform-svchost/blob/main/auth/token_credentials.go (L39-43 ToStore: 단일 속성 "token"), https://github.com/hashicorp/terraform/blob/main/internal/command/cliconfig/credentials_test.go (fixture "token")
- `credentials_helper "<name>" { args }`: 외부 헬퍼 인자 (비밀값 직접 저장 아님, 단서)
- 출처: https://developer.hashicorp.com/terraform/cli/config/config-file

### `Pulumi.<stack>.yaml`
- `config.<ns>:<key>.secure`: 스택 secrets provider로 암호화된 값 (base64 유사 문자열)
- `config.<ns>:<key>` (평문): 비암호화 구성값 (평문 비밀 유입 가능)
- `encryptionsalt`: passphrase provider용 base64 솔트
- `encryptedkey`: KMS로 암호화된 데이터 키 (클라우드 secrets provider)
- `secretsprovider`: secrets provider 지정 (비밀값 아님, 단서)
- 출처: https://raw.githubusercontent.com/pulumi/docs/master/content/docs/iac/concepts/projects/stack-settings-file.md

### CloudFormation 템플릿
- `Parameters.<name>.Default`: 파라미터 기본값 (평문 비밀 하드코딩 가능)
- `Parameters.<name>.NoEcho`: 마스킹 표시 bool (단서). 단 Metadata/Outputs 등에는 마스킹 안 됨
- 출처: https://raw.githubusercontent.com/awsdocs/aws-cloudformation-user-guide/main/doc_source/parameters-section-structure.md
- `{{resolve:ssm-secure:<name>:<version>}}`, `{{resolve:secretsmanager:<secret-id>:SecretString:<json-key>:...}}`: 동적 참조 (값 자체가 아닌 참조 문자열, 단서)
- 출처: https://raw.githubusercontent.com/awsdocs/aws-cloudformation-user-guide/main/doc_source/dynamic-references.md
- `AWS::RDS::DBInstance.Properties.MasterUserPassword`: DB 마스터 비밀번호 (문자열, "/", 따옴표, "@" 제외)
- 출처: https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-rds-dbinstance.html

### Ansible inventory/hosts, `group_vars/`, `host_vars/`
- `ansible_password`: 원격 접속 비밀번호 (별칭 `ansible_ssh_pass`, `ansible_ssh_password`)
- `ansible_become_password`: 권한 상승 비밀번호 (별칭 `ansible_become_pass`, `ansible_sudo_pass`)
- `ansible_ssh_private_key_file`: SSH 개인키 파일 경로 (키 자체 아님, 경로)
- 출처: https://raw.githubusercontent.com/ansible/ansible-documentation/devel/docs/docsite/rst/inventory_guide/intro_inventory.rst , https://raw.githubusercontent.com/ansible/ansible/devel/lib/ansible/plugins/connection/ssh.py , https://raw.githubusercontent.com/ansible/ansible/devel/lib/ansible/plugins/become/sudo.py
- vault 관련: 인벤토리/변수 파일에 `!vault |` 태그 + 헤더 `$ANSIBLE_VAULT;1.1;AES256` 암호문 (vault-id 지정 시 `$ANSIBLE_VAULT;1.2;AES256;<vault_id>`). 본문은 80자 단위 hex 줄. `!vault-encrypted`는 deprecated, `!vault` 사용 권장. 문서는 비밀번호 변수를 평문 저장하지 말고 vault 사용을 권고
  - 근거: https://github.com/ansible/ansible/blob/devel/lib/ansible/parsing/vault/__init__.py (b_HEADER L70, 헤더 생성 L195-215: 기본 1.1, vault_id 있으면 1.2, 80자 분할), https://github.com/ansible/ansible/blob/devel/lib/ansible/_internal/_yaml/_constructor.py (`!vault`, `!vault-encrypted` deprecated)
- 출처: https://raw.githubusercontent.com/ansible/ansible-documentation/devel/docs/docsite/rst/inventory_guide/intro_inventory.rst

### `*.pkr.hcl` (Packer)
- `ssh_password`: SSH 평문 비밀번호
- `ssh_private_key_file`: SSH 개인키 파일 경로
- `ssh_bastion_password`, `ssh_bastion_private_key_file`: 배스천 접속 비밀번호/키 경로
- `ssh_proxy_password`: SSH 프록시 비밀번호
- `winrm_password`: WinRM 비밀번호
- 출처: https://raw.githubusercontent.com/hashicorp/packer-plugin-sdk/main/communicator/config.go , https://developer.hashicorp.com/packer/docs/communicators/ssh , https://developer.hashicorp.com/packer/docs/communicators/winrm
- amazon builder `access_key`, `secret_key`, `token`, `mfa_code`: AWS 키/시크릿/세션 토큰/MFA 코드
- 출처: https://raw.githubusercontent.com/hashicorp/packer-plugin-amazon/main/builder/common/access_config.go

### `Vagrantfile`
- `config.ssh.password`: SSH 비밀번호
- `config.ssh.private_key_path`: SSH 개인키 경로 (문자열 또는 배열)
- `config.winrm.password`: WinRM 비밀번호
- 출처: https://developer.hashicorp.com/vagrant/docs/vagrantfile/ssh_settings , https://developer.hashicorp.com/vagrant/docs/vagrantfile/winrm_settings
- vagrant-aws 플러그인: `aws.access_key_id`, `aws.secret_access_key`, `aws.session_token`, `override.ssh.private_key_path`
- 출처: https://raw.githubusercontent.com/mitchellh/vagrant-aws/master/README.md

### `knife.rb` (Chef, config.rb와 동일 설정)
- `client_key`: 클라이언트 개인키 파일 경로 (기본 /etc/chef/client.pem)
- `validation_key`: validator 개인키 파일 경로 (기본 /etc/chef/validation.pem)
- `knife[:aws_access_key_id]`, `knife[:aws_secret_access_key]`, `knife[:aws_session_token]`: AWS 키/시크릿/세션 토큰 (knife-ec2)
- `knife[:ssh_password]`, `knife[:use_sudo_password]`, `knife[:user_password]`: 비밀번호
- `knife[:secret]`, `knife[:secret_file]`: encrypted data bag 비밀키/파일 경로
- `knife[:client_key]`, `knife[:validation_key]`, `knife[:user_key]`, `knife[:admin_client_key]`: 키 파일 경로/지정
- 출처: https://docs.chef.io/workstation/26.2/tools/knife/config_rb/ , https://docs.chef.io/workstation/26.2/tools/knife/config_rb_optional_settings/ , https://raw.githubusercontent.com/chef/knife-ec2/main/README.md

### Puppet Hiera yaml
- `hiera.yaml`의 `hierarchy[].options.pkcs7_private_key`: eyaml 개인키 파일 경로
- `hierarchy[].options.pkcs7_private_key_env_var`: 개인키를 담은 환경변수 이름
- `hierarchy[].options.pkcs7_public_key` / `pkcs7_public_key_env_var`: 공개키 (비밀 아님)
- `hierarchy[].options.gpg_gnupghome`, `encrypt_method`: GPG 사용 시 설정 (단서)
- 참고: `lookup_options`가 아니라 eyaml `lookup_key: eyaml_lookup_key` 계층의 `options` 아래에 둔다
- 데이터 파일(.yaml/.eyaml)은 고정 key 없음. 암호화 값은 `ENC[PKCS7,...]` 형태 (평문 값이면 유출)
- 출처: https://raw.githubusercontent.com/voxpupuli/hiera-eyaml/master/README.md

## CI/CD

### `.github/workflows/*.yml`
- `env.<VAR>` / `jobs.<id>.env.<VAR>` / `jobs.<id>.steps[].env.<VAR>`: 임의 토큰/패스워드 (평문 하드코딩 가능, `${{ secrets.X }}` 참조 가능)
- `jobs.<id>.steps[].with.<input>`: 액션별 입력(token, password, ssh-key 등) (평문 가능/참조 가능, 입력 이름은 액션마다 다름)
- `jobs.<id>.container.credentials.username` / `.password`: 컨테이너 레지스트리 계정/패스워드 (평문 가능/참조 가능)
- `jobs.<id>.services.<service_id>.credentials.username` / `.password`: 서비스 컨테이너 레지스트리 인증 (평문 가능/참조 가능)
- `jobs.<id>.services.<service_id>.env.<VAR>` (예: MYSQL_ROOT_PASSWORD): 서비스 DB 패스워드 등 (평문 가능)
- `jobs.<id>.secrets.<secret_id>`: 호출 워크플로의 reusable workflow 전달 시크릿 (보통 `${{ secrets.X }}` 참조, 평문도 문법상 가능)
- `jobs.<id>.secrets: inherit`: 전체 시크릿 상속 (값 없음, 참조 방식)
- `on.workflow_call.secrets.<secret_id>` / `.required`: 시크릿 선언만 (값 없음)
- 출처: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax

### `.gitlab-ci.yml`
- `variables.<VAR>` (전역/잡 레벨): 임의 토큰/패스워드 (평문 가능)
- `variables.DOCKER_AUTH_CONFIG`: 레지스트리 인증 Docker config.json 형식 JSON (`{"auths":{"<registry>":{"auth":"<base64 user:pass>"}}}`), CI/CD variable 또는 러너 환경변수로 지정 (평문 가능)
  - 근거: https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/docker/using_docker_images.md (L236-250 "Use statically-defined credentials", L320-330 JSON 예시)
- `image` / `services[]`: `name`, `alias`, `entrypoint`, `command`, `variables`만 확인됨. 전용 auth key는 확인 못 함 (services[].variables 로 서비스 패스워드 평문 가능)
- `secrets.<NAME>.vault`: Vault 경로 참조 (참조 방식)
- `secrets.<NAME>.gcp_secret_manager`: GCP Secret Manager 참조 (참조 방식)
- `secrets.<NAME>.azure_key_vault`: Azure Key Vault 참조 (참조 방식)
- `secrets.<NAME>.gitlab_secrets_manager`: GitLab Secrets Manager 참조 (참조 방식)
- `secrets.<NAME>.token`: 시크릿 제공자 인증용 ID token 변수 참조 (참조 방식)
- `secrets.<NAME>.file`: 파일 타입 여부 (값 없음)
- `id_tokens.<NAME>.aud`: OIDC JWT 발급 설정 (비밀값 아님)
- 출처: https://docs.gitlab.com/ci/yaml/

### `Jenkinsfile`
- `environment.<VAR> = credentials('<id>')`: secret text / username-password / secret file 참조 (참조 방식, username-password는 `_USR`, `_PSW` 변수 생성)
- `environment.<VAR> = '<literal>'`: 평문 하드코딩 가능
- `withCredentials([...])`: 바인딩 `string(credentialsId, variable)`, `usernamePassword(...)`, `file(...)`, `sshUserPrivateKey(credentialsId, keyFileVariable, passphraseVariable, usernameVariable)`, `certificate(credentialsId, aliasVariable, keystoreVariable, passwordVariable)` (참조 방식, ID만 기재)
- 출처: https://www.jenkins.io/doc/book/pipeline/jenkinsfile/
- 참고: `usernamePassword(credentialsId, usernameVariable, passwordVariable)`, `file(credentialsId, variable)`, `string(credentialsId, variable)` (참조 방식, ID만 기재)
  - 근거: https://raw.githubusercontent.com/jenkinsci/credentials-binding-plugin/master/src/main/java/org/jenkinsci/plugins/credentialsbinding/impl/UsernamePasswordMultiBinding.java (L51 @DataBoundConstructor UsernamePasswordMultiBinding(usernameVariable, passwordVariable, credentialsId), @Symbol("usernamePassword") L91) , .../impl/FileBinding.java (L44 FileBinding(variable, credentialsId), @Symbol("file") L82) , .../impl/StringBinding.java (L45, @Symbol("string") L60)

### Jenkins `credentials.xml`
- `UsernamePasswordCredentialsImpl`: `username`, `password` (Secret, 암호화 저장)
- `StringCredentialsImpl`: `secret` (Secret)
- `FileCredentialsImpl`: `fileName` (파일명, 비밀 아님), `secretBytes` (SecretBytes, 파일 내용 암호화 저장)
  - 근거: https://raw.githubusercontent.com/jenkinsci/plain-credentials-plugin/master/src/main/java/org/jenkinsci/plugins/plaincredentials/impl/FileCredentialsImpl.java (L75 `private final String fileName;`, L82 `private final SecretBytes secretBytes;`, L140-143 @DataBoundConstructor 파라미터 scope,id,description,file,fileName,secretBytes)
- `BasicSSHUserPrivateKey`: `username`, `passphrase` (Secret), `privateKeySource` > `DirectEntryPrivateKeySource` > `privateKey` (Secret)
- `CertificateCredentialsImpl`: `password` (Secret), `keyStoreSource` (키스토어 내용)
- 출처(플러그인 소스): https://github.com/jenkinsci/credentials-plugin/blob/master/src/main/java/com/cloudbees/plugins/credentials/impl/UsernamePasswordCredentialsImpl.java , https://github.com/jenkinsci/plain-credentials-plugin/blob/master/src/main/java/org/jenkinsci/plugins/plaincredentials/impl/StringCredentialsImpl.java , https://github.com/jenkinsci/plain-credentials-plugin/blob/master/src/main/java/org/jenkinsci/plugins/plaincredentials/impl/FileCredentialsImpl.java , https://github.com/jenkinsci/ssh-credentials-plugin/blob/master/src/main/java/com/cloudbees/jenkins/plugins/sshcredentials/impl/BasicSSHUserPrivateKey.java , https://github.com/jenkinsci/credentials-plugin/blob/master/src/main/java/com/cloudbees/plugins/credentials/impl/CertificateCredentialsImpl.java
- `GitLabApiTokenImpl`(gitlab-plugin): `apiToken` (Secret, 암호화 저장). 참고로 `apiToken`은 credentials/plain-credentials/ssh-credentials 코어 클래스가 아니라 gitlab-plugin 클래스 필드
  - 근거: https://raw.githubusercontent.com/jenkinsci/gitlab-plugin/master/src/main/java/com/dabsquared/gitlabjenkins/connection/GitLabApiTokenImpl.java (L14 `private Secret apiToken;`, L16-17 @DataBoundConstructor GitLabApiTokenImpl(scope, id, description, apiToken))
- 참고: 실제 XML에서는 Secret 값이 `{base64}` 형태 암호화 문자열로 저장됨. 페이로드 첫 바이트가 버전(1)이라 보통 `{AQAAABAA...}`로 시작 (평문 레거시 값은 `{...}` 없이 올 수도 있음)
  - 근거: https://raw.githubusercontent.com/jenkinsci/jenkins/master/core/src/main/java/hudson/util/Secret.java (L70 PAYLOAD_V1 = 1, L136-152 payload 구성 후 `"{" + Base64 + "}"` 반환, L175 `startsWith("{") && endsWith("}")`로 복호화 분기)

### `.circleci/config.yml`
- `jobs.<name>.environment.<VAR>` / `executors.<name>.environment.<VAR>`: 임의 시크릿 (평문 가능)
- `jobs.<name>.docker[].environment.<VAR>`: 컨테이너 환경변수 (평문 가능)
- `jobs.<name>.docker[].auth.username` / `.password`: 레지스트리 계정/패스워드 (평문 가능, 보통 `$DOCKERHUB_PASSWORD` 참조)
- `jobs.<name>.docker[].aws_auth.aws_access_key_id` / `.aws_secret_access_key`: ECR 인증 (평문 literal 가능, 문서에 명시)
- `jobs.<name>.docker[].aws_auth.oidc_role_arn`: OIDC 롤 ARN (비밀값 아님)
- `jobs.<name>.docker[].gcp_auth.oidc_service_account` / `.workload_identity_pool` / `.workload_identity_provider`: GCP Artifact Registry OIDC 인증 (비밀값 아님, 식별자)
  - 근거: https://raw.githubusercontent.com/CircleCI-Public/circleci-yaml-language-server/main/schema.json (L385-405 gcp_auth 정의, SchemaStore circleciconfig.json이 이 파일을 $ref)
- 출처: https://circleci.com/docs/reference/configuration-reference/

### `.travis.yml`
- `env.global[]` / `env[]` / `env.jobs[]`: 평문 `NAME=value` 가능 (예: CAMPFIRE_TOKEN)
- `env.global[].secure` / `env[].secure` / `env.jobs[].secure`: 암호화된 변수 (암호문, 참조 방식에 가까움)
- `notifications.<service>.rooms` (campfire): `subdomain:api_token@room_id` 형태 토큰 포함 (평문/`secure` 가능)
- `deploy.token` (alias `api_key`): GitHub OAuth 토큰 (releases provider, 평문/`secure` 가능)
- `deploy.password`: GitHub 패스워드 (releases provider, 평문/`secure` 가능)
- `deploy.username` (alias `user`): 계정명
- `deploy.access_key_id` / `deploy.secret_access_key` (s3 provider, 평문/`secure` 가능), `deploy.api_key` (heroku provider, 평문/`secure` 가능)
  - 근거: https://raw.githubusercontent.com/SchemaStore/schemastore/master/src/schemas/json/travis.json (L1810-1813 s3 access_key_id/secret_access_key = possiblySecretString, L1750 heroku api_key) , https://raw.githubusercontent.com/travis-ci/docs-travis-ci-com/master/user/deployment-v2/providers/s3.md (L133-138)
- 출처: https://docs.travis-ci.com/user/environment-variables/ , https://docs.travis-ci.com/user/encryption-keys/ , https://docs.travis-ci.com/user/deployment-v2/providers/releases/

### `bitbucket-pipelines.yml`
- `image.username` / `image.password`: 프라이빗 레지스트리 계정 (평문 가능, 문서는 `$VAR` 권장), step 및 `definitions.services.<name>.image`에서도 동일
- `image.aws.access-key` / `image.aws.secret-key`: ECR 인증 (평문 가능/변수 참조)
- `image.aws.oidc-role`: OIDC 롤 ARN (비밀값 아님)
- `definitions.services.<name>.variables.<VAR>` (예: DB 패스워드): 서비스 컨테이너 환경변수 (평문 가능)
  - 근거: https://api.bitbucket.org/schemas/pipelines-configuration (definitions.service.properties.variables, additionalProperties string, "Environment variables passed to the service container.")
- 최상위/step 레벨 `variables`는 스키마에 없음. custom pipeline의 `variables[]`는 `name`, `default`, `allowed-values`, `description`만 가능 (기본값 용도, 비밀값 key 아님)
- `definitions.services.<name>.image` / step `image`의 `username`, `password`, `aws.access-key`, `aws.secret-key`는 위에서 다룸. 추가로 `runtime.self-hosted.storage.aws.access-key` / `.secret-key`, `runtime.self-hosted.storage.gcp.key-file` (base64 키 파일 내용): self-hosted 러너 스토리지 인증 (평문 가능)
  - 근거: https://api.bitbucket.org/schemas/pipelines-configuration (step_base에 variables 없음, variables_item/pipeline_variables = name/default/allowed-values/description, storage_aws_auth, storage_gcp_auth)
- 출처: https://support.atlassian.com/bitbucket-cloud/docs/docker-image-options/

### `azure-pipelines.yml`
- `variables.<VAR>` (mapping): 평문 값 (평문 하드코딩 가능)
- `variables[].name` + `variables[].value`: 평문 값 (평문 가능), `readonly`는 보안 옵션
- `variables[].group`: variable group 참조 (참조 방식, 시크릿은 UI/Key Vault에 저장)
- `steps[].env.<VAR>` (script/bash/powershell): 시크릿 변수를 `$(SecretVar)`로 매핑 (참조 방식, 평문도 가능)
- 시크릿 변수는 UI/variable group/Key Vault 사용 권장 (문서 명시), 자동으로 env에 안 들어감
- 출처: https://learn.microsoft.com/en-us/azure/devops/pipelines/yaml-schema/variables , https://learn.microsoft.com/en-us/azure/devops/pipelines/process/set-secret-variables
- task별 `inputs` 중 비밀 성격 key (평문 가능): `FtpUpload@2` `password`, `SqlAzureDacpacDeployment@1` `SqlPassword`, `DecryptFile@1` `passphrase`, `AzureRmWebAppDeployment@4` `PublishProfilePassword`, `XamariniOS@1` `signingP12Password`, `ServiceFabricDeploy@1` `registryPassword`
  - 근거: https://raw.githubusercontent.com/microsoft/azure-pipelines-vscode/master/service-schema.json (FtpUpload@2 L11361 패턴/L11392 password, SqlAzureDacpacDeployment@1 L17357/SqlPassword, DecryptFile@1 L22204/passphrase L22219). 마지막 3개 task는 스키마의 inputs 키 이름만 확인, task 버전 접미사는 스키마 원문에서 재확인 권장

### `buildspec.yml`
- `env.variables.<KEY>`: 평문 환경변수 (평문 하드코딩 가능, 문서가 민감값 사용 비권장)
- `env.parameter-store.<KEY>`: SSM Parameter Store 파라미터 이름 (참조 방식)
- `env.secrets-manager.<KEY>`: `secret-id:json-key:version-stage:version-id` (참조 방식)
- `env.git-credential-helper`: yes/no (값 없음)
- 출처: https://docs.aws.amazon.com/codebuild/latest/userguide/build-spec-ref.html

### `cloudbuild.yaml`
- `steps[].env[]` / `options.env[]`: `KEY=value` 평문 (평문 가능)
- `steps[].secretEnv[]` / `options.secretEnv`: 시크릿 변수명 참조 (참조 방식)
- `availableSecrets.secretManager[].versionName` / `.env`: Secret Manager 버전 경로 참조 (참조 방식)
- `availableSecrets.inline[].kmsKeyName` / `.envMap`: KMS 키 경로 + base64 암호문 (envMap 값은 암호화된 값, 평문 아님)
- `secrets[].kmsKeyName` / `.secretEnv`: 구형 KMS 암호화 시크릿 (암호문 포함)
- `substitutions.<_VAR>`: 평문 값 (평문 가능)
- 출처: https://cloud.google.com/build/docs/build-config-file-schema

### `.drone.yml`
- `steps[].environment.<VAR>`: 평문 값 또는 `from_secret: <name>` (평문/참조 둘 다 가능)
- `steps[].environment.<VAR>.from_secret`: 시크릿 이름 참조 (참조 방식)
- `image_pull_secrets[]`: Docker config.json 형식 시크릿 이름 참조 (참조 방식, config.json 내 `auths.<registry>.auth`는 base64 자격증명)
- `kind: secret` 문서의 `data`: 암호화 문자열 (`drone encrypt` 결과), `name`
- `steps[].settings.<key>`: 플러그인별 임의 key의 map. 값은 평문 또는 `from_secret: <name>` (평문/참조 둘 다 가능)
  - 근거: https://raw.githubusercontent.com/drone/drone-yaml/master/yaml/container.go (L79 `Settings map[string]*Parameter`) , https://raw.githubusercontent.com/drone/drone-yaml/master/yaml/param.go (L21-23 Parameter{Value, Secret `from_secret`}) , https://raw.githubusercontent.com/SchemaStore/schemastore/master/src/schemas/json/drone.json (L720 settings: object)
- `kind: secret`의 `get.path` / `get.name`: 외부 시크릿 조회 경로/이름 (참조 방식)
  - 근거: https://raw.githubusercontent.com/drone/drone-yaml/master/yaml/secret.go (L32 `Get SecretGet`, L38-41 SecretGet{Path, Name}) , https://raw.githubusercontent.com/SchemaStore/schemastore/master/src/schemas/json/drone.json (L292-305 get.path/get.name required)
- 출처: https://docs.drone.io/yaml/docker/ , https://docs.drone.io/secret/encrypted/ , https://docs.drone.io/pipeline/docker/syntax/images/

## 클라우드 CLI 자격증명

### `~/.aws/credentials`
- `aws_access_key_id`: 액세스 키 ID (AKIA/ASIA 접두 20자 영숫자)
- `aws_secret_access_key`: 시크릿 액세스 키 (40자 base64 유사)
- `aws_session_token`: STS 임시 세션 토큰 (긴 base64 문자열)
- 참고: 위 3개만 "secret" 설정으로 credentials 파일 저장 대상. 프로필은 `[이름]` 섹션
- 출처: https://docs.aws.amazon.com/sdkref/latest/guide/file-format.html

### `~/.aws/config`
- `aws_access_key_id` / `aws_secret_access_key` / `aws_session_token`: config에도 넣을 수 있음(권장은 credentials). 같은 프로필이면 credentials 값이 우선
- `credential_process`: 자격증명을 출력하는 외부 명령 문자열(명령줄에 비밀값이 박힐 수 있음). 명령은 stdout에 JSON을 출력: `Version`(정수 1, 필수), `AccessKeyId`, `SecretAccessKey`(비밀), `SessionToken`(비밀, 선택), `Expiration`(ISO8601, 선택), `AccountId`(선택)
  - 근거: https://github.com/boto/botocore/blob/develop/botocore/credentials.py (ProcessProvider, L1118-1140: Version != 1 이면 오류, AccessKeyId/SecretAccessKey 필수, SessionToken/Expiration 선택)
- `sso_session`, `sso_account_id`, `sso_role_name`, `sso_region`, `sso_start_url`, `sso_registration_scopes`: 비밀값 아님(식별자/URL). 토큰은 config가 아니라 `~/.aws/sso/cache/<sha1>.json`에 저장(파일명은 sso_session 이름, 없으면 start URL의 SHA-1 hex). 캐시 JSON에 `accessToken`(비밀), `expiresAt` 등
  - 근거: https://github.com/boto/botocore/blob/develop/botocore/credentials.py (SSOProvider._SSO_TOKEN_CACHE_DIR = ~/.aws/sso/cache, L2369-2370), https://github.com/boto/botocore/blob/develop/botocore/utils.py (SSOTokenFetcher/JSONFileCache 키 생성 `_generate_cache_key`: session_name 있으면 그것, 없으면 start_url을 sha1, L3416-3420; 'accessToken', 'expiresAt' 검사 L3437).
- `web_identity_token_file`: 웹 아이덴티티 토큰 파일 경로(값 자체는 경로)
- `role_arn`, `source_profile`, `external_id`, `mfa_serial`, `credential_source`: 민감 메타데이터(비밀값 아님, external_id는 준비밀)
- 출처: https://docs.aws.amazon.com/sdkref/latest/guide/file-format.html , https://docs.aws.amazon.com/sdkref/latest/guide/settings-reference.html

### GCP 서비스 계정 키 JSON
- `type`: 고정값 `service_account` (비밀 아님)
- `project_id`: 프로젝트 ID (비밀 아님)
- `private_key_id`: 키 ID (식별자, 단독으로는 비밀 아님)
- `private_key`: RSA 개인키 (`-----BEGIN PRIVATE KEY-----` PEM, `\n` 이스케이프) 핵심 비밀값
- `client_email`: 서비스 계정 이메일 (비밀 아님)
- `client_id`: 숫자 ID (비밀 아님)
- `auth_uri`, `token_uri`, `auth_provider_x509_cert_url`, `client_x509_cert_url`: URL (비밀 아님)
- `universe_domain`: 선택. 기본값 `googleapis.com`. 비밀 아님
  - 근거: https://github.com/googleapis/google-auth-library-python/blob/main/google/oauth2/service_account.py (from_service_account_info, L222-224: info.get("universe_domain", DEFAULT_UNIVERSE_DOMAIN))
- 출처: https://google.aip.dev/auth/4112 , https://cloud.google.com/iam/docs/reference/rest/v1/projects.serviceAccounts.keys

### `application_default_credentials.json`
경로: Linux/macOS `$HOME/.config/gcloud/application_default_credentials.json`, Windows `%APPDATA%\gcloud\...`
- (authorized_user) `type`: 고정값 `authorized_user`
- (authorized_user) `client_id`: OAuth 클라이언트 ID (`*.apps.googleusercontent.com`)
- (authorized_user) `client_secret`: OAuth 클라이언트 시크릿 (`GOCSPX-` 형태 예시는 rclone 문서 기준)
- (authorized_user) `refresh_token`: OAuth 리프레시 토큰 (핵심 비밀값)
- (authorized_user) `quota_project_id`: 프로젝트 ID (비밀 아님)
- (authorized_user) `account`(선택, 기본 빈 문자열), `universe_domain`(선택, 없으면 기본값): 비밀 아님. 또한 `rapt_token`(재인증 토큰, 비밀 취급), `token`, `expiry`, `scopes`, `trust_boundary`도 파싱됨
  - 근거: https://github.com/googleapis/google-auth-library-python/blob/main/google/oauth2/credentials.py (from_authorized_user_info, L473-499: info.get("account", ""), info.get("universe_domain"), rapt_token, token, expiry, scopes, trust_boundary)
- (external_account) `type`=`external_account`, `audience`, `subject_token_type`, `token_url`, `service_account_impersonation_url`, `service_account_impersonation.token_lifetime_seconds`: 비밀 아님
- (external_account) `credential_source.file`: 토큰 파일 경로
- (external_account) `credential_source.url`, `credential_source.headers`, `credential_source.format.type`, `credential_source.format.subject_token_field_name`: 헤더에 인증값이 들어갈 수 있음
- (external_account) `credential_source.executable.command`, `.timeout_millis`, `.output_file`: 명령 경로, 캐시 파일 경로
- (external_account) `credential_source.environment_id`, `region_url`, `regional_cred_verification_url`, `imdsv2_session_token_url`: AWS 소스용, 비밀 아님
- (external_account) `client_id`, `client_secret`: 선택. STS 토큰 교환 시 클라이언트 인증(Basic auth)용, `client_secret`은 비밀. `workforce_pool_user_project`: 워크포스 풀 사용자용 청구 프로젝트 ID, 비밀 아님. 그 외 `token_info_url`, `quota_project_id`, `universe_domain`, `trust_boundary`도 파싱됨
  - 근거: https://github.com/googleapis/google-auth-library-python/blob/main/google/auth/external_account.py (from_info, L671-690)
- `external_account_authorized_user`: `audience`, `refresh_token`(비밀), `token_url`, `token_info_url`, `client_id`, `client_secret`(비밀), `token`(비밀, 선택), `expiry`, `revoke_url`, `quota_project_id`, `scopes`, `universe_domain`, `trust_boundary`
- `impersonated_service_account`: `source_credentials`(중첩 객체, `type`이 `authorized_user`/`service_account`/`external_account_authorized_user`이면 해당 타입의 필드를 그대로 포함하므로 refresh_token/private_key 등 비밀이 중첩됨), `service_account_impersonation_url`(필수, `.../serviceAccounts/<대상>:generateAccessToken`), `delegates`, `quota_project_id`, `scopes`, `trust_boundary`
- `service_account`: 서비스 계정 키 JSON과 동일 필드(`private_key` 등)
- `gdch_service_account`: 이 라이브러리가 허용하는 별도 타입(필드 미조사, 이 연구 범위 밖)
  - 근거: https://github.com/googleapis/google-auth-library-python/blob/main/google/auth/_default.py (type 분기 L39-51, L257-290), .../google/auth/external_account_authorized_user.py (from_info, L412-432), .../google/auth/impersonated_credentials.py (from_impersonated_service_account_info, L489-530)
- 출처: https://google.aip.dev/auth/4113 , https://google.aip.dev/auth/4117 , https://cloud.google.com/docs/authentication/application-default-credentials

### `~/.azure/`
기본 위치 `$AZURE_CONFIG_DIR`(기본 `$HOME/.azure`). Linux/macOS는 평문, Windows는 암호화(`.bin`).
- `msal_token_cache.json` (CLI 2.30+): MSAL 캐시. 섹션 `AccessToken`, `RefreshToken`, `IdToken`, `Account`, `AppMetadata`. 비밀값은 각 엔트리의 `secret` (액세스 토큰 JWT, 리프레시 토큰). 엔트리 키 형식 `<home_account_id>-<environment>-accesstoken-<client_id>-<realm>-<target>`
- `service_principal_entries.json`: 서비스 주체 목록. 키 `client_id`, `tenant`, `client_secret`(비밀), `certificate`(PEM 파일 경로), `use_cert_sn_issuer`, `client_assertion`(페더레이션 JWT, 비밀). 한 엔트리에 secret/certificate/assertion 중 하나만 존재
- `azureProfile.json`: 구독/사용자 목록(`subscriptions[].id`, `tenantId`, `user.name` 등). 비밀번호/토큰 없음
- `accessTokens.json` (CLI 2.30 미만, ADAL, 현재 미생성): 사용자 항목 `accessToken`, `refreshToken`(비밀), `tokenType`, `expiresIn`, `expiresOn`, `resource`, `identityProvider`, `userId`, `isMRRT`, `_clientId`, `_authority`. 서비스 주체 항목: `servicePrincipalId`, `servicePrincipalTenant`, 그리고 비밀번호 인증이면 `accessToken` 필드에 클라이언트 시크릿 평문 저장(비밀), 인증서 인증이면 `certificateFile`(경로), `thumbprint`, 선택 `useCertSNIssuerAuth`
  - 근거: https://github.com/Azure/azure-cli/blob/azure-cli-2.29.0/src/azure-cli-core/azure/cli/core/_profile.py (상수 L49-60, ServicePrincipalAuth.get_entry_to_persist L1252-1263)
- `msal_http_cache.bin`: MSAL HTTP 캐시(테넌트/인스턴스 디스커버리 응답 등). pickle 형식 바이너리. MSAL 문서상 토큰과 PII를 포함하지 않으므로 비밀 아님
  - 근거: https://github.com/Azure/azure-cli/blob/dev/src/azure-cli-core/azure/cli/core/auth/identity.py (L86 파일명, L135-138 BinaryCache), .../auth/binary_cache.py (pickle.load/dump), https://github.com/AzureAD/microsoft-authentication-library-for-python/blob/dev/msal/application.py (L628-629: "will contain no tokens nor Personally Identifiable Information")
- `config` (INI): 대부분 비밀 아님. `[storage]` 섹션의 `key`(스토리지 계정 키, 비밀), `sas_token`(비밀), `connection_string`(AccountKey 포함 시 비밀)에 비밀을 저장할 수 있음. 그 외 `account`, `account_url`, `service_endpoint`, `auth_mode`는 비밀 아님
  - 근거: https://github.com/Azure/azure-cli/blob/dev/src/azure-cli/azure/cli/command_modules/storage/_validators.py (L153-202, get_config_value(cmd, 'storage', 'key'/'sas_token'/'connection_string'/'account'/'account_url'/'service_endpoint'/'auth_mode'))
- 출처: https://learn.microsoft.com/en-us/cli/azure/msal-based-azure-cli , https://raw.githubusercontent.com/Azure/azure-cli/dev/src/azure-cli-core/azure/cli/core/auth/identity.py , https://raw.githubusercontent.com/Azure/azure-cli/dev/src/azure-cli-core/azure/cli/core/auth/persistence.py , https://mikhail.io/2019/07/how-azure-cli-manages-access-tokens/ , https://learn.microsoft.com/en-us/cli/azure/azure-cli-configuration

### `~/.oci/config`
- `user`: 사용자 OCID (비밀 아님)
- `fingerprint`: 공개키 지문 (비밀 아님)
- `key_file`: 개인키 PEM 파일 경로 (경로, 키 자체는 별도 파일)
- `pass_phrase`: 개인키 암호문구 (비밀, 문서상 deprecated)
- `tenancy`: 테넌시 OCID (비밀 아님)
- `region`: 리전 (비밀 아님)
- `security_token_file`: 세션 토큰 파일 경로 (토큰 자체는 해당 파일)
- 출처: https://docs.oracle.com/en-us/iaas/Content/API/Concepts/sdkconfig.htm

### `~/.s3cfg`
- `access_key`: AWS/S3 액세스 키 ID
- `secret_key`: 시크릿 키 (비밀)
- `access_token`: 세션 토큰 (비밀)
- `gpg_passphrase`: `--encrypt`용 GPG 암호문구 (비밀)
- 참고: 값이 `$VAR`로 시작하면 환경변수 참조. 소스는 위 3개를 디버그 로그에서 마스킹
- 출처: https://raw.githubusercontent.com/s3tools/s3cmd/master/S3/Config.py , https://raw.githubusercontent.com/s3tools/s3cmd/master/s3cmd.1

### `~/.boto`
- `Credentials.aws_access_key_id`: AWS 액세스 키 ID
- `Credentials.aws_secret_access_key`: AWS 시크릿 키 (비밀)
- `Credentials.aws_security_token`: 세션 토큰 (boto2 문서의 프로필 예시) (비밀)
- `Credentials.gs_access_key_id`: GCS HMAC 액세스 ID
- `Credentials.gs_secret_access_key`: GCS HMAC 시크릿 (비밀)
- `Credentials.gs_oauth2_refresh_token`: OAuth2 리프레시 토큰 (비밀)
- `Credentials.gs_service_key_file`: 서비스 계정 키 파일 경로, `gs_service_client_id`: 서비스 계정 ID
- `Credentials.gs_service_key_file_password`: 서비스 키 파일(P12) 암호 (비밀)
- `Credentials.gs_external_account_file`, `gs_external_account_authorized_user_file`: 외부 계정 JSON 경로
- `Boto.proxy_pass`: 프록시 비밀번호 (비밀)
- `OAuth2.client_secret`: OAuth2 클라이언트 시크릿 (비밀)
- 출처: https://cloud.google.com/storage/docs/boto-gsutil , https://boto.readthedocs.io/en/latest/boto_config_tut.html , https://raw.githubusercontent.com/GoogleCloudPlatform/gsutil/master/gslib/utils/boto_util.py

### `rclone.conf`
- 공통: `pass` 류 비밀번호는 `rclone obscure`로 난독화(암호화 후 base64)되어 저장됨. 보안 암호화가 아니며 rclone이 복호화 가능. 액세스 토큰 등은 난독화되지 않고 평문 저장
- (s3) `access_key_id`, `secret_access_key`, `session_token`, `sse_customer_key`, `sse_customer_key_base64`, `sse_customer_key_md5`
- (sftp) `pass` (obscure), `key_pem` (개인키 PEM, `\n` 구분 한 줄), `key_file` (개인키 경로), `key_file_pass` (obscure)
- (drive) `client_secret`, `token` (JSON: access_token, refresh_token, expiry), `service_account_file` (경로), `service_account_credentials` (키 JSON 본문)
- (webdav) `pass` (obscure), `bearer_token`, `bearer_token_command`
- 출처: https://rclone.org/commands/rclone_obscure/ , https://rclone.org/s3/ , https://rclone.org/sftp/ , https://rclone.org/drive/ , https://rclone.org/webdav/

### `~/.netrc`
- `machine`: 호스트 이름 (비밀 아님). `default`는 모든 호스트 매칭
- `login`: 사용자명
- `password`: 비밀번호/토큰 (비밀, 공백 포함 시 따옴표는 curl 7.84.0+)
- `account`: ftp 표준 보조 비밀번호 토큰. curl은 `account` 키워드를 어휘 분석에서 인식하지만 값은 사용하지 않음(machine, login, password만 사용). curl 문서도 이 셋만 사용한다고 명시
  - 근거: https://github.com/curl/curl/blob/master/lib/netrc.c (L294-296 NETRC_TOK_ACCOUNT), https://raw.githubusercontent.com/curl/curl/master/docs/libcurl/opts/CURLOPT_NETRC.md ("Only machine name, username and password are taken into account")
- `macdef`: 매크로 정의, curl은 건너뜀 (값 자체는 비밀 아님)
- 출처: https://everything.curl.dev/usingcurl/netrc.html

### `~/.git-credentials`
- 형식: 한 줄에 URL 하나, `https://user:pass@example.com` (평문, 주석/빈 줄 불허)
- `user`: 사용자명 / `pass`: 비밀번호 또는 PAT 등 토큰 (비밀)
- 파일 위치: `~/.git-credentials`, `$XDG_CONFIG_HOME/git/credentials` (기본 `~/.config/git/credentials`)
- 출처: https://git-scm.com/docs/git-credential-store

### `~/.vault-token`
- 내용: Vault CLI 기본(내부) token helper가 저장한 토큰 단일 값. 쓸 때 개행 없이 그대로 기록(권한 0600), 읽을 때 `strings.TrimSpace`로 앞뒤 공백/개행 제거. 파일 경로는 `<홈>/.vault-token`
  - 근거: https://github.com/hashicorp/vault/blob/main/api/tokenhelper/helper_internal.go (L38 경로, L62 TrimSpace, L71-78 0o600 쓰기). 참고: command/token/helper_internal.go는 현재 main에 없고 api/tokenhelper/로 이동됨
- 접두사 (Vault 1.10+): 서비스 `hvs.<random>`, 배치 `hvb.<random>`, 복구 `hvr.<random>` (접두사 뒤 24자 이상 랜덤)
- 구버전 접두사: `s.<random>`, `b.<random>`, `r.<random>`
- 예시 형태: `hvs.CvmS4c0DPTvHv5eJgXWMJg9r`. 문서는 토큰 구조가 비공개이며 변경될 수 있다고 명시
- 출처: https://developer.hashicorp.com/vault/docs/concepts/tokens , https://developer.hashicorp.com/vault/docs/commands/token-helper

## 패키지 레지스트리 / 모니터링

### `~/.npmrc`
- `//<registry-host>/[path/]:_authToken`: 레지스트리 인증 토큰 (문자열 토큰)
- `//<registry-host>/:_auth`: base64 인증 문자열 (base64(user:pass))
- `//<registry-host>/:_password`: 레지스트리 비밀번호 (base64 인코딩 값)
- `//<registry-host>/:username`: 사용자명 (비밀값 아님, 짝으로 등장)
- `//<registry-host>/:keyfile`: 클라이언트 개인키 파일 경로 (경로)
- `//<registry-host>/:certfile`: 클라이언트 인증서 파일 경로 (경로, 비밀 아님)
- 참고: `_auth/_authToken/username/_password/certfile/keyfile`은 반드시 레지스트리 스코프(`//host/:`)가 붙는다. `email`, `cafile`도 같은 스코프 키(비밀 아님).
- 출처: https://raw.githubusercontent.com/npm/cli/latest/docs/lib/content/configuring-npm/npmrc.md

### `.yarnrc.yml`
- `npmAuthToken`: 레지스트리 인증 토큰 (문자열)
- `npmAuthIdent`: 인증 자격증명 (`username:password` 형태)
- `npmRegistries.<registry-url>.npmAuthToken`: 레지스트리별 인증 토큰 (문자열, SECRET)
  - 근거: https://raw.githubusercontent.com/yarnpkg/berry/master/packages/plugin-npm/sources/index.ts (authSettings 정의 L35-L50대, npmRegistries valueDefinition이 ...authSettings 포함 L141-L150대), https://raw.githubusercontent.com/yarnpkg/berry/master/packages/docusaurus/static/configuration/yarnrc.json (npmRegistries 항목)
- `npmRegistries.<registry-url>.npmAuthIdent`: 레지스트리별 인증 자격증명 (`username:password` 형태, 문자열, SECRET)
  - 근거: 위와 동일 (index.ts L41-L45에서 npmAuthIdent는 type SECRET)
- `npmScopes.<scope>.npmAuthToken`: 스코프별 인증 토큰 (문자열, SECRET)
  - 근거: https://raw.githubusercontent.com/yarnpkg/berry/master/packages/plugin-npm/sources/index.ts (npmScopes valueDefinition이 ...authSettings 포함 L127-L138대)
- `npmScopes.<scope>.npmAuthIdent`: 스코프별 인증 자격증명 (`username:password` 형태, 문자열, SECRET)
  - 근거: 위와 동일
- `httpProxy` / `httpsProxy`: 프록시 URL, `user:pass@` 포함 가능 (URL)
- `httpsKeyFilePath`: 클라이언트 개인키 파일 경로 (경로)
- 출처: https://yarnpkg.com/configuration/yarnrc

### `~/.pypirc`
- `[<index-name>] password`: 업로드 비밀번호 또는 API 토큰 (토큰은 `pypi-` 접두 문자열)
- `[<index-name>] username`: 사용자명 (토큰 사용 시 `__token__`)
- `[<index-name>] repository`: 저장소 URL (비밀 아님)
- 출처: https://packaging.python.org/en/latest/specifications/pypirc/

### `pip.conf`
- `global.index-url`: `https://user:pass@host/simple` 형태 URL (토큰을 user로 쓰기도 함)
- `global.extra-index-url`: 위와 동일 (URL 내 자격증명)
- `global.client-cert`: 클라이언트 인증서+개인키 PEM 경로 (경로)
- `global.cert`: CA 번들 경로 (경로, 비밀 아님)
- `global.proxy`: 프록시 URL, `user:pass@` 포함 가능 (URL)
- 출처: https://pip.pypa.io/en/stable/topics/authentication/ , https://pip.pypa.io/en/stable/cli/pip/

### `~/.m2/settings.xml`
- `settings/servers/server/password`: 서버 비밀번호 (평문 또는 `{...}` 암호화 문자열)
- `settings/servers/server/passphrase`: 개인키 passphrase (문자열)
- `settings/servers/server/privateKey`: 개인키 파일 경로 (경로)
- `settings/servers/server/username`: 사용자명
- `settings/proxies/proxy/password`: 프록시 비밀번호 (문자열)
- `settings/proxies/proxy/username`: 프록시 사용자명
- 출처: https://maven.apache.org/settings.html

### `gradle.properties`
- `signing.password`: 서명 키 비밀번호 (문자열)
- `signing.secretKeyRingFile`: 비밀키링 파일 경로 (경로)
- `signing.keyId`: 키 ID (식별자, 비밀 아님)
- `signing.gnupg.passphrase`: GnuPG passphrase (문자열)
- `signingKey` (사용자 정의 프로퍼티): ascii-armored 비밀키 전문 (문자열). 공식 예제에서 `findProperty("signingKey")`로 읽어 `useInMemoryPgpKeys(signingKey, signingPassword)`에 전달하며, 보통 환경변수 `ORG_GRADLE_PROJECT_signingKey`로 주입
- `signingPassword` (사용자 정의 프로퍼티): in-memory 키의 비밀번호 (문자열, 환경변수 `ORG_GRADLE_PROJECT_signingPassword`)
- `signingKeyId` (사용자 정의 프로퍼티): 서브키 사용 시 키 ID (식별자, 비밀 아님, 환경변수 `ORG_GRADLE_PROJECT_signingKeyId`)
  - 근거: https://raw.githubusercontent.com/gradle/gradle/master/platforms/documentation/docs/src/docs/userguide/reference/core-plugins/signing_plugin.adoc (L60-L80), https://raw.githubusercontent.com/gradle/gradle/master/platforms/documentation/docs/src/snippets/reference/dependency-management/publishing/in-memory/groovy/build.gradle (L11-L15), .../in-memory-subkey/groovy/build.gradle (L11-L16)
- `systemProp.http.proxyPassword` / `systemProp.https.proxyPassword`: 프록시 비밀번호 (문자열)
- `systemProp.http.proxyUser` / `systemProp.https.proxyUser`: 프록시 사용자명
- `gradle.wrapperPassword`: wrapper 배포본 다운로드 비밀번호 (문자열)
- `systemProp.gradle.wrapperUser`: wrapper 사용자명
- 참고: 저장소 자격증명은 고정 키가 없고 사용자 정의 프로퍼티(예: `myRepoPassword`)를 쓴다.
- 출처: https://docs.gradle.org/current/userguide/signing_plugin.html , https://docs.gradle.org/current/userguide/networking.html , https://docs.gradle.org/current/userguide/build_environment.html

### `NuGet.config`
- `packageSourceCredentials/<source>/add[key=Password]`: 암호화된 비밀번호 (Windows DPAPI 암호화 문자열)
- `packageSourceCredentials/<source>/add[key=ClearTextPassword]`: 평문 비밀번호/PAT (문자열)
- `packageSourceCredentials/<source>/add[key=Username]`: 사용자명
- `packageSourceCredentials/<source>/add[key=ValidAuthenticationTypes]`: 인증 방식 목록 (비밀 아님)
- `apikeys/add[key=<source-url>]`: push용 API 키 (암호화 문자열)
- `config/add[key=http_proxy]`: `http://user:pass@host` 형태 가능 (URL)
- `config/add[key=http_proxy.password]`: 프록시 비밀번호 (암호화 문자열)
- `clientCertificates/fileCert@password` / `@clearTextPassword`: 인증서 비밀번호 (문자열)
- 출처: https://learn.microsoft.com/en-us/nuget/reference/nuget-config-file

### Composer `auth.json`
- `http-basic.<host>.username` / `.password`: 사용자명, 비밀번호 또는 토큰 (문자열)
- `github-oauth.<host>`: GitHub 토큰 (문자열)
- `gitlab-oauth.<host>`: GitLab OAuth 토큰 (문자열)
- `gitlab-token.<host>`: GitLab 개인 액세스 토큰 (문자열)
- `bitbucket-oauth.<host>.consumer-key` / `.consumer-secret`: Bitbucket OAuth 키/시크릿 (문자열)
- `bearer.<host>`: Bearer 토큰 (문자열)
- `forgejo-token.<host>.username` / `.token`: Forgejo 사용자명, 액세스 토큰 (문자열; 둘 다 required)
  - 근거: https://raw.githubusercontent.com/composer/composer/main/res/composer-schema.json (L890-L906), https://raw.githubusercontent.com/composer/composer/main/doc/articles/authentication-for-private-packages.md (L522-L560), https://raw.githubusercontent.com/composer/composer/main/src/Composer/IO/BaseIO.php (L122, L164)
- `custom-headers.<host>[]`: `API-TOKEN: ...` 형태 헤더 문자열
- 출처: https://getcomposer.org/doc/articles/authentication-for-private-packages.md

### `~/.gem/credentials`
- `:rubygems_api_key`: RubyGems.org 기본 API 키 (YAML 심볼 키, 문자열). 로드 시 내부적으로 `:rubygems`로 이름이 바뀜
  - 근거: https://raw.githubusercontent.com/rubygems/rubygems/master/lib/rubygems/config_file.rb (load_api_keys L381-L395, rubygems_api_key L400-L430), https://raw.githubusercontent.com/rubygems/rubygems/master/lib/rubygems/gemcutter_utilities.rb (api_key L46-L60, set_api_key L282-L287)
- `:<name>` 또는 `<host-url>` 호스트별 API 키: 비기본 호스트 키는 `set_api_key(host, key)`가 `normalize_credentials_key(host)` 이름으로 credentials 파일에 저장 (예: `https://gems.example.com: <key>`). `gem push --key NAME`의 NAME은 이 키 이름
  - 근거: https://raw.githubusercontent.com/rubygems/rubygems/master/lib/rubygems/config_file.rb (set_api_key L481-L503, normalize_credentials_key L772), https://raw.githubusercontent.com/rubygems/rubygems/master/lib/rubygems/gemcutter_utilities.rb (api_key 우선순위 L46-L60: GEM_HOST_API_KEY, --key, 호스트별 키, :rubygems_api_key)
- 참고: `GEM_HOST_API_KEY` 환경변수, `--key KEYNAME` 옵션, `~/.gem/credentials` 순으로 해석됨.
- 출처: https://guides.rubygems.org/command-reference/

### `prometheus.yml`
- `basic_auth.password`: 비밀번호 (문자열)
- `basic_auth.password_file`: 비밀번호 파일 경로
- `authorization.credentials`: Authorization 헤더 토큰 (문자열)
- `authorization.credentials_file`: 토큰 파일 경로
- `oauth2.client_secret`: OAuth2 클라이언트 시크릿 (문자열)
- `oauth2.client_secret_file`: 시크릿 파일 경로
- `oauth2.client_certificate_key`: JWT 서명용 비밀키 (문자열)
- `oauth2.client_certificate_key_file`: 위 키 파일 경로
- `oauth2.endpoint_params.password`: password grant용 비밀번호 (예시 문서에 등장)
- `tls_config.key`: TLS 개인키 (PEM 문자열)
- `tls_config.key_file`: TLS 개인키 파일 경로
- `proxy_connect_header.<name>`: 프록시 CONNECT 헤더 값 (secret 타입)
- `bearer_token` / `bearer_token_file`: HTTPClientConfig의 deprecated 필드(`authorization`으로 대체 권장). 소스에 yaml 태그 `bearer_token`(Secret), `bearer_token_file` 존재
  - 근거: https://github.com/prometheus/common/blob/main/config/http_config.go (L338-343 주석 "Deprecated in favour of Authorization", L340 `yaml:"bearer_token,omitempty"`, L343 `yaml:"bearer_token_file,omitempty"`)
- `remote_write[].basic_auth` / `authorization` / `oauth2`: 위와 동일 구조
- `remote_write[].sigv4.secret_key`: AWS 시크릿 키 (문자열)
- `remote_write[].azuread.oauth.client_secret` (OAuthConfig: `client_id`, `client_secret`, `tenant_id`), `remote_write[].azuread.certificate.certificate_password`
  - 근거: https://github.com/prometheus/prometheus/blob/main/storage/remote/azuread/azuread.go (L84-93 OAuthConfig, L89 `ClientSecret config_util.Secret yaml:"client_secret,omitempty"`, L118 `certificate_password`, L134 `oauth`, L140 `certificate`)
- `ec2_sd_configs/lightsail_sd_configs[].secret_key`: AWS 시크릿 키 (문자열)
- `azure_sd_configs[].client_secret`: Azure 클라이언트 시크릿 (문자열)
- `openstack_sd_configs[].password` / `.application_credential_secret`: 비밀번호/시크릿 (문자열)
- `ovhcloud_sd_configs[].application_secret` / `.consumer_key`: OVH 시크릿 (문자열)
- 출처: https://raw.githubusercontent.com/prometheus/prometheus/main/docs/configuration/configuration.md

### `alertmanager.yml`
- `global.smtp_auth_password` / `smtp_auth_password_file`: SMTP 비밀번호 (문자열/경로)
- `global.smtp_auth_secret` / `smtp_auth_secret_file`: CRAM-MD5 시크릿
- `global.slack_api_url` / `slack_api_url_file`: Slack 웹훅 URL
- `global.slack_app_token` / `slack_app_token_file`: Slack 앱 토큰
- `global.victorops_api_key` / `_file`: VictorOps API 키
- `global.opsgenie_api_key` / `_file`: Opsgenie API 키
- `global.rocketchat_token` / `rocketchat_token_id` (및 `_file`): Rocket.Chat 토큰
- `global.wechat_api_secret` / `_file`: WeChat API 시크릿
- `global.telegram_bot_token` / `_file`: Telegram 봇 토큰
- `global.mattermost_webhook_url` / `_file`: Mattermost 웹훅 URL
- `receivers[].email_configs[].auth_password` / `auth_secret` (및 `_file`): SMTP 자격증명
- `receivers[].slack_configs[].api_url` / `app_token` (및 `_file`): Slack 웹훅 URL/토큰
- `receivers[].pagerduty_configs[].routing_key` / `service_key` (및 `_file`): PagerDuty 키
- `receivers[].opsgenie_configs[].api_key` / `api_key_file`: Opsgenie 키
- `receivers[].victorops_configs[].api_key` / `api_key_file`: VictorOps 키
- `receivers[].pushover_configs[].user_key` / `token` (및 `_file`): Pushover 키/토큰
- `receivers[].rocketchat_configs[].token` / `token_id` (및 `_file`)
- `receivers[].telegram_configs[].bot_token` / `bot_token_file`: Telegram 토큰
- `receivers[].wechat_configs[].api_secret`: WeChat 시크릿 (`api_secret_file`로 파일 지정도 가능)
  - 근거: https://github.com/prometheus/alertmanager/blob/main/notify/wechat/config.go (L39 WechatConfig, L44 `yaml:"api_secret,omitempty"`, L45 `yaml:"api_secret_file,omitempty"`; config/notifiers.go는 main에서 이동되어 404)
- `receivers[].discord_configs[].webhook_url` / `_file`: Discord 웹훅 URL
- `receivers[].mattermost_configs[].webhook_url` / `_file`
- `receivers[].msteams_configs[].webhook_url` / `msteamsv2_configs[].webhook_url` / `_file`: Teams 웹훅 URL
- `receivers[].webhook_configs[].url` / `url_file`: 웹훅 URL (토큰 포함 가능)
- `receivers[].sns_configs[].sigv4.secret_key`: AWS 시크릿 키
- `receivers[].*.http_config.basic_auth.password` / `.authorization.credentials` / `.oauth2.client_secret` (및 `_file`) / `.tls_config.key_file` / `.proxy_connect_header`
- 출처: https://raw.githubusercontent.com/prometheus/alertmanager/main/docs/configuration.md

### `grafana.ini`
- `[security] admin_password`: 관리자 비밀번호 (문자열)
- `[security] secret_key`: 서명/암호화 키 (문자열)
- `[database] password`: DB 비밀번호 (문자열)
- `[database] url`: `mysql://user:secret@host/db` 형태 (URL)
- `[database] client_key_path`: DB TLS 클라이언트 키 경로
- `[remote_cache] connstr`: redis 등 연결 문자열 (비밀번호 포함 가능)
- `[smtp] password` / `user`: SMTP 자격증명
- `[smtp] key_file`: TLS 키 경로
- `[auth.github|gitlab|google|azuread|okta|generic_oauth|grafananet|grafana_com] client_secret`: OAuth 시크릿 (문자열)
- `[auth.*] tls_client_key`: TLS 클라이언트 키 경로
- `[auth.jwt] key_file` / `key_value` / `jwk_set_bearer_token_file`: JWT 키/경로
- `[server] cert_key` / `cert_pass`: HTTPS 개인키 경로/비밀번호
- `[analytics] rudderstack_write_key` / `posthog_token`: 분석 키
- `[snapshots] external_snapshot_token`: 스냅샷 토큰
- `[unified_alerting] ha_redis_password` / `ha_redis_sentinel_password`: Redis 비밀번호
- `[external_image_storage.webdav] password` (같은 섹션의 `url`, `username`, `public_url`과 함께 사용; 기본값 빈 값)
  - 근거: https://github.com/grafana/grafana/blob/main/conf/defaults.ini (L2264-2268: url, username, password, public_url)
- `[log.frontend] api_key`: Grafana Faro 커스텀 엔드포인트용 API 키 (Sentry 아님)
  - 근거: https://github.com/grafana/grafana/blob/main/conf/defaults.ini (L1463 [log.frontend], L1470-1471 "API Key for Grafana Faro custom endpoint" `api_key =`)
- `[azure] user_identity_client_secret`: Azure 시크릿
- `ldap.toml bind_password`: LDAP 바인드 비밀번호 (별도 파일 ldap.toml)
- 출처: https://raw.githubusercontent.com/grafana/grafana/main/conf/defaults.ini , https://raw.githubusercontent.com/grafana/grafana/main/conf/ldap.toml

### `datadog.yaml`
- `api_key`: Datadog API 키 (32자 hex 문자열)
- `app_key`: Application 키 (문자열)
- `proxy.https` / `proxy.http`: `http://<USERNAME>:<PASSWORD>@host:port` 형태 URL
- `apm_config.additional_endpoints`, `process_config.additional_endpoints`: 맵 구조 `{엔드포인트 URL: [API 키, ...]}` (듀얼 쉬핑, 환경변수 `DD_APM_ADDITIONAL_ENDPOINTS`는 JSON 객체). 예: `"https://trace.agent.datadoghq.com": [apikey2, apikey3]`
  - 근거: https://github.com/DataDog/datadog-agent/blob/main/pkg/config/example/datadog-agent_linux.yaml.example (L2124-2134; config_template.yaml은 이동되어 해당 파일로 대체됨)
- `secret_backend_command`: 비밀 조회 명령 경로 (비밀 아님, 참고)
- 참고: 출처 템플릿은 7.50.x 기준이며 현재 main은 OS/바이너리별로 분리됨.
- 출처: https://raw.githubusercontent.com/DataDog/datadog-agent/7.50.x/pkg/config/config_template.yaml

### `newrelic.yml`
- `license_key`: 라이선스 키 (40자 문자열)
- `proxy_user` / `proxy_password` (Java 에이전트), `proxy_user` / `proxy_pass` (Ruby 에이전트): 프록시 자격증명
- 출처: https://raw.githubusercontent.com/newrelic/newrelic-java-agent/main/newrelic-agent/src/main/resources/newrelic.yml , https://raw.githubusercontent.com/newrelic/newrelic-ruby-agent/dev/newrelic.yml

### `filebeat.yml`
- `output.elasticsearch.password` / `username`: 자격증명
- `output.elasticsearch.api_key`: `id:api_key` 형태 키
- `output.elasticsearch.proxy_url`: `user:pass@` 포함 가능 (URL)
- `output.elasticsearch.headers`: 인증 헤더 포함 가능
- `output.elasticsearch.ssl.key` / `ssl.key_passphrase`: 개인키 경로, passphrase
- `cloud.auth`: `elastic:<password>` 형태
- `cloud.id`: Cloud ID (엔드포인트 인코딩, 준민감)
- `output.logstash.ssl.key` / `ssl.key_passphrase`: 개인키, passphrase
- `output.logstash.proxy_url`: `socks5://user:password@host:port`
- `output.kafka.username` / `password`: Kafka 자격증명
- 출처: https://www.elastic.co/guide/en/beats/filebeat/current/elasticsearch-output.html , https://www.elastic.co/guide/en/beats/filebeat/current/configure-cloud-id.html , https://www.elastic.co/guide/en/beats/filebeat/current/logstash-output.html , https://www.elastic.co/guide/en/beats/filebeat/current/configuration-ssl.html

### `logstash.conf` (플러그인 옵션)
- `output.elasticsearch`: `user`, `password`, `api_key`, `cloud_auth`, `ssl_keystore_password`, `ssl_truststore_password`
- `input.elasticsearch`: `user`, `password`, `api_key`, `cloud_auth`, `ssl_keystore_password`, `ssl_truststore_password`
- `input.beats`: `ssl_key_passphrase`
- `input.http`: `user`, `password`, `ssl_key_passphrase`, `ssl_keystore_password`, `ssl_truststore_password`
- `input.http_poller`: `user`, `password`, `urls`(URL 내 자격증명 가능), `ssl_*_password`
- `input.tcp`: `ssl_key_passphrase`
- `input/output.kafka`: `sasl_jaas_config`, `ssl_key_password`, `ssl_keystore_password`, `ssl_truststore_password`
- `output.http`: `url`, `ssl_keystore_password`, `ssl_truststore_password`
- `input/output.s3`: `access_key_id`, `secret_access_key`, `session_token`
- `output.email`: `username`, `password`
- `output.slack`: `url` (웹훅 URL)
- `input.jdbc`: `jdbc_user`, `jdbc_password`, `jdbc_password_filepath`
- `input/output.redis`: `password`
- `input.rabbitmq`: `user`, `password`, `ssl_certificate_password`
- `output.datadog`: `api_key`
- `output.pagerduty`: `service_key`
- 출처: https://raw.githubusercontent.com/logstash-plugins/logstash-output-elasticsearch/main/docs/index.asciidoc 외 각 `logstash-plugins/logstash-<input|output>-<name>` 레포의 `docs/index.asciidoc`

### `logstash.yml` / keystore (짧게)
- `xpack.management.elasticsearch.password` / `api_key`: 중앙 관리 자격증명
- `xpack.monitoring.elasticsearch.password` / `api_key`: 모니터링 자격증명
- `api.auth.basic.password`: Logstash API 비밀번호
- `api.ssl.keystore.password`: API SSL 키스토어 비밀번호
- keystore: `logstash-keystore`로 저장한 값을 `${KEY}`로 참조 (설정 파일에는 참조명만 남음)
- 출처: https://www.elastic.co/guide/en/logstash/current/logstash-settings-file.html , https://www.elastic.co/guide/en/logstash/current/keystore.html , https://www.elastic.co/guide/en/logstash/current/ls-security.html

## 앱 프레임워크

### `application.yml` / `application.properties` (Spring Boot)
- `spring.datasource.password`: DB 비밀번호 (문자열)
- `spring.datasource.url`: JDBC URL, 쿼리에 자격증명이 들어갈 수 있음 (문자열)
- `spring.r2dbc.password`: R2DBC DB 비밀번호 (문자열)
- `spring.data.redis.password`: Redis 비밀번호 (문자열)
- `spring.data.redis.url`: Redis 접속 URL, 자격증명 포함 가능 (URL)
- `spring.data.redis.sentinel.password`: Sentinel 비밀번호 (문자열)
- `spring.mail.password`: SMTP 비밀번호 (문자열)
- `spring.mongodb.uri`: MongoDB 접속 문자열 (URI)
- `spring.mongodb.password`: MongoDB 비밀번호 (문자열)
- `spring.rabbitmq.password`: RabbitMQ 비밀번호 (문자열)
- `spring.rabbitmq.ssl.key-store-password`: 키스토어 비밀번호 (문자열)
- `spring.rabbitmq.ssl.trust-store-password`: 트러스트스토어 비밀번호 (문자열)
- `spring.amqp.rabbitmq.password`: RabbitMQ 비밀번호 (문자열)
- `spring.activemq.password`: ActiveMQ 비밀번호 (문자열)
- `spring.artemis.password`: Artemis 비밀번호 (문자열)
- `spring.artemis.embedded.cluster-password`: Artemis 클러스터 비밀번호 (문자열)
- `spring.kafka.ssl.key-password`: Kafka SSL 키 비밀번호 (문자열)
- `spring.kafka.ssl.key-store-password`: Kafka 키스토어 비밀번호 (문자열)
- `spring.kafka.ssl.key-store-key`: Kafka 개인키 PEM 내용 (PEM)
- `spring.kafka.ssl.trust-store-password`: Kafka 트러스트스토어 비밀번호 (문자열)
- `spring.kafka.jaas.options.*`: JAAS 옵션 맵, password 등 (key-value)
- `spring.kafka.properties.*`: Kafka 클라이언트 속성 패스스루 맵 (key-value). producer/consumer/admin/streams 하위에도 동일한 `ssl.*` 존재
- `spring.kafka.properties.sasl.jaas.config`: Kafka 클라이언트 속성 패스스루(`spring.kafka.properties` 는 `Map<String,String>`). Kafka 표준 key `sasl.jaas.config` 값에 username/password 가 포함될 수 있음 (문자열)
  - 근거: https://github.com/spring-projects/spring-boot/blob/main/module/spring-boot-kafka/src/main/java/org/springframework/boot/kafka/autoconfigure/KafkaProperties.java (L70 `Map<String, String> properties`, common/producer/consumer/admin/streams 각각 동일 맵) , https://github.com/spring-projects/spring-boot/blob/main/documentation/spring-boot-docs/src/docs/antora/modules/reference/pages/messaging/kafka.adoc (Additional Kafka Properties, 매핑 규칙 설명) , https://github.com/apache/kafka/blob/trunk/clients/src/main/java/org/apache/kafka/common/config/SaslConfigs.java (L39 `SASL_JAAS_CONFIG = "sasl.jaas.config"`) , https://docs.spring.io/spring-boot/appendix/application-properties/index.html (`spring.kafka.properties.*`). 참고: Spring 소스/메타데이터 JSON(additional-spring-configuration-metadata.json)에는 sasl.jaas.config 항목이 없고 와일드카드 경로로만 적용됨
- `spring.security.user.password`: 기본 사용자 비밀번호 (문자열)
- `spring.security.oauth2.client.registration.<id>.client-secret`: OAuth2 클라이언트 시크릿 (문자열)
- `spring.security.oauth2.resourceserver.opaquetoken.client-secret`: 토큰 introspection용 시크릿 (문자열)
- `spring.security.oauth2.authorizationserver.client.<id>.registration.client-secret`: 인가 서버 클라이언트 시크릿 (`{noop}` 등 접두 가능)
- `spring.ssl.bundle.jks.<name>.keystore.password`: JKS/PKCS12 키스토어 비밀번호 (문자열)
- `spring.ssl.bundle.jks.<name>.truststore.password`: 트러스트스토어 비밀번호 (문자열)
- `spring.ssl.bundle.jks.<name>.key.password`: 키스토어 안의 키 비밀번호 (문자열). `key.alias` 와 짝
  - 근거: https://github.com/spring-projects/spring-boot/blob/main/core/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/ssl/SslBundleProperties.java (L26 `Key key`, L97 `class Key`, L102 `String password`, 설명 "The password used to access the key in the key store."). JksSslBundleProperties 는 이 클래스를 상속(L19)
- `spring.ssl.bundle.pem.<name>.keystore.private-key`: 개인키 PEM 내용 또는 경로 (PEM, `base64:` 가능)
- `spring.ssl.bundle.pem.<name>.keystore.private-key-password`: 암호화된 개인키 비밀번호 (문자열). 트러스트스토어 쪽 `truststore.private-key-password` 도 같은 Store 클래스라 존재
  - 근거: https://github.com/spring-projects/spring-boot/blob/main/core/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/ssl/PemSslBundleProperties.java (L25 `keystore`, L30 `truststore`, L43 `class Store`, L58 `privateKey`, L63 `privateKeyPassword`). 추가로 `spring.ssl.bundle.pem.<name>.key.password` 는 부모 SslBundleProperties.Key.password(L102)로 상속
- `server.ssl.key-store-password`, `server.ssl.key-password`, `server.ssl.trust-store-password`: 웹서버 SSL 비밀번호 (문자열)
- `server.ssl.certificate-private-key`: 개인키 PEM (PEM)
- `management.server.ssl.key-store-password`, `management.server.ssl.key-password`: 액추에이터 SSL 비밀번호 (문자열)
- `spring.cassandra.password`, `spring.couchbase.password`, `spring.elasticsearch.password`, `spring.ldap.password`, `spring.neo4j.authentication.password`: 각 DB 비밀번호 (문자열)
- `spring.couchbase.authentication.jks.password`, `spring.couchbase.authentication.pem.private-key-password`: Couchbase 인증서 비밀번호 (문자열)
- `spring.elasticsearch.api-key`: Elasticsearch API 키 (문자열)
- `spring.flyway.password`, `spring.liquibase.password`, `spring.sql.init.password`: 마이그레이션/초기화 DB 비밀번호 (문자열)
- `spring.liquibase.license-key`: Liquibase 라이선스 키 (문자열)
- `spring.sendgrid.api-key`: SendGrid API 키 (문자열)
- `spring.devtools.remote.secret`: 원격 devtools 공유 시크릿 (문자열)
- `spring.h2.console.settings.web-admin-password`: H2 콘솔 관리자 비밀번호 (문자열)
- `management.datadog.metrics.export.api-key`, `management.newrelic.metrics.export.api-key`, `management.dynatrace.metrics.export.api-token`, `management.humio.metrics.export.api-token`, `management.influx.metrics.export.token`, `management.prometheus.metrics.export.pushgateway.token`: 메트릭 백엔드 키/토큰 (문자열)
- 출처: https://docs.spring.io/spring-boot/appendix/application-properties/index.html , https://docs.spring.io/spring-boot/reference/security/oauth2.html , https://docs.spring.io/spring-boot/reference/features/ssl.html , https://docs.spring.io/spring-boot/reference/web/spring-security.html

### `config/database.yml` (Rails)
- `password`: DB 비밀번호 (문자열, 보통 `<%= ENV[...] %>` ERB)
- `url`: DB 접속 URL, 자격증명 포함 가능 (URL)
- `<name>_DATABASE_URL` 환경변수: 멀티 DB 접속 URL 병합용 (파일 key 아님, 참고)
- 출처: https://guides.rubyonrails.org/configuring.html , https://guides.rubyonrails.org/active_record_multiple_databases.html

### `config/master.key` (Rails)
- 파일 전체: credentials 복호화 마스터 키 (한 줄 문자열, 16바이트 키의 hex 표기라 32자 소문자 hex, `SecureRandom.hex(16)`). 환경변수 `RAILS_MASTER_KEY` 로도 제공 (환경변수가 파일보다 우선). 쉼표로 여러 키를 이어 붙여 로테이션 가능(각 키 32자)
  - 근거: https://github.com/rails/rails/blob/main/activesupport/lib/active_support/encrypted_file.rb (L30 `CIPHER = "aes-128-gcm"`, L32-33 `generate_key` = `SecureRandom.hex(key_len(CIPHER))`, L36-37 `expected_key_length`, L26 오류 "Encryption key must be exactly #{expected_key_length} characters", L53-54 env 우선 후 key 파일, L142-149 쉼표 분리 및 길이 검사) , https://github.com/rails/rails/blob/main/railties/lib/rails/generators/rails/master_key/master_key_generator.rb (L11 `config/master.key`, L15 `EncryptedFile.generate_key`)
- 출처: https://guides.rubyonrails.org/security.html , https://guides.rubyonrails.org/configuring.html

### `config/credentials.yml.enc` (Rails)
- 암호화된 파일이라 평문 key 없음. 복호화 시 `secret_key_base`: 세션/서명 쿠키 키 유도용 시크릿 (hex 문자열). 그 외 임의 외부 API 키 저장 가능
- 출처: https://guides.rubyonrails.org/security.html

### `settings.py` (Django)
- `SECRET_KEY`: 서명용 시크릿 (임의 문자열)
- `SECRET_KEY_FALLBACKS`: 로테이션용 이전 SECRET_KEY 목록 (문자열 리스트)
- `DATABASES["<alias>"]["PASSWORD"]`: DB 비밀번호 (문자열)
- `DATABASES["<alias>"]["USER"]`: DB 사용자 (비밀 아님, 자격증명 쌍)
- `DATABASES["<alias>"]["OPTIONS"]`: 드라이버 옵션 딕셔너리, 드라이버에 따라 비밀 포함 가능 (딕셔너리)
- `EMAIL_HOST_PASSWORD`: SMTP 비밀번호 (문자열)
- `CACHES["<alias>"]["LOCATION"]`: Redis 백엔드는 `redis://username:password@127.0.0.1:6379` 형태로 URL 에 사용자명/비밀번호를 포함할 수 있음 (URL 문자열)
- `CACHES["<alias>"]["OPTIONS"]["password"]`, `["OPTIONS"]["username"]`: PyLibMC(memcached) 백엔드 SASL 자격증명 (문자열)
  - 근거: https://github.com/django/django/blob/main/docs/topics/cache.txt (L203 "If the server requires authentication, add username and password in LOCATION", L208 `"LOCATION": "redis://username:password@127.0.0.1:6379"`, L565-568 PyLibMC `OPTIONS` 의 `"username": "user"`, `"password": "pass"`)
- `CACHES["<alias>"]["OPTIONS"]`: 백엔드 옵션, 비밀 포함 가능 (딕셔너리)
- 출처: https://docs.djangoproject.com/en/5.1/ref/settings/

### `wp-config.php`
- `DB_PASSWORD`: DB 비밀번호 (문자열)
- `AUTH_KEY`, `SECURE_AUTH_KEY`, `LOGGED_IN_KEY`, `NONCE_KEY`: 쿠키/nonce 서명 키 (임의 문자열)
- `AUTH_SALT`, `SECURE_AUTH_SALT`, `LOGGED_IN_SALT`, `NONCE_SALT`: 솔트 (임의 문자열)
- `FTP_PASS`: FTP/SSH 비밀번호 또는 개인키 패스프레이즈 (문자열)
- `FTP_PRIKEY`: SSH 개인키 파일 경로 (경로, 키 자체는 아님)
- `FTP_USER`, `FTP_PUBKEY`: 비밀 아님 (참고)
- `DB_USER`, `DB_HOST`: 비밀 아님, 자격증명 맥락 (참고)
- 출처: https://raw.githubusercontent.com/WordPress/WordPress/master/wp-config-sample.php , https://developer.wordpress.org/advanced-administration/wordpress/wp-config/

### `appsettings.json` (.NET)
- 고정 스키마 없음. 프레임워크가 정한 key는 `Logging`, `AllowedHosts` 등 일부뿐이고 나머지는 앱이 정의
- `ConnectionStrings:<name>`: 접속 문자열, Password/Pwd 포함 가능 (문자열). 관례 key `ConnectionStrings:DefaultConnection`
- `Kestrel:Certificates:Default:Password`, `Kestrel:Certificates:<name>:Password`: Kestrel 기본/명명 인증서 비밀번호 (문자열). 같은 객체의 `Path`(.pfx 또는 .pem/.crt 경로), `KeyPath`(.key 경로), `Subject`/`Store`/`Location`(인증서 저장소 조회)은 비밀 아님
- `Kestrel:Endpoints:<name>:Certificate:Password`, `Kestrel:Endpoints:<name>:Certificate:KeyPath`: 엔드포인트별 인증서 비밀번호 및 개인키 파일 경로 (문자열/경로)
- `Authentication:Schemes:Bearer:SigningKeys[]:Value`: JWT Bearer 대칭 서명키 (base64 문자열), 같은 항목의 `Issuer` 와 짝. `dotnet user-jwts` 가 user-secrets 에 `Authentication:Schemes:Bearer:SigningKeys` 로 저장
- `Authentication:Schemes:<scheme>:*`: 스킴별 옵션(`ValidIssuer`, `ValidAudiences` 등, 비밀 아님). `Authentication:DefaultScheme` 은 기본 스킴 이름
- `Authentication:Google:ClientSecret`, `Authentication:Microsoft:ClientSecret`: 소셜 로그인 OAuth 클라이언트 시크릿 (문자열, 문서 관례 key, user-secrets 권장)
- `AzureAd:ClientCredentials[]:ClientSecret` (`SourceType: "ClientSecret"`): Microsoft.Identity.Web 클라이언트 시크릿 (문자열). 같은 배열에서 인증서/Key Vault 등 다른 SourceType 도 가능
  - 근거: https://github.com/dotnet/aspnetcore/blob/main/src/Servers/Kestrel/Core/src/Internal/ConfigurationReader.cs (L15 `CertificatesKey = "Certificates"`, L43 `GetSection(CertificatesKey)`, L371-376 `Path`/`KeyPath`/`Password`/`Subject`/`Store`/`Location`, L396-400 속성 정의) , https://github.com/dotnet/AspNetCore.Docs/blob/main/aspnetcore/fundamentals/servers/kestrel/endpoints.md (L254-258 `Certificates:Default` Path/Password, L237-238 `KeyPath`/`Password`, L279-280 Path+Password / Path+KeyPath+Password) , https://github.com/dotnet/aspnetcore/blob/main/src/Security/Authentication/JwtBearer/src/JwtBearerConfigureOptions.cs (L80-90 `SigningKeys` 중 `Issuer`, `Value` base64) , https://github.com/dotnet/AspNetCore.Docs/blob/main/aspnetcore/fundamentals/minimal-apis/security.md (L63 `Authentication:Schemes:{SchemeName}`) , https://github.com/dotnet/AspNetCore.Docs/blob/main/aspnetcore/security/authentication/jwt-authn.md (L123 `Authentication:Schemes:Bearer:SigningKeys`) , https://github.com/dotnet/AspNetCore.Docs/blob/main/aspnetcore/security/authentication/social/google-logins.md (L57-61) , https://github.com/dotnet/AspNetCore.Docs/blob/main/aspnetcore/security/authentication/social/microsoft-logins.md (L29-33) , https://github.com/AzureAD/microsoft-identity-web/blob/master/docs/README.md (L158-168 `AzureAd.ClientCredentials[].SourceType/ClientSecret`)
- 임의 사용자 정의 key: 앱별 시크릿 (예: API 키), 환경변수 `ConnectionStrings__X` / `CUSTOMCONNSTR_`, `SQLCONNSTR_` 등 접두 변수로도 주입
- 출처: https://learn.microsoft.com/en-us/aspnet/core/fundamentals/configuration/ , https://learn.microsoft.com/en-us/aspnet/core/security/app-secrets

### `serverless.yml` (Serverless Framework, AWS)
- `provider.environment.<NAME>`: Lambda 환경변수 맵 (임의 key, 값은 문자열 또는 변수 참조)
- `functions.<fn>.environment.<NAME>`: 함수별 환경변수 맵 (임의 key)
- `provider.apiGateway.apiKeys[].value`: API Gateway 키 값 (문자열, 문서는 변수 사용 권장)
- `provider.alb.authorizers.<name>...clientSecret`: OIDC 클라이언트 시크릿 (문자열, 예시는 `${ssm:...}`)
- `licenseKey`: Serverless Framework 라이선스 키 (문자열)
- `${ssm:/path}`: SSM 파라미터 참조 문법 (값이 아니라 참조)
- `${env:NAME}`: 환경변수 참조 문법
- `functions.<fn>.events[].msk.saslScram512`: MSK Secrets Manager ARN 참조 (참조, 값 아님)
- `functions.<fn>.events[].kafka.accessConfigurations.saslPlainAuth`, `.saslScram256Auth`, `.saslScram512Auth`, `.clientCertificateTlsAuth`: 자체 관리 Kafka 의 Secrets Manager ARN 참조 (참조, 값 아님). `serverRootCaCertificate` 도 ARN
- `functions.<fn>.events[].activemq.basicAuthArn`, `functions.<fn>.events[].rabbitmq.basicAuthArn`: Amazon MQ 브로커 Secrets Manager ARN 참조 (참조, 값 아님, 필수 key)
  - 근거: https://github.com/serverless/serverless/blob/main/packages/serverless/lib/plugins/aws/package/compile/events/msk/index.js (L64 `saslScram512` 스키마, L170 `event.msk.saslScram512`, L224-225 `SASL_SCRAM_512_AUTH`) , .../events/kafka.js (L31 `accessConfigurations`, L54-78 `saslPlainAuth`/`saslScram256Auth`/`saslScram512Auth`/`clientCertificateTlsAuth`/`serverRootCaCertificate`, L323-332 타입 매핑) , .../events/activemq.js (L36 `basicAuthArn`, L67 required, L146-147 `BASIC_AUTH`) , .../events/rabbitmq.js (L36 `basicAuthArn`, L71 required, L143-144)
- `kmsKeyArn`: 환경변수 암호화용 KMS ARN (비밀 아님)
- 출처: https://www.serverless.com/framework/docs/providers/aws/guide/serverless.yml

### `app.yaml` (Google App Engine)
- `env_variables.<NAME>`: 앱 환경변수 맵 (임의 key, 평문 저장). `GAE` 접두는 예약
- `build_env_variables.<NAME>`: 빌드팩 빌드 환경변수 맵 (임의 key)
- 그 외 고정 key 중 비밀값 전용 필드 없음 (이번 문서 기준)
- 출처: https://cloud.google.com/appengine/docs/standard/reference/app-yaml

### `netlify.toml`
- `build.environment.<NAME>`: 빌드 환경변수 (임의 key)
- `context.<production|deploy-preview|branch-deploy|dev|브랜치명>.environment.<NAME>`: 컨텍스트별 환경변수 (임의 key). 문서는 민감 값은 UI/CLI/API 사용 권장
- `dev.jwtSecret`: Netlify Dev JWT 검증 시크릿 (문자열)
- `template.environment.<NAME>`: 배포 버튼 템플릿 환경변수, 예시 `SECRET_TOKEN` (임의 key)
- `redirects[].signed`: 서명용 환경변수 이름 (값 아님, 참조)
- `redirects[].headers.<name>`, `headers.values.Basic-Auth`: 문서 예시에 `X-Api-Key`, `Basic-Auth = "user:pass"` 형태 비밀 포함 가능 (문자열)
- `dev.https.keyFile`: 개인키 파일 경로 (경로)
- 출처: https://docs.netlify.com/configure-builds/file-based-configuration/

### `vercel.json`
- `env.<NAME>`: 배포 환경변수 맵 (레거시, 공식 스키마에서 `deprecated: true`). 값은 `@secret-name` 참조 형식 가능
- `build.env.<NAME>`: 빌드 환경변수 맵 (레거시, 스키마에서 `deprecated: true`)
- 그 외 비밀 전용 key 없음
- 출처: https://openapi.vercel.sh/vercel.json (공식 JSON 스키마), https://vercel.com/docs/project-configuration

### `google-services.json`
- `client[].api_key[].current_key`: Firebase API 키 (`AIza...` 형태 문자열). 비밀 아님, 코드/설정에 포함해도 되는 식별용 키 (단 API 제한 적용 권장)
- `client[].oauth_client[].client_id`: OAuth 클라이언트 ID (비밀 아님, `client_type == 3` 이 웹 클라이언트)
- `client[].client_info.mobilesdk_app_id`: Firebase 앱 ID (비밀 아님)
- `project_info.project_id`, `project_number`, `storage_bucket`, `firebase_url`: 식별자 (비밀 아님)
- 클라이언트 시크릿/개인키 필드 없음
- 출처: https://developers.google.com/android/guides/google-services-plugin , https://firebase.google.com/docs/projects/api-keys

### `firebase.json`
- 비밀값을 직접 담는 key 없음 (공식 CLI JSON 스키마 확인). 최상위: ailogic, apphosting, auth, database, dataconnect, emulators, extensions, firestore, functions, hosting, remoteconfig, run, storage
- 예외 참고: `FrameworksBackendOptions.secrets` 는 Secret Manager 이름 목록일 뿐 값 아님. `hosting.headers[].headers[].value` 등 key/value 는 임의 HTTP 헤더라 사용자가 비밀을 넣을 수는 있으나 비밀 전용 필드 아님
- 구분: `.firebaserc` 는 프로젝트 ID/deploy target 별칭(비밀 아님). 서비스 계정 JSON (`private_key`, `client_email`)은 별도 파일이며 firebase.json 과 무관
- 출처: https://raw.githubusercontent.com/firebase/firebase-tools/master/schema/firebase-config.json , https://firebase.google.com/docs/cli/targets

## DB / 메시징 / 웹서버

### `.my.cnf` / `my.cnf`
- `password` ([client], [mysql], [mysqldump] 등 옵션 그룹): 평문 비밀번호
- `ssl-key`: 개인키 파일경로 (키 자체는 파일, 설정에는 경로)
- `login-path`: 비밀 아님 (mysql_config_editor가 만든 암호화 .mylogin.cnf 참조)
- 출처: https://dev.mysql.com/doc/refman/8.0/en/connection-options.html , https://dev.mysql.com/doc/refman/8.0/en/option-files.html

### `.pgpass`
- `hostname:port:database:username:password` 한 줄 형식, 마지막 필드: 평문 비밀번호 (앞 4개는 * 허용, 0600 필요, Windows는 pgpass.conf)
- 출처: https://www.postgresql.org/docs/current/libpq-pgpass.html

### `redis.conf`
- `requirepass`: 평문
- `masterauth`: 평문
- `masteruser`: 사용자명 (비밀 아님, masterauth와 쌍)
- `user <name> ... >password`: 평문 비밀번호 (> 접두사)
- `user <name> ... #<sha256hex>`: 해시 (# 접두사)
- `aclfile`: ACL 파일경로 (파일 안에 위 user 규칙)
- `tls-key-file-pass`: 평문 (개인키 암호)
- `tls-client-key-file-pass`: 평문
- `tls-key-file`, `tls-client-key-file`: 개인키 파일경로
- 출처: https://raw.githubusercontent.com/redis/redis/unstable/redis.conf

### `mongod.conf`
- `security.keyFile`: 클러스터 내부 인증 공유 비밀 파일경로
- `net.tls.certificateKeyFile`: 인증서+개인키 PEM 파일경로
- `net.tls.certificateKeyFilePassword`: 평문
- `net.tls.clusterFile`: 파일경로
- `net.tls.clusterPassword`: 평문
- `security.kmip.clientCertificatePassword`: 평문
- `security.kmip.clientCertificateFile`: 파일경로
- `security.ldap.bind.queryUser`: 사용자명 (비밀 아님)
- `security.ldap.bind.queryPassword`: 평문
- 출처: https://www.mongodb.com/docs/manual/reference/configuration-options/

### `elasticsearch.yml`
- 구분: `*.secure_*` 항목은 elasticsearch-keystore 전용 (yml에 쓰면 안 됨), 평문 yml 항목은 일부 deprecated
- `xpack.security.http.ssl.key_passphrase`: 평문 (deprecated 7.17, secure_key_passphrase 권장)
- `xpack.security.http.ssl.secure_key_passphrase`: keystore 전용
- `xpack.security.transport.ssl.key_passphrase`: 평문 (deprecated)
- `xpack.security.transport.ssl.secure_key_passphrase`: keystore 전용
- `xpack.security.http.ssl.keystore.password`: 평문 (deprecated)
- `xpack.security.http.ssl.keystore.secure_password`: keystore 전용
- `xpack.security.http.ssl.keystore.key_password`: 평문 (deprecated)
- `xpack.security.http.ssl.keystore.secure_key_password`: keystore 전용
- `xpack.security.http.ssl.truststore.password` / `.secure_password`: 평문 / keystore 전용
- `xpack.security.transport.ssl.keystore.password`, `.secure_password`, `.key_password`, `.secure_key_password`, `truststore.password`, `truststore.secure_password`: 위와 동일 패턴
- `xpack.security.authc.realms.ldap.<name>.secure_bind_password`: keystore 전용 (LDAP bind 비밀번호)
- `xpack.security.http.ssl.key`, `xpack.security.transport.ssl.key`: 개인키 파일경로
- 출처: https://www.elastic.co/guide/en/elasticsearch/reference/current/security-settings.html , https://www.elastic.co/guide/en/elasticsearch/reference/current/secure-settings.html , https://www.elastic.co/guide/en/elasticsearch/reference/current/ldap-realm.html

### `kibana.yml`
- `elasticsearch.password`: 평문
- `elasticsearch.serviceAccountToken`: 평문 토큰
- `elasticsearch.username`: 사용자명 (비밀 아님)
- `elasticsearch.ssl.keyPassphrase`: 평문
- `elasticsearch.ssl.keystore.password`: 평문
- `elasticsearch.ssl.truststore.password`: 평문
  - 근거: https://www.elastic.co/docs/reference/kibana/configuration-reference/general-settings (elasticsearch.ssl.truststore.path / .password 항목 확인)
- `elasticsearch.ssl.key`: 개인키 파일경로
- `server.ssl.keyPassphrase`: 평문
- `server.ssl.keystore.password`: 평문
- `server.ssl.truststore.password`: 평문
- `server.ssl.key`: 개인키 파일경로
- `xpack.encryptedSavedObjects.encryptionKey`: 평문 암호화 키 (32자 이상)
- `xpack.security.encryptionKey`: 평문 암호화 키
- `xpack.reporting.encryptionKey`: 평문 암호화 키
- 참고: 위 평문 항목 다수는 kibana-keystore로도 설정 가능
- 출처: https://www.elastic.co/guide/en/kibana/current/settings.html , https://www.elastic.co/guide/en/kibana/current/security-settings-kb.html , https://www.elastic.co/guide/en/kibana/current/xpack-security-secure-saved-objects.html , https://www.elastic.co/guide/en/kibana/current/reporting-settings-kb.html

### `rabbitmq.conf`
- `default_user`: 사용자명 (비밀 아님)
- `default_pass`: 평문 또는 `encrypted:...` (Cuttlefish 암호화 값)
- `default_users.<name>.password`: 평문 (`default_users.<name>.vhost_pattern/tags/configure/read/write`와 함께 사용자별 초기 계정 정의)
  - 근거: https://raw.githubusercontent.com/rabbitmq/rabbitmq-server/main/deps/rabbit/priv/schema/rabbit.schema (L708 `{mapping, "default_users.$name.password", ...}`), https://raw.githubusercontent.com/rabbitmq/rabbitmq-server/main/deps/rabbit/docs/rabbitmq.conf.example (L399-403 default_users.monitoring.*)
- `stomp.default_user` / `stomp.default_pass`: 사용자명 / 평문
- `ssl_options.password`: 평문 또는 `encrypted:...` (개인키 암호)
- `ssl_options.keyfile`: 개인키 파일경로
- `management.ssl.keyfile`, `prometheus.ssl.keyfile`: 개인키 파일경로
- `management.credential_encryption_secret`: 평문 비밀
- 출처: https://raw.githubusercontent.com/rabbitmq/rabbitmq-server/main/deps/rabbit/docs/rabbitmq.conf.example

### Kafka `server.properties`
- `ssl.keystore.password`: 평문
- `ssl.key.password`: 평문
- `ssl.truststore.password`: 평문
- `ssl.keystore.key`: PEM 개인키 본문 (평문)
- `ssl.keystore.location`: 파일경로
- `sasl.jaas.config`: 평문 (JAAS 문자열 내 username/password)
- `listener.name.<listener>.<mechanism>.sasl.jaas.config`: 평문 (위와 동일, 형식은 문서 기준)
- `sasl.oauthbearer.client.credentials.client.secret`: 평문 (클라이언트 설정)
- `sasl.oauthbearer.assertion.private.key.file`: 개인키 파일경로
- `sasl.oauthbearer.assertion.private.key.passphrase`: 평문
- 출처: https://raw.githubusercontent.com/apache/kafka/trunk/clients/src/main/java/org/apache/kafka/common/config/SslConfigs.java , https://raw.githubusercontent.com/apache/kafka/trunk/clients/src/main/java/org/apache/kafka/common/config/SaslConfigs.java , https://kafka.apache.org/42/security/authentication-using-sasl/

### JAAS `.conf`
- `org.apache.kafka.common.security.plain.PlainLoginModule`의 `username`, `password`: 평문
- 같은 모듈 서버측 `user_<name>="<password>"`: 평문
- `org.apache.kafka.common.security.scram.ScramLoginModule`의 `username`, `password`: 평문
- `com.sun.security.auth.module.Krb5LoginModule`의 `keyTab`: keytab 파일경로 (파일 자체가 비밀)
- `Krb5LoginModule`의 `principal`: 비밀 아님
- `Krb5LoginModule`: 평문 `password` 옵션은 없음. 비밀번호는 프롬프트(콜백) 또는 sharedState(`javax.security.auth.login.password`, `useFirstPass`/`tryFirstPass`/`storePass`)로만 전달됨
  - 근거: https://raw.githubusercontent.com/openjdk/jdk/master/src/jdk.security.auth/share/classes/com/sun/security/auth/module/Krb5LoginModule.java (옵션 목록 L100-215: useTicketCache, ticketCache, renewTGT, doNotPrompt, useKeyTab, keyTab, storeKey, principal, isInitiator, useFirstPass, tryFirstPass, storePass 등. 옵션 `password` 없음, L856 `sharedState.get(PWD)`)
- 출처: https://kafka.apache.org/42/security/authentication-using-sasl/ , https://docs.oracle.com/en/java/javase/17/docs/api/jdk.security.auth/com/sun/security/auth/module/Krb5LoginModule.html

### `nginx.conf`
- `auth_basic_user_file`: .htpasswd 해시 파일경로
- `ssl_certificate_key`: 개인키 파일경로
- `ssl_password_file`: 개인키 암호 목록 파일경로
- `proxy_ssl_certificate_key`: 개인키 파일경로
- `proxy_ssl_password_file`: 암호 파일경로
- `ssl_session_ticket_key`: 세션 티켓 키 파일경로
- `proxy_set_header Authorization ...`: 값에 평문/Base64 자격증명이 들어갈 수 있음 (일반 디렉티브 사용, 별도 비밀 key 아님)
- 출처: https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html , https://nginx.org/en/docs/http/ngx_http_ssl_module.html , https://nginx.org/en/docs/http/ngx_http_proxy_module.html , https://nginx.org/en/docs/stream/ngx_stream_ssl_module.html

### `.htpasswd`
- `user:hash`: 해시. 접두사 `$apr1$`(MD5, -m), `{SHA}`(-s), `$2y$`(bcrypt, -B), crypt()(-d)
- 출처: https://httpd.apache.org/docs/2.4/programs/htpasswd.html , https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html

### `haproxy.cfg`
- `stats auth <user>:<passwd>`: 평문
- `userlist` 내 `user <name> password <hash>`: 해시 (crypt)
- `userlist` 내 `user <name> insecure-password <pw>`: 평문
- `bind ... crt <file>` / `crt-list`: 인증서+개인키 PEM 파일경로
- `ssl-load-extra-files`: 키 등 추가 파일 로딩 지시 (경로)
- `http-request set-header Authorization ...`: 값에 자격증명 가능
- 출처: https://docs.haproxy.org/3.0/configuration.html

### `traefik.yml`
- `certificatesResolvers.<name>.acme.eab.hmacEncoded`: 평문 (Base64 HMAC 키)
- `certificatesResolvers.<name>.acme.eab.kid`: 키 ID
- `certificatesResolvers.<name>.acme.storage`: acme.json 파일경로
- `certificatesResolvers.<name>.acme.dnsChallenge.provider`: provider명 (비밀 아님, 자격증명은 provider별 환경변수, 예: `CF_API_TOKEN`)
  - 근거: https://doc.traefik.io/traefik/https/acme/#providers (provider별 환경변수 표). 구조 key는 설정 레퍼런스 기준이며 특정 환경변수명은 provider마다 다름
- `providers.consul.token` 등 KV provider `token`: 평문
- `providers.docker.username` / `password`, `providers.consul.tls.key`: 평문 / 파일경로
- `providers.http.tls.key`: 파일경로
- `providers.kubernetesCRD.token`: 평문 토큰 (경로형 `certAuthFilePath`는 CA 파일)
- `metrics.influxDB2.token`: 평문 (또는 파일경로, `FileOrContent`)
- `metrics.otlp.http.headers.<name>`, `metrics.otlp.grpc.headers.<name>`: 평문 헤더 값 (Authorization 등 자격증명 가능)
- `metrics.prometheus`, `metrics.datadog`, `metrics.statsD`: 별도 비밀 key 없음 (`basicAuth`/`apiKey` 같은 key는 metrics 아래에 없음)
  - 근거: https://raw.githubusercontent.com/traefik/traefik/master/pkg/observability/types/metrics.go (L95 `Token ... yaml:"token" loggable:"false"`), https://raw.githubusercontent.com/traefik/traefik/master/pkg/observability/types/otel.go (L10, L22 `Headers map[string]string yaml:"headers"`)
- `http.middlewares.<name>.basicAuth.users`: `user:hash` ($apr1$ 등 htpasswd 해시)
- `basicAuth.usersFile`: 해시 파일경로
- `http.middlewares.<name>.digestAuth.users`, `usersFile`: `user:realm:md5hash` 해시
- `api.insecure`, `api.dashboard`: 비밀값 아님 (노출 설정)
- `experimental.plugins.<name>.moduleName`, `version`: 비밀 아님 (플러그인 settings에 비밀 가능, 플러그인별)
- 출처: https://doc.traefik.io/traefik/reference/routing-configuration/http/middlewares/basicauth/ , https://doc.traefik.io/traefik/reference/routing-configuration/http/middlewares/digestauth/ , https://doc.traefik.io/traefik/reference/install-configuration/tls/certificate-resolvers/acme/ , https://doc.traefik.io/traefik/reference/install-configuration/providers/docker/ , https://doc.traefik.io/traefik/reference/install-configuration/providers/kv/consul/ , https://doc.traefik.io/traefik/reference/install-configuration/providers/kubernetes/kubernetes-crd/ , https://doc.traefik.io/traefik/reference/install-configuration/observability/metrics/

### `acme.json`
- JSON 구조는 소스 기준. 최상위 resolver명 > `Account`, `Certificates`
- `Account.PrivateKey`: Base64 ACME 계정 개인키 (평문)
- `Account.Email`, `Account.Registration`: 비밀 아님
- `Certificates[].key`: Base64 인증서 개인키 (평문)
- `Certificates[].certificate`: 공개 인증서 (비밀 아님)
- `Certificates[].domain`: 비밀 아님
- 출처: https://raw.githubusercontent.com/traefik/traefik/master/pkg/provider/acme/account.go , https://raw.githubusercontent.com/traefik/traefik/master/pkg/provider/acme/provider.go

### `httpd.conf`
- `SSLCertificateKeyFile`: 개인키 파일경로
- `SSLPassPhraseDialog`: 암호 입력 방식 (builtin / exec:<프로그램> / |프로그램), 값 자체는 비밀 아님
- `SSLProxyMachineCertificateFile`: 클라이언트 인증서+키 파일경로
- `SSLSessionTicketKeyFile`: 티켓 키 파일경로
- `AuthUserFile`: 해시 파일경로 (.htpasswd)
- `AuthDigestProvider` + `AuthUserFile`: digest용 해시 파일경로
- `AuthLDAPBindDN`: 비밀 아님 (DN)
- `AuthLDAPBindPassword`: 평문
- `ProxyRemote` / `ProxyRemoteMatch`: 세 번째 선택 인자 `username:password`에 Basic 인증 평문 자격증명 (`ProxyRemote match remote-server [username:password]`)
  - 근거: https://httpd.apache.org/docs/2.4/mod/mod_proxy.html (ProxyRemote, ProxyRemoteMatch Syntax). `ProxyPass` URL 내 자격증명은 문서 근거 없음
- `RequestHeader set Authorization ...`: 값에 자격증명 가능
- 출처: https://httpd.apache.org/docs/2.4/mod/mod_ssl.html , https://httpd.apache.org/docs/2.4/mod/mod_authn_file.html , https://httpd.apache.org/docs/2.4/mod/mod_authnz_ldap.html , https://httpd.apache.org/docs/2.4/mod/mod_auth_digest.html , https://httpd.apache.org/docs/2.4/mod/mod_proxy.html

## 네트워크 / 키 파일 / OS

### `wg0.conf`
- `[Interface] PrivateKey`: 인터페이스 개인키 (base64 32바이트)
- `[Peer] PresharedKey`: 피어 사전공유키 (base64 32바이트)
- `PreUp` / `PostUp` / `PreDown` / `PostDown`: 비밀값 전용 key 아님. 셸 명령에 `wg set %i private-key ...` 형태로 키 경로/값이 들어갈 수 있음 (명령 문자열)
- 출처: https://man7.org/linux/man-pages/man8/wg-quick.8.html , https://man7.org/linux/man-pages/man8/wg.8.html

### `*.ovpn`
- `<key>`: 개인키 인라인 (PEM 블록)
- `<pkcs12>`: PKCS#12 번들 인라인 (base64)
- `<tls-auth>`: 정적 HMAC 키 (OpenVPN Static key V1 블록)
- `<tls-crypt>`: tls-crypt 정적 키 (Static key V1 블록)
- `<tls-crypt-v2>`: 클라이언트 tls-crypt-v2 키 (PEM형 블록)
- `<auth-user-pass>`: 인라인 사용자명/비밀번호 (2줄 텍스트)
- `<http-proxy-user-pass>`: 프록시 사용자명/비밀번호 (2줄 텍스트)
- `auth-user-pass [file]`: 사용자명/비밀번호 파일 경로 (파일에는 2줄 평문)
- `askpass [file]`: 개인키 패스프레이즈 파일 경로 (평문 1줄)
- `tls-auth file [dir]`, `tls-crypt file`, `tls-crypt-v2 file`, `key file`, `pkcs12 file`: 키 파일 경로 (경로 자체는 비밀 아님)
- `auth-gen-token-secret file`: 토큰 서명용 비밀 파일 경로
- `management IP port pw-file`: 관리 인터페이스 비밀번호 파일 경로
- `secret file [direction]`: 정적 키 모드 (<secret> 인라인 블록 지원, 단 deprecated이며 2.7/master에서 제거됨. 2.6까지만 유효)
  - 근거: https://raw.githubusercontent.com/OpenVPN/openvpn/release/2.6/src/openvpn/options.c (L8579-8584 `streq(p[0], "secret")`, `VERIFY_PERMISSION(OPT_P_GENERAL|OPT_P_INLINE)`, `shared_secret_file_inline`, "DEPRECATED OPTION"), https://raw.githubusercontent.com/OpenVPN/openvpn/master/src/openvpn/options.c (master에는 `"secret"` 옵션 파싱 없음, genkey 인자로만 존재 L6849)
- 출처: https://raw.githubusercontent.com/OpenVPN/openvpn/master/doc/man-sections/inline-files.rst , https://raw.githubusercontent.com/OpenVPN/openvpn/master/doc/man-sections/tls-options.rst , https://raw.githubusercontent.com/OpenVPN/openvpn/master/doc/man-sections/client-options.rst , https://raw.githubusercontent.com/OpenVPN/openvpn/master/doc/man-sections/server-options.rst , https://raw.githubusercontent.com/OpenVPN/openvpn/master/doc/man-sections/management-options.rst

### `ipsec.secrets`
- `[selector] : PSK <secret>`: IKE 사전공유키 (따옴표 문자열 또는 0x/0s 인코딩)
- `: RSA <file> [passphrase | %prompt]`: RSA 개인키 파일 + 패스프레이즈
- `: ECDSA <file> [passphrase | %prompt]`: ECDSA 개인키 파일 + 패스프레이즈
- `: P12 <file> [passphrase | %prompt]`: PKCS#12 파일 + 패스프레이즈
- `<id> : EAP <secret>`: EAP 비밀번호 (IKEv2 전용)
- `<id> : XAUTH <secret>`: XAUTH 비밀번호 (IKEv1 전용)
- `<id> : NTLM <secret>`: NTLM 해시 MD4(UTF-16LE(pw)) (eap-mschapv2 전용)
- `: PIN %smartcard[...]: <pin>`: 스마트카드 PIN
- 출처: https://raw.githubusercontent.com/strongswan/strongswan/master/man/ipsec.secrets.5.in

### `wpa_supplicant.conf`
- `psk`: WPA PSK (8..63자 passphrase 따옴표 또는 64자 hex)
- `sae_password`: SAE 비밀번호 (문자열)
- `wep_key0` ~ `wep_key3`: 정적 WEP 키 (ASCII 따옴표 또는 hex)
- `password`: EAP 비밀번호 (문자열, `hash:` 형식 NT 해시 가능)
- `private_key_passwd`: 개인키 패스워드 (문자열)
- `private_key2_passwd`: phase2 개인키 패스워드 (문자열)
- `pin`: 스마트카드/엔진 PIN (문자열)
- `mka_cak`: MACsec CAK (hex 16바이트)
- `private_key`: 개인키 파일 경로 또는 PKCS#11/`hash://` URI (값 자체는 경로)
- `ext_password_backend`: 외부 비밀 저장소 지정 (예시 형태 `test:pw1=password|pw2=testing`)
- 출처: https://w1.fi/cgit/hostap/plain/wpa_supplicant/wpa_supplicant.conf

### `id_rsa`, `id_ed25519`
- `-----BEGIN OPENSSH PRIVATE KEY-----` / `-----END OPENSSH PRIVATE KEY-----`: OpenSSH 신형 포맷, 매직 `openssh-key-v1`, cipher/kdf `none` 이면 비암호화, kdf `bcrypt` 이면 패스프레이즈 암호화
- `-----BEGIN RSA PRIVATE KEY-----`: 구형 PEM (PKCS#1), 암호화 시 `Proc-Type: 4,ENCRYPTED` + `DEK-Info: <cipher>,<IV hex>` 헤더
- 출처: https://raw.githubusercontent.com/openssh/openssh-portable/master/sshkey.c , https://raw.githubusercontent.com/openssh/openssh-portable/master/PROTOCOL.key , https://raw.githubusercontent.com/openssl/openssl/master/doc/man3/PEM_read_bio_PrivateKey.pod

### `*.pem`, `*.key`
- `-----BEGIN PRIVATE KEY-----`: PKCS#8 PrivateKeyInfo (RFC 7468 정의)
- `-----BEGIN ENCRYPTED PRIVATE KEY-----`: PKCS#8 EncryptedPrivateKeyInfo (RFC 7468 정의)
- `-----BEGIN RSA PRIVATE KEY-----`: 전통 PKCS#1 형식 (OpenSSL 문서 확인, RFC 7468 표에는 없음)
- `-----BEGIN EC PRIVATE KEY-----`: SEC1 ECPrivateKey (OpenSSL `PEM_STRING_ECPRIVATEKEY`, RFC 7468 표에는 없음)
  - 근거: https://raw.githubusercontent.com/openssl/openssl/master/include/openssl/pem.h (L57 `#define PEM_STRING_ECPRIVATEKEY "EC PRIVATE KEY"`)
- `-----BEGIN DSA PRIVATE KEY-----`: 전통 DSA 개인키 (OpenSSL `PEM_STRING_DSA`, RFC 7468 표에는 없음)
  - 근거: https://raw.githubusercontent.com/openssl/openssl/master/include/openssl/pem.h (L45 `#define PEM_STRING_DSA "DSA PRIVATE KEY"`)
- 출처: https://www.rfc-editor.org/rfc/rfc7468.txt , https://raw.githubusercontent.com/openssl/openssl/master/doc/man3/PEM_read_bio_PrivateKey.pod

### `*.p12`, `*.pfx` (바이너리, ASN.1 DER)
- `keyBag`: 평문 PKCS#8 개인키 (bagtypes 1)
- `pkcs8ShroudedKeyBag`: 암호화된 PKCS#8 개인키 (bagtypes 2)
- `secretBag`: 임의 비밀 (bagtypes 5)
- `certBag`, `crlBag`: 비밀 아님 (참고)
- 무결성/암호화 비밀번호는 파일 밖에서 입력 (MAC 포함)
- 출처: https://www.rfc-editor.org/rfc/rfc7292.txt

### `*.jks` (바이너리)
- `PrivateKeyEntry`: 개인키 + 인증서 체인 (keypass로 보호)
- `SecretKeyEntry`: JKS는 미지원 (JavaKeyStore가 PrivateKey만 저장, `Cannot store non-PrivateKeys`). 대칭키는 PKCS12 키스토어에서 `keytool -genseckey`로 저장
  - 근거: https://raw.githubusercontent.com/openjdk/jdk/master/src/java.base/share/classes/sun/security/provider/JavaKeyStore.java (L301-302 `if (!(key instanceof java.security.PrivateKey)) throw new KeyStoreException("Cannot store non-PrivateKeys")`, 엔트리 타입은 KeyEntry/TrustedCertEntry만), https://docs.oracle.com/en/java/javase/17/docs/specs/man/keytool.html (-genseckey는 KeyStore.SecretKeyEntry 생성)
- `-storepass`: 키스토어 비밀번호 (keytool 옵션)
- `-keypass`: 엔트리 키 비밀번호 (keytool 옵션)
- `trustedCertEntry`: 비밀 아님 (참고)
- 출처: https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html

### systemd 유닛 파일
- `Environment=`: 환경변수 값에 비밀 가능 (문서가 비밀 전달에 부적합하다고 명시)
- `EnvironmentFile=`: 환경변수 파일 경로
- `LoadCredential=`: 파일에서 크리덴셜 로드 (경로)
- `LoadCredentialEncrypted=`: 암호화된 크리덴셜 로드 (경로)
- `SetCredential=`: 리터럴 값 직접 지정 (평문 값)
- `SetCredentialEncrypted=`: 암호화된 리터럴 값 (base64 암호문)
- `ExecStart=` 인자: 명령줄 인자에 비밀 포함 가능 (형식상 고정 key 없음)
- 출처: https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html

### `crontab`
- 고정 key 없음. `NAME=value` 환경변수 줄과 명령줄에 비밀 포함 가능 (문자열)
- 출처: https://man7.org/linux/man-pages/man5/crontab.5.html (man 5 crontab: 비밀 전용 key 정의 없음, `name = value` 환경변수 줄과 명령줄만 존재)

### `supervisord.conf`
- `[unix_http_server] password`: HTTP 인증 비밀번호 (평문 또는 `{SHA}` 접두 SHA-1 hex)
- `[inet_http_server] password`: 동일
- `[supervisorctl] password`: supervisord에 인증할 때 쓰는 평문 비밀번호 (서버 측이 `{SHA}`여도 여기엔 평문)
  - 근거: https://raw.githubusercontent.com/Supervisor/supervisor/main/supervisor/options.py (L1663 `self.add("password", "supervisorctl.password", ...)`, L1707 `section.password = parser.getdefault('password', ...)`), https://raw.githubusercontent.com/Supervisor/supervisor/main/docs/configuration.rst (L536-545 `[supervisorctl]` password)
- `[program:x] environment=`: `KEY="value",...` 형식, 비밀 포함 가능
- `[supervisord] environment=`: 동일
- 출처: https://raw.githubusercontent.com/Supervisor/supervisor/main/docs/configuration.rst

### `sasl_passwd` (Postfix)
- `[host]:port user:password`: SMTP SASL 자격증명 (평문 비밀번호), `smtp_sasl_password_maps`로 참조
- 출처: https://www.postfix.org/SASL_README.html

### `.msmtprc`
- `password`: SMTP 비밀번호 (평문)
- `passwordeval`: 비밀번호를 출력하는 명령 (명령 문자열)
- `tls_key_file`: TLS 클라이언트 개인키 경로 또는 PKCS#11 URI
- 출처: https://marlam.de/msmtp/msmtp.html

### `.fetchmailrc`
- `password`: 메일 계정 비밀번호 (문자열)
- `sslkey`: 클라이언트 SSL 개인키 파일 경로
- 출처: https://www.fetchmail.info/fetchmail-man.html

### `/etc/fstab` (cifs)
- `password=` (별칭 `pass=`): 비밀번호 (평문)
- `password2=` (별칭 `pass2=`): 보조 비밀번호 (평문)
- `credentials=` (별칭 `cred=`): 자격증명 파일 경로
- `username=` (별칭 `user=`), `domain=` (별칭 `dom=`, `workgroup=`): 비밀 아님 (참고)
- 출처: https://man7.org/linux/man-pages/man8/mount.cifs.8.html

### Samba/CIFS credentials 파일
- `password=`: 비밀번호 (평문)
- `username=`, `domain=`: 비밀 아님 (참고)
- 출처: https://man7.org/linux/man-pages/man8/mount.cifs.8.html

