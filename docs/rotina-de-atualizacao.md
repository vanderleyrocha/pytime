# Rotina de atualização do PyTime

Passo a passo do que **você** faz a cada mudança no código ou no banco: do
branch de trabalho até a produção. Configuração inicial (criar projetos,
secrets, envs) está em [`deploy.md`](deploy.md); aqui fica só a rotina.

Peças e onde cada uma é atualizada:

| Mudou em…                                  | O que fazer                 | Onde                    |
| ------------------------------------------ | --------------------------- | ----------------------- |
| `supabase/migrations/`                     | aplicar migrations          | Supabase (produção)     |
| `app/`, `engine/`, `worker/`, `deploy/vps/` | publicar na VPS             | VPS (`deploy/vps/deploy.sh`) |
| `docs/`, `.claude/`, testes, CI            | nada além do merge          | —                       |

> Comandos rodam da **raiz do repositório**, salvo indicação. Exemplos em
> bash; no PowerShell, variáveis de ambiente são `$env:NOME = "valor"`.

---

## 0. Pré-requisitos (uma vez por máquina)

```bash
git --version
node --version            # 22.x
npx supabase --version    # CLI do Supabase via npx
ssh pedemeia-vps hostname # acesso SSH de root à VPS (host no ~/.ssh/config)
```

E o projeto Supabase de produção linkado (uma vez):

```bash
npx supabase link --project-ref jrdnelyzvpvniukqamdm
```

---

## 1. Revisar e fazer merge na `master`

As mudanças chegam num branch dedicado (ex.: `claude/...`).

> **CI do GitHub desativado desde 19/12/2026** (custo do Actions). Enquanto
> estiver assim, a validação é **local**, antes do merge, conforme o que mudou:
>
> | Mudou em… | Rodar |
> | --- | --- |
> | `engine/` | `cd engine && ruff check . && ruff format --check . && mypy src && pytest` |
> | `app/` | `cd app && npm run teste && npm run lint && npm run build` |
> | `worker/` | `cd worker && pytest -q && ruff check . && ruff format --check .` (staging, §4) |
> | `supabase/` | `db push` no staging e testes de RLS (§2.3) |
>
> Os hooks (`pre-commit install`) já rodam ruff + mypy no commit e a suíte do
> motor no push. Para o workflow não disparar caso seja reativado sem querer,
> use `[skip ci]` na mensagem do commit. Reativar: `gh workflow enable CI`;
> aí volta a valer "CI verde" no lugar de "validação local" neste documento.

### Opção A — pelo GitHub (recomendada)

1. Abra o PR do branch para a `master` (se ainda não existir).
2. Confirme a **validação local** do branch (quadro acima) e registre o
   resultado na descrição do PR. Com o CI ligado, este passo era esperar os
   jobs *Motor*, *App*, *Worker* e *E2E* ficarem verdes.
3. Mudou tela? Rode o app localmente (`cd app && npm run dev`) e confira a
   tela alterada: não há mais preview automático por PR.
4. *Merge pull request* → depois *Delete branch*.

### Opção B — pela linha de comando

```bash
git fetch origin
git checkout master
git pull origin master
git merge --no-ff origin/<nome-do-branch>
git push origin master
git push origin --delete <nome-do-branch>     # opcional, limpa o branch
```

Só faça o merge local se a validação local do branch tiver passado.

### Descobrir o que mudou (decide os próximos passos)

Antes do merge, compare o branch com a `master`:

```bash
git fetch origin
git diff --name-only origin/master...origin/<nome-do-branch>
```

Ou, depois do merge, compare com o último deploy (ex.: o commit anterior):

```bash
git diff --name-only <commit-do-último-deploy> origin/master
```

Use a tabela do topo para saber quais das seções 2–4 se aplicam.

---

## 2. Banco de dados (só se mudou `supabase/migrations/`)

### 2.1 Ver o que está pendente

```bash
git checkout master && git pull origin master
npx supabase migration list          # coluna "Remote" vazia = pendente
npx supabase db push --dry-run       # mostra o que seria aplicado, sem aplicar
```

### 2.2 Aplicar na produção

```bash
npx supabase db push
```

Ele aplica, em ordem, só as migrations que ainda não estão no histórico do
banco. Confirme com `npx supabase migration list` (tudo com "Remote"
preenchido).

### 2.3 Staging

Com o CI desativado, as migrations **não** chegam sozinhas ao staging:
aplique-as antes de rodar os testes de banco (com o CI ligado, o job *Worker*
fazia isso a cada PR/push):

```bash
npx supabase db push --db-url "<URL do session pooler do staging>"
SUPABASE_DB_URL="<mesma URL>" python supabase/tests/rodar_testes.py   # RESULTADO: OK
```

