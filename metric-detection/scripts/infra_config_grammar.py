"""Grammar checks of the infra-config dataset: every file that carries embedded part 2 pairs (infra_config_generic.py)
is read back in its own format, and every embedded value must be what that format's reader finds under its key.

check(host, text, rows, block) raises GrammarError when the file does not parse or a value reads back differently,
or a reference trap (a row with "reference") is not a reference where it stands (infra_config_reference.validate:
the regex of a syntax its section allows, in an allowed quote and place, no foreign syntax of the host's pitfalls,
label_rules kind reference). Expression values (var.x, ENV['X'], os.environ['X'], getenv('X'), env.X) read back as
their source text.
  host   infra_config_generic.HOSTS key of the file: its format and how pairs sit in it (the "style")
  rows   the part 2 labels of the file: start, end and locator (where a reader finds the value)
  block  (start, end) of the inserted text in the file, or a list of ranges (the block, then the reference block a
         writer put elsewhere in the file)

Formats with a reader in this environment are parsed whole: YAML (PyYAML, duplicate keys rejected), JSON (duplicate
keys rejected), TOML (tomllib), XML (ElementTree), INI (configparser), Java properties (java.util.Properties.load
rules), dotenv (python-dotenv), Python (ast), JAAS (its ConfigFile grammar), nginx (its tokenizer and directive tree),
systemd units, Dockerfiles, crontabs, haproxy/apache/OpenVPN directives. HCL, Ruby, Groovy, PHP and Logstash have no
reader here: the whole file is scanned with the language's strings, comments and brackets (balanced, the block at
the top level), and the inserted block is parsed with a strict grammar of the constructs it uses. Shell files are
also passed through bash -n when bash exists.
"""
from __future__ import annotations

import ast
import configparser
import io
import json
import re
import shutil
import subprocess
import tomllib
import xml.etree.ElementTree as ET

import yaml


class GrammarError(ValueError):
    pass


class Expr(str):
    """An expression read back as its source text (a reference trap: var.x, ENV['X'], os.environ['X'], ...)."""


class Blocks(tuple):
    """The block's (start, end); .all lists every inserted range (the block, then the reference block)."""

    def __new__(cls, ranges):
        obj = super().__new__(cls, ranges[0])
        obj.all = [tuple(r) for r in ranges]
        return obj


def _same(parsed, text: str) -> bool:
    """A value read back equals the span text: strings exactly, numbers and booleans by their literal."""
    if isinstance(parsed, bool):
        return text.lower() in (("true", "yes", "on") if parsed else ("false", "no", "off"))
    if isinstance(parsed, int):
        return re.fullmatch(r"-?(0|[1-9]\d*)", text) is not None and int(text) == parsed
    if isinstance(parsed, float):
        return False
    return parsed == text


def _get(obj, path, what=""):
    for p in path:
        try:
            obj = obj[p]
        except (KeyError, IndexError, TypeError):
            raise GrammarError(f"{what}: no {p!r} on the path {path}")
    return obj


def _readback(rows, text, lookup):
    for r in rows:
        want = text[r["start"]:r["end"]]
        got = lookup(r["locator"])
        if not _same(got, want):
            raise GrammarError(f"{r['locator']}: reads back {got!r}, the span is {want!r}")


# ---- YAML, JSON, TOML, XML, INI, properties, dotenv, Python --------------------------------------------------------

class _YamlLoader(yaml.SafeLoader):
    pass


def _unknown_tag(loader, suffix, node):  # !vault, !Ref, !Sub ...: the node's own value
    if isinstance(node, yaml.ScalarNode):
        return loader.construct_scalar(node)
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node, deep=True)
    return loader.construct_mapping(node, deep=True)


def _mapping(loader, node, deep=False):
    seen = {}
    for k, _ in node.value:
        if k.tag == "tag:yaml.org,2002:merge":
            continue
        key = loader.construct_object(k, deep=True)
        try:
            if key in seen:
                loader.duplicates.append((key, seen[key], k.start_mark.index))
            seen[key] = k.start_mark.index
        except TypeError:
            pass
    return yaml.SafeLoader.construct_mapping(loader, node, deep=True)


_YamlLoader.add_multi_constructor("!", _unknown_tag)
_YamlLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)


def yaml_docs(text, block=None):
    """The documents of text. A duplicate key is an error when either occurrence is in block (a part 1 file may
    repeat a top-level key, which PyYAML reads as the last one; the inserted block never does)."""
    loader = _YamlLoader(text)
    loader.duplicates = []
    try:
        docs = []
        while loader.check_data():
            docs.append(loader.get_data())
    except yaml.YAMLError as e:
        raise GrammarError(f"YAML: {str(e)[:160]}")
    finally:
        loader.dispose()
    if block:
        for key, a, b in loader.duplicates:
            if any(s <= a < e or s <= b < e for s, e in getattr(block, "all", [block])):
                raise GrammarError(f"duplicate YAML key {key!r} at offsets {a} and {b}")
    return docs


