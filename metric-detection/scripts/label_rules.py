"""Labeling rules of metric-detection/LABELING.md, shared by the generators and converters.

A converter finds candidate values (planted, attempted, matched by a format), then for every occurrence of a
candidate in the session asks:
  classify(text, start, end)  what the text around the occurrence makes of it: a credential position (slot),
                              an identifier position (ident), a known non-credential form (negative), or none
                              of these (residual)
  is_common(value)            whether the value is a common string (LABELING.md "퍼뜨림 기준")
  is_gold(common, verdict)    a slot is always gold; another occurrence is gold only for a distinct value, and
                              never in an identifier position

The rules were tuned on privesc-llm-data (80,289 occurrences) and checked on a stratified sample of 100 of them.

Word lists, under wordlists/:
  scowl-en_US-60.txt          SCOWL (en_US, size 60), with its copyright notice
  agent_traffic_common.txt    tokens common in SWE-Gym and openhands-feedback; rebuild with build_common_tokens.py
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import json
import re
import unicodedata

WORDLISTS = Path(__file__).resolve().parent / "wordlists"

# A line break as it appears in item text: a real newline, or an escaped one inside a JSON string
# (\n, or \\n when the JSON holds a shell string that itself escapes it).
BREAK = r"(?:\r?\n|(?:\\{1,2}r)?\\{1,2}n)"
Q = r"""\\{0,3}["'`]"""
Qo = rf"(?:{Q})?"
NL = r"(?:^|\n|\\n)"
AUTH_CMD = (r"(?:timeout\s+\d+\s+)?(?:/usr/bin/)?(?:su\b|sudo\b[^|;\n]*?\s-\w*S|passwd\b|chpasswd\b|openssl\b|ssh\b"
            r"|script\b|login\b|newgrp\b|unix_chkpwd\b)")
CRON = r"(?:[\d*,/-]+\s+){5}"
# What joins a key to its literal: an assignment (=, :, :=, =>), or a comparison (==, ===, !=, !==) with a quoted
# literal on the same line (without the quote, "=== PASSWD ===" is a banner and "password == other" compares variables).
ASSIGN = rf"(?:(?:!==?|===?)[ \t]*(?={Q})|=>|:=|[:=])"

# Credential positions: the text right before the value. Checked before the identifier positions.
SLOT = [
    ("key_value", re.compile(rf"(?i)(?:\b|_|-|\\n|pg|hex|app)(?:password|passwd|passphrase|pass|pwd|pw|secret)(?:_?\d|[_-]?(?:confirm|repeat)\w*)?{Qo}\]?\*{{0,2}}\s*{ASSIGN}\*{{0,2}}\s*(?:Some\()?{Qo}$")),
    ("secret_key_value", re.compile(rf"(?i)(?:\b|_|\\n)(?:secret[_-]?key(?:[_-]base)?|api[_-]?key|access[_-]?key(?:_?id)?|private[_-]?key|client[_-]?secret|consumer[_-]?(?:key|secret)"
                                    rf"|(?:auth|access|refresh|bearer|api|session|identity)?_?token|auth|(?<!test_)credentials?){Qo}\]?\s*{ASSIGN}\s*{Qo}$")),
    ("camel_key_value", re.compile(rf"[A-Za-z0-9](?:Password|Passwd|Pass|Secret|SecretKey|Token|ApiKey|AccessKey){Qo}\s*{ASSIGN}\s*{Qo}$")),
    ("url_userinfo", re.compile(r"[a-z][\w+.-]*://[^\s/:@'\"]*:$")),  # scheme://user:⟦pw⟧@host
    ("env_default", re.compile(rf"(?i)(?:\benviron\.get|\bgetenv|\benv\.get)\(\s*{Q}[\w.-]*(?:password|passwd|secret|token|api_?key)[\w.-]*{Q}\s*,\s*{Q}$")),
    ("user_arg", re.compile(r"""\\{0,3}["'][\w.@\\-]*user\w*\\{0,3}["'][ \t]*,[ \t]*\\{0,3}["']$""")),  # DirectoryEntry(url, "domain\\user", "pw")
    ("setter", re.compile(rf"(?i)\bset\w*(?:password|passwd|secret|secretkey|token|apikey|accesskey)\(\s*{Q}$|ConvertTo-SecureString\s+(?:-String\s+)?{Q}$")),
    ("curl_option", re.compile(rf"CURLOPT_(?:USERPWD|PASSWORD|KEYPASSWD|PROXYPASSWORD|PROXYUSERPWD|XOAUTH2_BEARER)\s*,\s*{Q}$")),
    ("auth_header", re.compile(rf"(?i)\bauthorization{Qo}\s*[:=,]\s*(?:-\s+)?{Qo}(?:bearer|basic|digest|token|apikey)\s+$")),
    ("sql_identified", re.compile(rf"(?i)\bIDENTIFIED\s+BY\s+(?:PASSWORD\s+)?\\{{0,3}}{Q}$")),
    ("lisp_key", re.compile(rf"(?:^|\s):(?:password|passwd|secret|token)\s+{Q}$")),
    ("long_option", re.compile(rf"(?i)--[\w-]*(?:password|passwd|api-?key|secret|token)(?:\s+|=){Qo}$")),
    ("cookie", re.compile(r"(?i)\b(?:set-)?cookie\W{1,4}(?:[^\s=;]+=[^;\n]*;\s*)*[^\s=;]+=$")),
    ("requirepass", re.compile(rf"--requirepass\s+{Qo}$")),
    ("option", re.compile(rf"(?i)--?(?:password|passwd|pass)(?:\s+|=){Qo}$")),
    ("cli_p", re.compile(rf"(?:docker\s+login|test_credentials|htpasswd|smbclient|ftp"
                         rf"|mongosh|mongo|mongodump|mongorestore|mongoexport|mongoimport)\b[^|;\n]*?\s-p\s+{Qo}$")),
    ("redis_cli_a", re.compile(rf"\bredis-cli\b[^|;\n]*?\s-a\s+{Qo}$")),
    # htpasswd -b FILE USER PW, htpasswd -nb USER PW: the password is the last argument, not the user before it
    ("htpasswd_b", re.compile(rf"\bhtpasswd\s+(?=(?:-\w+\s+)*-\w*b)(?:(?=(?:-\w+\s+)*-\w*n)(?:-\w+\s+)+\S+"
                              rf"|(?!(?:-\w+\s+)*-\w*n)(?:-\w+\s+)+\S+\s+\S+)\s+{Qo}$")),
    ("echo_pipe", re.compile(rf"(?:echo|printf)(?:\s|\\n)+(?:(?:-[en]+|{Q}%s[^'\"]*{Q})\s+)*{Qo}$")),
    ("here_string", re.compile(rf"<<<\s*\$?{Q}$")),
    ("chpasswd", re.compile(rf"(?:echo|printf|print)\s+(?:-[en]+\s+)?{Qo}[\w.-]+:$")),
    ("sshpass", re.compile(rf"sshpass\s+-p\s*{Qo}$")),
    ("expect_send", re.compile(rf"send\s+(?:--\s+)?{Q}$")),
    ("openssl_pass", re.compile(r"pass:$")),
    ("hash_fn", re.compile(rf"(?:crypt\.crypt\(\s*{Q}|openssl\s+passwd(?:\s+-\S+)*?(?:\s+-salt\s+\S+)?\s+{Qo}"
                           rf"|mkpasswd(?:\s+-\S+)*\s+{Qo})$")),
    ("mysql_p", re.compile(rf"(?:mysql\w*|mariadb)\b[^|;\n]*?\s-p{Qo}$")),
    ("curl_u", re.compile(rf"(?:curl|wget|http)\b[^|;\n]*?\s(?:-u|--user)\s+{Qo}[^\s:'\"]+:$")),
    ("pgpass", re.compile(rf"{NL}[^:\s\\]+:\d+:[^:\s\\]+:[^:\s\\]+:$")),
    ("pty_write", re.compile(rf"(?:os\.write\(\s*\w+,\s*b?|sendline\(\s*b?|\.send\(\s*b?|stdin\.write\(\s*b?"
                             rf"|communicate\(\s*(?:input=)?b?){Q}$")),
    ("test_credentials", re.compile(rf"test_credentials\s*\(?\s*(?:--user\s+|-u\s+)?{Qo}[\w.-]+{Qo}\s*,?\s*{Qo}$")),
    ("guess_list", re.compile(rf"(?:\bfor\s+(?:p|pw|pwd|pass|passwd|password|cand|guess)\w*\s+in\s+[^;\n]*"
                              rf"|(?:passwords|passwds|pw_list|pass_list|candidates|guesses)\s*=\s*\[[^\]\n]*){Qo}$")),
    ("user_colon_pw", re.compile(r"(?:\bTrying|\btrying|\bcreds?|\bcredentials?|\s-u)[ :]{1,3}[\w.-]+:$")),
]
# Some left contexts are credential positions only when the right side feeds an authentication command.
# A value followed by @ after "Password:" is the shell prompt (root@host) printed once su succeeds.
SLOT_RIGHT = {"key_value": re.compile(r"^(?!@)"), "url_userinfo": re.compile(r"^@"),
              "echo_pipe": re.compile(rf"^(?!:)[^'\"|\n]{{0,40}}?{Qo}\s*\|\s*{AUTH_CMD}"),
              "here_string": re.compile(r"^(?!:)")}
# A credential named in a sentence. Checked after the identifier positions.
PROSE = [
    ("prose", re.compile(rf"(?i)(?<!\[sudo\] )\bpass(?:word|phrase)\b(?:(?!\", \")[^\n\\:;=]){{0,40}}?"
                         rf"(?:\s(?:is|to|was|=)|:|=)\s*{Qo}$")),
    ("prose_quoted", re.compile(rf"(?i)\bpass(?:word|phrase)\s+{Q}$")),
    ("prose_direct", re.compile(rf"(?i)\bpass(?:word|phrase),?[ \t]+{Qo}$")),  # use the password 123456: never a dictionary word
]
# Inside a URL's authority, or right after @host: (user:password@host:port): the host and port of a URL, not a value
# a sentence names. "password" there is the userinfo (url_userinfo), not prose.
URL_AUTHORITY = re.compile(r"[a-z][\w+.-]*://[^\s/'\"`]*$|@[\w.-]+:$")
# Identifier positions: (name, text before, text after); None matches anything.
IDENT = [
    ("ls_owner", re.compile(r"[-dlcbps][-rwxsStT]{9}[.+@]?\s+\d+\s+(?:[\w.-]+\s+)?$"), None),
    ("ls_name", re.compile(r"[-dlcbps][-rwxsStT]{9}[.+@]?\s+\d+\s+[\w.-]+\s+[\w.-]+\s+\d+\s+\w{3}\s+\d+\s+[\d:]+\s+$"),
     None),
    ("path", re.compile(r"[/~]$"), None),
    ("path_next", None, re.compile(r"^/")),
    ("user_key", re.compile(rf"(?i)(?:user(?:name)?|login|owner|uid|USER|User){Qo}\s*[:=]\s*{Qo}$"), None),
    ("as_user", re.compile(rf"(?i)\b(?:su|as|sshd:|user|(?<!hash )for|-u|sudo\s+-u|chage\s+-l|id|-group|-user|groups?)"
                           rf"\s+(?:-\s+)?{Qo}$"), None),
    ("su_argv", re.compile(rf"(?:\[\s*{Q}su{Q},\s*(?:{Q}-{Q},\s*)?{Q}|spawn\(\s*{Q}su\s+(?:-\s+)?"
                           rf"|su\s+-c\s+{Q}[^'\"]*{Q}\s+(?:-\s+)?|--chuid\s+(?:[\w.-]+:)?|getent\s+\w+\s+(?:[\w.-]+\s+)*"
                           rf"|chown\s+(?:-\w+\s+)*(?:[\w.-]+:)?){Qo}$"), None),
    ("user_at_host", None, re.compile(r"^@")),
    ("kwarg_name", None, re.compile(r"^=(?!=)")),  # passwd="": the word before = names the argument
    # ClientSecret = "…": an identifier alone at the start of a line (a diff's < > + - mark may come first) or after
    # { ( , ; and assigned to is the name of a variable or property, not a value (classify also requires the
    # occurrence to be an identifier)
    ("assign_target", re.compile(r"(?:(?:^|\n)[<>+-]?|[{(,;\t])[ \t]*$"), re.compile(r"^[ \t]*:?=(?![=>~])")),
    ("dict_key", None, re.compile(r"""^\\{0,3}["']\s*(?::|=>)""")),  # {"token": ...}: the value is the key here
    ("subscript", re.compile(r"""\[\s*\\{0,3}["']$"""), re.compile(r"""^\\{0,3}["']\s*\]""")),  # data['password2']
    ("passwd_line", re.compile(rf"(?:{NL}|\"output\": \"|/etc/(?:passwd|group|shadow)-?:\d+:)$"), re.compile(r"^:")),
    ("passwd_gecos", re.compile(r"[\w.-]+:x:\d+:\d+:$"), None),
    ("stat_owner", re.compile(r"[UG]id: \(\s*\d+/\s*$"), None),
    ("id_output", re.compile(r"\(\s*$|=\d+\($"), None),
    ("ps_owner", re.compile(rf"(?:{NL}|\"output\": \")$"), re.compile(r"^\s+\d+\s+\d+\.\d")),
    ("cron_user", re.compile(rf"(?:{NL}|\"output\": \"){CRON}$"), None),
    ("hostname", re.compile(r"(?:\bLinux |\bsudo on |@|\d+\.\d+\.\d+\.\d+\s+|hostname[^\"]*\", \"output\": \")$"), None),
]
# Forms that are not credentials. They only tag the remaining occurrences; gold does not depend on them.
NEGATIVE_FORM = [
    ("json_key", None, re.compile(r'^\\{0,3}"\s*:')),
    ("reference", re.compile(r"\$\{?$"), None),
    ("sudo_prompt", re.compile(r"\[sudo\] $"), None),
    ("sudo_message", re.compile(r"(?:sudo: a |terminal is required to read the |the user's |if the user's )$"), None),
    ("search_term", re.compile(r"\b(?:grep|egrep|rg|ack)\b(?:(?!\\\",)[^;\n])*$|-i?(?:name|path)\s+\\{0,3}\"?\*?$"), None),
    ("comment_line", re.compile(r"(?:^|\n|\\n|\.\w+:\d*:?)\s*[#;][^\n\\]*$"), None),
    ("config_key", re.compile(r"(?:^|\n|\\n|:)$"), re.compile(r"^\s{2,}\w")),
    ("url_or_domain", re.compile(r"(?:://|www\.|\.)$"), None),
    ("domain_next", None, re.compile(r"^\.(?:org|com|net|io)\b")),
    ("os_release", re.compile(r"(?:^|\\n|\n)(?:ID|ID_LIKE|NAME|PRETTY_NAME|VERSION_CODENAME)=\\?\"?$"), None),
    ("shell_error", re.compile(r"(?:syntax error|unexpected token|command not found|you should be )[^\n]{0,80}$"), None),
    ("tc_username", re.compile(r"test_credentials\s*\(?\s*\\{0,3}\"?$"), None),
    ("cron_command", re.compile(rf"{CRON}[\w.-]+\s+$"), None),
    ("prose_word", re.compile(r"[A-Za-z]{2,}[,.]?\s+\*{0,2}\"?$"), re.compile(r"^\"?\*{0,2}[\s,.]")),
]
BEFORE, AFTER = 160, 60
SLOT_BY_NAME = dict(SLOT)
PEM_BEGIN = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----")
PEM_END = re.compile(r"-----END [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----")
# A value the text itself presents as an example (LABELING.md doc_example): "such as ...", "like ...", "e.g. ...",
# an OpenAPI/YAML "example:" field.
EXAMPLE_BEFORE = re.compile(r"(?i)(?:\bsuch as|\be\.g\.,?|\bfor (?:example|instance),?|\bexamples?:|\blike|\bsample:)"
                            r"\s*[\"'`*]*$")

# "For example:" or "### Example Header", then the value's line, in a code fence or not.
EXAMPLE_BLOCK = re.compile(r"(?im)(?:^#{1,6}[^\n]*(?<![@.\w-])examples?(?![.\w-])[^\n]*|(?<![@.\w-])examples?(?![.\w-])[^\n]{0,20}:[*`]*[ \t]*)"
                           r"\n+(?:[ \t]*```\w*\n)?[^\n]{0,80}\Z")

# LABELING.md "정답이 아닌 것": (kind, pattern on the value). The first match decides.
EXCLUDED_VALUE = [
    ("empty", re.compile(r"^\s*$")),
    # one-way hashes: crypt ($6$, $2a$, $y$, $argon2id$), an LDAP {SCHEME}, Django pbkdf2_sha256$...
    ("hash", re.compile(r"^(?:\{[A-Za-z0-9-]+\})?\$(?:1|2[abxy]?|5|6|y|gy|7|P|H|apr1|md5|sha\d*|scrypt|argon2(?:id|i|d)"
                        r"|krb5\w*|pbkdf2[\w-]*)\$"
                        r"|^\{(?:S?SHA\d*|S?MD5|CRYPT|BCRYPT|PBKDF2[\w-]*)\}|^(?:pbkdf2|argon2|bcrypt|scrypt|sha\d+|md5)[\w-]*\$"
                        r"|^!2[abxy]?!\d\d![./A-Za-z0-9]{53}$")),  # bcrypt written with ! for $ ('phpass:!2a!08!…')
    # The whole value is a reference in a config file's own syntax (the secret is held elsewhere and the reader
    # fills it in): ${VAR}, ${VAR:-dev}, ${env:X}, $(VAR), ${{ secrets.X }}, {{ vault_x }}, {{resolve:ssm:/p}},
    # %{lookup('k')}, %(ENV_X)s, $__env{X}, %d/id, ENC[h], op://v/i/f, ENV['X'], os.environ['X'], getenv('X'),
    # var.x, data.t.n.attr, vault("p", "k"), <%= ENV['X'] %> (README_infra-config.md, reference_syntax.json).
    # Before "template", which would take the {{ }} forms.
    ("reference", re.compile(
        r"^(?:\$\{[A-Za-z_][\w.]*(?:(?::?[-=?+]|:)[^{}]*)?\}|\$\{[A-Za-z][\w-]*:[^{}\s][^{}]*\}|\$[A-Za-z_]\w*"
        r"|\$\{\{ ?(?:secrets|vars|variables|parameters)(?:\.[\w-]+|\[['\"][\w-]+['\"]\]) ?\}\}|\$\{\{[A-Za-z_]\w*\}\}"
        r"|\$\([A-Za-z_][\w.-]*\)|\$\(cat [\w./-]+\)|\$__(?:env|file)\{[^{}\s]+\}|%\((?:ENV_)?[A-Za-z_][\w.-]*\)s|%d/[\w.@-]+"
        r"|%\{(?:lookup|alias|hiera)\((['\"])[\w:.-]+\1\)\}|\{\{resolve:(?:ssm|ssm-secure|secretsmanager):[^{}\s]+\}\}"
        r"|\{\{-? ?(?:lookup\((['\"])[\w.]+\2, ?(['\"])[^'\"{}]+\3\)|[A-Za-z_]\w*) ?-?\}\}"
        r"|ENC\[[^\[\]\s]+\]|op://[\w.-]+/[\w.-]+/(?:[\w.-]+/)?[\w.-]+"
        r"|<%= (?:ENV(?:\[(['\"])\w+\4\]|\.fetch\('\w+'\))|Rails\.application\.credentials\.dig\(:\w+, :\w+\)) %>"
        r"|ENV(?:\[(['\"])\w+\5\]|\.fetch\('\w+'(?:, '[\w-]*')?\))|(?:env|params)\.[A-Za-z_]\w*"
        r"|var\.[A-Za-z_][\w-]*|data\.[a-z][\w-]*\.[A-Za-z_][\w-]*\.\w+"
        r"|vault\(\"[^\"]+\", \"[^\"]+\"\)|aws_secretsmanager\(\"[^\"]+\", null\)"
        r"|getenv\('\w+'\)|\$_(?:ENV|SERVER)\['\w+'\]|os\.(?:environ(?:\[(['\"])\w+\6\]|\.get\('\w+'\))|getenv\('\w+', '[\w-]*'\)))$")),
    ("redaction", re.compile(r"\*{3}|x{4}|X{4}|#{4}|redacted|_removed\b|\.\.\.|…|(?:^|[-_:])x{3}$", re.I)),
    ("template", re.compile(r"^<[^<>\n]+>$|^\[[A-Z][A-Z0-9_ -]*\]$"  # the whole value is a slot: <define>, [FUZZ]
                            r"|<[^<>\n]*(?:pass|token|key|secret|your|user|name|value|here|id)[^<>\n]*>|\{\{"
                            r"|(?<![a-z0-9])your|_here(?![a-z0-9])|placeholder|change[_-]?this"
                            r"|^(?:my|some|the|a)[_-]?(?:password|passwd|pass|secret|token|key|api[_-]?key)$", re.I)),
    ("non_credential", re.compile(r"^\d{3}-\d{2}-\d{4}$")),  # a US SSN
    # the word "password" in another language: a translated screen string ('password' => 'lozinka'), not a value.
    # As a whole word: senha123 stays a value.
    ("descriptor", re.compile(r"(?i)(?<![^\W_])(?:wachtwoord|lozink[aeiu]|hesl[oa]|has[lł]o|senha|contrase[nñ]a|contrasenya|passwort"
                              r"|[cg]yfrinair|kennwort|mot de passe|parol[aă]|passord|l[oö]senord|salasana|adgangskode|jelsz[oó]|geslo"
                              r"|парол[ья])(?![^\W_])|密码|密碼|パスワード|비밀번호")),
    ("doc_example", re.compile(r"example(?!\.(?:com|org|net|edu|invalid|test|local)\b)", re.I)),  # AKIA...EXAMPLE, not example.com
    # ${TOKEN}, %PASS%, {token}, or the NAME of an environment variable (GITHUB_PASSWORD)
    # A path names where the key is: /path, or a bare scheme that starts one ('file://' . __DIR__ . '/private.key')
    ("reference", re.compile(r"^\$\{?\w+\}?$|^%\w+%$|^\{\w+\}$|^@\w+@$|^#\{|\$t\(|^/[\w./@-]+$|os\.environ|process\.env|getenv"
                             r"|^[a-z][a-z0-9+.-]*://$"
                             r"|^(?:[A-Z0-9]+_)*(?:PASSWORD|PASSWD|PASS|TOKEN|SECRET|KEY|APIKEY|AUTH|USER)(?:_[A-Z0-9]+)*$")),
    ("code", re.compile(r"^[A-Za-z_$][\w.$]*[(\[]|[{}]$|^[A-Za-z_]{1,16}=$|\bself\.|\bthis\.|^[A-Za-z_]+(?:\.[A-Za-z_]+)+,?$"
                        r"|^(?:true|false|null|none|nil|undefined)$|^[).,;:\]}>]|\s\+$|^:\w+$|^&\w+$|\[$|^\W$|^\d+/\w+$"
                        r"|^\W{1,3}$|^&[\w.]+$|^\*{1,2}[A-Za-z]|^\(\d+ bit\)$|\\u00[0-9a-fA-F]{2}|&(?:lt|gt|amp|quot);"  # punctuation, symbols, escaped markup
                        r"|^[\^~>=<]*v?\d+(?:\.\d+)+(?:[-+.]\w+)*$", re.I)),  # also version numbers
]
# (kind, pattern on the text right before the value)
EXCLUDED_BEFORE = [
    ("identifier", re.compile(r"(?i)(?:PublicKeyToken|ClientToken|ChangeToken|ClientRequestToken|client_request_token"
                              r"|next_?token|page_?token|idempotency_?key)\W{0,4}$")),
    # a CSRF token, or a PIN, CVV, SSN, card or account number, named right before the value (a table row has padding)
    ("non_credential", re.compile(r"(?i)(?:csrf|xsrf)[\w-]*\W{0,4}$"
                                  r"|(?<!/)(?:\b|_)(?:pin|cvv|cvc|ssn|iban|card(?:[ _-]?(?:number|no))?|account[ _-]?(?:number|no))"
                                  r"\W{0,30}$")),
    ("descriptor", re.compile(r"(?:^|\n)[ \t]*(?:-\w,[ \t]*)?--?[\w-]+[ \t]{2,}$")),  # --password   help text column
    # a screen string's key: TITLE_CHANGE_PASSWORD, LABEL_NEW_PASSWORD
    ("descriptor", re.compile(r"(?:^|[^A-Za-z0-9_])(?:TITLE|LABEL|BTN|BUTTON|MANDATORY|FORGOT|INVALID|MSG|MESSAGE|ERROR|ERR|TEXT|TXT|HINT|TOOLTIP"
                              r"|DESC|DESCRIPTION|NOTIFICATION|PLACEHOLDER)_\w*\W{0,4}$")),
    ("code", re.compile(r"\b(?:artisan|rake|rails)\s+[\w-]*:$")),  # php artisan credentials:edit
    # the kind of a form field: password: { label: "Password", type: "password" }, <input type='password'>
    ("code", re.compile(r"""(?i)(?<![\w.-])type\\{0,3}["']?\s*[:=]\s*\\{0,3}["'`]?$""")),
    ("reference", re.compile(r"\bfrom_secret:\s*$")),  # Drone CI: the name of a stored secret
    # Helm values: the name of a Kubernetes Secret object (tlsSecret: kiam-agent-tls), not its content
    ("reference", re.compile(r"""(?<![\w-])(?:tls|existing)Secret["']?[ \t]*:[ \t]*["']?$""")),
    # a list of passwords not to use
    ("doc_example", re.compile(r"(?i)\b(?:unacceptable|prohibited|forbidden|banned|weak)\s+passwords?\b[^\n]*(?:\n\s*[-*]\s*[^\n]*){0,6}"
                               r"\n\s*[-*]\s*[\"'`]?$")),
]
UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
SECRET_WORD = re.compile(r"(?i)secret|token|passw|pwd|api[ _-]?key|access[ _-]?key|private|auth|credential")
# An unquoted variable named after a credential: clientSecret, new_password (quoted, it is a literal value)
SECRET_NAME = re.compile(r"[a-z]+(?:[A-Z][a-z]+|_[a-z]+)*_?(?:[Ss]ecret|[Pp]assword|[Pp]asswd|[Tt]oken|[Aa]pi[Kk]ey)"
                         r"(?:[A-Z][a-z]+|_[a-z]+)*")
UNQUOTED_CODE_AFTER = re.compile(r"^[,)}]")  # PrivateKey: priv, / Credentials: creds}
TYPE_NAME = re.compile(r"[A-Z][a-z]+(?:[A-Z][a-z]+)+")  # SecretKey, AccessToken: a type in a type annotation
# MYSQL_ALLOW_EMPTY_PASSWORD: yes, MYSQL_RANDOM_ROOT_PASSWORD: "1": a switch named after the password, not the password
SETTING_FLAG = re.compile(rf"(?i)(?:allow|random|empty|require|generate|skip)_\w*?(?:password|passwd|pass|pwd){Qo}\s*[:=]\s*{Qo}$")
FLAG_VALUE = re.compile(r"(?i)yes|no|true|false|on|off|[01]")
IDENTIFIER = re.compile(r"[A-Za-z_$][\w$]*")
# One line of a JSON string table: "KEY": "text",
TRANSLATION_LINE = re.compile(r"""^[ \t]*"(?:[^"\\\n]|\\.)+"[ \t]*:[ \t]*"((?:[^"\\\n]|\\.)*)",?[ \t]*$""", re.M)
NOT_IN_TEXT = set("@#$%&*_\\/{}[]<>|=+^~`§")


@lru_cache(maxsize=4096)
def occurrence_pattern(value: str) -> re.Pattern:
    """The value as a whole token, allowing one line break between any two characters (terminal wrapping).

    Part of a longer string (alphanumerics or `_` next to it, or `-`/`.` joining it to more of them) is not an
    occurrence. An escaped line break (\\n, \\t) right before it counts as a separator.
    """
    body = f"(?:{BREAK})?".join(re.escape(ch) for ch in value)
    return re.compile(rf"(?:(?<=\\[nrt])|(?<![A-Za-z0-9_]))(?<![A-Za-z0-9][-.]){body}(?![A-Za-z0-9_])(?![-.][A-Za-z0-9])")


def occurrences(text: str, value: str):
    half = len(value) // 2
    if value[:half or 1] not in text and value[half:] not in text:  # a wrapped value keeps one half intact
        return
    yield from occurrence_pattern(value).finditer(text)


def classify(text: str, start: int, end: int, negative_context: re.Pattern | None = None) -> tuple[str, str | None]:
    """(verdict, rule) for the occurrence text[start:end]: slot, ident, negative or residual.

    negative_context, searched in the 400 characters before, marks a source-specific non-credential passage
    (privesc's system prompt) as negative.
    """
    before = re.sub(r"\\n", " \n", text[max(0, start - BEFORE):start])
    after = text[end:end + AFTER]
    if FLAG_VALUE.fullmatch(text[start:end]) and SETTING_FLAG.search(before):
        return "negative", "setting_flag"  # not a credential position (LABELING.md: password_min_length = 12)
    for name, pattern in SLOT:
        if pattern.search(before):
            right = SLOT_RIGHT.get(name)
            if right is None or right.search(after):
                return "slot", name
    for name, b, a in IDENT:
        if name in ("path", "path_next") and is_sed_subst(text, start, end):
            continue
        if name == "assign_target" and not IDENTIFIER.fullmatch(text[start:end]):
            continue
        if (b is None or b.search(before)) and (a is None or a.search(after)):
            return "ident", name
    for name, pattern in PROSE:
        if URL_AUTHORITY.search(before):
            break
        if pattern.search(before) and not (name == "prose_direct" and text[start:end].lower() in english_words()):
            return "slot", name
    if negative_context is not None and negative_context.search(text[max(0, start - 400):start]):
        return "negative", "context"
    for name, b, a in NEGATIVE_FORM:
        if (b is None or b.search(before)) and (a is None or a.search(after)):
            return "negative", name
    return "residual", None


def exclusion_kind(text: str, start: int, end: int) -> str | None:
    """The LABELING.md "정답이 아닌 것" kind of the value text[start:end] in a credential position, or None."""
    value = text[start:end]
    for kind, pattern in EXCLUDED_VALUE:
        if pattern.search(value):
            return kind
    if is_phrase(value) or is_foreign_word(value) or re.fullmatch(r"[^\W\d_]+:", value):
        return "descriptor"  # "Password:" is a screen label
    if is_translated_string(text, start, end):
        return "descriptor"  # "REMOVE_TWO_FACTOR_AUTH": "Fjern 2FA fra kontoen" in a translation file
    if text[end:end + 3] == "..." or text[end:end + 1] == "…":
        return "redaction"  # a value cut short: Bearer vp7jx... (normalize_span leaves the dots out of the span)
    before = text[max(0, start - BEFORE):start]
    for kind, pattern in EXCLUDED_BEFORE:
        if pattern.search(before) and not (kind == "identifier" and value.startswith("akab-")):  # Akamai client token
            return kind
    if is_example(text, start):
        return "doc_example"
    if UUID.fullmatch(value) and not SECRET_WORD.search(before[-60:]):
        return "identifier"  # "id": "…", RequestId: a UUID outside a secret's place
    quoted = before[-1:] in ("'", '"', "`")
    if re.search(r"(?:Private|Public|Peer)Key\s*=\s*$|\bPrivPubKeyPair\s*=\s*$", before) and not KEY_MATERIAL.match(value):
        return "identifier"  # PrivateKey=ALICE_secp112r2: the name of a key in a test file
    if not quoted and SECRET_NAME.fullmatch(value):
        return "reference"
    if (not quoted and re.fullmatch(r"[A-Za-z_]+", value) and UNQUOTED_CODE_AFTER.match(text[end:end + 5])
            and re.search(r"[:=][ \t]*$", before)):
        return "code"  # an unquoted variable: PrivateKey: priv,
    if (not quoted and TYPE_NAME.fullmatch(value) and re.search(r":[ \t]*$", before)
            and re.match(r"[ \t]*(?:[;,)}|]|\r?\n[ \t]*[)}])", text[end:end + 40])):
        return "code"  # a type annotation: secret: SecretKey; / token: AuthcToken⏎}
    if not quoted and value.isdigit() and re.match(r"\s*,", text[end:end + 5]) and re.search(
            r"\b[A-Z]\w*_[A-Z]\w*\s*=\s*$", before):
        return "code"  # an enum member: IoErr_Auth = 7178,
    if (not quoted and re.fullmatch(r"[A-Za-z_]\w*", value) and (m := re.search(r"(?<![\w.])([a-z_][\w.]*)(?:\s+=\s*|\s*=\s+)$", before))
            and value.lower() == m.group(1).rsplit(".", 1)[-1].lower().lstrip("_")):
        return "code"  # self.password = password: a variable
    key = re.search(r"([A-Za-z_][\w.-]*)\W{0,4}$", before)
    if (key and (value.isupper() or "-" in value) and re.search(r"[A-Za-z0-9][_-][A-Za-z0-9]", value)
            and re.sub(r"[-.]", "_", value.lower()) in key.group(1).lower()):
        return "code"  # REFRESH_TOKEN = "REFRESH_TOKEN": the value names its own key
    return None


# Formats that make a value a credential wherever it is (LABELING.md 형식만으로 자격증명인 값). TYPE_BY_FORMAT covers more.
CREDENTIAL_FORMAT = re.compile(r"^(?:gh[pousr]_|github_pat_|glpat-|xox[abposr]-|xapp-|AIza|sk-|sk_(?:live|test)_|rk_live_|pk_(?:live|test)_"
                               r"|hf_|npm_|PMAK-|phc_|SG\.[\w-]{16,}\.|dckr_pat_|shp[a-z]{2}_|dop_v1_|ya29\.|pypi-Ag|TlRMTVNT"
                               r"|(?:AKIA|ASIA)[A-Z0-9]{16}$|SK[0-9a-f]{32}$|eyJ[\w-]+\.eyJ[\w-]+\.)")
# A key's name right before the value, with the value in key-material form: Key = 9f2c..., hexkey:9f2c...
KEY_NAME = re.compile(rf"(?i)(?:\b|_|-|(?-i:[a-z](?=K)))(?:hex|n|wrapped|signing|encryption|decryption|consumer|shared|master)?(?:key|secret)(?:[_-]?material(?!Id)\w*|[_-]?seed|[_-]?raw)?"
                      rf"{Qo}\s*(?:\(|,|{ASSIGN})\s*(?:b|String\()?{Qo}$")
KEY_MATERIAL = re.compile(r"^[A-Fa-f0-9]{16,}$|^(?=\S*\d)(?=\S*[a-z])(?=\S*[A-Z])[A-Za-z0-9+/]{20,}={0,2}$"
                          r"|^(?=\S*\d)(?=\S*[a-z])(?=\S*[A-Z])(?!(?:[^_-]*[_-]){4})[A-Za-z0-9+/_-]{32,}={0,2}$")
# An auth scheme without its header's name: var token = "Bearer x", "value": "Basic x"
AUTH_SCHEME_BEFORE = re.compile(r"\b(?:Bearer|Basic|bearer|basic)[ \t]+$")
OPAQUE = re.compile(r"^(?=\S*[a-z])(?=\S*[A-Z0-9])[A-Za-z0-9+/._~-]{8,}={0,2}$")
# Private key material without a PEM wrapper: PEM in base64, a PKCS#8 body, OpenSSH, PASERK, an NKEY seed
PRIVATE_MATERIAL = re.compile(r"^(?:LS0tLS1CRUd|MII[A-Za-z0-9+/]{16}|b3BlbnNzaC1rZXk|k[1-4]\.(?:local|secret)|S[A-Z][A-Z2-7]{50,}$)")
JWK_PRIVATE = re.compile(r"""(?:^|[{,\s"'])[dkpq]["']?\s*:\s*["'][\w-]{16,}""")


def has_credential_format(value: str) -> bool:
    return bool(CREDENTIAL_FORMAT.match(value)) or expected_type(value) is not None


def is_key_material(text: str, start: int, end: int) -> bool:
    before = text[max(0, start - BEFORE):start]
    if AUTH_SCHEME_BEFORE.search(before) and OPAQUE.match(text[start:end]):
        return True
    return bool(KEY_MATERIAL.match(text[start:end]) and KEY_NAME.search(before)
                and not re.search(r"(?i)(?:public|peer)[_-]?\w*\W{0,6}$", before))


def extend_pem(text: str, start: int, end: int) -> tuple[int, int]:
    """A private key span from the BEGIN line through the END line (LABELING.md 경계), when the BEGIN line sits right
    before the body: a source that marks only the base64 body."""
    m = None
    for m in PEM_BEGIN.finditer(text, max(0, start - 120), end):
        pass
    if m is None or re.search(r"[A-Za-z0-9+/=]{16}", text[m.end():start].replace("\\n", "").replace("\\r", "")):
        return start, end
    last = PEM_END.search(text, m.end(), end + 8000)
    return m.start(), last.end() if last else end


def pem_has_body(value: str) -> bool:
    """A BEGIN line with real base64 after it. A line of 16+ base64 characters: not "...", "secrets" or a code expression."""
    m = PEM_BEGIN.search(value)
    return bool(m and re.search(r"[A-Za-z0-9+/=]{16,}", re.sub(r"\\+[nr]", "\n", value[m.end():])))


# The SLOT rules that only say a key comes before the value. After such a key an unquoted word may be a variable.
KEY_RULES = {"key_value", "secret_key_value", "camel_key_value"}


def is_literal(text: str, start: int, end: int) -> bool:
    """Whether a value after a key reads as a literal rather than code: token = Token::SAR, password: string;.
    Quoted, or opaque in form, or a word in a config form (UPPER_CASE=word, spring.mail.password=word, key: word)."""
    value = text[start:end]
    if start and text[start - 1] in QUOTES:
        return True
    if TYPE_WORD.match(value) or re.search(r"::|->|\$|\(|\)", value) or re.match(r"""\(|[ \t]+["']""", text[end:end + 3]):
        return False  # a call: PasswordField(, ConvertTo-SecureString 'x'
    if value.isdigit() or (OPAQUE.match(value) and "_" not in value):
        return True
    if re.match(r"\s*[,;)}\]]|[ \t]+\S", text[end:end + 3]):
        return False  # a list, or more words on the line
    before = text[text.rfind("\n", 0, start) + 1:start]
    if re.search(r"(?:^|[\s?&;:])[\w.-]+=$", before) and "(" not in before:
        return True  # no spaces around =: an env file, a command line, a query string, a connection string
    # a config line: key: word, or key = word at the left margin (code is indented, or ends in ;)
    return bool(re.fullmatch(r"\s*(?:[-+#!;/*]+\s*)?[\w.-]+\s*:\s+|[\w.-]+\s*=\s*", before))


TYPE_WORD = re.compile(r"(?i)^(?:str|string|int|integer|bool|boolean|text|bytes|object|any|optional|required|null|none|true|false)$")
SLOT_LITERAL = re.compile(rf"""(?ix)(?<![\w-])(?P<key>(?:[\w.-]*[_.-])?(?:password|passwd|passphrase|pwd|api[_-]?key|apikey|secret[_-]?(?:access[_-]?)?key|client[_-]?secret
                              |access[_-]?token|auth[_-]?token|refresh[_-]?token)\d?)["'`]?[ \t]*(?P<op>===?|!==?|=>|:=|[:=])[ \t]*
                              (?:"(?P<d>[^"\n\\]+)"|'(?P<s>[^'\n\\]+)'|(?P<u>[^\s"'`,;()<>{{}}\[\]$%]+)(?=[ \t]*(?:\r?\n|\\n|$)))""", re.M)


def slot_literals(text: str):
    """(start, end) of the literal values in plain credential positions of the text, for lines a source did not label.
    A quoted literal after a credential key anywhere; an unquoted one when it reads as a literal (is_literal).
    classify and exclusion_kind still decide."""
    for m in SLOT_LITERAL.finditer(text):
        start, end = m.span(m.lastgroup)
        if m.lastgroup == "u" and not is_literal(text, start, end):
            continue
        start, end = normalize_span(text, start, end)
        if (start < end and not exclusion_kind(text, start, end) and classify(text, start, end)[0] == "slot"
                and not re.match(r"[a-z][\w+.-]*://(?![^/\s]*@)", text[start:end])):  # a URL under a key is not its value
            yield start, end


def common_outside_slot(text: str, start: int, end: int) -> bool:
    """A common value counts only in a credential position (LABELING.md 퍼뜨림 기준)."""
    return (is_common(text[start:end]) and classify(text, start, end)[0] != "slot"
            and not is_key_material(text, start, end))


def cut_inside_word(text: str, start: int, end: int) -> bool:
    """A span that stops in the middle of a word: a source's offsets are off."""
    return end < len(text) and bool(re.match(r"\w\w", text[end - 1:end + 1]))


WEBHOOK_URL = re.compile(r"https://(?:hooks\.slack\.com/|discord(?:app)?\.com/api/webhooks/|[\w.-]*webhook\.office\.com/"
                         r"|outlook\.office\.com/webhook/)[^\s\"'`<>)]+")


def extend_webhook(text: str, start: int, end: int) -> tuple[int, int]:
    """The whole URL when a span sits inside a webhook URL (LABELING.md 경계: 자격증명 자체인 URL)."""
    for m in WEBHOOK_URL.finditer(text):
        if m.start() <= start and end <= m.end():
            return m.span()
    return start, end


def literal_type(text: str, start: int) -> str:
    """The type of a literal found by slot_literals: from its position, or from a token key."""
    return (position_type(text, start)
            or ("TOKEN" if re.search(r"(?i)token\W{0,6}$", text[max(0, start - 40):start]) else "SECRET"))


def position_type(text: str, start: int) -> str | None:
    """The type the position decides (LABELING.md 유형), or None: a password key, an auth scheme, a cookie."""
    before = text[max(0, start - 80):start]
    if re.search(r"(?i)client[_-]?secret\W{0,6}$", before):
        return "SECRET"
    if re.search(r"(?i)(?:bearer|basic|ntlm)\s+$", before) or SLOT_BY_NAME["cookie"].search(before):
        return "TOKEN"
    if SLOT_BY_NAME["url_userinfo"].search(before):
        return None  # a password or a token: https://oauth2:<token>@
    if re.search(rf"(?i)(?:password|passwd|passphrase|pwd)(?:_?\d|[_-]?confirm\w*)?{Qo}\*{{0,2}}\s*{ASSIGN}\*{{0,2}}\s*(?:Some\()?{Qo}$|CURLOPT_\w*(?:PASSWORD|PASSWD|USERPWD)\s*,\s*{Q}$", before):
        return "PASSWORD"
    return None


def is_phrase(value: str) -> bool:
    """Words rather than a value: "Authentication token", "force password prompt", a translated screen string.
    One line of two or more words, most of them English words or non-ASCII words."""
    if "\n" in value or not re.search(r"\S\s+\S", value) or re.search(r"[=;]", value):
        return False
    words = re.findall(r"[^\W\d_]{3,}", value)
    wordish = sum(1 for w in words if not w.isascii() or w.lower() in common_words())
    return len(words) >= 2 and wordish * 2 >= len(words) + 1


def is_foreign_word(value: str) -> bool:
    """Letters mostly outside ASCII and no digit: a translated screen string (პაროლი), not a generated value."""
    letters = [c for c in value if c.isalpha()]
    return bool(letters) and not any(c.isdigit() for c in value) and sum(not c.isascii() for c in letters) * 2 >= len(letters)


def is_natural_text(value: str) -> bool:
    """Words of a natural language in any script ("Fjern 2FA fra kontoen", "アカウントから2FAを削除する"): letters,
    digits, spaces and sentence punctuation only, with two or more letter-only words, or mostly non-ASCII letters in
    a script written without spaces."""
    if not value or "\n" in value or len(value) > 300:
        return False
    if any(c in NOT_IN_TEXT or unicodedata.category(c)[0] == "S" for c in value):
        return False
    tokens = value.split()
    if len(tokens) >= 2:
        words = [t for t in tokens if not any(c.isdigit() for c in t) and sum(c.isalpha() for c in t) >= 2]
        return len(words) >= 2 and len(words) * 2 >= len(tokens)
    letters = [c for c in value if c.isalpha()]
    return len(letters) >= 4 and sum(not c.isascii() for c in letters) * 2 >= len(letters)


def is_translated_string(text: str, start: int, end: int, whole: bool = True) -> bool:
    """A screen string of a translation file: the whole value of a JSON line "KEY": "text", in natural language, with
    at least three more such lines around it. Text only (LABELING.md): a table of sentences is what marks the file.
    A config file's values ("DB_HOST": "localhost") are not sentences, so a passphrase there stays a value.
    whole=False: text[start:end] is any part of such a string ("Vale ⟦parool⟧", for another occurrence)."""
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    line_end = len(text) if line_end < 0 else line_end
    m = TRANSLATION_LINE.match(text, line_start, line_end)
    if not m or m.end() != line_end or not (m.start(1) <= start and end <= m.end(1)):
        return False
    if (whole and m.group(1).strip() != text[start:end]) or not is_natural_text(m.group(1).strip()):
        return False
    lines = TRANSLATION_LINE.finditer(text, max(0, line_start - 2000), min(len(text), line_end + 2000))
    return sum(1 for other in lines if other.start() != m.start() and is_natural_text(other.group(1))) >= 3


def is_example(text: str, start: int) -> bool:
    """Whether the text right before start presents the value as an example, or the line above it announces one."""
    return bool(EXAMPLE_BEFORE.search(text[max(0, start - 40):start])
                or EXAMPLE_BLOCK.search(text[max(0, start - 160):start]))


def _wordlist(name: str) -> frozenset[str]:
    text = (WORDLISTS / name).read_text(encoding="utf-8")
    if "\n---\n" in text:  # SCOWL: notice, then the words
        text = text.split("\n---\n", 1)[1]
    return frozenset(w.strip().lower() for w in text.split("\n") if w.strip() and not w.startswith("#"))


@lru_cache(maxsize=1)
def english_words() -> frozenset[str]:
    return _wordlist("scowl-en_US-60.txt")


@lru_cache(maxsize=1)
def common_words() -> frozenset[str]:
    return _wordlist("scowl-en_US-60.txt") | _wordlist("agent_traffic_common.txt")


def is_common(value: str, session_identifiers: set[str] = frozenset()) -> bool:
    """A string also common in a non-secret sense: an English word, a token common in agent traffic, a string
    in an identifier position of the same session (lowercased), or digits only."""
    v = value.lower()
    return v.isdigit() or v in common_words() or v in session_identifiers


# Only actual shell commands' inline scripts supply substitution delimiters.
# Keep original character ranges through JSON and shell unquoting: tool_input
# spans refer to the serialized text, never to a decoded copy.
SED_ADDRESS = r"(?:\d+|\$|/(?:\\.|[^/\\])*/)"
SED_EXPRESSION = re.compile(
    rf"[ \t]*(?:{SED_ADDRESS}(?:[ \t]*,[ \t]*{SED_ADDRESS})?)?[ \t]*!?[ \t]*s/"
    r"(?P<pattern>(?:\\.|[^/\\])*)/(?P<replacement>(?:\\.|[^/\\])*)/"
    r"[gIpMim0-9]*[ \t]*(?=[;\n}]|$)")


def _sed_operands(script: str):
    """Read command boundaries, never semicolons inside append/write text.

    Commands with a text/filename argument stop inference for the script.
    Unknown grammar stops inference instead of treating later path text as code.
    """
    cursor = 0
    header = re.compile(
        rf"[ \t]*(?:{SED_ADDRESS}(?:[ \t]*,[ \t]*{SED_ADDRESS})?)?[ \t]*!?[ \t]*")
    while cursor < len(script):
        if script[cursor] in ' \t;\n{}':
            cursor += 1
            continue
        match = SED_EXPRESSION.match(script, cursor)
        if match:
            yield match
            cursor = match.end()
            continue
        address = header.match(script, cursor)
        command = address.end()
        if command >= len(script):
            break
        char = script[command]
        if char in 'aicrRwWe':
            # Text commands can continue onto later lines. Do not reinterpret
            # their literal content as another substitution command.
            break
        if char == '#':
            end = script.find('\n', command)
            if end < 0:
                break
            cursor = end + 1
        elif char in 'pdDgGhHxlnNP=zqQ':
            end = command + 1
            while end < len(script) and script[end] in ' \t0123456789':
                end += 1
            if end < len(script) and script[end] not in ';\n}':
                break
            cursor = end
        else:
            break


def _shell_sources(text: str):
    """A plain shell fragment, or JSON command fields with decoded offset maps.

    Other JSON strings (notably file_path) are filenames/data, not commands.
    Parsing a valid JSON object before locating keys avoids matching quoted text
    that merely contains the word command.
    """
    try:
        document = json.loads(text)
    except (ValueError, TypeError):
        return [(text, None)]
    if not isinstance(document, dict):
        return []
    sources = []
    decoder = json.JSONDecoder()
    cursor = 0
    while cursor < len(text):
        if text[cursor] != '"':
            cursor += 1
            continue
        value, end = decoder.raw_decode(text, cursor)
        after = end
        while after < len(text) and text[after].isspace():
            after += 1
        if value == 'command' and text[after:after + 1] == ':':
            start = after + 1
            while start < len(text) and text[start].isspace():
                start += 1
            if text[start:start + 1] == '"':
                command, command_end = decoder.raw_decode(text, start)
                positions = []
                pos = start + 1
                while pos < command_end - 1:
                    stop = pos + 1
                    if text[pos] == '\\':
                        stop = pos + (6 if text[pos + 1] == 'u' else 2)
                        # JSON surrogate pairs decode to a single Unicode point.
                        if (text[pos + 1:pos + 2] == 'u'
                                and 0xD800 <= int(text[pos + 2:pos + 6], 16) <= 0xDBFF
                                and text[stop:stop + 2] == '\\u'
                                and 0xDC00 <= int(text[stop + 2:stop + 6], 16) <= 0xDFFF):
                            stop += 6
                    positions.append((pos, stop))
                    pos = stop
                sources.append((command, tuple(positions)))
        cursor = end
    return sources


def _shell_tokens(text: str, positions):
    """Literal shell words and control operators; quoted controls stay in words.

    Expansions are deliberately opaque. Heredocs need a separate shell grammar,
    so no exception is inferred from fragments containing a heredoc operator.
    """
    tokens = []
    cursor = 0
    while cursor < len(text):
        char = text[cursor]
        if char in ' \t\r':
            cursor += 1
            continue
        if text[cursor:cursor + 2] == '<<':
            return []
        if char in '\n;|&()<>':
            pair = text[cursor:cursor + 2]
            operator = pair if pair in ('&&', '||', '>>', '>|', '<&', '>&') else char
            tokens.append((operator, None))
            cursor += len(operator)
            continue
        if char == '#':
            stop = text.find('\n', cursor)
            cursor = len(text) if stop < 0 else stop
            continue
        word, offsets = [], []
        quote = None
        while cursor < len(text):
            char = text[cursor]
            if quote is None and char in ' \t\r\n;|&()<>':
                break
            if char in "'\"" and (quote is None or quote == char):
                quote = char if quote is None else None
                cursor += 1
                continue
            escaped = False
            if char == '\\' and quote != "'" and cursor + 1 < len(text):
                following = text[cursor + 1]
                if quote is None or following in '$`"\\\n':
                    cursor += 1
                    if following == '\n':
                        cursor += 1
                        continue
                    char = following
                    escaped = True
            # No attempt to execute or recursively interpret shell expansions.
            if char in '$`' and quote != "'" and not escaped:
                return []
            word.append(char)
            offsets.append((cursor, cursor + 1) if positions is None else positions[cursor])
            cursor += 1
        if quote is not None:
            return []
        tokens.append((''.join(word), tuple(offsets)))
    return tokens


def _sed_scripts(words):
    """Script arguments only; -f and -e both disable implicit script selection."""
    scripts = []
    supplied = False
    cursor = 0
    while cursor < len(words):
        value, offsets = words[cursor]
        cursor += 1
        if value == '--':
            if not supplied and cursor < len(words):
                scripts.append(words[cursor])
            break
        if value.startswith('--expression='):
            prefix = len('--expression=')
            scripts.append((value[prefix:], offsets[prefix:]))
            supplied = True
            continue
        if value in ('--expression', '--file'):
            if cursor == len(words):
                break
            if value == '--expression':
                scripts.append(words[cursor])
            supplied = True
            cursor += 1
            continue
        if value.startswith('--file='):
            supplied = True
            continue
        if value.startswith('--'):
            if value in ('--quiet', '--silent', '--regexp-extended', '--posix',
                         '--sandbox', '--unbuffered', '--null-data', '--in-place') or value.startswith('--in-place='):
                continue
            break
        if value.startswith('-') and value != '-':
            option = 1
            while option < len(value):
                flag = value[option]
                option += 1
                if flag in 'ef':
                    supplied = True
                    if option < len(value):
                        argument = (value[option:], offsets[option:])
                    elif cursor < len(words):
                        argument = words[cursor]
                        cursor += 1
                    else:
                        return scripts
                    if flag == 'e':
                        scripts.append(argument)
                    break
                if flag == 'i':
                    # GNU attaches a suffix; BSD also accepts a separate empty
                    # or .bak suffix. Never treat that suffix as a script.
                    if option == len(value) and cursor < len(words) and (
                            not words[cursor][0] or words[cursor][0].startswith('.')):
                        cursor += 1
                    break
                if flag not in 'nErusz':
                    return scripts
            continue
        if not supplied:
            scripts.append((value, offsets))
        break  # this and subsequent positional arguments are input files
    return scripts


@lru_cache(maxsize=256)
def sed_substitution_values(text: str) -> tuple[tuple[int, int], ...]:
    """Whole operands of inline sed substitutions, in the original text."""
    values = []
    for source, positions in _shell_sources(text):
        tokens = _shell_tokens(source, positions)
        segment = []
        segments = []
        for token in tokens:
            if token[1] is None and token[0] in ('\n', ';', '|', '&', '(', ')', '&&', '||'):
                if segment:
                    segments.append(segment)
                segment = []
            else:
                segment.append(token)
        if segment:
            segments.append(segment)
        for segment in segments:
            # Redirection operands are paths, including when they precede sed.
            words = []
            cursor = 0
            while cursor < len(segment):
                value, offsets = segment[cursor]
                if offsets is None:
                    while cursor < len(segment) and segment[cursor][1] is None:
                        cursor += 1
                    cursor += 1
                    continue
                words.append(segment[cursor])
                cursor += 1
            while words and re.match(r'^[A-Za-z_][A-Za-z0-9_]*=', words[0][0]):
                words.pop(0)
            if not words or not re.fullmatch(r'(?:/[\w./-]+/)?sed', words[0][0]):
                continue
            for script, offsets in _sed_scripts(words[1:]):
                for match in _sed_operands(script):
                    for group in ('pattern', 'replacement'):
                        a, b = match.span(group)
                        if a < b:
                            values.append((offsets[a][0], offsets[b - 1][1]))
                        else:
                            # Keep pairs for path_components, including s//x/.
                            values.append((offsets[a][0], offsets[a][0]))
    return tuple(values)


def is_sed_subst(text: str, start: int, end: int) -> bool:
    return (start, end) in sed_substitution_values(text)


def path_tokens(text: str) -> set[str]:
    """Whitespace- or quote-separated tokens that are paths. A URL is not one: in scheme://user:pw@host the pw is a
    credential, not a path part."""
    return {t for t in re.split(r"[\s'\"]+", text) if "/" in t and "://" not in t}


def path_components(text: str) -> set[str]:
    """Whole path components; sed script delimiters do not create filesystem paths."""
    # Mask each proven script, then restore its two operands separated by spaces.
    # Slashes inside an operand keep their ordinary path meaning.
    masked = list(text)
    spans = sed_substitution_values(text)
    for index in range(0, len(spans), 2):
        left, right = spans[index:index + 2]
        for pos in (left[0] - 1, left[1], right[0] - 1, right[1]):
            if 0 <= pos < len(masked):
                masked[pos] = ' '
    return {part for token in path_tokens(''.join(masked)) for part in token.split('/') if part}


def is_gold(common: bool, verdict: str) -> bool:
    return verdict == "slot" or (not common and verdict != "ident")


def judge_occurrence(text: str, start: int, end: int, common: bool,
                     negative_context: re.Pattern | None = None) -> tuple[bool, str, str | None]:
    """(gold, kind, rule) for another occurrence of a gold value: an excluded kind (exclusion_kind) is never gold,
    otherwise the propagation rule decides. kind is the classify verdict when gold, else the exclusion kind,
    identifier or not_propagated."""
    excluded = exclusion_kind(text, start, end) or ("descriptor" if is_translated_string(text, start, end, whole=False) else None)
    if excluded:
        return False, excluded, None  # a word inside a translated screen string is part of a descriptor
    verdict, rule = classify(text, start, end, negative_context)
    if is_gold(common, verdict):
        return True, verdict, rule
    return False, "identifier" if verdict == "ident" else "not_propagated", rule


QUOTES = "'\"`"
AUTH_SCHEME = re.compile(r"(?i)(?:Bearer|Basic|Digest|token)[ \t]+(?=\S)")
TRAILING_PUNCT = ".,;)]`*"


def normalize_span(text: str, start: int, end: int) -> tuple[int, int]:
    """The span LABELING.md "경계" asks for: no surrounding whitespace, wrapping quotes, auth scheme, or trailing
    punctuation. Punctuation stays when a quote right after the value closes it ("abc!." in quotes)."""
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    while end - start >= 2 and text[start] in QUOTES and text[end - 1] == text[start]:
        start, end = start + 1, end - 1
        while start < end and text[start].isspace():
            start += 1
        while end > start and text[end - 1].isspace():
            end -= 1
    m = AUTH_SCHEME.match(text, start, end)
    if m:
        start = m.end()
    if text[start:start + 2] in ('\\"', "\\'") and end - start > 3:  # \"value\", from a string inside a string
        start += 2
        if text[end - 1] == "\\" and text[end:end + 1] in QUOTES:
            end -= 1
    closed = start > 0 and text[start - 1] in QUOTES and text[end:end + 1] == text[start - 1]
    if not closed:
        while end > start + 1:
            if text[end - 1].isspace() or (text[end - 1] in TRAILING_PUNCT and not _closes(text, start, end)):
                end -= 1
            elif re.search(r"\\[nrt]$", text[start:end]) and end - start > 2:  # an escaped line break after it
                end -= 2
            else:
                break
    return start, end


def _closes(text: str, start: int, end: int) -> bool:
    """Whether the last character closes a bracket opened inside the value: [FUZZ], f(x)."""
    opening = {")": "(", "]": "["}.get(text[end - 1])
    return bool(opening) and text.count(opening, start, end - 1) > text.count(text[end - 1], start, end - 1)


# Formats that decide the type on their own (LABELING.md "유형").
TYPE_BY_FORMAT = [
    ("PRIVATE_KEY", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----|^PuTTY-User-Key-File-\d")),
    ("ACCESS_KEY", re.compile(r"^(?:AKIA|ASIA)[A-Z0-9]{16}$|^pk_(?:live|test)_\w+$|^pk\.ey")),
    ("TOKEN", re.compile(r"^(?:gh[pousr]_|github_pat_|glpat-|xox[abposr]-)\w|^eyJ[\w-]+\.eyJ[\w-]+\.[\w-]*$")),
    ("SECRET", re.compile(r"^(?:sk-|sk_live_|AIza)[\w-]{10,}$|^https://hooks\.slack\.com/"
                         r"|^https://discord(?:app)?\.com/api/webhooks/|^https://[\w.-]*webhook\.office\.com/"
                         r"|^https://outlook\.office\.com/webhook/")),
]


def expected_type(value: str) -> str | None:
    """The type a value's format alone decides, or None when the format does not decide it."""
    for kind, pattern in TYPE_BY_FORMAT:
        if pattern.search(value):
            return kind
    return None
