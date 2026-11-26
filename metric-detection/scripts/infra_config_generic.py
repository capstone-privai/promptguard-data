"""Part 2 of the infra-config dataset: generic-key pairs embedded in the part 1 files.

The keys (KEYS) give no hint that a value is a secret: key, value, data, k, blob, ... One example of every part 1 item
(build_infra_config.part1) carries 1 to 3 pairs, written into the file the way its own format writes a nested map, a
section, an extension field or an environment variable (HOSTS):
  positive  a random secret (hex, base64 padded or not, url-safe base64, alphanumerics, of varied lengths) under a
            group whose name says what it is for (stripe, webhook_signing, vault, ...). Gold.
  trap      the SAME generic key, in the same file, under another group: a checksum next to the file it checks, a
            commit or image digest, a number or UUID used as an id, a setting name, a switch, an enum, a version, a
            path, a URL, a secret's name, a placeholder or a redaction. Not gold.
  near-miss a key that only looks generic (key_id, auid, token_ttl, secret_name, ...) next to the first positive.
  reference the SAME generic key again, in a group of its own (from_env, vault_ref, ci_secret, ...), whose value is a
            reference to a secret held elsewhere in a syntax the file's reader resolves at that place (${VAR},
            ${{ secrets.X }}, $(VAR), var.x, ENV['X'], {{resolve:ssm:/p}}, ...): one per pair, in the sections
            infra_config_reference.POLICY lists (plan_refs). Not gold (kind reference). Where the pair location is
            not resolved, the writer puts it where it is (a Pod's env, a GitHub Actions job env, a CloudFormation
            resource property, a GitLab job's variables); writers may then return a second insertion.

Separators and quoting are the host format's own (.env KEY=VALUE, YAML key: value, JSON "key": value, ini key = value
or key: value, Java properties =, : or whitespace, XML elements and attributes, HCL key = "v", PHP 'k' => 'v', ...);
infra_config_grammar.py parses every carrying file and reads each value back under its key. Formats whose grammar has
no free key (raw tokens, PEM, .netrc, .pgpass, htpasswd, ...) and fixed-directive files whose reader rejects any other
key carry no pairs (NO_HOST). Keys, value kinds, trap kinds and groups rotate over the pairs in catalog order, so the
counts come out even (README_infra-config.md lists them).
"""
from __future__ import annotations

import re

import infra_config_reference as REF
import infra_config_values as IV
from value_gen import HEX, Draw
import value_gen as V
import yaml

KEYS = ("key", "auth", "value", "secret", "credentials", "data", "token", "k", "val", "blob", "payload", "v",
        "entry", "item", "content", "x")
CRED_WORD_KEYS = {"auth", "secret", "credentials", "token"}  # a checksum or an id under these would not be natural
TOKEN_KEYS = {"auth", "token"}
# positive value kinds: (name, token spec) -- random secrets of several alphabets, paddings and lengths
POSITIVE = [
    ("hex16", "rnd:hex=16"), ("hex32", "rnd:hex=32"), ("hex40", "rnd:hex=40"), ("hex48", "rnd:hex=48"), ("hex64", "rnd:hex=64"),
    ("hex32_upper", "rnd:hexu=32"), ("b64_pad_20B", "rnd:b64pad=20"), ("b64_pad_32B", "rnd:b64pad=32"),
    ("b64_pad_64B", "rnd:b64pad=64"), ("b64_nopad_24B", "rnd:b64=24"), ("b64_nopad_32B", "rnd:b64=32"),
    ("b64url_pad_32B", "rnd:b64urlpad=32"), ("b64url_nopad_16B", "rnd:b64url=16"), ("b64url_nopad_48B", "rnd:b64url=48"),
    ("alnum12", "rnd:alnum=12"), ("alnum20", "rnd:alnum=20"), ("alnum32", "rnd:alnum=32"), ("alnum48", "rnd:alnum=48"),
    ("alnum64", "rnd:alnum=64"), ("mixed40", "rnd:mixed=40"),
]
POS_GROUPS = ("stripe", "webhook_signing", "partner_api", "vault", "smtp_relay", "s3_backup", "signing", "upstream_auth",
              "sentry", "license", "jwt", "session", "payments", "internal_api", "mailgun", "github_app", "postmark",
              "sendgrid", "slack_bot", "pagerduty", "algolia", "openai", "segment_write", "cloudflare", "oauth_client",
              "hmac", "encryption", "cookie_signing", "api_gateway", "registry_push", "backup_encryption", "crash_reporter")
NUM = re.compile(r"0|[1-9]\d*")
DQ, SQ, DQSQ, SQDQ, DQNONE, NONEDQ, ENVQ = ('"',), ("'",), ('"', "'"), ("'", '"'), ('"', ""), ("", '"'), ("", '"', "'")


def _pick(*xs):
    return lambda d: d.choice(xs)


