# Laboratório local v0.8

A versão 2 das mensagens de consenso usa projetos Compose separados dos anteriores. O laboratório cria novas identidades de teste e mantém intactos os volumes antigos.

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
3. Pare três nós com `./lab stop n2 n3 n4`. Observe o avanço do n1 e o campo `participating`, em centavos. Retome com `./lab start n2 n3 n4`. O laboratório padrão usa o mesmo candidato em todos os nós. Para testar históricos concorrentes use o simulador.
4. Veja CPU, memória e tráfego acumulado com `./lab stats`. Encerre com `./lab down`. Ao executar `./lab up` novamente os dados serão reutilizados. Não remova volumes individuais.

## Escopo

O serviço de inicialização tem acesso aos quatro volumes durante a preparação. Cria chaves locais descartáveis e uma gênese comum, confere as identidades nas inicializações seguintes e sai. Cada nó em execução monta somente seu volume e a gênese pública em modo de leitura. A chave privada local fica sem criptografia no volume. Nenhuma porta é publicada. O HTTP interno sem TLS só serve para esta experiência.

Cada conta começa com 100 valins. A única transferência, de 1 valim de n1 para n2, já vem assinada na gênese de teste. Os blocos seguintes são vazios. O candidato é conhecido e reconstruído por todos. Não há envio de pagamentos arbitrários, seleção entre ramos, descoberta de pares nem sincronização pública. O laboratório persiste saldos, hashes, votos de quórum e diário do assinante. O histórico cresce enquanto estiver ligado.

Cada altura tem seis ciclos de um segundo e um ciclo para coletar votos. O nó assina depois dos seis segundos e pode apurar após o sétimo. Para recuperar alturas já arquivadas pelos pares, verifica as assinaturas apresentadas sem repetir o prazo local. O laboratório confia na indicação de arquivamento do par e não comprova que recebeu a votação completa. A consulta HTTP periódica pode repetir dados.
