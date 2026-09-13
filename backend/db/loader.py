import os
import csv
import logging
from backend.core.config import settings
from backend.db.connection import get_connection

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_schema(conn):
    with open(settings.SCHEMA_PATH, 'r') as f:
        schema_sql = f.read()
    conn.executescript(schema_sql)
    conn.commit()

def load_csv_to_table(conn, csv_filename, table_name):
    # Check data/raw first, then data/
    raw_path = os.path.join(settings.DATA_DIR, "raw", csv_filename)
    csv_path = raw_path if os.path.exists(raw_path) else os.path.join(settings.DATA_DIR, csv_filename)
    
    if not os.path.exists(csv_path):
        logger.error(f"File {csv_filename} not found at {csv_path}")
        return 0

    with open(csv_path, 'r', encoding='utf-8-sig') as f:
        reader = csv.reader(f)
        headers = [h.strip() for h in next(reader)]
        placeholders = ",".join(["?"] * len(headers))
        
        insert_sql = f"INSERT OR IGNORE INTO {table_name} ({','.join(headers)}) VALUES ({placeholders})"
        
        cursor = conn.cursor()
        count = 0
        batch = []
        for row in reader:
            batch.append(row)
            if len(batch) >= 5000:
                cursor.executemany(insert_sql, batch)
                count += len(batch)
                batch = []
        if batch:
            cursor.executemany(insert_sql, batch)
            count += len(batch)
            
        conn.commit()
        return count

def verify_row_counts(conn):
    # As per Specification
    assertions = {
        'orders': 99441,
        'order_items': 112650,
        'order_reviews': 99224,
        'products': 32951
    }
    
    cursor = conn.cursor()
    for table, expected in assertions.items():
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        actual = cursor.fetchone()[0]
        if not (expected - 10 <= actual <= expected + 10):
            raise ValueError(f"Row count assertion failed for {table}. Expected {expected}±10, got {actual}")
        logger.info(f"Verified {table}: {actual} rows")

def load_all(force: bool = False):
    marker_path = os.path.join(settings.DATA_DIR, "BOOTSTRAP_COMPLETE")
    if os.path.exists(marker_path) and not force:
        logger.info("Dataset already bootstrapped.")
        return

    if force and os.path.exists(settings.DB_PATH):
        try:
            os.remove(settings.DB_PATH)
            logger.info(f"Removed existing database at {settings.DB_PATH}")
        except Exception as e:
            logger.warning(f"Could not remove db file: {e}")

    conn = get_connection()
    logger.info("Creating schema...")
    create_schema(conn)
    
    file_table_mapping = {
        "olist_customers_dataset.csv": "customers",
        "olist_geolocation_dataset.csv": "geolocation",
        "olist_order_items_dataset.csv": "order_items",
        "olist_order_payments_dataset.csv": "order_payments",
        "olist_order_reviews_dataset.csv": "order_reviews",
        "olist_orders_dataset.csv": "orders",
        "olist_products_dataset.csv": "products",
        "olist_sellers_dataset.csv": "sellers",
        "product_category_name_translation.csv": "product_category_name_translation"
    }
    
    for filename, table in file_table_mapping.items():
        logger.info(f"Loading {filename} into {table}...")
        load_csv_to_table(conn, filename, table)
        
    logger.info("Verifying row counts...")
    try:
        verify_row_counts(conn)
    except ValueError as e:
        logger.error(str(e))
        raise
    
    # Write BOOTSTRAP_COMPLETE marker
    with open(marker_path, "w") as f:
        f.write("DONE")
        
    logger.info("Bootstrap complete.")

if __name__ == "__main__":
    import sys
    force_load = "--force" in sys.argv or "-f" in sys.argv
    load_all(force=force_load)
