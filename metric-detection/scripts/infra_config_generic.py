"""Part 2 of the infra-config dataset: generic keys with many separators and file formats.

The keys (KEYS) give no hint that a value is a secret: key, value, data, k, blob, ... A file holds pairs in small
groups, one group per pair, so the text around a pair is what a reader has to go on:
  positive  a random secret (hex, base64 padded or not, url-safe base64, alphanumerics, of varied lengths) in a group
            whose name says what it is for (stripe, webhook_signing, vault, ...). Gold.
  trap      the SAME generic key, in the same file, holding something that is not a credential: a checksum next to
            the file it checks, a commit or image digest, a UUID or number used as an id, a name, a switch, an enum,
            a path, a URL, a secret's name or an environment reference, a placeholder or a redaction. Not gold.
  near-miss a key that only looks generic (key_id, auid, token_ttl, secret_name, ...) holding a non-credential.

Every format has FILES files; file i holds pairs 4i..4i+3: for each, one positive and one trap with the same key,
plus one near-miss. Keys, value kinds, trap kinds and separators rotate over the formats so that every key meets
every format, and the counts come out even (README_infra-config.md lists them).
"""
from __future__ import annotations

from collections import Counter

import build_infra_config as B

FILES = 4
PAIRS_PER_FILE = 4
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
              "sentry", "license", "jwt", "session", "payments", "internal_api", "mailgun", "github_app")
# traps: (name, token spec, group, sibling (key, value) or None, allowed under a credential-word key)
TRAPS = [
    ("sha256_checksum", "hash:sha256hex", "artifact", ("file", "‹app›-1.4.‹idx›.tar.gz"), False),
    ("md5_checksum", "hash:md5hex", "download", ("algo", "md5"), False),
    ("sha1_checksum", "hash:sha1hex", "checksum", ("algo", "sha1"), False),
    ("sha512_checksum", "hash:sha512hex", "release_asset", ("file", "‹app›-linux-amd64.zip"), False),
    ("sri_integrity", "hash:integrity", "package", ("resolved", "https://registry.npmjs.org/‹app›/-/‹app›-2.1.‹idx›.tgz"), False),
    ("git_commit", "id:commit", "build_info", ("ref", "main"), False),
    ("http_etag", "id:etag", "http_cache", ("url", "https://cdn.‹domain›/static/logo.png"), False),
    ("image_digest", "id:digest", "image", ("repository", "‹reg›/‹app›"), False),
    ("uuid_id", "id:uuid", "tenant", ("name", "‹org›"), False),
    ("numeric_id", "id=1234;48213;90017;7;31337", "owner", ("kind", "account"), True),
    ("small_int", "set=0;1;3;42;64", "limits", ("unit", "count"), True),
    ("port", "set=8443;5432;6379;9200;11211", "listener", ("host", "‹host›"), False),
    ("version", "set=1.4.2;v2;2024.11.0;3.0.0-rc1;10", "release", ("channel", "stable"), True),
    ("plain_word", "set=default;primary;name;main;none", "profile", None, True),
    ("secret_name", "secretname=my-app-secret;‹app›-db-credentials;‹app›-api-keys;‹env›-tls;‹app›-token", "k8s", ("namespace", "‹env›"), True),
    ("profile_name", "ref=aws_profile;‹org›-‹env›;default;ci-readonly;‹app›-deploy", "aws", ("region", "‹region›"), True),
    ("boolean", "set=true;false;yes;no;on", "feature", None, True),
    ("enum", "set=AES256;HS256;bearer;basic;oauth2", "crypto", None, True),
    ("file_path", "path=/etc/‹app›/key.pem;./secrets/token;/run/secrets/‹app›;~/.config/‹app›/credentials;/var/lib/‹app›/blob.bin",
     "files", None, True),
    ("url_no_creds", "url=https://api.‹domain›/v1;https://‹app›.‹domain›/hook;http://localhost:8080;https://vault.‹domain›:8200;s3://‹app›-backups/",
     "endpoint", None, True),
    ("env_reference", "ref=${%s};$%s;%%s%;${env:%s};{{ .Values.%l }}", "deploy", None, True),
    ("placeholder", "tmpl=YOUR_API_KEY;<token>;<your-secret-here>;REPLACE_ME_PLACEHOLDER;your-key-here", "template_config", None, True),
    ("redacted", "redact=********;[REDACTED];xxxxxxxxxxxx;<redacted>;****", "logged", None, True),
]
NEAR_MISS = [
    ("key_id", "id=1234;7731;20481;42;991"), ("auid", "id=0;1000;4294967295;1001;0"), ("key_version", "set=3;1;12;2;7"),
    ("token_ttl", "set=3600;900;86400;300;1209600"), ("secret_name", "secretname=‹app›-secret;‹app›-db;‹env›-api"),
    ("auth_type", "set=basic;bearer;none;oauth2;mtls"), ("credentials_file", "path=~/.aws/credentials;/etc/‹app›/credentials.json"),
    ("data_dir", "path=/var/lib/‹app›;/data/‹app›;./data"), ("value_type", "set=string;int;bool;json;secret"),
    ("token_url", "url=https://sso.‹domain›/oauth2/token;https://login.‹domain›/token"), ("key_alias", "ref=alias/‹app›-‹env›;alias/aws/s3"),
    ("blob_sha256", "hash:sha256hex"), ("payload_size", "set=1024;65536;4096;512;1048576"), ("item_id", "id:uuid"),
    ("content_md5", "hash:md5b64"), ("request_id", "id:uuid"),
]


