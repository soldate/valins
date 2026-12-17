# [Valins](https://valins.com.br)

**Nossa meta é que 1 valim valha perto de R$ 1,00.** Queremos a rapidez e a gratuidade de um Pix. Se a demanda elevar a cotação acima de um real, os nós poderão propor um aumento de até 1% da oferta.

| O que comparar | Real via Pix | Bitcoin na rede principal | Valim (proposta) |
|---|---|---|---|
| Compromisso de emissão | Por dívida, entre outras formas. Ao conceder crédito, os bancos criam depósitos em reais. | Até 21 milhões de bitcoins. Novas unidades são criadas pela mineração. | Após a fundação, cada aprovação autoriza até 1% a mais, com execução 1.440 blocos depois (cerca de 24 horas no ritmo previsto). |
| Quem recebe primeiro? | No empréstimo, quem toma o crédito recebe o depósito e assume a dívida. | O minerador que produz o bloco recebe as novas unidades. | Na fundação, nós elegíveis por dia comprovado. Depois, cada conta recebe 1% do saldo em centavos inteiros, sem repasse das frações. |
| Rapidez | O dinheiro chega em segundos. | A primeira confirmação pode levar minutos ou mais. | A meta é receber em segundos. O protótipo ainda exige seis ciclos de discussão e um de coleta de votos. |
| Taxa de transferência | Em regra, grátis para pessoas físicas. | A taxa varia conforme a demanda por espaço nos blocos. | Sem taxa obrigatória no protocolo. |
| Quem verifica? | As instituições participantes e o Banco Central operam o Pix. | Nós independentes verificam as regras da rede. | Os nós verificam as regras e votam com o peso dos saldos que representam. |

