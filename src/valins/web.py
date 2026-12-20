"""Local lab UI. The web service has demo keys only, never the personal vault."""

import base64
import json
import secrets
import sys
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from hashlib import sha256
import qrcode
from qrcode.image.svg import SvgPathImage

from . import elections, lab, wallet
from .ledger import ChangeRepresentative, Identity, RegisterName

ROOT = Path("/")
HOST = "127.0.0.1:8787"
TOKEN = secrets.token_hex(32)
ASSETS = {
    "/": ("index.html", "text/html"),
    "/personal.js": ("personal.js", "text/javascript"),
    "/app.js": ("app.js", "text/javascript"),
    "/chain.js": ("chain.js", "text/javascript"),
    "/blocks.js": ("blocks.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}


def identity(a):
    return sha256(a.instance.encode() + b":" + a.identity.owner).hexdigest()


def request_code(account):
    return f"valins:{account.identity.handle}:{identity(account)}"


def qr(account):
    return qrcode.make(
        request_code(account), image_factory=SvgPathImage, border=4
    ).to_string()


def event_view(height, cp, op):
    names = {a.instance: a.identity.handle for a in cp.accounts}
    event = dict(
        id=op.digest(), height=height, source=op.source, sender=names[op.source]
    )
    if isinstance(op, RegisterName):
        event.update(registration=op.name, amount=str(op.amount))
    elif isinstance(op, ChangeRepresentative):
        event["change"] = True
    else:
        dest = op.destination
        creating = isinstance(dest, Identity)
        event.update(
            destination=op.digest() if creating else dest,
            receiver=dest.handle if creating else names[dest],
            amount=str(op.amount),
        )
    return event


def election_timeline():
    frames = []
    # Same cadence as the four-turn laboratory.
    elections.run(elections.Case("normal"), 42, blocks=8, trace=frames)
    return frames


def snapshot(root, status):
    history = []
    cp = lab.checked_ledger(root, status, history)
    accounts = {}
    for a in cp.accounts:
        accounts[a.identity.handle] = dict(
            id=identity(a),
            instance=a.instance,
            address=a.identity.address,
            nonce=str(a.nonce),
            expires=a.expires,
            wallet=wallet.fingerprint(a.identity.owner)[:12],
            code=request_code(a),
            balance=str(a.balance),
            node=status["representatives"][a.identity.handle],
            alert=status["alerts"].get(a.identity.handle),
            demo=a.instance in lab.NAMES,
        )
    events = [
        event_view(height, before, op) for height, before, _, op in reversed(history)
    ]
    if status.get("mesh"):
        queued = []
        for record in lab.pending_requests(status["node"]):
            msg = lab.mesh.decode_request(record)
            try:
                cp.propose(msg)
            except ValueError:
                continue
            if msg.transfer.source not in status["in_flight"]:
                event = event_view(status["slot"] + 1, cp, msg.transfer)
                event.update(valid_until=msg.transfer.valid_until, included=False)
                queued.append(event)
        for source, entry in status["in_flight"].items():
            queued.append(dict(source=source, included=True, **entry))
        queued.sort(key=lambda e: e["height"])
        pending = sorted({e["height"] for e in queued})
    else:
        pending = sorted(
            int(p.name)
            for p in (root / "requests").iterdir()
            if p.name.isdecimal() and int(p.name) > status["height"]
        )
        queued = []
        if pending:
            msg = lab.decode(root / "requests" / str(pending[0]))
            cp.propose(msg)
            queued.append(event_view(pending[0], cp, msg.transfer))
    return dict(
        queued=queued,
        blocks=status.get("blocks", []),
        block=status.get("block"),
        last_block=status.get("last_block"),
        accounts=accounts,
        slot=status.get("slot", status["height"]),
        nodes={
            a.instance: a.identity.node.hex()
            for a in lab.genesis(root).checkpoint.accounts
        },
        events=events,
        pending=pending,
        candidates=status.get("candidates", 1),
        observer=status.get("node"),
        peers=status.get("peers", []),
        token=TOKEN,
        **{
            k: status[k]
            for k in (
                "height",
                "ledger",
                "phase",
                "warning",
                "quorum",
                "vote_weight",
                "missing",
                "supply",
            )
        },
    )


def submit(root, data, *, terminal=False):
    status = lab.latest_status()
    if not isinstance(data, dict):
        raise ValueError("Pedido inválido.")
    register = data.get("action") == "register"
    change = data.get("action") == "change"
    required = {
        "source",
        "target",
        "ledger",
        "action" if register or change else "value",
    }
    signed = "signature" in data
    if signed:
        required.update(("at", "signature", "until"))
    if set(data) != required or not all(type(x) == str for x in data.values()):
        raise ValueError("Pedido inválido.")
    if not status["ledger"] or data["ledger"] != status["ledger"]:
        raise ValueError("Os dados da conta mudaram. Confira novamente.")
    if status["warning"] or not status["height"]:
        raise ValueError("Aguarde a rede voltar a confirmar blocos.")
    cp = lab.checked_ledger(root, status)
    payer = cp.resolve(data["source"])
    target = data["target"]
    if change:
        if (
            target not in lab.NAMES
            or status["representatives"][payer.identity.handle] == target
        ):
            raise ValueError("Escolha outro representante.")
        description = f"Mudar representante para {target}"
        amount = 0
    elif register:
        RegisterName(
            cp.network,
            payer.instance,
            target,
            payer.nonce + 1,
            0,
            status.get("slot", status["height"]) + 2,
        ).canonical()
        if payer.identity.name or any(a.identity.name == target for a in cp.accounts):
            raise ValueError("Nome em uso ou conta já nomeada.")
        amount = RegisterName.amount
        description = f"Registrar {target} e queimar 1 valim"
    else:
        dest = (
            wallet.read_code(target)[0]
            if target.startswith("valins1:")
            else cp.resolve(target).identity
        )
        amount = lab.cents(data["value"])
        if payer.identity.owner == dest.owner:
            raise ValueError("Destino inválido.")
        description = f"{amount//100},{amount%100:02d} valins → {dest.handle} | carteira {dest.address}"
    if amount > payer.balance:
        raise ValueError("Saldo insuficiente.")
    if payer.instance not in lab.NAMES and not terminal and not signed:
        token = base64.urlsafe_b64encode(json.dumps(data).encode()).decode()
        return {"command": "./lab assinar " + token}
    if terminal:
        print(payer.identity.handle, description)
        if amount and amount == payer.balance:
            print("O saldo ficará zerado e o prazo de remoção começará.")
        if input("Assinar? [s/N] ").lower() != "s":
            raise ValueError("Cancelado.")
    height = lab.schedule(
        root,
        data["source"],
        target,
        status,
        data.get("value"),
        register=register,
        authorization=(
            (int(data["at"]), bytes.fromhex(data["signature"]), int(data["until"]))
            if signed
            else None
        ),
        refresh=lab.latest_status,
        receipt_requested=True,
    )
    return height if isinstance(height, dict) else {"height": height}


class Handler(BaseHTTPRequestHandler):
    def send(self, body, kind="application/json", status=200):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'",
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != HOST:
            return self.send_error(403)
        try:
            path = urlsplit(self.path)
            if path.path in ASSETS:
                name, mime = ASSETS[path.path]
                return self.send(
                    (Path(__file__).parent / "ui" / name).read_bytes(), mime
                )
            if path.path == "/timeline":
                return self.send(election_timeline())
            if path.path == "/api":
                return self.send(snapshot(ROOT, lab.latest_status()))
            if path.path == "/blocks":
                observer = parse_qs(path.query).get("node", [""])[0]
                if observer not in lab.NAMES:
                    return self.send_error(400)
                status = lab.fetch(observer, "/")
                return self.send(
                    {
                        k: status[k]
                        for k in ("node", "height", "hash", "block", "last_block")
                    }
                )
            if path.path == "/qr":
                cp = lab.checked_ledger(ROOT, lab.latest_status())
                account = cp.resolve(parse_qs(path.query)["name"][0])
                if request_code(account) != parse_qs(path.query)["code"][0]:
                    raise ValueError
                return self.send(qr(account), "image/svg+xml")
            self.send_error(404)
        except (ValueError, KeyError, HTTPException, OSError):
            self.send({"error": "Sem acesso a um histórico consistente."}, status=503)

    def do_POST(self):
        if (
            self.headers.get("Host") != HOST
            or self.headers.get("Origin") != "http://" + HOST
            or self.path != "/pay"
            or self.headers.get("X-Valins") != TOKEN
            or self.headers.get("Content-Type") != "application/json"
        ):
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 22000:
                raise ValueError("Tamanho inválido.")
            self.send(submit(ROOT, json.loads(self.rfile.read(size))))
        except FileExistsError:
            self.send(
                {"error": "Já existe um pedido pendente. Aguarde a confirmação."},
                status=409,
            )
        except (ValueError, HTTPException, OSError) as exc:
            self.send({"error": str(exc)}, status=400)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        try:
            data = json.loads(base64.urlsafe_b64decode(sys.argv[1]))
            result = submit(ROOT, data, terminal=True)
            print("Pedido pendente. Primeira altura estimada", result["height"])
        except (ValueError, HTTPException, OSError) as exc:
            raise SystemExit(str(exc))
    else:
        ThreadingHTTPServer(("0.0.0.0", 8787), Handler).serve_forever()
