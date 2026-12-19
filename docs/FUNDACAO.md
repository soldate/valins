# Fundação do Valins

**Proposta em discussão. A contagem ainda não começou.** O [cadastro experimental](OPERADOR.md#cadastro-de-teste) está aberto. Ainda não há inscrições para a distribuição oficial. Rodar o laboratório hoje não gera saldo, prioridade nem direito a participar. Não é preciso contratar hospedagem agora.

## Calendário proposto

A proposta é contar os dias de operação dos nós de **1º a 28 de fevereiro de 2027** e distribuir os primeiros valins em **1º de março de 2027**, no lançamento. Usaremos o horário de Brasília (`America/Sao_Paulo`). A janela começa à meia-noite de 1º de fevereiro e termina à meia-noite de 1º de março, com até 28 dias por nó.

Antes da abertura precisamos divulgar as regras e testar o cadastro e a medição independente. Durante fevereiro, a proposta é publicar resultados diários para conferência. Se houver contestações pendentes no fechamento ou faltar segurança para iniciar a rede, o lançamento poderá ser adiado. O [manual de instalação](OPERADOR.md) já permite testar a presença pública. Uma assinatura isolada não comprova um dia de participação.

## Uma regra igual para quem começa em datas diferentes

A proposta é reconhecer o tempo em que cada nó ajudou a testar e manter a rede antes do lançamento. Cada dia de operação comprovada conta uma vez. Quem começa cedo tem mais oportunidades de somar dias. O criador do projeto segue a mesma regra, sem reserva de moedas, bônus ou participação nos arredondamentos.

Na gênese, o primeiro registro de saldos da moeda, cada nó elegível recebe o valor correspondente aos seus dias reconhecidos. Até lá, o registro de dias serve para conferência. Não há moedas para vender, gastar ou transferir.

- **Saldo inicial de um nó** = dias reconhecidos × 24 valins.
- **Oferta inicial** = soma dos dias reconhecidos de todos os nós elegíveis × 24 valins.
- **Participação inicial** = dias do nó ÷ total de dias reconhecidos, antes de qualquer transferência.

A rede precisa de dias válidos para começar. A oferta nasce desse cálculo. A proposta anterior de fixar 21 milhões de valins foi substituída.

## 24 valins por dia reconhecido

Um nó com 7 dias reconhecidos recebe 168 valins. Com 14 dias, recebe 336. Com todos os 28 dias de fevereiro de 2027, recebe **672 valins**. A equivalência de 1 valim por hora serve para explicar o valor de um dia completo. A apuração é diária.

| Nós com 28 dias cada | Oferta inicial | Peso de cada nó |
|---:|---:|---:|
| 10 | 6.720 valins | 10% |
| 100 | 67.200 valins | 1% |
| 1.000 | 672.000 valins | 0,1% |

Um operador com vários nós soma os respectivos pesos. O valor diário define a quantidade de unidades. O preço de mercado, a aceitação no comércio e a possibilidade de recuperar os custos de hospedagem continuam incertos.

## Quem pode participar

A mesma pessoa pode operar vários nós. Para cada participação, propomos exigir um domínio registrável independente, IPv4 público exclusivo entre os participantes, HTTPS na porta 443, chave própria e uma versão compatível do programa. O operador deve comprovar o controle do domínio e da chave. Subdomínios e portas diferentes não criam participações adicionais.

A exigência de IPv4 vale para a distribuição inicial em estudo. Domínio e endereço têm custos, mas não comprovam independência. Um operador pode administrar vários endereços na mesma máquina. A [Vultr documenta essa possibilidade](https://docs.vultr.com/products/compute/vx1-cloud-compute/networking/reserved-ips). Se metade ou mais do peso total ficar ausente, a rede perde a maioria necessária para avançar. O relatório de concentração deve mostrar tanto o peso por nó quanto as dependências comuns conhecidas.

## Do anúncio ao lançamento

| Marco | O que publicar |
|---|---|
| Antes da abertura | Versão das regras, valor diário, datas, fuso, condições de elegibilidade, software e procedimento de contestação. |
| Abertura da contagem | Registro de domínio, IPv4, chave pública do nó e destino do saldo autorizado pelo titular. |
| Durante a fundação | Evidências verificáveis por dia, dias reconhecidos e contestados, versão observada, saldo previsto e participação de cada nó. |
| Encerramento | Lista preliminar, exclusões justificadas, concentração e prazo de revisão. |
| Gênese | Lista final, cálculo em centavos, oferta total, arquivo de gênese e hash que cada operador possa recalcular antes de aderir. |
| Operação normal | Encerrar a contagem definitivamente. Novos nós podem entrar sem criar moedas pela instalação. |

Não há bônus por faixa de entrada. A vantagem vem dos dias comprovados. Os testes anteriores à abertura pública não dão crédito retroativo.

## Como comprovar um dia

Proposta para ensaio, ainda sem validade oficial. Em momentos diferentes do dia, pares enviam desafios novos ao nó. O nó responde com uma mensagem assinada que vincula sua identidade ao desafio, à data, à versão e ao estado de teste observado. Os pares registram o resultado e assinam suas observações. Qualquer operador deve conseguir refazer a contagem a partir das evidências aceitas.

Um nó não deve ganhar dois dias ao trocar de endereço ou reinstalar o programa. Uma falha isolada de conexão ou uma atualização não deveria apagar todo um histórico. Há decisões que precisam ser tomadas antes de abrir inscrições.

- Quantas observações independentes bastam para um dia? Como lidar com uma interrupção geral ou uma divisão da rede?
- Como verificar a exclusividade do domínio, do IPv4 e da chave durante migrações? Como tratar expiração, transferência de domínio e substituição de chave?
- É preciso um mínimo de dias ou presença no lançamento? Como tratar dias parciais, desistências e contestações?
- Quem publica e quem valida a lista inicial enquanto ainda não existem saldos para votar? Como impedir que operadores relacionados atestem uns aos outros sem prestar o serviço?
- Que concentração ou falha técnica justificaria adiar o lançamento? Como comunicar a decisão e tratar os dias durante o adiamento?

## Depois da gênese

A manutenção de um nó deixa de gerar unidades. A [política monetária proposta](EMISSAO.md) permite aumentos de até 1% mediante aprovação. Cada conta recebe apenas centavos inteiros. As frações não são criadas. Nenhum participante recebe o que sobrou de outra conta.

Consulte o [guia do operador](OPERADOR.md) para experimentar a instalação hoje e conhecer o plano de atualização automática.
