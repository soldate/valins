"""One independently provisioned voter per server for the private four-node pilot."""

import argparse
from hashlib import sha384
import json
import os
from pathlib import Path
import ssl

from . import crypto, lab, peers


def write_once(path, data):
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Conflicting existing file: {path.name}")
        return
    with path.open("xb") as f:
        f.write(data)


def identity(root, name):
    folder = root / name
    if not (folder / "public.json").exists():
        if any(folder.iterdir()):
            raise ValueError("Incomplete pilot volume. Restore the original files.")
        pk, sk = crypto.keygen()
        owner, secret = crypto.keygen()
        peers.provision(root, [name])
        cert = (root / "genesis" / f"{name}.pem").read_text()
        card = dict(name=name, node=pk.hex(), owner=owner.hex(), cert=cert)
        if name == "n1":
            card["signature"] = crypto.sign(secret, lab.PAY.canonical()).hex()
        write_once(folder / "secret.key", sk)
        write_once(folder / "public.json", json.dumps(card, sort_keys=True).encode())
    card = json.loads((folder / "public.json").read_text())
    if card["name"] != name:
        raise ValueError("Wrong identity")
    crypto.verify(
        bytes.fromhex(card["node"]),
        b"pilot",
        crypto.sign((folder / "secret.key").read_bytes(), b"pilot"),
    )
    return card


def group(cards):
    ordered = []
    certs = set()
    for n in lab.NAMES:
        card = json.loads((cards / f"{n}.json").read_text())
        if card["name"] != n:
            raise ValueError("Wrong node name")
        for field in ("node", "owner"):
            crypto.check_public(bytes.fromhex(card[field]))
        cert = card["cert"]
        if cert.count("BEGIN CERTIFICATE") != 1:
            raise ValueError("Expected one certificate")
        certs.add(ssl.PEM_cert_to_DER_cert(cert))
        ordered.append(card)
    if (
        len(certs) != 4
        or len({bytes.fromhex(c[k]) for c in ordered for k in ("owner", "node")}) != 8
    ):
        raise ValueError("Repeated pilot identity")
    crypto.verify(
        bytes.fromhex(ordered[0]["owner"]),
        lab.PAY.canonical(),
        bytes.fromhex(ordered[0]["signature"]),
    )
    digest = sha384(
        json.dumps(ordered, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return ordered, digest


def configure(root, name, cards, pin):
    ordered, digest = group(cards)
    if digest != pin or identity(root, name) != ordered[lab.NAMES.index(name)]:
        raise ValueError("Incorrect group fingerprint or local card")
    write_once(root / name / "group.sha384", digest.encode())
    for c in ordered:
        write_once(root / "genesis" / (c["name"] + ".pem"), c["cert"].encode())
    genesis = dict(
        nodes=[c["node"] for c in ordered],
        owners=[c["owner"] for c in ordered],
        signature=ordered[0]["signature"],
    )
    write_once(root / "genesis" / "lab.json", json.dumps(genesis).encode())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("identity", "group", "serve"))
    parser.add_argument("name", choices=lab.NAMES, nargs="?")
    parser.add_argument("pin", nargs="?")
    args = parser.parse_args()
    os.umask(0o077)
    root = Path("/")
    if args.command == "group":
        print(group(Path("/cards"))[1])
    elif args.command == "identity":
        print(json.dumps(identity(root, args.name), sort_keys=True))
    else:
        configure(root, args.name, Path("/cards"), args.pin)
        lab.serve(args.name, root)


if __name__ == "__main__":
    main()