def up(k):
    return k.upper()


def title(k):
    return k[:1].upper() + k[1:]


def camel(g):
    parts = g.split("_")
    return parts[0] + "".join(p.title() for p in parts[1:])


def pascal(g):
    return "".join(p.title() for p in g.split("_"))


# ---- writers: entries -> text. An entry is dict(key, sep, tok, group, sib); tok is the «spec» of its value. Every
# writer emits each entry's token exactly once and in entry order (part2 checks this). sib values are literal.

def w_dotenv(es, v):
    out = []
    for e in es:
        out.append(f"# {e['group']}")
        if e["sib"]:
            out.append(f"{up(e['sib'][0])}={e['sib'][1]}")
        q = ('"', "'", "")[v % 3] if e["sep"] == "=" else ""
        sep = "=" if e["sep"] == "=" else ": "
        out.append(f"{up(e['key'])}{sep}{q}{e['tok']}{q}")
    return "\n".join(out) + "\n"


def w_shell(es, v):
    out = ["#!/usr/bin/env bash", "set -euo pipefail"]
    for e in es:
        out.append(f"# {e['group']}")
        if e["sib"]:
            out.append(f"export {up(e['sib'][0])}={e['sib'][1]}")
        out.append(f"export {up(e['key'])}=\"{e['tok']}\"" if e["sep"] == "=" else f"{e['key']}='{e['tok']}'; export {e['key']}")
    return "\n".join(out) + "\n"


def w_dockerfile(es, v):
    out = ["FROM alpine:3.20"]
    for e in es:
        out.append(f"# {e['group']}")
        if e["sib"]:
            out.append(f"ARG {up(e['sib'][0])}={e['sib'][1]}")
        if e["sep"] == "=":
            out.append(f"ENV {up(e['key'])}=\"{e['tok']}\"")
        elif e["sep"] == "space":
            out.append(f"ENV {up(e['key'])} {e['tok']}")
        else:
            out.append(f"ARG {up(e['key'])}={e['tok']}")
    out.append("CMD [\"/app/run\"]")
    return "\n".join(out) + "\n"


def w_makefile(es, v):
    out = []
    for e in es:
        out.append(f"# {e['group']}")
        if e["sib"]:
            out.append(f"{up(e['sib'][0])} = {e['sib'][1]}")
        out.append(f"{up(e['key'])} {e['sep']} {e['tok']}")
    out += ["", "deploy:", "\t./scripts/deploy.sh"]
    return "\n".join(out) + "\n"