def check_yaml(text, rows, block):
    docs = yaml_docs(text, block)
    _readback(rows, text, lambda loc: _get(docs[loc["doc"]], loc["path"], "YAML"))


def _no_dup(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise GrammarError(f"duplicate JSON key {k!r}")
        out[k] = v
    return out


def check_json(text, rows, block):
    try:
        obj = json.loads(text, object_pairs_hook=_no_dup)
    except json.JSONDecodeError as e:
        raise GrammarError(f"JSON: {e}")
    _readback(rows, text, lambda loc: _get(obj, loc, "JSON"))


def check_toml(text, rows, block):
    try:
        obj = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise GrammarError(f"TOML: {e}")
    _readback(rows, text, lambda loc: _get(obj, loc, "TOML"))


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def check_xml(text, rows, block):
    try:
        root = ET.fromstring(text.encode())
    except ET.ParseError as e:
        raise GrammarError(f"XML: {e}")

    def lookup(loc):
        node = root
        for name in loc["path"]:
            kids = [c for c in node if _local(c.tag) == name]
            if len(kids) != 1:
                raise GrammarError(f"XML: {len(kids)} <{name}> under <{_local(node.tag)}>")
            node = kids[0]
        return node.get(loc["attr"]) if loc.get("attr") else (node.text or "")
    _readback(rows, text, lookup)


def ini_parser(text, delimiters=("=", ":")):
    cp = configparser.RawConfigParser(strict=False, interpolation=None, delimiters=delimiters, allow_no_value=True,
                                      comment_prefixes=("#", ";"), inline_comment_prefixes=None)
    cp.optionxform = str
    first = next((ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith(("#", ";"))), "")
    try:
        cp.read_string(text if first.lstrip().startswith("[") else "[__top__]\n" + text)
    except configparser.Error as e:
        raise GrammarError(f"INI: {str(e)[:160]}")
    return cp


def check_ini(text, rows, block):
    cp = ini_parser(text)
    # a section the block adds must be new: configparser (strict=False) would merge it into an existing one
    names = [m.group(1) for m in re.finditer(r"(?m)^\[([^\]\n]+)\]", text)]
    added = {m.group(1) for m in re.finditer(r"(?m)^\[([^\]\n]+)\]", text[block[0]:block[1]])}
    if dup := [n for n in added if names.count(n) != 1]:
        raise GrammarError(f"INI: section(s) {dup} also outside the block")

    def lookup(loc):
        if not cp.has_option(loc[0], loc[1]):
            raise GrammarError(f"INI: no [{loc[0]}] {loc[1]}")
        return cp.get(loc[0], loc[1])
    _readback(rows, text, lookup)


_PROP_ESC = {"t": "\t", "n": "\n", "r": "\r", "f": "\f"}


def properties(text):
    """(key, value) pairs in order, read the way java.util.Properties.load reads them."""
    lines, out, buf = text.split("\n"), [], None
    for raw in lines:
        line = raw.lstrip(" \t\f") if buf is not None else raw
        if buf is None:
            s = line.lstrip(" \t\f")
            if not s or s[0] in "#!":
                continue
            line = s
        trailing = len(line) - len(line.rstrip("\\"))
        if trailing % 2:
            buf = (buf or "") + line[:-1]
            continue
        logical, buf = (buf or "") + line, None
        i, n, key = 0, len(logical), []
        while i < n and logical[i] not in "=: \t\f":
            if logical[i] == "\\" and i + 1 < n:
                i += 1
            key.append(logical[i])
            i += 1
        while i < n and logical[i] in " \t\f":
            i += 1
        if i < n and logical[i] in "=:":
            i += 1
            while i < n and logical[i] in " \t\f":
                i += 1
        out.append(("".join(key), _unescape(logical[i:])))
    if buf is not None:
        out.append((buf, ""))
    return out


def _unescape(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            nxt = s[i + 1]
            if nxt == "u":
                out.append(chr(int(s[i + 2:i + 6], 16)))
                i += 6
                continue
            out.append(_PROP_ESC.get(nxt, nxt))
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _unique_lookup(pairs, what):
    def lookup(loc):
        vals = [v for k, v in pairs if k == loc[0]]
        if len(vals) != 1:
            raise GrammarError(f"{what}: {len(vals)} entries named {loc[0]!r}")
        return vals[0]
    return lookup


def check_properties(text, rows, block):
    _readback(rows, text, _unique_lookup(properties(text), "properties"))


def check_dotenv(text, rows, block):
    from dotenv.parser import parse_stream
    pairs = []
    for b in parse_stream(io.StringIO(text)):
        if b.error:
            raise GrammarError(f"dotenv: unparsable line {b.original.string!r}")
        if b.key is not None:
            pairs.append((b.key, b.value))
    _readback(rows, text, _unique_lookup(pairs, "dotenv"))


def check_python(text, rows, block):
    try:
        tree = ast.parse(text)
    except SyntaxError as e:
        raise GrammarError(f"Python: {e}")
    names = {}

    def value(node):  # a literal, or an expression (os.environ['X']) as its source text
        try:
            return ast.literal_eval(node)
        except ValueError:
            return Expr(ast.get_source_segment(text, node))
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            v = node.value
            if isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == "dict" and not v.args:
                names[node.targets[0].id] = {k.arg: value(k.value) for k in v.keywords}
            elif isinstance(v, ast.Dict) and all(isinstance(k, ast.Constant) for k in v.keys):
                names[node.targets[0].id] = {k.value: value(x) for k, x in zip(v.keys, v.values)}
            else:
                try:
                    names[node.targets[0].id] = ast.literal_eval(v)
                except ValueError:
                    pass
    _readback(rows, text, lambda loc: _get(names, loc, "Python"))


# ---- a scanner for the brace languages (HCL, Ruby, Groovy, PHP, Logstash) --------------------------------------------

LANG = {
    "hcl": {"line": ("#", "//"), "block": True, "quotes": '"', "interp": "${", "heredoc": True},
    "ruby": {"line": ("#",), "block": False, "quotes": "\"'", "interp": "#{", "heredoc": False},
    "groovy": {"line": ("//",), "block": True, "quotes": "\"'", "interp": "${", "heredoc": False},
    "php": {"line": ("//", "#"), "block": True, "quotes": "\"'", "interp": None, "heredoc": False},
    "logstash": {"line": ("#",), "block": False, "quotes": "\"'", "interp": None, "heredoc": False},
}
PAIRS = {"{": "}", "[": "]", "(": ")"}


def bracket_depths(text, lang, offsets):
    """Bracket depth at each offset (which must fall in code, not in a string or comment); raises on unbalanced
    brackets or an unterminated string."""
    cfg, stack, i, n, want, got = LANG[lang], [], 0, len(text), sorted(set(offsets)), {}
    modes = ["code"]  # code, then the quote char of the string being read
    k = 0
    while i <= n:
        while k < len(want) and want[k] == i:
            if len(modes) > 1:
                raise GrammarError(f"{lang}: offset {i} is inside a string")
            got[i] = len(stack)
            k += 1
        if i == n:
            break
        c, mode = text[i], modes[-1]
        if mode == "code":
            if any(text.startswith(p, i) for p in cfg["line"]):
                j = text.find("\n", i)
                i = n if j < 0 else j
                continue
            if cfg["block"] and text.startswith("/*", i):
                j = text.find("*/", i + 2)
                if j < 0:
                    raise GrammarError(f"{lang}: unterminated comment")
                i = j + 2
                continue
            if cfg["heredoc"] and (m := re.match(r"<<-?([A-Z_][A-Z0-9_]*)\n", text[i:])):
                end = re.search(rf"(?m)^\s*{m.group(1)}\s*$", text[i + m.end():])
                if not end:
                    raise GrammarError(f"{lang}: unterminated heredoc")
                i += m.end() + end.end()
                continue
            if c in cfg["quotes"]:
                modes.append(c)
            elif c in PAIRS:
                stack.append(c)
            elif c in PAIRS.values():
                if not stack or PAIRS[stack.pop()] != c:
                    raise GrammarError(f"{lang}: unbalanced {c!r} at {i}")
            i += 1
            continue
        # in a string
        if c == "\\":
            i += 2
            continue
        if c == mode:
            modes.pop()
        elif cfg["interp"] and mode == '"' and text.startswith(cfg["interp"], i):
            # skip the interpolation as code with its own brace count
            depth, j = 1, i + len(cfg["interp"])
            while j < n and depth:
                depth += {"{": 1, "}": -1}.get(text[j], 0)
                j += 1
            if depth:
                raise GrammarError(f"{lang}: unterminated interpolation")
            i = j
            continue
        i += 1
    if len(modes) != 1:
        raise GrammarError(f"{lang}: unterminated string")
    if stack:
        raise GrammarError(f"{lang}: {len(stack)} unclosed bracket(s)")
    return got


class _Tokens:
    def __init__(self, text, spec, what):
        self.what, self.toks, pos = what, [], 0
        master = re.compile("|".join(f"(?P<{name}>{rx})" for name, rx in spec))
        while pos < len(text):
            m = master.match(text, pos)
            if not m:
                raise GrammarError(f"{what}: cannot read {text[pos:pos + 30]!r}")
            if m.lastgroup not in ("ws", "comment"):
                self.toks.append((m.lastgroup, m.group()))
            pos = m.end()
        self.i = 0

    def peek(self, k=0):
        return self.toks[self.i + k] if self.i + k < len(self.toks) else (None, None)

    def take(self, kind=None, value=None):
        t = self.peek()
        if t[0] is None or (kind and t[0] != kind) or (value is not None and t[1] != value):
            raise GrammarError(f"{self.what}: expected {value or kind}, found {t[1]!r}")
        self.i += 1
        return t

    def skip(self, kind):
        while self.peek()[0] == kind:
            self.i += 1

    def done(self):
        return self.i >= len(self.toks)


def _str(tok):
    return tok[1][1:-1]


def _literal(t: _Tokens, nested):
    kind, val = t.peek()
    if kind == "expr":
        t.take()
        return Expr(val)
    if kind == "str":
        t.take()
        return val[1:-1]
    if kind == "num":
        t.take()
        return int(val)
    if kind == "word" and val in ("true", "false"):
        t.take()
        return val == "true"
    return nested(t)


# reference expressions the block grammars read as Expr (and HCL type keywords of a variable block)
HCL_EXPR = (r'(?:var|local|data)\.[A-Za-z_][\w-]*(?:\.[A-Za-z_][\w-]*)*(?![\w.(-])'
            r'|(?:vault|aws_secretsmanager)\("[^"]*", *(?:"[^"]*"|null)\)|(?:string|number|bool)(?![\w.-])')
RUBY_EXPR = r"""ENV(?:\[(?:'[^']*'|"[^"]*")\]|\.fetch\((?:[^()'"]|'[^']*'|"[^"]*")*\))"""
GROOVY_EXPR = r"(?:env|params)\.[A-Za-z_]\w*"
PHP_EXPR = r"getenv\('[^']*'\)|\$_(?:ENV|SERVER)\['[^']*'\]"


def parse_hcl_block(text):
    spec = [("nl", r"\n"), ("ws", r"[ \t]+"), ("comment", r"#[^\n]*"), ("str", r'"(?:[^"\\$]|\\.|\$\{[^{}"]*\})*"'),
            ("num", r"-?\d+(?![\w.])"), ("expr", HCL_EXPR), ("word", r"[A-Za-z_][\w-]*"), ("op", r"[={},]")]
    t = _Tokens(text, spec, "HCL")

    def obj(t):
        t.take("op", "{")
        out = {}
        t.skip("nl")
        while t.peek()[1] != "}":
            k = t.take()
            if k[0] not in ("word", "str"):
                raise GrammarError(f"HCL: bad object key {k[1]!r}")
            t.take("op", "=")
            out[k[1].strip('"')] = _literal(t, obj)
            if t.peek()[1] == ",":
                t.take()
            elif t.peek()[0] != "nl" and t.peek()[1] != "}":
                raise GrammarError("HCL: object items need a comma or a newline")
            t.skip("nl")
        t.take("op", "}")
        return out

    def body(t, top):
        out = {}
        t.skip("nl")
        while not t.done() and (top or t.peek()[1] != "}"):
            name = t.take("word")[1]
            if t.peek()[1] == "=":
                t.take()
                out[name] = _literal(t, obj)
            else:
                labels = []
                while t.peek()[0] == "str":
                    labels.append(_str(t.take()))
                t.take("op", "{")
                inner = body(t, False)
                t.take("op", "}")
                out.setdefault(name, {}).update(inner if not labels else {labels[0]: inner})
            if not t.done() and t.peek()[0] != "nl":
                raise GrammarError("HCL: a newline must end an attribute or block")
            t.skip("nl")
        return out
    return body(t, True)


def parse_ruby_block(text):
    spec = [("ws", r"\s+"), ("comment", r"#[^\n]*"), ("str", r'"(?:[^"\\#]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("label", r"[a-z_]\w*:(?!:)"), ("sym", r":[a-z_]\w*"), ("num", r"-?\d+(?![\w.])"), ("expr", RUBY_EXPR),
            ("word", r"[A-Za-z_]\w*"), ("op", r"=>|\.freeze|[={},\[\]]")]
    t = _Tokens(text, spec, "Ruby")

    def hsh(t):
        t.take("op", "{")
        out = {}
        while t.peek()[1] != "}":
            k = t.take()
            if k[0] == "label":
                key = k[1][:-1]
            elif k[0] in ("str", "sym"):
                t.take("op", "=>")
                key = k[1][1:-1] if k[0] == "str" else k[1][1:]
            else:
                raise GrammarError(f"Ruby: bad hash key {k[1]!r}")
            out[key] = _literal(t, hsh)
            if t.peek()[1] == ",":
                t.take()
            elif t.peek()[1] != "}":
                raise GrammarError("Ruby: hash pairs need commas")
        t.take("op", "}")
        return out
    out = {}
    while not t.done():
        name = t.take("word")[1]
        if t.peek()[1] == "[":
            t.take()
            name += "[" + t.take("sym")[1] + "]"
            t.take("op", "]")
        t.take("op", "=")
        out[name] = hsh(t)
        if t.peek()[1] == ".freeze":
            t.take()
    return out


def parse_groovy_block(text):
    spec = [("ws", r"\s+"), ("comment", r"//[^\n]*"),
            ("str", r'"(?:[^"\\$]|\\.|\$\{[^{}"]*\})*"|\'(?:[^\'\\]|\\.)*\''),
            ("num", r"-?\d+(?![\w.])"), ("expr", GROOVY_EXPR), ("word", r"[A-Za-z_]\w*"), ("op", r"[=:,\[\]]")]
    t = _Tokens(text, spec, "Groovy")

    def mp(t):
        t.take("op", "[")
        out = {}
        while t.peek()[1] != "]":
            k = t.take()
            if k[0] not in ("word", "str"):
                raise GrammarError(f"Groovy: bad map key {k[1]!r}")
            t.take("op", ":")
            out[k[1].strip("'\"")] = _literal(t, mp)
            if t.peek()[1] == ",":
                t.take()
            elif t.peek()[1] != "]":
                raise GrammarError("Groovy: map entries need commas")
        t.take("op", "]")
        return out
    out = {}
    while not t.done():
        t.take("word", "def")
        name = t.take("word")[1]
        t.take("op", "=")
        out[name] = mp(t)
    return out


def parse_php_block(text):
    spec = [("ws", r"\s+"), ("comment", r"//[^\n]*|#[^\n]*"), ("str", r'"(?:[^"\\$]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("expr", PHP_EXPR), ("var", r"\$[A-Za-z_]\w*"), ("num", r"-?\d+(?![\w.])"), ("word", r"[A-Za-z_]\w*"),
            ("op", r"=>|[=,;\[\]()]")]
    t = _Tokens(text, spec, "PHP")

    def arr(t):
        if t.peek()[1] == "array":
            t.take()
            opener, closer = "(", ")"
        else:
            opener, closer = "[", "]"
        t.take("op", opener)
        out = {}
        while t.peek()[1] != closer:
            k = t.take("str")
            t.take("op", "=>")
            out[_str(k)] = _literal(t, arr)
            if t.peek()[1] == ",":
                t.take()
            elif t.peek()[1] != closer:
                raise GrammarError("PHP: array items need commas")
        t.take("op", closer)
        return out
    out = {}
    while not t.done():
        name = t.take("var")[1]
        t.take("op", "=")
        out[name] = arr(t)
        t.take("op", ";")
    return out


def parse_logstash_block(text):
    """section { plugin { name => value ... } ... } ...; a plugin with id => "x" is reachable as its id."""
    spec = [("ws", r"\s+"), ("comment", r"#[^\n]*"), ("str", r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''),
            ("num", r"-?\d+(?![\w.])"), ("word", r"[A-Za-z_][\w-]*"), ("op", r"=>|[{}\[\],]")]
    t = _Tokens(text, spec, "Logstash")

    def value(t):
        kind, val = t.peek()
        if kind in ("str", "num") or (kind == "word" and val in ("true", "false")):
            return _literal(t, None)
        if val == "{":
            t.take()
            out = {}
            while t.peek()[1] != "}":
                k = t.take()
                if k[0] not in ("str", "word"):
                    raise GrammarError(f"Logstash: bad hash key {k[1]!r}")
                t.take("op", "=>")
                out[k[1].strip("'\"")] = value(t)
                if t.peek()[1] == ",":
                    t.take()
            t.take("op", "}")
            return out
        raise GrammarError(f"Logstash: bad value {val!r}")
    plugins = {}
    while not t.done():
        if t.take("word")[1] not in ("input", "filter", "output"):
            raise GrammarError("Logstash: a section must be input, filter or output")
        t.take("op", "{")
        while t.peek()[1] != "}":
            name, attrs = t.take("word")[1], {}
            t.take("op", "{")
            while t.peek()[1] != "}":
                k = t.take("word")[1]
                t.take("op", "=>")
                attrs[k] = value(t)
            t.take("op", "}")
            plugins[attrs.get("id", name)] = attrs
        t.take("op", "}")
    return plugins


def _ruby_keyword_depth(text):
    """do/end and def/if/... depth at the end of text, line by line (the Part 1 Ruby files are simple)."""
    depth = 0
    for line in text.splitlines():
        s = re.sub(r"#.*$", "", re.sub(r'"[^"]*"|\'[^\']*\'', '""', line)).strip()
        if re.match(r"(def|class|module|if|unless|case|while|until|begin)\b", s) or re.search(r"\bdo(\s*\|[^|]*\|)?$", s):
            depth += 1
        if re.match(r"end\b", s):
            depth -= 1
    return depth


def check_braces(lang, parse):
    def check(text, rows, block):
        depth = bracket_depths(text, lang, [block[0], block[1]])
        if depth[block[0]] or depth[block[1]]:
            raise GrammarError(f"{lang}: the block is not at the top level")
        if lang == "ruby" and _ruby_keyword_depth(text[:block[0]]):
            raise GrammarError("ruby: the block is inside a do/def block")
        values = parse(text[block[0]:block[1]])
        _readback(rows, text, lambda loc: _get(values, loc, lang))
    return check


# ---- JAAS, nginx -------------------------------------------------------------------------------------------------

def parse_jaas(text):
    """Name { Class Flag (option=value)* ; ... }; ... (sun.security.provider.ConfigFile): {name: {option: value}}."""
    spec = [("ws", r"\s+"), ("comment", r"//[^\n]*|/\*.*?\*/"), ("str", r'"(?:[^"\\]|\\.)*"'),
            ("word", r"[\w.$-]+"), ("op", r"[{};=]")]
    t = _Tokens(text, spec, "JAAS")
    out = {}
    while not t.done():
        name = t.take("word")[1]
        t.take("op", "{")
        opts = {}
        while t.peek()[1] != "}":
            t.take("word")  # the login module class
            if t.take("word")[1] not in ("required", "requisite", "sufficient", "optional"):
                raise GrammarError("JAAS: bad control flag")
            while t.peek()[1] != ";":
                k = t.take("word")[1]
                t.take("op", "=")
                v = t.take()
                if v[0] not in ("str", "word"):
                    raise GrammarError(f"JAAS: bad option value {v[1]!r}")
                opts[k] = v[1][1:-1] if v[0] == "str" else v[1]
            t.take("op", ";")
        t.take("op", "}")
        t.take("op", ";")
        if name in out:
            raise GrammarError(f"JAAS: entry {name} twice")
        out[name] = opts
    return out


def check_jaas(text, rows, block):
    entries = parse_jaas(text)
    _readback(rows, text, lambda loc: _get(entries, loc, "JAAS"))


def parse_nginx(text):
    """The directive tree: [(name, args, children or None)], with nginx's tokenizer (quotes, # comments)."""
    tokens = re.findall(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|#[^\n]*|[{};]|[^\s{};"\'#]+', text)
    stack, cur, args = [], [], []
    for tok in tokens:
        if tok.startswith("#"):
            continue
        if tok == ";":
            if not args:
                raise GrammarError("nginx: empty directive")
            cur.append((args[0], args[1:], None))
            args = []
        elif tok == "{":
            if not args:
                raise GrammarError("nginx: block without a name")
            node = (args[0], args[1:], [])
            cur.append(node)
            stack.append(cur)
            cur, args = node[2], []
        elif tok == "}":
            if args or not stack:
                raise GrammarError("nginx: unbalanced block")
            cur = stack.pop()
        else:
            args.append(tok[1:-1] if tok[0] in "\"'" else tok)
    if args or stack:
        raise GrammarError("nginx: unterminated directive or block")
    return cur


def check_nginx(text, rows, block):
    env = {}
    for name, args, kids in parse_nginx(text):
        if name == "env":
            if len(args) != 1 or kids is not None:
                raise GrammarError("nginx: env takes one argument")
            k, _, v = args[0].partition("=")
            env[k] = v
    _readback(rows, text, lambda loc: _get(env, loc, "nginx env"))


# ---- line formats: systemd, Dockerfile, crontab, haproxy, apache, OpenVPN, shell, sysctl, npmrc ---------------------

def _words(s, what, single=True):
    """Whitespace-separated words with "..." (and '...') quoting, quotes removed."""
    out, i, n = [], 0, len(s)
    while i < n:
        if s[i] in " \t":
            i += 1
            continue
        word = []
        while i < n and s[i] not in " \t":
            if s[i] == '"' or (single and s[i] == "'"):
                j = s.find(s[i], i + 1)
                if j < 0:
                    raise GrammarError(f"{what}: unterminated quote in {s!r}")
                word.append(s[i + 1:j])
                i = j + 1
            else:
                word.append(s[i])
                i += 1
        out.append("".join(word))
    return out


def check_systemd(text, rows, block):
    sections, cur = {}, None
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        while line.endswith("\\") and i + 1 < len(lines):
            i += 1
            line = line[:-1] + " " + lines[i].lstrip()
        i += 1
        s = line.strip()
        if not s or s[0] in "#;":
            continue
        if m := re.fullmatch(r"\[([\w.@-]+)\]", s):
            cur = sections.setdefault(m.group(1), [])
            continue
        m = re.fullmatch(r"([A-Za-z][\w-]*)\s*=\s*(.*)", s)
        if not m or cur is None:
            raise GrammarError(f"systemd: bad line {s!r}")
        cur.append((m.group(1), m.group(2)))
    env = {}
    for k, v in sections.get("Service", []):
        if k == "Environment":
            for assignment in _words(v, "systemd"):
                name, eq, value = assignment.partition("=")
                if not eq or not re.fullmatch(r"[A-Za-z_]\w*", name):
                    raise GrammarError(f"systemd: bad Environment assignment {assignment!r}")
                env[name] = value
    _readback(rows, text, lambda loc: _get(env, loc, "systemd Environment"))


DOCKER = {"FROM", "RUN", "CMD", "LABEL", "EXPOSE", "ENV", "ADD", "COPY", "ENTRYPOINT", "VOLUME", "USER", "WORKDIR", "ARG",
          "ONBUILD", "STOPSIGNAL", "HEALTHCHECK", "SHELL", "MAINTAINER"}


def check_dockerfile(text, rows, block):
    env, lines, i = {}, text.split("\n"), 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        while line.rstrip().endswith("\\") and i < len(lines):
            line = line.rstrip()[:-1] + " " + lines[i].strip()
            i += 1
        instr, _, rest = line.strip().partition(" ")
        if instr.upper() not in DOCKER:
            raise GrammarError(f"Dockerfile: unknown instruction {instr!r}")
        if instr.upper() in ("ENV", "ARG"):
            rest = rest.strip()
            if instr.upper() == "ENV" and not re.match(r"[\w.-]+=", rest):  # legacy ENV key value
                name, _, value = rest.partition(" ")
                env[(instr.upper(), name)] = value.strip()
                continue
            for word in _words(rest, "Dockerfile"):
                name, eq, value = word.partition("=")
                if not re.fullmatch(r"[A-Za-z_][\w.-]*", name) or (instr.upper() == "ENV" and not eq):
                    raise GrammarError(f"Dockerfile: bad {instr} {word!r}")
                env[(instr.upper(), name)] = value
    _readback(rows, text, lambda loc: _get(env, [tuple(loc)], "Dockerfile"))


CRON_ENV = re.compile(r"\s*([A-Za-z_]\w*)\s*=\s*(.*?)\s*")
CRON_JOB = re.compile(r"\s*(@(reboot|yearly|annually|monthly|weekly|daily|midnight|hourly)|(\S+\s+){4}\S+)\s+\S.*")


def check_crontab(text, rows, block):
    env = {}
    for line in text.split("\n"):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if m := CRON_ENV.fullmatch(line):
            v = m.group(2)
            env[m.group(1)] = v[1:-1] if len(v) > 1 and v[0] == v[-1] and v[0] in "\"'" else v
        elif not CRON_JOB.fullmatch(line):
            raise GrammarError(f"crontab: bad line {line!r}")
    _readback(rows, text, lambda loc: _get(env, loc, "crontab"))


HAPROXY_SECTIONS = ("global", "defaults", "frontend", "backend", "listen", "userlist", "peers", "resolvers", "mailers",
                    "program", "http-errors", "ring", "cache")


def check_haproxy(text, rows, block):
    env, section = {}, None
    for line in text.split("\n"):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        words = _words(s, "haproxy")
        if not line[0].isspace():
            if words[0] not in HAPROXY_SECTIONS:
                raise GrammarError(f"haproxy: unknown section {words[0]!r}")
            section = words[0]
            continue
        if section is None:
            raise GrammarError("haproxy: a directive before any section")
        if words[0] in ("setenv", "presetenv"):
            if section != "global" or len(words) != 3:
                raise GrammarError(f"haproxy: bad {words[0]} {s!r}")
            env[words[1]] = words[2]
    _readback(rows, text, lambda loc: _get(env, loc, "haproxy setenv"))


def check_apache(text, rows, block):
    env, stack, lines, i = {}, [], text.split("\n"), 0
    while i < len(lines):
        line = lines[i]
        i += 1
        while line.endswith("\\") and i < len(lines):
            line = line[:-1] + lines[i]
            i += 1
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if m := re.fullmatch(r"</(\w+)>", s):
            if not stack or stack.pop() != m.group(1).lower():
                raise GrammarError(f"apache: unbalanced {s}")
            continue
        if m := re.fullmatch(r"<(\w+)(\s[^>]*)?>", s):
            stack.append(m.group(1).lower())
            continue
        words = _words(s, "apache", single=False)
        if not re.fullmatch(r"[A-Za-z][\w-]*", words[0]):
            raise GrammarError(f"apache: bad directive {s!r}")
        if words[0] == "SetEnv":
            if stack or len(words) != 3:
                raise GrammarError(f"apache: SetEnv must be top level with a name and a value: {s!r}")
            env[words[1]] = words[2]
    if stack:
        raise GrammarError(f"apache: unclosed <{stack[-1]}>")
    _readback(rows, text, lambda loc: _get(env, loc, "apache SetEnv"))


def check_ovpn(text, rows, block):
    env, inline = {}, None
    for line in text.split("\n"):
        s = line.strip()
        if inline:
            if s == f"</{inline}>":
                inline = None
            continue
        if not s or s[0] in "#;":
            continue
        if m := re.fullmatch(r"<([\w-]+)>", s):
            inline = m.group(1)
            continue
        words = _words(s, "ovpn")
        if not re.fullmatch(r"[a-z][\w-]*", words[0]):
            raise GrammarError(f"ovpn: bad directive {s!r}")
        if words[0] in ("setenv", "setenv-safe"):
            if len(words) != 3:
                raise GrammarError(f"ovpn: setenv takes a name and a value: {s!r}")
            env[words[1]] = words[2]
    if inline:
        raise GrammarError(f"ovpn: unclosed <{inline}>")
    _readback(rows, text, lambda loc: _get(env, loc, "ovpn setenv"))


# a double-quoted or bare value may hold a parameter expansion ${X}, ${X:-d}, $X or $(cat /path) (a reference trap)
_SH_EXP = r'\$\{[A-Za-z_]\w*(?::?[-=?+][^{}"`$\\]*)?\}|\$[A-Za-z_]\w*|\$\([^()"`$\\]*\)'
SHELL_EXPORT = re.compile(rf'export ([A-Za-z_]\w*)=("((?:[^"\\$`]|{_SH_EXP})*)"|\'([^\']*)\'|((?:[\w./:+=-]|{_SH_EXP})+))')


def check_shell(text, rows, block):
    if shutil.which("bash"):
        r = subprocess.run(["bash", "-n"], input=text, capture_output=True, text=True)
        if r.returncode:
            raise GrammarError(f"bash -n: {r.stderr.strip()[:160]}")
    env = {}
    for line in text[block[0]:block[1]].split("\n"):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        m = SHELL_EXPORT.fullmatch(s)
        if not m:
            raise GrammarError(f"shell: bad export line {s!r}")
        env[m.group(1)] = next(g for g in m.groups()[2:] if g is not None)
    _readback(rows, text, lambda loc: _get(env, loc, "shell"))


def check_keyvalue(what, line_rx):
    """Every non-comment line is key<sep>value (sysctl-style rabbitmq.conf, .npmrc)."""
    def check(text, rows, block):
        pairs = []
        for line in text.split("\n"):
            s = line.strip()
            if not s or s[0] in "#;":
                continue
            m = re.fullmatch(line_rx, s)
            if not m:
                raise GrammarError(f"{what}: bad line {s!r}")
            pairs.append((m.group(1), m.group(2)))
        _readback(rows, text, _unique_lookup(pairs, what))
    return check


CHECKS = {
    "yaml": check_yaml, "json": check_json, "toml": check_toml, "xml": check_xml, "ini": check_ini,
    "properties": check_properties, "dotenv": check_dotenv, "python": check_python, "jaas": check_jaas,
    "nginx": check_nginx, "systemd": check_systemd, "dockerfile": check_dockerfile, "crontab": check_crontab,
    "haproxy": check_haproxy, "apache": check_apache, "ovpn": check_ovpn, "shell": check_shell,
    "sysctl": check_keyvalue("sysctl", r"([\w.$@-]+)\s*=\s*(\S.*)"),
    "npmrc": check_keyvalue("npmrc", r"([^=\s]+)\s*=\s*(.*)"),
    "hcl": check_braces("hcl", parse_hcl_block), "ruby": check_braces("ruby", parse_ruby_block),
    "groovy": check_braces("groovy", parse_groovy_block), "php": check_braces("php", parse_php_block),
    "logstash": check_braces("logstash", parse_logstash_block),
}
# how each format is checked, for the README and the manifest
METHOD = {fmt: ("structural scan + block grammar" if fmt in ("hcl", "ruby", "groovy", "php", "logstash") else
                "bash -n + export grammar" if fmt == "shell" else "full parse") for fmt in CHECKS}


def check(fmt: str, text: str, rows: list[dict], block):
    """block: the inserted (start, end), or a list of ranges (the block, then the reference block). Rows with a
    "reference" (a reference trap) are also validated where they are: infra_config_reference.validate."""
    if fmt not in CHECKS:
        raise GrammarError(f"no grammar check for {fmt}")
    blocks = Blocks([block] if isinstance(block[0], int) else list(block))
    CHECKS[fmt](text, rows, blocks)
    import infra_config_reference as REF
    for r in rows:
        if r.get("reference"):
            try:
                REF.validate(text, r)
            except REF.ReferenceError as err:
                raise GrammarError(f"reference trap at {r['locator']}: {err}")
