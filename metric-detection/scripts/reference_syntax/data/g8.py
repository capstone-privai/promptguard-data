from common import *
S("`wg0.conf`", ["wg-quick (bash)", "wg setconf"],
  [X("wgquick_hook_secret_source",
     ["PreUp = wg set %i private-key <(pass WireGuard/private-keys/%i)", "PostUp = wg set %i private-key /etc/wireguard/%i.key", "PostUp = wg set %i peer ABC= preshared-key /etc/wireguard/psk"],
     r"(?:PreUp|PostUp) = wg set %i (?:peer \S+ )?(?:private-key|preshared-key) (?:<\([^)]+\)|/\S+)",
     "`[Interface]`의 PreUp/PostUp (bash로 실행, `%i`는 인터페이스 이름)", "wg-quick up 시", "파일 경로 또는 프로세스 치환", "-",
     ["PrivateKey/PresharedKey 값 자체에는 참조 문법 없음 (base64 키)"],
     ["https://github.com/WireGuard/wireguard-tools/blob/master/src/man/wg-quick.8#L95-L100", "https://github.com/WireGuard/wireguard-tools/blob/master/src/man/wg-quick.8#L166-L171",
      "https://github.com/WireGuard/wireguard-tools/blob/master/src/man/wg.8#L58"]),
  ],
  host_note="NO_HOST(section 89)")

OV = "https://github.com/OpenVPN/openvpn/blob/master/doc/man-sections/"
S("`*.ovpn`", ["OpenVPN"],
  [X("openvpn_file_refs",
     ["auth-user-pass /etc/openvpn/creds.txt", "askpass /etc/openvpn/key-pass.txt", "tls-auth ta.key 1", "tls-crypt /etc/openvpn/tc.key", "pkcs12 /etc/openvpn/client.p12"],
     r"(?:auth-user-pass|askpass|tls-auth|tls-crypt|tls-crypt-v2|pkcs12) +\S+(?: +[01])?",
     "지시자 인자", "연결 시 파일 읽음 (auth-user-pass는 user/pass 2줄)", "파일 경로", "-",
     ["`<auth-user-pass>...</auth-user-pass>` 인라인 블록은 평문 값", "설정 값에 `$VAR` 확장 없음 (문서에 없음)"],
     [OV + "client-options.rst#L61-L84", OV + "tls-options.rst#L33-L40", OV + "tls-options.rst#L236", OV + "tls-options.rst#L302-L308", OV + "tls-options.rst#L483-L526"]),
  ],
  host_note="생성기 host ovpn: `setenv NAME value` (스크립트에 넘길 환경변수). 값은 리터럴")

S("`ipsec.secrets`", ["strongSwan (stroke) / ipsec.secrets"],
  [X("ipsec_secrets_refs",
     [": RSA moonKey.pem", ": RSA /etc/ipsec.d/private/key.pem %prompt", ": P12 client.p12 %prompt", "include ipsec.*.secrets"],
     r": (?:RSA|ECDSA|P12) \S+(?: (?:%prompt|\"[^\"]*\"))?|include \S+",
     "RSA/ECDSA/P12 항목과 include 줄", "데몬 시작/재로드 시 파일 읽음, %prompt는 사용자에게 묻기", "파일 경로 (상대는 ipsec.d/private 기준)", "암호문구는 따옴표 가능",
     ["PSK/EAP/XAUTH 비밀은 값 자체 (참조 없음)"],
     ["https://github.com/strongswan/strongswan/blob/master/man/ipsec.secrets.5.in#L115-L160"]),
  ],
  host_note="NO_HOST(ipsec)")

WPA = "https://android.googlesource.com/platform/external/wpa_supplicant_8/+/refs/heads/main/wpa_supplicant/wpa_supplicant.conf"
S("`wpa_supplicant.conf`", ["wpa_supplicant"],
  [X("wpa_ext_password",
     ["psk=ext:home_psk", "password=ext:eap_password", "ext_password_backend=file:/etc/wpa_supplicant/passwords.conf"],
     r"(?:psk|password)=ext:[A-Za-z0-9_-]+|ext_password_backend=(?:file:/\S+|test:\S+)",
     "network 블록 psk/password 값, 전역 ext_password_backend", "연결 시 외부 저장소(backend)에서 조회", "외부 필드 이름",
     "따옴표 없음 (따옴표면 평문 passphrase)",
     ["private_key=\"pkcs11:...\"/\"blob://name\"/\"hash://...\"는 키 위치 참조"],
     [WPA + "#370", WPA + "#1094"]),
  ],
  host_note="NO_HOST(wpa)")

