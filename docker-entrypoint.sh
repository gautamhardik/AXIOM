#!/bin/sh
# Build the database on first start if it is missing, then run the server.
set -e

DATA_DIR="${DATA_DIR:-/app/data}"
DB_FILE="$DATA_DIR/${DB_FILENAME:-olist.db}"

if [ ! -w "$DATA_DIR" ]; then
  echo "The data folder $DATA_DIR is not writable by this container (uid $(id -u))."
  echo "On the host run: mkdir -p data && sudo chown $(id -u):$(id -g) data"
  exit 1
fi

if [ ! -f "$DB_FILE" ]; then
  echo "No database found at $DB_FILE. Building it now..."
  if ! python -m backend.db.setup; then
    echo ""
    echo "Could not build the database (the error is printed above). If the CSV files are missing, either:"
    echo "  - put the nine Olist CSV files in ./data/raw on the host (mounted at /app/data/raw), or"
    echo "  - pass Kaggle credentials: KAGGLE_USERNAME and KAGGLE_KEY."
    exit 1
  fi
fi

exec "$@"