# traps: (name, category, token kind, literal generator, groups, sibling (key, value) or None, fits a credential word)
TRAPS = [
    ("sha256_checksum", "hash_checksum", "hash:sha256hex", lambda d: d.chars(64, HEX), ("artifact", "release_tarball", "download_check"),
     ("file", "‹app›-1.4.‹idx›.tar.gz"), False),
    ("md5_checksum", "hash_checksum", "hash:md5hex", lambda d: d.chars(32, HEX), ("mirror", "legacy_download"), ("algo", "md5"), False),
    ("sha1_checksum", "hash_checksum", "hash:sha1hex", lambda d: d.chars(40, HEX), ("checksum", "vendor_bundle"), ("algo", "sha1"), False),
    ("sha512_checksum", "hash_checksum", "hash:sha512hex", lambda d: d.chars(128, HEX), ("release_asset", "installer"),
     ("file", "‹app›-linux-amd64.zip"), False),
    ("sri_integrity", "hash_checksum", "hash:integrity", lambda d: "sha512-" + IV.b64(d.raw(64)), ("package_lock", "cdn_script"),
     ("resolved", "https://registry.npmjs.org/‹app›/-/‹app›-2.1.‹idx›.tgz"), False),
    ("git_commit", "hash_checksum", "id:commit", lambda d: d.chars(40, HEX), ("build_info", "source_rev"), ("ref", "main"), False),
    ("image_digest", "hash_checksum", "id:digest", lambda d: "sha256:" + d.chars(64, HEX), ("base_image", "sidecar_image"),
     ("repository", "‹reg›/‹app›"), False),
    ("http_etag", "hash_checksum", "id:etag", lambda d: d.chars(32, HEX), ("http_cache", "static_asset"),
     ("url", "https://cdn.‹domain›/static/logo.png"), False),
    ("uuid_id", "identifier", "id:uuid", V._uuid, ("tenant", "workspace"), ("name", "‹org›"), False),
    ("numeric_id", "numeric_id", "id", lambda d: str(d.between(2, 99999)), ("owner", "account_ref"), ("kind", "account"), True),
    ("small_int", "numeric_id", "set", _pick("0", "1", "2", "3", "5", "8", "16", "42", "64", "100"), ("rate_limits", "retry_policy"),
     ("unit", "count"), True),
    ("port", "numeric_id", "set", _pick("8443", "5432", "6379", "9200", "11211", "8080", "9092", "2379"), ("listener", "upstream"),
     ("host", "‹host›"), False),
    ("version", "setting_name", "set", _pick("1.4.‹idx›", "v2", "2024.11.0", "3.0.0-rc1", "10", "7"), ("release_meta", "schema"),
     ("channel", "stable"), True),
    ("plain_word", "setting_name", "set", _pick("default", "primary", "name", "main", "none", "standard", "legacy", "internal"),
     ("profile_select", "selector"), None, True),
    ("secret_name", "setting_name", "secretname", _pick("my-app-secret", "‹app›-db-credentials", "‹app›-api-keys", "‹env›-tls", "‹app›-token"),
     ("secret_ref", "k8s_secret"), ("namespace", "‹env›"), True),
    ("profile_name", "setting_name", "ref", _pick("aws_profile", "‹org›-‹env›", "default", "ci-readonly", "‹app›-deploy"),
     ("aws_cli", "cli_profile"), ("region", "‹region›"), True),
    ("boolean", "setting_name", "set", _pick("true", "false", "yes", "no", "on", "off"), ("feature", "toggle"), None, True),
    ("enum", "setting_name", "set", _pick("AES256", "HS256", "RS256", "bearer", "basic", "oauth2", "hmac-sha256"),
     ("crypto_mode", "auth_scheme"), None, True),
    ("file_path", "setting_name", "path", _pick("/etc/‹app›/key.pem", "./secrets/token", "/run/secrets/‹app›",
                                               "~/.config/‹app›/credentials", "/var/lib/‹app›/blob.bin"), ("file_refs", "mounts"), None, True),
    ("url_no_creds", "setting_name", "url", _pick("https://api.‹domain›/v1", "https://‹app›.‹domain›/hook", "http://localhost:8080",
                                                 "https://vault.‹domain›:8200", "s3://‹app›-backups/"), ("endpoint_meta", "callback"), None, True),
    ("placeholder", "placeholder_redaction", "tmpl", _pick("YOUR_API_KEY", "<token>", "<your-secret-here>", "REPLACE_ME_PLACEHOLDER",
                                                         "your-key-here"), ("template_config", "example_settings"), None, True),
    ("redacted", "placeholder_redaction", "redact", _pick("********", "[REDACTED]", "xxxxxxxxxxxx", "<redacted>", "****"),
     ("logged", "audit_dump"), None, True),
]
NEAR_MISS = [
    ("key_id", "id", lambda d: str(d.between(2, 99999))), ("auid", "id", _pick("0", "1000", "4294967295", "1001", "65534")),
    ("key_version", "set", lambda d: str(d.between(1, 24))), ("token_ttl", "set", _pick("3600", "900", "86400", "300", "1209600")),
    ("secret_name", "secretname", _pick("‹app›-secret", "‹app›-db", "‹env›-api")),
    ("auth_type", "set", _pick("basic", "bearer", "none", "oauth2", "mtls")),
    ("credentials_file", "path", _pick("~/.aws/credentials", "/etc/‹app›/credentials.json")),
    ("data_dir", "path", _pick("/var/lib/‹app›", "/data/‹app›", "./data")), ("value_type", "set", _pick("string", "int", "bool", "json")),
    ("token_url", "url", _pick("https://sso.‹domain›/oauth2/token", "https://login.‹domain›/token")),
    ("key_alias", "ref", _pick("alias/‹app›-‹env›", "alias/aws/s3")), ("blob_sha256", "hash:sha256hex", lambda d: d.chars(64, HEX)),
    ("payload_size", "set", _pick("1024", "65536", "4096", "512", "1048576")), ("item_id", "id:uuid", V._uuid),
    ("content_md5", "hash:md5b64", lambda d: IV.b64(d.raw(16))), ("request_id", "id:uuid", V._uuid),
]
NEAR_MISS_CATEGORY = "near_miss_key"

# Part 1 sections and formats that carry no pairs, and why (README_infra-config.md)
NO_HOST_FORMATS = {
    "netrc": "machine/login/password tokens only", "git-credentials": "one URL per line", "raw": "the whole file is one value",
    "pgpass": "host:port:db:user:password fields", "htpasswd": "user:hash lines", "ipsec": "selector : TYPE secret lines",
    "pem": "PEM armor", "openssl-dump": "openssl output text", "text": "keytool output text", "pickle": "binary pickle",
    "postmap": "lookup-table lines (destination credentials)", "fstab": "six whitespace fields", "redis": "fixed directive set",
    "wpa": "fixed network-block fields", "msmtp": "fixed command set", "fetchmail": "fixed rc grammar",
}
NO_HOST_SECTIONS = {89: "wg-quick / wg setconf reject unknown sections and keys",
                    104: "mount.cifs reads username/password/domain lines only, no grouping"}

# Former standalone part 2 formats with no grammatical host among the part 1 file types (README_infra-config.md)
DROPPED_FORMATS = ("makefile", "csv", "tsv", "pipe_table", "js_object", "go", "lua_table", "sql", "query_string",
                   "http_headers", "logfmt", "scala_map", "kotlin_map", "perl_hash", "elixir", "powershell", "r_assign",
                   "edn", "erlang_terms", "cli_args", "windows_reg", "block_conf")


# ---- names -----------------------------------------------------------------------------------------------------

def upper(name):
    return name.upper()  # ‹env› becomes ‹ENV›, a context name too


def bare(name):
    return name.split("_‹", 1)[0]


def camel(name):
    parts = bare(name).split("_")
    return parts[0] + "".join(p.title() for p in parts[1:])


def pascal(name):
    return "".join(p.title() for p in bare(name).split("_"))


def yaml_plain_ok(lit, flow=False):
    """The literal reads back as itself (or as the same number / boolean) when written unquoted in YAML."""
    probe = re.sub(r"‹\w+›", "x", lit)
    if flow and not re.fullmatch(r"[\w.-]+", probe):
        return False
    try:
        got = yaml.safe_load(f"k: {probe}")
    except yaml.YAMLError:
        return False
    import infra_config_grammar as GR
    return isinstance(got, dict) and GR._same(got.get("k"), probe)