O Pix transfere reais. A [criação de depósitos pelo crédito](https://www.bankofengland.co.uk/explainers/how-is-money-created) ocorre no sistema bancário. A comparação com o [Bitcoin](https://bitcoin.org/pt_BR/faq) considera a rede principal. **O Valins é um projeto independente em fase de laboratório**, sem emissão estatal, integração ao Pix ou dinheiro real em circulação.

## Como nascem os primeiros valins?

A proposta é contar **dias de operação comprovada antes do lançamento**. Cada nó elegível recebe na gênese o mesmo valor por dia reconhecido. Quem começa mais cedo pode acumular mais dias. A regra vale igualmente para o criador e para os demais participantes. A oferta inicial será a soma desses saldos.

Por exemplo, um nó com 90 dias receberia 900 valins a 10 por dia ou 9.000 a 100 por dia. **Os dois valores estão em discussão.** Não há data de lançamento, inscrições ou contagem em curso. Os testes de hoje não dão direito a moedas.

Cada nó fundador deverá ter domínio próprio, IPv4 público exclusivo entre os participantes e chave própria. Uma pessoa poderá operar vários nós. A contagem termina na gênese. Depois disso, abrir um banco não cria valins.

No [laboratório](docs/LAB.md), execute `./lab up`, aguarde o primeiro bloco e use `./lab trocar @joao n2`. Confira a mudança com `./lab status`.

Leia a [proposta de fundação](docs/FUNDACAO.md) e o [guia do operador](docs/OPERADOR.md), com planejamento da hospedagem e da atualização diária automática. Hoje a atualização do laboratório é manual.

## O que queremos preservar

O dinheiro eletrônico é uma das grandes facilidades da vida moderna. Do sofá de casa, você pode comprar um produto de uma loja do Brasil, dos Estados Unidos ou da China. Para quem compra, o gesto é quase o mesmo. Escolher o produto, conferir o preço e confirmar o pagamento. Imagine fazer isso enviando notas pelo correio.

Boa parte do dinheiro que usamos já existe como saldo em conta. Em alguns países, é quase todo ele. No Reino Unido, por exemplo, o [Banco da Inglaterra estima que 96% do dinheiro seja eletrônico](https://www.bankofengland.co.uk/explainers/what-is-money).

No Brasil, nossa referência para pagamentos é o Pix. O dinheiro chega em segundos e, em regra, [pessoas físicas podem transferir sem pagar tarifa](https://www.bcb.gov.br/meubc/faqs/p/quanto-o-cidadao-paga-para-usar-o-pix). É essa experiência que queremos para o valim.

## Quem recebe o dinheiro novo?

Para criar dinheiro eletrônico, ninguém precisa imprimir uma única nota. Basta registrar novos saldos. Há regras e limites para fazer isso, mas a facilidade técnica de criar unidades deixa uma pergunta que consideramos central. **Quem recebe essas unidades e o que acontece com quem já tinha dinheiro?**

### O real como referência

Queremos que um comerciante que cobra R$ 50 possa pensar em algo próximo de 50 valins. Isso é uma meta de preço, sem garantia de conversão, juros ou poder de compra. Aumentar a quantidade de valins pode aliviar a pressão de alta. Se a cotação cair, a política monetária nunca reduz os saldos.

Acima de R$ 1,00, cada nó pode propor uma emissão de **até 1% da base monetária**. A aprovação exige o mesmo quórum dos blocos, mais da metade do peso dos votos definitivos válidos recebidos localmente. O crédito ocorre 1.440 blocos depois, cerca de 24 horas com blocos de um minuto. Uma parada prolonga a espera.

### O que acontece com as frações de centavo?

Na regra proposta, cada conta recebe 1% de seu saldo arredondado para baixo em centavos. Quem tem 0,01 valim recebe zero. Quem tem 101,99 recebe 1,01. Com essas duas contas, a oferta passa de 102,00 para 103,01 valins. O centavo que faltaria para completar 1% **nunca é criado**. Ninguém recebe a diferença e a conta não guarda resíduos.

O [laboratório v0.9](docs/EMISSAO.md) ainda executa a regra anterior de crédito do resíduo a uma conta de teste. A mudança acima está documentada para a próxima implementação.

## O que aprendemos com o Bitcoin

Em 2009, [Satoshi Nakamoto questionou a confiança que depositamos nos bancos centrais para preservar o valor da moeda](https://satoshi.nakamotoinstitute.org/posts/p2pfoundation/1/). O Bitcoin mostrou que participantes independentes podem verificar juntos se as regras de uma moeda estão sendo cumpridas.

Nossa avaliação é que o Bitcoin vai longe demais na tentativa de dispensar a confiança em intermediários. Para pagar o almoço, achamos pouco prático ter de avaliar tarifas e decidir quantas confirmações esperar. Queremos aproveitar a verificação descentralizada e preservar a facilidade que já encontramos no dinheiro estatal eletrônico.

O Valins é uma proposta independente. O valim não é emitido pelo Estado e o projeto não integra o Pix. A ideia é que só o titular possa autorizar gastos e que vários computadores, chamados **nós**, confiram as operações e cheguem a um acordo sobre os saldos. Se perderem esse acordo, a rede pode parar. Em casos excepcionais, os operadores poderão precisar coordenar a recuperação.

## Quem decide?

Cada conta, como `@joao`, escolhe um representante para votar com o peso do seu saldo. Se o banco sair do ar, só o titular pode assinar a troca. Ele mantém o nome e o dinheiro, mesmo que o banco antigo nunca volte. A troca precisa ser confirmada pela rede.

Quem tem várias contas pode distribuir o saldo entre representantes diferentes. Só entra na apuração o patrimônio que votou. Se 30 dos 100 valins participarem, 15,01 bastam. Um único representante isolado pode decidir sozinho. Em uma divisão da rede, dois grupos podem confirmar pagamentos incompatíveis mesmo seguindo as regras. [Veja o ensaio de partição](docs/SIMULATION.md).

## O que já funciona

A **v0.9 é um laboratório local**. Quatro nós em containers separados verificam um pagamento de teste, assinam votos e recuperam o histórico depois de uma interrupção. Não há dinheiro real ou rede pública. Pagamentos instantâneos e sem tarifa são objetivos do projeto. Para testar a emissão localmente com cotação fictícia de R$ 1,01, execute `docker compose run --rm --build demo valins emissao --teste-centavos 101`.

No [laboratório](docs/LAB.md), execute `./lab up`, aguarde o primeiro bloco e use `./lab trocar @joao n2`. Confira a mudança com `./lab status`.

Leia a [proposta completa](README-SISTEMA.md), a [especificação técnica](docs/SPECIFICATION.md) e os [limites de segurança](docs/SECURITY.md).

## Laboratório com quatro nós

Em um terminal com shell POSIX e Docker Compose v2 ou superior, execute `./lab up` e depois `./lab status`. Use `./lab down` para encerrar preservando os volumes. Veja [como testar uma interrupção](docs/LAB.md). A rede é interna e usa dados descartáveis.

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
