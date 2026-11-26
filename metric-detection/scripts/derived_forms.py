"""Occurrences of a known gold value in forms the exact and key-stream searches do not find (LABELING.md "조각·인코딩·
파생 형태"): a fragment of at least MIN consecutive characters of the value once layout noise is removed, an encoded
or decoded form of the value or of such a fragment, and the private parts of a private key shown as DER hex, an
`openssl asn1parse`/`-text` dump or a decimal integer.

Every candidate is judged like another occurrence of the value (label_rules.judge_occurrence): never in an excluded
or identifier position. A fragment that is only the public structure of its format (PEM armor and header lines, the
DER headers and OIDs of a key, the SSH wire header of an OpenSSH key, a JWT's JOSE header) is common and is not gold.

The search: every text is normalized twice with an offset map (NOISE_TEXT for characters, NOISE_HEX for hex digits,
lowercased); every target string (normalized the same way) is cut into K-grams, and a vectorized rolling hash of the
text finds the places where a K-gram of a target starts. Each hit is extended to the longest common run.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import html
import re
from urllib.parse import quote

import numpy as np

import label_rules as L

MIN = 16  # characters of a fragment, counted in the form it is shown in (hex digits for hex)
K = MIN
GAP = 200  # characters between a key stream's end and its armor line
RULE_FRAGMENT, RULE_ENCODED, RULE_KEY = "known_fragment", "known_encoded", "known_key_derived"

# Layout noise. Line continuations, escaped and real line breaks, Read/cat -n prefixes, dump offsets, cat -A line
# ends, whitespace (dumps, wrapping, indentation), string-concatenation quotes and operators, backslashes.
_LINE = r"(?:^|(?<=\n))"
_COMMON_NOISE = (rf"\x1b\[[0-9;?]*[A-Za-z]|{_LINE}[ \t]*\d+(?:\t|→)|\\\r?\n|\\+[nrt]"
                 rf"|[​-‍⁠﻿]")
NOISE_TEXT = re.compile(
    rf"(?P<dec>\\u[0-9a-fA-F]{{4}}|\\x[0-9a-fA-F]{{2}}|&(?:#\d{{1,6}}|#x[0-9a-fA-F]{{1,6}}|amp|lt|gt|quot|apos);|\\/)"
    rf"|{_COMMON_NOISE}|{_LINE}(?:[0-9a-f]{{8}}:|[0-7]{{7}})(?=[ \t])|\$(?=\r?\n|$)|\s+|[\"'`+,\\]")
NOISE_HEX = re.compile(
    rf"{_COMMON_NOISE}|{_LINE}(?:[0-9a-fA-F]{{8}}:?|[0-7]{{7}})(?=[ \t])"
    r"|(?<=[0-9a-fA-F]) {2,}[^\n]{1,16}(?=\n|$)|\|[^\n|]{1,16}\|(?=\n|$)"  # xxd and hexdump -C character columns
    r"|\\x|0x|[\s:,\"'`\\]+")


def _decode(token: str) -> str:
    if token == "\\/":
        return "/"
    if token.startswith(("\\u", "\\x")):
        return chr(int(token[2:], 16))
    return html.unescape(token)


def normalize(text: str, hex_mode: bool = False) -> tuple[str, list[int], list[int]]:
    """(normalized text, start and end offset in text of each normalized character)."""
    pattern = NOISE_HEX if hex_mode else NOISE_TEXT
    parts, starts, ends, cursor = [], [], [], 0
    for m in pattern.finditer(text):
        a, b = m.span()
        if a > cursor:
            parts.append(text[cursor:a])
            starts.extend(range(cursor, a))
            ends.extend(range(cursor + 1, a + 1))
        if not hex_mode and m.lastgroup == "dec":
            parts.append(_decode(m.group()))
            starts.append(a)
            ends.append(b)
        cursor = b
    if cursor < len(text):
        parts.append(text[cursor:])
        starts.extend(range(cursor, len(text)))
        ends.extend(range(cursor + 1, len(text) + 1))
    out = "".join(parts)
    return (out.lower() if hex_mode else out), starts, ends


# ---- structure of keys: which bytes are public format, which are private ------------------------------------------

ARMOR_LINE = re.compile(r"-----(?:BEGIN|END) [A-Za-z0-9][A-Za-z0-9 -]*?-----")
PEM_BLOCK = re.compile(r"-----BEGIN ([A-Za-z0-9][A-Za-z0-9 -]*?)-----(.*?)-----END \1-----", re.S)
URL_PREFIX = re.compile(r"[a-z][a-z0-9+.-]*://[^/?#\s]*/(?:[A-Za-z]+/)*")
LINE_BREAK = re.compile(r"[ \t]*\\\r?\n|\r?\n|\\r\\n|\\n")  # also a line continuation (Java properties)
JWT = re.compile(r"^eyJ[\w-]*\.(?=eyJ|[\w-]+\.)")


def tlvs(der: bytes, start: int = 0, end: int | None = None, depth: int = 0, lenient: bool = True):
    """(tag, header start, content start, content end, nested) of every DER element, depth first. An OCTET STRING
    whose content is itself one DER SEQUENCE or OCTET STRING (PKCS#8 privateKey) is walked into."""
    end = len(der) if end is None else end
    i = start
    while i < end:
        if i + 2 > end:
            raise ValueError("truncated DER")
        tag, length, j = der[i], der[i + 1], i + 2
        if length & 0x80:
            n = length & 0x7F
            if not 0 < n <= 4 or j + n > end:
                raise ValueError("bad DER length")
            length, j = int.from_bytes(der[j:j + n], "big"), j + n
        if j + length > end:
            if not lenient:
                raise ValueError("DER element runs past its parent")
            length = end - j  # a generated key whose lengths are too long: read what is there
        nested = None
        if tag & 0x20:
            nested = list(tlvs(der, j, j + length, depth + 1, lenient))
        elif tag == 0x04 and depth < 4 and length > 2 and der[j] in (0x30, 0x04):
            try:
                inner = list(tlvs(der, j, j + length, depth + 1, False))
                if inner and inner[0][3] == j + length:
                    nested = inner
            except ValueError:
                pass
        yield tag, i, j, j + length, nested is not None
        if nested:
            yield from nested
        i = j + length


def der_structure(der: bytes) -> list[bool]:
    """Per byte: True where the byte is public format (tag and length bytes, OIDs, NULL, BOOLEAN, small INTEGERs
    such as a version or an iteration count). Contents of other leaves vary from key to key."""
    mask = [False] * len(der)
    try:
        for tag, h, c, e, nested in tlvs(der):
            mask[h:c] = [True] * (c - h)
            if not nested and not tag & 0x20 and (tag in (0x01, 0x05, 0x06) or (tag == 0x02 and e - c <= 2)):
                mask[c:e] = [True] * (e - c)
    except ValueError:
        pass
    return mask


def ssh_structure(blob: bytes) -> list[bool]:
    """Per byte of an openssh-key-v1 blob: the magic, the uint32 lengths and counts, the names (cipher, kdf, key
    type) and the final padding are public format."""
    mask = [False] * len(blob)
    magic = b"openssh-key-v1\x00"
    if not blob.startswith(magic):
        return mask
    mask[:len(magic)] = [True] * len(magic)

    def strings(start, end, nested_at=()):
        i, index = start, 0
        while i + 4 <= end:
            n = int.from_bytes(blob[i:i + 4], "big")
            mask[i:i + 4] = [True] * 4
            if n > end - i - 4:
                return
            body = blob[i + 4:i + 4 + n]
            if 0 < n <= 32 and all(0x21 <= b < 0x7F for b in body):
                mask[i + 4:i + 4 + n] = [True] * n  # ssh-ed25519, none, aes256-ctr, bcrypt
            elif index in nested_at:
                strings(i + 4, i + 4 + n)
            i, index = i + 4 + n, index + 1

    try:
        i = len(magic)
        for _ in range(3):  # ciphername, kdfname, kdfoptions
            n = int.from_bytes(blob[i:i + 4], "big")
            mask[i:i + 4] = [True] * 4
            if n <= 32:
                mask[i + 4:i + 4 + n] = [True] * n
            i += 4 + n
        mask[i:i + 4] = [True] * 4  # number of keys
        strings(i + 4, len(blob), nested_at=(0,))
        pad = len(blob)
        while pad > 0 and blob[pad - 1] == len(blob) - pad + 1 and len(blob) - pad < 16:
            pad -= 1
        mask[pad:] = [True] * (len(blob) - pad)
    except (IndexError, ValueError):
        pass
    return mask


def private_values(der: bytes):
    """(integers, byte strings) that are private in a PKCS#1, SEC1, DSA or PKCS#8 key, by cryptography, or None."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import dsa, ec, rsa
    try:
        key = serialization.load_der_private_key(der, password=None)
    except Exception:  # noqa: BLE001 - an invalid, unsupported or encrypted key has no values
        return None
    if isinstance(key, rsa.RSAPrivateKey):
        n = key.private_numbers()
        return {n.d, n.p, n.q, n.dmp1, n.dmq1, n.iqmp}, set()
    if isinstance(key, dsa.DSAPrivateKey):
        return {key.private_numbers().x}, set()
    if isinstance(key, ec.EllipticCurvePrivateKey):
        value = key.private_numbers().private_value
        return {value}, {value.to_bytes((key.curve.key_size + 7) // 8, "big")}
    try:
        raw = key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                                serialization.NoEncryption())
        return set(), {raw}
    except (ValueError, TypeError):
        return None


def der_tree(der: bytes, start: int = 0, end: int | None = None, depth: int = 0, lenient: bool = True) -> list[tuple]:
    """DER elements as (tag, content start, content end, children or None); an OCTET STRING that wraps one DER
    element (PKCS#8 privateKey) has that element as its child."""
    end = len(der) if end is None else end
    nodes, i = [], start
    for tag, h, c, e, nested in tlvs(der, start, end, depth, lenient):
        if h != i:
            continue  # a descendant: tlvs walks depth first
        children = der_tree(der, c, e, depth + 1, lenient and not nested) if (tag & 0x20 or nested) else None
        nodes.append((tag, c, e, children))
        i = e
    return nodes


def _structural_private(node: tuple) -> list[tuple[int, int]]:
    """Private content ranges of a key by its ASN.1 shape: PKCS#1 RSA (9 INTEGERs: d p q dP dQ qInv), DSA (6
    INTEGERs: x), SEC1 EC (version 1, OCTET STRING scalar), PKCS#8 (the privateKey inside, by shape again: an RSA or
    SEC1 SEQUENCE, a DSA INTEGER, an EdDSA/X25519 OCTET STRING seed), encrypted PKCS#8 (encryptedData)."""
    tag, c, e, kids = node
    if tag != 0x30 or not kids:
        return []
    tags = [k[0] for k in kids]
    if tags == [0x02] * 9:
        return [(k[1], k[2]) for k in kids[3:]]
    if tags == [0x02] * 6:
        return [(kids[5][1], kids[5][2])]
    if len(kids) >= 2 and tags[:2] == [0x02, 0x04] and kids[0][2] - kids[0][1] == 1 and kids[1][3] is None:
        return [(kids[1][1], kids[1][2])]  # SEC1: version 1 (a one-byte INTEGER), then the scalar
    if len(kids) >= 3 and tags[:3] == [0x02, 0x30, 0x04]:
        inner = kids[2][3]
        if not inner:
            return [(kids[2][1], kids[2][2])]
        first = inner[0]
        if first[0] == 0x30:
            return _structural_private(first)
        return [(first[1], first[2])]  # DSA x, or an EdDSA/X25519 seed
    if len(kids) == 2 and tags == [0x30, 0x04]:
        return [(kids[1][1], kids[1][2])]  # EncryptedPrivateKeyInfo
    return []


def _header(der: bytes, i: int) -> tuple[int, int, int]:
    """(tag, content start, declared content end) of the DER element at i."""
    tag, length, j = der[i], der[i + 1], i + 2
    if length & 0x80:
        n = length & 0x7F
        length, j = int.from_bytes(der[j:j + n], "big"), j + n
    return tag, j, j + length


def _encrypted_data(der: bytes) -> list[tuple[int, int]]:
    """EncryptedPrivateKeyInfo: everything after the AlgorithmIdentifier (the salt, iteration count and IV inside
    it are public parameters), without the OCTET STRING header when there is one. Read by headers only, since a
    generated key keeps the algorithm OID and fills the rest with random bytes."""
    try:
        tag, c, _ = _header(der, 0)
        alg, ac, ae = _header(der, c)
        if tag != 0x30 or alg != 0x30 or ae >= len(der):
            return []
        if der[ae] == 0x04:
            _, start, _ = _header(der, ae)
        else:
            start = ae
    except IndexError:
        return []
    return [(start, len(der))] if start < len(der) else []


def private_ranges(der: bytes, label: str, encrypted_headers: bool) -> list[tuple[int, int]]:
    """Byte ranges of the DER that are private: RSA d p q dP dQ qInv, DSA x, the EC scalar, an EdDSA/X25519 seed,
    the encryptedData of an encrypted PKCS#8 key, or all of a legacy encrypted (Proc-Type) body. A key that
    cryptography loads is matched by its private numbers; a generated key that is well-formed DER but not a valid
    key (cryptography refuses it) by its ASN.1 shape."""
    if encrypted_headers:
        return [(0, len(der))]
    if "ENCRYPTED" in label:
        return _encrypted_data(der)
    try:
        elements = list(tlvs(der))
        tree = der_tree(der)
    except ValueError:
        return []
    if not tree or tree[0][2] != len(der):
        return []
    found = private_values(der)
    if found is None:
        return _structural_private(tree[0])
    ints, raws = found
    ranges = []
    for tag, _, c, e, nested in elements:
        if nested or e - c < 1:
            continue
        content = der[c:e]
        if (tag == 0x02 and int.from_bytes(content, "big") in ints) or (tag == 0x04 and content in raws):
            ranges.append((c, e))
    return ranges


def b64_char_mask(byte_mask: list[bool], chars: int) -> list[bool]:
    """Per base64 character: True when every byte its six bits come from is True in byte_mask."""
    out = []
    for c in range(chars):
        first, last = 6 * c // 8, (6 * c + 5) // 8
        out.append(all(byte_mask[b] for b in range(first, min(last, len(byte_mask) - 1) + 1)) if first < len(byte_mask)
                   else True)  # padding
    return out


def _b64decode(text: str) -> bytes | None:
    compact = re.sub(r"\s+", "", text)
    if not re.fullmatch(r"[A-Za-z0-9+/_-]+={0,2}", compact or "!"):
        return None
    alt = b"-_" if re.search(r"[-_]", compact) else None
    try:
        stripped = compact.rstrip("=")
        return base64.b64decode(stripped + "=" * (-len(stripped) % 4), altchars=alt, validate=True)
    except (binascii.Error, ValueError):
        return None


def _printable(data: bytes) -> str | None:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    return text if text and all(ch.isprintable() or ch in "\n\r\t" for ch in text) else None


# ---- targets ----------------------------------------------------------------------------------------------------

class Target:
    """A string to look for, normalized for its mode, with per-character public-format mask (common) or private
    ranges (in target coordinates)."""

    def __init__(self, raw: str, hex_mode: bool, entry: dict, how: str, rule: str,
                 common: list[bool] | None = None, private: list[tuple[int, int]] | None = None,
                 armor: bool = False):
        text, starts, _ = normalize(raw, hex_mode)
        self.text, self.hex_mode, self.entry, self.how, self.rule, self.armor = text, hex_mode, entry, how, rule, armor
        self.common = None if common is None else [common[i] for i in starts]
        self.private = None
        if private is not None:  # raw coordinates to normalized coordinates
            index = {raw_at: i for i, raw_at in enumerate(starts)}
            self.private = [(index[a], index[b - 1] + 1) for a, b in private if a in index and b - 1 in index]


def _hex_mask(mask: list[bool]) -> list[bool]:
    return [m for m in mask for _ in (0, 1)]


def pem_targets(pem: str, entry: dict, how: str) -> list[Target]:
    """The key stream (armor attached when shown), the hex of the PEM text, the DER hex of its private parts and
    their decimal values. The public structure of the key is common."""
    m = PEM_BLOCK.search(pem)
    if not m:
        return []
    label, inner = m.group(1), m.group(2)
    # lines of the PEM text, split at real or escaped (\n written as two characters) line breaks
    lines, at = [], 0
    for sep in [*LINE_BREAK.finditer(pem), None]:
        end = sep.start() if sep else len(pem)
        text = pem[at:end]
        is_body = m.start(2) <= at < m.end(2) and text.strip() and ":" not in text and " " not in text.strip()
        lines.append((at, text, bool(is_body)))
        at = sep.end() if sep else len(pem)
    stream = "".join(text.strip() for _, text, is_body in lines if is_body)
    if len(stream) < MIN:
        return []
    encrypted_headers = bool(re.search(r"Proc-Type:\s*4,\s*ENCRYPTED", inner))
    der = _b64decode(stream) if not re.fullmatch(r"[0-9a-fA-F]+", stream) else None
    if der is None:
        byte_mask = None
    elif der.startswith(b"openssh-key-v1\x00"):
        byte_mask = ssh_structure(der)
    elif encrypted_headers:
        byte_mask = [False] * len(der)
    else:
        byte_mask = der_structure(der)
    stream_mask = b64_char_mask(byte_mask, len(stream)) if byte_mask else [False] * len(stream)
    targets = [Target(stream, False, entry, how + "stream_fragment", RULE_FRAGMENT, stream_mask, armor=True)]
    # The PEM text itself, byte for byte (xxd of the file): armor, header lines and line ends are format.
    text_mask, body_at = [True] * len(pem), 0
    for at, text, is_body in lines:
        if is_body:
            for i, ch in enumerate(text):
                if not ch.isspace():
                    text_mask[at + i] = stream_mask[body_at] if body_at < len(stream_mask) else True
                    body_at += 1
    if all(ord(ch) < 128 for ch in pem):
        targets.append(Target(pem.encode().hex(), True, entry, how + "hex", RULE_ENCODED, _hex_mask(text_mask)))
    if der is not None and not der.startswith(b"openssh-key-v1\x00"):
        ranges = private_ranges(der, label, encrypted_headers)
        if ranges:
            targets.append(Target(der.hex(), True, entry, how + "der_private_hex", RULE_KEY,
                                  private=[(2 * a, 2 * b) for a, b in ranges]))
            for a, b in ranges:
                number = str(int.from_bytes(der[a:b], "big"))
                if len(number) >= MIN and not encrypted_headers and "ENCRYPTED" not in label:
                    targets.append(Target(number, False, entry, how + "der_private_decimal", RULE_KEY))
    return targets


def der_targets(der: bytes, entry: dict, how: str) -> list[Target]:
    ranges = private_ranges(der, "", False)
    out = []
    if ranges:
        out.append(Target(der.hex(), True, entry, how + "der_private_hex", RULE_KEY,
                          private=[(2 * a, 2 * b) for a, b in ranges]))
        for a, b in ranges:
            number = str(int.from_bytes(der[a:b], "big"))
            if len(number) >= MIN:
                out.append(Target(number, False, entry, how + "der_private_decimal", RULE_KEY))
    return out


def format_mask(value: str) -> list[bool]:
    """Per character: True for the public format part of a value (a JWT's JOSE header, a webhook URL's address)."""
    mask = [False] * len(value)
    if JWT.match(value):
        header = value.index(".") + 1
        mask[:header] = [True] * header  # the JOSE header is public metadata, the same in many tokens
    url = URL_PREFIX.match(value)
    if url:
        mask[:url.end()] = [True] * url.end()  # https://hooks.slack.com/services/: the service's public address
    return mask


SECRET_KEY = re.compile(r"(?i)passw|pwd|secret|token|auth|api[_-]?key|private|credential")


def decoded_secrets(plain: str) -> list[str]:
    """The secret in the decoded plaintext of a base64 value: the plaintext itself, the password of `user:password`
    (Basic, dockerconfig auth), or for a JSON document (.dockerconfigjson) the string values under secret-like keys
    and their own decoded passwords, not the registry names and user names around them."""
    import json
    try:
        doc = json.loads(plain)
    except ValueError:
        doc = None
    if isinstance(doc, (dict, list)):
        found = []

        def walk(node, key=""):
            if isinstance(node, dict):
                for k, v in node.items():
                    walk(v, k)
            elif isinstance(node, list):
                for v in node:
                    walk(v, key)
            elif isinstance(node, str) and node and SECRET_KEY.search(key):
                found.append(node)
                inner = _b64decode(node) if len(node) >= 8 else None
                text = _printable(inner) if inner else None
                if text:
                    found.extend(t for t in decoded_secrets(text) if t != node)
        walk(doc)
        return found
    user, colon, password = plain.partition(":")
    if colon and user and password and not re.search(r"\s", plain) and ":" not in password:
        return [password]  # Basic or dockerconfig auth: user:password, the password alone
    return [plain]


def value_targets(entry: dict) -> tuple[list[Target], list[tuple[str, str]]]:
    """(targets, short whole forms) of one gold value. Short whole forms (decoded plaintext or hex shorter than
    MIN) are searched as whole tokens like the value itself."""
    value = entry["value"]
    if PEM_BLOCK.search(value):
        return pem_targets(value, entry, ""), []
    if entry.get("structured"):
        import creddata_rollout as R
        streams = [s for s in R.key_streams(value) if not re.fullmatch(r"[A-Za-z]+(?:-[A-Za-z0-9]+)+", s)]
        return [Target(s, False, entry, "stream_fragment", RULE_FRAGMENT) for s in streams if len(s) >= MIN], []
    targets, short = [], []
    raw = value.encode()
    mask = format_mask(value)
    decoded = _b64decode(value) if len(value) >= 8 else None
    pem = _printable(decoded) if decoded else None
    if decoded and pem and PEM_BLOCK.search(pem):
        # base64 of a PEM text: its armor and the key's public structure are common in base64 too
        pem_mask = []
        for t in pem_targets(pem, entry, "b64_decoded_"):
            targets.append(t)
            if t.how == "b64_decoded_hex" and t.common is not None:
                pem_mask = t.common[::2]
        if len(pem_mask) == len(decoded):
            compact = [i for i, ch in enumerate(value) if not ch.isspace()]
            char_mask = b64_char_mask(pem_mask, len(compact))
            for i, at in enumerate(compact):
                mask[at] = char_mask[i]
    elif decoded and decoded[:1] == b"\x30" and len(decoded) > 64:
        structure = der_structure(decoded)
        compact = [i for i, ch in enumerate(value) if not ch.isspace()]
        for i, flag in enumerate(b64_char_mask(structure, len(compact))):
            mask[compact[i]] = flag
        targets += der_targets(decoded, entry, "b64_decoded_")
    elif decoded and pem and len(pem) >= 4 and pem != value:
        for plain in decoded_secrets(pem):
            (targets.append(Target(plain, False, entry, "b64_decoded", RULE_ENCODED, format_mask(plain)))
             if len(plain) >= MIN else short.append((plain, "b64_decoded")))
    if decoded and not pem and len(decoded) >= 8 and not re.fullmatch(r"[0-9a-fA-F]+", value) \
            and not (decoded[:1] == b"\x30" and len(decoded) > 64):  # a key's DER: only its private parts
        targets.append(Target(decoded.hex(), True, entry, "b64_decoded_bytes_hex", RULE_ENCODED))
    if re.fullmatch(r"(?:[0-9a-fA-F]{2}){8,}", value):
        text = _printable(bytes.fromhex(value))
        if text and len(text) >= 4:
            (targets.append(Target(text, False, entry, "hex_decoded", RULE_ENCODED)) if len(text) >= MIN
             else short.append((text, "hex_decoded")))
    targets.append(Target(value, False, entry, "fragment", RULE_FRAGMENT, mask))
    if all(ord(ch) < 128 for ch in value):
        hexed = raw.hex()
        (targets.append(Target(hexed, True, entry, "hex", RULE_ENCODED, _hex_mask(mask))) if len(hexed) >= MIN
         else short.append((hexed, "hex")))
    for how, form in (("base64", base64.b64encode(raw).decode()),
                      ("base64url", base64.urlsafe_b64encode(raw).decode().rstrip("=")),
                      ("urlencoded", quote(value, safe=""))):
        if form != value and len(form) >= MIN:
            if how == "urlencoded":
                form_mask = [flag for ch, flag in zip(value, mask) for _ in quote(ch, safe="")]
            else:
                form_mask = b64_char_mask([flag for ch, flag in zip(value, mask) for _ in ch.encode()], len(form))
            targets.append(Target(form, False, entry, how, RULE_ENCODED, form_mask))
    return targets, short


# ---- search ---------------------------------------------------------------------------------------------------------

BASE = np.uint64(1099511628211)


def _grams(text: str) -> np.ndarray:
    # surrogatepass: source files can hold lone surrogates; one code per character either way
    codes = np.frombuffer(text.encode("utf-32-le", "surrogatepass"), dtype=np.uint32).astype(np.uint64)
    n = len(codes) - K + 1
    if n <= 0:
        return np.zeros(0, dtype=np.uint64)
    h = np.zeros(n, dtype=np.uint64)
    for k in range(K):
        h = h * BASE + codes[k:k + n]
    return h


class Index:
    """The targets of one session's gold values, by mode, with a K-gram table."""

    def __init__(self, entries: list[dict], common: set[str]):
        self.targets, self.short = [], []
        for entry in entries:
            if entry.get("role", "secret") != "secret" or not entry.get("value") or entry["value"] in common:
                continue
            targets, short = value_targets(entry)
            self.targets += [t for t in targets if len(t.text) >= K]
            self.short += [(entry, form, how) for form, how in short if form]
        self.tables = {}
        for mode in (False, True):
            table: dict[int, list[tuple[int, int]]] = {}
            for ti, target in enumerate(self.targets):
                if target.hex_mode != mode:
                    continue
                for offset, h in enumerate(_grams(target.text).tolist()):
                    table.setdefault(h, []).append((ti, offset))
            self.tables[mode] = (table, np.array(sorted(table), dtype=np.uint64))
        self.exact = {e["name"]: {f["text"] for f in e.get("forms", ())} | {e["value"]} for e in entries}


def _runs(norm: str, index: Index, mode: bool):
    table, keys = index.tables[mode]
    if not len(keys):
        return []
    grams = _grams(norm)
    hits = np.flatnonzero(np.isin(grams, keys))
    runs, covered = [], {}
    for pos in hits.tolist():
        for ti, offset in table[int(grams[pos])]:
            diag = (ti, pos - offset)
            if covered.get(diag, -1) > pos:
                continue
            target = index.targets[ti].text
            if norm[pos:pos + K] != target[offset:offset + K]:
                continue
            ns, ts = pos, offset
            while ns > 0 and ts > 0 and norm[ns - 1] == target[ts - 1]:
                ns, ts = ns - 1, ts - 1
            ne, te = pos + K, offset + K
            while ne < len(norm) and te < len(target) and norm[ne] == target[te]:
                ne, te = ne + 1, te + 1
            covered[diag] = ne
            runs.append((ti, ns, ne, ts, te))
    return runs


REDACTION = dict(L.EXCLUDED_VALUE)["redaction"]


def _judge(text: str, start: int, end: int) -> tuple[bool, str, str | None]:
    """judge_occurrence, except that a cut-off display (dots right after the fragment) does not make the visible
    characters a redaction: the fragment itself is the key material."""
    gold, kind, rule = L.judge_occurrence(text, start, end, False)
    if not gold and kind == "redaction" and not REDACTION.search(text[start:end]):
        dots = 3 if text[end:end + 3] == "..." else 1
        gold, kind, rule = L.judge_occurrence(text[:end] + " " * dots + text[end + dots:], start, end, False)
    return gold, kind, rule


def spans(text: str, index: Index, taken: list[dict], stats=None) -> list[dict]:
    """Gold spans of derived forms in text that do not overlap `taken` (the spans already found)."""
    if not index.targets and not index.short:
        return []
    found = []
    for mode in (False, True):
        if not len(index.tables[mode][1]):
            continue
        norm, starts, ends = normalize(text, mode)
        for ti, ns, ne, ts, te in _runs(norm, index, mode):
            target = index.targets[ti]
            pieces = []
            if target.private is not None:
                for a, b in target.private:
                    lo, hi = max(a, ts), min(b, te)
                    if hi - lo >= MIN:
                        pieces.append((ns + lo - ts, ns + hi - ts, lo, hi))
            else:
                outside = (te - ts) - (sum(target.common[ts:te]) if target.common else 0)
                if outside >= MIN:
                    pieces.append((ns, ne, ts, te))
            for ps, pe, qs, qe in pieces:
                start, end = starts[ps], ends[pe - 1]
                if target.armor:
                    if qs == 0:
                        armor = [m for m in ARMOR_LINE.finditer(text, max(0, start - GAP), start)
                                 if m.group().startswith("-----BEGIN")]
                        start = armor[-1].start() if armor else start
                    if qe == len(target.text):
                        armor = ARMOR_LINE.search(text, end, end + GAP)
                        end = armor.end() if armor and armor.group().startswith("-----END") else end
                found.append((start, end, target, qe - qs, len(target.text)))
    for entry, form, how in index.short:
        for m in L.occurrences(text, form):
            found.append((m.start(), m.end(), _ShortTarget(entry, how), len(form), len(form)))
    out = []
    for start, end, target, length, total in sorted(found, key=lambda f: (f[0], -f[1])):
        start, end = L.normalize_span(text, start, end)
        if end - start < 1 or _overlaps(start, end, taken) or _overlaps(start, end, out):
            if stats is not None and end > start and _overlaps(start, end, taken):
                stats["derived_overlapping_gold"] += 1
            continue
        entry = target.entry
        if text[start:end] in index.exact.get(entry["name"], ()):
            continue  # an exact form: the exact search judged it already
        if target.rule == RULE_FRAGMENT and not entry.get("structured") and "stream" not in target.how \
                and L.is_common(normalize(text[start:end])[0]):
            continue
        gold, kind, _ = _judge(text, start, end)
        if not gold:
            if stats is not None:
                stats["derived_not_gold/" + kind] += 1
            continue
        how = target.how
        if length < total and target.private is None and not how.endswith("_partial"):
            how += "_partial"
        out.append({"entry": entry["name"], "role": "secret", "service": entry.get("kind"),
                    "value_class": "distinct", "value_sha256": hashlib.sha256(entry["value"].encode()).hexdigest()[:16],
                    "start": start, "end": end, "rule": target.rule, "how": how,
                    "coverage": round(length / total, 3), "type": entry["type"], "kind": "known_derived_value"})
        if stats is not None:
            stats["derived/" + target.rule] += 1
    return sorted(out, key=lambda r: r["start"])


class _ShortTarget:
    def __init__(self, entry, how):
        self.entry, self.how, self.rule, self.private = entry, how, RULE_ENCODED, None


def _overlaps(start: int, end: int, rows: list[dict]) -> bool:
    return any(r["start"] < end and start < r["end"] for r in rows)
