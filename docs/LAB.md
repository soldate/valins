# Laboratório local v0.15.0

**Compatibilidade.** A v0.15.0 usa novos volumes v8. O prazo assinado e a nova prioridade mudam o protocolo. Os volumes v7 ficam preservados, sem migração automática. Se a porta 8787 estiver ocupada pela v7, pare o painel anterior com `docker compose -p valins-lab-v7 -f compose.lab.yaml --profile web stop`. Na primeira inicialização, o serviço de preparação gera os certificados TLS locais. Preserve os volumes de cada nó e da gênese. O experimento de emissão continua separado no projeto v5.

Na raiz do projeto, com Docker e Compose instalados, execute os comandos abaixo. O primeiro constrói a imagem, cria os volumes e aguarda a resposta HTTP dos quatro processos.

```sh
./lab up
./lab status
./lab logs
```

Ctrl+C encerra o acompanhamento dos logs. Os nós continuam executando. Para comparar estados, use o hash na **mesma altura**. O status consulta cada nó em sequência e pode atravessar a mudança de altura. Os saldos e pesos estão em centavos. O indicador de saúde do Docker verifica o servidor HTTP, sem garantir progresso.

## Pelo VS Code

Abra a pasta do projeto no VS Code com o Docker em execução. Em **Executar e Depurar**, selecione **Valins — Carteira local** e clique na seta verde ou pressione **F5**. O VS Code inicia os quatro nós e abre a carteira no Google Chrome. **Shift+F5** encerra a sessão e executa `./lab down`, que também para os nós que já estavam rodando e preserva os volumes.

## Carteira no navegador

