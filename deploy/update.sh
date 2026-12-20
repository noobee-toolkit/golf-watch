#!/bin/bash
# Pulls the latest Golf Watch from GitHub and restarts what changed. Run every 10 minutes by golfwatch-update.timer.
set -euo pipefail
cd /opt/golf-watch
export GIT_SSH_COMMAND="ssh -i /opt/gw-keys/deploy -o StrictHostKeyChecking=accept-new"
before=$(git rev-parse HEAD)
git fetch -q origin main && git reset -q --hard origin/main
after=$(git rev-parse HEAD)
mkdir -p data
if [ ! -f data/golfwatch.db ] && [ -f deploy/seed/golfwatch.db ]; then cp deploy/seed/golfwatch.db data/golfwatch.db; fi
if [ "$before" != "$after" ] || ! docker compose -f deploy/docker-compose.cloud.yml ps --status running | grep -q app; then
  docker compose -f deploy/docker-compose.cloud.yml up -d --build --remove-orphans
  docker image prune -f >/dev/null
fi
