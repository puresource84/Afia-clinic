"""Password encryption for Afia backup files (security check 2027-01-02, H2).

A backup zip holds every patient record and X-ray image, so a lost USB
disk or a stolen PC must not hand them over. When a backup password is
set, each backup is written as <name>.zip.enc:

    magic "AFIABK1\\n" | salt (16) | nonce (16) | ciphertext | tag (32)

- key: scrypt(password, salt, n=2**15, r=8, p=1) -> 64 bytes, split into
  a 32-byte AES-256 key and a 32-byte HMAC-SHA256 key
- ciphertext: AES-256-CTR, streamed in chunks so large backups never sit
  in memory
- tag: HMAC-SHA256 over everything before it (encrypt-then-MAC), checked
  in full before a single byte is decrypted

This file imports nothing from Odoo, so tools/afia_backup_decrypt.py can
load it on any PC to turn a .zip.enc back into the .zip that Odoo's
Restore Database screen takes.
"""
import hashlib
import hmac
import os

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

MAGIC = b'AFIABK1\n'
SALT_LEN = 16
NONCE_LEN = 16
TAG_LEN = 32
CHUNK = 1024 * 1024
ENCRYPTED_SUFFIX = '.enc'


class BackupDecryptError(ValueError):
    """Wrong password, or the file was changed or cut short."""


def _keys(password, salt):
    if not password:
        raise ValueError('A backup password is required.')
    raw = hashlib.scrypt(password.encode('utf-8'), salt=salt, n=2 ** 15, r=8, p=1,
                         maxmem=64 * 1024 * 1024, dklen=64)
    return raw[:32], raw[32:]


def encrypt_file(src_path, dst_path, password):
    salt = os.urandom(SALT_LEN)
    nonce = os.urandom(NONCE_LEN)
    enc_key, mac_key = _keys(password, salt)
    encryptor = Cipher(algorithms.AES(enc_key), modes.CTR(nonce)).encryptor()
    mac = hmac.new(mac_key, digestmod=hashlib.sha256)
    header = MAGIC + salt + nonce
    with open(src_path, 'rb') as src, open(dst_path, 'wb') as dst:
        dst.write(header)
        mac.update(header)
        while True:
            block = src.read(CHUNK)
            if not block:
                break
            data = encryptor.update(block)
            mac.update(data)
            dst.write(data)
        tail = encryptor.finalize()
        if tail:
            mac.update(tail)
            dst.write(tail)
        dst.write(mac.digest())


def decrypt_file(src_path, dst_path, password):
    size = os.path.getsize(src_path)
    head_len = len(MAGIC) + SALT_LEN + NONCE_LEN
    if size < head_len + TAG_LEN:
        raise BackupDecryptError('The file is too short to be an Afia backup.')
    with open(src_path, 'rb') as src:
        header = src.read(head_len)
        if not header.startswith(MAGIC):
            raise BackupDecryptError('This is not an encrypted Afia backup.')
        salt = header[len(MAGIC):len(MAGIC) + SALT_LEN]
        nonce = header[len(MAGIC) + SALT_LEN:]
        enc_key, mac_key = _keys(password, salt)
        body_len = size - head_len - TAG_LEN

        # Pass 1: check the tag before anything is decrypted.
        mac = hmac.new(mac_key, header, hashlib.sha256)
        left = body_len
        while left:
            block = src.read(min(CHUNK, left))
            if not block:
                raise BackupDecryptError('The file was cut short.')
            mac.update(block)
            left -= len(block)
        if not hmac.compare_digest(mac.digest(), src.read(TAG_LEN)):
            raise BackupDecryptError('Wrong password, or the backup file was changed.')

        # Pass 2: decrypt.
        src.seek(head_len)
        decryptor = Cipher(algorithms.AES(enc_key), modes.CTR(nonce)).decryptor()
        left = body_len
        tmp = dst_path + '.part'
        with open(tmp, 'wb') as dst:
            while left:
                block = src.read(min(CHUNK, left))
                dst.write(decryptor.update(block))
                left -= len(block)
            dst.write(decryptor.finalize())
        os.replace(tmp, dst_path)
