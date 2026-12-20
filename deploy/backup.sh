#!/bin/bash
# Nightly copy of the library, keeping the last 14 days.
set -euo pipefail
mkdir -p /opt/gw-backups
sqlite3 /opt/golf-watch/data/golfwatch.db ".backup /opt/gw-backups/golfwatch-$(date +%F).db"
ls -1t /opt/gw-backups/golfwatch-*.db | tail -n +15 | xargs -r rm -f
