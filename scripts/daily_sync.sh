#!/bin/bash
# ============================================================
# mama.stream Daily Kworb Sync Runner
# Run every day at 15:30 UTC via crontab
# ============================================================

set -e

# Change directory to project root
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

echo "============================================================"
echo "[$(date -u)] Starting mama.stream automated Kworb sync..."
echo "============================================================"

# Ensure virtualenv is active if exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# 1. Run Ultimate Scraper for active catalog
python -m scraper.ultimate_scraper --limit 150 --workers 6

# 2. Reconcile internal database
python -c "from scraper.storage import StorageEngine; from scraper.track_count_updater import TrackCountUpdater; from scraper.kworb_scraper import KworbScraper; TrackCountUpdater(StorageEngine(), KworbScraper()).reconcile_from_db()"

echo "============================================================"
echo "[$(date -u)] Daily sync complete successfully!"
echo "============================================================"