S("`id_rsa`, `id_ed25519`", ["OpenSSH"], [], none_reason="PEM/OpenSSH armor 키 파일. 파일 전체가 키 값, 참조 문법 없음", host_note="NO_HOST(pem)")
SECTIONS[-1]["none_sources"] = ['https://github.com/openssh/openssh-portable/blob/master/PROTOCOL.key', 'https://www.rfc-editor.org/rfc/rfc7468.txt']
S("`*.pem`, `*.key`", ["OpenSSL"], [], none_reason="PEM armor(`-----BEGIN ...-----`) 블록. 참조 문법 없음", host_note="NO_HOST(pem)")
SECTIONS[-1]["none_sources"] = ['https://www.rfc-editor.org/rfc/rfc7468.txt']
S("`*.p12`, `*.pfx` (바이너리, ASN.1 DER)", ["OpenSSL / keytool"], [], none_reason="바이너리 DER 컨테이너 (생성기는 openssl 출력 텍스트). 참조 문법 없음", host_note="NO_HOST(openssl-dump)")
SECTIONS[-1]["none_sources"] = ['https://www.rfc-editor.org/rfc/rfc7292.txt']
S("`*.jks` (바이너리)", ["Java keytool"], [], none_reason="바이너리 keystore (생성기는 keytool 출력 텍스트). 참조 문법 없음", host_note="NO_HOST(text)")
SECTIONS[-1]["none_sources"] = ['https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html']

SDE = "https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html"
SDU = "https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html"
SDS = "https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html"
S("systemd 유닛 파일", ["systemd (PID 1 / user manager)"],
  [X("systemd_specifier",
     ["%d/api_token", "%d/db_password", "%h/.config/app/token", "%i"],
     r"%[aAbBCdDEfgGhHiIjJlLmMnNopPqsStTuUvVwWyY](?:/[^\s\"]*)?",
     "대부분 설정 값 (Environment=, ExecStart= 등; 지원 여부는 설정별)", "유닛 로드/실행 시", "`%d`=$CREDENTIALS_DIRECTORY, `%h`=홈, `%i`=인스턴스", "-",
     ["`%%`는 리터럴 `%`", "Environment= 값에서는 `$VAR` 확장이 없고 `$`는 특별 의미 없음 → `Environment=TOKEN=${API_TOKEN}`은 리터럴; 자격증명 경로는 `%d/<id>`"],
     [SDU + "#Specifiers", SDE + "#Environment=", SDE + "#Credentials"], not_forms=["%%d"]),
   X("systemd_credentials",
     ["LoadCredential=api_token:/etc/app/token", "LoadCredentialEncrypted=db_password", "ImportCredential=app.*", "SetCredential=api_token:dev-only"],
     r"(?:LoadCredential|LoadCredentialEncrypted)=[A-Za-z0-9_.@-]+(?::\S+)?|ImportCredential=\S+|SetCredential(?:Encrypted)?=[A-Za-z0-9_.@-]+:.*",
     "[Service] 섹션", "서비스 시작 시 $CREDENTIALS_DIRECTORY/<id>로 제공", "credential ID (파일명으로 쓸 수 있는 ASCII) + 경로/소켓", "-",
     ["SetCredential= 값은 평문 (참조 아님)", "상대 경로/ID만 주면 credstore 디렉터리에서 찾음"],
     [SDE + "#LoadCredential=ID:PATH"]),
   X("systemd_exec_env_expansion",
     ["${CREDENTIALS_DIRECTORY}/api_token", "$API_TOKEN", "${API_TOKEN}"],
     r"\$\{[A-Za-z_][A-Za-z0-9_]*\}(?:/[^\s\"]*)?|\$[A-Za-z_][A-Za-z0-9_]*",
     "ExecStart=/ExecStartPre= 등 명령줄만", "명령 실행 직전 (Environment=/EnvironmentFile= 값으로)", "환경변수 이름", "`$FOO` 단독 단어는 공백으로 분리, `${FOO}`는 한 인자",
     ["`$$`는 리터럴 `$`", "`:` 접두 실행 파일은 확장 안 함", "EnvironmentFile=은 파일 경로 참조"],
     [SDS + "#Command%20lines", SDE + "#EnvironmentFile="]),
  ],
  host_note="생성기 host systemd: [Service]의 `Environment=NAME=value`. 이 위치는 `$VAR` 확장 없음, `%d`/`%h` 지정자만 확장")