Execute `./lab web` na raiz do projeto. O comando inicia os quatro nós e a interface do laboratório padrão. Abra [http://127.0.0.1:8787](http://127.0.0.1:8787) no computador do Docker. Use o endereço exato. O painel só aceita esse endereço local. A interface se adapta a telas pequenas e não fica disponível na internet nem na rede Wi-Fi.

### Abrir sua conta gratuita

1. Expanda **Criar ou abrir carteira pessoal**. Deixe o arquivo vazio, escolha uma senha de teste e baixe sua carteira criptografada. Para conferir o backup, clique em **Bloquear** e reabra o arquivo com a senha. A chave privada é gerada e usada no navegador. Use apenas uma cópia local de confiança do laboratório.
2. Escolha um representante de n1 a n4 e copie o código de recebimento. O código longo contém a chave pública e sua autorização assinada. Ainda não há conta na rede. Para o primeiro recebimento, compartilhe o texto completo. Ele é grande demais para um QR Code único.
3. Selecione `@joao`, clique em **Pagar** e envie 10 valins ao código. Confira o endereço. Aguarde a confirmação e selecione a nova conta pelo endereço abreviado. O saldo deve ser 10,00.
4. Clique em **Comprar nome**, informe um nome disponível como `@maria` e confirme. A carteira aberta assina localmente. Se o registro for confirmado, 1 valim sai de circulação e o saldo fica em 9,00. Um pedido recusado não custa nada. O endereço original continua válido.
5. Se quiser mudar o voto delegado, selecione sua conta, escolha outro representante e clique em **Trocar representante**.
6. Clique em **Bloquear** ao terminar. Para assinar novamente, reabra o arquivo no navegador. Os arquivos do navegador e do terminal usam formatos distintos e devem ser reabertos na interface de origem.

### Pagar uma conta ativa

1. Selecione uma conta. Veja saldo confirmado, extrato, representante e identificador da carteira. O filtro separa entradas e saídas.
2. Em **Receber**, copie o código ou leia o QR Code com um leitor externo. O texto identifica o titular e a instância atual. Não é um código Pix. O painel não acessa a câmera.
3. Em outra conta, escolha **Pagar**. Cole o código ou digite o nome. Confira o identificador do destinatário antes de autorizar. Um código antigo é recusado quando alguém reutiliza o nome. O painel também sinaliza mudança de titular comparando o endereço com o de um envio anterior pelo mesmo navegador.
4. Nas quatro contas iniciais, confirme na tela. Para uma carteira criada no terminal, use **Preparar assinatura**, confira o comando `./lab assinar` e execute-o na raiz do projeto. Verifique nome, valor e carteira no terminal antes de assinar. Nunca digite a senha do terminal no navegador. Se o estado mudar, prepare outro pedido.
5. Aguarde o bloco e confira a entrada no extrato. Contas diferentes podem ter pagamentos pendentes ao mesmo tempo. A carteira acompanha cada pedido pelo identificador da operação assinada. Se a rede ficar sem quórum, a tela informa quanto apoio falta e bloqueia novos pagamentos. Se perder a conexão, confira o extrato antes de repetir o pedido.

Use `./lab down` para parar a interface e os nós. As carteiras individuais, os saldos e o histórico ficam nos volumes locais. O navegador usa o arquivo baixado, sem guardar a chave privada nos volumes do servidor.

### Quando posso repetir uma operação?

Pagamentos, troca de representante e registro de nome compartilham uma vaga por conta por bloco e uma pendência por conta na fila local. A carteira informa o prazo de inclusão. Se a altura aberta for 40, os únicos blocos elegíveis são 41 e 42. Com a cadência normal, o segundo abre em até 30 segundos.

- **Aguardando inclusão** significa que o pedido ainda pode entrar em um bloco.
- **Em votação** indica que o candidato observado inclui o pedido. A inclusão ainda pode mudar.
- **Aguardando o checkpoint** aparece quando as oportunidades passaram e ainda falta a decisão final.
- **Confirmada** indica que a operação entrou no histórico consolidado.
- **Expirada** indica que o checkpoint chegou à última altura elegível sem a operação. Confira o extrato antes de repetir.

O navegador guarda o recibo por conta quando o armazenamento local está disponível. O terminal mostra a última altura válida. A troca de navegador ou de nó pode perder a visão da fila. Uma rede parada não avança o prazo. Os 30 segundos estimam o tempo de inclusão e não garantem a confirmação.

### Caminho dos blocos

Na tela principal, escolha **Ao vivo** para ver o último checkpoint, até quatro blocos provisórios e o próximo pedido. A linha acompanha o pedido pendente da rede automaticamente. Clique em um bloco para fixar o número e acompanhar a operação mesmo quando a fila andar. Use **Seguir fila** para voltar ao acompanhamento automático. O número do bloco no extrato também abre os detalhes de uma operação anterior.

Um pagamento **agendado** ainda está na fila. Durante a **discussão** e a **votação**, o bloco é provisório. **Com quórum** significa que o nó já observou votos suficientes. **Sem quórum** indica que o prazo passou e faltam votos. O saldo muda quando o bloco aparece como **confirmado**. Fases breves podem passar entre consultas.

Escolha **Simular 4 × 15 s** para visualizar os turnos sobrepostos do [simulador](SIMULATION.md). Clique no bloco #1 e acompanhe os turnos. Aos 45 segundos virtuais ele está no quarto turno. Aos 60 segundos entra no checkpoint e o bloco #2 passa ao turno definitivo. Use o controle de tempo para pausar ou rever uma etapa. O exemplo mostra o apoio ao ramo preferido com cinco representantes simulados, sem perda de mensagens. O laboratório ao vivo usa quatro representantes e o relógio real. Abrir a simulação não altera a conta nem interrompe os nós.

### Acompanhar um bloco

Na seção **Rede**, clique em **Acompanhar bloco**. Escolha a visão de N1, N2, N3 ou N4. A carteira consulta o nó selecionado enquanto o painel está aberto. Uma marca indica que aquele nó recebeu a opinião ou o voto. O traço indica ausência de registro. No quarto turno, a coluna de opinião mostra o apoio do turno anterior. O quórum depende da soma dos saldos representados pelos votos definitivos.

O painel distingue discussão, votação, quórum atingido e falta de quórum. Quando a rodada avança, clique em **Ver #… confirmado** para pausar e consultar o último bloco que o nó consolidou desde que iniciou. **Voltar ao vivo** retoma o acompanhamento. Uma fase breve pode passar entre consultas. Após reiniciar, o nó precisa confirmar outro bloco para exibir esse resumo.

Para acompanhar um pagamento, faça o envio e abra o painel. A primeira oportunidade de inclusão é a próxima altura aberta. A estimativa muda se outra proposta ganhar. Primeiro aparece o número do bloco agendado. Quando a rodada correspondente começa, o painel mostra a operação que faz parte do candidato. O painel mostra quantas pontas diferentes o nó observou. Os blocos provisórios podem mudar até a votação definitiva. Veja [os tempos e as regras de votação](CONSENSUS.md).

## Carteira individual

No laboratório padrão, aguarde o primeiro bloco. Use `./lab criar` em um terminal interativo. Digite duas vezes uma senha de teste com pelo menos 12 caracteres. O comando gera a chave localmente e mostra o identificador da carteira. Para rever os identificadores, use `./lab carteiras`.

**Faça o backup antes do primeiro depósito.** Substitua `ID` pelo identificador exibido. Use um arquivo novo e mantenha a cópia fora do repositório.

```sh
./lab backup ID "$HOME/maria.valins"
./lab receber ID n2
# Copie o código completo que começa por valins1: e substitua CODIGO
./lab pagar @joao CODIGO 10
# Após o depósito, substitua ENDERECO pelo endereço público que começa por v
./lab nome ENDERECO @maria
./lab status
```

A carteira e a conta têm funções diferentes. Criar a carteira gera uma chave e não reserva o nome. Maria assina a escolha de `n2` ao emitir seu código. João usa esse código para transferir 10 valins. Quando a conta aparecer no checkpoint, Maria pode registrar `@maria` por 1 valim. Confira o identificador antes de assinar. O representante precisa estar disponível para aceitar a abertura. Os quatro titulares iniciais usam chaves de demonstração sem senha.

Aguarde a altura indicada depois de cada operação. O extrato mostra apenas operações confirmadas da instância atual, em centavos. É uma consulta pública no laboratório. A senha é solicitada para assinar com uma carteira individual.

```sh
./lab extrato @maria
./lab pagar @maria @anap 1,50
# Após a confirmação
./lab trocar @maria n3
# Após a confirmação
./lab extrato @maria
```

Nesse exemplo, Maria fica com 750 centavos. A oferta total caiu em 100 centavos com o registro.

### Restaurar o acesso

```sh
./lab restaurar "$HOME/maria.valins"
./lab conferir ID
```

O primeiro comando valida a assinatura do arquivo e importa a carteira criptografada. Confira o identificador com o original. O segundo testa a senha e o par de chaves. **É preciso ter o arquivo e a senha.** Não há redefinição nem chave de recuperação separada. A cópia não inclui o histórico da rede. Em outra instalação, o saldo só estará disponível se ela tiver o mesmo histórico.

O volume `vault` guarda as carteiras individuais e só é montado pelo serviço de carteira. Os quatro nós não recebem a senha nem a chave privada do titular. Neste protótipo o mesmo cliente local tem acesso aos arquivos criptografados de todos os usuários da instalação. Use uma máquina confiável e apenas dados fictícios. Veja os [limites de segurança](SECURITY.md).

## Pagamentos pelo terminal

No laboratório padrão, depois do primeiro bloco, escolha duas contas ativas. As contas iniciais são `@joao`, `@anap`, `@bianca` e `@leon`. Use valores em valins com até duas casas decimais. Tanto `12,50` quanto `12.50` enviam 1.250 centavos.

```sh
./lab pagar @joao @anap 12,50
./lab status
```

O comando assina o pedido e o envia ao representante da origem. A altura informada é uma estimativa. Confira a operação com `./lab extrato @joao` e confira `balances`, em centavos, nos quatro nós. Em um laboratório novo, João passa de 9.900 para 8.650 e Ana de 10.100 para 11.350. Para desfazer o efeito nos saldos, execute `./lab pagar @anap @joao 12,50` e aguarde a confirmação.

**O saldo zero inicia um prazo.** A remoção ocorre após 5.760 alturas sem nome ou 2.102.400 com nome. Um novo depósito interrompe o prazo. Após a remoção, o nome fica livre e a chave pode receber novamente pelo código de abertura. Confirme o identificador da carteira no extrato antes de enviar para um nome reutilizado. O comando rejeita saldo insuficiente, destino igual à origem e contas inativas. A carteira verifica se há outro pedido pendente da mesma origem na fila consultada. Essa observação local pode estar atrasada. O experimento opcional de emissão não aceita pagamentos pelo terminal.

Faça os experimentos abaixo com a distribuição inicial de saldos e representantes.

## Experimento de falha

1. Execute `./lab stop n4`. Observe as alturas com `./lab status` ou `./lab logs`. Os outros três ainda representam 75% da oferta.
2. Após duas alturas, execute `./lab start n4`. Ele lê o último estado SQLite, pede as assinaturas das alturas seguintes e verifica cada quórum localmente. Confira os hashes no log.
3. Com os saldos iniciais, execute `./lab stop n3 n4`. Aguarde até dois turnos de 15 segundos após o aquecimento e consulte `./lab status`. Os dois nós restantes representam 20.000 centavos. Confira `phase` igual a “sem quórum”, `quorum` de 20.001, `vote_weight` de 20.000 e `missing` de 1. O campo `participating` soma os votos válidos de todos os candidatos. A altura fica parada. Retome com `./lab start n3`, confira o avanço e execute `./lab start n4`.
4. Veja CPU, memória e tráfego acumulado com `./lab stats`. Encerre com `./lab down`. Ao executar `./lab up` novamente os dados serão reutilizados. Não remova volumes individuais.

## Troca com o banco desligado

Em uma instalação nova, aguarde `height` chegar a 1. Execute `./lab stop n1` e espere 30 segundos sem contato. Nos demais nós, `./lab status` mostra um aviso em `alerts` para `@joao`. Esse teste mede a comunicação HTTP local. Um nó que responde pode estar sem votar.

Execute `./lab trocar @joao n2`. A carteira tenta o representante e, sem conexão, envia a outro nó disponível. Aguarde a confirmação e confira `representatives`, `balances` e `weights` com `./lab status`. João mantém 99 valins e n2 passa a representar 200, somando os 101 de Ana. Execute `./lab start n1`. O retorno de n1 não desfaz a escolha. Para restaurar a distribuição original, use `./lab trocar @joao n1` e aguarde a confirmação.

A carteira de teste reúne as quatro chaves de titulares em um volume separado. A carteira envia o pedido por HTTP interno e reconstrói o extrato com operações confirmadas fornecidas pelo nó. Cada nó guarda a própria fila e o histórico em SQLite. Preserve os volumes ao reiniciar.

## Escopo

O serviço de inicialização tem acesso aos quatro volumes durante a preparação. Cria chaves locais descartáveis e uma gênese comum, confere as identidades nas inicializações seguintes e sai. Cada nó em execução monta seu próprio volume e lê a gênese pública em um volume somente para leitura. A chave privada local fica sem criptografia no volume. Os nós não publicam portas. O comando opcional `./lab web` publica apenas o painel em `127.0.0.1:8787`. Os nós trocam avisos por WSS e dados por HTTPS na porta 443 interna. A carteira, o terminal e os testes de saúde ainda usam HTTP interno na porta 8080.

Cada conta inicial começa com 100 valins. A primeira transferência, de 1 valim de `@joao` para `@anap`, já vem assinada na gênese de teste. Na experiência padrão, os blocos seguintes ficam vazios até um pedido. Os nós podem propor ramos diferentes. Cada nó escolhe o caminho de maior apoio a partir do último checkpoint. A [descoberta de pares](PEERS.md) fica restrita à lista de nós do laboratório. O laboratório persiste os pedidos, hashes, assinaturas e diário do assinante. Os saldos são reconstruídos na retomada. O histórico cresce enquanto estiver ligado.

Cada bloco passa por quatro turnos de 15 segundos. O primeiro checkpoint leva cerca de um minuto. Depois, com quórum, a rede confirma um bloco a cada 15 segundos. A fila comporta 1.024 pedidos por nó e aceita um pedido pendente por conta de origem. Um bloco pode incluir várias operações até 2 MiB lógicos. Em caso de congestionamento, pedidos com prioridade menor podem sair da fila. Confira o extrato antes de repetir um pagamento. A espera na fila é adicional aos 60 segundos de votação. O prazo pode aumentar sem limite quando falta quórum.

Para testar um lote no Docker, envie pagamentos de duas contas diferentes no começo do mesmo turno. Por exemplo, em contas de demonstração com saldo, rode `./lab pagar @joao @bianca 2,00` e `./lab pagar @anap @leon 1,50`. Confira a altura de confirmação nos dois extratos. Para reproduzir o teste de capacidade com chaves de teste em memória, execute `pytest -s tests/test_capacity.py` com as dependências de desenvolvimento instaladas.

A rota interna `/tip/N` serve as assinaturas da ponta N e referências dos lotes. A rota `/batch/HASH` fornece um lote e `/ledger/N` devolve a próxima altura não vazia após N, com todas as operações. O extrato aplica o lote inteiro de uma só vez. Os nós retransmitem assinaturas verificadas e reconstroem o histórico local no reinício. O nó só dispensa a espera na recuperação quando pares com maioria absoluta de peso indicam que já arquivaram o turno. A verificação do quórum definitivo continua obrigatória. A rede de laboratório é isolada e pressupõe operadores confiáveis para esse aviso. Não exponha a porta dos nós na internet.
