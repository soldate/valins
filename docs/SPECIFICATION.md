# Valins v0.13 — especificação experimental

O registro consolidado dos saldos é o **checkpoint**. O laboratório padrão mantém até quatro blocos provisórios. Os parâmetros abaixo descrevem a proposta para a rede. O [laboratório](LAB.md) usa saldos fictícios e intervalos reduzidos.

## Critérios de aceitação da primeira entrega

- A mesma entrada canônica produz os mesmos bytes e hash em processos distintos. Verifique o resultado com vetores de teste fixos. Assinaturas válidas podem variar entre execuções.
- Rejeitar adulteração de destinatário, valor, rede ou nonce, chave errada, repetição, valor zero ou negativo, excesso de precisão, estouro e saldo insuficiente. Falhas preservam o estado anterior.
- Conservar a oferta total em cada transição. Uma saída reservada não pode ser gasta novamente. Uma entrada provisória não aumenta o saldo disponível.
- Cobrir criação por transferência, consolidação, limpeza de conta vazia, reutilização de nome e rejeição de mensagens destinadas à instância antiga.
- Reverter uma proposta descartada e recalcular reservas sem duplicar débitos. A chave do node, sozinha, jamais autoriza gastos do cliente.

## Parâmetros iniciais

| Decisão | Valor |
|---|---|
| Oferta inicial | Soma dos dias elegíveis × valor diário a definir na [fundação](FUNDACAO.md) |
| Representação interna | Centavos inteiros de 64 bits com operações verificadas |
| Maioria absoluta | `oferta_consolidada_em_centavos // 2 + 1` centavos |
| Duração de um turno | 15 segundos. A cada turno abre uma altura, salvo suspensão por falta de quórum |
| Proposta no laboratório | Cada nó propõe uma ponta com sua fila local e verifica os caminhos recebidos |
| Maturação e limite | Quatro turnos e até quatro alturas provisórias |
| [Tamanho lógico máximo do bloco](PROTOCOL.md) | 2 MiB, incluindo assinaturas das operações |
| Assinaturas | ML-DSA-65, referência FIPS 204 |
| Hash | SHA-384 |
| Transporte público | Domínio registrado, HTTPS com TLS 1.3 e WSS quando aplicável |

Os tempos são hipóteses para medir. Não há mineração, taxas obrigatórias, recompensas, travas financeiras, queima, penalidades, emissão automática ou árbitro. Nenhum domínio tem poder especial. O [modo monetário opcional](EMISSAO.md) ainda testa a regra anterior de resíduos. A proposta prevê até 1% sem criar as frações descartadas.

### Estimativa para o experimento com turnos sobrepostos

No [teste local de capacidade](../tests/test_capacity.py), 600 contas com saldos diferentes assinaram um pagamento cada, usando a mesma chave de teste. Os 584 pedidos com maior prioridade ocuparam 2.093.880 bytes lógicos. Os 16 seguintes entraram no próximo bloco. O primeiro lote em JSON ocupou 4.000.401 bytes porque as assinaturas são transmitidas em hexadecimal. Cada nó baixa apenas os lotes que ainda não tem. Com quatro blocos semelhantes por minuto, o teto estimado seria de 2.336 pagamentos por minuto. A vazão sustentada em rede ainda precisa ser medida.

A 10 Mb/s úteis por conexão, o JSON do primeiro lote levaria cerca de 3,2 segundos por enlace. Somando 0,5 s de latência e 1,69 s observados localmente para receber em memória, validar e registrar a proposta concorrente, três repasses sequenciais poderiam levar cerca de 16 segundos. Essa estimativa ultrapassa o turno de 15 segundos e exclui disputa pela conexão e retransmissões. O experimento mantém quatro turnos de 15 segundos. A primeira apuração ocorre aos 60 segundos e as seguintes a cada 15 segundos se houver quórum.

## Contas e pagamentos

O titular assina `TRANSFER` e `CHANGE_REPRESENTATIVE`. A conta tem nome global como `@joao` (4 a 12 letras minúsculas ASCII ou dígitos, começando por letra, sem contar o @), identificador exclusivo da instância, chave pública do proprietário, chave pública do representante, saldo consolidado e nonce compartilhado pelas duas operações.

