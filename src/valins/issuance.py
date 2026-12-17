"""Local quote policy and a disposable, signed issuance experiment."""

from contextlib import closing
from http.client import HTTPException
import json
import os
from urllib.request import urlopen
from urllib.parse import urlsplit
from .block import Window, LIMIT
from .consensus import Round, Journal
from .crypto import keygen
from .ledger import Account, Checkpoint, Identity, Policy, number

DEFAULT_URL = "https://valins.com.br/cotacao"


def quote(url=None):
    source = url or os.environ.get("VALINS_QUOTE_URL", DEFAULT_URL)
    try:
        if urlsplit(source).scheme != "https":
            return None
        with urlopen(source, timeout=4) as response:
            if urlsplit(response.geturl()).scheme != "https":
                return None
            raw = response.read(1025)
        if len(raw) > 1024:
            return None
        return number(json.loads(raw)["brl_centavos"], 1)
    except (HTTPException, OSError, KeyError, TypeError, ValueError):
        return None


def propose(window, price):
    if (
        price is None
        or number(price) <= 100
        or not window.projected.policy
        or window.projected.policy.due
    ):
        return None
    return window.append(issue=True)


def experiment(price):
    keys = [keygen() for _ in range(3)]
    accounts = tuple(
        Account(str(i), Identity(f"c{i}@lab", keygen()[0], pk), balance)
        for i, ((pk, _), balance) in enumerate(zip(keys, (1, 10199, 100)))
    )
    cp = Checkpoint("issue-lab", accounts, Policy(accounts[-1].identity))
    w = propose(Window(cp), price)
    if not w:
        print("Sem proposta. Cotação indisponível ou igual/inferior a R$ 1,00.")
        return
    for _ in range(LIMIT - 1):
        w = w.append()
    r = Round(w)
    with closing(Journal(":memory:")) as journal:
        for pk, sk in keys:
            r.opinion(journal, pk, sk, w.blocks[0].digest(), 15000)
        for pk, sk in keys:
            r.vote(journal, pk, sk, r.timing.maturity)
    w = r.advance(w, r.timing.maturity).append()
    due = w.checkpoint.policy.due
    print(
        f"Teste local | proposta aprovada na altura {w.height} | execução na altura {due}"
    )
    # No network or consensus simulated for intervening empty blocks.
    while w.height < due:
        w = w.advance_local(w.blocks[0].digest()).append()
    print(f"Oferta em centavos {cp.supply} → {w.checkpoint.supply}")
    for old, new in zip(cp.accounts, w.checkpoint.accounts):
        print(f"{old.identity.name} {old.balance} → {new.balance} centavos")
