from common import *
NPMRC = "https://github.com/npm/cli/blob/latest/docs/lib/content/configuring-npm/npmrc.md#L23-L35"
S("`~/.npmrc`", ["npm (@npmcli/config)", "pnpm", "bun"],
  [X("npmrc_env_replace",
     ["${NPM_TOKEN}", "${NPM_TOKEN?}", "//registry.npmjs.org/:_authToken=${NPM_TOKEN}", "//${REGISTRY_HOST}/:_authToken=${NPM_TOKEN}"],
     r"(?:[^\s=]*=)?[^\s=$]*(?<!\\)\$\{[^${}?\s]+\??\}(?:[^\s$]*\$\{[^${}?\s]+\??\})*[^\s]*",
     "값과 key 모두 (npm은 key에도 envReplace 적용)", "npm/pnpm/bun이 설정 로드 시",
     "`${` 와 `}` 사이 `$`/`{`/`}`/`?` 아닌 문자열 (보통 대문자 환경변수)", "따옴표 없음",
     ["`$NPM_TOKEN`(중괄호 없음)은 치환 안 됨 (리터럴)", "미설정이면 `${X}`가 그대로 남음, `${X?}`는 빈 문자열",
      "`\\${X}`는 리터럴 `${X}`", "`${X:-default}` 같은 기본값 문법 없음 (`:-`가 이름 일부가 됨)",
      "pnpm tokenHelper(`<URL>:tokenHelper=/abs/path`)는 사용자 수준 파일에서만 읽는 토큰 명령 경로"],
     [NPMRC, "https://github.com/npm/cli/blob/latest/workspaces/config/lib/env-replace.js",
      "https://github.com/npm/cli/blob/latest/workspaces/config/lib/index.js#L646-L648",
      "https://github.com/npm/cli/blob/latest/workspaces/config/lib/parse-field.js#L55",
      "https://pnpm.io/npmrc", "https://bun.com/docs/pm/npmrc"],
     not_forms=["$NPM_TOKEN", "\\${NPM_TOKEN}"]),
  ],
  host_note="생성기 host npmrc: `group.key=value`. `${X}`는 key/값 모두 실제 치환")
SECTIONS[-1]["readers"] = ["npm (@npmcli/config)", "pnpm", "bun"]

S("`.yarnrc.yml`", ["Yarn Berry (v2+)"],
  [X("yarnrc_env_expansion",
     ["${NPM_TOKEN}", "${NPM_TOKEN:-}", "${NPM_TOKEN:-fallback}", "${NPM_TOKEN-fallback}", "${HOME}/.yarn/berry", "${A:-${B}}"],
     r"[^\s$]*\$\{[a-zA-Z]\w*(?:(?::-|-)(?:[^{}]|\$\{[^{}]*\})*)?\}[^\s]*",
     "설정 값 문자열", "yarn이 .yarnrc.yml 로드 시", "`[a-zA-Z]\\w*` (영문자로 시작)",
     "YAML 문자열 (값이 `${`로 시작해도 plain 가능, 보통 큰따옴표)",
     ["`${NAME}`은 미설정이면 오류 (npm과 다름)", "`$`, `\\`, `}`는 `\\`로 이스케이프", "`$NAME`(중괄호 없음)은 문법 아님", "인식 못 하는 `${`는 오류"],
     ["https://yarnpkg.com/configuration/yarnrc", "https://github.com/yarnpkg/berry/blob/master/packages/yarnpkg-core/sources/miscUtils.ts#L473-L478"],
     not_forms=["$NPM_TOKEN"]),
  ],
  host_note="생성기 host yaml: 최상위 임의 key. 값 치환은 모든 설정 값 문자열에 적용")

S("`~/.pypirc`", ["twine (configparser.RawConfigParser)", "keyring (password 생략 시)"], [],
  none_reason="twine은 RawConfigParser로 읽어 `%(x)s`/`$VAR` 모두 리터럴. password를 생략하면 keyring 또는 TWINE_PASSWORD 환경변수를 씀(파일 밖)",
  host_note="생성기 host ini_colon: 리터럴")
SECTIONS[-1]["none_sources"] = ["https://github.com/pypa/twine/blob/main/twine/utils.py#L53-L60", "https://packaging.python.org/en/latest/specifications/pypirc/"]

