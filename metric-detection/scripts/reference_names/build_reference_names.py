"""Build metric-detection/scripts/wordlists/reference_names.json (deterministic).

usage: python3 metric-detection/scripts/reference_names/build_reference_names.py [OUT]
       python3 metric-detection/scripts/reference_names/check_reference_names.py [OUT]
"""
import json, random, re, sys, zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import refnames_parts as P

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "wordlists" / "reference_names.json"

def W(s):
    return [w for w in s.split("_") if w]

SERV = sorted(set(P.SERVICES)); PURP = sorted(set(P.PURPOSES)); GEN = sorted(set(P.GENERIC_WORDS))
HF = sorted(set(P.HINT_FREE_WORDS) - {"token_ref_id"}); ENVS = sorted(set(P.ENVS))
APPS = sorted(set(P.APPS)); TEAMS = sorted(set(P.TEAMS)); SUF = sorted(set(P.SUFFIXES))
ENV_CORE = ["prod", "production", "prd", "staging", "stg", "stage", "dev", "qa", "uat", "dr",
            "sandbox", "preprod", "perf", "test", "int", "demo", "canary", "nonprod", "shared"]

HINT_TOKENS = {"pat", "pin", "pw", "sig", "kek", "dek", "otp", "mfa", "sas", "dsn", "ssh", "tls",
               "ssl", "gpg", "pgp", "kms", "salt", "pepper", "nonce", "seed", "bearer", "jwt",
               "hmac", "totp", "htpasswd", "kubeconfig", "unseal", "sec", "scrt", "tok", "tkn",
               "k", "priv", "pvt", "pword", "passwd", "authn", "authz", "cipher", "vault",
               "secretsmanager", "keystore", "truststore", "signature", "signing", "sign",
               "creds", "cred", "auth", "private", "secure", "sensitive", "protected", "restricted",
               "master", "rsa", "ecdsa", "ed25519", "recovery", "jaas", "sasl", "keytab", "p12", "pfx",
               "jks", "pem", "netrc", "pgpass", "dockerconfigjson", "dockercfg", "approle", "migrator"}
HINT_SUB = ("key", "secret", "token", "pass", "pwd", "cred", "auth", "cert", "priv", "jwt",
            "hmac", "sign", "cipher", "crypt", "vault", "kms", "keystore", "otp")

def has_hint(tokens):
    for t in tokens:
        t = t.lower()
        if t in HINT_TOKENS or any(s in t for s in HINT_SUB):
            return True
    return False

def split_camel(s):
    return [w.lower() for w in re.findall(r"[A-Z]+(?=[A-Z][a-z]|\d|\b|$)|[A-Z]?[a-z]+|\d+", s)]

def hint_in_str(s):
    toks = re.split(r"[^A-Za-z0-9]+", s)
    out = []
    for t in toks:
        out += split_camel(t) if re.search(r"[a-z][A-Z]", t) else [t.lower()]
    return has_hint(out)

# ---------- token sequence generator ----------
def maybe_abbrev(rng, toks, p=0.22):
    out = []
    for t in toks:
        if t in P.ABBREV and rng.random() < p:
            out.append(rng.choice(P.ABBREV[t]))
        else:
            out.append(t)
    return out

ROMANIZED = {"hanbit", "nuri", "baram", "haneul", "dasom", "saebom", "mirae", "sora", "yuki", "mizuki", "tanuki", "kumo"}
def pick(rng, seq):
    c = rng.choice(seq)
    if c in ROMANIZED and rng.random() < 0.6:
        c = rng.choice(seq)
    return W(c)

def hint_free_tokens(rng):
    r = rng.random()
    if r < 0.15: return pick(rng, HF) + [rng.choice("abcdefgh")]
    if r < 0.27: return pick(rng, HF) + [str(rng.randint(1, 9))]
    if r < 0.40: return pick(rng, APPS) + pick(rng, HF)
    if r < 0.52: return pick(rng, SERV) + pick(rng, HF)
    if r < 0.60: return ["upstream", rng.choice(["val", "value", "ref", "data", "cfg"])]
    if r < 0.68: return pick(rng, TEAMS) + pick(rng, HF) + pick(rng, SUF)
    if r < 0.74: return [rng.choice("xyzq") + str(rng.randint(0, 9))]
    if r < 0.82: return pick(rng, HF) + pick(rng, HF)
    if r < 0.90: return pick(rng, ENV_CORE) + pick(rng, HF) + [rng.choice("abc123")]
    return pick(rng, APPS) + pick(rng, ENV_CORE) + pick(rng, HF)

def hinted_tokens(rng):
    r = rng.random()
    if r < 0.16: t = pick(rng, SERV) + pick(rng, PURP)
    elif r < 0.22: t = pick(rng, PURP)
    elif r < 0.25: t = pick(rng, GEN)
    elif r < 0.34: t = pick(rng, APPS) + pick(rng, PURP)
    elif r < 0.41: t = pick(rng, APPS) + pick(rng, SERV) + pick(rng, PURP)
    elif r < 0.48: t = pick(rng, ENV_CORE) + pick(rng, SERV) + pick(rng, PURP)
    elif r < 0.54: t = pick(rng, SERV) + pick(rng, PURP) + pick(rng, ENV_CORE)
    elif r < 0.59: t = pick(rng, APPS) + pick(rng, ENV_CORE) + pick(rng, PURP)
    elif r < 0.63: t = pick(rng, TEAMS) + pick(rng, APPS) + pick(rng, PURP)
    elif r < 0.70: t = pick(rng, SERV) + pick(rng, PURP) + pick(rng, SUF)
    elif r < 0.74: t = pick(rng, PURP) + pick(rng, SUF)
    elif r < 0.77: t = ["x"] + pick(rng, PURP)
    elif r < 0.80: t = ["my"] + pick(rng, APPS) + pick(rng, PURP)
    elif r < 0.86: t = pick(rng, SERV) + pick(rng, GEN)
    elif r < 0.90: t = pick(rng, APPS) + pick(rng, SERV) + pick(rng, GEN)
    elif r < 0.94: t = pick(rng, SERV) + pick(rng, GEN) + [str(rng.randint(1, 4))]
    elif r < 0.97: t = pick(rng, TEAMS) + pick(rng, PURP)
    else: t = pick(rng, ENVS) + pick(rng, APPS) + pick(rng, GEN)
    return maybe_abbrev(rng, t)

def tokens(rng, hf_p=0.18, max_words=6):
    for _ in range(50):
        t = hint_free_tokens(rng) if rng.random() < hf_p else hinted_tokens(rng)
        # drop immediate duplicates
        t = [w for i, w in enumerate(t) if i == 0 or w != t[i - 1]]
        if 1 <= len(t) <= max_words:
            return t
    return t

up = lambda t: "_".join(w.upper() for w in t)
low = lambda t: "_".join(t)
keb = lambda t: "-".join(t)
def camel(t): return t[0] + "".join(w.capitalize() for w in t[1:])
def pascal(t): return "".join(w.capitalize() for w in t)
def render(rng, t, styles):
    s = rng.choice(styles)
    return {"up": up, "low": low, "keb": keb, "camel": camel, "pascal": pascal,
            "flat": lambda x: "".join(x)}[s](t)

# ---------- validators ----------
def rx(p): return re.compile(p)
SECRETISH = [rx(r"(AKIA|ASIA)[A-Z0-9]{12,}"), rx(r"gh[pousr]_[A-Za-z0-9]{10,}"),
             rx(r"sk_(live|test)_[A-Za-z0-9]{8,}"), rx(r"xox[abprs]-"), rx(r"AIza[0-9A-Za-z_-]{10,}"),
             rx(r"glpat-")]
