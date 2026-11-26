from common import *
PYCP = "https://docs.python.org/3/library/configparser.html#configparser.BasicInterpolation"
S("`~/.aws/credentials`", ["botocore / AWS CLI / AWS SDK (shared credentials file)"],
  [],
  none_reason="botocore는 shared 파일을 configparser.RawConfigParser로 읽음 → `%(x)s` 보간 없음, `$VAR`도 리터럴. 키 값(aws_access_key_id 등)은 그대로 사용. credential_process/source_profile/role_arn 같은 간접 지정은 문서상 shared config 파일 설정",
  host_note="생성기 host ini: `[group]` + `key = value`. 어떤 `$VAR`/`%(x)s`도 리터럴")
SECTIONS[-1]["none_sources"] = ["https://github.com/boto/botocore/blob/develop/botocore/configloader.py#L136-L150",
                                "https://docs.aws.amazon.com/sdkref/latest/guide/feature-process-credentials.html"]

S("`~/.aws/config`", ["botocore / AWS CLI / AWS SDK (shared config file)"],
  [X("aws_credential_process",
     ["credential_process = /opt/bin/awscreds-custom --username helen", "credential_process = \"/path/to/credentials.sh\" parameterWithoutSpaces \"parameter with spaces\"",
      "credential_process = aws_signing_helper credential-process --certificate /etc/pki/cert.pem"],
     r"credential_process = (?:\"[A-Za-z0-9_./\\ -]+\"|[A-Za-z0-9_./\\-]+)(?: +(?:\"[^\"]*\"|[^\s\"]+))*",
     "profile 섹션의 `credential_process`", "자격증명 필요 시 외부 명령 실행 (stdout JSON)", "경로/파일명은 `A-Za-z0-9-_./\\` 와 공백만",
     "공백 있는 경로/인자는 큰따옴표",
     ["문자열에 `$HOME`, `%USERPROFILE%` 같은 환경변수를 넣지 말 것, `~` 불가 (문서 명시)", "provider chain에서 뒤쪽 순서"],
     ["https://docs.aws.amazon.com/sdkref/latest/guide/feature-process-credentials.html"], not_forms=["credential_process = $HOME/bin/creds"]),
   X("aws_profile_indirection",
     ["source_profile = prod-base", "credential_source = Ec2InstanceMetadata", "credential_source = Environment", "credential_source = EcsContainer",
      "web_identity_token_file = /var/run/secrets/eks.amazonaws.com/serviceaccount/token", "sso_session = my-sso"],
     r"source_profile = [A-Za-z0-9_.-]+|credential_source = (?:Environment|Ec2InstanceMetadata|EcsContainer)|web_identity_token_file = \S+|sso_session = [A-Za-z0-9_.-]+",
     "profile 섹션 (role_arn과 함께)", "AssumeRole 시 다른 profile/환경/IMDS/토큰 파일 사용", "profile 이름 / 고정 enum / 파일 경로", "따옴표 없음",
     ["credential_source와 source_profile 동시 사용 불가"],
     ["https://docs.aws.amazon.com/sdkref/latest/guide/feature-assume-role-credentials.html"]),
  ],
  host_note="생성기 host ini: 임의 `[group]` 섹션. RawConfigParser라 `$VAR`는 리터럴. 위 key들은 profile 섹션에서만 의미")

S("GCP 서비스 계정 키 JSON", ["google-auth (service_account.Credentials.from_service_account_info)"], [],
  none_reason="type=service_account 키 파일은 private_key, client_email 등을 그대로 읽는 고정 JSON. 치환/참조 문법 없음 (값이 키 자체)",
  host_note="생성기 host json: 추가 객체. 값의 `${X}`는 리터럴")
SECTIONS[-1]["none_sources"] = ["https://github.com/googleapis/google-auth-library-python/blob/main/google/oauth2/service_account.py"]

