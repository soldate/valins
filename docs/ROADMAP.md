# Roteiro do Valim

## Onde paramos

A v0.10 permite pagamentos e troca de representante pelo terminal. O [laboratório](LAB.md) tem quatro nós locais e uma carteira de teste que reúne as chaves dos quatro titulares. Os saldos são fictícios.

## Próxima sessão — v0.11

Começar pela criação de contas e carteiras individuais no terminal. A experiência deve ser simples como a do Pix. O banco representante não deve ter acesso à chave privada do titular.

1. Criar uma carteira e gerar as chaves no dispositivo do usuário.
2. Escolher um nome global como `@joao` e um representante. Definir como solicitar e receber o primeiro depósito, já que a [regra de criação](SPECIFICATION.md) exige uma transferência positiva e o aceite do nó.
3. Fazer backup e testar a recuperação em outro dispositivo.
4. Consultar saldo e histórico, enviar e receber pagamentos e trocar de representante.
5. Explicar antes do envio que gastar todo o saldo encerra a conta. Testar a reutilização do nome sem dar acesso à nova conta com a chave antiga.

**Decisão pendente para a retomada** — Como o usuário acessa e recupera a carteira? A proposta é usar uma senha para proteger a chave privada local e uma chave de recuperação para restaurar a carteira em outro aparelho. Ainda precisamos decidir o formato do backup e o que acontece se o usuário perder a senha ou a chave de recuperação.

Na interface web, o fluxo proposto é acessar valins.com.br, escolher o nome, criar uma senha, salvar a chave de recuperação e começar a usar a carteira. Definir como proteger as chaves caso o site do representante seja comprometido.

## Etapas propostas

| Versão | Objetivo |
|---|---|
| 0.11 | Contas e carteiras individuais pelo terminal. |
| 0.12 | Interface web para consultar saldo, pagar e receber. |
| 0.13 | Comunicação entre nós independentes pela internet. |
| 0.14 | Emissão proporcional com arredondamento para baixo, sem criar resíduos. |
| 0.15 | Testes de ataques, divergências e recuperação da rede. |
| 0.16 | Instalação simplificada e atualização automática dos nós. |
| 0.17 | Rede pública experimental com valins fictícios. |
| 1.0 | Lançamento oficial condicionado aos resultados dos testes. |

Estas etapas são propostas, sem datas de lançamento. Consulte também as [questões em aberto](OPEN_QUESTIONS.md).