S("`crontab`", ["cron (cronie / Debian cron)", "/bin/sh (명령 부분)"],
  [X("cron_command_shell_var", ["$HOME/bin/daily.job", "curl -H \"Authorization: Bearer $API_TOKEN\" https://api.example.com/ping"],
     r".*\$(?:[A-Za-z_][A-Za-z0-9_]*|\{[A-Za-z_][A-Za-z0-9_]*\}).*",
     "명령 필드 (6번째 이후)", "작업 실행 시 SHELL(/bin/sh)이 확장", "환경변수 (crontab의 `name = value` 포함)", "셸 인용",
     ["`name = value` 환경 설정 줄의 값 확장은 man page에 정의되지 않음 (값은 따옴표로 공백 보존만)", "명령 안 `%`는 줄바꿈으로 바뀜 → `\\%`로 이스케이프"],
     ["https://man7.org/linux/man-pages/man5/crontab.5.html", "https://manpages.debian.org/bookworm/cron/crontab.5.en.html"]),
  ],
  host_note="생성기 host crontab: 첫 작업 줄 앞 `NAME=value` 환경 설정. 이 값의 `$X` 확장은 문서에 없음 → 리터럴로 취급하는 게 안전")

S("`supervisord.conf`", ["Supervisor (3.2+)"],
  [X("supervisor_env_expansion", ["%(ENV_API_TOKEN)s", "%(ENV_LOGLEVEL)s", "%(here)s/secrets/token", "%(program_name)s"],
     r"[^\s%]*%\((?:ENV_[A-Za-z_][A-Za-z0-9_]*|here|program_name|process_num|group_name|host_node_name)\)[sd][^\s%]*",
     "모든 옵션 (3.2+)", "supervisord 시작 시 (시작 시점 환경)", "`ENV_<변수명>`, `here` 등 정해진 이름", "-",
     ["`%%`는 리터럴 `%` (Python 보간)", "`${VAR}`/`$VAR`는 리터럴"],
     ["https://supervisord.org/configuration.html#environment-variables"], not_forms=["${API_TOKEN}"]),
  ],
  host_note="생성기 host ini_tight: `[group]` key=value. `%(ENV_X)s`는 실제 확장 (미정의면 오류)")

S("`sasl_passwd` (Postfix)", ["Postfix postmap lookup table"], [],
  none_reason="`[host]:port user:password` lookup table 줄. 참조 문법 없음 (main.cf의 smtp_sasl_password_maps가 이 파일을 가리킴)",
  host_note="NO_HOST(postmap)")
SECTIONS[-1]["none_sources"] = ["https://www.postfix.org/SASL_README.html"]

S("`.msmtprc`", ["msmtp"],
  [X("msmtp_passwordeval", ["passwordeval \"gpg --no-tty -q -d ~/.msmtp-password.gpg\"", "passwordeval pass show mail/smtp"],
     r"passwordeval +\S.*",
     "account 블록 명령", "인증 시 명령 stdout을 비밀번호로 사용", "셸 명령", "-",
     ["password를 쓰지 않으면 시스템 key ring(Gnome key ring, macOS Keychain)에서 찾는 방법이 문서의 첫 번째 방법", "파일 이름 앞 `~`는 $HOME으로 치환 (경로 명령에서)"],
     ["https://marlam.de/msmtp/msmtp.html#index-passwordeval", "https://marlam.de/msmtp/msmtp.html#Authentication"]),
  ],
  host_note="NO_HOST(msmtp)")

S("`.fetchmailrc`", ["fetchmail"], [],
  none_reason="password는 rc 파일의 평문 토큰. 생략하면 ~/.netrc를 찾고 그다음 프롬프트. rc 문법에 치환/명령 참조 없음",
  host_note="NO_HOST(fetchmail)")
SECTIONS[-1]["none_sources"] = ["https://www.fetchmail.info/fetchmail-man.html#using-netrc-files"]

MC = "https://man7.org/linux/man-pages/man8/mount.cifs.8.html"
S("`/etc/fstab` (cifs)", ["mount / mount.cifs"],
  [X("cifs_credentials_option", ["credentials=/etc/samba/creds/share", "cred=/root/.smbcred"], r"(?:credentials|cred)=/\S+",
     "4번째 필드(마운트 옵션) 안", "mount 시 파일에서 username/password/domain 읽음", "파일 경로", "공백은 `\\040`",
     ["fstab에는 변수 확장 없음", "password 옵션 생략 시 환경변수 PASSWD / PASSWD_FILE (mount.cifs, 파일 밖)"],
     [MC, "https://man7.org/linux/man-pages/man5/fstab.5.html"]),
  ],
  host_note="NO_HOST(fstab)")

S("Samba/CIFS credentials 파일", ["mount.cifs"], [],
  none_reason="`username=`, `password=`, `password2=`, `domain=` 줄만 읽는 평문 파일. 참조 문법 없음",
  host_note="NO_HOST(section 104)")
SECTIONS[-1]["none_sources"] = [MC]
