"""Afia licence keys: encode and decode, with no Odoo imports.

Shared by the Odoo module (models/itcs_license.py) and the ITCS key
generator (tools/afia_license_keys.py), so the two can never drift apart.

Two kinds of key, both signed with the ITCS secret and bound to one clinic
code (Manhel, 2 Jan 2027: "let's make it both options"):

1. Fixed-date key, as before. ITCS sets the last paid day.
   payload: "<clinic_code>|YYYYMMDD"

2. Activation key. It carries only a length. The paid period starts on the
   day the clinic enters it (or the day after a paid period that is still
   running), so ITCS can hand it over in advance and the clinic chooses when
   to start. Each key works once: the nonce is stored when it is applied.
   payload: "K|<clinic_code>|<length>|<nonce>", length like 12M or 30D

Format on paper: AFIA- then base32 of payload + 6-byte HMAC-SHA256
signature, in groups of four. Old fixed-date keys stay valid unchanged.
"""
import base64
import hashlib
import hmac
import re
import secrets
from datetime import date, datetime

PREFIX = "AFIA-"
SIG_BYTES = 6
_LENGTH_RE = re.compile(r"^([1-9][0-9]{0,2})([MD])$")
_MAX_MONTHS = 36
_MAX_DAYS = 366


def sign(secret, payload):
    if isinstance(payload, str):
        payload = payload.encode()
    return hmac.new(secret, payload, hashlib.sha256).digest()[:SIG_BYTES]


def _wrap(secret, payload):
    raw = base64.b32encode(payload.encode() + sign(secret, payload)).decode().rstrip("=")
    return PREFIX + "-".join(raw[i:i + 4] for i in range(0, len(raw), 4))


def parse_length(length):
    """'12M' -> (12, 'M'); '30D' -> (30, 'D'). ValueError otherwise."""
    m = _LENGTH_RE.match((length or "").strip().upper())
    if not m:
        raise ValueError("Bad length: use months like 1M, 6M, 12M or days like 30D.")
    count, unit = int(m.group(1)), m.group(2)
    if unit == "M" and count > _MAX_MONTHS or unit == "D" and count > _MAX_DAYS:
        raise ValueError("Length too long for one key.")
    return count, unit


def make_date_key(secret, clinic_code, expiry):
    if "|" in clinic_code:
        raise ValueError("Clinic code cannot contain '|'.")
    if isinstance(expiry, date):
        expiry = expiry.strftime("%Y%m%d")
    datetime.strptime(expiry, "%Y%m%d")
    return _wrap(secret, f"{clinic_code}|{expiry}")


def make_activation_key(secret, clinic_code, length, nonce=None):
    if "|" in clinic_code:
        raise ValueError("Clinic code cannot contain '|'.")
    count, unit = parse_length(length)
    nonce = (nonce or secrets.token_hex(4)).upper()
    return _wrap(secret, f"K|{clinic_code}|{count}{unit}|{nonce}")


def decode(secret, code):
    """Verify a key. Returns a dict:
    {'type': 'date', 'clinic_code', 'expiry': date}
    {'type': 'activation', 'clinic_code', 'count', 'unit', 'nonce'}
    Raises ValueError with a readable reason."""
    raw = (code or "").strip().upper()
    if raw.startswith(PREFIX):
        raw = raw[len(PREFIX):]
    raw = raw.replace("-", "").replace(" ", "")
    padded = raw + ("=" * ((8 - len(raw) % 8) % 8))
    try:
        decoded = base64.b32decode(padded)
    except Exception:
        raise ValueError("Malformed code (not valid AFIA license format).")
    if len(decoded) < SIG_BYTES + 1:
        raise ValueError("Malformed code (too short).")

    payload, sig = decoded[:-SIG_BYTES], decoded[-SIG_BYTES:]
    if not hmac.compare_digest(sig, sign(secret, payload)):
        raise ValueError("Invalid code — signature does not match. This code "
                         "was not issued by ITCS, or has been altered.")
    try:
        parts = payload.decode().split("|")
    except Exception:
        raise ValueError("Malformed code (bad payload).")

    if len(parts) == 2:
        clinic_code, expiry_str = parts
        try:
            expiry = datetime.strptime(expiry_str, "%Y%m%d").date()
        except Exception:
            raise ValueError("Malformed code (bad date).")
        return {"type": "date", "clinic_code": clinic_code, "expiry": expiry}

    if len(parts) == 4 and parts[0] == "K":
        _k, clinic_code, length, nonce = parts
        count, unit = parse_length(length)
        if not nonce:
            raise ValueError("Malformed code (no key number).")
        return {"type": "activation", "clinic_code": clinic_code,
                "count": count, "unit": unit, "nonce": nonce}

    raise ValueError("Malformed code (bad payload).")
