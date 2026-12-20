# [Valins — Dinheiro honesto](https://valins.com.br)

A rapidez do Pix, a meta de preço de uma stablecoin e a verificação descentralizada do Bitcoin.

**Se a procura crescer, queremos que cresça o seu saldo e que o preço continue perto de R$ 1.**[\*](#observações "Observações")

## 100 → 101 valins

Se você tem 100 valins e a rede aprova uma emissão de 1%, você recebe 1 valim.

- **Pagar sem tarifa.** A meta é comprar um café de R$ 5 com 5 valins, em segundos.
- **Receber sua parte.** Acima de R$ 1, a rede pode aprovar um aumento de 1% nos saldos.
- **Escolher quem vota por você.** Queremos centenas de nós independentes. Você pode trocar de representante quando quiser.

| O que comparar | Real via Pix | Bitcoin na rede principal | Valins (proposta) |
|---|---|---|---|
| Quem recebe as novas unidades? | No crédito bancário, o tomador recebe um depósito e assume uma dívida. | Os mineradores que produzem blocos. | Você, na proporção do seu saldo. |
| Como nascem? | Bancos criam depósitos ao emprestar. O Pix transfere reais. | A mineração segue um limite de 21 milhões de bitcoins. | Acima de R$ 1, a rede pode aprovar até 1% a mais por emissão. |
| Quanto tempo leva? | Segundos. | Cerca de uma hora para seis confirmações, em média. | Meta de aviso imediato. A votação do bloco leva um minuto em condições normais. |
| Quanto custa transferir? | Em geral, grátis para pessoas físicas. | A taxa varia com a disputa por espaço nos blocos. | Zero de tarifa no protocolo. |
| Quem tem poder na rede? | O Banco Central define as regras do Pix. | Mineradores produzem blocos e nós verificam as regras. | Você escolhe quem representa seu saldo na votação. |

## Por que Valins em vez de real via Pix?

Quando um banco cria dinheiro ao conceder crédito, seu saldo não aumenta junto. No Valins, a proposta é distribuir as novas unidades entre quem já tem a moeda.

## Por que Valins em vez de Bitcoin?

No Bitcoin, as novas unidades vão para os mineradores e a taxa de transferência varia com a demanda. Queremos que você receba sua parte e possa gastá-la sem tarifa.

### Quer operar um nó?

A proposta é contar os dias de operação dos nós de **1º a 28 de fevereiro de 2027** e distribuir os primeiros valins em **1º de março de 2027**, no lançamento. O cadastro de teste está aberto. A inscrição para a distribuição ainda não começou.

[Painel de nós](https://valins.com.br/nos/) · [Manual de instalação](docs/OPERADOR.md) · [Como serão distribuídos os primeiros valins](docs/FUNDACAO.md) · [Como funciona a votação](docs/CONSENSUS.md)

## Experimente a carteira no navegador

Com Docker Compose instalado, execute `./lab web` e abra [a carteira local](http://127.0.0.1:8787) no mesmo computador. Os saldos são fictícios.

Escolha `@anap`, clique em **Receber** e copie o código. Mude para `@joao`, clique em **Pagar**, cole o código e informe o valor. Confira o destino e aguarde o aviso de confirmação. Em **Caminho dos blocos**, acompanhe o pagamento até o checkpoint ou veja a [simulação de quatro turnos](docs/LAB.md#caminho-dos-blocos). Em **Rede → Acompanhar bloco**, confira os votos de cada nó. O pagamento aparecerá no extrato das duas contas.

Qualquer pessoa com acesso ao painel pode usar as quatro contas de demonstração. Em **Criar ou abrir carteira pessoal**, escolha uma senha e guarde o arquivo baixado. Escolha seu representante e compartilhe o código de recebimento. O primeiro depósito cria a conta sem nome. Se quiser, clique em **Comprar nome** para registrar seu próprio apelido por 1 valim. [Veja o passo a passo](docs/LAB.md#carteira-no-navegador). Encerre a rede e a interface com `./lab down`.

## Crie sua carteira de teste

Com Docker Compose instalado, execute `./lab up` e depois `./lab criar`. Escolha uma senha e guarde o identificador exibido. Troque `ID` pelo identificador nos dois comandos abaixo.

```sh
./lab backup ID "$HOME/maria.valins"
./lab receber ID n2
# Copie o código completo que começa por valins1: e substitua CODIGO
./lab pagar @joao CODIGO 10
# Após o depósito, substitua ENDERECO pelo endereço público que começa por v
./lab nome ENDERECO @maria
```

O depósito abre a conta sem nome. O registro opcional queima 1 valim e deixa 9 na conta. Quando a rede confirmar a compra, consulte `./lab extrato @maria`. Guarde o arquivo e a senha separadamente. Veja [como restaurar a carteira](docs/LAB.md#carteira-individual).

## Teste um pagamento no terminal

A versão 0.15.0 roda quatro nós locais com Docker Compose. Os nós [se conectam diretamente por WSS](docs/PEERS.md), trocam avisos e baixam lotes binários por HTTPS. Cada nó verifica as assinaturas dos demais. Use apenas os saldos fictícios do laboratório.

```sh
./lab up
./lab status
# Quando height chegar a 1 ou mais
./lab pagar @joao @anap 12,50
# Confira os saldos após a altura indicada
./lab status
```

O envio assina o pedido. Aguarde a confirmação antes de enviar outro pela mesma conta. Cada pedido vale para as próximas duas alturas, cerca de 30 segundos em condições normais. Se não entrar, aguarde o [checkpoint da última altura válida](docs/LAB.md#quando-posso-repetir-uma-operação) e confira o extrato antes de repetir. Os saldos aparecem em centavos. Ao zerar, a conta permanece por cerca de um dia sem nome ou um ano com nome. Para trocar de representante use `./lab trocar @joao n2`. Encerre com `./lab down` para preservar o histórico.

Veja o [manual do laboratório](docs/LAB.md), a [proposta completa](README-SISTEMA.md), a [especificação](docs/SPECIFICATION.md) e o [guia do operador](docs/OPERADOR.md).

## Executar com Docker Compose

```sh
docker compose run --rm --build demo
```

## Simular com atrasos sintéticos

```sh
docker compose run --rm --build demo valins turnos --runs 100 --seed 42 --relay --recovery-turns 4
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

#### Observações

Consulte as referências sobre [criação de dinheiro](https://www.bankofengland.co.uk/explainers/how-is-money-created), [Pix](https://www.bcb.gov.br/meubc/faqs/p/quanto-o-cidadao-paga-para-usar-o-pix) e [Bitcoin](https://bitcoin.org/en/faq), a [regra de emissão](docs/EMISSAO.md) e o [ensaio de divisão da rede](docs/SIMULATION.md).

**Preço e poder de compra.** R$ 1 é uma meta. Não há garantia de rendimento, poder de compra ou conversão em reais. Se a cotação cair, a política monetária não reduz seu saldo. O Valins é um projeto independente em laboratório, sem moeda em circulação.

**Emissão.** Acima de R$ 1, os nós podem propor uma emissão. Se aprovada, o crédito ocorre 1.440 blocos depois. Cada conta recebe 1% do saldo, arredondado para baixo em centavos. Quem tem menos de 1 valim recebe zero. Frações de centavo nunca são criadas. Por isso, o total emitido pode ficar abaixo de 1%. O laboratório ainda testa a regra anterior de resíduos.

**Prazo.** O aviso de pagamento é provisório. Na proposta atual, o voto definitivo começa aos 45 segundos e a apuração ocorre aos 60 segundos, além do tempo de fila. A rede pode demorar mais ou parar. No Bitcoin, a estimativa de uma hora considera seis confirmações na rede principal.

**Votação.** Blocos e emissões exigem apoio de mais da metade de todos os valins já consolidados. Saldos de representantes offline continuam no total. Sem quórum, as confirmações param. Votos duplos ainda podem causar decisões incompatíveis.

**Primeiros valins.** Na fundação, cada nó elegível receberá 24 valins por dia reconhecido, até 672 valins pelos 28 dias de fevereiro. O calendário e os critérios de comprovação ainda são provisórios. Os testes não dão direito a moedas.
