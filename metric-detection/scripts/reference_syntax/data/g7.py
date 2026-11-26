from common import *
MY = "https://dev.mysql.com/doc/refman/8.4/en/option-files.html"
S("`.my.cnf` / `my.cnf`", ["MySQL client/server option file parser (my_print_defaults 규칙)"],
  [X("mysql_include",
     ["!include /etc/mysql/secrets.cnf", "!includedir /etc/mysql/conf.d/"],
     r"!include(?:dir)? +/\S+",
     "줄 단위 지시자 (값 자리 아님)", "옵션 파일 읽을 때 다른 파일을 포함", "절대 경로", "-",
     ["값 안 `$VAR`/`${VAR}`는 리터럴 (이스케이프는 `\\b \\t \\n \\r \\\\ \\s`뿐)", "`login-path`는 .mylogin.cnf(암호화) 그룹 이름 지정"],
     [MY + "#option-file-inclusions", MY]),
  ],
  host_note="생성기 host ini: `[group]` + `key = value`. 값의 `${X}`는 리터럴. 알 수 없는 그룹은 프로그램이 읽지 않음")

S("`.pgpass`", ["libpq"], [],
  none_reason="한 줄 `hostname:port:database:username:password` 평문. 앞 4개 필드는 리터럴 또는 `*` 와일드카드, `:`와 `\\`는 `\\`로 이스케이프. 치환 문법 없음",
  host_note="NO_HOST(pgpass)")
SECTIONS[-1]["none_sources"] = ["https://www.postgresql.org/docs/current/libpq-pgpass.html"]

S("`redis.conf`", ["redis-server"],
  [X("redis_include_aclfile",
     ["include /etc/redis/secrets.conf", "aclfile /etc/redis/users.acl"],
     r"(?:include|aclfile) +/\S+",
     "최상위 지시자", "서버 시작 시 파일 읽음 (aclfile 안에 user/비밀번호 해시)", "경로 (include는 wildcard 가능)", "-",
     ["redis.conf에는 환경변수 확장이 없음: `requirepass ${REDIS_PASSWORD}`는 리터럴 비밀번호", "requirepass와 aclfile은 함께 못 씀"],
     ["https://github.com/redis/redis/blob/unstable/redis.conf#L22-L44", "https://github.com/redis/redis/blob/unstable/redis.conf#L1160-L1180"]),
  ],
  host_note="NO_HOST(redis: fixed directive set)")

S("`mongod.conf`", ["mongod / mongos (--configExpand 필요)"],
  [X("mongo_expansion_directive",
     ["certificateKeyFilePassword: {__exec: \"python /home/user/getPassword.py\", type: \"string\", trim: \"whitespace\"}",
      "certificateKeyFilePassword: {__rest: \"https://myrestserver.example.net/api/config/myCertKeyFilePassword\", type: \"string\"}",
      "__exec: \"python /home/myUserName/getFullConfig.py\""],
     r"(?:[A-Za-z]+: )?\{?__(?:exec|rest): \"[^\"]+\"(?:, (?:type|trim|digest|digest_key): \"[^\"]*\")*\}?",
     "개별 설정 값 자리(맵으로) 또는 파일 전체 최상위", "`--configExpand \"exec,rest\"`로 시작할 때만; 명령 출력/REST 응답으로 치환",
     "명령 문자열 / URL; type string|yaml, trim none|whitespace", "YAML 매핑",
     ["--configExpand 없으면 오류로 종료", "__exec 사용 시 파일 쓰기 권한, __rest 사용 시 읽기 권한 제한 필요", "`${VAR}` 환경변수 확장은 없음",
      "`security.keyFile`은 키 파일 경로"],
     ["https://www.mongodb.com/docs/manual/reference/expansion-directives/"]),
  ],
  host_note="생성기 host yaml: 최상위 임의 맵. 확장 지시자는 --configExpand로 시작할 때만 해석")

ESCFG = "https://www.elastic.co/docs/deploy-manage/deploy/self-managed/configure-elasticsearch"
S("`elasticsearch.yml`", ["Elasticsearch node"],
  [X("es_env_substitution", ["${HOSTNAME}", "${ES_NETWORK_HOST}", "${MY_ENV_VAR:defaultValue}"],
     r"[^\s$]*\$\{[A-Za-z_][A-Za-z0-9_.]*(?::[^}]*)?\}[^\s]*",
     "설정 값 (단순 문자열; 목록은 쉼표 문자열)", "노드 시작 시", "환경변수 이름", "-",
     ["미정의면 검증 실패 (기본값 `:` 문법으로 회피)", "secure 설정(비밀번호 등)은 keystore 전용: elasticsearch.yml에 `${}`로 keystore 값을 참조하는 문법 없음"],
     [ESCFG + "#environment-variable-substitution", "https://www.elastic.co/guide/en/elasticsearch/reference/current/secure-settings.html"]),
  ],
  host_note="생성기 host yaml_dotted: `group.key: value`. `${X}`는 값 전체/일부에서 치환")

