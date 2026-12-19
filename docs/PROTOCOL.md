# Formato experimental local v1

A assinatura ML-DSA-65 do titular cobre os bytes ASCII de um array JSON compacto, sem espaços nem quebra de linha. Para transferências, a ordem é domínio, versão, operação, rede, instância de origem, destino, centavos, nonce, horário UTC em milissegundos. Números são strings decimais sem zeros à esquerda, exceto zero. Valores e nonces começam em 1. O horário admite zero. O máximo é 2⁶³ − 1.

```json
["VALINS","1","TRANSFER","local","a",["CREDIT","b"],"20","1","100"]
```

SHA-384 esperado em hexadecimal

```
291e5a41128eabdec554fe30cfa408d1775250b118e48730d66304939e4f90b440c30445907d054b10725db6d3985152
```

Na criação, substituir o destino por `["CREATE","",chaveDoTitular,chaveDoNo]`, com chaves públicas em hexadecimal minúsculo. O titular de destino assina `["VALINS","1","RECEIVE",rede,chaveDoTitular,chaveDoNo]`. O código `valins1:` carrega em Base64 URL a concatenação binária das duas chaves públicas ML-DSA-65 e dessa assinatura. O nó assina os bytes ASCII de `VALINS/1/ACCEPT/` concatenados à mensagem canônica. O campo de aceite concatena a assinatura de recebimento e a do nó, nessa ordem. O hash da mensagem, sem assinaturas, identifica a nova instância. Rede e instâncias usam de 1 a 128 caracteres de `[a-z0-9._-]`. O nome global segue `@[a-z][a-z0-9]{3,11}`, com 4 a 12 caracteres além do @. Resolva o nome na instância vigente antes de assinar.

O endereço estável é `v` seguido de SHA-256 hexadecimal da chave pública. Para adquirir um nome, o titular assina `["VALINS","1","REGISTER_NAME",rede,instancia,nome,"100",nonce,horarioMs]`. A operação reserva 100 centavos do saldo consolidado e reduz a oferta na confirmação. Preserva-se a condição de oferta positiva necessária à votação.

Para trocar o representante, o titular assina o JSON compacto ASCII `["VALINS","1","CHANGE_REPRESENTATIVE",rede,instancia,chaveDoNovoNo,nonce,horarioMs]`. Os campos são strings, com chave pública em hexadecimal minúsculo e números decimais. A operação consome o próximo nonce da conta sem reservar saldo. Dispensa assinatura de ambos os nós.

O chamador fornece uma proposta já ordenada. Cada nonce avança exatamente uma unidade por origem. Somente contas do checkpoint inicial podem enviar ou receber créditos comuns. Uma criação recebe apenas a transferência de abertura nesse lote. Ao fechar uma altura, registrar o início do saldo zero e remover a conta somente no fim do prazo de 5.760 alturas, ou 2.102.400 se nomeada. O cálculo usa o saldo após as operações da altura. Descartar uma proposta significa reconstruir a visão a partir do mesmo checkpoint com as mensagens remanescentes válidas. Na janela provisória, aplicam-se também as regras abaixo.

## Blocos locais da v0.2

Cada hash é SHA-384 hexadecimal minúsculo sobre um array JSON compacto ASCII com prefixo `["VALINS","1",tipo,...]`. A versão do formato é independente da versão do programa.

- `STATE` recebe rede e lista de contas ordenada por instância. Cada linha contém instância, nome, chave do titular, chave do nó, saldo, nonce e altura da última atividade, todos como strings nos formatos acima. Para contas zeradas, acrescentar a altura inicial do saldo zero como última string.
- `GENESIS` recebe o hash do estado inicial. É a referência anterior ao bloco 1.
- `BLOCK` recebe rede, altura decimal como string, hash anterior, lista de hashes de transferências e hash do estado projetado após o bloco. A ordem crescente usa horário e depois hash de transferência. As assinaturas são verificadas separadamente para que reassinar não altere a identidade do bloco.

O limite lógico por bloco é **2 MiB (2.097.152 bytes)**. Contamos 4 bytes mais o tamanho do cabeçalho JSON compacto em ASCII `["VALINS","1","BLOCK",rede,altura_em_texto,anterior,resultado,emissao_booleana]`. Cada operação soma os bytes da mensagem canônica, da assinatura e do aceite, mais 4 bytes de comprimento por campo, mesmo vazio. Votos e sobrecarga do transporte ficam fora dessa conta.

