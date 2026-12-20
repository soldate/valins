"""Binary transfer of lab requests. Canonical signed bytes and batch IDs stay unchanged."""

import json
import msgpack

from . import mesh

BINARY = "application/octet-stream"
MAX_BINARY = 2 * 1024 * 1024
VERSION = 2


def _binary_fields(row):
    if not isinstance(row, list) or not row:
        raise ValueError("invalid record")
    if row[0] == "TRANSFER" and len(row) == 8:
        return (7,)
    if row[0] == "CREATE" and len(row) == 11:
        return (3, 4, 9, 10)
    if row[0] == "REGISTER_NAME" and len(row) == 7:
        return (6,)
    if len(row) == 6:
        return (1, 5)
    raise ValueError("invalid operation")


def encode(batch):
    rows = []
    for record in batch:
        row = record.copy()
        for i in _binary_fields(row):
            row[i] = bytes.fromhex(row[i])
        rows.append(row)
    raw = msgpack.packb([VERSION, rows], use_bin_type=True)
    if len(raw) > MAX_BINARY:
        raise ValueError("oversized binary batch")
    return raw


def decode(raw):
    if not 0 < len(raw) <= MAX_BINARY:
        raise ValueError("invalid payload length")
    try:
        version, rows = msgpack.unpackb(
            raw,
            raw=False,
            max_array_len=mesh.MAX_PENDING,
            max_map_len=0,
            max_bin_len=mesh.MAX_RECORD,
            max_str_len=mesh.MAX_RECORD,
        )
        if version != VERSION or not isinstance(rows, list):
            raise ValueError
        for row in rows:
            for i in _binary_fields(row):
                if not isinstance(row[i], bytes):
                    raise ValueError
                row[i] = row[i].hex()
        return rows
    except (ValueError, TypeError, IndexError, OverflowError) as exc:
        raise ValueError("invalid binary batch") from exc


def response(path, data):
    if path.startswith(("/batch/", "/pool/")):
        return BINARY, encode(data)
    return "application/json", json.dumps(data, separators=(",", ":")).encode()


def read(response, path):
    if response.status != 200:
        raise ValueError("peer unavailable")
    binary = response.headers.get_content_type() == BINARY
    if binary and not path.startswith(("/batch/", "/pool/")):
        raise ValueError("unexpected binary response")
    limit = (
        MAX_BINARY
        if binary
        else (
            mesh.MAX_BATCH_BYTES + 4096
            if path == "/" or path.startswith(("/ledger/", "/batch/"))
            else 1024 * 1024
        )
    )
    size = int(response.getheader("Content-Length", "-1"))
    if not 0 <= size <= limit:
        raise ValueError("invalid response length")
    raw = response.read(size)
    if len(raw) != size:
        raise ValueError("truncated response")
    return decode(raw) if binary else json.loads(raw)
