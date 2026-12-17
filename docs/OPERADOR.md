# Como operar um nó do Valins

**Hoje você pode testar o laboratório em casa.** Ele executa quatro nós fictícios em uma máquina. Ainda não existe instalador de nó público, registro de dias nem atualizador automático. Os passos de contratação abaixo servem para planejamento. Aguarde o anúncio da [fundação](FUNDACAO.md) antes de gastar para participar.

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
4. Restrinja o acesso administrativo à sua origem de confiança. Mantenha o sistema atualizado. No futuro, o serviço público usará HTTPS na porta 443. Só abra portas adicionais quando o método de validação do certificado exigir. Confira também as regras de publicação de portas do Docker.
5. No painel DNS, crie o registro A do domínio apontando para o IPv4 do servidor. Confira com `dig +short A seu-dominio.com.br`. Um endereço reservado pode ter custo próprio. Consulte a [política do provedor](https://docs.vultr.com/products/network/reserved-ips/faq).
6. Quando o instalador público estiver disponível, ele deverá configurar o certificado e sua renovação, criar a identidade do nó uma única vez, persistir o diário de votos e verificar a sincronização. As chaves que autorizam pagamentos ficam com o titular. Não compartilhe senhas, tokens ou chaves privadas no GitHub.

Antes de contar dias, o operador deverá conseguir verificar pelo painel público se o domínio, IPv4, chave e versão foram reconhecidos. A cobrança do provedor pode continuar mesmo que o nó pare. A participação não garante cobertura desses custos.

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