S("`pip.conf`", ["pip (configparser.RawConfigParser)"], [],
  none_reason="pip 설정 파일은 RawConfigParser(_RawConfigParser)로 읽음 → 보간 없음. 자격증명은 URL 안 `user:pass@` 평문이거나 keyring 조회. `${VAR}` 확장은 requirements 파일 기능이지 pip.conf 기능 아님(pip.conf 문서에 없음)",
  host_note="생성기 host ini_colon: 리터럴")
SECTIONS[-1]["none_sources"] = ["https://github.com/pypa/pip/blob/main/src/pip/_internal/configuration.py#L96-L97",
                                "https://pip.pypa.io/en/stable/topics/configuration/", "https://pip.pypa.io/en/stable/topics/authentication/#keyring-support"]

S("`~/.m2/settings.xml`", ["Maven (settings builder)"],
  [X("maven_settings_interpolation",
     ["${env.MAVEN_REPO_PASSWORD}", "${env.NEXUS_TOKEN}", "${user.home}/.m2/keys/deploy.pem", "${deploy.password}"],
     r"[^\s<>$]*\$\{(?:env\.[A-Za-z_][A-Za-z0-9_]*|[A-Za-z_][A-Za-z0-9_.-]*)\}[^\s<>]*",
     "settings.xml 요소 텍스트 (servers/server/password 등)", "Maven 실행 시 settings 로드",
     "`env.<환경변수>` 또는 시스템 속성 (`-Dname=`)", "XML 텍스트",
     ["settings.xml profiles에 정의한 property는 settings.xml 보간에 쓸 수 없음 (문서 명시)",
      "`{...}` 중괄호 base64는 settings-security.xml 마스터 비밀번호로 암호화한 값 (참조 아님)"],
     ["https://maven.apache.org/settings.html#quick-overview", "https://maven.apache.org/guides/mini/guide-encryption.html"]),
   X("maven_encrypted_password", ["{jSMOWnoPFgsHVpMvz5VrIt5kRbzGpI8u+9EF1iFQyJQ=}"], r"\{[A-Za-z0-9+/]+=*\}",
     "server password 텍스트", "Maven이 마스터 비밀번호로 복호화", "-", "XML 텍스트", ["참조가 아니라 암호문"],
     ["https://maven.apache.org/guides/mini/guide-encryption.html"]),
  ],
  host_note="생성기 host xml: 임의 element/attribute. settings.xml 보간은 파일 전체 텍스트에 적용되는 것으로 문서화(`contents ... can be interpolated`)")

S("`gradle.properties`", ["Gradle (java.util.Properties)"], [],
  none_reason="Gradle은 gradle.properties를 Java Properties로 읽어 프로젝트 속성으로 넣음. 값 보간 문법은 문서에 없음 (`${X}`는 리터럴). 환경변수 주입은 파일 밖 ORG_GRADLE_PROJECT_<name>",
  host_note="생성기 host properties: 리터럴. 빌드 스크립트에서 `System.getenv(...)`를 쓰는 것은 .gradle 파일 기능")
SECTIONS[-1]["none_sources"] = ["https://docs.gradle.org/current/userguide/build_environment.html"]

S("`NuGet.config`", ["NuGet (dotnet, nuget.exe, MSBuild)"],
  [X("nuget_env_var",
     ["%NUGET_FEED_PASSWORD%", "%ContosoPassword%", "$NUGET_FEED_PASSWORD"],
     r"%[A-Za-z_][A-Za-z0-9_]*%|\$[A-Za-z_][A-Za-z0-9_]*",
     "모든 value 속성 (`<add key=... value=...>`, packageSourceCredentials의 Username/ClearTextPassword 등)", "NuGet이 설정 읽을 때 (3.4+)",
     "환경변수 이름", "XML 속성 값",
     ["문서: Windows `%VAR%`, Mac/Linux `$VAR`", "`Password`(ClearText 아님)는 DPAPI 암호문 (Windows 전용)", "`${VAR}` 형식은 문서에 없음"],
     ["https://learn.microsoft.com/en-us/nuget/consume-packages/configuring-nuget-behavior#L125",
      "https://learn.microsoft.com/en-us/nuget/reference/nuget-config-file#packagesourcecredentials"]),
  ],
  host_note="생성기 host xml: 임의 element. NuGet은 정해진 section의 `<add>`만 읽으므로 임의 element의 `%X%`는 해석 위치 아님")
