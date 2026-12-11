#!/bin/sh
# Build the database on first start if it is missing, then run the server.
set -e

if [ ! -f /app/data/olist.db ]; then
  echo "No database found at /app/data/olist.db. Building it now..."
  if ! python -m backend.db.setup; then
    echo ""
    echo "Could not build the database. Either:"
    echo "  - put the nine Olist CSV files in ./data/raw on the host (mounted at /app/data/raw), or"
    echo "  - pass Kaggle credentials: KAGGLE_USERNAME and KAGGLE_KEY."
    exit 1
  fi
fi

exec "$@"
