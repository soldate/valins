"""Individual laboratory wallets. Only ciphertext is persisted."""

import os
from hashlib import sha256
from getpass import getpass
from tempfile import NamedTemporaryFile

from nacl.pwhash import argon2id
from nacl.secret import SecretBox
from nacl.exceptions import CryptoError

from .crypto import algorithm, keygen, sign, verify

MAGIC = b"VALINS-WALLET-1\0"
PUBLIC_END = len(MAGIC) + algorithm.PUBLIC_KEY_SIZE
SALT_END = PUBLIC_END + argon2id.SALTBYTES
SIZE = (
    SALT_END
    + SecretBox.NONCE_SIZE
    + SecretBox.MACBYTES
    + algorithm.SECRET_KEY_SIZE
    + algorithm.SIGNATURE_SIZE
)


def box(password, salt):
    return SecretBox(
        argon2id.kdf(
            SecretBox.KEY_SIZE,
            password.encode(),
            salt,
            opslimit=argon2id.OPSLIMIT_MODERATE,
            memlimit=argon2id.MEMLIMIT_MODERATE,
        )
    )


def create(password):
    if len(password) < 12:
        raise ValueError("Use uma senha de pelo menos 12 caracteres.")
    pk, sk = keygen()
    salt = os.urandom(argon2id.SALTBYTES)
    body = MAGIC + pk + salt + bytes(box(password, salt).encrypt(sk))
    return body + sign(sk, body)


def public(blob):
    if len(blob) != SIZE or not blob.startswith(MAGIC):
        raise ValueError("Arquivo de carteira inválido.")
    pk = blob[len(MAGIC) : PUBLIC_END]
    n = algorithm.SIGNATURE_SIZE
    verify(pk, blob[:-n], blob[-n:])
    return pk


def unlock(blob, password):
    pk = public(blob)
    try:
        sk = box(password, blob[PUBLIC_END:SALT_END]).decrypt(
            blob[SALT_END : -algorithm.SIGNATURE_SIZE]
        )
    except CryptoError as exc:
        raise ValueError("Senha incorreta ou carteira danificada.") from exc
    verify(pk, MAGIC, sign(sk, MAGIC))
    return sk


def fingerprint(pk):
    return sha256(pk).hexdigest()


def store(folder, blob):
    name = fingerprint(public(blob))
    with NamedTemporaryFile(dir=folder) as f:
        f.write(blob)
        f.flush()
        os.fsync(f.fileno())
        try:
            os.link(f.name, folder / name)
        except FileExistsError:
            if (folder / name).read_bytes() != blob:
                raise ValueError("Já existe outra cópia para essa chave.")
    return name


def prompt(label="Senha da carteira: "):
    import sys

    if not sys.stdin.isatty():
        raise ValueError("Use um terminal interativo para digitar a senha.")
    return getpass(label)


def find(folder, prefix):
    import re

    if not re.fullmatch("[a-f0-9]{12,64}", prefix):
        raise ValueError("Identificador de carteira inválido.")
    paths = list(folder.glob(prefix + "*"))
    if len(paths) != 1:
        raise ValueError("Carteira ausente ou identificador ambíguo.")
    blob = paths[0].read_bytes()
    if fingerprint(public(blob)) != paths[0].name:
        raise ValueError("A carteira não corresponde ao identificador.")
    return blob


def receive_code(blob, password, node):
    from base64 import urlsafe_b64encode
    from .ledger import Identity

    identity = Identity("", public(blob), node)
    proof = sign(unlock(blob, password), identity.consent("lab"))
    return "valins1:" + urlsafe_b64encode(identity.owner + node + proof).decode()


def read_code(code):
    from base64 import b64decode
    from .ledger import Identity

    if not code.startswith("valins1:") or len(code) > 10000:
        raise ValueError("Código de recebimento inválido.")
    raw = b64decode(code[8:], altchars=b"-_", validate=True)
    n = algorithm.PUBLIC_KEY_SIZE
    identity = Identity("", raw[:n], raw[n : 2 * n])
    proof = raw[2 * n :]
    verify(identity.owner, identity.consent("lab"), proof)
    return identity, proof
