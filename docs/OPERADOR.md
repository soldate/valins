# Como operar um nó do Valins

**Pré-lançamento.** Escolha o [laboratório local](#teste-local-disponível-hoje), a [presença pública](#publicar-a-presença-do-nó) ou o [piloto privado](#piloto-de-votação-em-quatro-servidores). A presença pública demonstra atividade da chave. Ela não vota, registra dias ou gera saldo. Aguarde as regras da [fundação](FUNDACAO.md) antes de contratar hospedagem para participar.

## Teste local disponível hoje

Use um terminal Linux com Git, Docker Engine e o plugin Docker Compose. Para Ubuntu, siga a [instalação oficial do Docker](https://docs.docker.com/engine/install/ubuntu/). Verifique se sua conta tem permissão para executar o Docker.

```sh
git --version
docker version
docker compose version
git clone https://github.com/soldate/valins.git
cd valins
./lab up
./lab status
```

Aguarde duas rodadas e execute `./lab status` novamente. Os quatro nós devem avançar e apresentar o mesmo hash quando estiverem na mesma altura. Para observar a atividade, use `./lab logs`. Ctrl+C encerra a visualização. Encerre o laboratório com `./lab down`. Os volumes permanecem disponíveis.

Para atualizar **manualmente o laboratório** a partir de uma cópia limpa, revise as alterações e, dentro da pasta valins, execute:

```sh
git pull --ff-only
./lab up
./lab status
```

O comando `./lab up` já constrói a imagem, recria os serviços necessários e aguarda a verificação de saúde. Não publique a porta HTTP interna dos containers. Consulte o [roteiro de falha e recuperação](LAB.md).

## Como planejar a contratação

O exemplo usa a Vultr. Qualquer provedor que satisfaça os mesmos requisitos poderá ser usado. Compare o custo do período inteiro, incluindo domínio, renovação, máquina, IPv4, tráfego, armazenamento e backups. O plano mais barato pode não incluir IPv4. Ainda estamos medindo os requisitos de CPU, memória, disco e rede para um nó público.

1. Registre um domínio que você possa renovar e administrar. Proteja o acesso ao registrador e ao provedor com autenticação em dois fatores.
2. No painel da Vultr, escolha a criação de uma instância Cloud Compute. Selecione a região e uma imagem Ubuntu LTS compatível com a versão de Docker indicada. Confira o preço total e a presença de um IPv4 público estável antes de confirmar.
3. Cadastre apenas a parte pública da sua chave SSH na instância. Guarde a chave privada na sua máquina. A [documentação de acesso SSH da Vultr](https://docs.vultr.com/products/compute/instances/cloud-compute/connection/openssh) explica como conectar. Confira a identidade do servidor pelo console do provedor na primeira conexão.
4. Restrinja o acesso administrativo à sua origem de confiança. Mantenha o sistema atualizado. O serviço público usa HTTPS na porta 443. Só abra portas adicionais quando o método de validação do certificado exigir. Confira também as regras de publicação de portas do Docker.
5. No painel DNS, crie o registro A do domínio apontando para o IPv4 do servidor. Confira com `dig +short A seu-dominio.com.br`. Um endereço reservado pode ter custo próprio. Consulte a [política do provedor](https://docs.vultr.com/products/network/reserved-ips/faq).
6. Para testar a presença, siga o roteiro abaixo. A participação na fundação ainda dependerá de cadastro e comprovação de atividade.

Antes de contar dias, o operador deverá conseguir verificar pelo painel público se o domínio, IPv4, chave e versão foram reconhecidos. A cobrança do provedor pode continuar mesmo que o nó pare. A participação não garante cobertura desses custos.

## Publicar a presença do nó

Este roteiro usa um servidor novo com Ubuntu 22.04 LTS x86-64, systemd e Apache. Para testar sem contratar servidor, use o laboratório acima. Se já tem um site, confirme o diretório público do domínio e a configuração HTTPS com o administrador antes de instalar. A porta 443 pode estar ocupada por outro serviço.

### 1. Preparar o servidor

Conecte-se por SSH. Libere TCP 80 e 443 para o Apache no firewall do provedor e da máquina, mantendo o acesso SSH restrito. Substitua o domínio do exemplo pelo seu. Confira se o registro A já aponta para o servidor e se qualquer registro AAAA existente também chega ao mesmo site.

```sh
sudo apt update
sudo apt install -y git python3-pip apache2 certbot python3-certbot-apache
timedatectl status
sudo certbot --apache -d seu-dominio.com.br
sudo certbot renew --dry-run
```

Confira a sincronização do relógio e abra o domínio por HTTPS no navegador. Resolva erros de DNS ou certificado antes de continuar.

### 2. Criar a identidade

No servidor novo, o site padrão usa `/var/www/html`. Se o seu domínio usa outro diretório em `/var/www/`, ajuste o último argumento. Se já clonou o projeto, entre na pasta existente.

```sh
git clone https://github.com/soldate/valins.git
cd valins
sudo ./node instalar seu-dominio.com.br /var/www/html
./node status
./node verificar
```

Guarde o identificador público mostrado pelo instalador. O serviço assina uma mensagem a cada minuto. De outra rede, abra `https://seu-dominio.com.br/valins-node/status.json` e recarregue após dois minutos. O horário deve mudar. Veja o [exemplo do Valins](https://valins.com.br/valins-node/status.json). O comando de verificação confere domínio, assinatura, identidade e horário. Ele aceita até dez minutos de atraso e um minuto de adiantamento. Esses limites servem ao diagnóstico.

A chave privada fica em `/var/lib/valins-presence/identity.json`. Mantenha uma cópia de segurança criptografada e proteja a configuração em `/etc/valins-presence.conf`. Nunca envie a chave ao GitHub ou a outro operador. Se perder a identidade, pare o serviço e recupere a cópia original antes de reinstalar. Não rode duas instâncias com a mesma chave.

## Cadastro de teste

1. Execute `./node verificar`. Confirme que o domínio tem um único IPv4 público e que o arquivo assinado está acessível sem redirecionamento. Use um domínio e uma chave por nó.
2. [Abra uma solicitação de cadastro no GitHub](https://github.com/soldate/valins/issues/new?title=Cadastro%20de%20teste%20de%20n%C3%B3). Informe apenas o domínio e o identificador público de 96 caracteres exibido na instalação. Para recuperar esse identificador, use `grep '^PIN=' /etc/valins-presence.conf`. Nunca anexe o arquivo de identidade. Os dados da solicitação serão públicos.
3. Após revisão do sinal assinado e da exclusividade do domínio e IPv4, o mantenedor inclui a linha `domínio identificador` em [nodes.txt](../deploy/nodes.txt) e atualiza a lista do observador. Confira seu domínio no [painel](https://valins.com.br/nos/). Para sair ou trocar uma chave, peça nova revisão pelo mesmo canal.

O observador consulta os servidores a cada cinco minutos. Assinaturas válidas na mesma hora de Brasília contam uma única vez. Se dois servidores verificados compartilharem o mesmo IPv4 na consulta, nenhum deles recebe a marca dessa consulta. O painel soma dias encerrados com sinais em pelo menos 20 horas distintas, por domínio e identidade. Uma chave nova começa sem histórico. A simulação usa 24 valins por dia reconhecido e não gera crédito. Falhas do observador também podem deixar lacunas.

## Manter e conferir

O temporizador volta após reinicialização. Para investigar falhas, use `sudo journalctl -u valins-presence.service -n 30 --no-pager`. Confira relógio, DNS, certificado, caminho público e cache do site. Desative o cache de status.json no proxy, se houver. Para suspender a publicação, use `sudo systemctl disable --now valins-presence.timer`. O arquivo anterior ficará visível até remoção e perderá a validade.

Para atualizar, revise as mudanças e repita a instalação com os mesmos parâmetros. Compare o identificador com o original.

```sh
git pull --ff-only
sudo ./node instalar seu-dominio.com.br /var/www/html
./node verificar
```

## Piloto de votação em quatro servidores

Teste opcional com saldos fictícios e identidades separadas da presença pública. Use quatro máquinas Linux com Docker Engine, Git e Python 3, na mesma rede privada ou VPN já configurada. Cada uma precisa de IPv4 privado próprio e porta TCP 443 livre nesse endereço. Restrinja o tráfego aos quatro participantes. O Apache pode ocupar a porta em todos os endereços. Prefira máquinas separadas para o piloto. Não publique a porta 8080 nem conecte contêineres de terceiros à rede de teste.

1. Combinem os nomes n1 a n4. Todos devem clonar o repositório e conferir a mesma revisão com `git rev-parse HEAD`.
2. Na raiz do projeto, cada operador executa `./piloto identidade n1`, usando seu próprio nome. Compartilhem somente os cartões públicos gerados. Cada máquina deve ter `cartoes/n1.json` até `cartoes/n4.json`. Mantenham a pasta legível pelo contêiner.
3. Executem `./piloto grupo` e comparem o resultado completo por um canal independente. Se houver divergência, parem e confiram os cartões.
4. Em cada máquina substituam HASH pelo resultado conferido, n1 pelo nome local e os quatro endereços pelos IPs privados na ordem n1 a n4.

```sh
./piloto iniciar n1 HASH 10.8.0.1 10.8.0.2 10.8.0.3 10.8.0.4
./piloto status n1
```

Após alguns minutos, confiram os três vizinhos em `peers`, o avanço de `height` e o mesmo `hash` para uma mesma altura. Em caso de falha, consultem `docker logs valins-piloto-n1`. Para parar, usem `./piloto parar n1`. O volume Docker local guarda a chave e o histórico. Para retomar, repitam o comando de início com o mesmo grupo. Não apaguem nem compartilhem o volume.


## Atualização diária planejada

A meta é que o operador faça a configuração uma vez. Em condições normais o nó deve verificar, instalar e confirmar atualizações sozinho. O operador continua responsável por manter a hospedagem e o domínio ativos e atender alertas excepcionais.

| Fase | Comportamento previsto |
|---|---|
| Agendar | Verificar uma vez ao dia por um [timer do systemd](https://www.freedesktop.org/software/systemd/man/256/systemd.timer.html), com atraso aleatório, recuperação de uma execução perdida e bloqueio contra duas execuções simultâneas. |
| Buscar | Consultar o GitHub com `git fetch --tags` e comparar a versão estável compatível com a instalada. Sem novidade, registrar a verificação e manter o processo rodando. |
| Verificar | Conferir a assinatura da versão com [git verify-tag](https://git-scm.com/docs/git-verify-tag) e a identidade autorizada pelo operador. Recusar versões anteriores, assinaturas desconhecidas e mudanças incompatíveis. A chave de confiança deve ser verificada fora do código que está sendo baixado. |
| Construir | Preparar o commit verificado em uma pasta separada, construir a imagem e executar testes sem acesso aos segredos de produção. Preservar a versão anterior enquanto isso. |
| Implantar | Atualizar em lotes escalonados. Verificar a disponibilidade do quórum e a compatibilidade dos dados antes de parar a versão anterior. Nunca manter dois assinantes ativos com a mesma chave. |
| Confirmar | Comparar a versão em execução com a esperada, conferir identidade, acesso aos pares, avanço da altura e hash em altura comum. Mostrar última tentativa, último sucesso e eventual atraso. |
| Recuperar | Se o build falhar, manter a versão atual. Se a nova versão falhar, voltar ao binário anterior somente se os dados permanecerem compatíveis. Nunca restaurar automaticamente um diário de votos antigo. Se houver dúvida sobre a integridade, suspender a assinatura e alertar o operador. |

Uma alteração na branch principal não deve instalar automaticamente código experimental em toda a rede. Antes de habilitar o atualizador, o projeto precisa definir quem assina versões, como trocar ou revogar essas chaves e como tratar versões que alteram as regras do consenso. O operador deve poder escolher o canal e pausar a automação.

## Como saber se está pronto

O ensaio de aceitação precisa cobrir um dia sem atualização, uma versão válida, assinatura inválida, GitHub indisponível, disco cheio, queda de energia, falha de inicialização e uma migração incompatível. Repetir com vários nós. Conferir que o quórum foi preservado, que nenhum voto foi assinado duas vezes e que uma manutenção planejada não prejudicou indevidamente a contagem de dias.