SECTIONS[-1]["syntaxes"][0]["sources"][0] = "https://learn.microsoft.com/en-us/nuget/consume-packages/configuring-nuget-behavior"

S("Composer `auth.json`", ["Composer"], [],
  none_reason="auth.json(http-basic, github-oauth, bearer 등)은 JSON 값 그대로 사용. Composer의 `{$key}` 치환과 `~`/`$HOME` 확장은 문자열 config 값(주로 *-dir)에만 적용되고 auth 배열 값에는 적용 안 됨. 파일 밖 대안은 COMPOSER_AUTH 환경변수",
  host_note="생성기 host json: 리터럴")
SECTIONS[-1]["none_sources"] = ["https://github.com/composer/composer/blob/main/src/Composer/Config.php#L636-L645",
                                "https://github.com/composer/composer/blob/main/src/Composer/Config.php#L380-L392",
                                "https://getcomposer.org/doc/articles/authentication-for-private-packages.md"]

S("`~/.gem/credentials`", ["RubyGems (Gem::ConfigFile, YAML)"], [],
  none_reason="RubyGems는 credentials 파일을 YAML로만 읽음 (ERB/치환 없음). 키 값이 그대로 API key. 대안은 GEM_HOST_API_KEY 환경변수",
  host_note="생성기 host yaml: 리터럴")
SECTIONS[-1]["none_sources"] = ["https://github.com/rubygems/rubygems/blob/master/lib/rubygems/config_file.rb"]

PROM = "https://github.com/prometheus/prometheus/blob/main/docs/configuration/configuration.md"
S("`prometheus.yml`", ["Prometheus server"],
  [X("prometheus_external_labels_env",
     ["${CLUSTER}", "$CLUSTER", "${REGION}-prod"],
     r"[^\s$]*\$(?:[A-Za-z_][A-Za-z0-9_]*|\{[A-Za-z_][A-Za-z0-9_]*\})[^\s]*",
     "`global.external_labels` 값만", "설정 로드 시 (미정의 변수는 빈 문자열)", "환경변수 이름", "YAML 문자열",
     ["`$$`는 리터럴 `$`", "그 밖의 필드(password, bearer token 등)의 `${X}`는 리터럴"], [PROM + "#L84-L92"]),
   X("prometheus_file_fields",
     ["password_file: /etc/prometheus/secrets/password", "credentials_file: /var/run/secrets/kubernetes.io/serviceaccount/token",
      "client_secret_file: /etc/prometheus/oauth2_secret"],
     r"(?:password|credentials|auth_token|client_secret|username|key|secret_key|key_passphrase|client_certificate_key)_file: \S+",
     "`*_file` 필드 (basic_auth.password_file, authorization.credentials_file, oauth2.client_secret_file, tls_config.key_file 등)", "scrape/요청 시 파일 읽음",
     "파일 경로", "-", ["`<secret>` 필드(password 등)와 짝: 같은 블록에 둘 다 쓰면 안 됨"], [PROM]),
  ],
  host_note="생성기 host yaml: 최상위 임의 맵. external_labels 밖이라 `${X}`는 리터럴")

AM = "https://github.com/prometheus/alertmanager/blob/main/docs/configuration.md"
S("`alertmanager.yml`", ["Alertmanager"],
  [X("alertmanager_file_fields",
     ["slack_api_url_file: /etc/alertmanager/slack_url", "smtp_auth_password_file: /run/secrets/smtp", "opsgenie_api_key_file: /etc/alertmanager/opsgenie",
      "telegram_bot_token_file: /run/secrets/tg", "victorops_api_key_file: /run/secrets/vo", "wechat_api_secret_file: /run/secrets/wechat"],
     r"(?:alert_source_token|api_key|api_secret|api_url|app_token|auth_password|auth_secret|bot_token|chat_id|client_secret|credentials|mattermost_webhook_url|opsgenie_api_key|password|rocketchat_token|rocketchat_token_id|slack_api_url|slack_app_token|smtp_auth_password|smtp_auth_secret|telegram_bot_token|victorops_api_key|webhook_url|wechat_api_secret)_file: \S+",
     "`global`과 receiver 설정의 `*_file` 필드", "알림 전송 시 파일 읽음", "파일 경로", "-",
     ["`{{ .CommonLabels.x }}`는 알림 본문 Go 템플릿(`<tmpl_string>`)이지 비밀 참조 아님", "환경변수 확장 문법 없음 (문서에 없음)"],
     [AM]),
  ],
  host_note="생성기 host yaml: 최상위 임의 맵 → 리터럴")