def w_systemd(es, v):
    out = ["[Unit]", "Description=‹app›", "", "[Service]"]
    for e in es:
        out.append(f"# {e['group']}")
        if e["sib"]:
            out.append(f"Environment={up(e['sib'][0])}={e['sib'][1]}")
        out.append(f"Environment=\"{up(e['key'])}={e['tok']}\"" if v % 2 else f"Environment={up(e['key'])}={e['tok']}")
    out += ["ExecStart=/opt/‹app›/bin/server", "", "[Install]", "WantedBy=multi-user.target"]
    return "\n".join(out) + "\n"


def w_ini(es, v):
    out = []
    for e in es:
        out.append(f"[{e['group']}]")
        s = " = " if e["sep"] == "=" else ": "
        if e["sib"]:
            out.append(f"{e['sib'][0]}{s}{e['sib'][1]}")
        out.append(f"{e['key']}{s}{e['tok']}")
        out.append("")
    return "\n".join(out)


def w_properties(es, v):
    out = []
    for e in es:
        s = {"=": "=", ":": ": ", "space": " "}[e["sep"]]
        if e["sib"]:
            out.append(f"{e['group']}.{e['sib'][0]}{s}{e['sib'][1]}")
        out.append(f"{e['group']}.{e['key']}{s}{e['tok']}")
    return "\n".join(out) + "\n"


def w_yaml(es, v):
    out = []
    for e in es:
        q = ('"', "", "'")[v % 3]
        if e["sep"] == "flow":
            sib = f"{e['sib'][0]}: {e['sib'][1]}, " if e["sib"] else ""
            out.append(f"{e['group']}: {{{sib}{e['key']}: {q}{e['tok']}{q}}}")
            continue
        out.append(f"{e['group']}:")
        if e["sib"]:
            out.append(f"  {e['sib'][0]}: {e['sib'][1]}")
        out.append(f"  {e['key']}: {q}{e['tok']}{q}")
    return "\n".join(out) + "\n"


def w_json(es, v):
    blocks = []
    for e in es:
        sib = f'"{e["sib"][0]}": "{e["sib"][1]}", ' if e["sib"] else ""
        blocks.append(f'  "{e["group"]}": {{{sib}"{e["key"]}": "{e["tok"]}"}}' if v % 2 else
                      f'  "{e["group"]}": {{\n' + (f'    "{e["sib"][0]}": "{e["sib"][1]}",\n' if e["sib"] else "")
                      + f'    "{e["key"]}": "{e["tok"]}"\n  }}')
    return "{\n" + ",\n".join(blocks) + "\n}\n"


def w_toml(es, v):
    out = []
    for e in es:
        q = '"' if v % 2 else "'"
        if e["sep"] == "inline":
            sib = f'{e["sib"][0]} = "{e["sib"][1]}", ' if e["sib"] else ""
            out.append(f"{e['group']} = {{ {sib}{e['key']} = {q}{e['tok']}{q} }}")
        else:
            out.append(f"[{e['group']}]")
            if e["sib"]:
                out.append(f'{e["sib"][0]} = "{e["sib"][1]}"')
            out.append(f"{e['key']} = {q}{e['tok']}{q}")
        out.append("")
    return "\n".join(out)


def w_xml(es, v):
    out = ['<?xml version="1.0" encoding="UTF-8"?>', "<config>"]
    for e in es:
        if e["sep"] == "xml_attr":
            sib = f' {e["sib"][0]}="{e["sib"][1]}"' if e["sib"] else ""
            out.append(f'  <{e["group"]}{sib} {e["key"]}="{e["tok"]}"/>')
        else:
            out.append(f"  <{e['group']}>")
            if e["sib"]:
                out.append(f"    <{e['sib'][0]}>{e['sib'][1]}</{e['sib'][0]}>")
            out.append(f"    <{e['key']}>{e['tok']}</{e['key']}>")
            out.append(f"  </{e['group']}>")
    out.append("</config>")
    return "\n".join(out) + "\n"


def w_hcl(es, v):
    out = []
    for e in es:
        out.append(f'{e["group"]} "‹app›" {{' if v % 2 else f"{e['group']} {{")
        if e["sib"]:
            out.append(f'  {e["sib"][0]} = "{e["sib"][1]}"')
        out.append(f'  {e["key"]} = "{e["tok"]}"')
        out.append("}")
        out.append("")
    return "\n".join(out)


