# Segurança e limites

## Interface local da v0.14.0

O painel opcional publica a porta 8787 em 127.0.0.1. Todos os usuários locais com acesso ao painel podem consultar extratos e gastar os saldos fictícios das quatro contas de demonstração. O serviço monta as chaves dessas contas em leitura e envia pedidos assinados por HTTP interno. Não monte `vault` nesse serviço nem o exponha por proxy ou túnel. A verificação de origem e o token de sessão não autenticam usuários locais.

A carteira do navegador usa ML-DSA-65 de `@noble/post-quantum` empacotado localmente. O backup guarda a semente aleatória de 32 bytes com AES-GCM, IV de 12 bytes e uma chave de 256 bits derivada da senha por PBKDF2-SHA256 com 600 mil iterações e salt aleatório de 16 bytes. O arquivo é próprio do navegador. O painel abre e assina na memória da página. Bloqueie a carteira antes de sair. O navegador pode reter dados na memória. O alerta de troca de titular usa o último endereço associado a cada nome após envio pelo navegador, guardado no armazenamento local quando disponível.

Quem controla o JavaScript servido ao usuário pode comprometer a carteira. Mantenha o laboratório local e use apenas chaves de teste. Para executar a verificação opcional em um ambiente com Playwright e Chromium, use `python browser/check.py` na raiz. Para reconstruir o arquivo distribuído com o projeto, entre na pasta `browser`, execute `npm ci` e depois `npm run build`. O Docker usa a cópia empacotada em `src/valins/ui/personal.js`.

Para contas individuais do terminal, o navegador exibe um comando para o cliente de terminal. O pedido inclui a referência do estado consolidado e é recusado se os dados mudarem. Confira no terminal o valor, o nome e o identificador antes de assinar. O texto codificado no comando não é uma assinatura. O QR Code é público e serve para identificar o destino.

## Carteiras individuais da v0.11

A carteira gera um par ML-DSA-65 no cliente local. Para proteger a chave privada em disco, usa [Argon2id](https://pynacl.readthedocs.io/en/latest/password_hashing/) com salt aleatório e parâmetros moderados do PyNaCl 1.6.2, seguido de [SecretBox](https://pynacl.readthedocs.io/en/latest/secret/) com nonce aleatório. A carteira assina o formato, a chave pública, o salt e o conteúdo criptografado. O arquivo de backup é uma cópia desse registro. Confirme a identidade da carteira por um canal confiável. A assinatura do arquivo sozinha não identifica uma pessoa.

A restauração valida o arquivo antes de importá-lo. Use `./lab conferir ID` para testar a senha e a correspondência da chave privada com a pública. Quem conseguir o arquivo pode tentar descobrir a senha fora do laboratório. Use uma senha forte e exclusiva. O cliente não garante limpeza da memória. O volume de carteiras e o host Docker precisam ser confiáveis.

O serviço dos nós vê dados públicos e pedidos assinados. No laboratório, o representante valida a assinatura de quem financia a abertura e dá seu aceite por HTTP na rede interna. Os nós usam TLS 1.3 com certificados locais de ambos os lados para [HTTPS e WSS](PEERS.md). A inicialização centralizada dos certificados, o HTTP interno da carteira, as quatro contas iniciais sem senha e a confiança na instalação local limitam o teste. Nome, saldo e extrato são públicos. A carteira verifica o estado do laboratório padrão contra o hash informado pelo nó, sem verificar por conta própria todo o consenso. Não use fundos reais.

## Núcleo inicial

A v0.2 opera sobre objetos Python locais confiáveis e um checkpoint inicial explícito. Cada proposta é uma alternativa independente. Quem chama o núcleo escolhe uma única sucessora. Consolidar em memória não prova consenso e não impede que duas cópias do estado gerem sucessores incompatíveis. Não use fundos reais.

A demonstração descarta as chaves ao terminar, sem garantia de limpeza de memória. A verificação ML-DSA-65 vincula a mensagem à chave. Falta estabelecer a confiança nas chaves dos nós e proteger seu armazenamento. O código ainda precisa de auditoria, limites de recursos, persistência atômica e validação de dados externos.

## Evidências e recuperação futuras

Guardar as duas mensagens originais assinadas e o contexto verificável de chaves, regras e estado. Distinguir opiniões incompatíveis, votos definitivos incompatíveis e autorizações diferentes com mesma origem, rede e nonce. Reassinar a mesma mensagem ou votar diferente da opinião inicial é permitido. Um conflito não prova intenção, execução dupla ou identidade pessoal. Preservar evidências fora do consenso, com deduplicação, limites e proteção dos dados pessoais. Sem punição ou alteração automática dos pesos.

Em caso de parada, mostrar a última consolidação conhecida e avisar que os pagamentos pendentes aguardam confirmação. Preservar históricos, comparar hashes na última altura comum, investigar e documentar efeitos antes da retomada coordenada. Nenhuma chave administrativa especial. O procedimento de decisão humana continua em aberto.

## Limites do diário na v0.3

O teste de reinício reabre o mesmo arquivo SQLite. A proteção contra assinatura dupla depende de uma única cópia atual desse diário por chave. Apagar, clonar ou restaurar uma versão antiga pode permitir votos conflitantes. A demonstração usa bancos SQLite temporários em memória. Não há recuperação completa da rede, guarda de chaves nem armazenamento persistente de mensagens recebidas. A interface de evidências é para dados locais e ainda precisa de limites de tamanho e validação de entrada para uso público.
