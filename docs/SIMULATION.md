# Eleições sobrepostas em seis turnos de quinze segundos

O padrão do simulador é abrir uma altura a cada quinze segundos. O representante anuncia uma ponta por turno. Essa escolha apoia todos os ancestrais do caminho. Para cada bloco, há cinco escolhas provisórias e uma definitiva. A carteira continua usando o [consenso anterior](CONSENSUS.md).

| Tempo virtual | Primeiro bloco | Segundo bloco | Terceiro bloco |
|---|---|---|---|
| 0 s | 1º turno | | |
| 15 s | 2º turno | 1º turno | |
| 30 s | 3º turno | 2º turno | 1º turno |
| 45 s | 4º turno | 3º turno | 2º turno |
| 60 s | 5º turno | 4º turno | 3º turno |
| 75 s | Voto definitivo | 5º turno | 4º turno |
| 90 s | Apuração | Voto definitivo | 5º turno |
| 105 s | | Apuração | Voto definitivo |
| 120 s | | | Apuração |

## Reproduzir

Para o padrão atual, execute `valins turnos --runs 1000 --seed 42`. Os comandos abaixo reproduzem os ensaios históricos.

Com o projeto instalado em modo editável, execute os comandos abaixo. Use também `--max-delay-ms 12000` para o cenário de atrasos longos.

```sh
valins turnos --runs 1000 --seed 42 --interval-ms 10000
valins turnos --runs 1000 --seed 42 --turns 4 --interval-ms 15000
valins turnos --runs 1000 --seed 42 --turns 3 --interval-ms 20000
```

## Resultados sem repasse nem recuperação

Quantidade de ensaios em que todos os cinco representantes confirmaram os três primeiros blocos dentro dos respectivos prazos. Cada célula representa 1.000 ensaios. A primeira apuração ocorre aos 60 segundos nas três configurações.

| Configuração | Até 500 ms | Até 500 ms e perda de 20% | Até 12 s | Até 12 s e perda de 20% |
|---|---:|---:|---:|---:|
| 6 × 10 s | 1.000 | 426 | 568 | 84 |
| 4 × 15 s | 1.000 | 407 | 1.000 | 406 |
| 3 × 20 s | 1.000 | 358 | 1.000 | 330 |

Em 6 × 10 s, com até 500 ms de atraso e perda de 20%, o primeiro bloco obteve maioria dos votos emitidos nos 1.000 ensaios. Em 232 deles, pelo menos um nó ativo não reuniu essa maioria até o prazo. O ensaio termina na primeira apuração incompleta. Um atraso local não demonstra uma parada definitiva. Em divisão permanente 55/45, só o lado de 55% confirma. Em 50/50, nenhum lado confirma.

## Repasse e recuperação de votos

Os testes abaixo usam cinco representantes, seis turnos de dez segundos e a mesma maioria absoluta. Os nós fazem a primeira apuração aos 60 segundos virtuais e as duas seguintes aos 70 e 80 segundos. Com quatro turnos extras, o limite do ensaio é 120 segundos. A carteira local continua com o consenso anterior.

```sh
valins turnos --runs 1000 --seed 42 --interval-ms 10000 --recovery-turns 4
valins turnos --runs 1000 --seed 42 --interval-ms 10000 --recovery-turns 4 --relay
valins turnos --runs 1000 --seed 42 --interval-ms 10000 --recovery-turns 4 --relay-final
```

Para testar atrasos longos, acrescente `--max-delay-ms 12000`. Sem `--recovery-turns`, o ensaio termina na primeira apuração em que algum nó ativo ficou para trás. Com um valor positivo, um nó atrasado pede votos aos pares assim que perde um prazo, inclusive antes do fim dos três blocos. Os turnos extras limitam a observação e não alteram a validade dos votos.

- **Envio direto.** Cada representante envia a própria ponta aos demais.
- **Repasse.** Quem recebe a primeira cópia diretamente do autor também a envia aos outros pares. Uma cópia encaminhada não gera nova retransmissão. Cada origem conta uma única vez por turno.
- **Repasse definitivo.** A mesma regra vale a partir do sexto turno. O ganho de tráfego está no aquecimento. Depois, toda ponta contém um voto definitivo.
- **Recuperação.** O nó sem quórum mantém seu voto original e pede as mensagens ausentes daquele turno. Cada par responde com o que conhecia quando a consulta foi iniciada. Pedidos e respostas também podem atrasar ou se perder. O nó confere cada altura em ordem e pode aplicar vários quóruns já formados na mesma apuração. Os outros nós continuam sem esperar o atrasado.