A janela valida cada altura sobre o estado projetado e também valida todas as reservas sobre o último checkpoint. Assim, uma entrada provisória não financia outra saída. Por simplicidade, uma conta removida na projeção não recebe novos créditos e um nome liberado aguarda consolidação para ser reutilizado. Um conflito de nonce ou ordem rejeita o lote inteiro.

`Window.pack` recebe uma fila de operações já validadas e compatíveis entre si. A prioridade da primeira operação de cada origem é o saldo projetado em centavos multiplicado pelas alturas decorridas desde a abertura ou a última operação enviada, inclusive troca de representante. Contas da gênese começam na altura zero. Receber um crédito comum não reinicia a contagem. Operações adicionais da mesma origem no bloco têm prioridade zero. A seleção usa pontuação decrescente, depois distância ao próximo nonce e hash crescentes. Se uma operação não couber, ela e as seguintes daquela origem ficam para depois. Toda a capacidade é compartilhada.

Essa política orienta quem propõe o bloco. Outros nodes não conhecem a fila inteira e verificam apenas as regras de validade e a ordem canônica do lote escolhido. A fila devolvida precisa ser revalidada antes de nova seleção. No laboratório, a fila de cada nó aceita até 1.024 pedidos e uma operação pendente por origem. Se estiver cheia, o novo pedido válido precisa superar o último pela prioridade calculada com o saldo consolidado para a próxima altura, com desempate pelo menor hash. Para compor o bloco, o nó usa o saldo projetado e respeita as reservas do checkpoint. Nomes em disputa são selecionados pela mesma ordem de prioridade. O limite da fila não impede que muitos titulares coordenados ocupem espaço, nem limita sozinho o tráfego ou o custo de verificar pedidos inválidos.

Os pares anunciam identificadores e transferem apenas pedidos ausentes, em páginas de até 32. Um lote é uma lista das operações assinadas na ordem do bloco. Sua referência é o SHA-384 do JSON compacto ASCII, separado por vírgulas e dois-pontos sem espaços. O lote vazio usa uma referência nula. A referência permite localizar o conteúdo. O receptor confere o hash do lote, reconstitui a cadeia, valida as operações e verifica a assinatura da ponta. O formato JSON de referência admite até 5 MiB. No transporte entre nós, `/batch/HASH` e `/pool/IDS` retornam `application/octet-stream` com tamanho explícito e no máximo 2 MiB. O corpo é MessagePack `[1, operações]`. Cada operação usa o mesmo array do laboratório com campos binários nas posições antes codificadas em hexadecimal. Os índices começam em zero. Para uma transferência, o índice 6 contém a assinatura. Para abertura, os índices 3, 4, 8 e 9 contêm as chaves do titular e representante e as duas assinaturas. Para troca de representante, os índices 1 e 4 contêm a chave e a assinatura. Após decodificar, o receptor reconstrói a representação canônica, confere o hash e valida as operações. As mensagens de controle WSS continuam em JSON. O tamanho lógico do bloco continua limitado a 2 MiB. O histórico antigo admite uma operação isolada ou um valor nulo por altura.

`Window.branch(keep, *suffix)` mantém as primeiras alturas indicadas e verifica o restante desde o checkpoint. Descendentes do caminho descartado precisam ser reconstruídos. No modelo anterior, `advance_local` exige seis blocos e o hash do mais antigo, consolida só esse bloco e recalcula as reservas dos outros cinco. O chamador fornece um checkpoint e uma âncora confiáveis na retomada. A janela não comprova passagem de tempo, quórum ou legitimidade dessa âncora.

## Extensão monetária v0.7

A rede experimental de emissão acrescenta ao final do array STATE o array de strings `["ISSUE_1_PERCENT","1440",nome,proprietárioHex,nóHex,alturaDeExecução]`. A altura é decimal em texto e vale "0" quando não há emissão pendente. Apenas para uma proposta de emissão, BLOCK ganha a string final `"ISSUE_1_PERCENT"`. Na execução, o novo hash de estado já inclui os créditos e o encerramento do agendamento. A forma sem política preserva os hashes da versão anterior. Consulte a [regra de emissão](EMISSAO.md).