- **Criação.** Uma transferência positiva para um novo nome inclui os dados da nova conta, sua chave pública e o aceite do node de destino. A mensagem deve distinguir criação de crédito para uma conta existente. Uma transferência comum nunca recria automaticamente uma conta removida.
- **Troca de banco.** Só o titular pode mudar o representante. A troca preserva a instância, o nome, a chave do titular e o saldo. O novo peso vale a partir do checkpoint que consolidar a mudança. A falta de contato gera apenas um aviso local.
- **Remoção.** Ao avançar o checkpoint, remova automaticamente as contas zeradas sem operações pendentes que impeçam a remoção. O nome fica livre. A nova instância recebe outro identificador, mesmo com nome e chave iguais. A regra precisa usar dados comuns verificáveis, pois as filas locais podem divergir.
- **Disponibilidade.** Subtraia do saldo consolidado as saídas válidas reservadas na visão corrente, sem duplicar reservas. Exiba os recebimentos em trânsito separadamente. Com 1.000 valins consolidados, 200 enviados e 350 recebidos provisoriamente, há 800 disponíveis e 1.150 previstos após a consolidação.

Cada transferência assina rede, versão, tipo, instância de origem, destino e dados de criação quando aplicáveis, valor em centavos, horário UTC em milissegundos e nonce. O horário declarado serve à ordenação e não comprova recebimento.

Use serialização canônica versionada e separação de domínio entre transferências, votos e mensagens de node. Defina os bytes exatos antes de gerar vetores. Não use ponto flutuante. Se adotar JSON canônico, defina representação exata para inteiros fora da faixa segura de JavaScript. Não implemente primitivas criptográficas próprias.

## Blocos, votos e checkpoint

1. Cada node monta sua proposta ordenando as transferências por horário e depois pelo hash. A execução deve respeitar saldos e nonces. O bloco contém rede, versão, altura, hash anterior, transferências ordenadas e hash do estado resultante. Não há criador formal. Os votos ficam fora do hash.
2. Seguir o [modelo experimental de consenso](CONSENSUS.md). Cada assinatura de ponta é provisória para os três blocos mais novos e definitiva para o quarto. Divergências devem ser tratadas antes do compromisso. Uma omissão local motiva retransmissão, sem invalidar globalmente o bloco.
3. Com quatro alturas provisórias e sem quórum, suspender novos blocos e continuar buscando dados e assinaturas.

## Riscos que todos os participantes precisam conhecer

- **Baixa participação.** Se metade ou mais da oferta ficar sem votar, a rede não avança. Abstenções, votos inválidos e duplicidades não diminuem o quórum.
- **Partição da rede.** Partindo do mesmo checkpoint, dois grupos separados só podem confirmar blocos incompatíveis se houver peso votando nos dois lados. Uma prova de voto duplo pode chegar depois da decisão.
- **Concentração.** Um banco representa dinheiro dos clientes. Seu interesse econômico pode divergir do deles. Um único node majoritário pode dominar a votação. Domínios distintos também podem pertencer ao mesmo operador.
- **Sobrecarga.** Transferências gratuitas e contas de um centavo podem esgotar recursos. Uma fila prioritária maior que a capacidade do bloco pode tornar a inclusão obrigatória impossível.
- **Identidade e chaves.** Perda ou comprometimento da chave pode causar perda de fundos. Nomes podem ser reutilizados. A carteira deve alertar sobre mudanças de identidade. HTTPS não certifica a legitimidade do checkpoint.
- **Sincronização inicial.** O operador escolhe referências de confiança e compara hashes na mesma altura. Descartar dados históricos limita a verificação independente. Não apague evidências necessárias para recuperação ou verificação.

## Decisões em aberto antes da consolidação pública

- Definir distribuição gênese, vínculo entre domínio e chave do node, recuperação após expiração de domínio, normalização de nomes e criação simultânea do mesmo nome.
- Fixar fronteiras temporais, tolerância de relógio, seleção de nonces conflitantes, limites de admissão na fila e prova compartilhada de omissão. A limpeza automática deve produzir o mesmo estado mesmo com filas locais diferentes.
- Definir qual checkpoint fixa os pesos por altura, o desempate do líder, o tratamento de votos tardios e a reconstrução dos descendentes após troca de caminho.
- Resolver checkpoints incompatíveis, critérios de suspensão e retomada, retenção de evidências e recuperação sem árbitro. Registrar explicitamente qualquer garantia que o modelo não consiga oferecer.

## Próximas entregas

Amplie o simulador para várias alturas e propagação dos blocos. Cubra líder atrasado, dupla omissão, autocorreção, votos duplicados, ramos com maiorias sobrepostas, perda de conectividade e retomada com seis blocos pendentes. Meça tempo de convergência, reorganizações, consumo de banda e custo das assinaturas antes de ajustar os intervalos.

O laboratório já testa persistência, reinicialização e sincronização com pagamentos assinados pelo terminal. A próxima etapa é avaliar a comunicação segura entre operadores independentes.