### Resultados com perda independente de 20% das mensagens

Cada linha reúne 1.000 ensaios. “No prazo” exige os três blocos confirmados por todos os ativos em cada prazo original. A coluna seguinte inclui os que recuperaram o atraso. A média de envios conta tentativas de entrega, incluindo as perdidas, os repasses e os pedidos de recuperação. Não mede bytes ou capacidade real de rede.

| Atraso máximo | Repasse | No prazo | Até 120 s | Envios médios |
|---|---|---:|---:|---:|
| 500 ms | Nenhum | 426 | 1.000 | 168,6 |
| 500 ms | Todos os turnos | 996 | 1.000 | 444,7 |
| 500 ms | Só definitivos | 996 | 1.000 | 266,9 |
| 12 s | Nenhum | 84 | 999 | 190,9 |
| 12 s | Todos os turnos | 612 | 1.000 | 445,9 |
| 12 s | Só definitivos | 619 | 1.000 | 267,3 |

A pequena diferença entre 612 e 619 não demonstra superioridade. As cópias percorrem links com atrasos e perdas sorteados. Os fluxos de sorteio de envio direto, repasse e recuperação são separados. Quando um nó fica atrasado, a sequência de envios pode mudar.

### O que a reconexão resolve

Em uma divisão 55/45 até a primeira apuração, com atraso de até 500 ms e sem perdas adicionais, dois nós consolidaram o primeiro bloco aos 60 segundos. Aos 70, os outros três recuperaram o primeiro bloco e já tinham votos suficientes para o segundo. Todos fecharam o terceiro aos 80. O ensaio registra atraso no primeiro prazo, embora termine com todos sincronizados.

Em uma divisão 50/50 mantida até o voto definitivo, os dois lados assinaram caminhos diferentes. Mesmo após a reconexão, nenhum reuniu maioria em qualquer dos 1.000 ensaios. Reenviar uma assinatura não muda seu conteúdo. O simulador não autoriza votar de novo nem reduz o quórum.

## Comparação com turnos fixos de 10 e 15 segundos

O número de turnos é fixo. A eleição não ganha turnos provisórios adicionais em caso de impasse. A janela de recuperação apenas permite buscar votos e confirmar alturas atrasadas, sem reabrir a decisão de quem já votou.

```sh
valins comparar --runs 1000 --seed 42 --max-delay-ms 500
valins comparar --runs 1000 --seed 42 --max-delay-ms 12000
```

Cada comando executa seis configurações com repasse em todos os turnos, perda independente de 20% por envio e cinco representantes. Há três cenários por configuração, com 1.000 ensaios cada. Sem corte, os pesos são 30, 25, 20, 15 e 10. Com corte, são 25, 25, 20, 15 e 15. Os dois primeiros ficam separados dos outros três desde o início por 20 ou 30 segundos virtuais. O corte bloqueia os envios entre os grupos até o instante da reconexão.

### Pontualidade sem corte

Ensaios em que todos os nós confirmaram cada bloco no prazo. Os três primeiros blocos e os quatro primeiros pertencem ao mesmo ensaio. O primeiro prazo é o número de turnos multiplicado pela duração. O quarto vence três intervalos depois do primeiro.

| Turnos | Primeiro prazo | Quarto prazo | 3 blocos até 500 ms | 4 blocos até 500 ms | 3 blocos até 12 s | 4 blocos até 12 s |
|---|---:|---:|---:|---:|---:|---:|
| 3 × 10 s | 30 s | 60 s | 993 | 992 | 539 | 446 |
| 3 × 15 s | 45 s | 90 s | 993 | 992 | 967 | 962 |
| 4 × 10 s | 40 s | 70 s | 993 | 990 | 573 | 488 |
| 4 × 15 s | 60 s | 105 s | 993 | 990 | 974 | 968 |
| 6 × 10 s | 60 s | 90 s | 996 | 996 | 612 | 514 |
| 6 × 15 s | 90 s | 135 s | 996 | 996 | 983 | 977 |

Com até 12 segundos de atraso, as três configurações de 15 segundos e a de 6 × 10 s completaram os quatro blocos nos 1.000 ensaios quando admitimos até 60 segundos de recuperação após o quarto prazo. O ensaio verifica apenas quatro blocos. Em regime contínuo, passar de 10 para 15 segundos reduz de seis para quatro as alturas abertas por minuto.

