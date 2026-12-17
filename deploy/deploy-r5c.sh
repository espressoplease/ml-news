#!/usr/bin/env bash
# Safe deploy script for mlnews.fyi -> r5c (/home/deploy/apps/ml-news).
# Never overwrites live auth/session/analytics state (arc/hpw, arc/uids, google-oauth.json, analytics.sqlite3).
# Usage:
#   ./deploy/deploy-r5c.sh              # sync code & restart services
#   ./deploy/deploy-r5c.sh --bootstrap  # first-time setup (also seeds initial stories/DB, installs systemd + nginx)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REMOTE="r5c"
DEST="/home/deploy/apps/ml-news"
BOOTSTRAP=0
if [[ "${1:-}" == "--bootstrap" ]]; then
  BOOTSTRAP=1
fi

echo "==> Ensuring $DEST exists on $REMOTE"
ssh "$REMOTE" "mkdir -p '$DEST'"

EXCLUDES=(
  --exclude '.git'
  --exclude '__pycache__'
  --exclude '*.pyc'
  --exclude '.DS_Store'
  --exclude 'arc/hpw'
  --exclude 'arc/uids'
  --exclude 'arc/news/google-oauth.json'
  --exclude 'arc/news/analytics.sqlite3*'
  --exclude 'arc/news/logs/*'
  --exclude 'arc/news/profile/*'
)

if [[ "$BOOTSTRAP" -eq 0 ]]; then
  # On routine code deploys, preserve live production story/backlog/telemetry state
  EXCLUDES+=(
    --exclude 'arc/news/story/*'
    --exclude 'arc/news/backlog*'
    --exclude 'arc/news/inbox/*'
    --exclude 'arc/news/ml/ml.sqlite3*'
    --exclude 'arc/news/ad-clicks'
    --exclude 'arc/news/referrals*'
    --exclude 'arc/news/cohorts*'
  )
fi

echo "==> Syncing $ROOT -> $REMOTE:$DEST (bootstrap=$BOOTSTRAP)"
rsync -az --delete "${EXCLUDES[@]}" "$ROOT/" "$REMOTE:$DEST/"

if [[ "$BOOTSTRAP" -eq 1 ]]; then
  echo "==> Installing systemd units & nginx configs on $REMOTE"
  ssh "$REMOTE" "sudo /usr/bin/tee /etc/systemd/system/ml-news-data.service < '$DEST/deploy/ml-news-data.service' >/dev/null \
    && sudo /usr/bin/tee /etc/systemd/system/ml-news.service < '$DEST/deploy/ml-news.service' >/dev/null \
    && sudo /usr/bin/tee /etc/nginx/snippets/ml-news-seo.conf < '$DEST/deploy/nginx-mlnews-seo.conf' >/dev/null \
    && sudo /usr/bin/tee /etc/nginx/sites-available/mlnews.fyi < '$DEST/deploy/nginx-mlnews.fyi.conf' >/dev/null \
    && sudo /bin/ln -sf /etc/nginx/sites-available/mlnews.fyi /etc/nginx/sites-enabled/mlnews.fyi \
    && sudo /usr/bin/systemctl daemon-reload \
    && sudo /usr/bin/systemctl enable --now ml-news-data ml-news \
    && sudo /usr/sbin/nginx -t && sudo /usr/bin/systemctl reload nginx"
  echo "==> Bootstrap complete! Once DNS resolves to 178.156.150.201, run:"
  echo "    ssh $REMOTE \"sudo /usr/bin/certbot --nginx -d mlnews.fyi -d www.mlnews.fyi --redirect --non-interactive --agree-tos -m hi@mlnews.fyi\""
else
  echo "==> Restarting ml-news-data and ml-news on $REMOTE"
  ssh "$REMOTE" "sudo /usr/bin/tee /etc/nginx/snippets/ml-news-seo.conf < '$DEST/deploy/nginx-mlnews-seo.conf' >/dev/null \
    && sudo /usr/sbin/nginx -t && sudo /usr/bin/systemctl reload nginx \
    && sudo /usr/bin/systemctl restart ml-news-data ml-news"
fi

echo "==> Verifying loopback health on $REMOTE"
ssh "$REMOTE" "sleep 3 && curl -fsS http://127.0.0.1:8768/ml-health && echo '' && curl -fsS -I http://127.0.0.1:8082/ | head -n 5"
