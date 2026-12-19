# PyTime

SaaS de geração automática de horários escolares (educação básica brasileira,
30–80+ turmas, múltiplos turnos). O coração é o **motor de otimização**
`engine/` — pacote Python puro sobre OR-Tools **CP-SAT** que recebe uma
`Instancia` JSON e devolve um `Resultado` JSON.

Specs vinculantes em `docs/superpowers/specs/` (design master + spec por fase).
Fases 1 (motor) e 2 (app Next.js + Supabase + worker Fly.io) concluídas;
Fase 3 (pós-geração) em andamento: 3A (edição manual com veredito do motor,
cenários nomeados/duplicados/oficial) implementada; 3B (exportações) e 3C
(e-mail/convites) a seguir — ver
`docs/superpowers/specs/2026-10-18-fase3-pos-geracao-design.md`.

## Stack

- **Motor** (`engine/`): Python 3.12, `ortools>=9.10` (CP-SAT), `pydantic>=2.7`,
  `pytest`. Instalação: `cd engine && pip install -e ".[dev]"`.
- **App** (`app/`): Next.js App Router + shadcn/ui, na VPS da Hostinger
  (`https://pytime.safira.app.br`); Supabase (Postgres/RLS/Auth/Realtime).
- **Worker** (`worker/`): pacote Python separado, na mesma VPS (serviços
  systemd `pytime-worker` e `pytime-validador`); consome a fila
  `geracoes` e roda o motor; o processo `validador` (mesmo pacote) serve
  `POST /avaliar` da edição manual. Pode importar `pytime_engine` e `psycopg`.
  Deploy e envs em `docs/deploy-vps.md` (`bash deploy/vps/deploy.sh`);
  Supabase e staging em `docs/deploy.md`.
- Identificadores, mensagens, docstrings e commits **em português**.

## Regras arquiteturais invioláveis do motor

1. **Pacote puro e desacoplado**: `engine/` não importa NADA de
   infraestrutura (Supabase, Vercel, HTTP, banco). Entrada JSON → saída JSON.
   Qualquer integração vive fora do pacote.
2. **Catálogo de regras extensível sem tocar o núcleo**: regra nova = um
   arquivo em `regras/` com classe decorada `@registrar` + 1 linha de import
   em `regras/__init__.py`. **Proibido** editar `modelo.py`/`solver.py` para
   adicionar regra.
3. **Hard rules via `only_enforce_if(lit)` com literais de `ctx.assumption()`**:
   é isso que permite extrair o núcleo de conflito quando inviável. Soft rules
   registram penalidades via `ctx.adicionar_custo(...)` — nunca chamam
   `minimize` diretamente.
4. **Solve em duas fases** (`solver.py`): fase 1 resolve com os literais
   fixados em 1 (`add(lit == 1)`) — `add_assumptions` degrada a busca; fase 2
   só roda em inviabilidade, remontando o modelo com `add_assumptions` para
   extrair o núcleo. Não "otimizar" isso de volta para uma fase.
5. **Budget**: `Instancia.budget_segundos` default 60 s (teto 600 s (Fase 2)).
   `num_workers = 8` na geração; a avaliação da edição manual usa 1 worker
   (sem busca, o portfólio paralelo só custa — ver `avaliador._configurar`).
   O tempo reportado em `Resultado.tempo_segundos` é medido
   no ponto de retorno.
6. **Status do resultado**: exatamente `otimo | viavel | inviavel |
   sem_solucao_no_budget`; inviável sempre carrega `nucleo_conflito` legível.
7. **API do CP-SAT sempre em snake_case** (`new_bool_var`, `add`,
   `only_enforce_if`, `minimize`): os aliases CamelCase são legado sem stubs
   de tipo e quebram o `mypy`.

## SOLID aplicado a este código

- **SRP**: um módulo, uma responsabilidade — `instancia.py` (contrato de
  entrada + validações baratas), `resultado.py` (contrato de saída),
  `modelo.py` (variáveis + restrições estruturais), `solver.py`
  (orquestração), um arquivo por regra em `regras/`.
- **Open/Closed**: o catálogo (`REGISTRO` + `@registrar`) é o ponto de
  extensão. O núcleo fica fechado para modificação, aberto por regras novas.
- **Liskov**: toda subclasse de `Regra` deve ser substituível — `aplicar(ctx)`
  nunca levanta exceção para instância válida, nunca muda o contrato de
  entrada/saída, só adiciona restrições/custos ao contexto.
- **Interface Segregation**: uma regra conhece apenas `ContextoModelo`
  (`x`, `occ_*`, `slots_da_turma`, `adicionar_custo`, `assumption`) e os
  localizadores/textos de `ocorrencias.py` (`aulas_em`, `janelas_em`,
  `turmas_em`, `no_dia`...) — nunca o solver, o resultado ou outras regras.
- **Dependency Inversion**: `solver.py` depende da abstração `Regra` via
  `REGISTRO`; jamais importa uma regra concreta.

## Fluxo de trabalho exigido

