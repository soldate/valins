# [Valim — Dinheiro honesto](https://valins.com.br)

O Valim combina a rapidez do Pix, a meta de preço de uma stablecoin e a verificação descentralizada do Bitcoin. **Se a procura crescer, queremos que cresça o seu saldo e que o preço continue perto de R$ 1.**

- **Pagar no comércio.** Comprar um café de R$ 5 com 5 valins, em segundos, sem tarifa.
- **Participar da emissão.** Se você tem 100 valins e a rede aplica um aumento de 1%, seu saldo passa a 101 valins.
- **Distribuir o poder de voto.** Queremos centenas de nós independentes. Você escolhe quem representa seu saldo e pode trocar de representante.

O Valim é um experimento independente. Ainda não há moeda em circulação, garantia de conversão em reais ou promessa de rendimento.

| O que comparar | Real via Pix | Bitcoin na rede principal | Valim (proposta) |
|---|---|---|---|
| Quem recebe as novas unidades? | No crédito bancário, o tomador recebe um depósito e assume uma dívida. | Os mineradores que produzem blocos. | Você, na proporção do seu saldo após o lançamento. |
| Como nascem? | Bancos criam depósitos ao emprestar. O Pix transfere reais. | A mineração segue um limite de 21 milhões de bitcoins. | Acima de R$ 1, a rede pode aprovar até 1% a mais por emissão. |
| Quanto tempo leva? | Segundos. | Cerca de uma hora para seis confirmações, em média. | Meta de aviso imediato e confirmação em até seis minutos em condições normais. |
| Quanto custa transferir? | Em geral, grátis para pessoas físicas. | A taxa varia com a disputa por espaço nos blocos. | Zero de tarifa no protocolo. |
| Quem tem poder na rede? | O Banco Central define as regras do Pix. | Mineradores produzem blocos e nós verificam as regras. | O voto pesa pelo saldo representado. Distribuí-lo entre operadores independentes reduz a concentração. |

O aviso de pagamento é provisório. Os seis minutos são uma meta. A rede pode demorar mais ou parar. Consulte as referências sobre [criação de dinheiro](https://www.bankofengland.co.uk/explainers/how-is-money-created), [Pix](https://www.bcb.gov.br/meubc/faqs/p/quanto-o-cidadao-paga-para-usar-o-pix) e [Bitcoin](https://bitcoin.org/en/faq).

## Por que Valim em vez de real via Pix?

Gostamos do Pix. O que queremos mudar é quem recebe o dinheiro novo. Quando um banco concede crédito, o seu saldo não cresce junto com a quantidade de reais em circulação. Se os preços sobem, o mesmo saldo compra menos.

No Valim, a regra proposta vale para todos. A cada emissão, quem tem 100 valins recebe 1. Quem tem 1.000 recebe 10. Frações de centavo são descartadas. Quem tem menos de 1 valim recebe zero. Ninguém fica com a diferença.

## Por que Valim em vez de Bitcoin?

Queremos que o comerciante possa manter o preço do café e receber sem tarifa. Se a demanda por bitcoin aumenta, o preço pode subir. No Valim, a ideia é acomodar parte dessa demanda aumentando a quantidade que você possui. Mais unidades só representam mais poder de compra se mantiverem valor.

Se a cotação passar de R$ 1, os nós podem votar uma emissão. Aprovada, entra em vigor 1.440 blocos depois. Se a cotação cair, o protocolo não reduz saldos nem garante um preço mínimo. O [experimento de emissão](docs/EMISSAO.md) ainda usa a regra anterior de resíduos.

## Como começa e quem decide?

Na [fundação](docs/FUNDACAO.md), cada nó elegível receberá o mesmo valor por dia comprovado de operação antes do lançamento. Valor e data ainda estão em discussão. Testes não dão direito a moedas.

Depois, vence quem obtiver mais da metade do peso dos votos válidos recebidos por cada nó. Se 30 valins votarem, 15,01 bastam. Um nó isolado pode decidir sozinho. Se a rede se dividir, [pagamentos incompatíveis podem ser confirmados](docs/SIMULATION.md).

## Teste um pagamento no terminal

A versão 0.10 roda quatro nós locais com Docker Compose. Use apenas os saldos fictícios do laboratório.

```sh
./lab up
./lab status
# Quando height chegar a 1 ou mais
./lab pagar @joao @ana 12,50
# Confira os saldos após a altura indicada
./lab status
```

O envio assina o pedido. Aguarde a confirmação antes de enviar outro. Os saldos aparecem em centavos. Pagar todo o saldo encerra a conta. Para trocar de representante use `./lab trocar @joao n2`. Encerre com `./lab down` para preservar o histórico.

Veja o [manual do laboratório](docs/LAB.md), a [proposta completa](README-SISTEMA.md), a [especificação](docs/SPECIFICATION.md) e o [guia do operador](docs/OPERADOR.md).

## Executar com Docker Compose

```sh
docker compose run --rm --build demo
```

## Simular com atrasos sintéticos

```sh
docker compose run --rm --build demo valins simulate --runs 12 --seed 42
```

Confira o [método e os resultados](docs/SIMULATION.md).

## Desenvolver com Python 3.10 ou superior

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest -q
valins demo
```

Se faltar ensurepip, crie o ambiente com `python -m virtualenv .venv` após instalar virtualenv. Dependências diretas fixadas em pyproject.toml. A demonstração usa pqcrypto 1.0.0, reserva 20,00 de Ana para Bruno e conserva o total de 150,00. Consulte [formato das mensagens](docs/PROTOCOL.md), [segurança](docs/SECURITY.md) e [decisões pendentes](docs/OPEN_QUESTIONS.md).
