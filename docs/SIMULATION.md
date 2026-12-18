# Simulação local v0.11.1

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
