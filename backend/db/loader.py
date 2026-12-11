"""Build ``data/olist.db`` from the Olist CSV files.

Usage::

    python -m backend.db.setup            # download (Kaggle) if needed, then load
    python -m backend.db.loader [--force] # load from data/raw/*.csv
"""

from __future__ import annotations

import csv
import logging
import sqlite3
import sys
import time
from pathlib import Path

from backend.core.config import settings
from backend.db.connection import connect_readwrite

logger = logging.getLogger(__name__)

HERE = Path(__file__).resolve().parent

CSV_TABLES = {
    "olist_customers_dataset.csv": "customers",
    "olist_order_items_dataset.csv": "order_items",
    "olist_order_payments_dataset.csv": "order_payments",
    "olist_order_reviews_dataset.csv": "order_reviews",
    "olist_orders_dataset.csv": "orders",
    "olist_products_dataset.csv": "products",
    "olist_sellers_dataset.csv": "sellers",
    "product_category_name_translation.csv": "product_category_name_translation",
}

# Row counts of the public Kaggle release (olistbr/brazilian-ecommerce, v2).
EXPECTED_ROWS = {
    "orders": 99_441,
    "order_items": 112_650,
    "order_payments": 103_886,
    "order_reviews": 99_224,
    "products": 32_951,
    "sellers": 3_095,
    "customers": 99_441,
}

# Two Portuguese category names have no English translation in the source CSV.
EXTRA_TRANSLATIONS = {
    "pc_gamer": "pc_gamer",
    "portateis_cozinha_e_preparadores_de_alimentos": "portable_kitchen_food_processors",
}

FACT_TABLES = ("fact_orders", "fact_items", "dataset_info")


class DatasetError(RuntimeError):
    pass


def find_csv_dir(candidates: list[Path] | None = None) -> Path:
    for d in candidates or [settings.raw_dir, Path(settings.DATA_DIR)]:
        if all((d / name).exists() for name in CSV_TABLES):
            return d
    raise DatasetError(f"Olist CSV files not found in {settings.raw_dir}. Run `python -m backend.db.setup` or copy the Kaggle CSVs there.")


def _load_csv(conn: sqlite3.Connection, path: Path, table: str) -> int:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        headers = [h.strip() for h in next(reader)]
        cols = ",".join(f'"{h}"' for h in headers)
        sql = f'INSERT OR IGNORE INTO "{table}" ({cols}) VALUES ({",".join("?" * len(headers))})'
        count = 0
        batch: list[list[str | None]] = []
        for row in reader:
            batch.append([v if v != "" else None for v in row])
            if len(batch) >= 10_000:
                conn.executemany(sql, batch)
                count += len(batch)
                batch.clear()
        if batch:
            conn.executemany(sql, batch)
            count += len(batch)
    return count


def build_facts(conn: sqlite3.Connection) -> None:
    """(Re)build the derived analytics tables. Safe to run on an existing database."""
    conn.executemany("INSERT OR IGNORE INTO product_category_name_translation VALUES (?, ?)", EXTRA_TRANSLATIONS.items())
    conn.executescript((HERE / "facts.sql").read_text(encoding="utf-8"))
    row = conn.execute("SELECT MIN(purchase_date), MAX(purchase_date), COUNT(*) FROM fact_orders WHERE status = 'delivered'").fetchone()
    info = {
        "first_order_date": row[0],
        "last_order_date": row[1],
        "delivered_orders": str(row[2]),
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    conn.executemany("INSERT OR REPLACE INTO dataset_info VALUES (?, ?)", info.items())
    conn.commit()


def facts_ready(conn: sqlite3.Connection) -> bool:
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    return all(t in names for t in FACT_TABLES)


def verify(conn: sqlite3.Connection) -> dict[str, int]:
    counts = {t: conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in EXPECTED_ROWS}
    bad = {t: (counts[t], n) for t, n in EXPECTED_ROWS.items() if counts[t] != n}
    if bad:
        raise DatasetError(f"Row counts differ from the public Olist release: {bad}")
    return counts


def load_all(csv_dir: Path | None = None, force: bool = False, db_path: Path | None = None, verify_counts: bool = True) -> Path:
    db_path = Path(db_path or settings.db_path)
    if db_path.exists():
        if not force:
            conn = connect_readwrite(db_path)
            try:
                if not facts_ready(conn):
                    logger.info("Building analytics tables in existing database...")
                    build_facts(conn)
            finally:
                conn.close()
            logger.info("Database already present at %s (use --force to rebuild).", db_path)
            return db_path
        db_path.unlink()
        for suffix in ("-wal", "-shm"):
            Path(str(db_path) + suffix).unlink(missing_ok=True)

    src = csv_dir or find_csv_dir()
    tmp_path = db_path.with_suffix(".building")
    tmp_path.unlink(missing_ok=True)
    conn = sqlite3.connect(tmp_path)
    try:
        conn.executescript((HERE / "schema.sql").read_text(encoding="utf-8"))
        for filename, table in CSV_TABLES.items():
            n = _load_csv(conn, src / filename, table)
            logger.info("Loaded %-35s -> %-34s %8d rows", filename, table, n)
        conn.commit()
        if verify_counts:
            counts = verify(conn)
            logger.info("Row counts verified: %s", counts)
        build_facts(conn)
        conn.execute("VACUUM")
    finally:
        conn.close()
    tmp_path.replace(db_path)
    logger.info("Database ready at %s", db_path)
    return db_path


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    load_all(force="--force" in sys.argv)
