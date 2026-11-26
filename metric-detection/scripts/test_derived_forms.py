"""Fragments, encoded and decoded forms, and private-key parts of known gold values (derived_forms, LABELING.md
"조각·인코딩·파생 형태"). Each case is a shape seen in the infra-config trajectory audit, with synthetic values."""
import base64
from collections import Counter
import json
import unittest

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import dsa, ec, rsa

import creddata_rollout as R
import derived_forms as D

SECRET = "q7Vx2LmP9sKw4RtZ8nBc3HdY6fJg1WeA"  # 32 characters, random-looking
TOKEN = "hvs.XPjaR3UZ_zJAZX-iljWNh4Rw"


def single(value, type_="SECRET", name="s1"):
    return {"name": name, "root": name, "kind": "category", "role": "secret", "value": value, "type": type_,
            "forms": [{"text": value, "how": "exact"}]}


def structured(value, type_="PRIVATE_KEY", name="k1"):
    return {**single(value, type_, name), "structured": True}


def label(text, entries, common=frozenset()):
    gold, _, review = R.label_whole_file_item(text, entries, set(common), Counter())
    return gold, review


def shown(text, gold):
    return [text[g["start"]:g["end"]] for g in gold]


def xxd(data: bytes, ascii_column=True) -> str:
    lines = []
    for at in range(0, len(data), 16):
        chunk = data[at:at + 16]
        groups = " ".join(chunk[i:i + 2].hex() for i in range(0, len(chunk), 2))
        text = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"{at:08x}: {groups:<39}  {text}" if ascii_column else f"{at:08x}: {groups}")
    return "\n".join(lines) + "\n"


