# Deploy do PyTime na VPS (Hostinger)

App Next.js, validador e worker rodam na VPS `srv2021855` (`2.25.200.192`,
Ubuntu 24.04 + CloudPanel), em `https://pytime.safira.app.br`. O **banco, o
Auth e o Realtime continuam no Supabase** (`deploy.md` §1 e §4 seguem
valendo). Este documento substitui a Vercel (§2) e o Fly.io (§3) do
`deploy.md` depois do corte — ver "Corte" abaixo.

A VPS é dividida com outro site em produção (`dedee.com.br`, PHP + MySQL):
não instale nem atualize pacotes do sistema por causa do PyTime.

## O que existe na VPS

| Peça | Onde |
|---|---|
| Site no CloudPanel | `pytime.safira.app.br`, tipo Node.js 22, proxy para `127.0.0.1:3000`, certificado Let's Encrypt (renovação pelo CloudPanel) |
| Usuário do sistema | `pytime` (senha aleatória descartada na criação; acesso por `su - pytime` a partir do root, ou redefina a senha no CloudPanel) |
| Código | `/home/pytime/pytime/{app,engine,worker}`; o commit publicado fica em `/home/pytime/pytime/COMMIT`; a versão anterior em `/home/pytime/pytime.antigo` |
| Python | venv em `/home/pytime/venv` (Python 3.12 do sistema; pip instalado pelo `get-pip.py` dentro do venv, porque o `python3-venv` não está instalado) |
| Segredos | `/home/pytime/env/{app,validador,worker}.env`, modo 600, fora da árvore de código; `app/.env.production` é um link para `app.env` |
| Serviços | `pytime-app`, `pytime-validador`, `pytime-worker` (unidades em `deploy/vps/`) |
| DNS | registro.br, zona de `safira.app.br`: `pytime A 2.25.200.192` |

Variáveis de cada arquivo de ambiente:

- `app.env`: `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`,
  `SUPABASE_SERVICE_ROLE_KEY`, `NEXT_PUBLIC_SITE_URL=https://pytime.safira.app.br`,
  `VALIDADOR_URL=http://127.0.0.1:8091`, `VALIDADOR_TOKEN`.
- `validador.env`: `VALIDADOR_TOKEN` (o mesmo do app) e `PORT=8091`.
- `worker.env`: `SUPABASE_DB_URL` (session pooler de produção).

As `NEXT_PUBLIC_*` entram no bundle **no build**: mudou uma delas, publique de
novo. O validador só aceita conexões locais (`IPAddressAllow=localhost`) e a
porta 8091 não está liberada no firewall.

## Publicar uma versão

Da raiz do repositório, com o host SSH `pedemeia-vps` (root) configurado:

```bash
bash deploy/vps/deploy.sh          # publica o HEAD
REF=<commit|tag> bash deploy/vps/deploy.sh
```

O script empacota `app/`, `engine/`, `worker/` e `deploy/vps/` do commit,
compila numa pasta ao lado, troca as pastas e reinicia os serviços (poucos
segundos fora do ar). Migrations continuam sendo aplicadas antes, com
`npx supabase db push` (`rotina-de-atualizacao.md`).

Voltar à versão anterior:

```bash
ssh pedemeia-vps 'cd /home/pytime && mv pytime pytime.ruim && mv pytime.antigo pytime \
  && su - pytime -c "~/venv/bin/pip install -q ~/pytime/engine ~/pytime/worker" \
  && systemctl restart pytime-app pytime-validador \
  && { systemctl is-enabled -q pytime-worker && systemctl restart pytime-worker || true; }'
```

Logs: `journalctl -u pytime-app -u pytime-validador -u pytime-worker -f`.

## Limites e desempenho medidos (19/12/2026)

A VPS tem 2 vCPUs e 8 GB, com cerca de 3,3 GB livres (o MySQL do outro site
usa 3,7 GB). Os serviços têm teto no systemd:

| Serviço | `MemoryHigh` / `MemoryMax` | CPU |
|---|---|---|
| `pytime-app` | 640 MB / 768 MB | normal |
| `pytime-validador` | 768 MB / 1 GB | normal |
| `pytime-worker` | 2300 MB / 2800 MB | `Nice=10`, `CPUWeight=20` (cede a vez ao outro site) |

Benchmark do motor (`bench/benchmark.py`, instâncias geradas, `seed=7`) na
VPS, sob os limites do worker:

| Turmas | Budget | Status | Pico de memória |
|---|---|---|---|
| 20 | 60 s | viável | — |
| 40 | 60 s | viável | — |
| 80 | 60 s | **sem solução no budget** | 1,8 GB |
| 80 | 180 s | viável | 2,1 GB |

Na máquina de desenvolvimento (4 núcleos) o caso 80 é viável em 60 s (pico
1,7 GB; 2,0 GB com budget de 300 s). Na VPS, escolas com ~80 turmas precisam
de budget de **180 s ou mais**. O pico cresce com o budget: budgets perto de
600 s em instâncias grandes podem encostar no `MemoryMax` do worker.

## Corte (Vercel e Fly → VPS)

Estado em 19/12/2026: app, validador e worker **no ar** na VPS e validados
pela interface (login, duas gerações concluídas pelo worker da VPS, edição
manual com veredito). As máquinas do Fly foram destruídas; falta a Vercel.

Feito:

1. Supabase → Auth → URL Configuration: Site URL trocada para
   `https://pytime.safira.app.br` (os links de convite usam a Site URL) e
   `https://pytime.safira.app.br/**` acrescentada às Redirect URLs.
2. Worker da VPS ligado (`systemctl enable --now pytime-worker`).
3. Fly: `fly scale count worker=0 validador=0 --app pytime-worker` destruiu
   as duas máquinas. O app `pytime-worker` continua existindo, vazio.

Pendente:

4. Vercel: remover o projeto `pytime` (ou deixá-lo redirecionando para o
   domínio novo) e, depois, tirar `https://pytime.vercel.app/**` das Redirect
   URLs do Supabase.
5. Fly: `fly apps destroy pytime-worker` quando não houver mais chance de
   voltar atrás; o `fly.toml` e o `worker/Dockerfile` podem sair do repo junto.

Rodar a suíte do worker continua exigindo que nenhum worker consuma o banco
usado nos testes. Contra o staging isso já vale: a VPS aponta para a
produção.
