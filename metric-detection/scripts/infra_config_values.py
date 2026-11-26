"""Value kinds of the infra-config dataset (build_infra_config.py): synthetic values and their labels.

Every value comes from value_gen.Draw, a shake_256 stream over a seed, so the dataset rebuilds byte for byte. The
values follow public formats (prefixes, alphabets, lengths) but are random: never real credentials, and never the
well-known documentation examples (AKIAIOSFODNN7EXAMPLE and the like).

A value kind returns (text, gold, kind, type):
  gold   True for a credential (LABELING.md 정답인 것), with its type (LABELING.md 유형)
  kind   for a value that is not gold, why (LABELING.md 정답이 아닌 것 kinds, plus the kinds this dataset adds;
         see README_infra-config.md): reference, identifier, hash, setting, public_key, encrypted, code,
         non_credential, empty
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import json

import value_gen as V
from value_gen import ALNUM, B64, B64URL, DIGITS, HEX, LOWER, UPPER, Draw

PW_SYMBOLS = "!-_.^~"
WORDS = V.WORDS


def b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def b64url(raw: bytes, pad: bool = False) -> str:
    out = base64.urlsafe_b64encode(raw).decode()
    return out if pad else out.rstrip("=")


def alnum_first(d: Draw, n: int, alphabet: str = ALNUM) -> str:
    return d.choice(LOWER + UPPER) + d.chars(n - 1, alphabet)


def password(d: Draw) -> str:
    """A password safe in every file format here: letters, digits and -_.!^~, never first or last."""
    style = d.int(5)
    if style == 0:  # random, all classes
        n = d.between(12, 24)
        body = d.chars(n - 2, ALNUM + PW_SYMBOLS * 2)
        return d.choice(UPPER) + body + d.choice(DIGITS)
    if style == 1:  # two words, digits and a symbol
        a, b = d.choice(WORDS), d.choice(WORDS)
        return f"{a.capitalize()}{d.chars(d.between(1, 3), DIGITS)}{d.choice(PW_SYMBOLS)}{b.capitalize()}{d.chars(2, DIGITS)}"
    if style == 2:  # alphanumeric
        return alnum_first(d, d.between(10, 20))
    if style == 3:  # lower, digits and dashes
        return "-".join(d.chars(d.between(4, 6), LOWER + DIGITS) for _ in range(d.between(3, 4)))
    return d.choice(LOWER) + d.chars(d.between(14, 30), ALNUM + "_-") + d.choice(DIGITS)


def generic_secret(d: Draw) -> str:
    style = d.int(4)
    if style == 0:
        return d.chars(d.choice((32, 40, 48, 64)), HEX)
    if style == 1:
        return alnum_first(d, d.between(24, 48))
    if style == 2:
        return b64url(d.raw(d.choice((24, 32, 48))))
    return b64(d.raw(d.choice((24, 32, 48))))


def generic_token(d: Draw) -> str:
    style = d.int(3)
    if style == 0:
        return alnum_first(d, d.between(32, 56))
    if style == 1:
        return b64url(d.raw(d.choice((32, 40, 48))))
    return d.chars(40, HEX)


def jwt(d: Draw) -> str:
    return V.jwt(d)


def pem_cert(d: Draw) -> str:
    return V._pem("CERTIFICATE", b"\x30\x82\x03" + bytes([d.between(0x10, 0x90)]) + d.raw(d.between(560, 760)))


def pem_private(d: Draw, flavor: str | None) -> str:
    if flavor == "rsa":
        return V._pem("RSA PRIVATE KEY", _rsa_der(d))
    if flavor == "pkcs8":
        algo = V._der(0x30, bytes.fromhex("06092a864886f70d0101010500"))
        return V._pem("PRIVATE KEY", V._der(0x30, V._int(b"\x00") + algo + V._der(0x04, _rsa_der(d))))
    if flavor == "ec":
        return V.ec_key(d)
    if flavor == "ed25519":
        return V.ed25519_key(d)
    if flavor == "openssh":
        return V.openssh_key(d)
    if flavor == "opensshenc":  # cipher aes256-ctr, kdf bcrypt: a passphrase-protected key
        blob = (b"openssh-key-v1\x00" + V._ssh_str(b"aes256-ctr") + V._ssh_str(b"bcrypt")
                + V._ssh_str(V._ssh_str(d.raw(16)) + b"\x00\x00\x00\x18") + b"\x00\x00\x00\x01"
                + V._ssh_str(V._ssh_str(b"ssh-ed25519") + V._ssh_str(d.raw(32))) + V._ssh_str(d.raw(144)))
        body = b64(blob)
        return ("-----BEGIN OPENSSH PRIVATE KEY-----\n" + "\n".join(body[i:i + 70] for i in range(0, len(body), 70))
                + "\n-----END OPENSSH PRIVATE KEY-----")
    if flavor == "enc":  # PKCS#8 EncryptedPrivateKeyInfo
        return V._pem("ENCRYPTED PRIVATE KEY", b"\x30\x82\x05\x0c\x30\x3e\x06\x09\x2a\x86\x48\x86\xf7\x0d\x01\x05\x0d"
                      + d.raw(d.between(1200, 1250)))
    if flavor == "rsaenc":  # traditional PEM encryption headers
        body = b64(d.raw(1190))
        lines = "\n".join(body[i:i + 64] for i in range(0, len(body), 64))
        return ("-----BEGIN RSA PRIVATE KEY-----\nProc-Type: 4,ENCRYPTED\n"
                f"DEK-Info: AES-256-CBC,{d.chars(32, HEX).upper()}\n\n{lines}\n-----END RSA PRIVATE KEY-----")
    if flavor == "dsa":
        return V._pem("DSA PRIVATE KEY", V._der(0x30, b"".join(V._int(d.raw(n)) for n in (1, 128, 20, 128, 128, 20))))
    if flavor == "pgp":
        body = b64(d.raw(d.between(700, 900)))
        lines = "\n".join(body[i:i + 64] for i in range(0, len(body), 64))
        return (f"-----BEGIN PGP PRIVATE KEY BLOCK-----\n\n{lines}\n={b64(d.raw(3))}\n"
                "-----END PGP PRIVATE KEY BLOCK-----")
    return V.private_key_mix(d)


def _rsa_der(d: Draw) -> bytes:
    n = d.raw(256)
    parts = [V._int(b"\x00"), V._int(b"\xc0" + n[1:]), V._int(b"\x01\x00\x01"), V._int(d.raw(256))] + [
        V._int(d.raw(128)) for _ in range(5)]
    return V._der(0x30, b"".join(parts))


def p12_b64(d: Draw) -> str:
    return b64(b"\x30\x82\x0a" + bytes([d.int(256)]) + b"\x02\x01\x03\x30\x82" + d.raw(d.between(900, 1100)))


def ovpn_static(d: Draw) -> str:
    rows = [d.chars(32, HEX) for _ in range(16)]
    return "-----BEGIN OpenVPN Static key V1-----\n" + "\n".join(rows) + "\n-----END OpenVPN Static key V1-----"


def tls_crypt_v2(d: Draw) -> str:
    body = b64(d.raw(d.between(560, 640)))
    return ("-----BEGIN OpenVPN tls-crypt-v2 client key-----\n" + "\n".join(body[i:i + 64] for i in range(0, len(body), 64))
            + "\n-----END OpenVPN tls-crypt-v2 client key-----")


def vault_cipher(d: Draw, vault_id: str | None = None) -> str:
    header = f"$ANSIBLE_VAULT;1.2;AES256;{vault_id}" if vault_id else "$ANSIBLE_VAULT;1.1;AES256"
    body = binascii.hexlify(d.chars(d.between(250, 330), HEX).encode()).decode()
    return header + "\n" + "\n".join(body[i:i + 80] for i in range(0, len(body), 80))


def encrypted(d: Draw, flavor: str | None, ctx: dict) -> str:
    if flavor == "vault":
        return vault_cipher(d, ctx["env"] if d.int(2) else None)
    if flavor == "eyaml":
        return "ENC[PKCS7," + b64(b"\x30\x82\x01\x89\x06\x09\x2a\x86\x48\x86\xf7\x0d\x01\x07\x03" + d.raw(d.between(300, 380))) + "]"
    if flavor == "jenkins":
        return "{AQAAABAAAAA" + d.choice("QgABMw") + b64(d.raw(d.between(30, 60))).rstrip("=") + "=}"
    if flavor == "travis":
        return b64(d.raw(256))
    if flavor == "pulumi":
        return f"v1:{b64(d.raw(12))}:{b64(d.raw(d.between(24, 60)))}"
    if flavor == "drone":
        return b64url(d.raw(d.between(48, 90)))
    if flavor == "kms":
        return "CiQA" + b64(d.raw(d.between(60, 120)))
    if flavor in ("dpapi", "nuget"):
        return "AQAAANCMnd8BFdERjHoAwE/Cl+sBAAAA" + b64(d.raw(d.between(150, 220)))
    if flavor == "rabbit":
        return "encrypted:" + b64(d.raw(d.between(48, 80)))
    if flavor == "maven":
        return "{" + b64(d.raw(32)) + "}"
    if flavor == "systemd":  # systemd-creds encrypt --pretty: continued lines
        body = b64(b"k\xa8\x94\x09H" + d.raw(d.between(120, 200)))
        return " \\\n        ".join(body[i:i + 70] for i in range(0, len(body), 70))
    if flavor == "rails":
        return f"{b64(d.raw(d.between(200, 400)))}--{b64(d.raw(12))}--{b64(d.raw(16))}"
    return b64(d.raw(d.between(48, 120)))


def hashed(d: Draw, flavor: str | None) -> str:
    salt = d.chars(8, ALNUM + "./")
    if flavor == "bcrypt":
        return f"$2y${d.choice(('05', '10', '12'))}${d.chars(53, ALNUM + './')}"
    if flavor == "apr1":
        return f"$apr1${salt}${d.chars(22, ALNUM + './')}"
    if flavor == "sha":  # {SHA} + base64(SHA-1)
        return "{SHA}" + b64(d.raw(20))
    if flavor == "crypt":  # traditional DES crypt
        return d.chars(13, ALNUM + "./")
    if flavor == "sha512crypt":
        return f"$6${d.chars(16, ALNUM + './')}${d.chars(86, ALNUM + './')}"
    if flavor == "sha256crypt":
        return f"$5${d.chars(16, ALNUM + './')}${d.chars(43, ALNUM + './')}"
    if flavor == "sha256hex":
        return d.chars(64, HEX)
    if flavor == "md5hex":
        return d.chars(32, HEX)
    if flavor == "sha1hex":
        return d.chars(40, HEX)
    if flavor == "supervisor":  # {SHA} + hex(SHA-1)
        return "{SHA}" + d.chars(40, HEX)
    if flavor == "spring":
        return "{bcrypt}" + f"$2a$10${d.chars(53, ALNUM + './')}"
    if flavor == "integrity":
        return "sha512-" + b64(d.raw(64))
    if flavor == "sha512hex":
        return d.chars(128, HEX)
    if flavor == "md5b64":
        return b64(d.raw(16))
    if flavor == "ntlm":
        return d.chars(32, HEX)
    return f"$2b$12${d.chars(53, ALNUM + './')}"


def identifier(d: Draw, flavor: str | None, ctx: dict) -> str:
    if flavor == "uuid":
        return V._uuid(d)
    if flavor == "ocid":
        kind = d.choice(("user", "tenancy"))
        return f"ocid1.{kind}.oc1..aaaaaaaa{d.chars(52, LOWER + DIGITS)}"
    if flavor == "ocid_user":
        return f"ocid1.user.oc1..aaaaaaaa{d.chars(52, LOWER + DIGITS)}"
    if flavor == "ocid_tenancy":
        return f"ocid1.tenancy.oc1..aaaaaaaa{d.chars(52, LOWER + DIGITS)}"
    if flavor == "arn_role":
        return f"arn:aws:iam::{ctx['account']}:role/{ctx['app']}-{d.choice(('deploy', 'ci', 'reader', 'ecr-pull'))}"
    if flavor == "arn_secret":
        return (f"arn:aws:secretsmanager:{ctx['region']}:{ctx['account']}:secret:{ctx['env']}/{ctx['app']}-"
                f"{d.choice(('kafka', 'mq', 'db'))}-{d.chars(6, ALNUM)}")
    if flavor == "arn_kms":
        return f"arn:aws:kms:{ctx['region']}:{ctx['account']}:key/{V._uuid(d)}"
    if flavor == "account":
        return ctx["account"]
    if flavor == "project":
        return ctx["project"]
    if flavor == "gclient":
        return f"{d.chars(12, DIGITS)}-{d.chars(32, LOWER + DIGITS)}.apps.googleusercontent.com"
    if flavor == "numeric":
        return d.choice("123456789") + d.chars(d.between(17, 20), DIGITS)
    if flavor == "keyid":
        return d.chars(40, HEX)
    if flavor == "gpgkey":
        return d.chars(d.choice((8, 16)), DIGITS + "ABCDEF")
    if flavor == "fingerprint":
        return ":".join(d.chars(2, HEX) for _ in range(16))
    if flavor == "email":
        return ctx["email"]
    if flavor == "sa_email":
        return f"{ctx['app']}-sa@{ctx['project']}.iam.gserviceaccount.com"
    if flavor == "tenant":
        return V._uuid(d)
    if flavor == "appid":
        return f"1:{d.chars(12, DIGITS)}:{d.choice(('android', 'ios', 'web'))}:{d.chars(16, HEX)}"
    if flavor == "cloudid":
        return f"{ctx['app']}-{ctx['env']}:" + b64(f"{ctx['region']}.aws.found.io$" .encode() + d.chars(32, HEX).encode())
    if flavor == "tokenid":
        return d.chars(6, LOWER + DIGITS)
    if flavor == "kid":
        return d.chars(d.choice((16, 24, 32)), B64URL)
    if flavor == "azsub":
        return V._uuid(d)
    if flavor == "commit":
        return d.chars(40, HEX)
    if flavor == "digest":
        return "sha256:" + d.chars(64, HEX)
    if flavor == "etag":
        return d.chars(32, HEX)
    if flavor == "dn":
        return f"cn={ctx['user']},ou=services,dc={ctx['org']},dc=internal"
    if flavor == "principal":
        return f"{ctx['user']}/{ctx['host']}@{ctx['org'].upper()}.INTERNAL"
    if flavor == "esid":
        return alnum_first(d, 20, ALNUM + "-_")
    return f"{ctx['app']}-{d.chars(6, LOWER + DIGITS)}"


PATHS = {
    "key": ("/etc/ssl/private/{app}.key", "/etc/{app}/tls/server.key", "/opt/{app}/certs/client-key.pem",
            "secrets/{app}-key.pem", "/home/{user}/.ssh/id_ed25519", "/var/lib/{app}/tls.key", "./certs/{env}.key"),
    "cert": ("/etc/ssl/certs/{app}.crt", "/etc/{app}/tls/server.crt", "/opt/{app}/certs/client.pem",
             "certs/{env}-chain.pem", "/usr/local/share/ca-certificates/{org}-ca.crt"),
    "p12": ("/etc/{app}/keystore.p12", "/opt/{app}/certs/client.pfx", "certs/{env}.p12"),
    "jks": ("/etc/{app}/keystore.jks", "/opt/{app}/conf/truststore.jks", "config/{env}-keystore.jks"),
    "file": ("/run/secrets/{app}_{env}", "/etc/{app}/secret.txt", "/var/run/secrets/{app}/value",
             "secrets/{env}.txt", "/opt/{app}/conf/secret"),
    "token": ("/var/run/secrets/kubernetes.io/serviceaccount/token", "/etc/{app}/token", "/run/secrets/{app}-token",
              "/home/{user}/.config/{app}/token", "secrets/{env}-token"),
    "env": (".env.{env}", "/etc/{app}/{env}.env", "config/{app}.env", "./secrets/{env}.env"),
    "json": ("/etc/{app}/sa-key.json", "/home/{user}/keys/{project}.json", "secrets/{env}-credentials.json",
             "/opt/{app}/gcp/key.json"),
    "htpasswd": ("/etc/nginx/.htpasswd", "/etc/apache2/.htpasswd-{app}", "/srv/{app}/conf/htpasswd"),
    "keytab": ("/etc/security/keytabs/{app}.keytab", "/etc/{app}/{user}.keytab"),
    "dir": ("/etc/{app}/secrets", "/var/lib/{app}/keys", "/home/{user}/.gnupg"),
    "cmd": ("/usr/local/bin/{app}-secret", "/opt/{app}/bin/fetch-secret", "/usr/bin/{app}-creds"),
    "socket": ("/run/user/1000/ssh-agent.sock", "/tmp/ssh-{app}/agent.sock"),
    "ssh": ("/home/{user}/.ssh/id_rsa", "/home/{user}/.ssh/id_ed25519", "~/.ssh/{app}_deploy", "keys/{env}_rsa"),
    "pass": ("/etc/{app}/key.pass", "/run/secrets/{app}-passphrase", "/etc/openvpn/{app}.pass"),
}


def path(d: Draw, flavor: str | None, ctx: dict) -> str:
    return d.choice(PATHS.get(flavor or "file", PATHS["file"])).format(**ctx)


REF_NAMES = ("DB_PASSWORD", "API_TOKEN", "REGISTRY_PASSWORD", "DEPLOY_KEY", "SMTP_PASSWORD", "STRIPE_SECRET_KEY",
             "JWT_SECRET", "AWS_SECRET_ACCESS_KEY", "REDIS_PASSWORD", "SENTRY_AUTH_TOKEN", "NPM_TOKEN", "GH_PAT",
             "SLACK_WEBHOOK_URL", "DOCKERHUB_TOKEN", "CLIENT_SECRET", "SIGNING_KEY")


def ref_name(d: Draw) -> str:
    return d.choice(REF_NAMES)


def secret_name(d: Draw, ctx: dict) -> str:
    return f"{ctx['app']}-{d.choice(('db-credentials', 'registry-auth', 'api-keys', 'tls', 'smtp', 'secrets', 'oauth'))}"


def ref(d: Draw, arg: str | None, ctx: dict) -> str:
    pattern = arg or "${%s}"
    return (pattern.replace("%s", ref_name(d)).replace("%n", secret_name(d, ctx))
            .replace("%l", ref_name(d).lower()).replace("%p", f"secret/data/{ctx['env']}/{ctx['app']}"))


def b64_userpass(d: Draw, ctx: dict) -> str:
    return b64(f"{ctx['user']}:{password(d)}".encode())


def service_account_json(d: Draw, ctx: dict) -> str:
    return json.dumps({"type": "service_account", "project_id": ctx["project"], "private_key_id": d.chars(40, HEX),
                       "private_key": pem_private(d, "pkcs8") + "\n",
                       "client_email": f"{ctx['app']}@{ctx['project']}.iam.gserviceaccount.com",
                       "client_id": d.choice("123456789") + d.chars(20, DIGITS)}, indent=2)


def docker_config_b64(d: Draw, ctx: dict, old: bool = False) -> str:
    entry = {ctx["reg"]: {"auth": b64_userpass(d, ctx), "email": ctx["email"]}}
    cfg = entry if old else {"auths": entry}
    return b64(json.dumps(cfg, separators=(",", ":")).encode())


def tfc_token(d: Draw) -> str:
    return f"{d.chars(14, ALNUM)}.atlasv1.{d.chars(67, ALNUM)}"


def vault_token(d: Draw) -> str:
    kind = d.int(4)
    if kind == 0:
        return "s." + d.chars(24, ALNUM)
    return d.choice(("hvs.", "hvs.", "hvb.")) + d.chars(d.between(24, 90), ALNUM + "_-")


def slack_app_token(d: Draw) -> str:
    return f"xapp-1-A{d.chars(10, UPPER + DIGITS)}-{d.chars(13, DIGITS)}-{d.chars(64, HEX)}"


def teams_webhook(d: Draw, ctx: dict) -> str:
    return (f"https://{ctx['org']}.webhook.office.com/webhookb2/{V._uuid(d)}@{V._uuid(d)}/IncomingWebhook/"
            f"{d.chars(32, HEX)}/{V._uuid(d)}")


def mattermost_webhook(d: Draw, ctx: dict) -> str:
    return f"https://chat.{ctx['domain']}/hooks/{d.chars(26, LOWER + DIGITS)}"


def telegram_token(d: Draw) -> str:
    return f"{d.between(1, 9)}{d.chars(9, DIGITS)}:AA{d.chars(33, B64URL)}"


def google_refresh(d: Draw) -> str:
    return "1//0" + d.chars(1, "acdeg") + d.chars(d.between(90, 100), B64URL)


def azure_secret(d: Draw) -> str:
    return d.chars(3, ALNUM) + d.choice("78") + "Q~" + d.chars(34, ALNUM + "_.-~")


SIMPLE_GOLD = {
    # kind: (type, generator)
    "pw": ("PASSWORD", password),
    "secret": ("SECRET", generic_secret),
    "token": ("TOKEN", generic_token),
    "apikey": ("SECRET", lambda d: alnum_first(d, d.choice((32, 36, 40)))),
    "jwt": ("TOKEN", jwt),
    "akid": ("ACCESS_KEY", lambda d: d.choice(("AKIA", "AKIA", "ASIA")) + d.chars(16, UPPER + "234567")),
    "awssk": ("SECRET", lambda d: d.chars(40, B64)),
    "awsst": ("TOKEN", lambda d: "IQoJb3JpZ2luX2Vj" + d.chars(d.between(280, 380), B64)),
    "ghp": ("TOKEN", lambda d: V.github(d.choice(("ghp", "ghp", "gho")))(d)),
    "glpat": ("TOKEN", lambda d: "glpat-" + d.chars(20, B64URL)),
    "npm": ("TOKEN", lambda d: "npm_" + d.chars(36, ALNUM)),
    "pypi": ("TOKEN", lambda d: "pypi-AgEIcHlwaS5vcmc" + d.chars(d.between(70, 140), B64URL)),
    "hvs": ("TOKEN", vault_token),
    "tfc": ("TOKEN", tfc_token),
    "slackhook": ("SECRET", V.slack_webhook),
    "xapp": ("TOKEN", slack_app_token),
    "xoxb": ("TOKEN", lambda d: f"xoxb-{d.chars(12, DIGITS)}-{d.chars(13, DIGITS)}-{d.chars(24, ALNUM)}"),
    "discord": ("SECRET", V.discord_webhook),
    "tgbot": ("TOKEN", telegram_token),
    "hex16": ("SECRET", lambda d: d.chars(16, HEX)),
    "hex32": ("SECRET", lambda d: d.chars(32, HEX)),
    "hex40": ("SECRET", lambda d: d.chars(40, HEX)),
    "hex64": ("SECRET", lambda d: d.chars(64, HEX)),
    "b64key": ("SECRET", lambda d: b64(d.raw(d.choice((32, 32, 48, 64))))),
    "b64key32": ("SECRET", lambda d: b64(d.raw(32))),
    "gocspx": ("SECRET", lambda d: "GOCSPX-" + d.chars(28, B64URL)),
    "grefresh": ("TOKEN", google_refresh),
    "ya29": ("TOKEN", lambda d: "ya29." + d.chars(d.between(150, 200), B64URL)),
    "azsecret": ("SECRET", azure_secret),
    "aiza": ("SECRET", lambda d: "AIza" + d.chars(35, B64URL)),
    "sendgrid": ("SECRET", lambda d: f"SG.{d.chars(22, B64URL)}.{d.chars(43, B64URL)}"),
    "nrlic": ("SECRET", lambda d: d.chars(36, HEX) + "NRAL"),
    "stripe": ("SECRET", lambda d: "sk_live_" + d.chars(d.between(24, 60), ALNUM)),
    "obscured": ("PASSWORD", lambda d: b64url(d.raw(d.between(20, 36)))),
    "hmac": ("SECRET", lambda d: b64url(d.raw(d.choice((32, 48, 64))))),
    "p12": ("PRIVATE_KEY", p12_b64),
    "wgpriv": ("PRIVATE_KEY", lambda d: b64(d.raw(32))),
    "ovpnstatic": ("SECRET", ovpn_static),
    "tlscv2": ("SECRET", tls_crypt_v2),
    "license": ("SECRET", lambda d: "-".join(d.chars(5, UPPER + DIGITS) for _ in range(5))),
    "otlp": ("TOKEN", lambda d: "glc_" + b64(d.raw(d.between(60, 90))).rstrip("=")),
    "wpapsk": ("PASSWORD", lambda d: d.chars(64, HEX) if d.int(3) == 0 else password(d)),
    "wep": ("SECRET", lambda d: d.chars(d.choice((10, 26)), HEX)),
    "mkacak": ("SECRET", lambda d: d.chars(32, HEX)),
    "railskey": ("SECRET", lambda d: d.chars(32, HEX)),
    "esapikey": ("SECRET", lambda d: b64url(d.raw(16)) + d.chars(2, ALNUM)),
    "msrt": ("TOKEN", lambda d: "0.A" + d.chars(d.between(280, 380), B64URL)),
    "azkey": ("SECRET", lambda d: b64(d.raw(64))),
    "vtnew": ("TOKEN", lambda d: d.choice(("hvs.", "hvb.", "hvr.")) + d.chars(d.between(24, 90), ALNUM + "_-")),
    "vtold": ("TOKEN", lambda d: d.choice(("s.", "b.", "r.")) + d.chars(24, ALNUM)),
    "rubygems": ("SECRET", lambda d: "rubygems_" + d.chars(48, HEX)),
    "gshmacid": ("ACCESS_KEY", lambda d: "GOOG1E" + d.chars(58, UPPER + DIGITS)),
    "gshmacsecret": ("SECRET", lambda d: b64(d.raw(30))),
    "posthog": ("SECRET", lambda d: "phc_" + d.chars(43, ALNUM)),
    "djangokey": ("SECRET", lambda d: d.choice(LOWER) + d.chars(49, LOWER + DIGITS + "!@#%^&(-_=+)")),
    "wpsalt": ("SECRET", lambda d: d.choice(UPPER) + d.chars(62, ALNUM + "!#%&()+,-./:;<=>?@[]^_|~") + d.choice(DIGITS)),
    "estoken": ("TOKEN", lambda d: "AAEAA" + d.chars(d.between(70, 90), B64URL)),
    "derkey": ("PRIVATE_KEY", lambda d: b64(_rsa_der(d))),
    "nrak": ("SECRET", lambda d: "NRAK-" + d.chars(27, UPPER + DIGITS)),
    "dtoken": ("TOKEN", lambda d: f"dt0c01.{d.chars(24, UPPER + DIGITS)}.{d.chars(64, UPPER + DIGITS)}"),
    "sespw": ("PASSWORD", lambda d: "B" + d.chars(43, B64)),
    "bootsecret": ("TOKEN", lambda d: d.chars(16, LOWER + DIGITS)),
    "dckr": ("TOKEN", lambda d: "dckr_pat_" + d.chars(27, B64URL)),
    "herokukey": ("SECRET", V._uuid),
    "sas": ("TOKEN", lambda d: f"sv=2022-11-02&ss=b&srt=sco&sp=rwdlac&se=2027-0{d.between(1, 9)}-01T00:00:00Z&spr=https"
                               f"&sig={d.chars(43, ALNUM + '%')}%3D"),
}
# kinds that are never gold: kind -> label kind
NOT_GOLD = {"ref": "reference", "path": "reference", "secretname": "reference", "envname": "reference",
            "user": "identifier", "id": "identifier", "hash": "hash", "set": "setting", "url": "setting",
            "pubcert": "public_key", "pubkey": "public_key", "enc": "encrypted", "cmd": "code",
            "pin": "non_credential", "otp": "non_credential", "empty": "empty", "blob": "setting",
            "desc": "descriptor", "tmpl": "template", "redact": "redaction", "xref": "reference"}


def value(d: Draw, kind: str, flavor: str | None, arg: str | None, ctx: dict) -> tuple[str, bool, str, str | None]:
    """(text, gold, kind, type) of one value; arg was already picked for the variant."""
    if kind in SIMPLE_GOLD:
        typ, gen = SIMPLE_GOLD[kind]
        return gen(d), True, "gold", typ
    if kind == "pem":
        return pem_private(d, flavor), True, "gold", "PRIVATE_KEY"
    if kind == "b64up":
        return b64_userpass(d, ctx), True, "gold", "TOKEN"
    if kind == "dockercfg":
        return docker_config_b64(d, ctx, old=flavor == "old"), True, "gold", "SECRET"
    if kind == "sajson":  # a whole service account key file, used base64-encoded
        return service_account_json(d, ctx), True, "gold", "SECRET"
    if kind == "teams":
        return teams_webhook(d, ctx), True, "gold", "SECRET"
    if kind == "mmhook":
        return mattermost_webhook(d, ctx), True, "gold", "SECRET"
    if kind == "lit":  # a fixed literal labeled as a credential (arg holds it)
        return arg or "", True, "gold", (flavor or "SECRET").upper()
    label = NOT_GOLD.get(kind)
    if label is None:
        raise KeyError(f"unknown value kind {kind!r}")
    if kind == "ref":
        text = ref(d, arg, ctx)
    elif kind == "path":
        text = arg or path(d, flavor, ctx)
    elif kind == "secretname":
        text = arg or secret_name(d, ctx)
    elif kind == "envname":
        text = arg or ref_name(d)
    elif kind == "user":
        text = arg or ctx["user"]
    elif kind == "id":
        text = arg or identifier(d, flavor, ctx)
    elif kind == "hash":
        text = arg or hashed(d, flavor)
    elif kind in ("set", "url", "cmd", "desc", "tmpl", "redact"):
        text = arg or ""
    elif kind == "xref":  # a part 2 reference trap (infra_config_reference.py): arg is the value, base64url
        text = base64.urlsafe_b64decode(arg + "=" * (-len(arg) % 4)).decode()
    elif kind == "pubcert":
        text = pem_cert(d)
    elif kind == "pubkey":
        text = (b64(d.raw(32)) if flavor == "raw" else
                "ssh-ed25519 " + b64(V._ssh_str(b"ssh-ed25519") + V._ssh_str(d.raw(32))) + f" {ctx['user']}@{ctx['host']}"
                if flavor == "ssh" else V._pem("PUBLIC KEY", bytes.fromhex("302a300506032b6570032100") + d.raw(32)))
    elif kind == "enc":
        text = encrypted(d, flavor, ctx)
    elif kind == "pin":
        text = d.chars(d.choice((4, 6, 8)), DIGITS)
    elif kind == "blob":
        text = b64(d.raw(d.between(60, 200)))
    elif kind == "otp":
        text = d.chars(6, DIGITS)
    else:
        text = ""
    return text, False, label, None


# ---- per-example context ------------------------------------------------------------------------------------

APPS = ("billing", "orders", "ledger", "search", "notify", "checkout", "media", "gateway", "inventory", "reports",
        "auth", "catalog", "payments", "profile", "ingest", "scheduler")
USERS = ("deploy", "ci-bot", "svc_app", "jenkins", "ops", "app_rw", "reporter", "backup", "mlops", "runner",
         "jkim", "sdev", "release", "monitor", "etl_user", "webadmin")
ORGS = ("acmecorp", "northwind", "globex", "initech", "umbrella", "hooli", "vandelay", "wonka", "stark", "tyrell")
ENVS = ("prod", "staging", "dev", "qa", "sandbox", "perf")
REGIONS = ("us-east-1", "eu-west-1", "ap-northeast-2", "us-west-2", "eu-central-1", "ap-southeast-1")
HOSTS = ("db01", "build-02", "edge-1", "worker-3", "api-gw", "cache-a", "ldap01", "mq-1", "bastion", "kube-node-4")
VARS = ("STRIPE_SECRET_KEY", "SENDGRID_API_KEY", "JWT_SIGNING_SECRET", "SESSION_SECRET", "INTERNAL_API_TOKEN",
        "ENCRYPTION_KEY", "ALGOLIA_ADMIN_KEY", "MAILGUN_API_KEY", "WEBHOOK_SECRET", "S3_SECRET_KEY",
        "PAYMENT_GATEWAY_TOKEN", "OPENSEARCH_PASSWORD", "AUTH0_CLIENT_SECRET", "TWILIO_AUTH_TOKEN")


def context(d: Draw) -> dict:
    org = d.choice(ORGS)
    app = d.choice(APPS)
    ctx = {"app": app, "app2": d.choice([a for a in APPS if a != app]), "user": d.choice(USERS), "org": org,
           "env": d.choice(ENVS), "region": d.choice(REGIONS), "host": d.choice(HOSTS),
           "domain": f"{org}.{d.choice(('io', 'net', 'dev', 'co'))}", "port": str(d.choice((5432, 3306, 6379, 8443, 9200, 5672, 27017, 8080))),
           "VAR": d.choice(VARS), "account": d.choice("123456789") + d.chars(11, DIGITS),
           "idx": str(d.between(1, 9)), "ip": f"10.{d.between(0, 40)}.{d.between(0, 255)}.{d.between(2, 250)}"}
    ctx["VAR2"] = d.choice([v for v in VARS if v != ctx["VAR"]])
    ctx["db"] = f"{app}_{ctx['env']}"
    ctx["reg"] = d.choice((f"registry.{ctx['domain']}", "ghcr.io", f"{ctx['account']}.dkr.ecr.{ctx['region']}.amazonaws.com",
                           "docker.io", f"harbor.{ctx['domain']}", "quay.io"))
    ctx["project"] = f"{org}-{app}-{d.chars(6, DIGITS)}"
    ctx["email"] = f"{ctx['user'].replace('_', '.')}@{ctx['domain']}"
    ctx["fqdn"] = f"{ctx['host']}.{ctx['domain']}"
    ctx["APP"] = app.upper()
    ctx["var"] = ctx["VAR"].lower()
    ctx["ORG"] = org.upper()
    ctx["ENV"] = ctx["env"].upper()
    return ctx


def sha256_hex(data: str) -> str:
    return hashlib.sha256(data.encode()).hexdigest()
