from .block import Window, LIMIT
import argparse
from contextlib import closing
from .consensus import Journal, Round, VOTE
from .crypto import keygen, sign
from .ledger import Identity, Account, Checkpoint, Transfer, Signed


def money(n):
    return f"{n//100},{n%100:02d}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command", choices=["demo", "simulate", "emissao", "turnos", "comparar"]
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--max-delay-ms", type=int, default=500)
    parser.add_argument("--cycle-ms", type=int, default=60000)
    parser.add_argument("--turns", type=int, default=4)
    parser.add_argument("--interval-ms", type=int, default=15000)
    forwarding = parser.add_mutually_exclusive_group()
    forwarding.add_argument("--relay", action="store_true")
    forwarding.add_argument("--relay-final", action="store_true")
    parser.add_argument("--recovery-turns", type=int, default=0)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--quote-url")
    source.add_argument("--teste-centavos", type=int)
    args = parser.parse_args()
    if args.command == "comparar":
        from .elections import compare

        if args.runs < 1 or args.max_delay_ms < 0:
            parser.error("runs >= 1, max-delay-ms >= 0")
        return compare(args.runs, args.seed, args.max_delay_ms)
    if args.command == "turnos":
        from .elections import report

        if (
            args.recovery_turns < 0
            or args.turns < 2
            or args.runs < 1
            or args.max_delay_ms < 0
            or args.interval_ms <= 0
        ):
            parser.error(
                "recovery-turns >= 0, turns >= 2, runs >= 1, max-delay-ms >= 0, interval-ms > 0"
            )
        return report(args)
    if args.command == "emissao":
        from .issuance import experiment, quote

        if args.teste_centavos is not None:
            if args.teste_centavos < 1:
                parser.error("cotação inválida")
            print("Cotação fictícia em centavos", args.teste_centavos)
            return experiment(args.teste_centavos)
        return experiment(quote(args.quote_url))
    if args.command == "simulate":
        from .simulation import report

        if args.runs < 1 or args.max_delay_ms < 0 or args.cycle_ms <= 15000:
            parser.error("runs >= 1, max-delay-ms >= 0, cycle-ms > 15000")
        return report(args)
    node, primary = keygen()
    peer, secondary = keygen()
    ana, secret = keygen()
    bruno, _ = keygen()
    cp = Checkpoint(
        "demo",
        (
            Account("a", Identity("@anap", ana, node), 10000),
            Account("b", Identity("@bruno", bruno, peer), 5000),
        ),
    )
    print("Demonstração local descartável | Ana 100,00 | Bruno 50,00")
    t = Transfer("demo", "a", "b", 2000, 1, 1700000000000, 2)
    window = Window(cp).append(Signed(t, sign(secret, t.canonical())))
    view = window.view
    print(
        f"Ana disponível {money(view.available('a'))} | Bruno em trânsito {money(view.incoming('b'))}"
    )
    for _ in range(LIMIT - 1):
        window = window.append()
    first = window.blocks[0].digest()
    print("6 blocos provisórios | Hash do primeiro bloco", first)
    left, right = Round(window), Round(window)
    alternative = window.branch(0).append().blocks[0]
    left.register(alternative)
    right.register(alternative)
    with closing(Journal(":memory:")) as j1, closing(Journal(":memory:")) as j2:
        x = left.opinion(j1, node, primary, first, 0)
        delay = right.opinion_at(peer)
        y = right.opinion(j2, peer, secondary, alternative.digest(), delay)
        left.receive(y)
        right.receive(x)
        print(f"Opiniões divergentes em 0 e {delay} ms | relógio virtual")
        elapsed = left.timing.maturity
        one = left.vote(j1, node, primary, elapsed)
        two = right.vote(j2, peer, secondary, elapsed)
        print(
            f"Após {elapsed//1000} s virtuais | primeiro voto {left.weight(VOTE,first)} centavos | coletando votos"
        )
        left.receive(two)
        right.receive(one)
        elapsed = left.timing.tally_at
        end = left.advance(window, elapsed).checkpoint
        if end != right.advance(window, elapsed).checkpoint:
            raise RuntimeError("divergent checkpoints")
        print("Dois representantes concordaram com o mesmo checkpoint")
    print(
        "Consolidação local |",
        *(f"{a.identity.name} {money(a.balance)}" for a in end.accounts),
        "| Total",
        money(end.supply),
    )


if __name__ == "__main__":
    main()
