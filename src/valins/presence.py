"""Prelaunch identity and signed presence. No balance or consensus authority."""

import argparse
from base64 import b64encode, b64decode
from datetime import datetime, timezone
from hashlib import sha384
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import re
import tempfile
import time
from contextlib import closing

from . import crypto

PROTOCOL = "VALINS-PRESENCE-1"
VERSION = "0.13.4"
PATH = "/valins-node/status.json"


def domain(value):
    if len(value) > 253 or not re.fullmatch(
        r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", value
    ):
        raise ValueError(
            "Use o domínio em letras minúsculas, sem protocolo, porta ou caminho."
        )
    return value


def encode(value):
    return b64encode(value).decode("ascii")


def fingerprint(pk):
    return sha384(pk).hexdigest()


def initialize(folder):
    path = folder / "identity.json"
    if not path.exists():
        pk, sk = crypto.keygen()
        with tempfile.NamedTemporaryFile(dir=folder, mode="w") as f:
            json.dump([encode(pk), encode(sk)], f)
            f.flush()
            os.fsync(f.fileno())
            os.link(f.name, path)
    pk, sk = keys(folder)
    crypto.verify(pk, b"VALINS-PRESENCE-KEY", crypto.sign(sk, b"VALINS-PRESENCE-KEY"))
    return fingerprint(pk)


def keys(folder):
    path = folder / "identity.json"
    if path.is_symlink() or path.stat().st_mode & 0o077:
        raise ValueError("Permissões inseguras na identidade.")
    pub, secret = json.loads(path.read_text())
    return b64decode(pub, validate=True), b64decode(secret, validate=True)


def payload(host, version, stamp, pk):
    return json.dumps(
        [PROTOCOL, domain(host), version, stamp, encode(pk)], separators=(",", ":")
    ).encode("ascii")


def publish(folder, public, host, pin, stamp):
    pk, sk = keys(folder)
    if fingerprint(pk) != pin:
        raise ValueError("A identidade mudou.")
    sig = crypto.sign(sk, payload(host, VERSION, stamp, pk))
    record = dict(
        protocol=PROTOCOL,
        domain=host,
        version=VERSION,
        unix=stamp,
        public_key=encode(pk),
        signature=encode(sig),
    )
    verify(record, host, pin, stamp)
    with tempfile.NamedTemporaryFile(dir=public, mode="w", delete=False) as f:
        json.dump(record, f, separators=(",", ":"))
        f.flush()
        os.fchmod(f.fileno(), 0o644)
    os.replace(f.name, public / "status.json")


def verify(record, host, pin, now):
    stamp = record["unix"]
    if type(stamp) is not int or not -60 <= now - stamp <= 600:
        raise ValueError("Horário fora da janela de verificação.")
    if (
        record["protocol"] != PROTOCOL
        or record["domain"] != host
        or record["version"] != VERSION
    ):
        raise ValueError("Protocolo, domínio ou versão divergente.")
    pk = b64decode(record["public_key"], validate=True)
    if fingerprint(pk) != pin:
        raise ValueError("Chave pública divergente.")
    crypto.verify(
        pk,
        payload(host, record["version"], stamp, pk),
        b64decode(record["signature"], validate=True),
    )


def check(host, pin):
    with closing(HTTPSConnection(domain(host), timeout=10)) as conn:
        conn.request("GET", PATH, headers={"Cache-Control": "no-cache"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"HTTP {response.status}")
        data = response.read(16385)
        if len(data) > 16384:
            raise ValueError("Resposta grande demais.")
        record = json.loads(data)
    verify(record, host, pin, int(time.time()))
    print(
        "Presença de teste verificada",
        host,
        datetime.fromtimestamp(record["unix"], timezone.utc).isoformat(),
    )


def main():
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="cmd", required=True)
    subs.add_parser("init").add_argument("folder", type=Path)
    for cmd in ("check", "publish"):
        p = subs.add_parser(cmd)
        p.add_argument("host", type=domain)
        p.add_argument("pin")
        if cmd == "publish":
            p.add_argument("folder", type=Path)
            p.add_argument("public", type=Path)
    args = parser.parse_args()
    if args.cmd == "init":
        print(initialize(args.folder))
    elif args.cmd == "publish":
        publish(args.folder, args.public, args.host, args.pin, int(time.time()))
    else:
        check(args.host, args.pin)


if __name__ == "__main__":
    main()