class Item:
    """One key/value line of a group: an entry (a labeled value) or a sibling (plain text, not labeled)."""

    def __init__(self, key, entry=None, lit=None, numeric=False, quote=None):
        self.key, self.entry, self.numeric, self.quote = key, entry, numeric, quote
        self.lit = entry["lit"] if entry else lit
        self.text = entry["tok"] if entry else lit

    def value(self, d: Draw, quotes, bare_num=False, bare_bool=False, yaml_ok=None):
        """The value as written: quoted with one of quotes ('' = unquoted), a number or boolean bare where allowed.
        A reference trap has its quote fixed by its policy (infra_config_reference.pick_quote) and draws nothing."""
        if self.quote is not None:
            return self.quote + self.text + self.quote
        if self.lit is not None and bare_num and NUM.fullmatch(self.lit) and d.int(4):
            return self.text
        if self.lit is not None and bare_bool and self.lit in ("true", "false") and d.int(3):
            return self.text
        options = list(quotes)
        if yaml_ok is not None and "" in options and self.lit is not None and not yaml_ok(self.lit):
            options.remove("")
        q = d.choice(options)
        return q + self.text + q

    def mark(self, **kw):
        if self.entry is not None:
            self.entry.update(kw)


# ---- writers: one per host style. Each returns (insert position, block text); every entry's token is in the block
# exactly once and in group order (embed checks this). Locators say where a reader finds the value.

def _end(template, block):
    sep = "" if template.endswith("\n") or not template else "\n"
    return len(template), sep + "\n" + block


def _flat(groups, d, line, comment="# "):
    """Environment-variable style: GROUP_KEY per item, a comment naming the group above some groups."""
    out = []
    for g in groups:
        if comment and d.int(2):
            out.append(f"{comment}{bare(g['name']).replace('_', ' ')}")
        for it in g["items"]:
            name = f"{upper(g['name'])}_{it.key.upper()}"
            out.append(line(name, it))
            it.mark(qualified_key=name, locator=[name])
    return "\n".join(out) + "\n"


def h_dotenv(template, groups, d):
    def line(name, it):
        return f"{name}={it.value(d, ENVQ)}"
    for g in groups:
        for it in g["items"]:
            it.mark(separator="=", syntax="dotenv KEY=VALUE")
    return _end(template, _flat(groups, d, line))


def h_shell(template, groups, d):
    for g in groups:
        for it in g["items"]:
            it.mark(separator="=", syntax="export NAME=value")
    block = _flat(groups, d, lambda name, it: f"export {name}={it.value(d, DQSQ, bare_num=True)}")
    m = re.search(r"(?m)^(?!#|set |\s*$).", template)  # after the shebang, set -e and leading comments
    pos = m.start() if m else len(template)
    return pos, block + "\n"


def h_dockerfile(template, groups, d):
    out = []
    for g in groups:
        out.append(f"# {bare(g['name']).replace('_', ' ')}")
        out += g.get("pre", [])
        form = g["ref"]["dform"] if g.get("ref") else d.choice(("ENV=", "ENV ", "ARG"))  # a reference: ENV only
        for it in g["items"]:
            name = f"{upper(g['name'])}_{it.key.upper()}"
            if form == "ENV ":
                out.append(f"ENV {name} {it.text}")
                it.mark(separator="whitespace", syntax="Dockerfile ENV name value", locator=["ENV", name])
            else:
                instr = form[:3]
                out.append(f"{instr} {name}={it.value(d, DQNONE)}")
                it.mark(separator="=", syntax=f"Dockerfile {instr} name=value", locator=[instr, name])
            it.mark(qualified_key=name)
    block = "\n".join(out) + "\n"
    after_from = re.search(r"(?m)^FROM .*\n", template).end()
    m = re.compile(r"(?m)^(COPY|CMD|ENTRYPOINT|RUN|USER)\b").search(template, after_from)
    pos = m.start() if m else len(template)
    return pos, block


def h_systemd(template, groups, d):
    out = []
    for g in groups:
        out += g.get("pre", [])  # LoadCredential=<id>:<path> before a %d/<id> reference
        words = []
        for it in g["items"]:
            name = f"{upper(g['name'])}_{it.key.upper()}"
            words.append(f'"{name}={it.text}"' if d.int(2) else f"{name}={it.text}")
            it.mark(qualified_key=name, locator=[name], separator="=", syntax="systemd Environment=NAME=value")
        out.append("Environment=" + " ".join(words))
    m = re.search(r"(?m)^\[Service\]\n", template)
    return m.end(), "\n".join(out) + "\n"


def h_crontab(template, groups, d):
    for g in groups:
        for it in g["items"]:
            it.mark(separator="=", syntax="crontab NAME=value")
    block = _flat(groups, d, lambda name, it: f"{name}={it.value(d, NONEDQ)}")
    m = re.search(r"(?m)^[\d*@]", template)
    return (m.start() if m else len(template)), block


def h_nginx(template, groups, d):
    for g in groups:
        for it in g["items"]:
            it.mark(separator="=", syntax="nginx env NAME=value;")
    block = _flat(groups, d, lambda name, it: f"env {name}={it.text};")
    return 0, block + "\n"  # env is a main-context directive: the top of the file


def h_haproxy(template, groups, d):
    for g in groups:
        for it in g["items"]:
            it.mark(separator="whitespace", syntax="haproxy global setenv NAME value")
    block = _flat(groups, d, lambda name, it: f"    setenv {name} {it.value(d, DQNONE)}", comment="    # ")
    m = re.search(r"(?m)^global\n", template)
    if m:
        return m.end(), block
    return 0, "global\n" + block + "\n"


def h_apache(template, groups, d):
    for g in groups:
        for it in g["items"]:
            it.mark(separator="whitespace", syntax="apache SetEnv NAME value")
    return _end(template, _flat(groups, d, lambda name, it: f"SetEnv {name} {it.value(d, DQNONE)}"))


def h_ovpn(template, groups, d):
    for g in groups:
        for it in g["items"]:
            it.mark(separator="whitespace", syntax="openvpn setenv NAME value")
    block = _flat(groups, d, lambda name, it: f"setenv {name} {it.value(d, NONEDQ)}")
    m = re.search(r"(?m)^<[\w-]+>$", template)
    return (m.start() if m else len(template)), block


