# Integração do Passo Estratégico de Direito Tributário ao controle Excel

## Escopo

A integração foi aplicada ao arquivo XLSM privado do usuário, não ao banco público do repositório. O arquivo de controle, o histórico individual e os PDFs licenciados do curso **não são publicados neste repositório**.

## Estrutura adicionada ao XLSM

- **PE DT - Painel:** indicadores consolidados, progresso por relatório, questões, acertos, revisões e gestão diária.
- **PE DT - Atividades:** registro por seção/atividade, com status, data de conclusão, tempo, questões, acertos e aproveitamento.
- **PE DT - Revisões:** agenda calculada a partir da data real de conclusão, com intervalos D+1, D+7, D+15 e D+30.
- **PE DT - Cobertura:** relação entre os materiais de apoio e as aulas do curso regular, vinculada aos registros da aba original da disciplina.

O painel geral e a aba original da disciplina receberam indicadores e links para a nova área.

## Regras de funcionamento

1. A execução do Passo Estratégico permanece separada da conclusão da teoria do curso regular. Uma atividade de apoio não marca automaticamente a aula regular como estudada.
2. Revisões só são geradas quando a atividade elegível está marcada como concluída e possui data de conclusão.
3. A revisão fica pendente até que uma data de realização seja registrada; a situação passa automaticamente a vencida quando a data prevista fica para trás.
4. A fila diária prioriza revisões vencidas ou previstas para hoje e, se houver disponibilidade suficiente, recomenda a próxima atividade PE ainda não concluída.
5. A disponibilidade diária e os tempos de referência são editáveis. Os valores iniciais de 20 minutos por revisão e 50 minutos por atividade são parâmetros heurísticos, não tempos prescritos pelo curso.
6. Os campos de questões e acertos são preenchidos pelo usuário após a execução real; o aproveitamento é calculado automaticamente.

## Preservação e validação

- As 23 abas originais foram preservadas; quatro novas abas foram adicionadas.
- O projeto VBA foi mantido byte a byte.
- As demais planilhas originais não modificadas foram preservadas byte a byte.
- A média de rendimento de Direito Tributário foi corrigida para considerar as 23 aulas e ignorar erros de aulas ainda sem nota.
- O pacote XLSM passou pela validação de integridade ZIP e abriu/recalculou em uma conversão de teste do LibreOffice.
- Um teste funcional com uma atividade concluída confirmou a criação e o vencimento dos quatro intervalos de revisão e a recomendação da fila diária.

## Limitações conhecidas

- O XLSM integrado é um artefato local e não foi commitado.
- A agenda diária atual recomenda uma revisão prioritária e a próxima atividade, conforme a capacidade informada; ainda não é um otimizador que distribui várias tarefas para todo o dia ou a semana.
- O catálogo e a cobertura refletem os PDFs disponibilizados nesta etapa. Lacunas parciais devem continuar sendo estudadas com fontes próprias.
