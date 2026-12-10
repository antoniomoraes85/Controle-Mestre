# Metas diárias por aula — candidata (09/12/2026)

Base: branch de estabilização de uso diário RS + SC/TI, SHA 2fade28cc9b1fba8ba747cd27136cbe0cdab5e3c. Não altera a versão oficial nem o instalador.

## Uso

- **Disciplinas:** novo controle por aula com confirmação da teoria, contagem de questões e acertos, tempo efetivo vinculado e revisões.
- **Estudar hoje:** sugestões diárias recalculadas ao abrir a tela e após registros. Primeiramente revisões devidas; depois fixação/reforço; então próximas aulas não confirmadas (uma por disciplina). Os pesos já cadastrados são heurísticos, não incidência de banca.
- Confirmação explícita da teoria gera revisões D+1, D+7, D+15 e D+30 a partir da data real. Não atribui horas nem domínio. Repetição da confirmação não duplica.
- Questões são registradas pelo endpoint de baterias existente; seus resultados entram no histórico habitual. Tempo real deve ser registrado separadamente, com o assunto completo exibido na tabela. Não lançar a mesma bateria duas vezes.
- Orçamento conservador: capacidade do dia e meta semanal menos sessões efetivas e planos pendentes já reservados. Se o planejamento anterior consumir a disponibilidade, não se cria uma segunda carga.
- Tempos de referência: teoria 50 min, questões 30 min/15 questões, revisão 20 min. Reforço sugerido abaixo de 70% ou com menos de 15 questões; esses limites são parâmetros iniciais, não resultados científicos validados.
- O plano é uma fila de sugestões, não um novo cronograma semanal persistido. Atrasos de revisão ficam na fila. Aulas antigas não são automaticamente consideradas vistas; confirme a data real. Não há undo automático nem sincronização TEC/Anki.

## Catálogo privado

Preservar o arquivo persistente `catalogo/aulas_primeiro_ciclo.csv`. A extensão opcional `catalogo/aulas_sefaz_rs.csv` aceita todos os nomes canônicos de disciplina do sistema, com colunas `disciplina;aula;assunto`, UTF-8, separador ponto e vírgula. O primeiro catálogo tem precedência para códigos iguais; não renumere aulas existentes. Não publicar arquivos pessoais, banco ou PDFs.

Referência pública consultada: https://concursos.estrategia.com/curso/pacote-para-sefaz-rs-auditor-fiscal-da-receita-estadual/ — contém títulos não numerados, versões alternativas e conteúdo paginado. Conferir com a área do aluno antes de associar números de aula ou PDFs; não deduzir o número pela ordem da página pública.

Referência funcional (não reprodução de sistema proprietário): https://guruja.com.br/plataforma-guruja/ e https://guruja.com.br/como-a-guruja-ajuda-na-revisao-para-concursos/.

## Homologação

Rodar a suíte inteira Python e sintaxe JS. Em Windows, com backup, conferir o banco ativo e catálogo real, confirmar uma aula e verificar as quatro revisões, registrar uma bateria e reiniciar, testar dia de plantão e dia sem disponibilidade. Não promover a versão antes de homologar. O catálogo integral da área privada não está disponível no GitHub, e não foi importado automaticamente.
