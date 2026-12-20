import pytest
from valins import lab, wallet
from valins.crypto import sign
from valins.ledger import DAY, Signed, Transfer

PASSWORD = "example password for test only"


@pytest.fixture(scope="module")
def blob():
    return wallet.create(PASSWORD)


def test_backup_and_restore(tmp_path, blob):
    with pytest.raises(ValueError):
        wallet.create("short")
    with pytest.raises(ValueError):
        wallet.unlock(blob, "another password")
    sk = wallet.unlock(blob, PASSWORD)
    assert sk not in blob
    one, two = tmp_path / "old", tmp_path / "new"
    one.mkdir()
    two.mkdir()
    key = wallet.store(one, blob)
    assert wallet.store(two, wallet.find(one, key[:12])) == key
    assert wallet.unlock(wallet.find(two, key), PASSWORD) == sk
    for bad in [blob[:-1], blob[:-1] + bytes([blob[-1] ^ 1]), b"wrong"]:
        with pytest.raises(ValueError):
            wallet.store(two, bad)
    assert wallet.find(two, key) == blob
    with pytest.raises(ValueError):
        wallet.find(two, "../secret")


def test_individual_account(tmp_path, blob, monkeypatch, capsys):
    for name in (*lab.NAMES, "genesis", "vault"):
        (tmp_path / name).mkdir()
    lab.initialize(tmp_path)
    key = wallet.store(tmp_path / "vault", blob)
    initial = lab.genesis(tmp_path)
    nodes = {a.identity.node: a.instance for a in initial.checkpoint.accounts}

    def status():
        return dict(
            height=h,
            balances={a.identity.handle: a.balance for a in cp.accounts},
            nonces={a.identity.handle: a.nonce for a in cp.accounts},
            representatives={
                a.identity.handle: nodes[a.identity.node] for a in cp.accounts
            },
        )

    def accept(host, record):
        pk = next(pk for pk, n in nodes.items() if n == host)
        sk = (tmp_path / host / "secret.key").read_bytes()
        with pytest.raises(ValueError):
            lab.accept_opening(cp, pk, sk, [*record[:-1], "00"])
        return lab.accept_opening(cp, pk, sk, record)

    monkeypatch.setattr(lab, "request_acceptance", accept)
    monkeypatch.setattr(wallet, "prompt", lambda: PASSWORD)
    h = 1
    cp = lab.ledger_at(tmp_path, h)

    def submit(*args):
        nonlocal cp, h
        h = lab.schedule(
            tmp_path, args[0], args[1], status(), *args[2:], refresh=status
        )
        cp = lab.ledger_at(tmp_path, h)

    code = wallet.receive_code(
        blob, PASSWORD, initial.checkpoint.accounts[1].identity.node
    )
    address = "v" + key
    submit("@joao", code, "10")
    assert cp.resolve(address).balance == 1000
    assert cp.resolve(address).identity.owner == wallet.public(blob)
    assert cp.supply == 40000
    submit(address, "@maria", None, True)
    old = cp.resolve("@maria")
    assert cp.supply == 39900 and old.balance == 900
    assert old == cp.resolve(address)
    with pytest.raises(ValueError):
        submit(address, "@outra", None, True)
    submit("@maria", "n3")
    submit("@anap", code, "2")
    assert nodes[cp.resolve("@maria").identity.node] == "n3"
    submit("@maria", "@anap", "11")
    assert cp.resolve("@maria").zero_since == h
    lab.statement(tmp_path, "@maria", status())
    result = capsys.readouterr().out
    assert "registro @maria" in result and "1100 centavos" in result
    h += 365 * DAY
    cp = lab.ledger_at(tmp_path, h)
    with pytest.raises(ValueError):
        cp.resolve("@maria")
    submit("@joao", code, "1")
    assert cp.resolve(address).instance != old.instance
    op = Transfer("lab", old.instance, "n2", 1, 1, 1000, 2)
    with pytest.raises(ValueError):
        cp.propose(Signed(op, sign(wallet.unlock(blob, PASSWORD), op.canonical())))


def test_cli_vault(tmp_path, blob, monkeypatch, capsys):
    folder = tmp_path / "vault"
    folder.mkdir()
    key = wallet.store(folder, blob)
    lab.run_wallet(tmp_path, "carteiras", [])
    assert capsys.readouterr().out.strip() == key[:12]
    monkeypatch.setattr(wallet, "prompt", lambda: PASSWORD)
    lab.run_wallet(tmp_path, "conferir", [key[:12]])
    assert "conferidas" in capsys.readouterr().out


def test_ledger_disagreement(tmp_path):
    for name in (*lab.NAMES, "genesis"):
        (tmp_path / name).mkdir()
    lab.initialize(tmp_path)
    with pytest.raises(ValueError, match="divergente"):
        lab.checked_ledger(tmp_path, {"height": 1, "ledger": "unexpected"})