def not_secretish(name, allow_hex32=False):
    for p in SECRETISH:
        if p.search(name): return False
    for run in re.findall(r"[A-Za-z0-9]+", name):
        if len(run) >= 20 and re.search(r"\d", run) and re.search(r"[A-Za-z]", run):
            if allow_hex32 and re.fullmatch(r"[0-9a-f]{32}", run): continue
            return False
    return True

def dns1123_sub(s):
    return (len(s) <= 253 and re.fullmatch(r"[a-z0-9]([-a-z0-9]*[a-z0-9])?(\.[a-z0-9]([-a-z0-9]*[a-z0-9])?)*", s)
            and all(len(l) <= 63 for l in s.split(".")))
def gcp_project(s): return re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", s) is not None
def az_vault(s): return re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{1,22}[A-Za-z0-9]", s) is not None and "--" not in s
def sm_name(s): return (re.fullmatch(r"[A-Za-z0-9/_+=.@-]{1,512}", s) is not None
                        and not re.search(r"-.{6}$", s))
def ssm_name(s):
    if len(s) > 900: return False
    if s.startswith("/"):
        segs = s[1:].split("/")
        if len(segs) > 15 or any(not re.fullmatch(r"[A-Za-z0-9_.-]+", x) for x in segs): return False
        return not re.match(r"(?i)(aws|ssm)", segs[0])
    return re.fullmatch(r"[A-Za-z0-9_.-]+", s) is not None and not re.match(r"(?i)(aws|ssm)", s)
ARN_SM = rx(r"arn:(aws|aws-us-gov|aws-cn):secretsmanager:[a-z]{2}(-gov)?-[a-z]+-\d:\d{12}:secret:(?P<n>[A-Za-z0-9/_+=.@-]+)-[A-Za-z0-9]{6}")
ARN_SSM = rx(r"arn:(aws|aws-us-gov|aws-cn):ssm:[a-z]{2}(-gov)?-[a-z]+-\d:\d{12}:parameter/(?P<n>.+)")
def gcp_path(s):
    m = re.fullmatch(r"projects/(?P<p>[^/]+)/secrets/(?P<s>[A-Za-z0-9_-]{1,255})/versions/(latest|[1-9]\d{0,2})", s)
    return bool(m) and (gcp_project(m["p"]) or re.fullmatch(r"[1-9]\d{11}", m["p"]))
AZ_URI = rx(r"https://(?P<v>[A-Za-z0-9-]+)\.vault\.(azure\.net|azure\.cn|usgovcloudapi\.net)/secrets/(?P<n>[0-9A-Za-z-]{1,127})")
def az_uri(s, versioned):
    m = re.fullmatch(AZ_URI.pattern + (r"/[0-9a-f]{32}" if versioned else ""), s)
    return bool(m) and az_vault(m["v"])
SEG = r"[A-Za-z0-9_.-]+"
def op_ref(s):
    m = re.fullmatch(r"op://(%s)/(%s)/(%s/)?(%s)" % (SEG, SEG, SEG, SEG), s)
    return bool(m)

def no_bad_us(s):  # no leading/trailing underscore runs or triple underscores
    return not s.endswith("_") and "___" not in s

