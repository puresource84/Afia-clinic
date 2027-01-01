#!/usr/bin/env python3
"""ITCS-only: make Afia licence keys.

Two kinds (Manhel, 2 Jan 2027):

  date        ITCS sets the last paid day.
              python3 tools/afia_license_keys.py date AFIA-ALNOOR 2027-12-31

  activation  The key carries only a length. The clinic enters it when it
              wants the paid period to start (Configuration > Activate
              Subscription Key). Each key works once.
              python3 tools/afia_license_keys.py activation AFIA-ALNOOR 12M
              python3 tools/afia_license_keys.py activation AFIA-ALNOOR 30D --count 3

The secret is never in this repository. Point the tool at your private
secret_config.py (the same file the clinic server uses):
  --secret-file D:/ITCS/private/secret_config.py
or set AFIA_LICENSE_SECRET_FILE. The default is the module's own
secret_config.py next to this repo, which exists only on ITCS machines.

Check a key without applying it:
  python3 tools/afia_license_keys.py check AFIA-XXXX-...
"""
import argparse
import ast
import importlib.util
import os
import sys
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MODULE_DIR = REPO / "modules" / "itcs_license_manager"


def _load_codes():
    spec = importlib.util.spec_from_file_location("afia_license_codes", MODULE_DIR / "license_codes.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _read_secret(path):
    """Read LICENSE_SECRET from a secret_config.py without running it."""
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "LICENSE_SECRET" for t in node.targets):
            value = ast.literal_eval(node.value)
            return value.encode() if isinstance(value, str) else value
    raise SystemExit(f"No LICENSE_SECRET found in {path}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Make or check Afia licence keys (ITCS only).")
    ap.add_argument("--secret-file", default=os.environ.get("AFIA_LICENSE_SECRET_FILE",
                                                         str(MODULE_DIR / "secret_config.py")))
    sub = ap.add_subparsers(dest="kind", required=True)
    d = sub.add_parser("date", help="key with a fixed last paid day")
    d.add_argument("clinic_code")
    d.add_argument("expiry", help="last paid day, YYYY-MM-DD")
    a = sub.add_parser("activation", help="key with a length; starts when the clinic enters it")
    a.add_argument("clinic_code")
    a.add_argument("length", help="e.g. 1M, 6M, 12M or 30D")
    a.add_argument("--count", type=int, default=1, help="how many separate keys to make")
    c = sub.add_parser("check", help="verify a key and show what it holds")
    c.add_argument("key")
    args = ap.parse_args(argv)

    if not Path(args.secret_file).is_file():
        raise SystemExit(f"Secret file not found: {args.secret_file}")
    secret = _read_secret(args.secret_file)
    if secret == b"CONTACT-ITCS-FOR-YOUR-REAL-SECRET":
        raise SystemExit("That is the example secret, not the real one.")
    codes = _load_codes()

    if args.kind == "date":
        expiry = datetime.strptime(args.expiry, "%Y-%m-%d").date()
        print(codes.make_date_key(secret, args.clinic_code, expiry))
    elif args.kind == "activation":
        codes.parse_length(args.length)
        for _ in range(max(1, args.count)):
            print(codes.make_activation_key(secret, args.clinic_code, args.length))
    else:
        try:
            info = codes.decode(secret, args.key)
        except ValueError as e:
            raise SystemExit(f"Not valid: {e}")
        for k, v in info.items():
            print(f"{k}: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