def _ini(sep_choices, spaced, section=lambda n: n):
    def h(template, groups, d):
        out = []
        for g in groups:
            sec = section(g["name"])
            out.append(f"[{sec}]")
            sep = d.choice(sep_choices)
            for it in g["items"]:
                s = (f" {sep} " if sep == "=" else f"{sep} ") if spaced else sep
                out.append(f"{it.key}{s}{it.text}")
                it.mark(qualified_key=f"[{sec}] {it.key}", locator=[sec, it.key], separator=sep, syntax=f"ini [section] key{sep}value")
            out.append("")
        return _end(template, "\n".join(out))
    return h


def _dotted(seps, what, syntax_name):
    def h(template, groups, d):
        out = []
        for g in groups:
            out += g.get("pre", [])  # Kafka: the config.providers declaration the ${alias:...} references need
            sep = d.choice(seps)
            for it in g["items"]:
                name = f"{g['name']}.{it.key}"
                out.append(f"{name}{sep}{it.text}")
                label = {"=": "=", " = ": "=", ":": ":", ": ": ":", " ": "whitespace"}[sep]
                shown = " " if label == "whitespace" else label
                it.mark(qualified_key=name, locator=[name], separator=label, syntax=f"{syntax_name} a.b{shown}value")
        return _end(template, "\n".join(out) + "\n")
    return h


def _yaml_value(it, d, flow=False):
    quotes = ('"', "'") if it.lit is None and flow else ('"', "'", "")
    return it.value(d, quotes, bare_num=True, bare_bool=True, yaml_ok=lambda lit: yaml_plain_ok(lit, flow))


def _yaml_groups(groups, d, prefix, top, doc=-1, indent="  "):
    """name:\\n  key: value (block) or name: {key: value} (flow); top is the path above the group names."""
    out = []
    for g in groups:
        name = prefix + g["name"]
        if not g.get("ref") and d.int(4) == 0:  # a reference trap is always a block mapping
            pairs = ", ".join(f"{it.key}: {_yaml_value(it, d, flow=True)}" for it in g["items"])
            out.append(f"{name}: {{{pairs}}}")
            sep, syntax = ":", "YAML flow mapping {key: value}"
        else:
            out.append(f"{name}:")
            out += [f"{indent}{it.key}: {_yaml_value(it, d)}" for it in g["items"]]
            sep, syntax = ":", "YAML block mapping key: value"
        for it in g["items"]:
            it.mark(qualified_key=".".join(top + [name, it.key]), locator={"doc": doc, "path": top + [name, it.key]},
                    separator=sep, syntax=syntax)
    return out


def _split(groups, place):
    return [g for g in groups if g.get("place") != place], [g for g in groups if g.get("place") == place]


def _free_id(template, options):
    """The first of options that is no word of the template (a job or resource name the reference traps add)."""
    words = set(re.findall(r"[A-Za-z_][\w-]*", re.sub(r"«.*?»", "", template)))
    return next(o for o in list(options) + [f"{options[0]}_{n}" for n in range(2, 9)] if o not in words)


def _env_lines(refs, d, indent, locate, syntax):
    """NAME: value lines of reference groups (an environment-variable map), NAME = GROUP_KEY."""
    out = []
    for g in refs:
        for it in g["items"]:
            name = f"{upper(g['name'])}_{it.key.upper()}"
            out.append(f"{indent}{name}: {it.value(d, ('',))}")
            it.mark(qualified_key=".".join(str(p) for p in locate(name)), locator={"doc": -1, "path": locate(name)},
                    separator=":", syntax=syntax)
    return out


def h_yaml(template, groups, d, prefix=""):
    groups, refs = _split(groups, "gha_job")
    pos, block = _end(template, "\n".join(_yaml_groups(groups, d, prefix, [])) + "\n")
    if not refs:
        return pos, block
    # GitHub Actions evaluates ${{ secrets.X }} in jobs.<id>.env, not in a top-level map: a job under jobs:
    m = re.search(r"(?m)^jobs:[ \t]*\n(?=([ \t]+)\S)", template)
    if not m:
        raise SystemExit("part 2 writer yaml: a GitHub Actions reference needs a jobs: map")
    i, job = m.group(1), _free_id(template, ("sync_secrets", "smoke_test", "notify", "publish_artifacts"))
    lines = [f"{i}{job}:", f"{i * 2}runs-on: ubuntu-latest", f"{i * 2}env:"]
    lines += _env_lines(refs, d, i * 3, lambda name: ["jobs", job, "env", name], "YAML GitHub Actions job env")
    lines += [f"{i * 2}steps:", f"{i * 3}- uses: actions/checkout@v4", f"{i * 3}- run: ./scripts/{job.replace('_', '-')}.sh"]
    for g in refs:
        g["insert"] = "extra"
    return pos, block, (m.end(), "\n".join(lines) + "\n")


def h_yaml_compose(template, groups, d):
    return h_yaml(template, groups, d, prefix="x-")  # compose extension fields


def _gitlab_stage(template):
    if m := re.search(r"(?m)^stages:[ \t]*\n((?:[ \t]+-[ \t]*\S.*\n)+)", template):
        return re.findall(r"-[ \t]*(\S+)", m.group(1))[-1].strip("'\"")
    if m := re.search(r"(?m)^stages:[ \t]*\[([^\]]+)\]", template):
        return m.group(1).split(",")[-1].strip().strip("'\"")
    return "test"


def h_yaml_gitlab(template, groups, d):
    groups, refs = _split(groups, "gitlab_job")
    out = _yaml_groups(groups, d, ".", [])  # hidden keys: never a job
    if refs:  # GitLab expands $VAR in a job's variables:, not in a hidden key: a job
        job = _free_id(template, ("sync_secrets", "smoke_test", "integration", "publish"))
        out += [f"{job}:", f"  stage: {_gitlab_stage(template)}", "  variables:"]
        out += _env_lines(refs, d, "    ", lambda name: [job, "variables", name], "YAML GitLab CI job variables")
        out += ["  script:", f"    - ./ci/{job.replace('_', '-')}.sh"]
    return _end(template, "\n".join(out) + "\n")


def h_yaml_dotted(template, groups, d):
    """kibana.yml / elasticsearch.yml / filebeat.yml style: flat dotted keys at the top level."""
    out = []
    for g in groups:
        for it in g["items"]:
            name = f"{g['name']}.{it.key}"
            out.append(f"{name}: {_yaml_value(it, d)}")
            it.mark(qualified_key=name, locator={"doc": -1, "path": [name]}, separator=":", syntax="YAML dotted key: value")
    return _end(template, "\n".join(out) + "\n")