GF = "https://github.com/grafana/grafana/blob/main/docs/sources/setup-grafana/configure-grafana/_index.md#L127-L170"
S("`grafana.ini`", ["Grafana server"],
  [X("grafana_variable_expansion",
     ["$__env{GF_DB_PASSWORD}", "${GF_DB_PASSWORD}", "$__file{/etc/secrets/gf_sql_password}", "$__vault{kv:secret/grafana/smtp:password}",
      "$__vault{database:database/creds/grafana:username}", "$__env{LOGDIR}/grafana"],
     r"[^\s$]*\$(?:__env\{[A-Za-z_][A-Za-z0-9_]*\}|__file\{[^}]+\}|__vault\{[a-z]+:[^:}]+:[^}]+\}|\{[A-Za-z_][A-Za-z0-9_]*\})[^\s]*",
     "모든 옵션 값", "grafana-server 시작 시", "env: 환경변수 이름; file: 경로(앞뒤 공백 제거); vault: `<engine>:<path>:<field>`", "INI 값",
     ["`$__vault`는 Enterprise 전용", "`$VAR`(중괄호 없음)는 문서에 없음", "GF_<SECTION>_<KEY> 환경변수는 파일 밖 덮어쓰기 (`__FILE` 접미사도 있음)"],
     [GF, "https://github.com/grafana/grafana/blob/main/docs/sources/setup-grafana/configure-security/configure-database-encryption/integrate-with-hashicorp-vault/index.md#L66-L100"],
     not_forms=["$GF_DB_PASSWORD"]),
  ],
  host_note="생성기 host ini: 임의 `[group]` 섹션. 확장은 '모든 옵션'에 적용된다고 문서화 → 임의 key 값도 문법상 해석")

S("`datadog.yaml`", ["Datadog Agent (secret backend)"],
  [X("datadog_enc_secret",
     ["ENC[datadog_api_key]", "ENC[/DatadogAgent/Production/ApiKey]", "ENC[My-Secrets;prodApiKey]", "ENC[file@/run/secrets/db_prod_password]",
      "ENC[k8s_secret@namespace/secret-name/key]", "ENC[datadog-keys;api_key;1]"],
     r"ENC\[[^\[\]\s]+\]",
     "datadog.yaml 과 check 설정 값 (secret_* 설정은 불가)", "Agent 시작 시 secret_backend_command / 내장 backend로 조회",
     "handle 문자열 (backend별: 이름, `secret;key`, `file@/path`, `k8s_secret@ns/name/key`)", "check 설정 예시는 큰따옴표",
     ["`ENC[]` 자체를 secret_backend_command 등 secret_* 에 쓸 수 없음", "Autodiscovery `%%env_VAR%%`는 integration 템플릿 문법 (datadog.yaml 값 아님)"],
     ["https://docs.datadoghq.com/agent/configuration/secrets-management/",
      "https://docs.datadoghq.com/containers/guide/template_variables/"]),
  ],
  host_note="생성기 host yaml: 최상위 임의 맵. ENC[]는 Agent 설정 값 전반에 적용 (문서상 secret_* 예외만 명시)")

S("`newrelic.yml`", ["New Relic Ruby agent (ERB 처리 후 YAML)", "New Relic Java agent"],
  [X("newrelic_ruby_erb",
     ["<%= ENV['NEW_RELIC_LICENSE_KEY'] %>", "<%= ENV.fetch('NEW_RELIC_LICENSE_KEY') %>", "'<%= license_key %>'"],
     r"'?<%=\s*(?:ENV\[(['\"])[A-Za-z_][A-Za-z0-9_]*\1\]|ENV\.fetch\((['\"])[A-Za-z_][A-Za-z0-9_]*\2[^)]*\)|[a-z_]+)\s*%>'?",
     "YAML 값 어디든 (Ruby agent: ERB 결과를 YAML로 파싱)", "Ruby 앱 시작 시 agent가 ERB 평가", "Ruby 식", "결과가 YAML 문자열이 되도록 따옴표 권장",
     ["Java agent 기본 newrelic.yml에도 `license_key: '<%= license_key %>'` 자리표시자가 있으나 Java agent가 ERB를 평가한다는 근거는 찾지 못함",
      "주석 줄의 ERB는 무시 (process_erb가 주석 줄을 지움)", "NEW_RELIC_LICENSE_KEY 환경변수는 파일 밖 대안"],
     ["https://github.com/newrelic/newrelic-ruby-agent/blob/dev/lib/new_relic/agent/configuration/yaml_source.rb#L95-L110",
      "https://github.com/newrelic/newrelic-java-agent/blob/main/newrelic-agent/src/main/resources/newrelic.yml#L16"], reader="New Relic Ruby agent"),
  ],
  host_note="생성기 host yaml: 최상위 임의 맵. Ruby agent라면 ERB는 파일 전체에 적용")

