# Decisões em aberto

- [Fundação](FUNDACAO.md) — escolher 10, 100 ou outro valor diário, calendário, provas de operação, condições de lançamento e processo de conferência da gênese.
- [Operação](OPERADOR.md) — definir assinatura de versões, atualização diária escalonada, alertas e recuperação sem reutilizar o diário de votos antigo.
- [Emissão](EMISSAO.md) — substituir a regra de resíduos da v0.7 pela soma dos créditos truncados e retirar a conta privilegiada do estado.
- Definir vínculo entre domínio e chave do node, recuperação após expiração de domínio, normalização de nomes e criação simultânea do mesmo nome.
- Fixar fronteiras temporais, tolerância de relógio, seleção de nonces conflitantes, capacidade de bloco e prova compartilhada de omissão. A limpeza automática deve produzir o mesmo estado mesmo com filas locais diferentes.
- Definir qual checkpoint fixa os pesos por altura, o desempate do líder, o tratamento de votos tardios e a reconstrução dos descendentes após troca de caminho.
- Resolver checkpoints incompatíveis, critérios de suspensão e retomada, retenção de evidências e recuperação sem árbitro. Registrar explicitamente qualquer garantia que o modelo não consiga oferecer.


- Escolher a condição para votar após a conversa, o intervalo aleatório e o tratamento da falta de quórum. Votos definitivos incompatíveis não podem ser usados para autocorreção.
- Decidir como reagir ao desaparecimento de um representante sem remover peso unilateralmente. Avaliar concentração por operador.
- Definir retenção, privacidade e distribuição das evidências e o procedimento humano de recuperação.
- Revisar o formato local de nomes e instâncias, a fila de reservas entre blocos e a política de nonces. Escolher licença antes da publicação.