def h_yaml_k8s(template, groups, d):
    """Kubernetes manifests: one more document per group, a Secret for a positive, a ConfigMap for a trap."""
    groups, refs = _split(groups, "k8s_pod")
    out, n = [], len(groups) + bool(refs)
    for i, g in enumerate(groups):
        kind, field = ("Secret", "stringData") if g["positive"] else ("ConfigMap", "data")
        out += ["---", "apiVersion: v1", f"kind: {kind}", "metadata:", f"  name: ‹app›-{g['name'].replace('_', '-')}",
                f"{field}:"]
        for it in g["items"]:
            # ConfigMap and stringData values are strings: numbers are quoted
            out.append(f"  {it.key}: {it.value(d, DQSQ)}")
            it.mark(qualified_key=f"{kind}/{g['name']}.{field}.{it.key}", locator={"doc": i - n, "path": [field, it.key]},
                    separator=":", syntax=f"YAML k8s {kind} {field}")
    if refs:  # data / stringData values are literal; a Pod's container env expands $(VAR) of an earlier entry
        pod = f"‹app›-{refs[0]['name'].replace('_', '-')}"
        out += ["---", "apiVersion: v1", "kind: Pod", "metadata:", f"  name: {pod}", "spec:", "  containers:",
                "  - name: ‹app›", "    image: ‹reg›/‹app›:1.4.‹idx›", "    env:"]
        k = 0
        for g in refs:
            r = g["ref"]
            out += [f"    - name: {r['name']}", "      valueFrom:",
                    f"        secretKeyRef: {{name: {r['secret_name']}, key: {r['secret_key']}}}"]
            for it in g["items"]:
                name = f"{upper(g['name'])}_{it.key.upper()}"
                out += [f"    - name: {name}", f"      value: {it.value(d, ('',))}"]
                it.mark(qualified_key=f"Pod/{pod}.env.{name}", locator={"doc": -1, "path": ["spec", "containers", 0, "env", k + 1, "value"]},
                        separator=":", syntax="YAML k8s Pod container env value")
                k += 2
    return _end(template, "\n".join(out) + "\n")


def h_yaml_kubeconfig(template, groups, d):
    out = ["extensions:"]
    for n, g in enumerate(groups):
        out += [f"- name: {g['name']}", "  extension:"]
        for it in g["items"]:
            out.append(f"    {it.key}: {_yaml_value(it, d)}")
            it.mark(qualified_key=f"extensions[{g['name']}].{it.key}", locator={"doc": -1, "path": ["extensions", n, "extension", it.key]},
                    separator=":", syntax="YAML kubeconfig extensions")
    return _end(template, "\n".join(out) + "\n")


def h_yaml_pulumi(template, groups, d):
    """Pulumi stack config: namespaced keys group:key under config:."""
    out = []
    for g in groups:
        for it in g["items"]:
            name = f"{camel(g['name'])}:{it.key}"
            out.append(f"  {name}: {_yaml_value(it, d)}")
            it.mark(qualified_key=f"config.{name}", locator={"doc": -1, "path": ["config", name]}, separator=":",
                    syntax="YAML Pulumi config namespace:key")
    if m := re.search(r"(?m)^config:\n", template):
        return m.end(), "\n".join(out) + "\n"
    return _end(template, "\n".join(["config:"] + out) + "\n")


def h_yaml_cfn(template, groups, d):
    """CloudFormation Mappings: Group -> Config -> key."""
    groups, refs = _split(groups, "cfn_resource")
    out = ["Mappings:"]
    for g in groups:
        out += [f"  {pascal(g['name'])}:", "    Config:"]
        for it in g["items"]:
            out.append(f"      {it.key}: {_yaml_value(it, d)}")
            it.mark(qualified_key=f"Mappings.{pascal(g['name'])}.Config.{it.key}",
                    locator={"doc": -1, "path": ["Mappings", pascal(g["name"]), "Config", it.key]}, separator=":",
                    syntax="YAML CloudFormation Mappings")
    if not refs:
        return _end(template, "\n".join(out) + "\n")
    # Mappings take no dynamic reference; a resource property does: a Lambda function's environment
    res = _free_id(template, (pascal(refs[0]["name"]) + "Function", "SecretsSyncFunction"))
    lines = [f"  {res}:", "    Type: AWS::Lambda::Function", "    Properties:", "      Handler: index.handler",
             "      Runtime: python3.12", "      Role: arn:aws:iam::‹account›:role/‹app›-lambda", "      Code:",
             "        ZipFile: |", "          def handler(event, context):", "              return {}",
             "      Environment:", "        Variables:"]
    lines += _env_lines(refs, d, "          ", lambda name: ["Resources", res, "Properties", "Environment", "Variables", name],
                        "YAML CloudFormation resource property")
    if m := re.search(r"(?m)^Resources:[ \t]*\n", template):
        for g in refs:
            g["insert"] = "extra"
        return (*_end(template, "\n".join(out) + "\n"), (m.end(), "\n".join(lines) + "\n"))
    return _end(template, "\n".join(out + ["Resources:"] + lines) + "\n")


def h_json(template, groups, d):
    close = template.rstrip().rfind("}")
    last = len(template[:close].rstrip()) - 1
    m = re.search(r"\n( +)\"", template)
    indent = m.group(1) if m else "  "
    members, top = [], ([-1] if template.lstrip().startswith("[") else [])  # a root array: its last object
    for g in groups:
        if d.int(3) == 0:
            inner = ", ".join(f'"{it.key}": {it.value(d, DQ, bare_num=True, bare_bool=True)}' for it in g["items"])
            members.append(f'{indent}"{g["name"]}": {{{inner}}}')
        else:
            inner = ",\n".join(f'{indent * 2}"{it.key}": {it.value(d, DQ, bare_num=True, bare_bool=True)}' for it in g["items"])
            members.append(f'{indent}"{g["name"]}": {{\n{inner}\n{indent}}}')
        for it in g["items"]:
            it.mark(qualified_key=f"{g['name']}.{it.key}", locator=top + [g["name"], it.key], separator=":", syntax='JSON "key": value')
    lead = "\n" if template[last] == "{" else ",\n"
    return last + 1, lead + ",\n".join(members)


def h_toml(template, groups, d):
    out = []
    inline = d.int(2)
    if inline:
        out.append("[‹app›]")
    for g in groups:
        q = ('"', "'")
        if inline:
            pairs = ", ".join(f"{it.key} = {it.value(d, q, bare_num=True, bare_bool=True)}" for it in g["items"])
            out.append(f"{g['name']} = {{ {pairs} }}")
            path, syntax = ["‹app›", g["name"]], "TOML inline table { key = value }"
        else:
            out += ["", f"[{g['name']}]"] + [f"{it.key} = {it.value(d, q, bare_num=True, bare_bool=True)}" for it in g["items"]]
            path, syntax = [g["name"]], "TOML [table] key = value"
        for it in g["items"]:
            it.mark(qualified_key=".".join(path + [it.key]), locator=path + [it.key], separator="=", syntax=syntax)
    return _end(template, "\n".join(out).lstrip("\n") + "\n")