**Nunca** rode os testes de RLS ou do worker contra a produção.

### 2.4 Ordem migration × deploy

- **Regra geral (migration aditiva: tabela/coluna/RPC nova)**: aplique a
  migration **antes** do deploy do app/worker. O código novo usa o que a
  migration cria; o código antigo continua funcionando com o banco novo.
- **Migration destrutiva** (remove/renomeia coluna ou função usada hoje):
  faça o deploy do código que **não usa mais** aquilo primeiro, e aplique a
  migration depois. Se precisar, divida em duas entregas.
- Na dúvida, leia o arquivo `.sql` novo antes do `db push`.

### 2.5 Se algo der errado

Migration aplicada não "desfaz" sozinha. O caminho é uma **nova migration**
corrigindo/revertendo (peça ao Claude ou escreva em
`supabase/migrations/<timestamp>_<descricao>.sql`), passar pela validação local e aplicar
com `db push`. Não edite uma migration que já foi aplicada em produção.

---

## 3. App, validador e worker na VPS (se mudou `app/`, `engine/` ou `worker/`)

Os três rodam na VPS da Hostinger, em `https://pytime.safira.app.br`, e são
publicados juntos por um script. Detalhes da instalação (serviços, limites,
arquivos de ambiente) em [`deploy-vps.md`](deploy-vps.md).

### 3.1 Envs novas?

Se a mudança introduziu uma variável de ambiente nova (procure por
`process.env.` e `os.environ` no diff ou veja o `.env.example`), acrescente
**antes** do deploy, no arquivo certo da VPS:

```bash
ssh pedemeia-vps
nano /home/pytime/env/app.env        # ou validador.env / worker.env
```

Variáveis secretas (`SUPABASE_SERVICE_ROLE_KEY`, `VALIDADOR_TOKEN`, …)
**nunca** levam o prefixo `NEXT_PUBLIC_`. As `NEXT_PUBLIC_*` entram no bundle
no build, então só valem depois de um novo deploy. Se trocar o
`VALIDADOR_TOKEN`, use o **mesmo valor** em `app.env` e `validador.env`.

### 3.2 Deploy

Da **raiz** do repo, no bash do Git (não no PowerShell):

```bash
git checkout master && git pull origin master
bash deploy/vps/deploy.sh
```

O script compila numa pasta ao lado e só então troca as pastas e reinicia os
serviços. Uma geração em andamento no momento do reinício é interrompida; se
possível, publique quando não houver geração rodando (`/geracoes` no app).

### 3.3 Conferir

O script termina mostrando `active` para os serviços, `{"ok": true}` do
validador e `app /login: 200`. Depois, no app: login → tela alterada → gerar
um horário pequeno → abrir a edição manual de um cenário (o veredito do
validador deve aparecer). Logs:

```bash
ssh pedemeia-vps "journalctl -u pytime-app -u pytime-validador -u pytime-worker -n 50 --no-pager"
```

### 3.4 Voltar atrás

A versão anterior fica em `/home/pytime/pytime.antigo`; o comando de retorno
está em [`deploy-vps.md`](deploy-vps.md) ("Publicar uma versão"). Outra
opção é publicar de novo o commit bom: `REF=<commit> bash deploy/vps/deploy.sh`.

---

## 4. Rodar os testes do worker localmente

Os testes reivindicam a geração pendente mais antiga, então **nenhum worker
pode estar consumindo o banco usado nos testes**. Use sempre o **staging**: o
worker da VPS aponta para a produção e não interfere.

```bash
cd worker && SUPABASE_DB_URL="<URL do staging>" pytest -q
```

Se o staging estiver pausado (plano gratuito, ~7 dias sem uso), reative no
dashboard do Supabase antes.

---

## 5. Ordem completa quando várias peças mudaram

1. Validação local do branch → merge na `master` (§1).
2. `npx supabase db push` na produção (§2), se houver migration aditiva.
3. Envs novas na VPS, se houver (§3.1).
4. `bash deploy/vps/deploy.sh` (§3.2), se mudou app, motor ou worker.
5. Smoke test: login → tela alterada → gerar um horário → abrir o cenário.
6. Se a migration era destrutiva, inverta 2 e 4 (código antes do banco).

Mudanças com ordem especial são registradas em [`deploy.md`](deploy.md)
(ex.: "Primeira subida da Fase 3A"); confira lá antes de começar.

---

## 6. Checklist rápido

- [ ] Validação local passou (CI do GitHub desativado)
- [ ] Merge na `master` e branch apagado
- [ ] Migrations novas? `migration list` → `db push` → `migration list`
- [ ] Envs novas na VPS?
- [ ] App, motor ou worker mudou? `bash deploy/vps/deploy.sh` → serviços `active`
- [ ] Smoke test no domínio de produção
