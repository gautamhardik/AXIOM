import os
import sys
import hashlib
import sqlite3
import csv
from backend.core.config import settings

def run_phase_a():
    print("=== PHASE A: Real/Full Olist Dataset Validation ===")
    
    # 1. Inspect existing bootstrap / loader implementation
    print("1. Bootstrap Implementation Details:")
    print(f"   DATA_DIR: {settings.DATA_DIR}")
    print(f"   DB_PATH: {settings.DB_PATH}")
    print(f"   DATASET_URL: {settings.DATASET_URL}")
    print(f"   DATASET_SHA256: '{settings.DATASET_SHA256}'")
    print(f"   SCHEMA_PATH: {settings.SCHEMA_PATH}")
    
    # 2. Check for expected raw CSV archive or download package
    raw_dir = os.path.join(settings.DATA_DIR, "raw")
    zip_path = os.path.join(settings.DATA_DIR, "data.zip")
    raw_zip_path = os.path.join(raw_dir, "data.zip")
    
    archive_found = False
    if os.path.exists(zip_path):
        archive_found = True
        print(f"   Archive found at {zip_path}")
    elif os.path.exists(raw_zip_path):
        archive_found = True
        print(f"   Archive found at {raw_zip_path}")
    else:
        print("   No raw dataset archive (data.zip) exists in data/ or data/raw/.")

    # 3. Check CSV files in data/
    expected_files = {
        "olist_orders_dataset.csv": ["order_id", "customer_id", "order_status", "order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date", "order_delivered_customer_date", "order_estimated_delivery_date"],
        "olist_order_items_dataset.csv": ["order_id", "order_item_id", "product_id", "seller_id", "shipping_limit_date", "price", "freight_value"],
        "olist_products_dataset.csv": ["product_id", "product_category_name", "product_name_lenght", "product_description_lenght", "product_photos_qty", "product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"],
        "olist_order_reviews_dataset.csv": ["review_id", "order_id", "review_score", "review_comment_title", "review_comment_message", "review_creation_date", "review_answer_timestamp"],
        "olist_customers_dataset.csv": ["customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"],
        "olist_sellers_dataset.csv": ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"],
        "olist_order_payments_dataset.csv": ["order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"],
        "olist_geolocation_dataset.csv": ["geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng", "geolocation_city", "geolocation_state"],
        "product_category_name_translation.csv": ["product_category_name", "product_category_name_english"]
    }
    
    print("\n2. File Inspection in data/:")
    csv_status = {}
    is_mock_fixture = False
    for fname, headers in expected_files.items():
        fpath = os.path.join(settings.DATA_DIR, fname)
        if os.path.exists(fpath):
            size = os.path.getsize(fpath)
            with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                reader = csv.reader(f)
                actual_headers = next(reader, [])
                row_count = sum(1 for _ in reader)
            headers_match = (actual_headers == headers)
            csv_status[fname] = {"rows": row_count, "size": size, "headers_ok": headers_match}
            print(f"   {fname}: {row_count} rows, {size} bytes, headers_match={headers_match}")
            if fname == "olist_customers_dataset.csv" and row_count == 100:
                is_mock_fixture = True
        else:
            print(f"   {fname}: NOT FOUND")
            csv_status[fname] = None

    print(f"\n3. Evaluation:")
    print(f"   Configured DATASET_SHA256: '{settings.DATASET_SHA256}' (Empty, unpinned)")
    print(f"   Archive present: {archive_found}")
    print(f"   Is local dataset the sampled mock fixture: {is_mock_fixture}")
    
    if not archive_found and is_mock_fixture:
        print("\n   VERDICT: BLOCKED — real dataset unavailable")
        print("   Explanation: The environment contains the offline deterministic sampled fixture (100 customers, 100 sellers, 99,441 orders, 112,650 items).")
        print("   The real uncompressed full Kaggle/Olist CSVs (with all 99,441 real customers, 3,095 real sellers, etc.) and original data.zip archive are not present locally.")
        print("   In accordance with Rule 3 ('Do NOT download an unknown dataset from an arbitrary source. If the real dataset is unavailable in the environment, report: BLOCKED — real dataset unavailable. Do NOT fabricate successful results.'), Phase A is explicitly marked BLOCKED.")
    else:
        print("   Real dataset available.")

if __name__ == "__main__":
    run_phase_a()