def w_blockconf(es, v):  # nginx / BIND / unbound-style: key "value";
    out = []
    for e in es:
        out.append(f"{e['group']} {{")
        if e["sib"]:
            out.append(f'    {e["sib"][0]} "{e["sib"][1]}";')
        out.append(f'    {e["key"]} "{e["tok"]}";' if v % 2 == 0 else f"    {e['key']} {e['tok']};")
        out.append("};" if v % 2 == 0 else "}")
    return "\n".join(out) + "\n"


def w_apache(es, v):
    out = []
    for e in es:
        out.append(f'<{pascal(e["group"])} "‹app›">')
        if e["sib"]:
            out.append(f"    {title(e['sib'][0])} {e['sib'][1]}")
        out.append(f'    {title(e["key"])} "{e["tok"]}"' if v % 2 else f"    {title(e['key'])} {e['tok']}")
        out.append(f"</{pascal(e['group'])}>")
    return "\n".join(out) + "\n"


def tab(sep):
    def w(es, v):
        d = {"csv": ",", "tsv": "\t", "pipe": "|"}[sep]
        out = [d.join(("section", "field", "value"))]
        for e in es:
            if e["sib"]:
                out.append(d.join((e["group"], e["sib"][0], e["sib"][1])))
            out.append(d.join((e["group"], e["key"], e["tok"])))
        return "\n".join(out) + "\n"
    return w


def w_php(es, v):
    q = "'" if v % 2 == 0 else '"'
    out = ["<?php", "", "return ["]
    for e in es:
        out.append(f"    {q}{e['group']}{q} => [")
        if e["sib"]:
            out.append(f"        {q}{e['sib'][0]}{q} => {q}{e['sib'][1]}{q},")
        out.append(f"        {q}{e['key']}{q} => {q}{e['tok']}{q},")
        out.append("    ],")
    out.append("];")
    return "\n".join(out) + "\n"


def w_ruby(es, v):
    out = ["CONFIG = {"]
    for e in es:
        if e["sep"] == "=>":
            sib = f"'{e['sib'][0]}' => '{e['sib'][1]}', " if e["sib"] else ""
            out.append(f"  '{e['group']}' => {{ {sib}'{e['key']}' => '{e['tok']}' }},")
        else:
            sib = f"{e['sib'][0]}: '{e['sib'][1]}', " if e["sib"] else ""
            out.append(f"  {e['group']}: {{ {sib}{e['key']}: \"{e['tok']}\" }},")
    out.append("}.freeze")
    return "\n".join(out) + "\n"


def w_python(es, v):
    out = []
    for e in es:
        sib = f'"{e["sib"][0]}": "{e["sib"][1]}", ' if e["sib"] else ""
        if e["sep"] == ":":
            out.append(f'{e["group"].upper()} = {{{sib}"{e["key"]}": "{e["tok"]}"}}')
        elif e["sep"] == "==":
            out.append(f"def verify_{e['group']}({e['key']}):")
            if e["sib"]:
                out.append(f'    {e["sib"][0]} = "{e["sib"][1]}"')
            out.append(f'    return {e["key"]} == "{e["tok"]}"')
        else:
            kw = f'{e["sib"][0]}="{e["sib"][1]}", ' if e["sib"] else ""
            out.append(f'{e["group"]} = {pascal(e["group"])}Client({kw}{e["key"]}="{e["tok"]}")')
        out.append("")
    return "\n".join(out)


def w_pyassign(es, v):
    out = []
    for e in es:
        out.append(f"# {e['group']}")
        if e["sib"]:
            out.append(f'{e["sib"][0]} = "{e["sib"][1]}"')
        out.append(f"{e['key']} = {chr(39) if v % 2 else chr(34)}{e['tok']}{chr(39) if v % 2 else chr(34)}")
    return "\n".join(out) + "\n"


