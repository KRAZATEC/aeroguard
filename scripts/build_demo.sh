#!/bin/sh
set -eu
pip install -r backend/requirements.txt
python scripts/fetch_model.py
npm --prefix frontend ci --no-audit --no-fund
VITE_PUBLIC_DEMO=true npm --prefix frontend run build
