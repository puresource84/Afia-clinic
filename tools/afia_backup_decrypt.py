"""Turn an encrypted Afia backup (.zip.enc) back into the .zip that Odoo's
Restore Database screen takes.

    python afia_backup_decrypt.py <backup.zip.enc> [output.zip]

The password is asked for on screen and never echoed or stored. Needs
Python 3 and the 'cryptography' package, which every Odoo install has.
"""
import getpass
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CRYPTO = os.path.join(HERE, '..', 'modules', 'afia_clinic_ops', 'models', 'backup_crypto.py')


def _load():
    spec = importlib.util.spec_from_file_location('afia_backup_crypto', CRYPTO)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(argv):
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    src = argv[1]
    dst = argv[2] if len(argv) == 3 else (src[:-4] if src.endswith('.enc') else src + '.zip')
    if os.path.exists(dst):
        print('%s already exists; give another output name.' % dst)
        return 1
    crypto = _load()
    password = getpass.getpass('Backup password: ')
    try:
        crypto.decrypt_file(src, dst, password)
    except crypto.BackupDecryptError as exc:
        print('Could not open the backup: %s' % exc)
        return 1
    print('Done: %s' % dst)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