def w_js(es, v):
    out = []
    for e in es:
        sib = f"{e['sib'][0]}: '{e['sib'][1]}', " if e["sib"] else ""
        if e["sep"] == ":":
            out.append(f"export const {camel(e['group'])} = {{ {sib}{e['key']}: '{e['tok']}' }};")
        elif e["sep"] == "===":
            out.append(f"function verify{pascal(e['group'])}({e['key']}) {{")
            out.append(f"  return {e['key']} === '{e['tok']}';")
            out.append("}")
        else:
            out.append(f"// {e['group']}")
            if e["sib"]:
                out.append(f"const {e['sib'][0]} = '{e['sib'][1]}';")
            out.append(f"const {e['key']} = \"{e['tok']}\";")
    return "\n".join(out) + "\n"


def w_go(es, v):
    out = ["package config", ""]
    for e in es:
        if e["sep"] == ":=":
            out.append(f"func {camel(e['group'])}() {{")
            if e["sib"]:
                out.append(f'\t{e["sib"][0]} := "{e["sib"][1]}"')
            out.append(f'\t{e["key"]} := "{e["tok"]}"')
            out.append(f"\tuse({e['key']})")
            out.append("}")
        elif e["sep"] == ":":
            sib = f'"{e["sib"][0]}": "{e["sib"][1]}", ' if e["sib"] else ""
            out.append(f'var {camel(e["group"])} = map[string]string{{{sib}"{e["key"]}": "{e["tok"]}"}}')
        else:
            out.append(f'var {e["key"]} = "{e["tok"]}" // {e["group"]}')
        out.append("")
    return "\n".join(out)


def w_lua(es, v):
    out = ["local config = {"]
    for e in es:
        out.append(f"  {e['group']} = {{")
        if e["sib"]:
            out.append(f'    {e["sib"][0]} = "{e["sib"][1]}",')
        out.append(f'    {e["key"]} = "{e["tok"]}",' if v % 2 == 0 else f'    ["{e["key"]}"] = "{e["tok"]}",')
        out.append("  },")
    out += ["}", "return config"]
    return "\n".join(out) + "\n"


def w_sql(es, v):
    out = []
    for e in es:
        if e["sep"] == "set_var":
            out.append(f"-- {e['group']}")
            out.append(f"SET @{e['key']} = '{e['tok']}';")
        else:
            sib = f", {e['sib'][0]} = '{e['sib'][1]}'" if e["sib"] else ""
            out.append(f"UPDATE {e['group']} SET {e['key']} = '{e['tok']}'{sib} WHERE id = ‹idx›;")
    return "\n".join(out) + "\n"


def w_query(es, v):
    out = []
    for e in es:
        sib = f"&{e['sib'][0]}={e['sib'][1]}" if e["sib"] else ""
        out.append(f"https://api.‹domain›/v1/{e['group']}?{e['key']}={e['tok']}{sib}")
    return "\n".join(out) + "\n"


def w_http(es, v):
    out = []
    for e in es:
        out += [f"POST /v1/{e['group']} HTTP/1.1", "Host: api.‹domain›"]
        if e["sib"]:
            out.append(f"X-{title(e['sib'][0])}: {e['sib'][1]}")
        out.append(f"{title(e['key'])}: {e['tok']}")
        out += ["Content-Length: 0", ""]
    return "\n".join(out) + "\n"


def w_logfmt(es, v):
    out = []
    for n, e in enumerate(es):
        sib = f" {e['sib'][0]}={e['sib'][1]}" if e["sib"] else ""
        out.append(f"2026-11-26T09:1{n % 10}:0{n % 6}Z level=info component={e['group']} msg=\"loaded\"{sib} {e['key']}={e['tok']}")
    return "\n".join(out) + "\n"


def w_scala(es, v):
    out = ["object Config {"]
    for e in es:
        sib = f'"{e["sib"][0]}" -> "{e["sib"][1]}", ' if e["sib"] else ""
        out.append(f'  val {camel(e["group"])} = Map({sib}"{e["key"]}" -> "{e["tok"]}")')
    out.append("}")
    return "\n".join(out) + "\n"


