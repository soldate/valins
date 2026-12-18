# Consenso experimental local v0.11.1

Hipóteses experimentais. O patrimônio representado mede a confiança no operador em proporção direta. Mais tempo para trocar informações pode favorecer a convergência entre participantes conectados. Os interesses de clientes e representantes podem divergir e uma partição pode persistir indefinidamente.

1. Qualquer nó calcula e divulga blocos. O maior representante tem preferência inicial de 6 segundos, a comparar com 3. Propostas idênticas compartilham o hash.
2. Cada representante divulga uma única opinião inicial assinada por altura, após atraso aleatório. Todos podem retransmitir mensagens e verificar propostas. Dados inválidos são rejeitados independentemente do apoio.
3. Após seis ciclos de 60 segundos, cada representante pode dar um único voto definitivo por altura, diferente da opinião inicial. O voto deve estar salvo antes do envio e permanecer irrevogável após reinício. Opinião e voto exigem domínios de assinatura distintos e vinculam rede, versão, altura, referência patrimonial e hash.
4. Após um ciclo adicional de coleta, cada candidato precisa de votos definitivos válidos que somem pelo menos `oferta_em_centavos // 2 + 1`. O total e os pesos vêm do mesmo checkpoint anterior ao bloco, inclusive para emissões. O saldo de quem não vota ou tem seu voto excluído continua no total.

Com 400 valins, 200 não bastam e 200,01 bastam. Sem quórum, as confirmações ficam suspensas enquanto o nó aguarda votos. Não há redução automática do limiar. Votos tardios não reabrem uma decisão consolidada.

Na mesma altura e referência, duas maiorias absolutas têm pelo menos um representante em comum. Sem voto duplo, uma divisão 60/40 permite avançar apenas ao lado de 60%, se ele convergir. Uma divisão 50/50 paralisa ambos. Ainda há risco se um representante com 2% votar em dois blocos e cada lado vir apenas uma dessas assinaturas, somada aos seus 49%. Ambos podem ver 51% antes de descobrir o conflito.

## Como reproduzir a experiência

Execute `valins demo`. Cada representante mantém uma instância de `Round` sobre o mesmo checkpoint e valida cada bloco candidato antes de contar seu apoio. Os pesos somam contas pela chave pública do representante. O experimento usa apenas a primeira altura após o checkpoint. Repete-se o cálculo após cada avanço. A votação simultânea de várias alturas continua em aberto.

O maior representante pode opinar imediatamente. Em empate, a menor chave em bytes tem preferência. Os demais sorteiam um instante mínimo de divulgação entre 6 e 15 segundos. A ausência do líder não impede essa divulgação. A preferência atua sobre opiniões locais, sem impedir que qualquer participante apresente um bloco. O chamador fornece a escolha inicial e o tempo decorrido em milissegundos. Não há sincronização de relógios nem prova do horário remoto. Mensagens recebidas podem ser guardadas antes da maturação, mas o avanço local exige seis blocos e 420 segundos virtuais por padrão.

A preferência inicial para o voto final usa o maior peso de opiniões e o menor hash no empate. O desempate por hash não se aplica aos votos definitivos. Repetições não somam peso. Se forem observados votos definitivos da mesma chave para dois candidatos válidos, o laboratório conserva a evidência e exclui essa chave da apuração local da altura, sem penalidade financeira.

## Assinaturas e evidências

O conteúdo assinado é um array JSON ASCII compacto de strings, na ordem VALINS, 3, OPINION ou VOTE, rede, altura decimal, hash anterior, hash do checkpoint, chave pública hexadecimal e hash do bloco. A assinatura ML-DSA-65 é externa. O diário SQLite restringe cada chave a um conteúdo por rede, altura e tipo, mesmo se mudar a referência. A assinatura só sai após a transação ser confirmada.

`Round.evidence` guarda conflitos em memória por identificador SHA-384 independente da ordem e da aleatoriedade das assinaturas. `Evidence.export()` produz JSON com as duas mensagens e assinaturas. `Evidence.restore(texto)` verifica o par e `Round.accept_evidence(prova)` confere a participação e o contexto local. A v0.11.1 cobre divergências na mesma referência. Arquivamento automático e conflitos de transferências ficam pendentes.
