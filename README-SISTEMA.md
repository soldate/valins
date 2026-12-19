# Valins — proposta do sistema e plano de implementação

Queremos preservar a experiência de pagar com dinheiro estatal pelo Pix e mudar duas coisas na moeda que usamos para pagar. A primeira é **quem se beneficia da criação de dinheiro novo**. A segunda é quanto poder se concentra nas mãos de quem opera o sistema.

Este documento apresenta a proposta. O [documento técnico](docs/SPECIFICATION.md) descreve a especificação experimental v0.14 e os testes da primeira entrega. O [laboratório local](docs/LAB.md) permite criar carteiras e abrir contas pelo terminal, consultar o extrato e preparar pagamentos pelo navegador. O nó público é uma etapa futura.

## Como nascem os primeiros valins?

A proposta é contar **dias de operação comprovada antes do lançamento**. Cada nó elegível recebe na gênese o mesmo valor por dia reconhecido. Quem começa mais cedo pode acumular mais dias. A regra vale igualmente para o criador e para os demais participantes. A oferta inicial será a soma desses saldos.

A regra é de **24 valins por dia reconhecido**, até **672 valins por nó** em 28 dias. A proposta é contar os dias de operação dos nós de **1º a 28 de fevereiro de 2027** e distribuir os primeiros valins em **1º de março de 2027**, no lançamento. Ainda não há inscrições ou contagem em curso. Os testes de hoje não dão direito a moedas.

Cada nó fundador deverá ter domínio próprio, IPv4 público exclusivo entre os participantes e chave própria. Uma pessoa poderá operar vários nós. A contagem termina na gênese. Depois disso, abrir um banco não cria valins.

Leia a [proposta de fundação](docs/FUNDACAO.md) e o [guia do operador](docs/OPERADOR.md), com planejamento da hospedagem e da atualização diária automática. Hoje a atualização do laboratório é manual.

## Por que criar outra moeda?

Para quem paga, nossa referência é o dinheiro estatal com a conveniência do Pix. A pessoa informa o destino e o valor, confirma e vê o resultado na hora, sem pagar tarifa pela transferência. O Pix é o meio de pagamento. A questão que queremos enfrentar está na emissão da moeda que circula por ele.

Nossa principal crítica ao dinheiro estatal, que usamos quase inteiramente em formato eletrônico, é distributiva. Quando novas unidades entram em circulação sem que os saldos existentes cresçam na mesma proporção, alguns recebem uma parcela maior da oferta e outros perdem participação. Consideramos essa diferença o principal problema a resolver, mesmo que o sistema de pagamentos funcione perfeitamente.

### O real como referência

Queremos que um comerciante que cobra R$ 50 possa pensar em algo próximo de 50 valins. Isso é uma meta de preço, sem garantia de conversão, juros ou poder de compra. Aumentar a quantidade de valins pode aliviar a pressão de alta. Se a cotação cair, a política monetária nunca reduz os saldos.

Acima de R$ 1,00, cada nó pode propor uma emissão de **até 1% da base monetária**. A aprovação exige o mesmo quórum dos blocos, mais da metade de toda a oferta consolidada antes do bloco. O crédito ocorre 1.440 blocos depois, cerca de 24 horas com blocos de um minuto. Uma parada prolonga a espera.

### O que acontece com as frações de centavo?

Na regra proposta, cada conta recebe 1% de seu saldo arredondado para baixo em centavos. Quem tem 0,01 valim recebe zero. Quem tem 101,99 recebe 1,01. Com essas duas contas, a oferta passa de 102,00 para 103,01 valins. O centavo que faltaria para completar 1% **nunca é criado**. Ninguém recebe a diferença e a conta não guarda resíduos.

O [laboratório v0.12](docs/EMISSAO.md) ainda executa a regra anterior de crédito do resíduo a uma conta de teste. A mudança acima está documentada para a próxima implementação.

## Como seria pagar

A carteira é gratuita. O primeiro pagamento para a chave pública abre uma conta sem nome. Só o titular pode registrar um nome livre como `@joao`, queimando 1 valim.

Cada titular escolhe um representante para votar com o peso do seu saldo. Se o banco sair do ar, só o titular pode assinar a troca. Ele mantém o nome e o dinheiro, mesmo que o banco antigo nunca volte. A troca precisa ser confirmada pela rede. Não há substituição automática. A chave do nó, sozinha, não permite gastar o dinheiro de João. Qualquer pessoa poderá operar um nó público, e o peso do seu voto dependerá dos saldos consolidados que representar. Um operador pode, portanto, concentrar a maioria mesmo numa rede aberta.

A carteira deve distinguir o envio de um pagamento da liberação do dinheiro para quem recebe. Se Ana tem 100 valins e envia 20 a Bruno, a carteira reserva 20 e mostra 80 disponíveis. Bruno vê 20 em trânsito. Ele só pode gastá-los quando a transferência entrar no **checkpoint**, o registro consolidado dos saldos.

O envio pode ser exibido imediatamente. A apuração experimental ocorre após quatro turnos de 15 segundos. O pagamento ainda pode ficar pendente.

## Quanto tempo a rede pode funcionar sozinha?

Dez anos sem falhas que interrompam a rede ou exijam intervenção no consenso seriam um bom resultado. Esse prazo é uma ambição de projeto. Ainda não temos evidências para estimar a probabilidade de alcançá-lo. Também precisamos medir separadamente a capacidade de continuar processando pagamentos e a de manter um histórico único.

