# Segurança e limites

A v0.2 opera sobre objetos Python locais confiáveis e um checkpoint inicial explícito. Cada proposta é uma alternativa independente. Quem chama o núcleo escolhe uma única sucessora. Consolidar em memória não prova consenso e não impede que duas cópias do estado gerem sucessores incompatíveis. Não use fundos reais.

A demonstração descarta as chaves ao terminar, sem garantia de limpeza de memória. A verificação ML-DSA-65 vincula a mensagem à chave. Falta estabelecer a confiança nas chaves dos nós e proteger seu armazenamento. O código ainda precisa de auditoria, limites de recursos, persistência atômica e validação de dados externos.

## Evidências e recuperação futuras

Guardar as duas mensagens originais assinadas e o contexto verificável de chaves, regras e estado. Distinguir opiniões incompatíveis, votos definitivos incompatíveis e autorizações diferentes com mesma origem, rede e nonce. Reassinar a mesma mensagem ou votar diferente da opinião inicial é permitido. Um conflito não prova intenção, execução dupla ou identidade pessoal. Preservar evidências fora do consenso, com deduplicação, limites e proteção dos dados pessoais. Sem punição ou alteração automática dos pesos.

Em caso de parada, mostrar a última consolidação conhecida e avisar que os pagamentos pendentes aguardam confirmação. Preservar históricos, comparar hashes na última altura comum, investigar e documentar efeitos antes da retomada coordenada. Nenhuma chave administrativa especial. O procedimento de decisão humana continua em aberto.

## Limites do diário na v0.3

O teste de reinício reabre o mesmo arquivo SQLite. A proteção contra assinatura dupla depende de uma única cópia atual desse diário por chave. Apagar, clonar ou restaurar uma versão antiga pode permitir votos conflitantes. A demonstração usa bancos SQLite temporários em memória. Não há recuperação completa da rede, guarda de chaves nem armazenamento persistente de mensagens recebidas. A interface de evidências é para dados locais e ainda precisa de limites de tamanho e validação de entrada para uso público.