### Primeiro bloco sem maioria definitiva

Número de ensaios em que nenhuma proposta obteve votos definitivos emitidos acima de 50% do total. Aqui, valores menores são melhores. Uma assinatura que ainda está em trânsito conta para esta métrica, mesmo que não tenha chegado a todos os nós.

| Turnos | Corte 20 s, atraso até 500 ms | Corte 30 s, atraso até 500 ms | Corte 20 s, atraso até 12 s | Corte 30 s, atraso até 12 s |
|---|---:|---:|---:|---:|
| 3 × 10 s | 1.000 | 1.000 | 1.000 | 1.000 |
| 3 × 15 s | 1.000 | 1.000 | 872 | 1.000 |
| 4 × 10 s | 2 | 1.000 | 56 | 1.000 |
| 4 × 15 s | 2 | 2 | 2 | 6 |
| 6 × 10 s | 0 | 0 | 0 | 0 |
| 6 × 15 s | 0 | 0 | 0 | 0 |

O simulador escolhe o voto no começo de cada turno. Com 4 × 10 s, um corte de 30 segundos termina no instante do voto definitivo. O primeiro envio entre grupos ocorre tarde demais para mudar essa escolha. Em 4 × 15 s, há uma troca provisória aos 30 segundos antes da decisão aos 45. Em 6 × 10 s, há duas, aos 30 e aos 40.

O efeito depende do instante do corte. Em 3 × 15 s com corte de 20 segundos, alguns repasses das mensagens emitidas aos 15 segundos só ocorrem após a reconexão quando o atraso é longo. Isso explica por que o atraso maior às vezes ajuda neste modelo. Não se deve interpretar as contagens como probabilidades de falha da rede pública.

## Limites do modelo

O simulador usa pesos fixos de 30, 25, 20, 15 e 10. A cada altura, os dois primeiros preferem a mesma opção para o novo bloco, o terceiro e o quarto preferem outra e o quinto prefere uma terceira. Isso já dá 55% ao candidato inicial em condições normais. Não há uma janela exclusiva para o líder. As preferências iniciais são hipóteses, não medições.

Antes de propor uma ponta, cada nó percorre os ramos a partir do checkpoint, escolhendo o filho com maior apoio em cada bifurcação. Empates usam o menor identificador. Só vale a última ponta recebida de cada representante. Se faltar um descendente, o nó preenche a lacuna com sua própria proposta. Só os votos do turno final contam para a apuração daquela altura, exigindo mais da metade do peso total.

Os links têm atraso uniforme e perdas independentes. Não há tráfego real, congestionamento causado pelos próprios repasses, assinatura criptográfica, votos duplos, transações nem correção de censura. O tempo avança por turnos. Recuperar votos de um nó conectado não simula restaurar um servidor que perdeu o disco. Estes resultados não estimam o tempo de funcionamento de uma rede pública.

## Simulação anterior de uma altura na v0.11.1

Execute `valins simulate --runs 3 --seed 42`. A tabela mostra três rodadas por cenário com repasse e preferência de seis segundos. Cada confirmação conta um nó que avançou até a apuração de uma altura.

| Cenário | Confirmações por oportunidades | Rodadas com históricos conflitantes |
|---|---:|---:|
| Normal | 15/15 | 0 |
| Partição 55/45 | 6/15 | 0 |
| Líder de 30% ausente | 12/12 | 0 |
| Líder de 50% ausente | 0/12 | 0 |

Na divisão 55/45, apenas os dois representantes com 30% e 25% alcançaram juntos a maioria absoluta. O simulador usa atrasos sintéticos e não introduz votos duplos nesses cenários. Veja os [limites da regra](CONSENSUS.md).

## Resultados históricos da v0.8 com maioria dos participantes

Use `valins simulate --runs 3 --seed 42`. A apuração observa os votos recebidos até o fim do sétimo ciclo. O simulador de uma altura registra o resultado nesse instante, sem aguardar votos adicionais. Com preferência de seis segundos e repasse, as três rodadas de partição 55/45 produziram 15 confirmações locais em 15 oportunidades e **três históricos conflitantes em três rodadas**. Na ausência do líder com 50%, os quatro restantes avançaram nas três rodadas sem conflito observado.

As medições a seguir são históricas. Usavam o limiar anterior de mais de dois terços da oferta e não representam o consenso atual.

