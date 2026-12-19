---
name: validar
description: Use when for preciso validar uma mudança antes de commit, push, PR ou merge no PyTime, ou quando o usuário pedir para rodar os testes, o lint, a suíte ou "validar" — escolhe os comandos certos conforme as pastas alteradas (engine, worker, app, supabase).
---

# Validar uma mudança

## Princípio

Rode o que a mudança pode quebrar, na ordem do mais barato para o mais caro,
e relate o resultado como ele saiu. Nada de "deve passar": ou rodou e passou,
ou diga o que não rodou e por quê.

## 1. Descobrir o que mudou

```bash
git diff --name-only master...HEAD    # commits da branch
git status --short                    # o que ainda não foi commitado
```

## 2. Escolher as validações

| Mudou em… | Rodar |
|---|---|
| `engine/` | Motor. Se mexeu no contrato (`instancia.py`, `resultado.py`) ou em algo que o worker importa, rode também Worker. |
| `engine/src/pytime_engine/modelo.py`, `solver.py`, regra usada pelo gerador | Motor + skill `benchmark`. |
| `worker/` | Worker. |
| `app/` | App. Mudou fluxo de tela coberto por E2E: também E2E. |
| `supabase/migrations/`, `supabase/tests/` | RLS + Worker (os dois usam o banco). |
| `deploy/vps/` | `bash -n deploy/vps/deploy.sh`; o resto só se valida publicando (skill `deploy-vps`). |
| `docs/`, `.claude/` | Nada. |

## 3. Comandos

### Motor

```bash
cd engine
ruff check . && ruff format --check .
mypy src
pytest
```

Sem banco, sem variáveis de ambiente. Antes do merge de qualquer mudança em
`engine/`, despache o agente `revisor-engine`.

### App

```bash
cd app
npm run teste && npm run lint && npm run build
```

### Worker e RLS (exigem banco)

**Antes de rodar, confira as duas condições:**

1. `SUPABASE_DB_URL` aponta para o **staging**. O projeto de produção é o
   `jrdnelyzvpvniukqamdm`: se esse ref aparece na URL, **pare**. Confira sem
   imprimir a senha:

   ```bash
   echo "$SUPABASE_DB_URL" | sed -E 's#://([^:]+):[^@]+@#://\1:***@#'
   ```

2. **Nenhum worker** consumindo esse banco (`python -m pytime_worker.principal`
   local, por exemplo). Os testes reivindicam a geração pendente mais antiga;
   um worker ligado rouba o job e a suíte falha com `job=None`. O worker da
   VPS aponta para a produção e não interfere no staging.

```bash
cd worker && pytest -q && ruff check . && ruff format --check .
python supabase/tests/rodar_testes.py      # da raiz; termina com RESULTADO: OK
```

Mudou `supabase/migrations/`? Aplique no staging antes dos testes; com o CI
desativado, nada faz isso sozinho:

```bash
npx supabase db push --db-url "$SUPABASE_DB_URL"
```

Sem `SUPABASE_DB_URL` definida: rode só o `ruff` do worker e diga claramente
que os testes de banco **não foram rodados**. O CI do GitHub está desativado
(custo do Actions), então nada mais vai cobri-los: o usuário precisa fornecer
a URL do staging ou aceitar o merge sem eles. Não peça a URL de produção nem
improvise outro banco.

Staging pausado (plano gratuito, ~7 dias sem uso) dá erro de conexão: precisa
ser reativado no dashboard do Supabase.

### E2E (Playwright)

Só contra o staging, com as envs do staging e um validador local:

```bash
VALIDADOR_TOKEN=dev python -m pytime_worker.validador    # outro terminal, :8080
cd app && npx playwright test
```

Exige `VALIDADOR_URL=http://127.0.0.1:8080` e o mesmo `VALIDADOR_TOKEN` no
ambiente do app. Encerre o validador que você iniciou ao terminar.

## 4. Relatar

Para cada bloco: rodou ou não, passou ou falhou, e a saída relevante da falha.
Liste à parte o que ficou sem rodar (sem banco, E2E, benchmark) para que o
usuário saiba o que ficou sem cobertura (não há CI para confirmar depois).

## Armadilhas

- `ruff format --check` falhando não é para "consertar à mão": rode
  `ruff format .` e revise o diff.
- O `mypy` quebra com os aliases CamelCase do CP-SAT; use a API em
  snake_case (`new_bool_var`, `only_enforce_if`).
- O pre-commit já roda ruff + mypy no commit e a suíte do motor no
  `pre-push`. Falhou lá: corrija a causa, não pule com `--no-verify`.
- `npm run build` com as `NEXT_PUBLIC_*` ausentes falha por configuração, não
  por causa da mudança: confira o `app/.env.local` antes de investigar o código.
