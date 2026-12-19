---
name: regra-no-app
description: Use when uma regra nova do motor precisa chegar ao usuário do PyTime — depois da skill nova-regra, ou quando o usuário pedir para "expor", "liberar" ou "colocar no menu Regras" uma regra, ou quando uma regra passar a depender de um dado novo do cadastro (professor, turma, disciplina).
---

# Regra do motor no banco e no app

## Princípio

A skill `nova-regra` termina em `engine/`. Para a escola usar a regra faltam
quatro pontos fora do motor, e **esquecer um falha em silêncio**: o banco
recusa o tipo, o formulário não oferece a regra ou o usuário lê um literal cru
(`folgas:8f3c…`) quando o horário é inviável.

**REQUIRED SUB-SKILL:** superpowers:test-driven-development. Os testes do app
e do banco abaixo são escritos antes da implementação.

Entrega de referência: `folgas_professor`
(`docs/superpowers/specs/2026-12-19-folgas-professor-design.md`).

## Checklist

### 1. Banco — `supabase/migrations/<data>_<nome>.sql`

- [ ] Recriar `regras_tipo_check` com a lista **inteira** de tipos mais o
  novo. Copie a lista da migration mais recente que a recria:

  ```bash
  rg -l "regras_tipo_check" supabase/migrations | sort | tail -1
  ```

- [ ] Teste pgTAP em `supabase/tests/00NN_<nome>.test.sql`: `lives_ok` no
  insert do tipo novo (modelo: `0012_regras_novas.test.sql`).
- [ ] Migration só aditiva. Aplicar no staging antes dos testes de banco
  (skill `validar`); em produção, só pela skill `deploy-vps`.

### 2. Catálogo — `app/src/lib/validacao/regras.ts`

Três lugares no mesmo arquivo:

- [ ] `TipoRegra` (união).
- [ ] `CATALOGO_REGRAS`: `rotulo`, `descricao` (é o texto de ajuda do
  formulário), `modo` (`fixa_hard` | `fixa_soft` | `alternavel`) e
  `temParametros`.
- [ ] `esquemaParametros`: `semParametros("<tipo>")` ou um `z.object` com os
  parâmetros. Validação cruzada vai no `superRefine` da união.
- [ ] `app/tests/validacao-regras.test.ts`: a lista "exatamente os N tipos"
  e o modo da regra nova.

### 3. Telas — `app/src/app/(interno)/regras/`

- [ ] `page.tsx`, função `resumo`: o que aparece na coluna Parâmetros.
- [ ] `formulario.tsx`: **só se a regra tem parâmetros** (campo novo e a
  chave correspondente em `enviar`). Regra sem parâmetros já aparece no
  seletor, que lê `CATALOGO_REGRAS`.

### 4. Núcleo de conflito — `app/src/lib/nucleo.ts`

Só para regra que pode ser obrigatória.

- [ ] `case "<prefixo>"` em `traduzirMotivo`. O prefixo é o do
  `ctx.assumption(f"<prefixo>:{id}")` da regra, **não** o `tipo`
  (`folgas_professor` usa `folgas:`; `disponibilidade_professor` usa
  `disponibilidade:`). Confira no arquivo da regra.
- [ ] O texto nomeia o professor/turma/disciplina e traz "Como resolver:".
  Se der para calcular a causa a partir do snapshot da instância, calcule e
  diga o número (modelos: `explicarGeminadas`, `explicarFolgas`).
- [ ] Trate o contexto `"edicao"`: na edição manual a sugestão é mover aulas,
  não mudar cadastro.
- [ ] `app/tests/nucleo.test.ts`: um teste do texto e o literal novo no teste
  "todo motivo de regra traz uma sugestão de como resolver".

### 5. Só se a regra usa um dado novo do cadastro

Caso de `folgas_professor` (`professores.dias_folga`):

- [ ] Coluna com `default` e `check` na mesma migration; pgTAP do padrão e
  do limite.
- [ ] Motor: campo com default no modelo de `instancia.py` (é contrato de
  entrada, não núcleo), para que snapshots antigos continuem válidos.
- [ ] `app/src/lib/instancia.ts`: tipo em `DadosUnidade` e em
  `InstanciaMotor` (opcional), `select` em `buscarDadosUnidade` e valor
  padrão em `montarInstancia`.
- [ ] `app/src/lib/edicao/snapshot.ts`: `impressaoInstancia` deve tratar
  "campo ausente" e "valor padrão" como iguais. Sem isso, **todo cenário
  anterior aparece como desatualizado** após o deploy.
- [ ] Esquema em `app/src/lib/validacao/cadastros.ts` e campo na tela do
  cadastro (`FormularioCadastro` aceita `padrao` para o valor inicial).
- [ ] Decidir e registrar na spec se a importação (`lib/carga/pacote.ts` +
  RPC de importação) passa a trazer o dado. A RPC é uma migration grande;
  deixar fora é aceitável se a spec disser.

## Validar

Skill `validar`: mudou `supabase/` e `app/`, então roda App, RLS e Worker.
Os dois últimos exigem o staging; sem ele, diga o que ficou sem rodar.

## Armadilhas

- O worker não precisa mudar: ele lê o snapshot da instância montado pelo
  app e chama o motor.
- Regra `fixa_soft` não tem literal no núcleo: pule o passo 4. O que o
  usuário vê é a `descricao` da ocorrência registrada pela regra (com "×N"
  quando `unidades > 1`), então escreva-a para ler bem com o multiplicador.
- Rode o `vitest` com a letra da unidade em maiúscula no caminho
  (`cd "C:/laragon/www/pytime/app"`). Com `c:` minúsculo todos os arquivos
  falham com `Cannot read properties of undefined (reading 'config')`.
- O projeto não usa Prettier: não rode `prettier --write` em pastas
  inteiras; ele reformata arquivos que você não tocou.
- Commits separados: `feat(db): ...`, `feat(app): ...`.