## Simulação local v0.5

Execute `valins simulate --runs 12 --seed 42 --max-delay-ms 500 --cycle-ms 60000`. Cada rodada começa do zero e decide uma única altura. Os representantes usam o núcleo real de verificação e assinatura, cada qual com sua visão e diário em memória. O tempo para executar criptografia não entra no relógio virtual.

Os cinco pesos são 30, 25, 20, 15 e 10. Os dois primeiros preferem um candidato e os demais preferem outro. Ambos os blocos válidos já estão disponíveis em todos os nós. A semente sorteia qual posição na ordem dos hashes cabe a cada grupo. As chaves continuam aleatórias. No último cenário o primeiro peso sobe para 70 de 140 e seu representante fica desligado.

Cada par de esperas usa os mesmos sorteios de atraso uniforme por direção e fase, perda e intervalo aleatório de opinião. A espera de 3 ou 6 segundos desloca apenas o envio das opiniões dos demais nós. Ela só afeta a decisão se mudar quais mensagens chegam até o prazo de seis ciclos. O líder pode opinar imediatamente. A partição bloqueia toda comunicação entre os dois grupos. No cenário extremo o atraso máximo de cada mensagem é igual à maturação. Os votos entregues após a maturação ainda contam. No modo direto, cada remetente envia a mensagem uma vez para cada par ativo.

## Envio direto — resultado local de 12 rodadas por configuração

As duas esperas produziram as mesmas contagens agregadas. Cada confirmação representa um nó ativo que conseguiu avançar em uma rodada. Uma divisão significa votos finais diferentes, mesmo que exista quórum. Um conflito significa que nós consolidaram blocos incompatíveis na mesma rodada.

| Cenário | Confirmações por oportunidades | Rodadas divididas | Conflitos |
|---|---:|---:|---:|
| Até 500 ms | 60/60 | 0 | 0 |
| Até 360 s | 60/60 | 0 | 0 |
| Perda independente de 20% | 22/60 | 10 | 0 |
| Partição 55/45 | 0/60 | 12 | 0 |
| Ausência de 30% | 48/48 | 0 | 0 |
| Ausência de 50% | 0/48 | 0 | 0 |

A última confirmação é o maior tempo virtual observado entre os que avançaram. Uma rodada sem confirmação não entra nesse máximo. A amostra não estima disponibilidade anual. Faltam propagação de blocos, retransmissão, congestionamento, relógios divergentes e medições entre máquinas. A comparação não permite escolher o prazo de preferência para a internet.

## Repasse de opiniões e votos

O comando compara os modos direto e repasse. Em cada par, a distribuição dos saldos, as opiniões iniciais, os instantes de divulgação, os atrasos e as perdas diretas são iguais. As tentativas adicionais têm sorteios próprios e respeitam a mesma partição. A fila processa os eventos pela ordem de chegada, somando os atrasos de cada trecho.

Ao receber a primeira cópia válida, o nó encaminha a mensagem assinada original aos demais pares, excluindo o autor e o remetente imediato. Cada nó ignora as cópias idênticas seguintes na mesma fase. Opiniões posteriores ao prazo não entram na decisão. Os votos continuam circulando mesmo depois da confirmação local. As colunas de envios contam tentativas, inclusive as perdidas. As cópias ignoradas contam apenas entregas processadas.

A retransmissão alcança todos os pares elegíveis. Com cinco nós, há 40 tentativas diretas e até 120 repasses por rodada. Para redes maiores, o número de repasses pode crescer com o cubo da quantidade de nós. O simulador não modela saturação da rede, taxas de transferência ou o custo em bytes. Todos já conhecem os blocos e os nós seguem o protocolo.

## Comparação com 20% de perda

Em 12 rodadas por configuração, tanto com 3 quanto com 6 segundos de preferência, obtivemos os seguintes resultados por tempo de espera.

| Modo | Confirmações | Rodadas divididas | Tentativas de envio | Cópias ignoradas |
|---|---:|---:|---:|---:|
| Direto | 22/60 | 10 | 480 | 0 |
| Repasse | 60/60 | 0 | 1.713 | 891 |

Nos demais cenários, o repasse manteve as contagens de confirmações e de rodadas divididas da tabela de envio direto. Não houve checkpoints incompatíveis nas 288 rodadas. Os resultados valem para esta amostra de atrasos e perdas independentes.
