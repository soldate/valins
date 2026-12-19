# Roteiro do Valins

## Onde paramos

A v0.11.1 exige maioria absoluta da oferta consolidada para blocos e emissões. Sem quórum, o laboratório suspende confirmações e continua coletando votos. A v0.11 permite [criar e restaurar carteiras individuais](LAB.md#carteira-individual), abrir contas com o primeiro depósito, consultar o extrato, pagar e trocar de representante no terminal. Os quatro nós continuam locais. Os saldos são fictícios.

A recuperação exige um arquivo criptografado e a senha original. Uma chave de recuperação independente continua em discussão. O encerramento libera o nome, e a nova instância tem histórico próprio. Para assumir o nome com outro titular, use a chave da nova carteira.

A [v0.12](LAB.md#carteira-no-navegador) acrescenta consulta de saldo e extrato, pagamento e recebimento por QR Code no navegador local. A interface confere o destinatário e distingue pedidos pendentes de transferências confirmadas. Carteiras individuais assinam no terminal.

## Experimento de consenso

Adotamos no laboratório padrão e no simulador [quatro turnos de quinze segundos](SIMULATION.md). O simulador separado abre uma altura por turno. O simulador já compara repasse, recuperação de votos atrasados e [turnos fixos de 10 e 15 segundos](SIMULATION.md#comparação-com-turnos-fixos-de-10-e-15-segundos). A preferência é escolher a duração e o número de turnos antes de iniciar a votação, sem prorrogar eleições disputadas. A [divisão 50/50](SIMULATION.md#o-que-a-reconexão-resolve) pode travar o consenso mesmo após a reconexão. Antes da implantação pública, avaliar a disputa entre propostas com transações omitidas, o comportamento de representantes desonestos e o custo do repasse com mais nós.

## Próxima etapa

Testar a comunicação entre nós em servidores independentes. A v0.13.2 já troca pedidos e pontas assinadas em rede Docker, com filas SQLite independentes e múltiplas operações por bloco. A v0.13.3 acrescenta [WSS e HTTPS com certificados locais](PEERS.md) e transporte binário. Antes da abertura pública, testar múltiplas fontes de descoberta, renovação de vizinhos e propagação de blocos cheios em redes distintas. Medir atrasos, perda de conexão e recuperação de um nó sem expor a interface de testes nem as chaves dos usuários.

## Etapas propostas

| Versão | Objetivo |
|---|---|
| 0.11 | Contas e carteiras individuais pelo terminal. |
| 0.12 | Interface web para consultar saldo, pagar e receber. |
| 0.13 | Quatro turnos sobrepostos com assinaturas locais e checkpoint a cada 15 segundos após o aquecimento. |
| 0.14 | Emissão proporcional com arredondamento para baixo, sem criar resíduos. |
| 0.15 | Testes de ataques, divergências e recuperação da rede. |
| 0.16 | Instalação simplificada e atualização automática dos nós. |
| 0.17 | Rede pública experimental com valins fictícios. |
| 1.0 | Lançamento oficial condicionado aos resultados dos testes. |

Estas etapas são propostas, sem datas de lançamento. Consulte também as [questões em aberto](OPEN_QUESTIONS.md).
