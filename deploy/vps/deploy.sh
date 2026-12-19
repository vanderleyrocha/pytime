#!/usr/bin/env bash
# Publica um commit (padrão: HEAD) do PyTime na VPS: app Next.js, validador e
# worker. Roda da raiz do repositório, numa máquina com acesso SSH de root.
#
#   bash deploy/vps/deploy.sh            # host padrão: pedemeia-vps
#   VPS_HOST=outro-host bash deploy/vps/deploy.sh
#   REF=v1.2.0 bash deploy/vps/deploy.sh # publica outra referência do git
#
# O código novo é montado e compilado numa pasta ao lado; a troca de pastas e
# o reinício dos serviços só acontecem depois do build, então o site fica
# fora do ar por poucos segundos. Segredos vivem em /home/pytime/env (fora da
# árvore de código) e não passam por este script — ver docs/deploy-vps.md.
set -euo pipefail

VPS_HOST="${VPS_HOST:-pedemeia-vps}"
REF="${REF:-HEAD}"
COMMIT="$(git rev-parse --short "$REF")"
PACOTE="$(mktemp -t pytime-XXXXXX.tar.gz)"
trap 'rm -f "$PACOTE"' EXIT

if [ -n "$(git status --porcelain -- app engine worker)" ]; then
  echo "aviso: há mudanças não commitadas em app/engine/worker; só $REF ($COMMIT) é publicado." >&2
fi

echo "==> empacotando $COMMIT"
git archive --format=tar.gz -o "$PACOTE" "$REF" app engine worker deploy/vps
scp -q -o BatchMode=yes "$PACOTE" "$VPS_HOST:/root/pytime-src.tar.gz"

echo "==> instalando em $VPS_HOST"
ssh -o BatchMode=yes -o ServerAliveInterval=30 "$VPS_HOST" COMMIT="$COMMIT" bash -s <<'REMOTO'
set -euo pipefail
U=pytime
H=/home/$U
NOVO=$H/pytime.novo

rm -rf "$NOVO"
install -d -o $U -g $U "$NOVO"
tar -xzf /root/pytime-src.tar.gz -C "$NOVO"
rm -f /root/pytime-src.tar.gz
echo "$COMMIT" > "$NOVO/COMMIT"
ln -sfn "$H/env/app.env" "$NOVO/app/.env.production"
chown -R -h $U:$U "$NOVO"

# build com prioridade baixa: a VPS divide CPU com outros sites
su - $U -c "
  set -e
  source ~/.nvm/nvm.sh
  cd ~/pytime.novo/app
  nice -n 15 npm ci --no-audit --no-fund >/dev/null
  nice -n 15 npm run build | tail -5
  ~/venv/bin/pip install --quiet ~/pytime.novo/engine ~/pytime.novo/worker
"

for s in app validador worker; do
  install -m 644 "$NOVO/deploy/vps/pytime-$s.service" /etc/systemd/system/
done
systemctl daemon-reload

rm -rf "$H/pytime.antigo"
[ -d "$H/pytime" ] && mv "$H/pytime" "$H/pytime.antigo"
mv "$NOVO" "$H/pytime"

systemctl restart pytime-app pytime-validador
# o worker só reinicia se já estiver habilitado (ele é ligado no corte)
if systemctl is-enabled --quiet pytime-worker; then
  systemctl restart pytime-worker
fi
sleep 4
systemctl is-active pytime-app pytime-validador
curl -fsS -m 5 http://127.0.0.1:8091/saude; echo
curl -fsS -m 10 -o /dev/null -w "app /login: %{http_code}\n" http://127.0.0.1:3000/login
REMOTO

echo "==> $COMMIT publicado"
