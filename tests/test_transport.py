from types import SimpleNamespace
from email.message import Message
from io import BytesIO
import msgpack
import pytest
from valins import mesh, transport
from valins.peers import Directory, Links


def test_binary_round_trip():
    sig = "ab" * 3309
    key = "12" * 1952
    rows = [
        ["TRANSFER", "n1", "n2", 1, 1, 100, 2, sig],
        ["CREATE", "n2", "@test", key, key, 2, 1, 101, 2, sig, sig],
        ["n4", key, 1, 102, 2, sig],
    ]
    old = mesh.batch_raw(rows)
    mime, raw = transport.response("/batch/key", rows)
    assert mime == "application/octet-stream"
    assert len(raw) < len(old) * 0.55
    assert mesh.batch_raw(transport.decode(raw)) == old
    assert transport.response("/pool/id", rows) == (mime, raw)
    assert transport.response("/tip/1", {})[0] == "application/json"
    headers = Message()
    headers["Content-Type"] = mime
    headers["Content-Length"] = str(len(raw))
    response = SimpleNamespace(
        status=200, headers=headers, getheader=headers.get, read=BytesIO(raw).read
    )
    assert transport.read(response, "/batch/key") == rows
    response.read = BytesIO(raw[:-1]).read
    with pytest.raises(ValueError):
        transport.read(response, "/batch/key")


@pytest.mark.parametrize(
    "value",
    [
        b"",
        b"\xc1",
        msgpack.packb([1, []]),
        msgpack.packb([2, [["bad"]]]),
        b"0" * (transport.MAX_BINARY + 1),
    ],
)
def test_bad_encoding(value):
    with pytest.raises(ValueError):
        transport.decode(value)


def test_cached_neighbors_and_untrusted_addresses(tmp_path):
    cache = tmp_path / "peers.json"
    names = ["n1", "n2", "n3", "n4"]
    directory = Directory("n4", names, cache, ["n1"])
    directory.learn(["n2", "n3", "n4", "invalid"])
    restarted = Directory("n4", names, cache, [])
    assert restarted.known == {"n1", "n2", "n3"}


def test_direct_events_avoid_http_polling(tmp_path):
    from threading import Lock

    links = Links.__new__(Links)
    links.lock = Lock()
    links.latest = {"n2": {"slot": 5, "rows": {}, "archived": True}}
    links.fetch = lambda peer, path: (peer, path)
    assert not links.packet("n2", 5)["archived"]
    assert links.packet("n2", 4) == ("n2", "/tip/4")
    assert links.packet("n2", 6) is None