def w_kotlin(es, v):
    out = []
    for e in es:
        sib = f'"{e["sib"][0]}" to "{e["sib"][1]}", ' if e["sib"] else ""
        out.append(f'val {camel(e["group"])} = mapOf({sib}"{e["key"]}" to "{e["tok"]}")')
    return "\n".join(out) + "\n"


def w_perl(es, v):
    out = ["my %config = ("]
    for e in es:
        sib = f"{e['sib'][0]} => '{e['sib'][1]}', " if e["sib"] else ""
        out.append(f"    {e['group']} => {{ {sib}{e['key']} => '{e['tok']}' }},")
    out.append(");")
    return "\n".join(out) + "\n"


def w_elixir(es, v):
    out = ["import Config", ""]
    for e in es:
        if e["sep"] == ":":
            sib = f'{e["sib"][0]}: "{e["sib"][1]}", ' if e["sib"] else ""
            out.append(f'config :‹app›, :{e["group"]}, {sib}{e["key"]}: "{e["tok"]}"')
        else:
            sib = f'"{e["sib"][0]}" => "{e["sib"][1]}", ' if e["sib"] else ""
            out.append(f'@{e["group"]} %{{{sib}"{e["key"]}" => "{e["tok"]}"}}')
    return "\n".join(out) + "\n"


def w_powershell(es, v):
    out = []
    for e in es:
        if e["sep"] == "hashtable":
            sib = f"{e['sib'][0]} = '{e['sib'][1]}'; " if e["sib"] else ""
            out.append(f"${camel(e['group'])} = @{{ {sib}{e['key']} = '{e['tok']}' }}")
        else:
            out.append(f"# {e['group']}")
            if e["sib"]:
                out.append(f"${e['sib'][0]} = \"{e['sib'][1]}\"")
            out.append(f"${e['key']} = \"{e['tok']}\"")
    return "\n".join(out) + "\n"


def w_r(es, v):
    out = []
    for e in es:
        out.append(f"# {e['group']}")
        if e["sib"]:
            out.append(f'{e["sib"][0]} <- "{e["sib"][1]}"')
        out.append(f'{e["key"]} <- "{e["tok"]}"')
    return "\n".join(out) + "\n"


def w_edn(es, v):
    out = ["{"]
    for e in es:
        sib = f':{e["sib"][0]} "{e["sib"][1]}" ' if e["sib"] else ""
        out.append(f' :{e["group"].replace("_", "-")} {{{sib}:{e["key"]} "{e["tok"]}"}}')
    out.append("}")
    return "\n".join(out) + "\n"


def w_erlang(es, v):
    out = ["["]
    rows = []
    for e in es:
        sib = f'{{{e["sib"][0]}, "{e["sib"][1]}"}}, ' if e["sib"] else ""
        rows.append(f' {{{e["group"]}, [{sib}{{{e["key"]}, "{e["tok"]}"}}]}}')
    out.append(",\n".join(rows))
    out.append("].")
    return "\n".join(out) + "\n"


def w_cli(es, v):
    out = ["#!/bin/sh", "set -e"]
    for e in es:
        sib = f" --{e['sib'][0]} {e['sib'][1]}" if e["sib"] else ""
        out.append(f"‹app›ctl {e['group'].replace('_', '-')}{sib} --{e['key']} {e['tok']}" if e["sep"] == "space" else
                   f"‹app›ctl {e['group'].replace('_', '-')}{sib} --{e['key']}={e['tok']}")
    return "\n".join(out) + "\n"


def w_reg(es, v):
    out = ["Windows Registry Editor Version 5.00", ""]
    for e in es:
        out.append(f"[HKEY_LOCAL_MACHINE\\SOFTWARE\\‹ORG›\\{pascal(e['group'])}]")
        if e["sib"]:
            out.append(f'"{title(e["sib"][0])}"="{e["sib"][1]}"')
        out.append(f'"{title(e["key"])}"="{e["tok"]}"')
        out.append("")
    return "\n".join(out)


