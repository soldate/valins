# Formato experimental local v1

A assinatura ML-DSA-65 do titular cobre os bytes ASCII de um array JSON compacto, sem espaços nem quebra de linha. Para transferências, a ordem é domínio, versão, operação, rede, instância de origem, destino, centavos, nonce, horário UTC em milissegundos e última altura válida. Números são strings decimais sem zeros à esquerda, exceto zero. Valores e nonces começam em 1. O horário admite zero. O máximo é 2⁶³ − 1.

```json
["VALINS","1","TRANSFER","local","a",["CREDIT","b"],"20","1","100","2"]
```

SHA-384 esperado em hexadecimal

```
cbfe6f0ffbd99c91897c3039a61607dd5b99c1a9732530a4862a0089cd881cfdfd37812abb35e2c993b6e35ce5fb81bf
```

Na criação, substituir o destino por `["CREATE","",chaveDoTitular,chaveDoNo]`, com chaves públicas em hexadecimal minúsculo. O titular de destino assina `["VALINS","1","RECEIVE",rede,chaveDoTitular,chaveDoNo]`. O código `valins1:` carrega em Base64 URL a concatenação binária das duas chaves públicas ML-DSA-65 e dessa assinatura. O nó assina os bytes ASCII de `VALINS/1/ACCEPT/` concatenados à mensagem canônica. O campo de aceite concatena a assinatura de recebimento e a do nó, nessa ordem. O hash da mensagem, sem assinaturas, identifica a nova instância. Rede e instâncias usam de 1 a 128 caracteres de `[a-z0-9._-]`. O nome global segue `@[a-z][a-z0-9]{3,11}`, com 4 a 12 caracteres além do @. Resolva o nome na instância vigente antes de assinar.

O endereço estável é `v` seguido de SHA-256 hexadecimal da chave pública. Para adquirir um nome, o titular assina `["VALINS","1","REGISTER_NAME",rede,instancia,nome,"100",nonce,horarioMs,ultimaAltura]`. A operação reserva 100 centavos do saldo consolidado e reduz a oferta na confirmação. Preserva-se a condição de oferta positiva necessária à votação.

Para trocar o representante, o titular assina o JSON compacto ASCII `["VALINS","1","CHANGE_REPRESENTATIVE",rede,instancia,chaveDoNovoNo,nonce,horarioMs,ultimaAltura]`. Os campos são strings, com chave pública em hexadecimal minúsculo e números decimais. A operação consome o próximo nonce da conta sem reservar saldo. Dispensa assinatura de ambos os nós.

Na v0.15, a carteira que observa a altura aberta H assina o limite L = H + 2. O campo é obrigatório nas três operações de saída. Cada bloco de altura B exige L ≥ 2 e B igual a L − 1 ou L. O relógio da máquina não determina a validade. A assinatura de recebimento é reutilizável e não autoriza débitos. A codificação binária passou à versão 2.

Uma origem pode aparecer só uma vez por bloco, inclusive nos blocos recebidos de outros nós. Recebimentos de várias origens podem coexistir. A transferência para a própria instância é inválida. Depois de fechar L, o nó limpa o pedido da fila. A votação de um candidato já formado continua verificando a altura original de cada bloco. A ausência na fila não comprova expiração.

O chamador fornece uma proposta já ordenada. Cada nonce avança exatamente uma unidade por origem. Somente contas do checkpoint inicial podem enviar ou receber créditos comuns. Uma criação recebe apenas a transferência de abertura nesse lote. Ao fechar uma altura, registrar o início do saldo zero e remover a conta somente no fim do prazo de 5.760 alturas, ou 2.102.400 se nomeada. O cálculo usa o saldo após as operações da altura. Descartar uma proposta significa reconstruir a visão a partir do mesmo checkpoint com as mensagens remanescentes válidas. Na janela provisória, aplicam-se também as regras abaixo.

## Blocos locais da v0.2

Cada hash é SHA-384 hexadecimal minúsculo sobre um array JSON compacto ASCII com prefixo `["VALINS","1",tipo,...]`. A versão do formato é independente da versão do programa.

- `STATE` recebe rede e lista de contas ordenada por instância. Cada linha contém instância, nome, chave do titular, chave do nó, saldo, nonce e soma ponderada das alturas de entrada, todos como strings nos formatos acima. Para contas zeradas, acrescentar a altura inicial do saldo zero como última string.
- `GENESIS` recebe o hash do estado inicial. É a referência anterior ao bloco 1.
- `BLOCK` recebe rede, altura decimal como string, hash anterior, lista de hashes de transferências e hash do estado projetado após o bloco. A ordem crescente usa horário e depois hash de transferência. As assinaturas são verificadas separadamente para que reassinar não altere a identidade do bloco.