def h_xml(template, groups, d):
    close = template.rstrip().rfind("</")
    pos = template.rfind("\n", 0, close) + 1
    out = []
    for g in groups:
        if d.int(3) == 0:
            attrs = " ".join(f'{it.key}="{it.text}"' for it in g["items"])
            out.append(f"  <{g['name']} {attrs}/>")
            for it in g["items"]:
                it.mark(qualified_key=f"{g['name']}@{it.key}", locator={"path": [g["name"]], "attr": it.key},
                        separator="attribute =", syntax='XML attribute key="value"')
        else:
            out.append(f"  <{g['name']}>")
            for it in g["items"]:
                out.append(f"    <{it.key}>{it.text}</{it.key}>")
                it.mark(qualified_key=f"{g['name']}/{it.key}", locator={"path": [g["name"], it.key]},
                        separator="<key>…</key>", syntax="XML element <key>value</key>")
            out.append(f"  </{g['name']}>")
    return pos, "\n".join(out) + "\n"


def _hcl_obj(groups, d, indent, top):
    out = []
    for g in groups:
        if d.int(3) == 0:
            pairs = ", ".join(f"{it.key} = {it.value(d, DQ, bare_num=True, bare_bool=True)}" for it in g["items"])
            out.append(f"{indent}{g['name']} = {{ {pairs} }}")
        else:
            out.append(f"{indent}{g['name']} = {{")
            out += [f"{indent}  {it.key} = {it.value(d, DQ, bare_num=True, bare_bool=True)}" for it in g["items"]]
            out.append(f"{indent}}}")
        for it in g["items"]:
            it.mark(qualified_key=".".join(top + [g["name"], it.key]), locator=top + [g["name"], it.key], separator="=",
                    syntax="HCL object key = value")
    return out


def h_hcl_locals(template, groups, d):
    decls = [g["ref"]["decl"] for g in groups if g.get("ref") and g["ref"].get("decl")]  # variable / data blocks
    return _end(template, "\n".join(decls + ["locals {"] + _hcl_obj(groups, d, "  ", ["locals"]) + ["}"]) + "\n")


def h_hcl_top(template, groups, d):
    return _end(template, "\n".join(_hcl_obj(groups, d, "", [])) + "\n")


def _ruby_hash(g, d):
    if d.int(2):
        pairs = ", ".join(f"{it.key}: {it.value(d, DQSQ, bare_num=True, bare_bool=True)}" for it in g["items"])
        sep, syntax = ":", "Ruby hash key: value"
    else:
        pairs = ", ".join(f"'{it.key}' => {it.value(d, DQSQ, bare_num=True, bare_bool=True)}" for it in g["items"])
        sep, syntax = "=>", "Ruby hash 'key' => value"
    return "{ " + pairs + " }", sep, syntax


def h_ruby_vagrant(template, groups, d):
    out = []
    for g in groups:
        h, sep, syntax = _ruby_hash(g, d)
        out.append(f"{g['name']} = {h}")
        for it in g["items"]:
            it.mark(qualified_key=f"{g['name']}[{it.key}]", locator=[g["name"], it.key], separator=sep, syntax=syntax)
    m = re.search(r"(?m)^Vagrant\.configure", template)
    return m.start(), "\n".join(out) + "\n\n"


def h_ruby_knife(template, groups, d):
    out = []
    for g in groups:
        h, sep, syntax = _ruby_hash(g, d)
        name = f"knife[:{g['name']}]"
        out.append(f"{name} = {h}")
        for it in g["items"]:
            it.mark(qualified_key=f"{name}[{it.key}]", locator=[name, it.key], separator=sep, syntax=syntax)
    return _end(template, "\n".join(out) + "\n")


def h_groovy(template, groups, d):
    out = []
    for g in groups:
        pairs = ", ".join(f"{it.key}: {it.value(d, SQDQ, bare_num=True, bare_bool=True)}" for it in g["items"])
        out.append(f"def {camel(g['name'])} = [{pairs}]")
        for it in g["items"]:
            it.mark(qualified_key=f"{camel(g['name'])}.{it.key}", locator=[camel(g["name"]), it.key], separator=":",
                    syntax="Groovy map [key: value]")
    m = re.search(r"(?m)^pipeline \{", template)
    return m.start(), "\n".join(out) + "\n\n"


def h_python(template, groups, d):
    out = []
    for g in groups:
        name = upper(bare(g["name"]))
        if d.int(3) == 0:
            pairs = ", ".join(f"{it.key}={it.value(d, DQSQ, bare_num=True)}" for it in g["items"])
            out.append(f"{name} = dict({pairs})")
            sep, syntax = "=", "Python dict(key=value)"
        else:
            pairs = ", ".join(f'"{it.key}": {it.value(d, DQSQ, bare_num=True)}' for it in g["items"])
            out.append(f"{name} = {{{pairs}}}")
            sep, syntax = ":", 'Python dict {"key": value}'
        for it in g["items"]:
            it.mark(qualified_key=f"{name}[{it.key}]", locator=[name, it.key], separator=sep, syntax=syntax)
    return _end(template, "\n".join(out) + "\n")


def h_php(template, groups, d):
    out = []
    for g in groups:
        items = [f"    '{it.key}' => {it.value(d, SQ, bare_num=True)}," for it in g["items"]]
        if d.int(2):
            out += [f"${g['name']} = ["] + items + ["];"]
        else:
            out += [f"${g['name']} = array("] + items + [");"]
        for it in g["items"]:
            it.mark(qualified_key=f"${g['name']}['{it.key}']", locator=[f"${g['name']}", it.key], separator="=>",
                    syntax="PHP array 'key' => value")
    m = re.search(r"(?m)^(\$table_prefix|require_once|/\* That's all)", template)
    return (m.start() if m else len(template)), "\n".join(out) + "\n\n"


def h_logstash(template, groups, d):
    out = ["filter {"]
    for g in groups:
        out += ["  mutate {", f'    id => "{g["name"]}"', "    add_field => {"]
        for it in g["items"]:
            out.append(f'      "{it.key}" => {it.value(d, DQ, bare_num=True)}')
            it.mark(qualified_key=f"mutate[{g['name']}].add_field.{it.key}", locator=[g["name"], "add_field", it.key],
                    separator="=>", syntax='Logstash hash "key" => value')
        out += ["    }", "  }"]
    out.append("}")
    return _end(template, "\n".join(out) + "\n")