O consenso deve funcionar automaticamente em condições normais. O [modelo de votação](docs/CONSENSUS.md) já foi [simulado com alturas sobrepostas](docs/SIMULATION.md).

- **Sem maioria.** Empate, ausência de votos ou três propostas com 40%, 30% e 30% impedem o avanço. O laboratório continua coletando votos enquanto não houver maioria.
- **Votos divididos.** Com 60% de um lado e 40% do outro, só o primeiro pode alcançar o quórum se ninguém votar duas vezes. Em 50/50, ambos aguardam. Uma troca de representante também precisa de quórum e não destrava sozinha uma rede parada.

### Quando pode ser preciso chamar pessoas

Se dois checkpoints incompatíveis já tiverem sido aceitos, os operadores podem precisar coordenar a recuperação. Como ponto de partida para os ensaios locais, propomos o seguinte procedimento.

1. Suspender novas consolidações nos nós afetados e informar às carteiras a última altura comum conhecida.
2. Preservar os dois históricos, votos assinados e registros do incidente. Comparar os hashes por altura para localizar a divergência.
3. Reproduzir o incidente e identificar quais pagamentos seriam afetados por cada caminho de recuperação.
4. Documentar a decisão, o checkpoint escolhido e seu hash. Cada operador verifica os dados antes de aderir à retomada. Informar aos usuários quais pagamentos mudaram de estado.

Esse procedimento ainda não faz parte do protocolo. Falta definir como os operadores chegam a um acordo, como tratar pagamentos conflitantes e o que fazer se não houver acordo. A rede pode continuar dividida ou parada. A v0.12 não atribui a nenhum domínio uma chave especial para decidir pela rede.

## Como começar a implementar

Vamos usar Python, um pacote em `src/valins/`, dependências declaradas em `pyproject.toml` e testes com pytest em `tests/`. Os testes e o simulador devem executar o mesmo núcleo usado pelo nó, com dados locais descartáveis e estado inicial explícito. A distribuição real e a abertura da rede pública ficam para outra etapa.

| Etapa | O que construir | Como saber que funciona |
|---|---|---|
| 1. Pagamento local | Contas, assinatura ML-DSA-65, transferência, reservas e checkpoint em memória | Uma transferência válida consolida uma vez. Uma inválida deixa o estado intacto. A soma dos saldos permanece constante. |
| 2. Consenso em simulação | Blocos determinísticos, votos e relógio virtual | Reproduzir atraso do líder, omissões, votos repetidos, maiorias incompatíveis, parada e retomada com a janela cheia. |
| 3. Nó local persistente | Gravação atômica, recuperação, comando de inicialização e Docker Compose | Interromper uma gravação, reiniciar e conferir identidade, saldos, reservas e hash do checkpoint. |
| 4. Nós independentes | Sincronização, verificação de identidade e comunicação por HTTPS | Desconectar e reconectar nós. Comparar hashes na mesma altura e sinalizar conflitos sem descartar evidências. |
| 5. Carteira | Envio assinado pelo titular e consulta de saldo | Mostrar saldo disponível, operações em trânsito e consolidação. Sinalizar suspensão e mudança de identidade da conta. |

### Primeiro ciclo de desenvolvimento

1. Abrir `docs/OPEN_QUESTIONS.md` com as [decisões pendentes](docs/SPECIFICATION.md#decisões-em-aberto-antes-da-consolidação-pública) e `docs/SECURITY.md` com as premissas e os riscos. Registrar ali o que impede uma ativação pública.
2. Definir os bytes exatos de uma transferência, fixar vetores de teste para SHA-384 e verificar a reprodução em processos distintos. Validar uma biblioteca de ML-DSA-65 e fixar sua versão. Nunca simular assinaturas.
3. Fazer o pagamento de Ana a Bruno passar por assinatura, validação, reserva e consolidação local explícita. Separar o cálculo do novo estado da gravação em disco. Testar também o descarte da proposta e a liberação da reserva.
4. Cobrir todos os [critérios de aceitação](docs/SPECIFICATION.md#critérios-de-aceitação-da-primeira-entrega), incluindo adulteração, repetição, limites numéricos e reutilização de nomes. Executar a suíte a cada alteração no GitHub e publicar no README os comandos verificados.

Antes de ajustar os quatro turnos, medir o tempo até a consolidação, a duração das paradas, as reorganizações, o consumo de banda e o custo das assinaturas. Uma simulação longa ajuda a encontrar falhas. Mesmo milhões de ciclos simulados sem incidentes não comprovam dez anos de operação real.

## Como testar um nó

O [laboratório](docs/LAB.md) usa quatro nós com identidades e bancos SQLite em volumes separados. Na raiz do projeto, execute `./lab up` para iniciar e `./lab status` para conferir as alturas. Para atualizar uma cópia clonada, use `git pull --ff-only` e depois `./lab up`. O comando `./lab down` encerra a rede e preserva os dados.

A operação pública ainda exige um procedimento de recuperação de volumes, testes de restauração, configuração de domínio, TLS e referências de confiança para sincronização. A publicação desse modo depende de avaliar os limites de segurança e ensaiar a recuperação de uma divisão da rede.
