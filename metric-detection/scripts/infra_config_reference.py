"""Part 2 reference traps of the infra-config dataset: the same generic key as a positive, whose value is a reference
to a secret held elsewhere, in a syntax the file's reader resolves at that place. Not gold (LABELING.md kind
`reference`).

Where the syntaxes come from: metric-detection/infra-config/reference_syntax.json (per spec section and per generator
host style: forms, regex, allowed_in, quoting, pitfalls, host_note; built by reference_syntax/build_reference_syntax.py).
Only kind=reference syntaxes are used: no ciphertext (ansible-vault, Pulumi secure, eyaml, ...), no Spring
${random.*}, no key_bound syntax (it is a reference only under fixed keys, never under a generic key).
Where the names come from: scripts/wordlists/reference_names.json (34 name shapes, hint-free names per shape; built by
reference_names/build_reference_names.py). SLOT_SHAPES below maps every name slot of every form to the shapes it
draws from; NAME_RX is the platform rule the name must also meet.

POLICY maps a spec section to the forms its reader resolves and the place they go:
  pair          the existing pair location (the host style's own groups) resolves references
  env_only      Dockerfile: ENV only (the builder substitutes ENV values, ARG defaults are not documented)
  k8s_pod       Kubernetes Secret/ConfigMap files: data/stringData values are literal, so a Pod document is added
                whose container env defines the secret (valueFrom.secretKeyRef) and then refers to it with $(VAR)
  gha_job       GitHub Actions: top-level keys are not evaluated, so a job with an env: map is added under jobs:
  cfn_resource  CloudFormation: Mappings take no dynamic reference, so a Lambda function's
                Properties.Environment.Variables carries it (under Resources)
  gitlab_job    GitLab CI: hidden keys are not expanded, so a real job with variables: is added
  hcl_locals    Terraform / Packer locals, with the variable / data blocks the expressions need
  systemd_cred  systemd: Environment= expands only specifiers, so %d/<id> with a LoadCredential=<id>:<path> line
  kafka_provider  Kafka server.properties: ${alias:...} with the config.providers declaration it needs
SKIP lists the carrying sections that get none, and why.

validate() is what infra_config_grammar.check runs on every reference row after reading the file back: the value
matches the regex of a syntax the policy allows (with the quote it sits in), the place is the policy's place, no
foreign syntax the host's pitfalls name is in it, none of the syntax's not_forms, and label_rules calls it reference.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import re

import yaml

HERE = Path(__file__).resolve().parent
SYNTAX_JSON = HERE.parent / "infra-config" / "reference_syntax.json"
NAMES_JSON = HERE / "wordlists" / "reference_names.json"


class ReferenceError(ValueError):
    pass


@lru_cache(maxsize=None)
def syntax_db() -> dict:
    """syntax id -> its reference_syntax.json entry (sections and host extra syntaxes)."""
    d = json.loads(SYNTAX_JSON.read_text(encoding="utf-8"))
    out = {}
    for sec in d["sections"].values():
        for x in sec["syntaxes"]:
            out.setdefault(x["id"], x)
    for k, x in d["host_extra_syntaxes"].items():
        out.setdefault(k, x)
    return out


@lru_cache(maxsize=None)
def names_db() -> dict:
    return json.loads(NAMES_JSON.read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def _shape_names(shape: str, rx: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """(hinted names, hint-free names) of a shape that meet rx, both sorted."""
    sh, pat = names_db()["shapes"][shape], re.compile(rx)
    free = {n for n in sh["hint_free_names"] if pat.fullmatch(n)}
    return tuple(n for n in sh["names"] if pat.fullmatch(n) and n not in free), tuple(sorted(free))


# ---- name slots ------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Slot:
    shapes: tuple[str, ...]
    rx: str  # NAME_RX: what the reader accepts as a name here


ENV = Slot(("env_upper_snake", "doppler_secret_name", "circleci_env_var"), r"[A-Z_][A-Z0-9_]{2,}")
ENVX = Slot(("env_upper_snake", "env_mixed_case", "env_dunder_nested"), r"[A-Za-z_][A-Za-z0-9_]{2,}")
ENVL = Slot(("env_upper_snake", "env_mixed_case"), r"[A-Za-z][A-Za-z0-9_]{2,}")  # Yarn: a letter first
GHS = Slot(("github_actions_secret",), r"(?!GITHUB_)[A-Za-z_][A-Za-z0-9_]{2,}")
GLV = Slot(("gitlab_ci_variable",), r"[A-Za-z_][A-Za-z0-9_]{2,}")
AZV = Slot(("camel_case", "env_upper_snake"), r"[A-Za-z_][A-Za-z0-9_]{2,}")
TFID = Slot(("terraform_identifier",), r"[a-z_][a-z0-9_]{2,}")
LOWER = Slot(("lower_snake",), r"[a-z_][a-z0-9_]{2,}")
JKEY = Slot(("lower_snake", "camel_case"), r"[A-Za-z_][A-Za-z0-9_]{2,}")
DOTTED = Slot(("dotted",), r"[A-Za-z_][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)+")
OP = Slot(("onepassword_ref",), r"op://[\w.-]+/[\w.-]+/(?:[\w.-]+/)?[\w.-]+")
SSM = Slot(("aws_ssm_parameter_name",), r"/[a-zA-Z0-9_.\-/]+[a-zA-Z0-9_]")
SSMREF = Slot(("aws_ssm_secretsmanager_ref",), r"/aws/reference/secretsmanager/[a-zA-Z0-9_.\-/]+")
SM = Slot(("aws_secretsmanager_name",), r"[A-Za-z0-9/_+=.@-]+")
SMARN = Slot(("aws_secretsmanager_arn",), r"arn:aws[a-z-]*:secretsmanager:[a-z0-9-]+:\d{12}:secret:[A-Za-z0-9/_+=.@-]+")
VAULT = Slot(("vault_kv_path",), r"[A-Za-z0-9_./-]+/[A-Za-z0-9_.-]+")
K8SN = Slot(("k8s_secret_name",), r"[a-z0-9]([-a-z0-9.]*[a-z0-9])?")
K8SK = Slot(("k8s_secret_data_key",), r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
DSN = Slot(("docker_secret_name",), r"[A-Za-z0-9][A-Za-z0-9_.-]*")
DSP = Slot(("docker_secret_path",), r"/run/secrets/[A-Za-z0-9._-]+")
SFP = Slot(("secret_file_path",), r"/[A-Za-z0-9_./-]+")
HIERA = Slot(("lower_snake",), r"[a-z][a-z0-9_]{2,}")  # rendered profile::<app>::<name>
SLOTS = {"n": ENV, "x": ENVX, "y": ENVL, "g": GHS, "l": GLV, "a": AZV, "t": TFID, "w": LOWER, "j": JKEY, "p": DOTTED,
         "o": OP, "s": SSM, "r": SSMREF, "m": SM, "M": SMARN, "v": VAULT, "c": K8SN, "k": K8SK, "i": DSN, "f": DSP,
         "F": SFP, "h": HIERA}
DEFAULTS = ("dev", "local", "none", "unset", "fallback")


@dataclass(frozen=True)
class Form:
    syntax: str
    text: str  # <n>, <x>, ... name slots (SLOTS); <d> a default; <D> a default or nothing; <V> a version number
    family: str  # what is referred to: env, secret_store, ci_variable, property, template_var, file
    source: str  # the word of a "source" sibling


def _f(syntax, family, source, *texts):
    return [Form(syntax, t, family, source) for t in texts]


# expression syntaxes: a reference only outside a string ("var.x" or 'ENV["X"]' is a literal string)
UNQUOTED = {"tf_expression_reference", "packer_expression_reference", "packer_secret_functions", "ruby_env",
            "ruby_env_knife", "python_env_lookup", "php_getenv"}
# syntaxes expanded only inside a double-quoted string (HCL "${var.x}", haproxy "${X}", a Groovy GString "${env.X}")
DOUBLE_QUOTED = {"tf_string_interpolation", "haproxy_env_var"}


def quote_rule(syntax: str, value: str) -> tuple[str, ...] | None:
    """The quotes a value of this syntax may sit in, when the syntax decides it (else the policy does)."""
    if syntax in UNQUOTED or (syntax == "groovy_env_interpolation" and not value.startswith("${")):
        return ("",)
    if syntax in DOUBLE_QUOTED or syntax == "groovy_env_interpolation":
        return ('"',)
    return None


@dataclass(frozen=True)
class Policy:
    section: int
    styles: tuple[str, ...]
    place: str
    forms: tuple[Form, ...]
    quotes: tuple[str, ...]  # Item quote choices ("yaml": chosen so YAML reads the value back)
    allowed: tuple[str, ...]  # quotes a value may sit in (validation)
    foreign: tuple[str, ...]
    sibling: bool = True
    path_rx: str | None = None  # the policy applies to files whose path matches
    wrap: str = ""  # the quote the host's writer itself puts around every value (JAAS key="v")
    note: str = ""


# Foreign syntaxes named in a host's pitfalls (reference_syntax.json): never in a reference trap of that host
FOREIGN = {
    "gha_expression": (r"\$\{\{ ?(?:secrets|vars|github|env|inputs|steps|needs)\.", "GitHub Actions ${{ context.x }}"),
    "double_brace": (r"\{\{", "Go / Jinja / Helm template {{ }}"),
    "percent_var": (r"%[A-Za-z_]\w*%", "cmd.exe / NuGet %VAR%"),
    "dollar_paren": (r"\$\(", "$(VAR) (k8s, Azure macro) or shell command substitution"),
    "escaped_dollar": (r"\$\$", "$$ is a literal $ (compose, k8s, systemd, Cloud Build)"),
    "backslash_dollar": (r"\\\$", r"\$ is a literal $"),
    "brace_dollar": (r"\$\{(?!\{)", "${VAR}: not expanded by this reader"),
    "bare_dollar": (r"\$[A-Za-z_]\w*(?![\w{])", "$VAR without braces: not expanded by this reader"),
    "any_dollar": (r"\$", "no $ expansion at this place"),
    "erb": (r"<%", "ERB <%= %> (Ruby readers only)"),
    "hiera_literal": (r"%\{literal\(", "%{literal('%')} is a literal"),
    "maven_filter": (r"^@[\w.-]+@$", "@x@ is Maven resource filtering at build time"),
    "jasypt": (r"ENC\(", "Jasypt ENC(...) is ciphertext"),
    "colon_dash_default": (r"\$\{[^}]*:-", "${X:-d}: the default separator is ':' (default '-d')"),
    "kafka_no_alias": (r"^\$\{[^:}]*\}$", "${VAR} without alias: is not a config provider reference"),
    "serverless_dot": (r"\$\{env\.", "${env.X} is not Serverless syntax"),
    "gitlab_inputs": (r"\$\[\[", "$[[ inputs.x ]] is spec:inputs, not a variable"),
    "dd_autodiscovery": (r"%%env_", "%%env_VAR%% is Autodiscovery template syntax"),
    "event_field": (r"%\{", "%{field} is a Logstash event field"),
    "tf_escape": (r"\$\$\{", "$${ is a literal ${"),
    "env_function": (r"\benv\(", "env() is not Terraform; in Packer only in a variable default"),
    "jenkins_credentials": (r"credentials\(", "credentials() is a declarative environment {} helper only"),
    "cfn_literal": (r"\$\{!", "${!Literal} is a literal ${Literal}"),
    "secrets_context": (r"secrets\.", "a secrets context (GitHub Actions); not in this reader"),
    "single_quote_interp": (r"^'.*[$#]\{", "single-quoted string: no interpolation"),
}


# ---- the policies ----------------------------------------------------------------------------------------------

POSIX = ("${<x>}", "${<x>:-<D>}", "$<x>", "${<x>-<d>}")
YQ = ("yaml",)
ANY = ("", '"', "'")
ELASTIC = ("${<n>}", "${<n>:<d>}")
_P = []


def P(section, styles, place, forms, quotes, allowed, foreign, **kw):
    _P.append(Policy(section, tuple(styles), place, tuple(forms), tuple(quotes), tuple(allowed), tuple(foreign), **kw))


P(1, ["dotenv"], "pair", _f("compose_envfile_interpolation", "env", "env", *POSIX)
  + _f("python_dotenv_expansion", "env", "env", "${<x>}", "${<x>:-<d>}")
  + _f("onepassword_secret_reference", "secret_store", "1password", "<o>"),
  ("", '"'), ("", '"'), ("gha_expression", "percent_var", "dollar_paren", "double_brace"), sibling=False)
P(2, ["yaml_compose"], "pair", _f("compose_interpolation", "env", "env", *POSIX, "${<x>:?<x> is required}"), YQ, ANY,
  ("gha_expression", "escaped_dollar", "percent_var", "dollar_paren", "double_brace"))
P(3, ["dockerfile"], "env_only", _f("dockerfile_env_replacement", "env", "env", "${<n>}", "$<n>", "${<n>:-<d>}", "${<n>-<d>}"),
  ("", '"'), ("", '"'), ("gha_expression", "percent_var", "backslash_dollar", "dollar_paren", "double_brace"), sibling=False)
for _s in (5, 6):
    P(_s, ["yaml_k8s"], "k8s_pod", _f("k8s_dependent_env_var", "env", "env", "$(<n>)"), YQ, ANY,
      ("brace_dollar", "escaped_dollar", "double_brace", "gha_expression"), sibling=False)
P(10, ["hcl_locals"], "hcl_locals", _f("tf_expression_reference", "template_var", "variable", "var.<t>")
  + _f("tf_expression_reference", "secret_store", "secretsmanager", "data.aws_secretsmanager_secret_version.<t>.secret_string")
  + _f("tf_expression_reference", "secret_store", "ssm", "data.aws_ssm_parameter.<t>.value")
  + _f("tf_string_interpolation", "template_var", "variable", "${var.<t>}"),
  ("",), ("", '"'), ("tf_escape", "bare_dollar", "env_function", "double_brace"))
P(17, ["hcl_locals"], "hcl_locals", _f("packer_expression_reference", "template_var", "variable", "var.<t>")
  + _f("packer_secret_functions", "secret_store", "vault", 'vault("<v>", "<w>")')
  + _f("packer_secret_functions", "secret_store", "secretsmanager", 'aws_secretsmanager("<m>", null)'),
  ("",), ("",), ("env_function", "double_brace", "bare_dollar"))
P(15, ["yaml_cfn"], "cfn_resource", _f("cfn_dynamic_reference_ssm", "secret_store", "ssm", "{{resolve:ssm:<s>}}", "{{resolve:ssm:<s>:<V>}}")
  + _f("cfn_dynamic_reference_secretsmanager", "secret_store", "secretsmanager", "{{resolve:secretsmanager:<m>}}",
       "{{resolve:secretsmanager:<m>:SecretString:<j>}}", "{{resolve:secretsmanager:<M>:SecretString:<j>}}"),
  YQ, ('"', "'"), ("cfn_literal", "gha_expression", "brace_dollar"), sibling=False)
P(16, ["ini_ansible"], "pair", _f("ansible_jinja_var", "template_var", "inventory", "{{<w>}}")
  + _f("ansible_lookup", "env", "env", "{{lookup('env','<n>')}}"), ("",), ("",),
  ("gha_expression", "brace_dollar", "percent_var"))
P(16, ["yaml"], "pair", _f("ansible_jinja_var", "template_var", "inventory", "{{ <w> }}", "{{ vault_<w> }}")
  + _f("ansible_lookup", "env", "env", "{{ lookup('env', '<n>') }}", "{{ lookup('ansible.builtin.env', '<n>') }}")
  + _f("ansible_lookup", "file", "file", "{{ lookup('file', '<F>') }}"), YQ, ('"', "'"),
  ("gha_expression", "brace_dollar", "percent_var"))
P(18, ["ruby_vagrant"], "pair", _f("ruby_env", "env", "env", "ENV['<n>']", 'ENV["<n>"]', "ENV.fetch('<n>')", "ENV.fetch('<n>', '<d>')"),
  ("",), ("",), ("brace_dollar", "bare_dollar", "single_quote_interp"))
P(19, ["ruby_knife"], "pair", _f("ruby_env_knife", "env", "env", "ENV['<n>']", 'ENV["<n>"]', "ENV.fetch('<n>')"),
  ("",), ("",), ("brace_dollar", "bare_dollar", "single_quote_interp"))
P(20, ["yaml"], "pair", _f("hiera_interpolation", "secret_store", "hiera", "%{lookup('<h>')}", "%{alias('<h>')}", "%{hiera('<h>')}"),
  YQ, ('"', "'"), ("brace_dollar", "hiera_literal", "double_brace"), path_rx=r"(?<![\w.-])(?!hiera\.yaml$)[^/]+\.yaml$",
  note="data files only: hiera.yaml (the config file) takes no lookup/alias/hiera function")
P(21, ["yaml"], "gha_job", _f("gha_expression_context", "ci_variable", "github", "${{ secrets.<g> }}", "${{secrets.<g>}}",
                                "${{ secrets['<g>'] }}"),
  YQ, ("", '"', "'"), ("brace_dollar", "percent_var", "dollar_paren"), sibling=False)
P(22, ["yaml_gitlab"], "gitlab_job", _f("gitlab_variable_expansion", "ci_variable", "gitlab", "$<l>", "${<l>}"), YQ, ANY,
  ("gha_expression", "gitlab_inputs", "percent_var", "double_brace"), sibling=False)
P(23, ["groovy"], "pair", _f("groovy_env_interpolation", "env", "env", "env.<n>", "params.<n>", "${env.<n>}"),
  ("",), ("", '"'), ("jenkins_credentials", "single_quote_interp", "percent_var"))
P(27, ["yaml"], "pair", _f("bitbucket_yaml_template", "ci_variable", "bitbucket", "${{<n>}}"), YQ, ANY,
  ("secrets_context", "percent_var", "dollar_paren"))
P(28, ["yaml"], "pair", _f("azure_template_expression", "ci_variable", "azure", "${{ variables.<a> }}", "${{ variables['<a>'] }}",
                             "${{ parameters.<a> }}"),
  YQ, ANY, ("secrets_context", "dollar_paren", "percent_var"))
P(44, ["npmrc"], "pair", _f("npmrc_env_replace", "env", "env", "${<n>}", "${<n>?}"), ("",), ("",),
  ("bare_dollar", "backslash_dollar", "percent_var"))
P(45, ["yaml"], "pair", _f("yarnrc_env_expansion", "env", "env", "${<y>}", "${<y>:-<d>}", "${<y>-<d>}", "${<y>:-}"), YQ, ANY,
  ("bare_dollar", "backslash_dollar", "percent_var", "double_brace"))
P(48, ["xml"], "pair", _f("maven_settings_interpolation", "env", "env", "${env.<n>}")
  + _f("maven_settings_interpolation", "property", "property", "${<p>}"), ("",), ("", '"'), ("percent_var", "double_brace"))
P(55, ["ini"], "pair", _f("grafana_variable_expansion", "env", "env", "$__env{<n>}", "${<n>}")
  + _f("grafana_variable_expansion", "file", "file", "$__file{<f>}"), ("",), ("",), ("bare_dollar", "percent_var"))
P(56, ["yaml"], "pair", _f("datadog_enc_secret", "secret_store", "secret_backend", "ENC[<m>]", "ENC[<s>]", "ENC[file@<f>]"),
  YQ, ANY, ("dd_autodiscovery", "brace_dollar", "double_brace"))
P(57, ["yaml"], "pair", _f("newrelic_ruby_erb", "env", "env", "<%= ENV['<n>'] %>", "<%= ENV.fetch('<n>') %>"), YQ, ('"', "'", ""),
  ("brace_dollar", "double_brace"))
for _s in (58, 60, 78, 79):
    _id = {58: "beats_env_keystore", 60: "logstash_yml_env_keystore", 78: "es_env_substitution", 79: "kibana_env_substitution"}[_s]
    P(_s, ["yaml_dotted"], "pair", _f(_id, "env", "env", *ELASTIC), YQ, ANY,
      ("colon_dash_default", "dollar_paren", "percent_var", "double_brace"))
P(59, ["logstash"], "pair", _f("logstash_env_keystore", "env", "env", *ELASTIC), ('"',), ('"',),
  ("event_field", "colon_dash_default", "percent_var"))
P(61, ["properties", "yaml"], "pair", _f("spring_property_placeholder", "env", "env", "${<n>}", "${<n>:}", "${<n>:<d>}")
  + _f("spring_property_placeholder", "property", "property", "${<p>}"), YQ, ANY,
  ("maven_filter", "jasypt", "colon_dash_default", "double_brace"))
P(62, ["yaml"], "pair", _f("rails_erb", "env", "env", "<%= ENV['<n>'] %>", "<%= ENV.fetch('<n>') %>", '<%= ENV["<n>"] %>')
  + _f("rails_erb", "secret_store", "rails_credentials", "<%= Rails.application.credentials.dig(:<w>, :<w>) %>"), YQ, ('"', "'", ""),
  ("brace_dollar", "double_brace"))
P(65, ["python"], "pair", _f("python_env_lookup", "env", "env", "os.environ['<n>']", 'os.environ["<n>"]', "os.environ.get('<n>')",
                              "os.getenv('<n>', '<d>')"), ("",), ("",), ("brace_dollar", "percent_var"))
P(66, ["php"], "pair", _f("php_getenv", "env", "env", "getenv('<n>')", "$_ENV['<n>']", "$_SERVER['<n>']"), ("",), ("",),
  ("brace_dollar", "percent_var"))
P(68, ["yaml"], "pair", _f("serverless_variable", "env", "env", "${env:<n>}", "${env:<n>, '<d>'}")
  + _f("serverless_variable", "secret_store", "ssm", "${ssm:<s>}", "${ssm:<r>}"), YQ, ANY,
  ("serverless_dot", "bare_dollar", "double_brace"))
P(80, ["sysctl"], "pair", _f("rabbitmq_env_interpolation", "env", "env", "$(<n>)"), ("",), ("",), ("brace_dollar", "percent_var"))
P(81, ["properties"], "kafka_provider", _f("kafka_config_provider", "env", "env", "${env:<n>}")
  + _f("kafka_config_provider", "file", "file", "${file:/etc/kafka/secrets/<i>.properties:<p>}", "${dir:/etc/kafka/secrets:<k>}"),
  ("",), ("",), ("kafka_no_alias", "percent_var", "double_brace"))
P(82, ["jaas"], "pair", _f("jaas_system_property_expansion", "property", "property", "${<p>}"), ("",), ('"',),
  ("double_brace", "percent_var", "dollar_paren"), wrap='"')
P(85, ["haproxy"], "pair", _f("haproxy_env_var", "env", "env", "${<n>}", "$<n>", "${<n>-<d>}"), ('"',), ('"',),
  ("percent_var", "dollar_paren", "double_brace"), sibling=False)
P(88, ["apache"], "pair", _f("httpd_define_env_var", "env", "env", "${<n>}"), ("", '"'), ("", '"'),
  ("bare_dollar", "percent_var", "double_brace"), sibling=False)
for _s in (95, 96):
    P(_s, ["shell"], "pair", _f("posix_shell_expansion", "env", "env", *POSIX)
      + _f("posix_shell_expansion", "file", "file", "$(cat <f>)"), ('"',), ('"', ""),
      ("percent_var", "double_brace", "gha_expression"), sibling=False)
P(97, ["systemd"], "systemd_cred", _f("systemd_specifier", "file", "credential", "%d/<i>"), ("",), ("", '"'),
  ("any_dollar", "percent_var"), sibling=False)
P(99, ["ini_tight"], "pair", _f("supervisor_env_expansion", "env", "env", "%(ENV_<n>)s"), ("",), ("",), ("any_dollar",))

POLICY: dict[tuple[int, str], Policy] = {}
for _pol in _P:
    for _st in _pol.styles:
        POLICY[(_pol.section, _st)] = _pol

# Carrying (section, host style)s that get no reference trap, and why (README_infra-config.md lists them)
SKIP = {
    (4, "json"): "~/.docker/config.json: only credsStore/credHelpers take a helper name (key-bound); other keys are ignored",
    (7, "yaml_kubeconfig"): "kubeconfig extensions[] are stored as-is; exec is a command structure, *-file keys are key-bound",
    (8, "yaml"): "Helm values.yaml: {{ }} only in keys the chart passes to tpl, ref+ only with vals/helmfile (host_note: literal)",
    (9, "yaml"): "kustomization.yaml: file refs only in generator files/envs, $(VAR) only in resource fields",
    (11, "hcl_top"): "tfvars take no expressions; $${x} is a literal",
    (12, "json"): "terraform.tfstate is data: no reference syntax",
    (13, "hcl_top"): ".terraformrc: ExpandEnv only on plugin_cache_dir / providers / provisioners (key-bound)",
    (13, "json"): "credentials.tfrc.json holds credentials only: no reference syntax",
    (14, "yaml_pulumi"): "Pulumi config: values are literal; ${} only in ESC environment definitions",
    (24, "xml"): "Jenkins credentials.xml: values are literal or ciphertext",
    (25, "yaml"): "CircleCI: config values are not interpolated; docker auth is key-bound; << pipeline.parameters >> needs "
                  "a declared parameter and is not for secrets",
    (26, "yaml"): ".travis.yml: $VAR only inside env: KEY=VALUE strings and scripts, not as a key's value",
    (29, "yaml"): "buildspec.yml: parameter-store / secrets-manager are key-bound; $VAR only in commands",
    (30, "yaml"): "cloudbuild.yaml: substitutions apply in steps / images only, as list strings",
    (31, "yaml"): ".drone.yml: from_secret is a mapping under environment/settings; ${DRONE_*} is build metadata",
    (32, "ini"): "~/.aws/credentials: no reference syntax",
    (33, "ini"): "~/.aws/config: credential_process / source_profile are key-bound",
    (34, "json"): "service account key JSON: no reference syntax",
    (35, "json"): "ADC JSON: credential_source is a key-bound structure",
    (36, "ini"): "~/.azure/config %(x)s refers to another option of the same file, not a secret held elsewhere",
    (36, "json"): "~/.azure JSON files: no reference syntax",
    (37, "ini_tight"): "~/.oci/config: interpolation=None; file refs are key-bound",
    (38, "ini"): "~/.s3cfg: $VAR only as the whole value of a known s3cmd option (key-bound)",
    (39, "ini_colon"): "~/.boto %(x)s refers to another option of the same file, not a secret held elsewhere",
    (40, "ini"): "rclone.conf: expansion only in file-path options (key-bound)",
    (46, "ini_colon"): "~/.pypirc: no reference syntax",
    (47, "ini_colon"): "pip.conf: no reference syntax",
    (49, "properties"): "gradle.properties: values are literal",
    (50, "xml"): "NuGet.config: %VAR% only in the <add> entries of known sections",
    (51, "json"): "Composer auth.json: no reference syntax",
    (52, "yaml"): "~/.gem/credentials: no reference syntax",
    (53, "yaml"): "prometheus.yml: ${X} only in global.external_labels (key-bound); *_file keys are key-bound",
    (54, "yaml"): "alertmanager.yml: only *_file keys (key-bound)",
    (55, "toml"): "grafana ldap.toml: reference_syntax.json has no syntax for it",
    (67, "json"): "appsettings.json: .NET configuration does not substitute; @Microsoft.KeyVault() is an App Service setting",
    (69, "yaml"): "GAE app.yaml: values are literal; $PORT only in entrypoint",
    (70, "toml"): "netlify.toml: signed is key-bound; $X is not injected",
    (71, "json"): "vercel.json: @secret only under env (deprecated); the schema forbids other top-level keys",
    (72, "json"): "google-services.json: no reference syntax",
    (73, "json"): "firebase.json: $RESOURCE_DIR only in deploy hooks, not a secret",
    (74, "ini"): "my.cnf: !include is a line directive; values are literal",
    (77, "yaml"): "mongod.conf: __exec/__rest is a mapping and needs --configExpand",
    (83, "nginx"): "nginx env NAME=value; is literal; nginx $variables are not environment variables",
    (86, "yaml"): "traefik.yml (static): {{ env }} only in dynamic files",
    (87, "json"): "acme.json: no reference syntax",
    (90, "ovpn"): "OpenVPN setenv values are literal; file refs are directive arguments",
    (98, "crontab"): "crontab NAME=value lines are not expanded",
    (20, "yaml"): "hiera.yaml (the config file): lookup/alias/hiera functions are not allowed (data files get one)",
}


def policy_for(section: int, style: str, path: str = "") -> Policy | None:
    pol = POLICY.get((section, style))
    if pol and pol.path_rx and not re.search(pol.path_rx, path):
        return None
    return pol


# ---- making a reference value ------------------------------------------------------------------------------------

def yaml_reads_back(value: str, quote: str) -> bool:
    if quote == '"' and ('"' in value or "\\" in value):
        return False
    if quote == "'" and "'" in value:
        return False
    try:
        got = yaml.safe_load(f"k: {quote}{value}{quote}\n")
    except yaml.YAMLError:
        return False
    return isinstance(got, dict) and got.get("k") == value


def _pick_name(rd, slot: Slot, hint_free: bool, used: set) -> tuple[str, str, bool]:
    shapes = list(slot.shapes)
    for _ in range(60):
        shape = shapes[rd.int(len(shapes))]
        hinted, free = _shape_names(shape, slot.rx)
        pool = free if (hint_free and free) or not hinted else hinted
        name = pool[rd.int(len(pool))]
        if name not in used:
            return name, shape, name in free
    raise ReferenceError(f"no unused name for {slot}")


def check_value(pol: Policy, syntax: str, value: str, quote: str) -> list[str]:
    """Problems with value as a reference of this policy (empty when it is valid): (b) the regex of an allowed
    syntax, with the quote around it; (c) no foreign syntax, no not_form; label_rules says reference."""
    from label_rules import EXCLUDED_VALUE
    problems = []
    if syntax not in {f.syntax for f in pol.forms}:
        problems.append(f"syntax {syntax} is not allowed for section {pol.section}")
    x = syntax_db().get(syntax)
    if x is None or x["kind"] != "reference" or x.get("key_bound"):
        problems.append(f"{syntax} is not a free reference syntax")
    else:
        rx = re.compile(x["regex"])
        if not (rx.fullmatch(value) or (quote and rx.fullmatch(quote + value + quote))):
            problems.append(f"{value!r} does not match {syntax}")
        if value in x.get("not_forms", ()):
            problems.append(f"{value!r} is a not_form of {syntax}")
    if quote not in pol.allowed or quote not in (quote_rule(syntax, value) or (quote,)):
        problems.append(f"{value!r} sits in quote {quote!r}; section {pol.section} / {syntax} allows "
                        f"{quote_rule(syntax, value) or pol.allowed}")
    for fid in pol.foreign:
        if re.search(FOREIGN[fid][0], quote + value + quote if fid == "single_quote_interp" else value):
            problems.append(f"{value!r} has a foreign syntax: {FOREIGN[fid][1]}")
    kind = next((k for k, p in EXCLUDED_VALUE if p.search(value)), None)
    if kind != "reference":
        problems.append(f"label_rules calls {value!r} {kind}, not reference")
    return problems


def make(pol: Policy, rd, n: int, used: set, apps=("billing",)) -> dict:
    """The n-th reference of a policy (forms rotate; 2 in 5 draw hint-free names)."""
    form = pol.forms[n % len(pol.forms)]
    hint_free = n % 5 in (1, 3)
    for _ in range(40):
        names, slots_meta = {}, []

        def fill(m):
            s = m.group(1)
            if s == "d":
                return rd.choice(DEFAULTS)
            if s == "D":
                return rd.choice(DEFAULTS + ("",))
            if s == "V":
                return str(rd.between(1, 12))
            if s in names and s != "w":
                return names[s]
            name, shape, free = _pick_name(rd, SLOTS[s], hint_free if not slots_meta else False, used | set(names.values()))
            if s == "h":
                name = f"profile::{rd.choice(apps)}::{name}"
            names[s] = name
            slots_meta.append((s, name, shape, free))
            return name
        value = re.sub(r"<(\w)>", fill, form.text)
        quote = pick_quote(pol, form, value, rd)
        if quote is None or check_value(pol, form.syntax, value, pol.wrap or quote):
            continue
        _, main, shape, free = slots_meta[0]
        used.update(nm for _, nm, _, _ in slots_meta)
        return {"value": value, "quote": quote, "syntax": form.syntax, "form": form.text, "family": form.family,
                "source": form.source, "name": main, "name_shape": shape, "hint_free": free,
                "slots": {s: nm for s, nm, _, _ in slots_meta}}
    raise ReferenceError(f"section {pol.section}: no valid {form.syntax} value for {form.text}")


def pick_quote(pol: Policy, form: Form, value: str, rd) -> str | None:
    if rule := quote_rule(form.syntax, value):
        return rule[0]
    if pol.quotes == YQ:
        opts = list(pol.allowed)
        k = rd.int(len(opts))
        for q in opts[k:] + opts[:k]:
            if yaml_reads_back(value, q):
                return q
        return None
    return pol.quotes[rd.int(len(pol.quotes))]


def token(ref: dict) -> str:
    b = base64.urlsafe_b64encode(ref["value"].encode()).decode().rstrip("=")
    return f"«xref:{ref['syntax']}={b}»"


# ---- validation (infra_config_grammar.check) ---------------------------------------------------------------------

def _quote_around(text: str, start: int, end: int) -> str:
    q = text[start - 1:start] if start else ""
    return q if q in ('"', "'") and text[end:end + 1] == q else ""


def _place_ok(place: str, loc) -> bool:
    path = loc.get("path") if isinstance(loc, dict) else loc
    if place == "env_only":
        return isinstance(loc, list) and loc[:1] == ["ENV"]
    if place == "k8s_pod":
        return (len(path) == 6 and path[:2] == ["spec", "containers"] and path[3] == "env" and path[5] == "value")
    if place == "gha_job":
        return len(path) == 4 and path[0] == "jobs" and path[2] == "env"
    if place == "cfn_resource":
        return path[:1] == ["Resources"] and path[2:3] == ["Properties"]
    if place == "gitlab_job":
        return len(path) == 3 and path[1] == "variables" and not str(path[0]).startswith(".")
    if place == "hcl_locals":
        return path[:1] == ["locals"]
    return True


def validate(text: str, row: dict):
    """Raise ReferenceError unless the reference row is valid where it is (module docstring)."""
    ref = row["reference"]
    pol = POLICY.get((ref["policy"], ref["host_style"]))
    if pol is None:
        raise ReferenceError(f"no reference policy for section {ref['policy']} / {ref['host_style']}")
    path = ref.get("path") or row.get("file", "")  # an annotation row names its file
    if pol.path_rx and not re.search(pol.path_rx, path):
        raise ReferenceError(f"{path!r}: section {pol.section} resolves no reference in this file")
    if not _place_ok(pol.place, row["locator"]):
        raise ReferenceError(f"{row['locator']}: not a place where section {pol.section} resolves {ref['syntax']} "
                             f"(policy place {pol.place})")
    value = text[row["start"]:row["end"]]
    if problems := check_value(pol, ref["syntax"], value, _quote_around(text, row["start"], row["end"])):
        raise ReferenceError("; ".join(problems))
    from label_rules import exclusion_kind
    if (kind := exclusion_kind(text, row["start"], row["end"])) != "reference":
        raise ReferenceError(f"label_rules.exclusion_kind calls {value!r} {kind} in the file")
