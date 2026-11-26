"""Independent re-check of reference_names.json against platform rules."""
import json, re, sys
from pathlib import Path
d = json.load(open(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "wordlists" / "reference_names.json"))
S = d["shapes"]; bad = []
def chk(sid, f):
    for n in S[sid]["names"]:
        if not f(n): bad.append((sid, n))
dns_label = lambda l: len(l) <= 63 and re.fullmatch(r"[a-z0-9]([-a-z0-9]*[a-z0-9])?", l)
chk("k8s_secret_name", lambda n: len(n) <= 253 and all(dns_label(l) for l in n.split(".")))
chk("k8s_secret_data_key", lambda n: len(n) <= 253 and re.fullmatch(r"[-._a-zA-Z0-9]+", n) and n not in (".", ".."))
chk("github_actions_secret", lambda n: re.fullmatch(r"[A-Za-z0-9_]+", n) and not n.upper().startswith("GITHUB_") and not n[0].isdigit())
chk("gitlab_ci_variable", lambda n: re.fullmatch(r"[A-Za-z0-9_]+", n))
chk("circleci_env_var", lambda n: re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", n))
chk("doppler_secret_name", lambda n: re.fullmatch(r"[A-Z0-9_]+", n) and not n[0].isdigit() and len(n) <= 200)
chk("gcp_secret_id", lambda n: re.fullmatch(r"[A-Za-z0-9_-]{1,255}", n))
chk("azure_keyvault_secret_name", lambda n: re.fullmatch(r"[A-Za-z0-9-]{1,127}", n))
def vault_ok(v): return 3 <= len(v) <= 24 and v[0].isalpha() and v[-1].isalnum() and "--" not in v and re.fullmatch(r"[A-Za-z0-9-]+", v)
for sid in ("azure_keyvault_secret_uri", "azure_keyvault_secret_uri_versioned"):
    chk(sid, lambda n: (m := re.fullmatch(r"https://([^.]+)\.vault\.[a-z.]+/secrets/([A-Za-z0-9-]{1,127})(/[0-9a-f]{32})?", n)) and vault_ok(m[1]))
sm = lambda n: re.fullmatch(r"[A-Za-z0-9/_+=.@-]{1,512}", n) and not re.search(r"-.{6}$", n)
chk("aws_secretsmanager_name", sm)
chk("aws_secretsmanager_arn", lambda n: (m := re.fullmatch(r"arn:aws(-us-gov|-cn)?:secretsmanager:[a-z0-9-]+:\d{12}:secret:(.+)-[A-Za-z0-9]{6}", n)) and sm(m[2]))
def ssm(n):
    body = n[1:] if n.startswith("/") else n
    segs = body.split("/")
    return len(segs) <= 15 and all(re.fullmatch(r"[A-Za-z0-9_.-]+", s) for s in segs) and not re.match(r"(?i)aws|ssm", body) and ("/" not in body or n.startswith("/"))
chk("aws_ssm_parameter_name", ssm)
chk("aws_ssm_parameter_arn", lambda n: (m := re.fullmatch(r"arn:aws(-us-gov|-cn)?:ssm:[a-z0-9-]+:\d{12}:parameter/(.+)", n)) and ssm(("/" if "/" in m[2] else "") + m[2]))
chk("gcp_secret_version_path", lambda n: (m := re.fullmatch(r"projects/([^/]+)/secrets/([A-Za-z0-9_-]{1,255})/versions/(latest|\d+)", n)) and (re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", m[1]) or re.fullmatch(r"\d{12}", m[1])))
chk("onepassword_ref", lambda n: re.fullmatch(r"op://[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/([A-Za-z0-9_.-]+/)?[A-Za-z0-9_.-]+", n))
chk("docker_secret_name", lambda n: len(n) <= 64 and re.fullmatch(r"[a-zA-Z0-9]([a-zA-Z0-9_.-]*[a-zA-Z0-9])?", n))
chk("terraform_identifier", lambda n: re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", n))
# global: no duplicates, sorted, no whitespace, no long mixed alnum runs (secret-looking), no known token prefixes
for sid, sh in S.items():
    ns = sh["names"]
    if ns != sorted(set(ns)): bad.append((sid, "NOT SORTED/UNIQUE"))
    for n in ns:
        if re.search(r"\s", n): bad.append((sid, n))
        for run in re.findall(r"[A-Za-z0-9]+", n):
            if len(run) >= 20 and re.search(r"\d", run) and re.search(r"[A-Za-z]", run) and not (sid.endswith("versioned") and re.fullmatch(r"[0-9a-f]{32}", run)):
                bad.append((sid, n))
        if re.search(r"AKIA[A-Z0-9]{12}|gh[pousr]_[A-Za-z0-9]{10}|sk_live_|xox[bp]-|AIza|glpat-", n): bad.append((sid, n))
for k, v in d["parts"].items():
    if isinstance(v, list) and v != sorted(set(v)): bad.append(("parts", k))
print("violations:", len(bad), bad[:10])
print("shapes:", len(S), "names:", sum(len(s["names"]) for s in S.values()),
      "distinct:", len({n for s in S.values() for n in s["names"]}))
