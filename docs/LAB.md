# Laboratório local v0.6

Na raiz do projeto, com Docker e Compose instalados, execute os comandos abaixo. O primeiro constrói a imagem, cria os volumes e aguarda a resposta HTTP dos quatro processos.

```sh
./lab up
./lab status
./lab logs
```

Ctrl+C encerra o acompanhamento dos logs. Os nós continuam executando. Para comparar estados, use o hash na **mesma altura**. O status consulta cada nó em sequência e pode atravessar a mudança de altura. Os saldos e pesos estão em centavos. O indicador de saúde do Docker verifica o servidor HTTP, sem garantir progresso.

## Experimento de falha

1. Execute `./lab stop n4`. Observe as alturas com `./lab status` ou `./lab logs`. Os outros três ainda representam 75% da oferta.
2. Após duas alturas, execute `./lab start n4`. Ele lê o último estado SQLite, pede as assinaturas das alturas seguintes e verifica cada quórum localmente. Confira os hashes no log.
3. Para testar falta de quórum, pare dois com `./lab stop n3 n4`. Aguarde uma rodada completa após a parada. Os nós restantes devem ficar aguardando quórum. Retome com `./lab start n3 n4`.
4. Veja CPU, memória e tráfego acumulado com `./lab stats`. Encerre com `./lab down`. Ao executar `./lab up` novamente os dados serão reutilizados. Não remova volumes individuais.

## Escopo

O serviço de inicialização tem acesso aos quatro volumes durante a preparação. Cria chaves locais descartáveis e uma gênese comum, confere as identidades nas inicializações seguintes e sai. Cada nó em execução monta somente seu volume e a gênese pública em modo de leitura. A chave privada local fica sem criptografia no volume. Nenhuma porta é publicada. O HTTP interno sem TLS só serve para esta experiência.

Cada conta começa com 100 valins. A única transferência, de 1 valim de n1 para n2, já vem assinada na gênese de teste. Os blocos seguintes são vazios. O candidato é conhecido e reconstruído por todos. Não há envio de pagamentos arbitrários, seleção entre ramos, descoberta de pares nem sincronização pública. O laboratório persiste saldos, hashes, votos de quórum e diário do assinante. O histórico cresce enquanto estiver ligado.

Cada altura tem sua própria janela local de teste, com seis ciclos de um segundo, preferência de 100 ms e até 150 ms adicionais de espera aleatória. O nó só assina seu voto após seis segundos locais. Ao receber quórum válido pode aplicar a decisão já certificada sem esperar de novo. Isso pressupõe relógios e assinantes honestos em peso suficiente. Os pares consultam uns aos outros por HTTP e repassam o conjunto conhecido de mensagens. A consulta periódica repete dados e não é otimizada para banda. Medições no mesmo host não estimam latência da internet.
