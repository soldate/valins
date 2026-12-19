# Consenso do laboratório v0.13.2

O laboratório padrão abre uma altura a cada 15 segundos. A ponta assinada inclui os hashes dos ancestrais. Aos 0, 15 e 30 segundos, o apoio ao bloco 1 é provisório. Aos 45 segundos, a assinatura da ponta 4 é definitiva para o bloco 1 e provisória para 2, 3 e 4. Aos 60 segundos o nó apura o bloco 1. Se puder consolidá-lo, abre o bloco 5 e inicia a votação definitiva do bloco 2.

O nó calcula o peso de cada representante pelo último checkpoint, sem contar créditos provisórios. Conta cada chave uma vez. O mínimo é `oferta_em_centavos // 2 + 1`. Sem maioria, mantém as quatro alturas abertas e coleta assinaturas atrasadas. A fila só volta a andar com quórum.

Cada assinatura usa o domínio `TIP4`, a rede, a altura da ponta, o hash do último checkpoint, o hash do estado consolidado, a chave do representante e o hash da ponta. O diário SQLite impede assinar outra ponta na mesma altura com a mesma chave. Antes de assinar, o nó grava o caminho proposto. No reinício, reconstitui os turnos com seus registros locais e pede aos pares o que falta. Pode dispensar a espera de um turno se pares com mais de metade do peso relatarem seu arquivamento. Esses avisos dependem da rede Docker confiável.

## Quando as propostas divergem

1. A carteira envia o pedido assinado a um nó. Os pares consultam as filas uns dos outros, verificam os pedidos e guardam até 1.024 por nó, com um pedido por conta de origem. O recibo identifica a operação e estima a primeira altura possível. Ele não comprova a confirmação.
2. Cada nó estende o caminho escolhido no turno anterior. Tenta os pedidos por ordem decrescente de saldo projetado multiplicado pelas alturas sem saída. Desempata pelo menor hash da operação. Cada bloco aceita até 2 MiB lógicos. As operações que não couberem voltam a disputar espaço no próximo turno enquanto estiverem na fila e forem válidas.
3. Cada voto traz a assinatura da ponta e as referências dos lotes necessários para reconstruir até quatro blocos. Um lote conhecido pode ser reutilizado, com verificação individual de cada voto. O destinatário verifica assinaturas, saldos, nonces, referências e hashes. O apoio de pontas diferentes se soma nos ancestrais em comum.
4. Partindo do checkpoint, o nó escolhe o filho de maior peso, com desempate pelo menor hash de bloco. Repete a escolha dentro desse ramo. A preferência provisória pode mudar. Um bloco vazio pode ganhar, e pedidos válidos de propostas perdedoras podem entrar na fila e disputar outro bloco.
5. Só a altura mais antiga no quarto turno exige maioria absoluta. Duas pontas válidas e incompatíveis assinadas pelo mesmo representante no mesmo contexto geram uma prova na tabela SQLite `conflicts`. O primeiro voto observado continua contando uma vez. Não há punição automática.

O [simulador](SIMULATION.md) permite estudar a divergência. A maioria absoluta não impede dois históricos se um representante assinar duas vezes e cada lado receber apenas uma das assinaturas.

## Modelo anterior de altura única

O restante deste documento descreve a experiência anterior, ainda usada pelo laboratório monetário separado.


Hipóteses experimentais. O patrimônio representado mede a confiança no operador em proporção direta. Mais tempo para trocar informações pode favorecer a convergência entre participantes conectados. Os interesses de clientes e representantes podem divergir e uma partição pode persistir indefinidamente.

1. Qualquer nó calcula e divulga blocos. O representante com maior saldo consolidado pode opinar imediatamente. Os demais aguardam pelo menos 6 segundos. O simulador também testa 3 segundos como alternativa. Propostas idênticas compartilham o hash.
2. Cada representante divulga uma única opinião inicial assinada por altura, após atraso aleatório. Todos podem retransmitir mensagens e verificar propostas. Dados inválidos são rejeitados independentemente do apoio.
3. Após seis ciclos de 60 segundos, cada representante pode dar um único voto definitivo por altura, diferente da opinião inicial. O voto deve estar salvo antes do envio e permanecer irrevogável após reinício. Opinião e voto exigem domínios de assinatura distintos e vinculam rede, versão, altura, referência patrimonial e hash.
4. Após um ciclo adicional de coleta, cada candidato precisa de votos definitivos válidos que somem pelo menos `oferta_em_centavos // 2 + 1`. O total e os pesos vêm do mesmo checkpoint anterior ao bloco, inclusive para emissões. O saldo de quem não vota ou tem seu voto excluído continua no total.

