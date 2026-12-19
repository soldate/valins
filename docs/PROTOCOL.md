# Formato experimental local v1

A assinatura ML-DSA-65 do titular cobre os bytes ASCII de um array JSON compacto, sem espaços nem quebra de linha. Para transferências, a ordem é domínio, versão, operação, rede, instância de origem, destino, centavos, nonce, horário UTC em milissegundos. Números são strings decimais sem zeros à esquerda, exceto zero. Valores e nonces começam em 1. O horário admite zero. O máximo é 2⁶³ − 1.

```json
["VALINS","1","TRANSFER","local","a",["CREDIT","b"],"20","1","100"]
```

SHA-384 esperado em hexadecimal

```
291e5a41128eabdec554fe30cfa408d1775250b118e48730d66304939e4f90b440c30445907d054b10725db6d3985152
```

Na criação, substituir o destino por `["CREATE",nome,chaveDoTitular,chaveDoNo]`, com chaves públicas em hexadecimal minúsculo. O nó assina os bytes ASCII de `VALINS/1/ACCEPT/` concatenados à mensagem canônica. O hash da mensagem, sem assinaturas, identifica a nova instância. Rede e instâncias usam de 1 a 128 caracteres de `[a-z0-9._-]`. O nome global começa com `@` seguido por 1 a 128 desses caracteres. Resolva o nome na instância vigente antes de assinar.

Para trocar o representante, o titular assina o JSON compacto ASCII `["VALINS","1","CHANGE_REPRESENTATIVE",rede,instancia,chaveDoNovoNo,nonce,horarioMs]`. Os campos são strings, com chave pública em hexadecimal minúsculo e números decimais. A operação consome o próximo nonce da conta sem reservar saldo. Dispensa assinatura de ambos os nós.

O chamador fornece uma proposta já ordenada. Cada nonce avança exatamente uma unidade por origem. Somente contas do checkpoint inicial podem enviar ou receber créditos comuns. Uma criação recebe apenas a transferência de abertura nesse lote. Ao consolidar o lote inteiro, remover saldos zerados. Descartar uma proposta significa reconstruir a visão a partir do mesmo checkpoint com as mensagens remanescentes válidas. Na janela provisória, aplicam-se também as regras abaixo.

## Blocos locais da v0.2

Cada hash é SHA-384 hexadecimal minúsculo sobre um array JSON compacto ASCII com prefixo `["VALINS","1",tipo,...]`. A versão do formato é independente da versão do programa.

- `STATE` recebe rede e lista de contas ordenada por instância. Cada linha contém instância, nome, chave do titular, chave do nó, saldo e nonce, todos como strings nos formatos acima.
- `GENESIS` recebe o hash do estado inicial. É a referência anterior ao bloco 1.
- `BLOCK` recebe rede, altura decimal como string, hash anterior, lista de hashes de transferências e hash do estado projetado após o bloco. A ordem crescente usa horário e depois hash de transferência. As assinaturas são verificadas separadamente para que reassinar não altere a identidade do bloco.

O limite lógico por bloco é **256 KiB (262.144 bytes)**. Contamos 4 bytes mais o tamanho do cabeçalho JSON compacto em ASCII `["VALINS","1","BLOCK",rede,altura_em_texto,anterior,resultado,emissao_booleana]`. Cada operação soma os bytes da mensagem canônica, da assinatura e do aceite, mais 4 bytes de comprimento por campo, mesmo vazio. Votos e sobrecarga do transporte ficam fora dessa conta.

A janela valida cada altura sobre o estado projetado e também valida todas as reservas sobre o último checkpoint. Assim, uma entrada provisória não financia outra saída. Por simplicidade, uma conta removida na projeção não recebe novos créditos e um nome liberado aguarda consolidação para ser reutilizado. Um conflito de nonce ou ordem rejeita o lote inteiro. A seleção de transações da fila ainda está em aberto.

`Window.branch(keep, *suffix)` mantém as primeiras alturas indicadas e verifica o restante desde o checkpoint. Descendentes do caminho descartado precisam ser reconstruídos. `advance_local` exige seis blocos e o hash do mais antigo, consolida só esse bloco e recalcula as reservas dos outros cinco. O chamador fornece um checkpoint e uma âncora confiáveis na retomada. A janela não comprova passagem de tempo, quórum ou legitimidade dessa âncora.

## Extensão monetária v0.7

A rede experimental de emissão acrescenta ao final do array STATE o array de strings `["ISSUE_1_PERCENT","1440",nome,proprietárioHex,nóHex,alturaDeExecução]`. A altura é decimal em texto e vale "0" quando não há emissão pendente. Apenas para uma proposta de emissão, BLOCK ganha a string final `"ISSUE_1_PERCENT"`. Na execução, o novo hash de estado já inclui os créditos e o encerramento do agendamento. A forma sem política preserva os hashes da versão anterior. Consulte a [regra de emissão](EMISSAO.md).
