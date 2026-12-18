# Eleições sobrepostas em seis turnos de dez segundos

A primeira hipótese de teste é abrir uma altura a cada dez segundos. O representante anuncia uma ponta por turno. Essa escolha apoia todos os ancestrais do caminho. Para cada bloco, há cinco escolhas provisórias e uma definitiva. A carteira continua usando o [consenso anterior](CONSENSUS.md).

| Tempo virtual | Primeiro bloco | Segundo bloco | Terceiro bloco |
|---|---|---|---|
| 0 s | 1º turno | | |
| 10 s | 2º turno | 1º turno | |
| 20 s | 3º turno | 2º turno | 1º turno |
| 30 s | 4º turno | 3º turno | 2º turno |
| 40 s | 5º turno | 4º turno | 3º turno |
| 50 s | Voto definitivo | 5º turno | 4º turno |
| 60 s | Apuração | Voto definitivo | 5º turno |
| 70 s | | Apuração | Voto definitivo |
| 80 s | | | Apuração |

## Reproduzir

Com o projeto instalado em modo editável, execute os comandos abaixo. Use também `--max-delay-ms 12000` para o cenário de atrasos longos.

```sh
valins turnos --runs 1000 --seed 42
valins turnos --runs 1000 --seed 42 --turns 4 --interval-ms 15000
valins turnos --runs 1000 --seed 42 --turns 3 --interval-ms 20000
```

## Resultados

Quantidade de ensaios em que todos os cinco representantes confirmaram os três primeiros blocos dentro dos respectivos prazos. Cada célula representa 1.000 ensaios. A primeira apuração ocorre aos 60 segundos nas três configurações.

| Configuração | Até 500 ms | Até 500 ms e perda de 20% | Até 12 s | Até 12 s e perda de 20% |
|---|---:|---:|---:|---:|
| 6 × 10 s | 1.000 | 426 | 568 | 84 |
| 4 × 15 s | 1.000 | 407 | 1.000 | 406 |
| 3 × 20 s | 1.000 | 358 | 1.000 | 330 |

Em 6 × 10 s, com até 500 ms de atraso e perda de 20%, o primeiro bloco obteve maioria dos votos emitidos nos 1.000 ensaios. Em 232 deles, pelo menos um nó ativo não reuniu essa maioria até o prazo. O ensaio termina na primeira apuração incompleta. Um atraso local não demonstra uma parada definitiva. Em divisão permanente 55/45, só o lado de 55% confirma. Em 50/50, nenhum lado confirma.

## Limites do modelo

O simulador usa pesos fixos de 30, 25, 20, 15 e 10. A cada altura, os dois primeiros preferem a mesma opção para o novo bloco, o terceiro e o quarto preferem outra e o quinto prefere uma terceira. Isso já dá 55% ao candidato inicial em condições normais. Não há uma janela exclusiva para o líder. As preferências iniciais são hipóteses, não medições.

Antes de propor uma ponta, cada nó percorre os ramos a partir do checkpoint, escolhendo o filho com maior apoio em cada bifurcação. Empates usam o menor identificador. Só vale a última ponta recebida de cada representante. Se faltar um descendente, o nó preenche a lacuna com sua própria proposta. Só os votos do turno final contam para a apuração daquela altura, exigindo mais da metade do peso total.

A entrega é direta, com atraso uniforme e perdas independentes. Não há retransmissão, tráfego real, assinatura criptográfica, voto duplo, transações, correção de censura ou recuperação de nós atrasados. O modelo serve para comparar tempos e regras de escolha. A alternativa de 10 segundos requer testar a entrega de votos tardios e a recuperação antes de mudar o consenso em uso.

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