S("`kibana.yml`", ["Kibana server"],
  [X("kibana_env_substitution", ["${MY_ENV_VAR}", "${KIBANA_ENCRYPTION_KEY}", "${ES_PASSWORD:changeme}"],
     r"[^\s$]*\$\{[A-Za-z_][A-Za-z0-9_.]*(?::[^}]*)?\}[^\s]*",
     "설정 값", "Kibana 시작 시", "환경변수 이름", "-",
     ["미정의면 검증 실패 (`${X:default}`로 회피)", "kibana-keystore 값은 yml에서 참조하지 않고 같은 setting 이름으로 자동 적용",
      "Docker 이미지는 대문자_밑줄 환경변수를 CLI 인자로 바꿈 (파일 밖)"],
     ["https://www.elastic.co/docs/deploy-manage/deploy/self-managed/configure-kibana",
      "https://www.elastic.co/guide/en/kibana/current/secure-settings.html", "https://www.elastic.co/guide/en/kibana/current/docker.html"]),
  ],
  host_note="생성기 host yaml_dotted. 치환은 모든 설정 값")

RMQ = "https://github.com/rabbitmq/rabbitmq-website/blob/main/docs/configure.md"
S("`rabbitmq.conf`", ["RabbitMQ (cuttlefish)"],
  [X("rabbitmq_env_interpolation", ["$(SEED_USER_PASSWORD)", "$(SEED_USERNAME)", "deployment-$(DEPLOYMENT_ID)"],
     r"[^\s$]*\$\([A-Za-z_][A-Za-z0-9_]*\)[^\s]*",
     "값 (전체 또는 일부)", "파일 파싱·검증 전에 문자열로 치환", "환경변수 이름", "-",
     ["`${VAR}`는 rabbitmq.conf 문법 아님", "`encrypted:<base64>`는 암호화 값 (참조 아님)", "advanced.config의 `{encrypted,<<\"...\">>}`도 암호문"],
     [RMQ + "#env-variable-interpolation", RMQ + "#configuration-encryption"], not_forms=["${SEED_USER_PASSWORD}"]),
  ],
  host_note="생성기 host sysctl: `group.key = value`. `$(X)`는 파싱 전 문자열 치환이라 어떤 값에서도 치환")

KCP = "https://github.com/apache/kafka/blob/trunk/docs/configuration/configuration-providers.md"
S("Kafka `server.properties`", ["Kafka (AbstractConfig + ConfigTransformer)"],
  [X("kafka_config_provider",
     ["${file:/etc/kafka/secrets.properties:ssl.keystore.password}", "${fileProvider:/path/to/connector-credentials.properties:dbPassword}",
      "${envVarProvider:KAFKA_SSL_PASSWORD}", "${dirProvider:/etc/kafka/secrets:keystore-password}"],
     r"\$\{[^}:]*?:(?:[^}]*?:)?[^}]*?\}",
     "모든 설정 값 (`config.providers=<alias>` + `config.providers.<alias>.class=...` 선언 필요)", "설정 파싱 시 provider가 조회",
     "`${<alias>:[<path>:]<key>}`; alias는 사용자가 정함 (file/env/dir 고정 아님)", "-",
     ["provider 선언이 없으면 `${...}`는 리터럴", "EnvVarConfigProvider는 allowlist.pattern, File/DirectoryConfigProvider는 allowed.paths로 제한",
      "`${VAR}`(콜론 없음)는 provider 문법 아님"],
     [KCP, "https://github.com/apache/kafka/blob/trunk/clients/src/main/java/org/apache/kafka/common/config/ConfigTransformer.java#L35-L58",
      "https://github.com/apache/kafka/blob/trunk/clients/src/main/java/org/apache/kafka/common/config/provider/EnvVarConfigProvider.java#L36-L37",
      "https://github.com/apache/kafka/blob/trunk/clients/src/main/java/org/apache/kafka/common/config/provider/FileConfigProvider.java#L47-L53"],
     not_forms=["${KAFKA_SSL_PASSWORD}"]),
  ],
  host_note="생성기 host properties: `group.key=value`. provider 선언이 같은 파일에 있으면 임의 key 값도 변환 대상")

