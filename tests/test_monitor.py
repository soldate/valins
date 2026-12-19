from datetime import datetime
import sqlite3

import pytest
from valins import monitor as m


def test_registry_and_dns(monkeypatch):
    line = "exemplo.com " + "a" * 96
    assert "exemplo.com" in m.registry(line)
    for data in [
        line + "\n" + line,
        line + "\noutro.com " + "a" * 96,
        "<x> " + "a" * 96,
    ]:
        with pytest.raises(ValueError):
            m.registry(data)
    monkeypatch.setattr(
        m.socket, "getaddrinfo", lambda *args: [(0, 0, 0, 0, ("127.0.0.1", 443))]
    )
    with pytest.raises(ValueError):
        m.address("exemplo.com")


def test_hours():
    db = sqlite3.connect(":memory:")
    nodes = {"exemplo.com": "a"}
    start = int(datetime(2027, 2, 1, tzinfo=m.BR).timestamp())
    for hour in range(20):
        stamp = start + hour * 3600
        sample = ("1.1.1.1", stamp)
        for _ in range(2):
            row = m.observe(db, nodes, [sample], stamp)[0]
            assert row[2:] == (hour + 1, 0)
    tomorrow = start + 86400
    assert m.observe(db, nodes, [(None, None)], tomorrow)[0][2:] == (0, 1)
    nodes["outro.com"] = "b"
    assert (
        m.observe(db, nodes, [sample, sample], tomorrow)[0][1] == "IPv4 compartilhado"
    )


def test_founding_rate():
    assert [m.simulated_valins(n) for n in (0, 1, 14, 28)] == [0, 24, 336, 672]
