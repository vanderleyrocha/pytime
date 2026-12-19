---
name: deploy-vps
description: Use when o usuário pedir para publicar, fazer deploy, subir uma versão do PyTime para produção na VPS, conferir o que está no ar ou voltar à versão anterior (rollback).
disable-model-invocation: true
---

# Publicar o PyTime na VPS

Fontes de verdade: `docs/rotina-de-atualizacao.md` (rotina completa) e
`docs/deploy-vps.md` (instalação, limites, rollback). Esta skill é o
checklist; em caso de divergência, valem os documentos.

## Princípio

Publicar afeta a **produção** (`https://pytime.safira.app.br`) e reinicia os
serviços. Só execute o deploy, o `db push` ou o rollback com pedido explícito
do usuário **nesta conversa**; um "pode publicar" de outra sessão não vale.
Os passos de leitura (conferir validação, diff, migrations pendentes) podem ser
feitos sem perguntar.

## 1. Antes de publicar

- [ ] **`master` atualizada e validada** no commit que vai ao ar:

  ```bash
  git checkout master && git pull origin master
  ```

  O CI do GitHub está desativado (custo do Actions): o que vale é a
  validação local (skill `validar`) do que mudou desde o último deploy. Se
  ela não foi feita ou relatada no PR, rode antes de publicar.

  O script publica o `HEAD` (ou `REF=...`), nunca mudanças não commitadas.
- [ ] **O que mudou desde o último deploy**:

  ```bash
  ssh pedemeia-vps cat /home/pytime/pytime/COMMIT
  git diff --name-only <commit-no-ar> HEAD
  ```

  Só `docs/`, `.claude/`, testes ou CI: não há o que publicar.
- [ ] **Migrations** (`supabase/migrations/` no diff):

  ```bash
  npx supabase migration list
  npx supabase db push --dry-run
  ```

  Aditiva (tabela/coluna/RPC nova): `npx supabase db push` **antes** do
  deploy. Destrutiva (remove/renomeia algo em uso): deploy do código que não
  usa mais **antes**, migration depois. Leia o `.sql` novo antes de aplicar;
  migration aplicada não se desfaz, só com outra migration.
- [ ] **Envs novas** (`process.env.` / `os.environ` no diff, ou
  `.env.example` alterado): o usuário acrescenta em
  `/home/pytime/env/{app,validador,worker}.env` na VPS antes do deploy. Não
  leia nem imprima esses arquivos. `NEXT_PUBLIC_*` só vale após novo build;
  `VALIDADOR_TOKEN` tem o mesmo valor em `app.env` e `validador.env`.
- [ ] **Geração em andamento**: o reinício do worker interrompe o job. Peça
  ao usuário para conferir `/geracoes` no app.
- [ ] **Ordem especial**: confira em `docs/deploy.md` se a entrega tem nota
  própria (ex.: "Primeira subida da Fase 3A").

## 2. Publicar

Da raiz do repositório, **no bash do Git** (não no PowerShell):

```bash
bash deploy/vps/deploy.sh               # publica o HEAD
REF=<commit|tag> bash deploy/vps/deploy.sh
```

Leva alguns minutos (o build roda com prioridade baixa na VPS). O site fica
fora do ar por poucos segundos, só na troca de pastas.

## 3. Conferir

O script deve terminar com:

- `active` duas vezes (`pytime-app`, `pytime-validador`);
- `{"ok": true}` do validador;
- `app /login: 200`;
- `==> <commit> publicado`.

Depois, pelo domínio de produção, o usuário faz o smoke test: login → tela
alterada → gerar um horário pequeno → abrir a edição manual de um cenário
(o veredito do validador deve aparecer).

Logs, se algo destoar:

```bash
ssh pedemeia-vps "journalctl -u pytime-app -u pytime-validador -u pytime-worker -n 50 --no-pager"
```

## 4. Voltar atrás

A versão anterior fica em `/home/pytime/pytime.antigo` (só **uma**: um
segundo deploy a apaga). Duas opções:

- publicar de novo o commit bom: `REF=<commit> bash deploy/vps/deploy.sh`
  (mais lento, refaz o build);
- trocar as pastas com o comando de "Publicar uma versão" em
  `docs/deploy-vps.md` (segundos).

Rollback de código não desfaz migration: se o banco já mudou, avalie se o
código antigo ainda funciona com ele antes de voltar.

## Restrições da VPS

- É dividida com outro site em produção (`dedee.com.br`): **não** instale nem
  atualize pacotes do sistema, não reinicie serviços que não sejam `pytime-*`.
- 2 vCPUs e ~3,3 GB livres: nada de benchmark ou suíte de testes lá sem o
  usuário pedir.
- Falha no build (`npm ci`, `npm run build`, `pip install`) interrompe o
  script **antes** da troca de pastas: a versão no ar continua intacta, e
  resta apagar `/home/pytime/pytime.novo` no próximo deploy (o script já faz).
