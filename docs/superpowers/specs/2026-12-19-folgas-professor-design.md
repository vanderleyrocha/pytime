# Dias de folga por professor — desenho

**Data:** 19/12/2026 · **Branch:** `feat/folgas-professor`

## Intenção

A escola define quantos dias da semana cada professor fica sem nenhuma aula,
em função do total de aulas dele e de outras tarefas que precisa cumprir. Ela
sabe a **quantidade**, não os dias: quem escolhe os dias é o gerador. Hoje só
dá para obter folga marcando horários na Disponibilidade do professor (o que
fixa os dias) ou contando com a Compactação de dias (que não garante nada e
vale igual para todos).

Quando o horário não consegue cumprir as folgas de alguém, quem pediu a
geração precisa ver uma mensagem com o que fazer e **quantas folgas suprimir
de cada professor**.

## O que foi decidido

Estas decisões foram tomadas pelo Claude a pedido do usuário ("segue com as
decisões que você tomaria"); a origem do número e o comportamento esperado na
inviabilidade vieram do usuário.

1. **A quantidade fica no cadastro do professor** (`professores.dias_folga`,
   inteiro de 0 a 6, padrão 0 = sem exigência), editada na tela Professores.
   É um atributo do professor, definido um a um, e segue o mesmo caminho da
   disponibilidade até o motor (`Professor.dias_folga`).
2. **Regra `folgas_professor` no catálogo, alternável, sem parâmetros.** A
   escola a adiciona uma vez em Regras; ela vale para todos os professores
   com `dias_folga > 0`.
3. **Obrigatória (padrão):** o professor trabalha em no máximo
   `dias da semana − dias_folga` dias. Inviável devolve `folgas:<professor>`
   no núcleo de conflito.
4. **Preferencial:** o horário é gerado mesmo sem cumprir; cada folga que
   faltou custa 1×peso e aparece nos pontos de atenção, uma linha por
   professor, com "×N" = folgas que faltaram.
5. **Mensagem de inviabilidade** (`app/src/lib/nucleo.ts`): se a carga do
   professor sozinha não cabe nos dias que sobram, o texto diz o mínimo de
   dias que ele ocupa e quantas folgas suprimir ("de 3 para 2"). Se cabe
   sozinha, o conflito é com o restante do horário: o texto sugere reduzir as
   folgas ou tornar a regra preferencial para ver a contagem por professor.
6. **"Dia de folga" é o dia inteiro**, em todos os turnos: professor de dois
   turnos só folga no dia em que não tem aula em nenhum. Dias da semana são
   os dias com horário em qualquer turno da unidade.

## Alternativas descartadas

- **Mapa professor → folgas nos parâmetros da regra.** Evitaria a coluna, mas
  o formulário de Regras teria de listar todos os professores, e a quantidade
  ficaria longe do cadastro onde a escola olha o professor.
- **Peso por professor na Compactação de dias.** Continua sem garantir a
  folga e não responde "quantas faltaram".
- **Contagem exata também no modo obrigatório.** Exigiria um segundo solve de
  relaxamento dentro do `solver.py`, contra as regras 2 e 4 do `CLAUDE.md`.
  O núcleo de conflito diz *quem* não cabe, não *quanto* falta.

## Limitações conhecidas

- No modo obrigatório, a quantidade a suprimir só é exata quando a causa é a
  carga do próprio professor. Nos demais casos é preciso gerar com a regra
  preferencial.
- No modo preferencial com resultado `viavel` (sem prova de ótimo), as folgas
  que faltaram são as daquela grade, não necessariamente o mínimo possível.
- A cota do item 5 não considera aulas geminadas, outras regras nem as aulas
  dos demais professores: é um piso.

## Fora do escopo

- Importação: o pacote de carga não traz `dias_folga` (a RPC de importação
  não foi alterada); reimportar não apaga o valor já cadastrado.
- Sugerir a quantidade de folgas a partir da carga do professor.
- Escolher ou preferir dias específicos de folga (isso é Disponibilidade).

## O que mudou

| Camada | Arquivos |
|---|---|
| Motor | `regras/folgas_professor.py` (novo), `regras/__init__.py`, `instancia.py` (`Professor.dias_folga`), `tests/test_regras_folgas_professor.py`, `tests/conftest.py` |
| Banco | `supabase/migrations/20261219000000_folgas_professor.sql`, `supabase/tests/0015_folgas_professor.test.sql` |
| App | `lib/validacao/{cadastros,regras}.ts`, `lib/instancia.ts`, `lib/edicao/snapshot.ts`, `lib/nucleo.ts`, `components/formulario-cadastro.tsx`, `(interno)/professores/page.tsx`, `(interno)/regras/page.tsx` e os testes correspondentes |

Snapshots de gerações anteriores não têm `dias_folga`: o motor assume 0 e a
impressão digital da instância trata ausente e 0 como iguais, então cenários
antigos não passam a aparecer como desatualizados.

O benchmark não se aplica: `modelo.py`, `solver.py` e `gerador.py` não
mudaram, e o gerador não ativa a regra nova.