S("JAAS `.conf`", ["JDK sun.security.provider.ConfigFile (PropertyExpander)", "Kafka sasl.jaas.config (properties 안)"],
  [X("jaas_system_property_expansion", ["${user.home}/kafka.keytab", "${kafka.client.password}", "${/}"],
     r"[^\s\"$]*\$\{(?!\{)[^}]+\}[^\s\"]*",
     "LoginModule option 값 (`key=\"value\"`)", "JAAS 설정 로드 시 (policy.expandProperties 기본 true)", "Java 시스템 속성 이름 (`-Dname=`), `${/}`는 파일 구분자",
     "큰따옴표 option 값 안",
     ["환경변수가 아니라 시스템 속성", "`${{...}}`는 확장 안 함 (리터럴)", "미정의 속성은 오류 또는 빈 문자열 (strict 여부에 따름)", "`keyTab=\"/path\"`는 keytab 파일 경로 참조"],
     ["https://docs.oracle.com/en/java/javase/21/docs/api/jdk.security.auth/com/sun/security/auth/login/ConfigFile.html",
      "https://github.com/openjdk/jdk/blob/master/src/java.base/share/classes/sun/security/util/PropertyExpander.java#L78-L130",
      "https://github.com/openjdk/jdk/blob/master/src/java.base/share/classes/sun/security/provider/ConfigFile.java#L185-L190"],
     not_forms=["${{kafka.client.password}}"]),
  ],
  host_note="생성기 host jaas: `Name { LoginModule required key=\"v\"; };`. 값의 `${prop}`는 시스템 속성 확장")

NGX = "https://nginx.org/en/docs/ngx_core_module.html#env"
S("`nginx.conf`", ["nginx", "docker nginx 이미지 entrypoint (envsubst 템플릿)"],
  [X("nginx_runtime_variable", ["$http_authorization", "$api_token", "${api_token}", "\"Bearer $api_token\""],
     r"\"[^\"]*\$(?:[a-z_][a-z0-9_]*|\{[a-z_][a-z0-9_]*\})[^\"]*\"|[^\s\"$;]*\$(?:[a-z_][a-z0-9_]*|\{[a-z_][a-z0-9_]*\})[^\s\";]*",
     "변수를 지원하는 directive 인자만 (proxy_set_header, set, map, auth_basic 등)", "요청 처리 시 (설정 로드 시 아님)",
     "nginx 변수 (`set`/`map`으로 정의하거나 내장 `$http_*` 등)", "-",
     ["nginx 변수는 OS 환경변수가 아님 (env directive는 worker에 환경변수를 넘길 뿐 설정에서 읽지 못함)",
      "FAQ: 변수를 템플릿 매크로로 쓰지 말 것", "`env NAME=value;`의 value는 리터럴"],
     ["https://nginx.org/en/docs/varindex.html", NGX, "https://nginx.org/en/docs/faq/variables_in_config.html"]),
   X("nginx_docker_envsubst_template", ["${NGINX_PORT}", "${API_TOKEN}"], r"\$\{[A-Za-z_][A-Za-z0-9_]*\}",
     "`/etc/nginx/templates/*.template` 파일 전체 (nginx.conf 자체 아님)", "컨테이너 시작 시 envsubst가 conf.d로 출력", "환경변수 이름", "-",
     ["템플릿이 아닌 nginx.conf의 `${x}`는 nginx 변수 참조로 해석됨 (미정의면 설정 오류)"],
     ["https://github.com/docker-library/docs/blob/master/nginx/content.md#L74-L103"],
     reader="docker nginx image"),
   X("nginx_file_refs", ["auth_basic_user_file conf/htpasswd;", "include /etc/nginx/secrets/*.conf;"], r"(?:auth_basic_user_file|include) +[^\s;]+;",
     "지시자", "설정 로드 시 파일 읽음", "경로", "-", [],
     ["https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html#auth_basic_user_file", "https://nginx.org/en/docs/ngx_core_module.html#include"]),
  ],
  host_note="생성기 host nginx: 파일 맨 위 `env NAME=value;` (main context). env 값에는 변수 확장이 없음 → `env X=$api_token;`은 리터럴 `$api_token`")

S("`.htpasswd`", ["Apache htpasswd / nginx auth_basic"], [],
  none_reason="`user:hash` 줄뿐. 참조 문법 없음", host_note="NO_HOST(htpasswd)")
SECTIONS[-1]["none_sources"] = ["https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html#auth_basic_user_file"]

