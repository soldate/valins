import base64
import json
from dataclasses import replace
from http.client import HTTPConnection
from threading import Thread

import pytest

from valins import lab, web
from valins.block import state_hash


@pytest.fixture
def network(tmp_path, monkeypatch):
    for folder in (*lab.NAMES, "genesis"):
        (tmp_path / folder).mkdir()
    lab.initialize(tmp_path)
    cp = lab.ledger_at(tmp_path, 1)
    status = dict(
        height=1,
        ledger=state_hash(cp),
        phase="em discussão",
        warning=None,
        quorum=20001,
        vote_weight=0,
        missing=20001,
        supply=40000,
        alerts={},
        representatives={a.identity.name: a.instance for a in cp.accounts},
        balances={a.identity.name: a.balance for a in cp.accounts},
        nonces={a.identity.name: a.nonce for a in cp.accounts},
    )
    monkeypatch.setattr(lab, "latest_status", lambda: status)
    monkeypatch.setattr(web, "ROOT", tmp_path)
    payment = dict(
        source="@joao", target="@anap", ledger=status["ledger"], value="1,25"
    )
    return tmp_path, status, payment, cp


def test_web_payment(network):
    root, status, data, cp = network
    info = web.snapshot(root, status)
    assert info["accounts"]["@joao"]["balance"] == "9900"
    assert info["events"][0]["receiver"] == "@anap"
    assert web.submit(root, data) == {"height": 3}
    assert web.snapshot(root, status)["pending"] == [3]
    with pytest.raises(FileExistsError):
        web.submit(root, data)
    end = lab.ledger_at(root, 3)
    status.update(height=3, ledger=state_hash(end))
    info = web.snapshot(root, status)
    assert info["pending"] == []
    assert info["accounts"]["@anap"]["balance"] == "10225"
    with pytest.raises(ValueError, match="mudaram"):
        web.submit(root, data)


def test_qr_tracks_owner_and_instance(network):
    account = network[-1].resolve("@anap")
    assert b"<svg" in web.qr(account)
    assert web.request_code(account) != web.request_code(
        replace(account, instance="new")
    )
    assert web.request_code(account) == web.request_code(replace(account, balance=123))


def test_no_sending_while_stalled(network):
    root, status, data, _ = network
    status["warning"] = "sem quórum"
    with pytest.raises(ValueError, match="Aguarde"):
        web.submit(root, data)
    assert not list((root / "requests").iterdir())


def test_personal_payment_requires_terminal(network, monkeypatch):
    root, status, data, cp = network
    user = replace(cp.resolve("@joao"), instance="personal")
    cp = replace(cp, accounts=(user, *cp.accounts[1:]))
    status["ledger"] = data["ledger"] = state_hash(cp)
    monkeypatch.setattr(lab, "checked_ledger", lambda *_: cp)
    result = web.submit(root, data)
    command = result["command"].split()
    assert command[:2] == ["./lab", "assinar"]
    assert json.loads(base64.urlsafe_b64decode(command[2])) == data
    monkeypatch.setattr("builtins.input", lambda _: "n")
    with pytest.raises(ValueError, match="Cancelado"):
        web.submit(root, data, terminal=True)
    assert not list((root / "requests").iterdir())


def test_web_origin_and_token(network):
    with web.ThreadingHTTPServer(("127.0.0.1", 0), web.Handler) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            headers = {
                "Host": web.HOST,
                "Origin": "http://" + web.HOST,
                "X-Valins": web.TOKEN,
                "Content-Type": "application/json",
            }
            for override in (
                {"Host": "other"},
                {"Origin": "https://other"},
                {"X-Valins": "wrong"},
                {},
            ):
                conn = HTTPConnection(*server.server_address, timeout=4)
                conn.request("POST", "/pay", json.dumps(network[2]), headers | override)
                assert conn.getresponse().status == (403 if override else 200)
                conn.close()
        finally:
            server.shutdown()
            thread.join()


def test_scheduled_transfer_moves_to_history(network):
    root, status, data, _ = network
    assert web.submit(root, data) == {"height": 3}
    info = web.snapshot(root, status)
    assert len(info["queued"]) == 1
    op = info["queued"][0]
    assert (op["height"], op["sender"], op["receiver"], op["amount"]) == (
        3,
        "@joao",
        "@anap",
        "125",
    )
    assert op not in info["events"]
    status.update(height=3, ledger=state_hash(lab.ledger_at(root, 3)))
    info = web.snapshot(root, status)
    assert not info["queued"]
    assert info["events"][0] == op


def test_election_timeline():
    frames = web.election_timeline()
    assert frames[0]["blocks"] == [dict(height=1, turn=1, support=55)]
    assert frames[5]["checkpoint"] == 0
    assert frames[5]["blocks"][0] == dict(height=1, turn=6, support=100)
    assert frames[6]["checkpoint"] == 1 and frames[6]["time"] == 90000
    assert [block["turn"] for block in frames[6]["blocks"]] == [6, 5, 4, 3, 2, 1]
    assert frames[-1]["checkpoint"] == 7
