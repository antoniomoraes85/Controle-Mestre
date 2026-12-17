# Implantação online privada — CONTROLE MESTRE

## Objetivo e arquitetura

Esta configuração publica uma instância pessoal do CONTROLE MESTRE para acesso por celular e computador, com:

- HTTPS automático fornecido pelo Render.
- Login privado por usuário e senha definidos como segredos no painel Render.
- Cookie de sessão HttpOnly, SameSite=Strict, Secure em produção e expiração de 7 dias.
- Proteção CSRF nas operações de escrita.
- Limite de tentativas de login.
- SQLite em disco persistente montado em /var/data.
- Backup SQLite diário na inicialização do serviço e backup anterior obrigatório antes de restaurar.
- Exportação e migração autenticada do banco pela página /migration.

A aplicação continua monousuário e usa uma única instância. Não escale horizontalmente nem anexe o mesmo SQLite a múltiplas instâncias.

## Recursos que funcionarão online

Dashboard, metas, cronômetro, planejamento semanal, ciclos, matérias, questões, caderno de erros, revisões, simulados, análise de desempenho, importação Excel e migração do banco.

## Limitações que continuam locais

- **AnkiConnect:** o serviço hospedado não consegue acessar o AnkiConnect que roda no computador do usuário. A sincronização direta precisa de uma integração própria.
- **Pastas locais de PDFs:** o servidor na nuvem não enxerga MATERIAL TEÓRICO ou outras pastas do Windows. O catálogo e os metadados podem ser migrados no SQLite, mas os PDFs não são enviados junto no backup. Para abrir PDFs na nuvem, será necessário implementar upload de arquivos para o disco persistente.
- **Abrir PDF no leitor do Windows:** os.startfile só funciona na instalação Windows local, não no servidor Linux.
- **CSV do TEC/QConcursos:** arquivos CSV precisam ser carregados no ambiente online; caminhos locais do computador não existem no servidor.

## Requisitos e custo estimado

O Blueprint usa Render Web Service no plano 0.5c-512mb e um disco persistente de 1 GB. Pela tabela pública consultada em 17/12/2026:

- Web Service 0.5c-512mb: US$ 7/mês.
- Disco persistente: US$ 0,25 por GB/mês.
- Base estimada: **US$ 7,25/mês**, sem incluir eventual excedente de tráfego, impostos ou variação cambial.

O plano gratuito não serve para este caso: o sistema grava um banco SQLite e os serviços web gratuitos têm sistema de arquivos efêmero e não aceitam disco persistente. Não criar o serviço gratuito para uso real.

Fontes oficiais:
- https://render.com/pricing
- https://render.com/docs/free
- https://render.com/docs/disks
- https://render.com/docs/web-services
- https://render.com/docs/environment-variables
- https://render.com/docs/blueprint-spec
- https://render.com/docs/compute-plans

## Preparação no Render

1. A branch de implantação consolidada é `fix/desktop-sefaz-v0810`; o arquivo `render.yaml` já aponta para ela.
2. Abrir o Render Dashboard e escolher **New → Blueprint**.
3. Conectar o repositório `antoniomoraes85/Controle-Mestre`.
4. Selecionar a branch `fix/desktop-sefaz-v0810`.
5. Revisar o serviço `controle-mestre-pessoal`. O plano Starter e o disco de 1 GB são pagos.
6. Preencher os segredos solicitados:
   - `CM_AUTH_USERNAME`: usuário com pelo menos 3 caracteres.
   - `CM_AUTH_PASSWORD`: senha forte com pelo menos 16 caracteres. Não reutilizar senha de e-mail, banco ou outros serviços.
7. Conferir o valor e autorizar a criação do serviço. O Render fornecerá um endereço `https://...onrender.com` e TLS automático.
8. O servidor valida o host por meio de `RENDER_EXTERNAL_HOSTNAME`; não é necessário inserir o domínio manualmente.

Nunca colocar usuário ou senha no Git, no `render.yaml`, em arquivo de configuração versionado ou em mensagens.

## Migrar os dados do computador para a nuvem

A migração do banco é separada do deploy:

1. No computador antigo, iniciar a versão local e abrir `http://127.0.0.1:PORTA/migration`. Usar a porta que o inicializador mostrar no terminal (normalmente 8771).
2. Clicar em **Baixar backup do banco atual**. O servidor cria um backup consistente via SQLite Backup API; não copiar manualmente o arquivo .db enquanto o programa está em execução.
3. Guardar o arquivo `.sqlite3` em local privado. Se for necessário transferi-lo do computador para o celular, usar cabo USB ou nuvem privada com autenticação.
4. No endereço HTTPS do Render, entrar com a conta e abrir `/migration`.
5. Selecionar o arquivo, clicar em **Validar e mostrar prévia** e conferir os totais.
6. Só depois de conferir, clicar em **Restaurar banco** e confirmar. O serviço salva um backup do banco online antes de substituir os dados.
7. O painel recarrega com o histórico migrado.

A restauração substitui o banco do destino pelo backup de origem. Não executá-la sobre uma instância que já tenha novos registros importantes sem exportar esses registros primeiro.

## Pós-implantação

- Testar login, logout, dashboard, cronômetro, questões, revisões, ciclos e importação Excel no celular.
- Confirmar que o banco persiste após reinício/redeploy.
- Baixar um backup de segurança em `/api/admin/database/export` e guardá-lo fora do serviço.
- Fazer backup externo periódico. O backup de inicialização no mesmo disco não substitui uma cópia fora do Render.
- Manter `autoDeploy: false` até a primeira homologação. Implantar novas versões manualmente após revisar o PR.

## Segurança e limites

- O login é individual e o servidor mantém sessões em memória; reiniciar o processo encerra sessões ativas.
- A senha fica somente nas variáveis secretas do Render.
- O disco persistente é acessível a uma única instância. Isso é adequado para este sistema pessoal SQLite, mas não é arquitetura multiusuário.
- Não publicar servidor local sem autenticação.
- Não incluir banco de dados, backups, PDFs ou planilhas pessoais no repositório GitHub.
