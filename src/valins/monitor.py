"""Public prelaunch observations only. No genesis or voting authority."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from http.client import HTTPSConnection
from ipaddress import IPv4Address
import json
import os
from pathlib import Path
import re
import socket
import sqlite3
import sys
import tempfile
import time
from zoneinfo import ZoneInfo

from . import presence

BR = ZoneInfo("America/Sao_Paulo")


def registry(data):
    nodes = {}
    for line in data.splitlines():
        host, pin = line.split()
        presence.domain(host)
        if (
            host in nodes
            or pin in nodes.values()
            or not re.fullmatch("[a-f0-9]{96}", pin)
        ):
            raise ValueError("Cadastro inválido ou duplicado")
        nodes[host] = pin
    return nodes


def address(host):
    ips = {IPv4Address(x[4][0]) for x in socket.getaddrinfo(host, 443, socket.AF_INET)}
    if len(ips) != 1:
        raise ValueError("Esperado um IPv4")
    ip = ips.pop()
    if not ip.is_global or ip.is_multicast or ip.is_reserved:
        raise ValueError("IPv4 não público")
    return str(ip)


def probe(item):
    host, pin = item
    try:
        ip = address(host)
        conn = HTTPSConnection(host, timeout=6)
        # Pin the checked address for this request, retaining TLS hostname checks.
        conn._create_connection = lambda *a, **kw: socket.create_connection(
            (ip, 443), 6
        )
        try:
            conn.request("GET", presence.PATH, headers={"Cache-Control": "no-cache"})
            response = conn.getresponse()
            data = response.read(16385)
            if response.status != 200 or len(data) > 16384:
                raise ValueError("HTTP")
            record = json.loads(data)
            presence.verify(record, host, pin, int(time.time()))
            return ip, record["unix"]
        finally:
            conn.close()
    except Exception as exc:
        print(host, type(exc).__name__, file=sys.stderr)
        return None, None


def observe(db, nodes, results, now):
    db.execute("""CREATE TABLE IF NOT EXISTS samples(
        host TEXT, pin TEXT, day TEXT, hour INTEGER, stamp INTEGER,
        PRIMARY KEY(host,pin,day,hour), UNIQUE(host,pin,stamp))""")
    today = datetime.fromtimestamp(now, BR).date().isoformat()
    counts = Counter(ip for ip, _ in results)
    rows = []
    with db:
        for (host, pin), (ip, stamp) in zip(nodes.items(), results, strict=True):
            status = "Sem confirmação"
            if ip and counts[ip] > 1:
                status = "IPv4 compartilhado"
            elif ip and stamp <= now:
                status = "Verificado"
                dt = datetime.fromtimestamp(stamp, BR)
                db.execute(
                    "INSERT OR IGNORE INTO samples VALUES(?,?,?,?,?)",
                    (host, pin, dt.date().isoformat(), dt.hour, stamp),
                )
            hours = dict(
                db.execute(
                    "SELECT day,count(*) FROM samples WHERE host=? AND pin=? GROUP BY day",
                    (host, pin),
                )
            )
            days = sum(day < today and n >= 20 for day, n in hours.items())
            rows.append((host, status, hours.get(today, 0), days))
    return rows


def simulated_valins(days):
    return days * 24


def main():
    registry_path, state, template, output = map(Path, sys.argv[1:])
    nodes = registry(registry_path.read_text())
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(probe, nodes.items()))
    now = int(time.time())
    db = sqlite3.connect(state)
    rows = observe(db, nodes, results, now)
    db.close()
    table = "".join(
        f"<tr><th>{host}</th><td>{status}</td><td>{hours}/24</td><td>{days}</td>"
        f"<td>{simulated_valins(days)}</td></tr>"
        for host, status, hours, days in rows
    )
    page = (
        template.read_text()
        .replace("<!--rows-->", table)
        .replace("<!--now-->", str(now))
        .replace(
            "<!--date-->", datetime.fromtimestamp(now, BR).strftime("%d/%m/%Y às %Hh%M")
        )
    )
    with tempfile.NamedTemporaryFile(dir=output.parent, mode="w", delete=False) as f:
        f.write(page)
        os.fchmod(f.fileno(), 0o644)
    os.replace(f.name, output)


if __name__ == "__main__":
    main()
