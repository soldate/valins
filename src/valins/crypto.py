from pqcrypto import InvalidSignatureError
from pqcrypto.sign import ml_dsa_65 as algorithm

keygen = algorithm.keygen
sign = algorithm.sign


def check_public(key: bytes):
    if type(key) is not bytes or len(key) != algorithm.PUBLIC_KEY_SIZE:
        raise ValueError("invalid public key")


def verify(key: bytes, message: bytes, signature: bytes):
    check_public(key)
    if type(signature) is not bytes or len(signature) != algorithm.SIGNATURE_SIZE:
        raise ValueError("invalid signature length")
    try:
        algorithm.verify(key, message, signature)
    except InvalidSignatureError as exc:
        raise ValueError("invalid signature") from exc