- **TDD estrito**: teste que falha → implementação mínima → teste passa.
  Nunca escrever implementação antes do teste.
- **Um arquivo de teste por regra** (`tests/test_regras_*.py`); fixtures
  compartilhadas em `tests/conftest.py` (`instancia_minima`, `slots_semana`).
- **Commits pequenos** (uma task/regra por commit), mensagens em português no
  padrão `feat(engine): ...` / `fix(engine): ...` / `docs: ...`.
- Trabalho sempre em **branch dedicada** a partir de `master`; merge só com
  suíte verde.

## Definition of done (qualquer PR/task)

- [ ] Todos os testes passando (`pytest`), incluindo os novos escritos antes
      da implementação.
- [ ] Nenhum import de infraestrutura dentro de `engine/`.
- [ ] Type hints completos em assinaturas públicas; docstrings nas classes de
      regra (incluindo limitações conhecidas) e funções não-triviais.
- [ ] Identificadores/mensagens/erros em português.
- [ ] Lint e formatação limpos (`ruff check` + `ruff format --check`) e
      `mypy` sem erros.
- [ ] Sem regressão de desempenho: mudança que toca `modelo.py`/`solver.py`
      ou regra usada pelo gerador exige rodar o benchmark e comparar com a
      última medição registrada (20/40/80 turmas viáveis; overshoot de
      wall-time ~10% conhecido no caso 80).

## Comandos de validação

```bash
cd app && npm run teste && npm run lint && npm run build   # app Next.js
# E2E (Playwright) contra o STAGING — nunca produção; exige as envs do
#   staging + VALIDADOR_URL/VALIDADOR_TOKEN de um validador local:
cd app && npx playwright test
# RLS via pgTAP (runner próprio; Docker não é usado):
#   defina SUPABASE_DB_URL (ver .env.example) e rode:
python supabase/tests/rodar_testes.py

# worker: exige SUPABASE_DB_URL e NENHUM worker rodando contra o mesmo banco
#   (os testes reivindicam a geração pendente mais antiga; um worker ligado
#    rouba o job e a suíte falha com job=None). Use o STAGING: o worker da
#    VPS aponta para a produção.
cd worker && pytest -q && ruff check . && ruff format --check .
python -m pytime_worker.principal                                 # roda o worker localmente
VALIDADOR_TOKEN=dev python -m pytime_worker.validador             # validador local (:8080)

cd engine
pytest                              # suíte completa (47+ testes)
pytest --cov=pytime_engine --cov-report=term-missing   # cobertura
ruff check . && ruff format --check .                  # lint + formatação
mypy src                            # checagem de tipos
python bench/benchmark.py           # benchmark 20/40/80 turmas (demorado)
```

**O CI do GitHub está desativado desde 19/12/2026** (custo do Actions; projeto
ainda em andamento). A validação é **local**: rode os comandos acima conforme
as pastas alteradas (skill `validar`) e relate o resultado no PR. Não espere
"CI verde" para o merge. Com o CI desligado, ninguém aplica as migrations no
staging: antes dos testes do worker e de RLS, rode
`npx supabase db push --db-url "<staging>"`.

O workflow (`.github/workflows/ci.yml`) continua no repositório e cobre motor,
app, worker, RLS e E2E em todo push na `master` e em todo PR; os testes de
banco só rodam se o secret `SUPABASE_DB_URL_STAGING` existir — nunca aponte
para o banco de produção. Reativar: `gh workflow enable CI`.

Pre-commit está configurado (`pre-commit install` uma vez): ruff + mypy a
cada commit; a suíte pytest completa roda no `pre-push`.

## Ferramentas do Claude Code neste repo

- Skill `nova-regra` (`.claude/skills/nova-regra/`): passo a passo TDD para
  adicionar uma regra ao catálogo. Use-a sempre que criar regra nova.
- Skill `regra-no-app` (`.claude/skills/regra-no-app/`): checklist do que uma
  regra nova exige fora do motor (migration do catálogo, menu Regras,
  tradução do núcleo de conflito, dado novo de cadastro). Use-a depois da
  `nova-regra`.
- Skill `validar` (`.claude/skills/validar/`): escolhe e roda as validações
  conforme as pastas alteradas, com as travas de staging e de worker ligado.
- Skill `benchmark` (`.claude/skills/benchmark/`): compara `master` × branch
  no benchmark 20/40/80 e diz como ler e registrar o resultado.
- Skill `deploy-vps` (`.claude/skills/deploy-vps/`): checklist de publicação
  e rollback na VPS. Só roda quando o usuário digita `/deploy-vps`.
- Plugins habilitados em `.claude/settings.json` (marketplace oficial):
  `superpowers`, `pyright-lsp`, `typescript-lsp`, `context7`, `playwright` e
  `pr-review-toolkit`. Os dois LSP exigem `npm install -g pyright
  typescript-language-server typescript` em cada máquina.
- Agente `revisor-engine` (`.claude/agents/revisor-engine.md`): reviewer com a
  rubrica arquitetural deste arquivo. Despache-o para revisar qualquer mudança
  em `engine/` antes do merge.