R = {
 "env_upper_snake": ("^[A-Z][A-Z0-9_]*$; no '__'; <=64 chars (POSIX-style env name, upper only)",
    lambda s: re.fullmatch(r"[A-Z][A-Z0-9_]*", s) and "__" not in s and len(s) <= 64 and no_bad_us(s)),
 "env_mixed_case": ("^[A-Za-z_][A-Za-z0-9_]*$; contains a lowercase letter; no '__' (e.g. TF_VAR_x, npm_config_x)",
    lambda s: re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", s) and re.search(r"[a-z]", s) and "__" not in s and len(s) <= 80 and no_bad_us(s)),
 "env_dunder_nested": ("^[A-Za-z][A-Za-z0-9_]*$; contains '__' as hierarchy separator (.NET / pydantic / dynaconf style)",
    lambda s: re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*[A-Za-z0-9]", s) and "__" in s and "___" not in s and len(s) <= 96),
 "lower_snake": ("^[a-z][a-z0-9_]*$; no '__'; no trailing '_'",
    lambda s: re.fullmatch(r"[a-z][a-z0-9_]*", s) and "__" not in s and no_bad_us(s) and len(s) <= 64),
 "camel_case": ("^[a-z][a-zA-Z0-9]*$ with >=1 uppercase letter",
    lambda s: re.fullmatch(r"[a-z][a-zA-Z0-9]*", s) and re.search(r"[A-Z]", s) and len(s) <= 64),
 "pascal_case": ("^[A-Z][a-zA-Z0-9]*$ with >=1 lowercase letter",
    lambda s: re.fullmatch(r"[A-Z][a-zA-Z0-9]*", s) and re.search(r"[a-z]", s) and len(s) <= 64),
 "kebab_case": ("^[a-z][a-z0-9]*(-[a-z0-9]+)+$",
    lambda s: re.fullmatch(r"[a-z][a-z0-9]*(-[a-z0-9]+)+", s) and len(s) <= 64),
 "dotted": ("^[a-z][A-Za-z0-9_-]*(\\.[A-Za-z0-9_-]+){1,6}$ (Spring/Quarkus/node-config/Laravel keys)",
    lambda s: re.fullmatch(r"[a-z][A-Za-z0-9_-]*(\.[A-Za-z0-9_-]+){1,6}", s) and len(s) <= 120),
 "dotnet_colon_key": ("^[A-Z][A-Za-z0-9]*(:[A-Z][A-Za-z0-9]*)+$ (.NET IConfiguration path)",
    lambda s: re.fullmatch(r"[A-Z][A-Za-z0-9]*(:[A-Z][A-Za-z0-9]*){1,4}", s) and len(s) <= 100),
 "terraform_identifier": ("^[A-Za-z_][A-Za-z0-9_-]*$ (Terraform identifier: letters, digits, _, -; not starting with digit)",
    lambda s: re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", s) and len(s) <= 64 and no_bad_us(s)),
 "github_actions_secret": ("^[A-Z_][A-Z0-9_]*$ (stored upper-case); must not start with GITHUB_ or a digit",
    lambda s: re.fullmatch(r"[A-Z_][A-Z0-9_]*", s) and not s.startswith("GITHUB_") and "__" not in s and len(s) <= 64 and no_bad_us(s)),
 "gitlab_ci_variable": ("^[A-Za-z0-9_]+$ (one line, no spaces); we also avoid leading digit and predefined CI_/GITLAB_ prefixes",
    lambda s: re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", s) and not re.match(r"(CI|GITLAB)_", s) and "__" not in s and len(s) <= 64 and no_bad_us(s)),
 "circleci_env_var": ("^[A-Za-z_][A-Za-z0-9_]*$ (first char not a digit); we avoid built-in CIRCLE_ prefix",
    lambda s: re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", s) and not s.startswith("CIRCLE_") and "__" not in s and len(s) <= 64 and no_bad_us(s)),
 "doppler_secret_name": ("Doppler classic: ^[A-Z_][A-Z0-9_]*$, not starting with a digit, <=200 chars; we avoid DOPPLER_ prefix",
    lambda s: re.fullmatch(r"[A-Z_][A-Z0-9_]*", s) and not s.startswith("DOPPLER_") and len(s) <= 200 and "__" not in s and no_bad_us(s)),
 "qualified_secret_key": ("Doppler ${config.NAME}/${project.config.NAME} and Infisical ${env.NAME}/${env.folder.NAME} inner part: ^[a-z][a-z0-9_-]*(\\.[a-z][a-z0-9_-]*)?\\.[A-Z][A-Z0-9_]*$",
    lambda s: re.fullmatch(r"[a-z][a-z0-9_-]*(\.[a-z][a-z0-9_-]*)?\.[A-Z][A-Z0-9_]*", s) and "__" not in s and not s.endswith("_")),
 "k8s_secret_name": ("DNS-1123 subdomain: <=253 chars, lowercase alnum, '-' or '.', start/end alnum; each label <=63",
    lambda s: dns1123_sub(s)),
 "k8s_secret_data_key": ("^[-._a-zA-Z0-9]+$, <=253 chars, not '.' or '..'",
    lambda s: re.fullmatch(r"[-._a-zA-Z0-9]+", s) and len(s) <= 253 and s not in (".", "..")),
 "jenkins_credential_id": ("^[A-Za-z0-9][A-Za-z0-9._-]*[A-Za-z0-9]$, <=100 (letters + separators; conservative)",
    lambda s: re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*[A-Za-z0-9]", s) and len(s) <= 100),
 "aws_secretsmanager_name": ("^[A-Za-z0-9/_+=.@-]{1,512}$; must not end with '-' + 6 chars",
    lambda s: sm_name(s)),
 "aws_secretsmanager_arn": ("arn:<partition>:secretsmanager:<region>:<12 digits>:secret:<name>-<6 alnum>",
    lambda s: (m := ARN_SM.fullmatch(s)) and sm_name(m["n"])),
 "aws_ssm_parameter_name": ("'/'+segments [A-Za-z0-9_.-]+ (<=15 levels) or a flat [A-Za-z0-9_.-]+ name; must not start with aws/ssm (case-insensitive)",
    lambda s: ssm_name(s)),
 "aws_ssm_secretsmanager_ref": ("/aws/reference/secretsmanager/<Secrets Manager name> (the one allowed /aws/ path)",
    lambda s: s.startswith("/aws/reference/secretsmanager/") and sm_name(s[len("/aws/reference/secretsmanager/"):])),
 "aws_ssm_parameter_arn": ("arn:<partition>:ssm:<region>:<12 digits>:parameter/<name without leading slash>",
    lambda s: (m := ARN_SSM.fullmatch(s)) and ssm_name("/" + m["n"] if "/" in m["n"] else m["n"])),
 "gcp_secret_id": ("^[A-Za-z0-9_-]{1,255}$",
    lambda s: re.fullmatch(r"[A-Za-z0-9_-]{1,255}", s)),
 "gcp_secret_version_path": ("projects/<project-id 6-30 [a-z][a-z0-9-]*[a-z0-9] | 12-digit number>/secrets/<secret id>/versions/<latest|N>",
    lambda s: gcp_path(s)),
 "azure_keyvault_secret_name": ("^[0-9A-Za-z-]{1,127}$ ('--' is the config-provider convention for ':')",
    lambda s: re.fullmatch(r"[0-9A-Za-z-]{1,127}", s)),
 "azure_keyvault_secret_uri": ("https://<vault 3-24, letter start, alnum end, no '--'>.vault.azure.net/secrets/<name> (also .vault.azure.cn, .vault.usgovcloudapi.net)",
    lambda s: az_uri(s, False)),
 "azure_keyvault_secret_uri_versioned": ("as azure_keyvault_secret_uri + '/<32 lowercase hex version id>' (real version-id shape)",
    lambda s: az_uri(s, True)),
 "vault_kv_path": ("^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)+$ (KV v1/v2 API paths incl. <mount>/data/<path>, dynamic engines <mount>/creds/<role>)",
    lambda s: re.fullmatch(r"[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+){1,7}", s)),
 "vault_path_with_field": ("<vault_kv_path>#<field>, field [A-Za-z0-9_.-]+ (argocd-vault-plugin / bank-vaults style)",
    lambda s: re.fullmatch(r"[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+){1,7}#[A-Za-z0-9_.-]+", s)),
 "onepassword_ref": ("op://<vault>/<item>/[<section>/]<field>, each part [A-Za-z0-9_.-]+ (spaces avoided)",
    lambda s: op_ref(s)),
 "docker_secret_name": ("swarmkit: <=64 chars of [a-zA-Z0-9-_.], start and end [a-zA-Z0-9]",
    lambda s: len(s) <= 64 and re.fullmatch(r"[a-zA-Z0-9]([a-zA-Z0-9_.-]*[a-zA-Z0-9])?", s)),
 "docker_secret_path": ("/run/secrets/<docker_secret_name> or C:\\ProgramData\\Docker\\secrets\\<docker_secret_name>",
    lambda s: (m := re.fullmatch(r"(/run/secrets/|C:\\ProgramData\\Docker\\secrets\\)(?P<n>.+)", s))
        and len(m["n"]) <= 64 and re.fullmatch(r"[a-zA-Z0-9]([a-zA-Z0-9_.-]*[a-zA-Z0-9])?", m["n"])),
 "secret_file_path": ("absolute (/...), home (~/...), relative (./, ../) or Windows (C:\\...) path; no whitespace/quotes/$",
    lambda s: re.match(r"(/|~/|\./|\.\./|[A-Z]:\\)", s) and re.fullmatch(r"[^\s'\"`$]+", s) and len(s) <= 200),
}

# ---------- generators per shape ----------
def seeded(name): return random.Random(zlib.crc32(name.encode()))

def acct(rng):
    if rng.random() < 0.08: return rng.choice(["123456789012", "111122223333", "444455556666"])
    return str(rng.randint(1, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(11))
ALNUM = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
def rand6(rng): return "".join(rng.choice(ALNUM) for _ in range(6))

def g_env_upper(rng):
    t = tokens(rng)
    r = rng.random()
    if r < 0.12: t = pick(rng, APPS) + t
    elif r < 0.16: t = ["x"] + t
    elif r < 0.20: t = t + [str(rng.randint(1, 3))]
    elif r < 0.23: t = ["app"] + t
    return up(t), t

def g_env_mixed(rng):
    t = tokens(rng); r = rng.random()
    if r < 0.45: return "TF_VAR_" + low(t), t
    if r < 0.55: return "npm_config_" + low(t), t
    if r < 0.70: return low(t), t
    if r < 0.82: return "_".join(w.capitalize() for w in t), t
    if r < 0.90: return up(t[:1]) + "_" + camel(t[1:] or ["value"]), t
    return "PULUMI_CONFIG_" + low(t), t

DOTNET_ROOTS = ["ConnectionStrings", "Authentication", "Jwt", "Smtp", "Email", "Redis", "Database",
                "Storage", "ServiceBus", "Integrations", "ExternalServices", "Clients", "Payments",
                "Security", "Identity", "AppSettings", "Secrets", "Options", "Settings", "Providers"]
def g_dunder(rng):
    t = tokens(rng, max_words=4); r = rng.random()
    if r < 0.30:
        root = rng.choice(DOTNET_ROOTS)
        mid = [pascal(pick(rng, SERV))] if rng.random() < 0.5 else []
        return "__".join([root] + mid + [pascal(t)]), t
    if r < 0.60:
        return "__".join(up(x) for x in ([pick(rng, APPS)] + [pick(rng, SERV)] + [t[-2:] if len(t) > 1 else t])), t
    if r < 0.75:
        return "MY_APP__" + up(pick(rng, SERV)) + "__" + up(t[-1:]), t
    if r < 0.88:
        return "__".join(pascal(x) for x in [pick(rng, APPS), t]), t
    return up(pick(rng, ENV_CORE)) + "__" + up(pick(rng, SERV)) + "__" + up(t), t

def g_lower(rng):
    t = tokens(rng); r = rng.random()
    if r < 0.10: t = ["vault"] + t
    elif r < 0.16: t = pick(rng, ENV_CORE) + t
    return low(t), t

def g_camel(rng):
    t = tokens(rng)
    if len(t) < 2: t = t + [rng.choice(["key", "value", "ref", "token", "secret", "config"])]
    return camel(t), t
def g_pascal(rng):
    t = tokens(rng)
    if rng.random() < 0.2: t = pick(rng, ENV_CORE) + t
    return pascal(t), t
def g_kebab(rng):
    t = tokens(rng)
    if len(t) < 2: t = pick(rng, APPS) + t
    return keb(t), t

DOT_ROOTS = ["spring.datasource", "spring.mail", "spring.data.redis", "spring.redis", "spring.rabbitmq",
             "spring.kafka.properties", "spring.security.oauth2.client.registration", "quarkus.datasource",
             "quarkus.oidc", "datasources.default", "app", "config", "settings", "services",
             "integrations", "clients", "providers", "db", "database", "cache", "redis", "mail", "smtp",
             "auth", "security", "oauth", "credentials", "secrets", "external", "upstream", "connectors",
             "messaging", "storage", "payments", "notifications"]
DOT_LEAF_SPRING = ["password", "username", "url", "client-secret", "client-id", "secret", "api-key",
                   "token", "pass", "key", "sasl.jaas.config", "key-store-password", "trust-store-password"]
def g_dotted(rng):
    r = rng.random()
    if r < 0.25:
        root = rng.choice(DOT_ROOTS[:10])
        mid = [keb(pick(rng, SERV))] if "registration" in root or rng.random() < 0.2 else []
        leaf = rng.choice(DOT_LEAF_SPRING)
        return ".".join([root] + mid + [leaf]), leaf.replace("-", "_").split("_")
    t = tokens(rng, max_words=3)
    root = rng.choice(DOT_ROOTS[10:] + [low(pick(rng, APPS)), low(pick(rng, TEAMS))])
    mids = []
    if rng.random() < 0.5: mids.append(low(pick(rng, SERV)))
    if rng.random() < 0.25: mids.append(rng.choice(ENV_CORE + ["primary", "replica", "main", "default"]))
    leaf = render(rng, t, ["keb", "low", "camel", "flat"])
    return ".".join([root] + mids + [leaf]), t

def g_dotnet(rng):
    t = tokens(rng, max_words=3); root = rng.choice(DOTNET_ROOTS + [pascal(pick(rng, SERV)), pascal(pick(rng, APPS))])
    parts = [root]
    if rng.random() < 0.4: parts.append(pascal(pick(rng, SERV)))
    parts.append(pascal(t))
    return ":".join(parts), t

def g_tf(rng):
    t = tokens(rng); r = rng.random()
    if r < 0.7: return low(t), t
    if r < 0.85: return keb(t), t
    return low(pick(rng, ENV_CORE) + t), t

def g_gh(rng):
    t = tokens(rng); r = rng.random()
    if r < 0.12: t = pick(rng, ENV_CORE) + t
    elif r < 0.20: t = ["deploy"] + t
    elif r < 0.30: t = pick(rng, APPS) + t
    elif r < 0.34: t = t + ["ci"]
    return up(t), t
def g_gitlab(rng):
    t = tokens(rng); r = rng.random()
    if r < 0.15: t = pick(rng, ENV_CORE) + t
    if rng.random() < 0.15: return low(t), t
    return up(t), t
def g_circle(rng):
    t = tokens(rng)
    if rng.random() < 0.1: return low(t), t
    if rng.random() < 0.1: t = pick(rng, APPS) + t
    return up(t), t
def g_doppler(rng):
    t = tokens(rng)
    if rng.random() < 0.15: t = pick(rng, APPS) + t
    return up(t), t
DOPPLER_CONFIGS = ["dev", "dev_personal", "stg", "prd", "ci", "prd_eu", "stg_us", "dev_local", "prod", "staging"]
INFISICAL_FOLDERS = ["frontend", "backend", "api", "worker", "payments", "auth", "shared", "infra", "mobile", "db"]
def g_qualified(rng):
    t = tokens(rng, max_words=4); r = rng.random()
    if r < 0.35: return rng.choice(DOPPLER_CONFIGS) + "." + up(t), t
    if r < 0.55: return keb(pick(rng, APPS)) + "." + rng.choice(DOPPLER_CONFIGS) + "." + up(t), t
    if r < 0.75: return rng.choice(["dev", "staging", "prod", "qa", "test"]) + "." + up(t), t
    return rng.choice(["dev", "staging", "prod"]) + "." + rng.choice(INFISICAL_FOLDERS) + "." + up(t), t

K8S_SUFFIX = ["creds", "credentials", "secret", "secrets", "auth", "tls", "token", "keys", "env", "config",
              "pull-secret", "regcred", "api-key", "db", "basic-auth", "ssh", "certs"]
def g_k8s_name(rng):
    r = rng.random()
    if r < 0.35:
        base = pick(rng, APPS) if rng.random() < 0.6 else pick(rng, SERV)
        extra = pick(rng, ENV_CORE) if rng.random() < 0.3 else []
        s = keb(base + extra) + "-" + rng.choice(K8S_SUFFIX)
        return s, base + extra + s.split("-")[-1:]
    if r < 0.45:
        t = hint_free_tokens(rng); s = keb(pick(rng, APPS) + t); return s, t
    if r < 0.52:
        a = keb(pick(rng, APPS)); t = tokens(rng, max_words=3)
        return a + "." + keb(t), t
    if r < 0.55:
        a = keb(pick(rng, APPS)); return f"sh.helm.release.v1.{a}.v{rng.randint(1, 40)}", ["helm", "release"]
    t = tokens(rng)
    return keb(t), t

K8S_FILE_KEYS = ["tls.key", "tls.crt", "ca.crt", "ca.key", ".dockerconfigjson", ".dockercfg", "ssh-privatekey",
                 "ssh-publickey", "id_rsa", "id_ed25519", "known_hosts", "credentials.json", "key.json",
                 "service-account.json", "config.yaml", "config.json", "application.properties", "app.env",
                 ".env", "htpasswd", "auth", "token", "password", "username", "keystore.jks", "truststore.jks",
                 "server.pem", "client.key", "client.crt", "kubeconfig", "netrc", ".pgpass", "users.xml"]
def g_k8s_key(rng):
    r = rng.random()
    if r < 0.12: return rng.choice(K8S_FILE_KEYS), ["file"]
    t = tokens(rng, max_words=4)
    if r < 0.24:
        return keb(t) + rng.choice([".txt", ".json", ".key", ".pem", ".yaml", ".env", ".conf"]), t
    return render(rng, t, ["low", "keb", "camel", "up", "flat"]), t

def g_jenkins(rng):
    t = tokens(rng); r = rng.random()
    if r < 0.15: s = "jenkins-" + keb(t)
    elif r < 0.35: s = keb(t) + "-" + rng.choice(["creds", "cred", "pat", "ssh", "token", "userpass", "key", "secret", "id"])
    elif r < 0.45: s = low(t)
    elif r < 0.52: s = up(t)
    elif r < 0.60: s = keb(pick(rng, TEAMS) + t)
    elif r < 0.65: s = keb(t) + "." + rng.choice(ENV_CORE)
    else: s = keb(t)
    return s, t

def sm_names(rng):
    t = tokens(rng, max_words=4); r = rng.random()
    env = rng.choice(ENV_CORE); app = keb(pick(rng, APPS)); team = keb(pick(rng, TEAMS))
    if r < 0.25: s = f"{env}/{team}/{app}/{keb(t)}"
    elif r < 0.40: s = f"{app}/{env}/{keb(t)}"
    elif r < 0.50: s = f"{env}/{app}/{low(t)}"
    elif r < 0.58: s = f"{env}-{app}-{keb(t)}"
    elif r < 0.64: s = f"rds/{app}/{env}/{rng.choice(['master', 'admin', 'app-user', 'readonly', 'migrator'])}"
    elif r < 0.70: s = "/".join(pascal(x) for x in [pick(rng, TEAMS), pick(rng, APPS), t])
    elif r < 0.75: s = f"{app}@{env}"
    elif r < 0.80: s = f"{pascal(pick(rng, APPS))}.{pascal([env])}{pascal(t)}"
    elif r < 0.85: s = f"{keb(pick(rng, SERV))}/{env}/{keb(t)}"
    elif r < 0.90: s = f"{env}/{keb(t)}"
    else: s = keb(t)
    return s, t
def g_sm_name(rng): return sm_names(rng)
def g_sm_arn(rng):
    s, t = sm_names(rng)
    r = rng.random()
    if r < 0.05: part, reg = "aws-us-gov", rng.choice(P.AWS_REGIONS_GOV)
    elif r < 0.09: part, reg = "aws-cn", rng.choice(P.AWS_REGIONS_CN)
    else: part, reg = "aws", rng.choice(P.AWS_REGIONS)
    return f"arn:{part}:secretsmanager:{reg}:{acct(rng)}:secret:{s}-{rand6(rng)}", t

def ssm_names(rng):
    t = tokens(rng, max_words=4); r = rng.random()
    env = rng.choice(ENV_CORE); app = pick(rng, APPS); team = pick(rng, TEAMS)
    if r < 0.25: s = f"/{env}/{keb(app)}/{keb(t)}"
    elif r < 0.40: s = f"/{env}/{keb(team)}/{keb(app)}/{low(t)}"
    elif r < 0.50: s = f"/{keb(app)}/{env}/{keb(pick(rng, SERV))}/{keb(t)}"
    elif r < 0.58: s = "/" + "/".join(pascal(x) for x in [[env], app, t])
    elif r < 0.64: s = f"/config/{keb(app)}_{env}/{low(t)}"
    elif r < 0.70: s = f"/{keb(app)}/{low(t)}"
    elif r < 0.76: s = f"/{env}/{keb(app)}/{up(t)}"
    elif r < 0.82: s = pascal(app + t)
    elif r < 0.88: s = f"{env}.{low(app)}.{low(t)}"
    else: s = f"/{env}/{keb(t)}"
    return s, t
def g_ssm_name(rng): return ssm_names(rng)
def g_ssm_ref(rng):
    s, t = sm_names(rng); return "/aws/reference/secretsmanager/" + s, t
def g_ssm_arn(rng):
    s, t = ssm_names(rng)
    r = rng.random()
    if r < 0.05: part, reg = "aws-us-gov", rng.choice(P.AWS_REGIONS_GOV)
    elif r < 0.09: part, reg = "aws-cn", rng.choice(P.AWS_REGIONS_CN)
    else: part, reg = "aws", rng.choice(P.AWS_REGIONS)
    return f"arn:{part}:ssm:{reg}:{acct(rng)}:parameter/{s.lstrip('/')}", t

def g_gcp_id(rng):
    t = tokens(rng)
    if rng.random() < 0.2: t = pick(rng, ENV_CORE) + t
    return render(rng, t, ["keb", "keb", "low", "up", "pascal"]), t
def gcp_proj(rng):
    r = rng.random()
    if r < 0.12: return str(rng.randint(1, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(11))
    if r < 0.50: p = keb(pick(rng, APPS)) + "-" + rng.choice(ENV_CORE)
    elif r < 0.75: p = keb(pick(rng, TEAMS)) + "-" + rng.choice(ENV_CORE) + "-" + f"{rng.randint(1, 99):02d}"
    else: p = keb(pick(rng, TEAMS) + pick(rng, APPS))
    return p
def g_gcp_path(rng):
    t = tokens(rng, max_words=4); sid = render(rng, t, ["keb", "keb", "low", "up"])
    ver = "latest" if rng.random() < 0.6 else str(rng.randint(1, 30))
    return f"projects/{gcp_proj(rng)}/secrets/{sid}/versions/{ver}", t

def az_name(rng):
    t = tokens(rng, max_words=4); r = rng.random()
    if r < 0.12:
        return rng.choice(DOTNET_ROOTS) + "--" + pascal(t), t
    if r < 0.20:
        return pascal(pick(rng, APPS)) + "--" + pascal(pick(rng, SERV)) + "--" + pascal(t), t
    if r < 0.30:
        return keb(pick(rng, ENV_CORE) + t), t
    return render(rng, t, ["keb", "keb", "keb", "pascal", "camel"]), t
def az_vault_name(rng):
    r = rng.random(); env = rng.choice(["prod", "prd", "stg", "dev", "qa", "uat", "dr", "test", "shared"])
    a = "".join(pick(rng, APPS))[:10]; tm = "".join(pick(rng, TEAMS))[:8]
    if r < 0.35: v = f"kv-{a}-{env}"
    elif r < 0.55: v = f"{a}-kv-{env}"
    elif r < 0.70: v = f"{tm}{env}kv"
    elif r < 0.85: v = f"kv-{tm}-{env}-{rng.randint(1, 9):02d}"
    else: v = f"{a}{env}vault"
    return v
def g_az_name(rng): return az_name(rng)
def az_host(rng):
    r = rng.random()
    return "vault.azure.net" if r < 0.9 else ("vault.azure.cn" if r < 0.95 else "vault.usgovcloudapi.net")
def g_az_uri(rng):
    n, t = az_name(rng); return f"https://{az_vault_name(rng)}.{az_host(rng)}/secrets/{n}", t
def g_az_uri_v(rng):
    n, t = az_name(rng)
    ver = "".join(rng.choice("0123456789abcdef") for _ in range(32))
    return f"https://{az_vault_name(rng)}.{az_host(rng)}/secrets/{n}/{ver}", t

DYN_ENGINES = ["database/creds", "aws/creds", "aws/sts", "azure/creds", "gcp/roleset", "rabbitmq/creds",
               "consul/creds", "ssh/creds", "pki/issue", "nomad/creds", "mongodbatlas/creds", "kubernetes/creds",
               "totp/code", "ldap/static-cred", "openldap/creds"]
def vault_paths(rng):
    t = tokens(rng, max_words=4); r = rng.random()
    env = rng.choice(ENV_CORE); app = keb(pick(rng, APPS)); team = keb(pick(rng, TEAMS))
    if r < 0.22: s = f"secret/data/{app}/{keb(t)}"
    elif r < 0.32: s = f"secret/{app}/{env}"
    elif r < 0.44: s = f"kv/{team}/{keb(pick(rng, SERV))}"
    elif r < 0.54: s = f"kv-v2/data/{env}/{team}/{app}"
    elif r < 0.62: s = f"{team}-kv/data/{app}/{low(t)}"
    elif r < 0.74:
        eng = rng.choice(DYN_ENGINES)
        role = f"{app}-{rng.choice(['readonly', 'readwrite', 'admin', 'app', 'migrator', 'deployer', 'ci'])}"
        s = f"{eng}/{role}"; t = [eng.split('/')[0], role]
    elif r < 0.82: s = f"secret/data/{env}/{app}/{keb(pick(rng, SERV))}"
    elif r < 0.88: s = f"apps/{app}/{env}/{low(t)}"
    elif r < 0.94: s = f"{env}/{team}/{app}/{keb(t)}"
    else: s = f"kv/data/{low(t)}"
    return s, t
def g_vault(rng): return vault_paths(rng)
def g_vault_field(rng):
    s, t = vault_paths(rng)
    if s.split("/")[1] in ("creds", "sts", "roleset", "issue", "code", "static-cred"):
        f = rng.choice(["username", "password", "access_key", "secret_key", "security_token", "certificate", "private_key", "code"])
    else:
        f = render(rng, tokens(rng, hf_p=0.25, max_words=3), ["low", "keb", "camel", "up"])
    return f"{s}#{f}", t + [f]

OP_VAULTS = ["Private", "Shared", "Engineering", "DevOps", "Infra", "Infrastructure", "Prod", "Production",
             "Staging", "Dev", "CI", "Platform", "Security", "Payments", "Data", "SRE", "Mobile", "Employee"]
OP_FIELDS = ["password", "username", "credential", "token", "api-key", "apiKey", "secret", "private_key",
             "private-key", "notesPlain", "client_secret", "client-id", "url", "connection-string", "otp",
             "passphrase", "key", "value", "field1", "data", "server", "database", "port", "host"]
def g_op(rng):
    t = tokens(rng, max_words=3)
    v = rng.choice(OP_VAULTS + [pascal(pick(rng, TEAMS)), keb(pick(rng, TEAMS))])
    item = render(rng, t if rng.random() < 0.6 else pick(rng, SERV) + [rng.choice(ENV_CORE)], ["keb", "pascal", "low", "keb"])
    sec = (rng.choice(["credentials", "api", "db", "prod", "staging", "oauth", "smtp", "Section_1", "admin", "app"]) + "/") if rng.random() < 0.3 else ""
    f = rng.choice(OP_FIELDS)
    return f"op://{v}/{item}/{sec}{f}", t + [f]

def g_docker(rng):
    t = tokens(rng, max_words=4); r = rng.random()
    if r < 0.45: s = low(t)
    elif r < 0.75: s = keb(t)
    elif r < 0.85: s = keb(t[:-1] or t) + "." + rng.choice(["key", "crt", "pem", "txt", "json", "conf", "env"])
    else: s = low(t) + rng.choice(["_v2", "_v3", "-2024", "-2025", "_2026", ".v1", "_old", "_next"])
    return s, t
def g_docker_path(rng):
    s, t = g_docker(rng)
    if rng.random() < 0.08: return "C:\\ProgramData\\Docker\\secrets\\" + s, t
    return "/run/secrets/" + s, t

FILE_EXT = [".key", ".pem", ".crt", ".p12", ".pfx", ".jks", ".json", ".txt", ".env", ".yaml", ".conf", ".asc", ".gpg", ""]
HOME_FILES = ["~/.aws/credentials", "~/.aws/config", "~/.docker/config.json", "~/.netrc", "~/.pgpass",
              "~/.ssh/id_rsa", "~/.ssh/id_ed25519", "~/.ssh/id_ecdsa", "~/.kube/config", "~/.npmrc", "~/.pypirc",
              "~/.git-credentials", "~/.config/gcloud/application_default_credentials.json", "~/.terraform.d/credentials.tfrc.json",
              "~/.vault-token", "~/.my.cnf", "~/.gnupg/secring.gpg", "~/.azure/accessTokens.json", "~/.config/gh/hosts.yml",
              "/var/run/secrets/kubernetes.io/serviceaccount/token", "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt",
              "/var/run/secrets/eks.amazonaws.com/serviceaccount/token", "/etc/ssl/private/ssl-cert-snakeoil.key"]
def g_file(rng):
    t = tokens(rng, max_words=3); base = rng.choice([low(t), keb(t)]); ext = rng.choice(FILE_EXT)
    app = keb(pick(rng, APPS)); r = rng.random()
    if r < 0.06: return rng.choice(HOME_FILES), ["home"]
    if r < 0.18: s = f"/etc/{app}/secrets/{base}{ext}"
    elif r < 0.28: s = f"/etc/ssl/private/{keb(pick(rng, APPS))}{rng.choice(['.key', '-key.pem', '.pem'])}"; t = ["ssl", "key"]
    elif r < 0.34: s = f"/etc/pki/tls/private/{app}.key"; t = ["tls", "key"]
    elif r < 0.44: s = f"/mnt/secrets-store/{base}"
    elif r < 0.54: s = f"/vault/secrets/{base}{rng.choice(['', '.env', '.json', '.txt'])}"
    elif r < 0.62: s = f"/var/run/secrets/{app}/{base}"
    elif r < 0.70: s = f"./secrets/{base}{ext}"
    elif r < 0.75: s = f"../config/{base}{ext}"
    elif r < 0.82: s = f"/opt/{app}/conf/{base}{ext}"
    elif r < 0.87: s = f"/secrets/{base}.json"
    elif r < 0.91: s = f"/home/{rng.choice(['deploy', 'app', 'ubuntu', 'ci', 'runner'])}/.{app}/{base}"
    elif r < 0.95: s = f"C:\\{pascal(pick(rng, APPS))}\\secrets\\{base}{ext}"
    else: s = f"/run/{app}/{base}{ext}"
    return s, t

# ---------- examples (must also validate) ----------
EXAMPLES = {
 "env_upper_snake": ["AUTH_TOKEN", "STRIPE_API_KEY", "SVC_ACCT_PW", "X_API_KEY", "CONFIG_A", "UPSTREAM_VAL", "X1", "BLOB_REF", "ORDERFLOW_DB_PASS"],
 "env_mixed_case": ["TF_VAR_db_password", "npm_config__auth".replace("__", "_"), "Stripe_Api_Key", "db_password", "PULUMI_CONFIG_app_secret"],
 "env_dunder_nested": ["ConnectionStrings__Db", "MY_APP__REDIS__PASS", "Authentication__Google__ClientSecret", "APP__DB__PASSWORD", "Jwt__SigningKey"],
 "lower_snake": ["stripe_api_key", "db_password", "vault_smtp_pass", "upstream_val", "config_a"],
 "camel_case": ["stripeApiKey", "dbPassword", "webhookSigningSecret", "upstreamVal", "blobRef"],
 "pascal_case": ["StripeApiKey", "DbPassword", "ProdRedisAuth", "UpstreamVal"],
 "kebab_case": ["stripe-api-key", "db-password", "deploy-token", "upstream-val", "config-a"],
 "dotted": ["spring.datasource.password", "db.primary.pass", "services.mailgun.secret", "app.jwt.secret", "spring.security.oauth2.client.registration.github.client-secret"],
 "dotnet_colon_key": ["ConnectionStrings:Default", "Stripe:SecretKey", "Authentication:Google:ClientSecret", "Jwt:SigningKey"],
 "terraform_identifier": ["stripe_api_key", "db_password", "prod-db-password", "upstream_val"],
 "github_actions_secret": ["DEPLOY_TOKEN", "NPM_TOKEN", "DOCKERHUB_TOKEN", "PROD_SSH_PRIVATE_KEY", "GH_PAT", "CONFIG_B"],
 "gitlab_ci_variable": ["DEPLOY_TOKEN", "KUBE_CONFIG_PROD", "SONAR_TOKEN", "aws_secret_access_key"],
 "circleci_env_var": ["DOCKERHUB_PASS", "AWS_SECRET_ACCESS_KEY", "CODECOV_TOKEN", "UPSTREAM_VAL"],
 "doppler_secret_name": ["STRIPE_SECRET_KEY", "DATABASE_URL", "SESSION_SECRET", "UPSTREAM_VAL"],
 "qualified_secret_key": ["prd.STRIPE_SECRET_KEY", "billing-api.stg.DATABASE_URL", "prod.frontend.API_KEY", "dev.KEY2"],
 "k8s_secret_name": ["api-creds", "payments-db-credentials", "regcred", "orderflow-tls", "stripe.webhook-secret", "ledger-extra"],
 "k8s_secret_data_key": ["token", "password", "tls.key", ".dockerconfigjson", "DB_PASSWORD", "api-key", "credentials.json"],
 "jenkins_credential_id": ["jenkins-gh-pat", "aws-prod-creds", "nexus-deploy", "dockerhub-userpass", "ssh-deploy-key", "jenkins-user-for-xyz-artifact-repository"],
 "aws_secretsmanager_name": ["prod/payments/db-password", "billing-api/staging/stripe-api-key", "rds/ledger/prod/master", "MyTestDatabaseSecret"],
 "aws_secretsmanager_arn": ["arn:aws:secretsmanager:us-west-2:123456789012:secret:MyTestDatabaseSecret-a1b2c3", "arn:aws:secretsmanager:ap-northeast-2:111122223333:secret:prod/payments/db-password-Xy12Ab"],
 "aws_ssm_parameter_name": ["/prod/payments/db-password", "/Dev/DBServer/MySQL/db-string13", "/staging/orderflow/stripe-api-key", "PaymentsDbPassword"],
 "aws_ssm_secretsmanager_ref": ["/aws/reference/secretsmanager/prod/payments/db-password"],
 "aws_ssm_parameter_arn": ["arn:aws:ssm:us-east-2:111122223333:parameter/prod/payments/db-password"],
 "gcp_secret_id": ["stripe-api-key", "db_password", "PROD_DB_PASSWORD", "upstream-val"],
 "gcp_secret_version_path": ["projects/orderflow-prod/secrets/stripe-api-key/versions/latest", "projects/payments-stg-01/secrets/db-password/versions/3"],
 "azure_keyvault_secret_name": ["stripe-api-key", "ConnectionStrings--Default", "DbPassword", "mysecret"],
 "azure_keyvault_secret_uri": ["https://myvault.vault.azure.net/secrets/mysecret", "https://kv-ledger-prod.vault.azure.net/secrets/db-password"],
 "azure_keyvault_secret_uri_versioned": ["https://myvault.vault.azure.net/secrets/mysecret/ec96f02080254f109c51a1f14cdb1931"],
 "vault_kv_path": ["secret/data/app/api", "kv/team/svc", "kv-v2/data/prod/payments/ledger", "database/creds/ledger-readonly"],
 "vault_path_with_field": ["secret/data/app/api#token", "kv/data/payments/stripe#secret_key", "database/creds/ledger-readonly#password"],
 "onepassword_ref": ["op://vault/item/field", "op://Engineering/stripe-prod/credential", "op://Private/postgres-staging/credentials/password"],
 "docker_secret_name": ["db_password", "postgres-passwd", "site.key", "my_secret_data", "api_token_v2"],
 "docker_secret_path": ["/run/secrets/db_password", "/run/secrets/site.key", "C:\\ProgramData\\Docker\\secrets\\db_password"],
 "secret_file_path": ["/run/secrets/db_password", "/etc/ssl/private/orderflow.key", "~/.aws/credentials", "/var/run/secrets/kubernetes.io/serviceaccount/token", "./secrets/api_token.txt", "/vault/secrets/database.env"],
}

PLAN = [
 ("env_upper_snake", g_env_upper, 2500, "UPPER_SNAKE environment variable names (Compose ${VAR}, .env, Helm env, systemd)"),
 ("env_mixed_case", g_env_mixed, 600, "Env var names with lowercase parts: TF_VAR_<lower>, npm_config_<x>, PULUMI_CONFIG_<x>, lower-case env, Pascal_Snake"),
 ("env_dunder_nested", g_dunder, 700, "Env names using '__' as a hierarchy separator (.NET ConnectionStrings__Db, pydantic/dynaconf MY_APP__REDIS__PASS)"),
 ("lower_snake", g_lower, 1500, "lower_snake identifiers (Terraform/Ansible/Python/YAML keys, Ansible vault_ vars)"),
 ("camel_case", g_camel, 1000, "camelCase identifiers (JS/TS config, CDK, Bicep params, JSON keys)"),
 ("pascal_case", g_pascal, 800, "PascalCase identifiers (CloudFormation Parameters/Outputs, .NET options, Bicep)"),
 ("kebab_case", g_kebab, 1200, "kebab-case names (Helm values, CLI flags, secret store names)"),
 ("dotted", g_dotted, 1200, "Dotted property keys (spring.datasource.password, db.primary.pass, services.stripe.secret)"),
 ("dotnet_colon_key", g_dotnet, 500, ".NET IConfiguration colon paths (ConnectionStrings:Default, Stripe:SecretKey)"),
 ("terraform_identifier", g_tf, 900, "Terraform variable/local/data identifiers used as var.<name>, local.<name>"),
 ("github_actions_secret", g_gh, 1200, "GitHub Actions secret names used as ${{ secrets.<NAME> }}"),
 ("gitlab_ci_variable", g_gitlab, 700, "GitLab CI/CD variable keys used as $NAME / ${NAME}"),
 ("circleci_env_var", g_circle, 600, "CircleCI project/context env var names"),
 ("doppler_secret_name", g_doppler, 600, "Doppler (classic) / Infisical secret keys"),
 ("qualified_secret_key", g_qualified, 500, "Cross-config / cross-env qualified keys inside Doppler ${...} and Infisical ${...} references"),
 ("k8s_secret_name", g_k8s_name, 1200, "Kubernetes Secret object names (secretKeyRef.name, envFrom.secretRef.name, imagePullSecrets)"),
 ("k8s_secret_data_key", g_k8s_key, 800, "Keys inside a Kubernetes Secret's data/stringData (secretKeyRef.key, volume items)"),
 ("jenkins_credential_id", g_jenkins, 1000, "Jenkins credential IDs used in credentials('<id>') / withCredentials"),
 ("aws_secretsmanager_name", g_sm_name, 1200, "AWS Secrets Manager secret names ({{resolve:secretsmanager:<name>}}, data sources)"),
 ("aws_secretsmanager_arn", g_sm_arn, 700, "AWS Secrets Manager secret ARNs with the 6-char random suffix"),
 ("aws_ssm_parameter_name", g_ssm_name, 1200, "AWS SSM Parameter Store names ({{resolve:ssm-secure:<name>}}, ssm:<name>)"),
 ("aws_ssm_secretsmanager_ref", g_ssm_ref, 250, "SSM parameter path that proxies a Secrets Manager secret"),
 ("aws_ssm_parameter_arn", g_ssm_arn, 600, "AWS SSM parameter ARNs"),
 ("gcp_secret_id", g_gcp_id, 800, "GCP Secret Manager secret IDs"),
 ("gcp_secret_version_path", g_gcp_path, 700, "GCP Secret Manager version resource names"),
 ("azure_keyvault_secret_name", g_az_name, 900, "Azure Key Vault secret names (VaultName=..;SecretName=<name>)"),
 ("azure_keyvault_secret_uri", g_az_uri, 600, "Azure Key Vault secret URIs without version (SecretUri=<uri>)"),
 ("azure_keyvault_secret_uri_versioned", g_az_uri_v, 150, "Azure Key Vault secret URIs with version id"),
 ("vault_kv_path", g_vault, 1200, "HashiCorp Vault paths (KV v1/v2 and dynamic secrets engines)"),
 ("vault_path_with_field", g_vault_field, 400, "Vault path + #field selector"),
 ("onepassword_ref", g_op, 800, "1Password secret references op://vault/item/[section/]field"),
 ("docker_secret_name", g_docker, 600, "Docker swarm/compose secret names (secrets: - <name>)"),
 ("docker_secret_path", g_docker_path, 400, "Docker secret mount paths (/run/secrets/<name>)"),
 ("secret_file_path", g_file, 900, "File paths to secret files (*_FILE vars, mounted secrets, key files, CSI/Vault-agent mounts)"),
]

COMPOSE = {
 "env_upper_snake": "UPPER('_'.join([app?] + [env?] + service + purpose + [suffix?])) or a generic_word alone; hint-free: hint_free_words (+ letter/digit). Drop '__'.",
 "env_mixed_case": "'TF_VAR_' + lower_snake | 'npm_config_' + lower_snake | 'PULUMI_CONFIG_' + lower_snake | lower_snake | Pascal_Snake.",
 "env_dunder_nested": "'__'.join(Pascal or UPPER segments): [DotNetRoot | app] '__' [service] '__' purpose; e.g. ConnectionStrings__<Name>.",
 "lower_snake": "'_'.join([vault|env]? + [app?] + service + purpose + [suffix?]).",
 "camel_case": "camel(tokens) with >=2 tokens from app/service/purpose/suffix.",
 "pascal_case": "Pascal(tokens), optionally env-prefixed (ProdRedisAuth).",
 "kebab_case": "'-'.join(tokens) with >=2 tokens.",
 "dotted": "<root>.[service].[env|primary|replica].<purpose in kebab|snake|camel|flat>; spring roots take spring leaf words.",
 "dotnet_colon_key": "<Root|Service|App>:[Service]:<PascalPurpose>.",
 "terraform_identifier": "lower_snake (70%), kebab (15%), env-prefixed snake (15%); emitted as var.<id>/local.<id>.",
 "github_actions_secret": "UPPER snake; optional env/app/'DEPLOY' prefix or '_CI' suffix; never GITHUB_*.",
 "gitlab_ci_variable": "UPPER snake (85%) or lower snake (15%); never CI_*/GITLAB_*.",
 "circleci_env_var": "UPPER snake, sometimes lower; never CIRCLE_*.",
 "doppler_secret_name": "UPPER snake, optionally app-prefixed; never DOPPLER_*.",
 "qualified_secret_key": "<config>.<NAME> | <project>.<config>.<NAME> (Doppler) | <env>.<NAME> | <env>.<folder>.<NAME> (Infisical).",
 "k8s_secret_name": "kebab(app|service [+env]) + '-' + {creds,credentials,secret,tls,token,regcred,...}; or <app>.<kebab>; lowercase only.",
 "k8s_secret_data_key": "purpose in snake|kebab|camel|UPPER|flat, or file-like keys (tls.key, .dockerconfigjson, <name>.json).",
 "jenkins_credential_id": "kebab(tokens) [+ -creds|-pat|-ssh|-token|-userpass], 'jenkins-' prefix, team prefix, or snake/UPPER.",
 "aws_secretsmanager_name": "<env>/<team>/<app>/<purpose-kebab> | <app>/<env>/<purpose> | rds/<app>/<env>/master | <app>@<env> | Pascal paths; reject names ending '-'+6 chars.",
 "aws_secretsmanager_arn": "arn:<aws|aws-us-gov|aws-cn>:secretsmanager:<region>:<12 digits>:secret:<aws_secretsmanager_name>-<6 [A-Za-z0-9]>.",
 "aws_ssm_parameter_name": "/<env>/<app>/<purpose> | /<env>/<team>/<app>/<purpose> | /<App>/<Env>/<Purpose> | flat Pascal or dotted; first segment never aws*/ssm*.",
 "aws_ssm_secretsmanager_ref": "'/aws/reference/secretsmanager/' + aws_secretsmanager_name.",
 "aws_ssm_parameter_arn": "arn:<partition>:ssm:<region>:<12 digits>:parameter/<ssm name without leading '/'>.",
 "gcp_secret_id": "tokens rendered kebab|snake|UPPER|Pascal, optionally env-prefixed.",
 "gcp_secret_version_path": "projects/<project-id|12-digit number>/secrets/<gcp_secret_id>/versions/<latest|N>.",
 "azure_keyvault_secret_name": "kebab|Pascal|camel(tokens), or <Root>--<Name> / <App>--<Service>--<Name> config-provider form.",
 "azure_keyvault_secret_uri": "https://<vault>.vault.azure.net/secrets/<azure_keyvault_secret_name>; wrap as @Microsoft.KeyVault(SecretUri=<uri>).",
 "azure_keyvault_secret_uri_versioned": "azure_keyvault_secret_uri + '/' + 32 lowercase hex.",
 "vault_kv_path": "secret/data/<app>/<purpose> | kv/<team>/<service> | kv-v2/data/<env>/<team>/<app> | <engine>/creds/<app>-<role>.",
 "vault_path_with_field": "vault_kv_path + '#' + field (engine-specific fields for dynamic engines).",
 "onepassword_ref": "op://<vault>/<item>/[<section>/]<field>.",
 "docker_secret_name": "snake|kebab(tokens), optional .key/.pem/... extension or version suffix (_v2, -2024).",
 "docker_secret_path": "'/run/secrets/' + docker_secret_name (8% Windows C:\\ProgramData\\Docker\\secrets\\).",
 "secret_file_path": "/etc/<app>/secrets/<name><ext> | /etc/ssl/private/<app>.key | /mnt/secrets-store/<name> | /vault/secrets/<name> | ./secrets/<name> | ~/.aws/credentials ...",
}

def build():
    shapes = {}
    for sid, fn, target, desc in PLAN:
        rule_txt, check = R[sid]
        allow_hex = sid == "azure_keyvault_secret_uri_versioned"
        rng = seeded(sid)
        names, hf = set(), set()
        seed = list(EXAMPLES[sid])
        if sid in ("env_upper_snake", "github_actions_secret", "gitlab_ci_variable", "circleci_env_var", "doppler_secret_name", "env_mixed_case"):
            seed += P.WELL_KNOWN_ENV
        for s in seed:
            if check(s) and not_secretish(s, allow_hex):
                names.add(s)
                if not hint_in_str(s): hf.add(s)
        attempts = 0
        while len(names) < target and attempts < target * 40:
            attempts += 1
            s, t = fn(rng)
            if s in names or not check(s) or not not_secretish(s, allow_hex):
                continue
            names.add(s)
            if not has_hint(t) and not hint_in_str(s.split("/")[-1] if "://" not in s else s.rsplit("/", 1)[-1]):
                hf.add(s)
        ex = [e for e in EXAMPLES[sid] if e in names]
        shapes[sid] = {"description": desc, "charset_rule": rule_txt, "examples": ex,
                       "names": sorted(names), "hint_free_names": sorted(hf)}
    parts = {
        "services": SERV, "purposes": PURP, "envs": ENVS, "apps": APPS, "teams": TEAMS,
        "suffixes": SUF, "generic_words": GEN, "hint_free_words": HF,
        "aws_regions": sorted(set(P.AWS_REGIONS + P.AWS_REGIONS_GOV + P.AWS_REGIONS_CN)),
        "abbreviations": {k: sorted(v) for k, v in sorted(P.ABBREV.items())},
        "dotnet_roots": sorted(DOTNET_ROOTS), "dotted_roots": sorted(DOT_ROOTS),
        "k8s_name_suffixes": sorted(K8S_SUFFIX), "k8s_file_keys": sorted(K8S_FILE_KEYS),
        "vault_dynamic_engines": sorted(DYN_ENGINES), "onepassword_vaults": sorted(OP_VAULTS),
        "onepassword_fields": sorted(OP_FIELDS), "doppler_configs": sorted(DOPPLER_CONFIGS),
        "infisical_folders": sorted(INFISICAL_FOLDERS), "well_known_env": sorted(set(P.WELL_KNOWN_ENV)),
    }
    doc = {
        "version": 1,
        "note": "Names of places where a secret lives (reference targets). Names only; no secret values. Part tokens use '_' as the word break; render per shape. hint_free_names = names whose own words carry no secret hint.",
        "shapes": shapes, "parts": parts, "compose_rules": COMPOSE,
    }
    return doc

def validate(doc):
    errs = 0
    for sid, sh in doc["shapes"].items():
        _, check = R[sid]
        allow_hex = sid == "azure_keyvault_secret_uri_versioned"
        ns = sh["names"]
        assert ns == sorted(set(ns)), sid
        assert set(sh["hint_free_names"]) <= set(ns), sid
        assert set(sh["examples"]) <= set(ns), sid
        for n in ns:
            if not check(n) or not not_secretish(n, allow_hex):
                print("INVALID", sid, n); errs += 1
    for k, v in doc["parts"].items():
        if isinstance(v, list):
            assert v == sorted(set(v)), k
    return errs

if __name__ == "__main__":
    doc = build()
    errs = validate(doc)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=False) + "\n")
    allnames = set()
    for sid, sh in doc["shapes"].items():
        allnames |= set(sh["names"])
        print(f"{sid:38s} {len(sh['names']):5d}  hint_free={len(sh['hint_free_names'])}")
    print("parts:", {k: len(v) for k, v in doc["parts"].items()})
    print("total names (sum):", sum(len(s["names"]) for s in doc["shapes"].values()), "distinct:", len(allnames))
    print("errors:", errs)
    sys.exit(1 if errs else 0)