# (name, writer, separators, paths)
FORMATS = [
    ("dotenv", w_dotenv, ["=", ":"], ["{app}/.env", "{app}/.env.local", "services/{app}/.env.production", "{app}/config/.env"]),
    ("shell_export", w_shell, ["="], ["scripts/{app}-env.sh", "deploy/env.sh"]),
    ("dockerfile", w_dockerfile, ["=", "space", "arg="], ["{app}/Dockerfile", "docker/{app}.Dockerfile"]),
    ("makefile", w_makefile, [":=", "?=", "="], ["{app}/Makefile", "build/config.mk"]),
    ("systemd_environment", w_systemd, ["="], ["etc/systemd/system/{app}.service"]),
    ("ini", w_ini, ["=", ":"], ["etc/{app}/{app}.ini", "{app}/setup.cfg", "etc/{app}/{app}.conf"]),
    ("java_properties", w_properties, ["=", ":", "space"], ["{app}/src/main/resources/{app}.properties", "conf/{app}.properties"]),
    ("yaml", w_yaml, [":", "flow"], ["{app}/config.yaml", "deploy/{env}/values.yml"]),
    ("json", w_json, [":"], ["{app}/config.json", "{app}/settings.{env}.json"]),
    ("toml", w_toml, ["=", "inline"], ["{app}/config.toml", "{app}/settings.toml"]),
    ("xml", w_xml, ["xml_element", "xml_attr"], ["{app}/config.xml", "conf/{app}.xml"]),
    ("hcl", w_hcl, ["="], ["infra/{app}.tf", "{app}/config.hcl"]),
    ("block_conf", w_blockconf, ["space"], ["etc/{app}/{app}.conf", "etc/named.conf.d/{app}.conf"]),
    ("apache_conf", w_apache, ["space"], ["etc/apache2/conf.d/{app}.conf", "etc/httpd/conf.d/{app}.conf"]),
    ("csv", tab("csv"), [","], ["data/{app}-settings.csv", "export/{env}-config.csv"]),
    ("tsv", tab("tsv"), ["tab"], ["data/{app}-settings.tsv", "export/{env}-config.tsv"]),
    ("pipe_table", tab("pipe"), ["|"], ["data/{app}-settings.psv", "export/{env}-config.txt"]),
    ("php_array", w_php, ["=>"], ["{app}/config/services.php", "config/{env}.php"]),
    ("ruby_hash", w_ruby, ["=>", ":"], ["{app}/config/initializers/settings.rb", "lib/{app}/config.rb"]),
    ("python_dict", w_python, [":", "==", "kwarg="], ["{app}/settings_local.py", "{app}/clients.py"]),
    ("python_assign", w_pyassign, ["="], ["{app}/local_config.py", "scripts/{app}_conf.py"]),
    ("js_object", w_js, [":", "===", "="], ["{app}/src/config.js", "{app}/src/config.ts"]),
    ("go", w_go, [":=", ":", "="], ["{app}/internal/config/config.go", "pkg/{app}/settings.go"]),
    ("lua_table", w_lua, ["="], ["{app}/config.lua", "etc/{app}/settings.lua"]),
    ("sql", w_sql, ["set_var", "update_set"], ["db/seed_{app}.sql", "migrations/0042_{app}_settings.sql"]),
    ("query_string", w_query, ["="], ["logs/{app}-urls.txt", "docs/{app}-endpoints.txt"]),
    ("http_headers", w_http, [":"], ["captures/{app}-request.http", "logs/{app}-requests.txt"]),
    ("logfmt", w_logfmt, ["="], ["var/log/{app}/{app}.log", "logs/{app}-{env}.log"]),
    ("scala_map", w_scala, ["->"], ["{app}/src/main/scala/Config.scala"]),
    ("kotlin_map", w_kotlin, ["to"], ["{app}/src/main/kotlin/Config.kt"]),
    ("perl_hash", w_perl, ["=>"], ["{app}/lib/Config.pm", "scripts/{app}.pl"]),
    ("elixir", w_elixir, [":", "=>"], ["{app}/config/runtime.exs", "{app}/lib/settings.ex"]),
    ("powershell", w_powershell, ["=", "hashtable"], ["scripts/{app}.ps1", "deploy/{env}.ps1"]),
    ("r_assign", w_r, ["<-"], ["{app}/config.R", "analysis/{app}_settings.R"]),
    ("edn", w_edn, ["space"], ["{app}/resources/config.edn"]),
    ("erlang_terms", w_erlang, [","], ["{app}/config/sys.config", "rel/{app}.config"]),
    ("cli_args", w_cli, ["space", "="], ["scripts/{app}-bootstrap.sh", "bin/{app}-provision.sh"]),
    ("windows_reg", w_reg, ["="], ["deploy/{app}-settings.reg"]),
]
# How each format's separator is reported (the separator family for the README tables)
SEP_LABEL = {"arg=": "=", "flow": ":", "inline": "=", "xml_attr": "xml attribute =", "xml_element": "<key>…</key>",
             "kwarg=": "=", "set_var": "=", "update_set": "=", "hashtable": "=", "space": "whitespace", "tab": "tab"}