def h_jaas(template, groups, d):
    out = []
    for g in groups:
        name = pascal(g["name"]) + "Client"
        out += [f"{name} {{", "  org.apache.kafka.common.security.plain.PlainLoginModule required"]
        for n, it in enumerate(g["items"]):
            out.append(f'  {it.key}="{it.text}"' + (";" if n == len(g["items"]) - 1 else ""))
            it.mark(qualified_key=f"{name}.{it.key}", locator=[name, it.key], separator="=", syntax='JAAS option key="value"')
        out.append("};")
    return _end(template, "\n".join(out) + "\n")


HOSTS = {
    "dotenv": ("dotenv", h_dotenv), "shell": ("shell", h_shell), "dockerfile": ("dockerfile", h_dockerfile),
    "systemd": ("systemd", h_systemd), "crontab": ("crontab", h_crontab), "nginx": ("nginx", h_nginx),
    "haproxy": ("haproxy", h_haproxy), "apache": ("apache", h_apache), "ovpn": ("ovpn", h_ovpn),
    "ini": ("ini", _ini(("=",), True)), "ini_tight": ("ini", _ini(("=",), False)),
    "ini_colon": ("ini", _ini(("=", ":"), True)), "ini_ansible": ("ini", _ini(("=",), False, lambda n: f"{n}:vars")),
    "properties": ("properties", _dotted(("=", " = ", ": ", ":", " "), "properties", "properties")),
    "sysctl": ("sysctl", _dotted((" = ",), "sysctl", "rabbitmq.conf")), "npmrc": ("npmrc", _dotted(("=",), "npmrc", "npmrc")),
    "yaml": ("yaml", h_yaml), "yaml_compose": ("yaml", h_yaml_compose), "yaml_gitlab": ("yaml", h_yaml_gitlab),
    "yaml_dotted": ("yaml", h_yaml_dotted), "yaml_k8s": ("yaml", h_yaml_k8s), "yaml_kubeconfig": ("yaml", h_yaml_kubeconfig),
    "yaml_pulumi": ("yaml", h_yaml_pulumi), "yaml_cfn": ("yaml", h_yaml_cfn),
    "json": ("json", h_json), "toml": ("toml", h_toml), "xml": ("xml", h_xml),
    "hcl_locals": ("hcl", h_hcl_locals), "hcl_top": ("hcl", h_hcl_top),
    "ruby_vagrant": ("ruby", h_ruby_vagrant), "ruby_knife": ("ruby", h_ruby_knife), "groovy": ("groovy", h_groovy),
    "python": ("python", h_python), "php": ("php", h_php), "logstash": ("logstash", h_logstash), "jaas": ("jaas", h_jaas),
}
SECTION_STYLE = {2: "yaml_compose", 5: "yaml_k8s", 6: "yaml_k8s", 7: "yaml_kubeconfig", 14: "yaml_pulumi", 15: "yaml_cfn",
                 22: "yaml_gitlab", 58: "yaml_dotted", 60: "yaml_dotted", 78: "yaml_dotted", 79: "yaml_dotted",
                 10: "hcl_locals", 17: "hcl_locals", 11: "hcl_top", 13: "hcl_top", 18: "ruby_vagrant", 19: "ruby_knife",
                 16: "ini_ansible", 37: "ini_tight", 99: "ini_tight", 39: "ini_colon", 46: "ini_colon", 47: "ini_colon"}


def host_style(section_no: int, fmt: str) -> str | None:
    """The HOSTS key a part 1 file of this section and format carries pairs with, or None."""
    if section_no in NO_HOST_SECTIONS or fmt in NO_HOST_FORMATS:
        return None
    style = SECTION_STYLE.get(section_no)
    if style and HOSTS[style][0] == fmt:
        return style
    return fmt if fmt in HOSTS else None


# ---- planning --------------------------------------------------------------------------------------------------

def trap_for(key, n):
    """The n-th trap that fits under key (checksums and ids are not put under password-like words)."""
    fits = [t for t in TRAPS if t[6] or key not in CRED_WORD_KEYS]
    return fits[n % len(fits)]


def _entry(role, key, tok, value_kind, category, lit=None):
    return {"role": role, "key": key, "tok": tok, "lit": lit, "value_kind": value_kind, "category": category}


