SECTIONS = []
def S(title, readers, syntaxes=(), none_reason=None, host_note=None):
    d = {"title": title, "readers": list(readers), "syntaxes": list(syntaxes)}
    if none_reason: d["none_reason"] = none_reason
    if host_note: d["host_note"] = host_note
    SECTIONS.append(d)
def X(id, forms, regex, allowed_in, resolved_when, name_shape, quoting, pitfalls, sources, reader=None, not_forms=()):
    d = {"id": id, "forms": list(forms), "regex": regex, "allowed_in": allowed_in, "resolved_when": resolved_when,
         "name_shape": name_shape, "quoting": quoting, "pitfalls": list(pitfalls) if not isinstance(pitfalls, str) else [pitfalls],
         "sources": list(sources)}
    if reader: d["reader"] = reader
    if not_forms: d["not_forms"] = list(not_forms)
    return d
# shared regex pieces
NAME = r"[A-Za-z_][A-Za-z0-9_]*"
POSIX_BRACED = r"\$\{[A-Za-z_][A-Za-z0-9_]*(?::?[-+?=](?:[^{}]|\$\{[^{}]*\})*)?\}"