BEATS = "https://www.elastic.co/guide/en/beats/filebeat/current/using-environ-vars.html"
S("`filebeat.yml`", ["Filebeat / libbeat (go-ucfg)"],
  [X("beats_env_keystore",
     ["${ES_PWD}", "${ES_PWD:changeme}", "${ES_PWD:?You need to set ES_PWD}", "'${ES_HOSTS}'"],
     r"'?\$\{[A-Za-z_][A-Za-z0-9_.]*(?::\?[^}]*|:[^}]*)?\}'?",
     "모든 설정 값", "시작 시 YAML 파싱 전 치환 (keystore key도 같은 문법, keystore가 우선)", "환경변수 이름 또는 keystore key (대소문자 구분)", "필요하면 따옴표",
     ["`$${`/`$}`로 이스케이프", "기본값 구분자는 `:` (`:-` 아님): `${X:-d}`는 기본값 `-d`", "미정의 + 기본값 없음 → 빈 문자열"],
     [BEATS, "https://www.elastic.co/guide/en/beats/filebeat/current/keystore.html"], not_forms=["$${ES_PWD}"]),
  ],
  host_note="생성기 host yaml_dotted: 최상위 `group.key: value`. 치환은 파일 전체에 적용")

LSENV = "https://www.elastic.co/guide/en/logstash/current/environment-variables.html"
S("`logstash.conf` (플러그인 옵션)", ["Logstash pipeline config"],
  [X("logstash_env_keystore",
     ["${ES_PWD}", "${TCP_PORT:54321}", "\"${HOME}/file.log\""],
     r"\"?[^\"\s$]*\$\{[A-Za-z_][A-Za-z0-9_.]*(?::[^}]*)?\}[^\"\s]*\"?",
     "플러그인 옵션 값 (string, number, boolean, array, hash 모두)", "Logstash 시작 시 (keystore 먼저, 그다음 환경변수)", "환경변수/keystore key (대소문자 구분)", "보통 큰따옴표 문자열",
     ["미정의 변수는 설정 오류", "`%{field}`/`%{[a][b]}`는 이벤트 필드 sprintf (비밀 참조 아님)", "config.string 주석 안 `${}`도 평가됨"],
     [LSENV, "https://www.elastic.co/guide/en/logstash/current/keystore.html",
      "https://www.elastic.co/guide/en/logstash/current/event-dependent-configuration.html"], not_forms=["%{[api][token]}"]),
  ],
  host_note="생성기 host logstash: `mutate { add_field => { \"key\" => \"v\" } }` — 문서 예시와 같은 위치(add_field hash 값)라 `${X}`는 실제 치환")

S("`logstash.yml` / keystore (짧게)", ["Logstash settings"],
  [X("logstash_yml_env_keystore",
     ["${ES_PWD}", "${BATCH_DELAY:50}", "\"node_${LS_NODE_NAME}\""],
     r"\"?[^\"\s$]*\$\{[A-Za-z_][A-Za-z0-9_.]*(?::[^}]*)?\}[^\"\s]*\"?",
     "setting 값", "Logstash 시작 시 (keystore 우선)", "환경변수/keystore key", "-",
     ["pipelines.yml과 `-e`에서는 keystore 참조 미지원 (문서 명시)"],
     ["https://www.elastic.co/guide/en/logstash/current/logstash-settings-file.html", "https://www.elastic.co/guide/en/logstash/current/keystore.html"]),
  ],
  host_note="생성기 host yaml_dotted: `group.key: value`. `${X}`는 setting 값에서 치환")