HAP = "https://github.com/haproxy/haproxy/blob/master/doc/configuration.txt"
S("`haproxy.cfg`", ["HAProxy"],
  [X("haproxy_env_var",
     ["\"$HAPROXY_USER\"", "\"${STATS_PASSWORD}\"", "\"${LOCAL_SYSLOG-127.0.0.1}:514\"", "\"fd@${FD_APP1}\"", "\"${BACKENDS[*]}\""],
     r"\"[^\"]*\$(?:[A-Za-z_][A-Za-z0-9_]*|\{[A-Za-z_][A-Za-z0-9_]*(?:-[^}]*|\[\*\])?\})[^\"]*\"",
     "큰따옴표 안 인자 어디든 (global setenv 포함)", "설정 파싱 시", "영숫자+`_`, 숫자 시작 불가", "반드시 큰따옴표 (작은따옴표/따옴표 없음은 리터럴)",
     ["기본값 `-`는 미존재만 대체 (빈 값은 아님)", "큰따옴표 안 리터럴 `$`는 `\\$`", "`userlist`의 `password $6$...`는 crypt 해시 (참조 아님)"],
     [HAP + "#L936-L960", HAP + "#L750-L765"], not_forms=["'${STATS_PASSWORD}'", "${STATS_PASSWORD}"]),
  ],
  host_note="생성기 host haproxy: global 섹션 `setenv NAME value` (값은 큰따옴표 또는 없음). 큰따옴표면 `\"${OTHER}\"`가 실제 확장됨")

TRF = "https://github.com/traefik/traefik/blob/v3.3/docs/content/providers/file.md"
S("`traefik.yml`", ["Traefik (static/install config)", "Traefik file provider (dynamic config)"],
  [X("traefik_go_template_env", ["{{ env \"MY_ENV_VAR\" }}", "{{ env \"BASIC_AUTH_USERS\" }}"],
     r"\{\{-? *env \"[A-Za-z_][A-Za-z0-9_]*\" *-?\}\}",
     "file provider가 읽는 dynamic 설정 파일만", "dynamic 설정 로드 시 Go template + sprig", "환경변수 이름", "YAML에서는 따옴표로 감싸기",
     ["Traefik 메인 static 설정 파일(traefik.yml)에서는 템플릿이 동작하지 않음 (문서 명시) → 리터럴"],
     [TRF + "#L198-L220"]),
   X("traefik_file_refs", ["usersFile: /etc/traefik/users", "storage: /letsencrypt/acme.json", "CF_API_EMAIL_FILE=/run/secrets/traefik_cf-api-email"],
     r"(?:usersFile|storage): \S+|[A-Z][A-Z0-9_]*_FILE=\S+",
     "basicAuth/digestAuth `usersFile`, ACME `storage`, lego 환경변수 `_FILE` (파일 밖)", "로드 시 파일 읽음", "경로", "-",
     ["`_FILE` 변형은 환경변수 이름이라 traefik.yml 값 아님"],
     ["https://doc.traefik.io/traefik/reference/routing-configuration/http/middlewares/basicauth/",
      "https://github.com/traefik/traefik/blob/v3.3/docs/content/https/acme.md#L309-L313"]),
  ],
  host_note="생성기 host yaml: 최상위 임의 맵 (static 파일). `{{ env \"X\" }}`는 static 파일에서 리터럴")

S("`acme.json`", ["Traefik ACME storage"], [],
  none_reason="Traefik이 써 넣는 인증서/계정 키 저장소(JSON). 참조 문법 없음, 값 자체가 키/인증서",
  host_note="생성기 host json: 리터럴")
SECTIONS[-1]["none_sources"] = ["https://github.com/traefik/traefik/blob/v3.3/docs/content/https/acme.md"]

HTC = "https://httpd.apache.org/docs/2.4/configuring.html#syntax"
S("`httpd.conf`", ["Apache httpd"],
  [X("httpd_define_env_var", ["${DB_PASSWORD}", "${APACHE_RUN_USER}", "${SSL_DIR}/server.key"],
     r"[^\s$]*\$\{[^:}\s]+\}[^\s]*",
     "설정 줄 어디든", "설정 파싱 시 (Define 값 → 시작 전 셸 환경변수 순)", "Define 이름 또는 환경변수 (`:` 불가)", "-",
     ["SetEnv로 정의한 변수는 설정 확장에 못 씀 (너무 늦음)", "못 찾으면 `${VAR}` 그대로 남고 경고", "`$VAR`(중괄호 없음)는 리터럴",
      "`%{ENV:VAR}`는 mod_rewrite/ap_expr 요청 시점 문법"],
     [HTC, "https://httpd.apache.org/docs/2.4/mod/core.html#define"], not_forms=["$DB_PASSWORD"]),
   X("httpd_passphrase_exec", ["SSLPassPhraseDialog exec:/usr/local/bin/ssl-pass.sh"], r"SSLPassPhraseDialog exec:/\S+",
     "SSLPassPhraseDialog", "시작 시 외부 프로그램으로 개인키 암호문구 획득", "실행 파일 경로", "-", [],
     ["https://httpd.apache.org/docs/2.4/mod/mod_ssl.html#sslpassphrasedialog"]),
  ],
  host_note="생성기 host apache: `SetEnv NAME value`. SetEnv 값의 `${OTHER}`는 파싱 시 Define/시작 환경변수로 확장됨")
