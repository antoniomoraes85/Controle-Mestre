# Controle-Mestre 0.8.11 · SEFAZ-RS

## Computador

Abra **ABRIR_CONTROLE_MESTRE.bat** na pasta CONTROLE MESTRE da Área de Trabalho. Mantenha a janela aberta. O navegador usa http://127.0.0.1:8771 ou a porta alternativa indicada no terminal. A instalação configurada já contém o catálogo. Não reimporte a planilha para iniciar uma sessão.

1. Em **Estudar hoje**, confira a data e as duas sugestões. Para consultar outro dia, use Planejamento. A seleção de data serve para prévia. A execução usa a data real. Os domingos ficam livres. O quarto ciclo inclui o último dia de fechamento.
2. Escolha a modalidade e clique em **Estudar** na aula. Pause e retome na barra superior. Use ✓ para salvar a partir de um minuto completo. O banco registra minutos inteiros. ↺ descarta o rascunho após confirmação. O rascunho pertence ao navegador. Salve antes de trocar de aparelho ou encerrar.
3. **Concluir aula** marca o conteúdo e gera três revisões em D+1, D+7 e D+28. A ação não soma tempo. Não agende também pela sessão manual para a mesma aula. As conclusões antigas sem data ficam sem revisão automática. Confira a fila em **Revisões e Anki** e marque ✓ após revisar.
4. Em **Edital e metas**, pesquise a aula ou abra a disciplina para ver as prioridades. O edital é o catálogo pré-edital importado. Não representa conteúdo oficial de um edital futuro. A seção **Disciplinas** mantém o catálogo auxiliar de materiais e PDFs.
5. Use **Questões** na aula para preencher disciplina e assunto. Mantenha o identificador do assunto para vincular o resultado. Escolha bateria para totais ou registro individual para guardar cada erro e sua causa. Finalize a bateria para contabilizar. Atualize a correção no caderno. Registre provas em **Simulados e redações**. Elas têm indicadores próprios.
6. **Inteligência de estudos** prioriza a carga restante, o nível inicial, prioridades importadas, revisões, tempo sem estudar e desempenho recente. Abaixo de 30 questões, a taxa não altera a prioridade por desempenho. As sugestões mudam com o progresso. O plano diário é uma previsão recalculada, não um histórico do que foi sugerido. O histórico de execução fica em **Arquivo** e **Desempenho**. Os ciclos manuais de 30 minutos permanecem separados do calendário de 30 dias.

## Celular e banco compartilhado

1. Instale o [Tailscale](https://tailscale.com/download) no computador e no celular. Entre na mesma rede privada pessoal. Mantenha o PC ligado, conectado e sem suspensão.
2. Execute **ACESSO_CELULAR.bat** na pasta CONTROLE MESTRE. Se o Tailscale pedir que habilite [Serve](https://tailscale.com/docs/reference/tailscale-cli/serve) para a rede, siga o link oficial mostrado pelo programa. Não habilite Funnel nem abra portas no roteador.
3. Aguarde a confirmação do Tailscale. Abra no celular a URL HTTPS exibida, com a porta 8443. Entre com o usuário **estudo** e a senha temporária mostrada no computador. A senha muda em cada abertura. Não compartilhe a janela, a senha ou a URL.
4. Use **Atualizar** para reler os registros salvos no outro aparelho. Não rode o cronômetro ao mesmo tempo nos dois navegadores. O acesso usa um único banco no PC. Não há cópias offline nem envio do SQLite para o GitHub. Encerre a janela de acesso móvel com Ctrl+C.

## Backup e recuperação

Em **Configurações → Backup e restauração**, baixe o SQLite e guarde-o em local privado. Para restaurar, salve as sessões, encerre o acesso móvel, feche outras abas, selecione o arquivo no computador, valide a prévia e confira os totais antes de confirmar. O sistema cria uma cópia anterior. A restauração substitui a base inteira, incluindo o perfil. Os PDFs e arquivos de materiais precisam de cópia separada.

O banco fica em `%LOCALAPPDATA%\ControleMestre\dados\controle_mestre.db`. Os backups de inicialização ficam em `dados\backups`. Para uma instalação nova, restaure um backup do perfil configurado. O código público não inclui a preparação individual.

## Verificação

- Testes em banco isolado cobrem agenda, metas, recomendação por desempenho, revisão sem duplicidade e compartilhamento com login e proteção contra gravações sem token.
- No navegador foram verificados o carregamento das seções, a gravação de sessões, a conclusão de conteúdo, as questões, o caderno, o simulado e a restauração de uma cópia descartável.
- O acesso físico pelo telefone depende da conexão privada dos dois dispositivos. O modo móvel não substitui a instalação local. Não há serviço de nuvem contratado.