O limite lógico por bloco é **2 MiB (2.097.152 bytes)**. Contamos 4 bytes mais o tamanho do cabeçalho JSON compacto em ASCII `["VALINS","1","BLOCK",rede,altura_em_texto,anterior,resultado,emissao_booleana]`. Cada operação soma os bytes da mensagem canônica, da assinatura e do aceite, mais 4 bytes de comprimento por campo, mesmo vazio. Votos e sobrecarga do transporte ficam fora dessa conta.

A janela valida cada altura sobre o estado projetado e também valida todas as reservas sobre o último checkpoint. Assim, uma entrada provisória não financia outra saída. Por simplicidade, uma conta removida na projeção não recebe novos créditos e um nome liberado aguarda consolidação para ser reutilizado. Um conflito de nonce ou ordem rejeita o lote inteiro.

### Prioridade e fila

O checkpoint substitui o campo de última atividade por um único inteiro P, a altura média de entrada multiplicada pelo saldo em centavos. A prioridade à altura H para saldo S é `min(S × 172800, S × H − P)`. O limite corresponde a 30 dias com turnos de 15 segundos. A gênese começa com P igual a zero. O produto pode exigir até 126 bits. Não há divisão nem arredondamento.

- Ao receber, preserve a prioridade anterior já limitada. Para o saldo final F, grave `P = F × H − prioridade anterior`. O crédito começa com idade zero.
- Qualquer saída confirmada zera a prioridade, inclusive troca de representante e compra de nome. Nesse caso `P = F × H`, mesmo com créditos no mesmo bloco.
- Contas sem movimentação mantêm P. Uma proposta descartada não altera o checkpoint.

Exemplo com 100 valins parados há dez dias. Ao receber mais 100, os 200 valins passam a ter idade média de cinco dias. A prioridade total permanece a mesma.

`Window.pack` escolhe por prioridade decrescente e desempata por hash crescente. Toda a capacidade é compartilhada.

Essa política orienta quem propõe o bloco. Outros nodes não conhecem a fila inteira e verificam apenas as regras de validade e a ordem canônica do lote escolhido. A fila devolvida precisa ser revalidada antes de nova seleção. No laboratório, a fila de cada nó aceita até 1.024 pedidos e uma operação pendente por origem. Se estiver cheia, o novo pedido válido precisa superar o último pela prioridade calculada com o saldo consolidado para a próxima altura, com desempate pelo menor hash. Para compor o bloco, o nó usa o saldo projetado e respeita as reservas do checkpoint. Nomes em disputa são selecionados pela mesma ordem de prioridade. O limite da fila não impede que muitos titulares coordenados ocupem espaço, nem limita sozinho o tráfego ou o custo de verificar pedidos inválidos.

Os pares anunciam identificadores e transferem apenas pedidos ausentes, em páginas de até 32. Um lote é uma lista das operações assinadas na ordem do bloco. Sua referência é o SHA-384 do JSON compacto ASCII, separado por vírgulas e dois-pontos sem espaços. O lote vazio usa uma referência nula. A referência permite localizar o conteúdo. O receptor confere o hash do lote, reconstitui a cadeia, valida as operações e verifica a assinatura da ponta. O formato JSON de referência admite até 5 MiB. No transporte entre nós, `/batch/HASH` e `/pool/IDS` retornam `application/octet-stream` com tamanho explícito e no máximo 2 MiB. O corpo é MessagePack `[1, operações]`. Cada operação usa o mesmo array do laboratório com campos binários nas posições antes codificadas em hexadecimal. Os índices começam em zero. Para uma transferência, o índice 6 contém a assinatura. Para abertura, os índices 3, 4, 8 e 9 contêm as chaves do titular e representante e as duas assinaturas. Para troca de representante, os índices 1 e 4 contêm a chave e a assinatura. Após decodificar, o receptor reconstrói a representação canônica, confere o hash e valida as operações. As mensagens de controle WSS continuam em JSON. O tamanho lógico do bloco continua limitado a 2 MiB. O histórico antigo admite uma operação isolada ou um valor nulo por altura.

`Window.branch(keep, *suffix)` mantém as primeiras alturas indicadas e verifica o restante desde o checkpoint. Descendentes do caminho descartado precisam ser reconstruídos. No modelo anterior, `advance_local` exige seis blocos e o hash do mais antigo, consolida só esse bloco e recalcula as reservas dos outros cinco. O chamador fornece um checkpoint e uma âncora confiáveis na retomada. A janela não comprova passagem de tempo, quórum ou legitimidade dessa âncora.

## Extensão monetária v0.7

A rede experimental de emissão acrescenta ao final do array STATE o array de strings `["ISSUE_1_PERCENT","1440",nome,proprietárioHex,nóHex,alturaDeExecução]`. A altura é decimal em texto e vale "0" quando não há emissão pendente. Apenas para uma proposta de emissão, BLOCK ganha a string final `"ISSUE_1_PERCENT"`. Na execução, o novo hash de estado já inclui os créditos e o encerramento do agendamento. A forma sem política preserva os hashes da versão anterior. Consulte a [regra de emissão](EMISSAO.md).
