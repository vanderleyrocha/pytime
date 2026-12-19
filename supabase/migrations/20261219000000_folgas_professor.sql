-- Dias de folga por professor: quantos dias da semana o professor fica sem
-- nenhuma aula, à escolha do motor (regra folgas_professor). 0 = sem
-- exigência.
alter table professores
  add column dias_folga int not null default 0
  constraint professores_dias_folga_check check (dias_folga between 0 and 6);

-- Catálogo: a regra nova do motor.
alter table regras drop constraint regras_tipo_check;
alter table regras add constraint regras_tipo_check check (tipo in (
  'disponibilidade_professor', 'geminadas', 'recurso_compartilhado',
  'janelas_professor', 'distribuicao_disciplina', 'preferencia_professor',
  'preferencia_disciplina', 'compactacao_dias', 'ultimo_horario',
  'nao_mesmo_dia', 'aulas_juntas', 'disciplina_sincronizada',
  'disponibilidade_disciplina', 'preferencia_disciplina_horario',
  'folgas_professor'
));