S("`application_default_credentials.json`", ["google-auth (ADC: authorized_user / service_account / external_account / impersonated_service_account)"],
  [X("gcp_external_account_credential_source",
     ["\"credential_source\": {\"file\": \"/var/run/saml/assertion/token\"}", "\"credential_source\": {\"url\": \"http://localhost:5000/token\", \"format\": {\"type\": \"json\", \"subject_token_field_name\": \"id_token\"}}",
      "\"credential_source\": {\"environment_id\": \"aws1\", \"region_url\": \"http://169.254.169.254/latest/meta-data/placement/availability-zone\", \"url\": \"http://169.254.169.254/latest/meta-data/iam/security-credentials\", \"regional_cred_verification_url\": \"https://sts.{region}.amazonaws.com?Action=GetCallerIdentity&Version=2011-06-15\"}",
      "\"credential_source\": {\"executable\": {\"command\": \"/path/to/executable --arg1=value1\", \"timeout_millis\": 5000}}"],
     r"\"credential_source\": \{\"(?:file|url|environment_id|executable)\": .*\}",
     "type=external_account 파일의 `credential_source` (file / url+headers+format / environment_id aws1 / executable)", "토큰 요청 시 파일 읽기/URL 호출/AWS 서명/명령 실행 후 STS 교환",
     "파일 경로, URL, `aws1`, 실행 명령", "JSON",
     ["executable은 GOOGLE_EXTERNAL_ACCOUNT_ALLOW_EXECUTABLES=1 필요 (pluggable.py)", "service_account_impersonation_url은 SA 이메일 참조 (비밀 아님)"],
     ["https://google.aip.dev/auth/4117", "https://github.com/googleapis/google-auth-library-python/blob/main/google/auth/identity_pool.py",
      "https://github.com/googleapis/google-auth-library-python/blob/main/google/auth/pluggable.py"]),
  ],
  host_note="생성기 host json: 추가 객체. credential_source 밖 값은 리터럴")

S("`~/.azure/`", ["Azure CLI (MSAL 캐시 JSON, azureProfile.json)", "knack config (`~/.azure/config` INI)"],
  [X("knack_configparser_interpolation",
     ["%(account)s", "%(storage_key)s"],
     r"%\([A-Za-z0-9_.-]+\)s",
     "`~/.azure/config` INI 값만 (JSON 파일 아님)", "az 실행 시 configparser.ConfigParser(BasicInterpolation)가 읽을 때",
     "같은 섹션 또는 DEFAULT의 옵션 이름", "-",
     ["`%%`는 리터럴 `%`; 단독 `%`가 든 값은 InterpolationSyntaxError", "같은 파일 안 다른 값 참조일 뿐 외부 비밀 저장소 아님",
      "환경변수 `AZURE_<SECTION>_<KEY>`가 파일 값을 덮어씀 (파일 밖)"],
     ["https://github.com/microsoft/knack/blob/dev/knack/config.py#L193", PYCP,
      "https://learn.microsoft.com/en-us/cli/azure/azure-cli-configuration"], reader="knack (az config)"),
  ],
  none_reason="JSON 파일(msal_token_cache.json, azureProfile.json, service_principal_entries.json)은 MSAL/CLI가 쓰는 캐시. 치환·참조 문법 없음",
  host_note="생성기 host json: 이 섹션 파일은 JSON만 생성 → 참조 문법 없음 (INI config의 %(x)s만 예외)")

S("`~/.oci/config`", ["OCI SDK/CLI (configparser.ConfigParser(interpolation=None))"],
  [X("oci_file_path_refs",
     ["key_file = ~/.oci/oci_api_key.pem", "security_token_file = ~/.oci/sessions/DEFAULT/token"],
     r"(?:key_file|security_token_file) ?= ?[~/]\S+",
     "`key_file`, `security_token_file` 값", "SDK 로드 시 파일 읽음 (`~` expanduser)", "파일 경로", "따옴표 없음",
     ["interpolation=None이라 `%(x)s`, `$VAR` 모두 리터럴"],
     ["https://github.com/oracle/oci-python-sdk/blob/master/src/oci/config.py#L105",
      "https://docs.oracle.com/en-us/iaas/Content/API/Concepts/sdkconfig.htm"]),
  ],
  host_note="생성기 host ini_tight: `[group]` key=value. 참조 해석 없음")