def plan(first_pair: int, n_pairs: int, near_miss: int, d: Draw, template: str, fmt: str):
    """Groups for pairs first_pair .. first_pair + n_pairs - 1 (global rotation) plus near-miss near_miss."""
    groups, used = [], set()
    taken = set(re.findall(r"[A-Za-z_][\w-]*", re.sub(r"«.*?»", "", template).lower()))

    def name(options):
        for base in list(options) + [f"{options[0]}_{n}" for n in range(2, 9)]:
            nm = base + ("_‹env›" if d.int(4) == 0 else "")
            if base not in used and base not in taken:
                used.add(base)
                return nm
        raise RuntimeError("no group name")
    for j in range(first_pair, first_pair + n_pairs):
        key = KEYS[j % len(KEYS)]
        pos_name, pos_spec = POSITIVE[(j // len(KEYS) + j) % len(POSITIVE)]
        typ = "TOKEN" if key in TOKEN_KEYS else "SECRET"
        pos = _entry("positive", key, f"«{pos_spec}@{typ}»", pos_name, "positive")
        pg = {"name": name([POS_GROUPS[(j * 5 + j // len(KEYS)) % len(POS_GROUPS)]]), "positive": True, "items": [Item(key, pos)]}
        tname, cat, kind, gen, tgroups, sib, _ = trap_for(key, j // len(KEYS) + 7 * (j % len(KEYS)))
        lit = gen(d)
        while fmt == "xml" and re.search(r"[<&]", lit):
            lit = gen(d)
        trap = _entry("trap", key, f"«{kind}={lit}»", tname, cat, lit)
        items = ([Item(sib[0], lit=sib[1], numeric=bool(NUM.fullmatch(sib[1])))] if sib else []) + [Item(key, trap)]
        k = d.int(len(tgroups))
        tg = {"name": name(tgroups[k:] + tgroups[:k]), "positive": False, "items": items}
        groups.append([pg, tg] if d.int(2) else [tg, pg])
    nk, nkind, ngen = NEAR_MISS[near_miss % len(NEAR_MISS)]
    nlit = ngen(d)
    nm = _entry("near_miss", nk, f"«{nkind}={nlit}»", nk, NEAR_MISS_CATEGORY, nlit)
    first_pos = next(g for pair in groups for g in pair if g["positive"])
    first_pos["items"].insert(0, Item(nk, nm))
    return [g for pair in groups for g in pair]


# ---- reference traps (infra_config_reference.py) ------------------------------------------------------------

REF_GROUPS = {"env": ("from_env", "env_ref", "runtime_env", "env_injected"),
              "secret_store": ("secret_store", "vault_ref", "external_secret", "store_ref"),
              "ci_variable": ("ci_secret", "pipeline_secret", "ci_vars"),
              "property": ("sys_prop", "property_ref", "resolved_prop"),
              "template_var": ("template_var", "var_ref", "input_var"),
              "file": ("secret_file", "mounted_secret", "credential_file")}
KAFKA_PROVIDERS = {"env": "EnvVarConfigProvider", "file": "FileConfigProvider", "dir": "DirectoryConfigProvider"}


def _group_name(options, used, taken, d):
    for base in list(options) + [f"{options[0]}_{n}" for n in range(2, 9)]:
        nm = base + ("_‹env›" if d.int(4) == 0 else "")
        if base not in used and base not in taken:
            used.add(base)
            return nm
    raise RuntimeError("no group name")


def _hcl_decl(ref, d, names):
    t = ref["slots"].get("t")
    if ref["form"].startswith("data.aws_secretsmanager"):
        sm, _, _ = REF._pick_name(d, REF.SM, False, names)
        names.add(sm)
        return f'data "aws_secretsmanager_secret_version" "{t}" {{\n  secret_id = "{sm}"\n}}\n'
    if ref["form"].startswith("data.aws_ssm_parameter"):
        ssm, _, _ = REF._pick_name(d, REF.SSM, False, names)
        names.add(ssm)
        return f'data "aws_ssm_parameter" "{t}" {{\n  name            = "{ssm}"\n  with_decryption = true\n}}\n'
    if t:
        return f'variable "{t}" {{\n  type      = string\n  sensitive = true\n}}\n'
    return None


def plan_refs(groups, first_pair: int, n_pairs: int, d: Draw, template: str, style: str, section_no: int, path: str,
              counter: dict) -> list[dict]:
    """One reference trap per pair, under the pair's positive key, in a group of its own (after every other group,
    so the other pairs draw exactly what they drew before), when the section's reader resolves a reference
    (infra_config_reference.POLICY); [] otherwise."""
    pol = REF.policy_for(section_no, style, path)
    if pol is None:
        return []
    plain = re.sub(r"«.*?»", "", template)
    taken = set(re.findall(r"[A-Za-z_][\w-]*", plain.lower()))
    used = {re.sub(r"_‹env›$", "", g["name"]) for g in groups}
    names = set(re.findall(r"[A-Za-z_][\w.-]*", plain))  # a referred name is not one the file already has
    apps = tuple(REF.names_db()["parts"]["apps"])
    out = []
    for j in range(first_pair, first_pair + n_pairs):
        key = KEYS[j % len(KEYS)]
        n = counter[(pol.section, pol.styles)] = counter.get((pol.section, pol.styles), -1) + 1
        ref = REF.make(pol, d, n, names, apps)
        opts = REF_GROUPS[ref["family"]]
        k = d.int(len(opts))
        g = {"name": _group_name(opts[k:] + opts[:k], used, taken, d), "positive": False, "ref": ref, "place": pol.place}
        entry = _entry("reference", key, REF.token(ref), ref["syntax"], "reference", ref["value"])
        entry["reference"] = {"syntax": ref["syntax"], "form": ref["form"], "family": ref["family"],
                              "name_shape": ref["name_shape"], "hint_free": ref["hint_free"], "placement": pol.place,
                              "policy": pol.section, "host_style": style}
        items = [Item(key, entry, quote=ref["quote"])]
        if pol.sibling and pol.place in ("pair", "hcl_locals", "kafka_provider") and d.int(2):
            items.insert(0, Item("source", lit=ref["source"]))
        g["items"] = items
        if pol.place == "env_only":
            ref["dform"] = d.choice(("ENV=", "ENV "))
            g["pre"] = [f"ARG {ref['name']}"] if d.int(2) else []
        elif pol.place == "k8s_pod":
            for slot, field in ((REF.K8SN, "secret_name"), (REF.K8SK, "secret_key")):
                ref[field] = REF._pick_name(d, slot, False, names)[0]
                names.add(ref[field])
        elif pol.place == "systemd_cred":
            g["pre"] = [f"LoadCredential={ref['name']}:/etc/‹app›/credentials/{ref['name']}"]
        elif pol.place == "hcl_locals":
            ref["decl"] = _hcl_decl(ref, d, names)
        out.append(g)
    if pol.place == "kafka_provider":  # declare the providers once, before the first reference
        aliases = sorted({re.match(r"\$\{(\w+):", g["ref"]["value"]).group(1) for g in out})
        out[0]["pre"] = [f"config.providers={','.join(aliases)}"] + [
            f"config.providers.{a}.class=org.apache.kafka.common.config.provider.{KAFKA_PROVIDERS[a]}" for a in aliases]
    return out


def embed(style: str, template: str, groups: list[dict], d: Draw):
    """(template with the pairs inserted, the inserted ranges (the block first, then the reference block a writer
    put elsewhere in the file, if any), entries in token order, each with tpos: its token's offset)."""
    fmt, writer = HOSTS[style]
    for g in groups:
        for it in g["items"]:
            it.mark(group=g["name"])
    pos, block, *extra = writer(template, groups, d)
    inserts = []
    for where, (p, txt) in (("main", (pos, block)), *(("extra", x) for x in extra)):
        ents = [it.entry for g in groups if (g.get("insert") == "extra") == (where == "extra")
                for it in g["items"] if it.entry is not None]
        if re.findall(r"«.*?»", txt) != [e["tok"] for e in ents]:
            raise SystemExit(f"part 2 writer {style}: tokens out of order or missing ({where})")
        inserts.append((p, where != "main", txt, ents))
    out, last, shift, ranges = [], 0, 0, {}
    for p, is_extra, txt, ents in sorted(inserts, key=lambda x: (x[0], not x[1])):
        out.append(template[last:p])
        start = p + shift
        for m, e in zip(re.finditer(r"«.*?»", txt), ents):
            e["tpos"] = start + m.start()
        ranges[is_extra] = (start, start + len(txt))
        out.append(txt)
        shift += len(txt)
        last = p
    out.append(template[last:])
    entries = sorted((e for *_, ents in inserts for e in ents), key=lambda e: e["tpos"])
    for e in entries:
        e.update(host_style=style, host_format=fmt)
    return "".join(out), [ranges[False]] + ([ranges[True]] if True in ranges else []), entries
