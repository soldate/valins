# Emissão após a fundação

A [fundação](FUNDACAO.md) define a distribuição inicial por dia de participação. Após a gênese, operar um nó não gera crédito diário.

## Regra proposta para a próxima versão

Uma proposta aprovada autoriza até 1% de aumento. Após 1.440 blocos, cada conta recebe `saldo_em_centavos // 100`. A emissão total é a soma dos créditos individuais. As frações não são emitidas, acumuladas ou destinadas a terceiros. Não há conta especial do programador. Se todos os saldos forem menores que 1 valim, o aumento será zero. Dividir o mesmo saldo entre contas pode reduzir o crédito total.

Exemplo com duas contas de 0,01 e 101,99 valins. Os créditos são zero e 1,01. A oferta de 102,00 passa a 103,01. A aprovação exige votos definitivos favoráveis de mais da metade da oferta consolidada antes do bloco.

## Comportamento legado do protótipo v0.11.1

**O código abaixo ainda distribui o resíduo à conta de teste.** A regra por conta precisa ser implementada e testada antes de ativar a proposta. A alteração muda o hash do estado e exige uma versão compatível em todos os nós.

 O laboratório usa apenas valores fictícios. A cotação de R$ 1,00 é uma referência brasileira para o comércio. O protocolo não compra valins de volta, não garante paridade e não reduz saldos para sustentar a cotação.

## Como testar

Com Docker Compose, simule a aprovação com três assinantes e avance por blocos vazios até o pagamento. Só o bloco da aprovação passa por votação nesta demonstração acelerada.

```sh
docker compose run --rm --build demo valins emissao --teste-centavos 101
docker compose run --rm demo valins emissao --teste-centavos 100
docker compose run --rm demo valins emissao --quote-url https://valins.com.br/cotacao
```

Para executar quatro nós com consulta externa, use o modo abaixo. Ele cria outro projeto Compose com volumes separados. Permite saída para a internet sem publicar portas. O laboratório padrão continua isolado.

```sh
export VALINS_MONETARY=1
export VALINS_QUOTE_URL=https://valins.com.br/cotacao
./lab up
./lab status
./lab down
unset VALINS_MONETARY VALINS_QUOTE_URL
```

O comando avulso prioriza `--quote-url`, depois a variável de ambiente e por fim o endereço acima. O Compose passa a variável aos quatro nós. Para variar por nó, defina a variável no serviço correspondente de uma cópia local de compose.issuance.yaml. Não coloque credenciais na URL. A resposta HTTPS deve ser um objeto JSON como `{"brl_centavos":101}` para R$ 1,01. O endereço do projeto responde `{"brl_centavos":null}` enquanto não houver preço disponível.

## Regras executadas pela v0.11.1

1. O nó confia na fonte escolhida. Sem preço válido ou com cotação de até 100 centavos, ele prefere o bloco comum. Acima disso pode propor o bloco com emissão. O preço orienta a opinião inicial. O voto final segue a preferência coletiva, inclusive se a fonte local divergir. O preço não participa da validação posterior. Uma fonte desatualizada ou manipulada pode influenciar muitos nós.
2. A proposta integra o hash do bloco. O voto vale pelo saldo que o nó representa. A aprovação exige `2 × peso favorável > oferta consolidada`. Aprovar na altura H agenda o crédito em H + 1.440. Outra proposta fica bloqueada até a execução. Uma queda posterior na cotação não cancela o crédito.
3. O prazo é medido por alturas consolidadas. A meta de 24 horas pressupõe um bloco por minuto. O laboratório acelerado usa sete segundos por decisão, portanto o relógio real dele é diferente. O campo `issue_due` indica a altura agendada e zero indica ausência de emissão pendente.
4. Aplicam-se primeiro as transferências da altura de execução. Em centavos inteiros, o teto a distribuir é `oferta // 100`. Cada conta recebe `saldo // 100`. O programador recebe também a diferença entre o teto e a soma desses créditos. Uma fração inferior a um centavo no cálculo global não é criada nem acumulada. O aumento efetivo pode ficar ligeiramente abaixo de 1%.
5. A identidade do programador, inclusive a chave pública, entra no hash do estado inicial. O laboratório usa uma identidade descartável, a conta n4. Nenhuma chave definitiva foi designada. Se a conta estiver ausente e houver resíduo, o protocolo recria a conta com a identidade reservada. A chave não dá poder especial de emissão.

A distribuição favorece o programador e pode concentrar votos com o tempo. Se todas as contas tiverem menos de um valim, todo o aumento pode ir para ele. A dependência de uma fonte comum, o tamanho potencial do resíduo e o uso de alturas em vez de um relógio precisam ser avaliados antes de qualquer uso público.
