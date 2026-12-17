# Consenso experimental local v0.3

Hipóteses experimentais. O patrimônio representado mede a confiança no operador em proporção direta. Mais tempo para trocar informações pode favorecer a convergência entre participantes conectados. Os interesses de clientes e representantes podem divergir e uma partição pode persistir indefinidamente.

1. Qualquer nó calcula e divulga blocos. O maior representante tem preferência inicial de 6 segundos, a comparar com 3. Propostas idênticas compartilham o hash.
2. Cada representante divulga uma única opinião inicial assinada por altura, após atraso aleatório. Todos podem retransmitir mensagens e verificar propostas. Dados inválidos são rejeitados independentemente do apoio.
3. Após seis ciclos de 60 segundos, cada representante pode dar um único voto definitivo por altura, diferente da opinião inicial. O voto deve estar salvo antes do envio e permanecer irrevogável após reinício. Opinião e voto exigem domínios de assinatura distintos e vinculam rede, versão, altura, referência patrimonial e hash.
4. Exigir `3 * peso_definitivo > 2 * oferta`, contando cada representante uma vez sobre a mesma referência consolidada, com aritmética sem estouro. O mínimo em centavos é `(2 * oferta) // 3 + 1`, calculado a partir da oferta efetiva. Somente consolidar descendentes do checkpoint aceito.

Dois quóruns na mesma referência compartilham mais de um terço do peso. Se menos de um terço violar a regra de voto único, não podem aprovar dois blocos distintos nessa altura. Falta especificar a transição de pesos entre alturas. A regra não assegura progresso. Uma divisão definitiva em 60% e 40% trava a altura. Não há desbloqueio automático proposto.

Simular atrasos, partições, omissões, líder ausente, reinícios e alterações de representação. Comparar votar na maior preferência observada com aguardar evidência comum de convergência. Medir conflitos, paradas, tempo de confirmação e custo de comunicação antes de escolher parâmetros.

## Como reproduzir a experiência

Execute `valins demo`. Cada representante mantém uma instância de `Round` sobre o mesmo checkpoint e valida cada bloco candidato antes de contar seu apoio. Os pesos somam contas pela chave pública do representante. O experimento usa apenas a primeira altura após o checkpoint. Repete-se o cálculo após cada avanço. A votação simultânea de várias alturas continua em aberto.

O maior representante pode opinar imediatamente. Em empate, a menor chave em bytes tem preferência. Os demais sorteiam um instante mínimo de divulgação entre 6 e 15 segundos. A ausência do líder não impede essa divulgação. A preferência atua sobre opiniões locais, sem impedir que qualquer participante apresente um bloco. O chamador fornece a escolha inicial e o tempo decorrido em milissegundos. Não há sincronização de relógios nem prova do horário remoto. Mensagens recebidas podem ser guardadas antes da maturação, mas o avanço local exige seis blocos e 360 segundos virtuais por padrão.

A política experimental escolhe o bloco validado de maior peso de opiniões, mesmo com apoio inicial baixo. Menor hash desempata. Sem opinião conhecida o nó aguarda. Um voto conta uma vez por chave e proposta. Assinaturas incompatíveis permanecem visíveis nos dois conjuntos, sem confisco ou redistribuição. Se dois blocos validados alcançam quórum, o avanço local é suspenso. A ausência de um segundo bloco na visão local não prova sua inexistência.

## Assinaturas e evidências

O conteúdo assinado é um array JSON ASCII compacto de strings, na ordem VALINS, 1, OPINION ou VOTE, rede, altura decimal, hash anterior, hash do checkpoint, chave pública hexadecimal e hash do bloco. A assinatura ML-DSA-65 é externa. O diário SQLite restringe cada chave a um conteúdo por rede, altura e tipo, mesmo se mudar a referência. A assinatura só sai após a transação ser confirmada.

`Round.evidence` guarda conflitos em memória por identificador SHA-384 independente da ordem e da aleatoriedade das assinaturas. `Evidence.export()` produz JSON com as duas mensagens e assinaturas. `Evidence.restore(texto)` verifica o par e `Round.accept_evidence(prova)` confere a participação e o contexto local. A v0.3 cobre divergências na mesma referência. Arquivamento automático e conflitos de transferências ficam pendentes.
