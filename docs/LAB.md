# Laboratório local v0.10

A versão 3 do laboratório usa projetos Compose separados dos anteriores. O laboratório cria novas identidades de teste e mantém intactos os volumes antigos.

Na raiz do projeto, com Docker e Compose instalados, execute os comandos abaixo. O primeiro constrói a imagem, cria os volumes e aguarda a resposta HTTP dos quatro processos.

```sh
./lab up
./lab status
./lab logs
```

Ctrl+C encerra o acompanhamento dos logs. Os nós continuam executando. Para comparar estados, use o hash na **mesma altura**. O status consulta cada nó em sequência e pode atravessar a mudança de altura. Os saldos e pesos estão em centavos. O indicador de saúde do Docker verifica o servidor HTTP, sem garantir progresso.

## Pagamentos pelo terminal

No laboratório padrão, depois do primeiro bloco, escolha duas contas ativas entre `@joao`, `@ana`, `@bia` e `@leo`. Use valores em valins com até duas casas decimais. Tanto `12,50` quanto `12.50` enviam 1.250 centavos.

```sh
./lab pagar @joao @ana 12,50
./lab status
```

O comando assina e agenda o pedido duas alturas à frente. Aguarde `height` atingir a altura indicada e confira `balances`, em centavos, nos quatro nós. Em um laboratório novo, João passa de 9.900 para 8.650 e Ana de 10.100 para 11.350. Para desfazer o efeito nos saldos, execute `./lab pagar @ana @joao 12,50` e aguarde a confirmação.

**Enviar todo o saldo encerra a conta.** O laboratório não recria contas. O comando rejeita saldo insuficiente, destino igual à origem e contas inativas. A fila aceita um único pedido pendente entre pagamentos e trocas. O experimento opcional de emissão não aceita pagamentos pelo terminal.

Faça os experimentos abaixo com a distribuição inicial de saldos e representantes.

## Experimento de falha

1. Execute `./lab stop n4`. Observe as alturas com `./lab status` ou `./lab logs`. Os outros três ainda representam 75% da oferta.
2. Após duas alturas, execute `./lab start n4`. Ele lê o último estado SQLite, pede as assinaturas das alturas seguintes e verifica cada quórum localmente. Confira os hashes no log.
3. Pare três nós com `./lab stop n2 n3 n4`. Observe o avanço do n1 e o campo `participating`, em centavos. Retome com `./lab start n2 n3 n4`. O laboratório padrão usa o mesmo candidato em todos os nós. Para testar históricos concorrentes use o simulador.
4. Veja CPU, memória e tráfego acumulado com `./lab stats`. Encerre com `./lab down`. Ao executar `./lab up` novamente os dados serão reutilizados. Não remova volumes individuais.

## Troca com o banco desligado

Em uma instalação nova, aguarde `height` chegar a 1. Execute `./lab stop n1` e espere 14 segundos sem contato. Nos demais nós, `./lab status` mostra um aviso em `alerts` para `@joao`. Esse teste mede a comunicação HTTP local. Um nó que responde pode estar sem votar.

Execute `./lab trocar @joao n2`. A carteira agenda a troca duas alturas à frente. Aguarde a altura indicada e confira `representatives`, `balances` e `weights` com `./lab status`. João mantém 99 valins e n2 passa a representar 200, somando os 101 de Ana. Execute `./lab start n1`. O retorno de n1 não desfaz a escolha. Para restaurar a distribuição original, use `./lab trocar @joao n1` e aguarde a confirmação.

A carteira de teste reúne as quatro chaves de titulares em um volume separado. Aceita um pedido pendente por vez e grava os pedidos assinados em um volume compartilhado para reprodução do histórico. Preserve esse volume ao reiniciar. Essa fila local pressupõe um ambiente confiável. A distribuição de pedidos entre servidores independentes ainda precisa ser implementada.

## Escopo

O serviço de inicialização tem acesso aos quatro volumes durante a preparação. Cria chaves locais descartáveis e uma gênese comum, confere as identidades nas inicializações seguintes e sai. Cada nó em execução monta seu próprio volume e lê a gênese pública e os pedidos assinados em volumes somente para leitura. A chave privada local fica sem criptografia no volume. Nenhuma porta é publicada. O HTTP interno sem TLS só serve para esta experiência.

Cada conta começa com 100 valins. A primeira transferência, de 1 valim de `@joao` para `@ana`, já vem assinada na gênese de teste. Na experiência padrão, os blocos seguintes ficam vazios até um pedido. O candidato é conhecido e reconstruído por todos. Não há seleção entre ramos, descoberta de pares nem sincronização pública. O laboratório persiste saldos, hashes, votos de quórum e diário do assinante. O histórico cresce enquanto estiver ligado.

Cada altura tem seis ciclos de um segundo e um ciclo para coletar votos. O nó assina depois dos seis segundos e pode apurar após o sétimo. Para recuperar alturas já arquivadas pelos pares, verifica as assinaturas apresentadas sem repetir o prazo local. O laboratório confia na indicação de arquivamento do par e não comprova que recebeu a votação completa. A consulta HTTP periódica pode repetir dados.