def trap_for(key, n):
    """The n-th trap that fits under key (checksums and ids are not put under password-like words)."""
    fits = [t for t in TRAPS if t[4] or key not in CRED_WORD_KEYS]
    return fits[n % len(fits)]


def entries_for(fi: int, file_no: int):
    """Entries of file file_no of format fi: per pair a positive, a trap with the same key, and one near-miss."""
    name, _, seps, _ = FORMATS[fi]
    es = []
    for slot in range(PAIRS_PER_FILE):
        j = file_no * PAIRS_PER_FILE + slot  # 0..15 within the format
        key = KEYS[(j + 5 * fi) % len(KEYS)]
        pos_name, pos_spec = POSITIVE[(j + 3 * fi) % len(POSITIVE)]
        typ = "TOKEN" if key in TOKEN_KEYS else "SECRET"
        sep = seps[j % len(seps)]
        es.append({"key": key, "sep": sep, "tok": f"«{pos_spec}@{typ}»", "group": POS_GROUPS[(j + 7 * fi) % len(POS_GROUPS)],
                   "sib": None, "role": "positive", "value_kind": pos_name})
        trap = trap_for(key, j * 3 + fi)
        es.append({"key": key, "sep": seps[(j + 1) % len(seps)], "tok": f"«{trap[1]}»", "group": trap[2], "sib": trap[3],
                   "role": "trap", "value_kind": trap[0]})
    nk, nspec = NEAR_MISS[(file_no + 4 * fi) % len(NEAR_MISS)]
    es.insert(3, {"key": nk, "sep": seps[file_no % len(seps)], "tok": f"«{nspec}»", "group": "meta", "sib": None,
                  "role": "near_miss", "value_kind": nk})
    # traps first in odd files, so a pair's order is not a cue
    if file_no % 2:
        for a in range(0, len(es) - 1, 2):
            if es[a]["role"] == "positive" and es[a + 1]["role"] == "trap":
                es[a], es[a + 1] = es[a + 1], es[a]
    return es


def part2():
    for fi, (name, writer, seps, paths) in enumerate(FORMATS):
        for file_no in range(FILES):
            es = entries_for(fi, file_no)
            template = writer(es, file_no)
            if template.count("«") != len(es):
                raise SystemExit(f"part 2 writer {name} emitted {template.count('«')} tokens for {len(es)} entries")
            sid = f"ic-p2-f{fi + 1:02d}-{name.replace('_', '-')}-e{file_no}"
            path, text, toks, attempts = B.build_example(sid, template, file_no, path=paths[file_no % len(paths)])
            rows = []
            for e, t in zip(es, toks):
                rows.append({"part": 2, "format": name, "key": e["key"], "separator": SEP_LABEL.get(e["sep"], e["sep"]),
                             "role": e["role"], "pair_value_kind": e["value_kind"], "group": e["group"], **vars(t)})
            yield {"session_id": sid, "part": 2, "path": path, "format": name, "group_id": f"ic-p2-f{fi + 1:02d}",
                   "variant": file_no, "attempts": attempts,
                   "pairs": dict(Counter(e["role"] for e in es))}, text, rows