S("`~/.s3cfg`", ["s3cmd (자체 ConfigParser, S3/Config.py)"],
  [X("s3cmd_env_reference",
     ["$AWS_SECRET_ACCESS_KEY", "$S3_ACCESS_KEY"],
     r"\$[^\s{}]+",
     "s3cmd가 아는 옵션(option_list)의 값 전체", "설정 로드 시 update_option이 `os.getenv(value[1:])`로 치환", "환경변수 이름 (`$` 뒤 전부)",
     "값 전체가 `$`로 시작해야 함 (따옴표로 감싼 값도 따옴표 제거 후 판정)",
     ["`${VAR}`는 `{VAR}`라는 이름을 찾음 (중괄호 미지원)", "`prefix$VAR` 처럼 중간의 `$`는 리터럴", "알 수 없는 key(임의 섹션 key)는 update_option을 거치지 않음"],
     ["https://github.com/s3tools/s3cmd/blob/master/S3/Config.py#L585-L591", "https://github.com/s3tools/s3cmd/blob/master/S3/Config.py#L654-L684"],
     not_forms=["${AWS_SECRET_ACCESS_KEY}"]),
  ],
  host_note="생성기 host ini: 임의 `[group]` 섹션의 임의 key → s3cmd 옵션이 아니라 env 참조 해석 안 됨 (리터럴)")

S("`~/.boto`", ["boto 2 / gsutil (boto.pyami.config: py3 configparser.ConfigParser)"],
  [X("boto_configparser_interpolation",
     ["%(working_dir)s/keys/app.json", "%(gs_secret_access_key)s"],
     r"[^\s%]*%\([A-Za-z0-9_.-]+\)s[^\s%]*",
     "값 어디든", "boto Config 로드 시 BasicInterpolation", "같은 섹션 또는 DEFAULT 옵션 (기본값 working_dir, debug)", "-",
     ["`%%`는 리터럴 `%`", "파일 안 다른 값 참조 (외부 비밀 아님)", "`gs_service_key_file`/`gs_service_client_id`는 키 파일 경로 참조"],
     ["https://github.com/boto/boto/blob/develop/boto/compat.py#L64-L70", "https://github.com/boto/boto/blob/develop/boto/pyami/config.py#L52-L56", PYCP]),
  ],
  host_note="생성기 host ini_colon: `[group]` key: value. BasicInterpolation이라 `%(x)s`는 실제로 해석, 미정의면 오류")

S("`rclone.conf`", ["rclone"],
  [X("rclone_file_option_expansion",
     ["${RCLONE_CONFIG_DIR}/sa.json", "~/.config/rclone/sa.json", "$HOME/keys/sa.json"],
     r"(?:~|\$\{?[A-Za-z_][A-Za-z0-9_]*\}?)/[^\s]+",
     "파일 경로 옵션(drive `service_account_file` 등 문서에 'environment variables ... expanded'가 적힌 옵션)만", "백엔드 초기화 시",
     "환경변수 이름 / `~`", "따옴표 없음",
     ["일반 옵션 값(pass, token 등)은 확장 안 함", "`pass`는 `rclone obscure`로 가린 값 (참조 아님)", "`env_auth = true`는 env/IMDS 자격증명을 쓰라는 스위치 (값 없음)"],
     ["https://rclone.org/drive/#drive-service-account-file", "https://rclone.org/s3/", "https://rclone.org/docs/"]),
  ],
  host_note="생성기 host ini: 임의 `[group]` (remote로 해석됨). 임의 key 값의 `${X}`는 리터럴")

S("`~/.netrc`", ["curl (lib/netrc.c)", "GNU inetutils ftp"], [],
  none_reason="문법이 machine/login/password/account/macdef 토큰과 LITERAL(공백 없는 문자열 또는 따옴표 문자열)뿐. 치환·참조 문법 없음 (macdef는 ftp 매크로 본문)",
  host_note="NO_HOST(netrc)")
SECTIONS[-1]["none_sources"] = ["https://github.com/curl/curl/blob/master/lib/netrc.c#L48-L70"]

S("`~/.git-credentials`", ["git credential-store"], [],
  none_reason="한 줄에 URL 하나 `https://user:pass@host` 평문. 치환 문법 없음 (helper 지정은 .gitconfig의 credential.helper)",
  host_note="NO_HOST(git-credentials)")
SECTIONS[-1]["none_sources"] = ["https://git-scm.com/docs/git-credential-store#_storage_format"]

S("`~/.vault-token`", ["Vault CLI 내부 token helper"], [],
  none_reason="파일 내용 전체가 토큰 하나(TrimSpace). 참조 문법 없음. 외부 helper는 `~/.vault`의 `token_helper = \"/path\"`로 지정 (다른 파일)",
  host_note="NO_HOST(raw)")
SECTIONS[-1]["none_sources"] = ["https://github.com/hashicorp/vault/blob/main/api/tokenhelper/helper_internal.go",
                                "https://developer.hashicorp.com/vault/docs/commands/token-helper"]