Com 400 valins, 200 não bastam e 200,01 bastam. Sem quórum, as confirmações ficam suspensas enquanto o nó aguarda votos. Não há redução automática do limiar. Votos tardios não reabrem uma decisão consolidada.

Na mesma altura e referência, duas maiorias absolutas têm pelo menos um representante em comum. Sem voto duplo, uma divisão 60/40 permite avançar apenas ao lado de 60%, se ele convergir. Uma divisão 50/50 paralisa ambos. Ainda há risco se um representante com 2% votar em dois blocos e cada lado vir apenas uma dessas assinaturas, somada aos seus 49%. Ambos podem ver 51% antes de descobrir o conflito.

## Quanto tempo leva um bloco?

| Etapa | Parâmetros propostos | Laboratório local |
|---|---|---|
| O líder pode opinar | Desde o início | Desde o início |
| Cada outro representante pode começar a opinar | Sorteio entre 6 e 15 s | Sorteio entre 100 e 250 ms |
| Primeiro instante para assinar o voto definitivo | 6 min | 6 s |
| Primeira apuração normal | 7 min | 7 s |

O tempo conta desde o início da rodada local. A preferência do líder faz parte da discussão. Cada nó calcula o candidato e divulga sua própria opinião. Mesmo que todos concordem imediatamente, o prazo para votar continua valendo. Alcançar o quórum antes do fim da coleta não antecipa a apuração normal. Ao recuperar uma altura arquivada, o nó ainda confere as assinaturas e o quórum, mas pode avançar sem repetir a espera.

Os seis ciclos não são seis votações. A janela contém seis blocos provisórios e apenas o mais antigo é consolidado por vez. O laboratório atual processa uma altura por rodada, sem rodadas simultâneas. Por isso um ciclo de um minuto não significa que o protótipo confirma um bloco por minuto. Um pagamento que aguarda inclusão também passa tempo na fila.

## Como reproduzir a experiência

Execute `valins demo`. Cada representante mantém uma instância de `Round` sobre o mesmo checkpoint e valida cada bloco candidato antes de contar seu apoio. Os pesos somam contas pela chave pública do representante. O experimento usa apenas a primeira altura após o checkpoint. Repete-se o cálculo após cada avanço. A votação simultânea de várias alturas continua em aberto.

O maior representante pode opinar imediatamente. Em empate, a menor chave em bytes tem preferência. Os demais sorteiam um instante mínimo de divulgação entre 6 e 15 segundos. A ausência do líder não impede essa divulgação. A preferência atua sobre opiniões locais, sem impedir que qualquer participante apresente um bloco. O chamador fornece a escolha inicial e o tempo decorrido em milissegundos. Não há sincronização de relógios nem prova do horário remoto. Mensagens recebidas podem ser guardadas antes da maturação, mas o avanço local exige seis blocos e 420 segundos virtuais por padrão.

A preferência inicial para o voto final usa o maior peso de opiniões e o menor hash no empate. O desempate por hash não se aplica aos votos definitivos. Repetições não somam peso. Se forem observados votos definitivos da mesma chave para dois candidatos válidos, o laboratório conserva a evidência e exclui essa chave da apuração local da altura, sem penalidade financeira.

## Assinaturas e evidências

O conteúdo assinado é um array JSON ASCII compacto de strings, na ordem VALINS, 3, OPINION ou VOTE, rede, altura decimal, hash anterior, hash do checkpoint, chave pública hexadecimal e hash do bloco. A assinatura ML-DSA-65 é externa. O diário SQLite restringe cada chave a um conteúdo por rede, altura e tipo, mesmo se mudar a referência. A assinatura só sai após a transação ser confirmada.

`Round.evidence` guarda conflitos em memória por identificador SHA-384 independente da ordem e da aleatoriedade das assinaturas. `Evidence.export()` produz JSON com as duas mensagens e assinaturas. `Evidence.restore(texto)` verifica o par e `Round.accept_evidence(prova)` confere a participação e o contexto local. A v0.11.1 cobre divergências na mesma referência. Arquivamento automático e conflitos de transferências ficam pendentes.