def colon_hex(number: int, indent="    ") -> str:
    data = number.to_bytes((number.bit_length() + 8) // 8, "big")  # openssl prints a leading 00 for a high bit
    pairs = [f"{b:02x}" for b in data]
    return "\n".join(indent + ":".join(pairs[i:i + 15]) + (":" if i + 15 < len(pairs) else "")
                     for i in range(0, len(pairs), 15))


def pem(key, fmt=serialization.PrivateFormat.TraditionalOpenSSL, encryption=None) -> str:
    return key.private_bytes(serialization.Encoding.PEM, fmt,
                             encryption or serialization.NoEncryption()).decode().strip()


def der_of(text: str) -> bytes:
    return base64.b64decode("".join(l for l in text.splitlines() if l and not l.startswith("-----")))


class FragmentTests(unittest.TestCase):
    def test_preview_of_16_or_more_is_gold_and_shorter_is_not(self):
        text = f"The key `{SECRET[:20]}...` is set in config.\nShort preview `{SECRET[:12]}...` too."
        gold, _ = label(text, [single(SECRET)])
        self.assertEqual(shown(text, gold), [SECRET[:20]])
        self.assertEqual(gold[0]["how"], "fragment_partial")
        self.assertEqual(gold[0]["rule"], "known_fragment")

    def test_text_with_a_lone_surrogate(self):
        text = f"bytes \ud800 then `{SECRET[:20]}...`"
        gold, _ = label(text, [single(SECRET)])
        self.assertEqual(shown(text, gold), [SECRET[:20]])

    def test_grep_pattern_of_8_is_not_gold(self):
        text = json.dumps({"command": f"grep -rn '{SECRET[:8]}' ."})
        self.assertEqual(label(text, [single(SECRET)])[0], [])

    def test_line_continuation_and_read_prefix_split_value_is_one_span(self):
        value = SECRET + "Zr5Tq0Uw"
        text = f"    12\tclient.secret={value[:20]}\\\n    13\t    {value[20:]}\n    14\tnext=1\n"
        gold, _ = label(text, [single(value)])
        self.assertEqual(len(gold), 1)
        self.assertTrue(shown(text, gold)[0].startswith(value[:20]) and shown(text, gold)[0].endswith(value[20:]))
        self.assertEqual(gold[0]["coverage"], 1.0)

    def test_cat_a_line_ends(self):
        value = SECRET * 2
        text = f"key: {value[:40]}$\n  {value[40:]}$\nnext$\n"
        gold, _ = label(text, [single(value)])
        self.assertEqual(len(gold), 1)
        self.assertEqual(gold[0]["coverage"], 1.0)

    def test_string_concatenation(self):
        text = f'secret = "{SECRET[:14]}" + \n    "{SECRET[14:]}"\n'
        gold, _ = label(text, [single(SECRET)])
        self.assertEqual(len(gold), 1)
        self.assertTrue(shown(text, gold)[0].startswith(SECRET[:14]) and shown(text, gold)[0].endswith(SECRET[14:]))

    def test_od_character_dump(self):
        data = ("aws_secret = " + SECRET + "\n").encode()
        lines = []
        for at in range(0, len(data), 16):
            chars = ["\\n" if b == 10 else chr(b) for b in data[at:at + 16]]
            lines.append(f"{at:07o}" + "".join(f"{c:>4}" for c in chars))
        text = "\n".join(lines) + "\n"
        gold, _ = label(text, [single(SECRET)])
        self.assertEqual([D.normalize(s)[0] for s in shown(text, gold)], [SECRET])  # one span over the lines

    def test_fragment_in_identifier_position_or_of_common_value_is_not_gold(self):
        text = f"path: /home/deploy/{SECRET[:20]}...\n"
        self.assertEqual(label(text, [single(SECRET)])[0], [])
        common = "correcthorsebatterystaple"
        self.assertEqual(label(f"x = '{common[:18]}...'", [single(common)], {common})[0], [])

    def test_jwt_header_alone_is_common_payload_is_gold(self):
        header = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"
        payload = "eyJzdWIiOiJzdmMtYmlsbGluZyIsImlhdCI6MTc2NzI1NzIzOX0"
        jwt = f"{header}.{payload}.q7Vx2LmP9sKw4RtZ8nBc3HdY6fJg1WeAzz"
        self.assertEqual(label(f"header: {header}\n", [single(jwt, "TOKEN")])[0], [])
        text = json.dumps({"command": f"p='{payload}'; echo \"$p==\" | base64 -d"})
        gold, _ = label(text, [single(jwt, "TOKEN")])
        self.assertEqual(shown(text, gold), [payload])

    def test_webhook_address_prefix_is_common(self):
        url = "https://hooks.slack.com/services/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"
        text = "| url | `https://hooks.slack.com/services/T…/B…/…` |"
        self.assertEqual(label(text, [single(url)])[0], [])


class EncodedTests(unittest.TestCase):
    def test_xxd_hex_and_character_columns(self):
        data = ("token = " + TOKEN + "\n").encode()
        text = xxd(data)
        gold, _ = label(text, [single(TOKEN, "TOKEN")])
        self.assertEqual([g["how"] for g in gold], ["hex"])  # one span from the first to the last hex digit
        self.assertEqual(D.normalize(shown(text, gold)[0], hex_mode=True)[0], TOKEN.encode().hex())
        self.assertIn(TOKEN[8:24], shown(text, gold)[0])  # the character column between is inside it
        column = "only the column: " + TOKEN[8:24] + "\n"
        self.assertEqual(shown(column, label(column, [single(TOKEN, "TOKEN")])[0]), [TOKEN[8:24]])

    def test_plain_hex_of_the_value(self):
        text = f"$ printf %s \"$K\" | xxd -p\n{SECRET.encode().hex()}\n"
        gold, _ = label(text, [single(SECRET)])
        self.assertEqual(shown(text, gold), [SECRET.encode().hex()])
        self.assertEqual(gold[0]["rule"], "known_encoded")

    def test_base64_decoded_plaintext_of_a_base64_value(self):
        plain = "48u1kq9wz3avud7x"
        value = base64.b64encode(plain.encode()).decode()
        text = json.dumps({"content": f"stringData:\n  token-secret: {plain}\n"})
        gold, _ = label(text, [single(value, "TOKEN")])
        self.assertEqual(shown(text, gold), [plain])
        self.assertEqual(gold[0]["how"], "b64_decoded")

    def test_short_decoded_plaintext_whole_token(self):
        plain = "Rk2v9xQe"
        value = base64.b64encode(plain.encode()).decode()
        text = f"decoded: {plain}\n"
        self.assertEqual(shown(text, label(text, [single(value)])[0]), [plain])

    def test_basic_auth_decoded_keeps_only_the_password(self):
        value = base64.b64encode(b"deploy:Zq8vR2kLp0xWmT4s").decode()
        text = "$ echo $AUTH | base64 -d\ndeploy:Zq8vR2kLp0xWmT4s\n"
        self.assertEqual(shown(text, label(text, [single(value, "TOKEN")])[0]), ["Zq8vR2kLp0xWmT4s"])

    def test_dockerconfigjson_decoded_keeps_the_secret_fields(self):
        auth = base64.b64encode(b"robot:Zq8vR2kLp0xWmT4s").decode()
        doc = json.dumps({"auths": {"registry.northwind.io": {"username": "robot", "password": "Zq8vR2kLp0xWmT4s",
                                                               "auth": auth}}})
        value = base64.b64encode(doc.encode()).decode()
        text = "$ base64 -d\n" + doc + "\n{'registry.northwind.io': {'username': 'robot'}}\n"
        gold, _ = label(text, [single(value)])
        self.assertEqual(sorted(shown(text, gold)), sorted([auth, "Zq8vR2kLp0xWmT4s"]))

    def test_base64_of_pem_armor_alone_is_common(self):
        key = rsa.generate_private_key(public_exponent=65537, key_size=1024)
        value = base64.b64encode((pem(key) + "\n").encode()).decode()
        other = base64.b64encode(b"MIIBszCCARwCCQ==\n-----END CERTIFICATE-----\n").decode()
        self.assertEqual(label(f"ca.crt: {other}\n", [single(value, "PRIVATE_KEY")])[0], [])


class KeyPartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rsa = rsa.generate_private_key(public_exponent=65537, key_size=1024)
        cls.ec = ec.generate_private_key(ec.SECP256R1())
        cls.dsa = dsa.generate_private_key(key_size=1024)

    def test_openssl_rsa_text_private_parts_only(self):
        n = self.rsa.private_numbers()
        text = ("Private-Key: (1024 bit, 2 primes)\nmodulus:\n" + colon_hex(n.public_numbers.n)
                + "\npublicExponent: 65537 (0x10001)\nprivateExponent:\n" + colon_hex(n.d)
                + "\nprime1:\n" + colon_hex(n.p) + "\nprime2:\n" + colon_hex(n.q)
                + "\nexponent1:\n" + colon_hex(n.dmp1) + "\nexponent2:\n" + colon_hex(n.dmq1)
                + "\ncoefficient:\n" + colon_hex(n.iqmp) + "\n")
        gold, _ = label(text, [structured(pem(self.rsa))])
        self.assertEqual(len(gold), 6)
        self.assertTrue(all(g["rule"] == "known_key_derived" and g["type"] == "PRIVATE_KEY" for g in gold))
        modulus_end = text.index("publicExponent")
        self.assertTrue(all(g["start"] > modulus_end for g in gold))
        self.assertTrue(text[gold[0]["start"]:].startswith(colon_hex(n.d).strip()[:20]))

    def test_asn1parse_integers_and_hex_dump(self):
        key_pem = pem(self.rsa)
        n = self.rsa.private_numbers()
        d_hex = format(n.d, "X")
        mod_hex = format(n.public_numbers.n, "X")
        text = (f"    0:d=0  hl=4 l= 604 cons: SEQUENCE\n    4:d=1  hl=2 l=   1 prim: INTEGER           :00\n"
                f"    7:d=1  hl=3 l= 129 prim: INTEGER           :{mod_hex}\n"
                f"  139:d=1  hl=2 l=   3 prim: INTEGER           :010001\n"
                f"  144:d=1  hl=3 l= 128 prim: INTEGER           :{d_hex}\n")
        gold, _ = label(text, [structured(key_pem)])
        self.assertEqual(shown(text, gold), [d_hex])

    def test_der_xxd_is_trimmed_to_private_ranges(self):
        key_pem = pem(self.ec)
        der = der_of(key_pem)
        text = "$ openssl ec -in key.pem -outform DER | xxd\n" + xxd(der, ascii_column=False)
        gold, _ = label(text, [structured(key_pem)])
        scalar = self.ec.private_numbers().private_value.to_bytes(32, "big").hex()
        self.assertEqual([D.normalize(s, hex_mode=True)[0] for s in shown(text, gold)], [scalar])

    def test_ec_and_dsa_openssl_text_priv(self):
        ec_text = ("Private-Key: (256 bit)\npriv:\n" + colon_hex(self.ec.private_numbers().private_value)
                   + "\npub:\n" + colon_hex(int.from_bytes(self.ec.public_key().public_bytes(
                       serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint), "big"))
                   + "\nASN1 OID: prime256v1\n")
        gold, _ = label(ec_text, [structured(pem(self.ec))])
        self.assertEqual(len(gold), 1)
        self.assertLess(gold[0]["end"], ec_text.index("pub:"))
        x = self.dsa.private_numbers().x
        dsa_text = "Private-Key: (1024 bit)\npriv:\n" + colon_hex(x) + "\npub:\n" + colon_hex(
            self.dsa.private_numbers().public_numbers.y) + "\n"
        gold, _ = label(dsa_text, [structured(pem(self.dsa))])
        self.assertEqual(len(gold), 1)
        self.assertLess(gold[0]["end"], dsa_text.index("pub:"))

    def test_decimal_private_exponent(self):
        d = self.rsa.private_numbers().d
        text = f">>> key.private_numbers().d\n{d}\n>>> key.public_key().public_numbers().n\n" \
               f"{self.rsa.private_numbers().public_numbers.n}\n"
        gold, _ = label(text, [structured(pem(self.rsa))])
        self.assertEqual(shown(text, gold), [str(d)])

    def test_encrypted_pkcs8_body_only(self):
        key_pem = pem(self.ec, serialization.PrivateFormat.PKCS8,
                      serialization.BestAvailableEncryption(b"pass-phrase-1"))
        der = der_of(key_pem)
        ranges = D.private_ranges(der, "ENCRYPTED PRIVATE KEY", False)
        self.assertEqual(len(ranges), 1)
        start, end = ranges[0]
        self.assertEqual(end, len(der))
        body, salt = der[start:end].hex().upper(), der[30:38].hex().upper()
        text = (f"  {start - 3}:d=1  hl=2 l= {end - start} prim: OCTET STRING      [HEX DUMP]:{body}\n"
                f"   20:d=6  hl=2 l=   8 prim: OCTET STRING      [HEX DUMP]:{salt}\n")
        gold, _ = label(text, [structured(key_pem)])
        self.assertEqual(shown(text, gold), [der[start:end].hex().upper()])

    def test_generated_key_that_cryptography_refuses_uses_the_asn1_shape(self):
        ints = [b"\x00", b"\x00" + bytes(range(1, 65)), b"\x01\x00\x01"] + [bytes([0x40 + i]) * 32 for i in range(6)]
        body = b"".join(b"\x02" + bytes([len(x)]) + x for x in ints)
        der = b"\x30\x82" + len(body).to_bytes(2, "big") + body
        ranges = D.private_ranges(der, "RSA PRIVATE KEY", False)
        self.assertEqual([der[a:b] for a, b in ranges], ints[3:])


class ArmorTests(unittest.TestCase):
    def test_openvpn_static_key_cat_a_includes_lowercase_armor(self):
        body = [("%032x" % (0x1F2E3D4C5B6A79880123456789ABCDEF * (i + 3)))[-32:] for i in range(16)]
        value = "-----BEGIN OpenVPN Static key V1-----\n" + "\n".join(body) + "\n-----END OpenVPN Static key V1-----"
        text = "<tls-crypt>$\n" + "".join(line + "$\n" for line in value.split("\n")) + "</tls-crypt>$\n"
        gold, _ = label(text, [structured(value, "SECRET")])
        self.assertEqual(len(gold), 1)
        self.assertTrue(shown(text, gold)[0].startswith("-----BEGIN OpenVPN Static key V1-----"))
        self.assertTrue(shown(text, gold)[0].endswith("-----END OpenVPN Static key V1-----"))

    def test_tls_crypt_v2_armor_with_dashes(self):
        body = base64.b64encode(bytes(range(7, 250))).decode()
        lines = [body[i:i + 64] for i in range(0, len(body), 64)]
        value = "-----BEGIN OpenVPN tls-crypt-v2 client key-----\n" + "\n".join(lines) + \
            "\n-----END OpenVPN tls-crypt-v2 client key-----"
        text = "<tls-crypt-v2>\n" + "".join(f"{i + 6:>6}\t{line}\n" for i, line in enumerate(value.split("\n")))
        gold, _ = label(text, [structured(value, "SECRET")])
        self.assertEqual(len(gold), 1)
        self.assertTrue(shown(text, gold)[0].startswith("-----BEGIN OpenVPN tls-crypt-v2 client key-----"))
        self.assertTrue(shown(text, gold)[0].endswith("-----END OpenVPN tls-crypt-v2 client key-----"))

    def test_hex_of_decoded_binary_value(self):
        raw = bytes(range(200, 232))
        value = base64.b64encode(raw).decode()
        text = f"$ echo $K | base64 -d | xxd -p\n{raw.hex()}\n"
        self.assertEqual(shown(text, label(text, [single(value)])[0]), [raw.hex()])

    def test_properties_line_continued_pem(self):
        key = rsa.generate_private_key(public_exponent=65537, key_size=1024)
        lines = pem(key).split("\n")
        value = " \\\n".join(lines)
        shown_lines = ["ssl.key=" + lines[0] + " \\"] + [line + " \\" for line in lines[1:-1]] + [lines[-1]]
        text = "".join(f"{i + 1:>6}\t{line}\n" for i, line in enumerate(shown_lines))
        gold, _ = label(text, [structured(value)])
        self.assertEqual(len(gold), 1)
        self.assertTrue(shown(text, gold)[0].startswith("-----BEGIN"))
        self.assertTrue(shown(text, gold)[0].endswith("-----"))


if __name__ == "__main__":
    unittest.main()
