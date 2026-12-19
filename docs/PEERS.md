# Como os nós se encontram

**WSS é uma conexão WebSocket protegida por TLS.** Um dos nós inicia a conexão. Os dois podem enviar novidades por ela enquanto estiver aberta. Quem fez a apresentação inicial pode sair do ar sem encerrar as conexões dos outros.

## Experimento local

1. O Docker prepara os quatro nós e os certificados do laboratório. Cada nó tem sua chave TLS em seu próprio volume. Os certificados públicos vêm da gênese local.
2. No primeiro uso, N1 é o contato inicial. Para indicar outros contatos, use `VALINS_SEEDS=n1,n2 ./lab web`. A lista aceita os nomes do laboratório. Os nós guardam os vizinhos em `peers.json` no volume individual, aprendem novos nomes por conexões autenticadas e descartam nomes externos. Se estiverem isolados depois de quatro segundos, tentam os pares conhecidos da gênese.
3. Para evitar duas conexões por par, o nó com nome maior inicia a ligação. N4 pode ligar para N2 e N2 pode responder pelo mesmo canal. Há um teto de 12 vizinhos, mas a rede de quatro nós permite testar até três por nó.
4. Cada nó anuncia mudanças de turno, votos, identificadores da fila e vizinhos por `wss://N/events`. O destinatário busca por HTTPS apenas os pedidos e lotes ausentes. Um nó atrasado pode pedir um turno arquivado. Os dois serviços dividem a porta interna 443 e exigem certificados de ambos os lados. O operador da carteira vê as conexões em **Rede**.
5. O voto exige a assinatura do representante e o quórum usa o saldo consolidado. Apresentar vizinhos ou manter muitas conexões não concede votos.

Para testar a indisponibilidade de N1, aguarde as conexões aparecerem, execute `./lab stop n1` e confira `./lab status`. Com a distribuição inicial, os outros três ainda têm maioria. Envie `./lab pagar @anap @leon 1,50`, confira o extrato e religue N1 com `./lab start n1`. Compare hashes na mesma altura. Sem maioria de saldo conectada, a rede deve esperar mesmo que todos os canais restantes funcionem.

## Proposta para a rede pública

O site valins.com.br poderá publicar uma lista inicial de endereços. O instalador também deverá aceitar endereços manuais e listas mantidas por operadores independentes. A primeira conexão precisa de pelo menos um endereço alcançável. Uma referência de gênese confiável deve vir da configuração do nó e ser conferida independentemente da lista de vizinhos.

Uma fonte inicial única pode esconder nós honestos ou indicar apenas máquinas do mesmo operador. Guardar endereços ajuda em reinícios, mas repetir as indicações de uma única fonte pode manter um nó isolado. Para reduzir o risco, precisamos de fontes independentes, conexões com operadores e redes diferentes e renovação parcial dos vizinhos. O tempo por si só não traz essa independência.

Este laboratório não consulta nem publica uma lista no domínio. A admissão pública de nós, a diversidade entre provedores, a renovação dos certificados e os testes de conectividade entre servidores ainda estão em aberto.
