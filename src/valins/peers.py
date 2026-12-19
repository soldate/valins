"""Private lab only. TLS identities and eligible addresses come from local genesis."""

import json
import os
import sqlite3
import ssl
import subprocess
import time
from contextlib import closing
from random import uniform
from http.client import HTTPSConnection
from threading import Lock, Thread

from websockets.sync.client import connect
from websockets.sync.server import serve
from websockets.exceptions import WebSocketException
from websockets.datastructures import Headers
from websockets.http11 import Response

from . import transport

MAX_NEIGHBORS = 12
MAX_EVENT = 256 * 1024


def provision(root, names):
    # Only init sees all private volumes. Peers mount just their own private key.
    for name in names:
        key = root / name / "tls.key"
        cert = root / "genesis" / (name + ".pem")
        if cert.exists() and key.exists():
            continue
        if key.exists() or cert.exists():
            raise RuntimeError("incomplete lab TLS identity")
        subprocess.run(
            [
                "openssl",
                "req",
                "-new",
                "-x509",
                "-newkey",
                "ec",
                "-pkeyopt",
                "ec_paramgen_curve:prime256v1",
                "-nodes",
                "-days",
                "3650",
                "-subj",
                f"/CN={name}",
                "-addext",
                f"subjectAltName=DNS:{name}",
                "-addext",
                "basicConstraints=critical,CA:FALSE",
                "-keyout",
                str(key),
                "-out",
                str(cert),
            ],
            check=True,
        )


class Directory:
    """Hints can change dialing order, never the membership or the vote weights."""

    def __init__(self, name, allowed, cache, seeds):
        self.name = name
        self.allowed = set(allowed) - {name}
        self.cache = cache
        self.known = set()
        if cache.exists():
            self.learn(json.loads(cache.read_text()))
        self.learn(seeds)

    def learn(self, names):
        updated = self.known | (self.allowed & set(names))
        if updated != self.known:
            tmp = self.cache.with_suffix(".tmp")
            tmp.write_text(json.dumps(sorted(updated)))
            tmp.replace(self.cache)
            self.known = updated


class Links:
    def __init__(self, root, name, names):
        self.name = name
        self.book = Directory(
            name,
            names,
            root / name / "peers.json",
            os.getenv("VALINS_SEEDS", "n1").split(","),
        )
        self.lock = Lock()
        self.connected = set()
        self.latest = {}
        self.frame = None
        self.changed = None
        self.pins = {}
        self.client = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        for host in names:
            cert = (root / "genesis" / (host + ".pem")).read_text()
            self.pins[ssl.PEM_cert_to_DER_cert(cert)] = host
            for ctx in (self.client, self.server):
                ctx.load_verify_locations(cadata=cert)
        for ctx in (self.client, self.server):
            ctx.verify_mode = ssl.CERT_REQUIRED
            ctx.minimum_version = ssl.TLSVersion.TLSv1_3
            ctx.load_cert_chain(
                root / "genesis" / (name + ".pem"), root / name / "tls.key"
            )

    def start(self, lookup, port=443):
        def handle(conn, request):
            if request.path == "/events":
                return None
            if not request.path.startswith(("/batch/", "/pool/", "/tip/")):
                return conn.respond(404, "unknown route")
            try:
                mime, body = transport.response(request.path, lookup(request.path))
            except (ValueError, KeyError, sqlite3.Error):
                return conn.respond(404, "not available")
            return Response(
                200,
                "OK",
                Headers(
                    {
                        "Content-Type": mime,
                        "Content-Length": str(len(body)),
                        "Connection": "close",
                    }
                ),
                body,
            )

        self.port = port
        self.listener = serve(
            self.exchange,
            "",
            port,
            ssl=self.server,
            process_request=handle,
            max_size=MAX_EVENT,
            compression=None,
            open_timeout=4,
            close_timeout=1,
            ping_interval=5,
            ping_timeout=5,
        )
        Thread(target=self.listener.serve_forever, daemon=True).start()
        Thread(target=self.dial, daemon=True).start()

    def dial(self):
        # One duplex link per pair. The higher lab name initiates it.
        started = time.monotonic()
        retries = {}
        while True:
            with self.lock:
                if time.monotonic() - started > 4 and not self.connected:
                    self.book.learn(self.book.allowed)
                missing = sorted(self.book.known - self.connected)
            for host in missing:
                wait, retry_at = retries.get(host, (1, 0))
                if host < self.name and time.monotonic() >= retry_at:
                    try:
                        ws = connect(
                            f"wss://{host}:{self.port}/events",
                            ssl=self.client,
                            proxy=None,
                            compression=None,
                            max_size=MAX_EVENT,
                            open_timeout=2,
                            close_timeout=1,
                            ping_interval=5,
                            ping_timeout=5,
                        )
                        retries.pop(host, None)
                        Thread(target=self.exchange, args=(ws,), daemon=True).start()
                    except (WebSocketException, OSError, TimeoutError):
                        retries[host] = (
                            min(15, wait * 2),
                            time.monotonic() + uniform(0.5, 1) * wait,
                        )
            time.sleep(1)

    def exchange(self, ws):
        peer = self.pins.get(ws.socket.getpeercert(binary_form=True))
        with self.lock:
            accept = (
                peer in self.book.allowed
                and peer not in self.connected
                and len(self.connected) < MAX_NEIGHBORS
            )
            if accept:
                self.connected.add(peer)
                self.book.learn([peer])
        if not accept:
            ws.close()
            return
        sent = None
        try:
            while True:
                frame = self.frame
                if frame is not None and sent != frame:
                    ws.send(frame)
                    sent = frame
                try:
                    incoming = ws.recv(timeout=0.15)
                except TimeoutError:
                    continue
                packet = json.loads(incoming)
                if (
                    not isinstance(packet, dict)
                    or type(packet.get("slot")) is not int
                    or not isinstance(packet.get("rows"), dict)
                ):
                    break
                with self.lock:
                    self.book.learn(packet.get("peers", []))
                    self.latest[peer] = packet
        except (OSError, WebSocketException, ValueError, TypeError):
            pass
        finally:
            with self.lock:
                self.connected.discard(peer)
                self.latest.pop(peer, None)
            ws.close()

    def publish(self, slot, rows, inventory):
        with self.lock:
            peers = sorted(self.connected)
        value = (slot, rows, inventory, peers)
        if self.changed != value:
            self.frame = json.dumps(
                dict(slot=slot, rows=rows, pool=inventory, peers=peers),
                separators=(",", ":"),
            )
            self.changed = value
        return peers

    def packet(self, peer, slot):
        with self.lock:
            data = self.latest.get(peer)
        if not data or data["slot"] < slot:
            return None
        if data["slot"] > slot:
            return self.fetch(peer, f"/tip/{slot}")
        return {**data, "archived": False}

    def fetch(self, peer, path):
        if peer not in self.book.allowed:
            raise ValueError("unknown peer")
        with closing(
            HTTPSConnection(peer, self.port, timeout=3, context=self.client)
        ) as conn:
            conn.request("GET", path)
            return transport.read(conn.getresponse(), path)
