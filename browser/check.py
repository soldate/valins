"""Optional Chromium integration check. Uses ephemeral keys and a local ledger."""

import os
from pathlib import Path
from threading import Thread
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from valins import lab, web
from valins.block import state_hash


def check(root):
    for folder in (*lab.NAMES, "genesis"):
        (root / folder).mkdir()
    lab.initialize(root)
    initial = lab.genesis(root).checkpoint
    registry = {a.identity.node: a.instance for a in initial.accounts}

    def status():
        height = max(
            [1]
            + [int(f.name) for f in (root / "requests").iterdir() if f.name.isdecimal()]
        )
        cp = lab.ledger_at(root, height)
        return dict(
            height=height,
            node="n1",
            ledger=state_hash(cp),
            phase="teste",
            warning=None,
            quorum=cp.supply // 2 + 1,
            vote_weight=0,
            missing=0,
            supply=cp.supply,
            alerts={},
            representatives={
                a.identity.handle: registry[a.identity.node] for a in cp.accounts
            },
            balances={a.identity.handle: a.balance for a in cp.accounts},
            nonces={a.identity.handle: a.nonce for a in cp.accounts},
        )

    def accept(host, row):
        pk = initial.accounts[lab.NAMES.index(host)].identity.node
        return lab.accept_opening(
            lab.ledger_at(root, status()["height"]),
            pk,
            (root / host / "secret.key").read_bytes(),
            row,
        )

    lab.latest_status = status
    lab.request_acceptance = accept
    web.ROOT = root
    with (
        web.ThreadingHTTPServer(("127.0.0.1", 0), web.Handler) as server,
        sync_playwright() as p,
    ):
        web.HOST = "127.0.0.1:" + str(server.server_port)
        Thread(target=server.serve_forever, daemon=True).start()
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        page = browser.new_page(viewport={"width": 390, "height": 850})
        page.set_default_timeout(8000)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto("http://" + web.HOST)
        page.wait_for_selector("#pay:enabled")
        page.click("summary")
        password = "local test only 1234"
        page.fill("#password", password)
        page.fill("#repeat", password)
        with page.expect_download() as download:
            page.click("#openWallet")
        backup = root / "test.valins"
        download.value.save_as(backup)
        address = page.inner_text("#address").split()[-1]
        page.click("#lockWallet")
        page.set_input_files("#backupFile", backup)
        page.fill("#password", password)
        page.click("#openWallet")
        page.wait_for_selector("#opened")
        assert address in page.inner_text("#address")
        page.select_option("#bank", "n2")
        page.click("#firstCode")
        code = page.input_value("#code")
        page.click("#close")

        def pay(target, amount):
            page.click("#pay")
            page.fill("#target", target)
            page.fill("#value", amount)
            page.click("#form button")
            page.click("#confirm")

        pay(code, "10")
        page.select_option("#account", address)
        assert page.inner_text("#balance") == "10,00"
        page.click("#register")
        page.fill("#alias", "@maria")
        page.click("#naming button")
        page.click("#confirm")
        page.wait_for_selector('#balance:text-is("9,00")')
        assert page.input_value("#account") == "@maria"
        page.select_option("#bank", "n3")
        page.click("#changeBank")
        page.click("#confirm")
        page.wait_for_selector('#node:text-is("n3")')
        pay("@joao", "1,25")
        page.wait_for_selector('#balance:text-is("7,75")')
        assert status()["supply"] == 39900
        # A lost queue entry is not evidence of expiration before the checkpoint.
        page.evaluate("""() => {
            const a=account();
            remember(a.address,{from:a.instance,id:'unconfirmed',until:state.height+2});
            state.slot=state.height+2;
            render();
            if (!$('pay').disabled || !$('changeBank').disabled ||
                !$('notice').textContent.includes('checkpoint')) throw Error('early retry');
            state.height+=2;
            render();
            if ($('pay').disabled || !$('notice').textContent.includes('expirada'))
                throw Error('missing expiration');
        }""")
        assert not errors, errors
        browser.close()
        server.shutdown()


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        check(Path(temp))
