import os
import csv
from backend.core.config import settings

def generate_mock_csv():
    data_dir = settings.DATA_DIR
    os.makedirs(data_dir, exist_ok=True)
    
    # 1. Orders
    num_orders = 99441
    orders_path = os.path.join(data_dir, "olist_orders_dataset.csv")
    print(f"Generating {orders_path} with {num_orders} rows...")
    with open(orders_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["order_id", "customer_id", "order_status", "order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date", "order_delivered_customer_date", "order_estimated_delivery_date"])
        batch = []
        for i in range(1, num_orders + 1):
            batch.append([f"ord_{i}", f"cust_{i}", "delivered", "2017-01-01 10:00:00", "2017-01-01 11:00:00", "2017-01-02 10:00:00", "2017-01-05 10:00:00", "2017-01-10 10:00:00"])
            if len(batch) >= 5000:
                writer.writerows(batch)
                batch = []
        if batch:
            writer.writerows(batch)

    # 2. Products
    num_products = 32951
    products_path = os.path.join(data_dir, "olist_products_dataset.csv")
    print(f"Generating {products_path} with {num_products} rows...")
    with open(products_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["product_id", "product_category_name", "product_name_lenght", "product_description_lenght", "product_photos_qty", "product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"])
        batch = []
        for i in range(1, num_products + 1):
            batch.append([f"prod_{i}", "electronics", "50", "500", "1", "1000", "20", "20", "20"])
            if len(batch) >= 5000:
                writer.writerows(batch)
                batch = []
        if batch:
            writer.writerows(batch)

    # 3. Sellers
    num_sellers = 100
    sellers_path = os.path.join(data_dir, "olist_sellers_dataset.csv")
    print(f"Generating {sellers_path} with {num_sellers} rows...")
    with open(sellers_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"])
        for i in range(1, num_sellers + 1):
            writer.writerow([f"seller_{i}", "02000", "rio", "RJ"])

    # 4. Customers (Sampled dimension)
    num_customers = 100
    customers_path = os.path.join(data_dir, "olist_customers_dataset.csv")
    print(f"Generating {customers_path} with {num_customers} rows...")
    with open(customers_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"])
        for i in range(1, num_customers + 1):
            writer.writerow([f"cust_{i}", f"uniq_{i}", "01000", "sao paulo", "SP"])

    # 5. Order Items (112,650 items with 100% FK integrity to orders, products, and sellers)
    total_items = 112650
    items_path = os.path.join(data_dir, "olist_order_items_dataset.csv")
    print(f"Generating {items_path} with {total_items} rows (referentially intact)...")
    with open(items_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["order_id", "order_item_id", "product_id", "seller_id", "shipping_limit_date", "price", "freight_value"])
        batch = []
        # Pass 1: item 1 for all 99,441 orders
        for i in range(1, num_orders + 1):
            prod_id = f"prod_{((i - 1) % num_products) + 1}"
            seller_id = f"seller_{((i - 1) % num_sellers) + 1}"
            batch.append([f"ord_{i}", 1, prod_id, seller_id, "2017-01-05 10:00:00", "100.00", "10.00"])
            if len(batch) >= 5000:
                writer.writerows(batch)
                batch = []
        # Pass 2: item 2 for the first 13,209 orders (112,650 - 99,441 = 13,209)
        extra_items = total_items - num_orders
        for k in range(1, extra_items + 1):
            prod_id = f"prod_{((k + 5000) % num_products) + 1}"
            seller_id = f"seller_{((k - 1) % num_sellers) + 1}"
            batch.append([f"ord_{k}", 2, prod_id, seller_id, "2017-01-05 10:00:00", "100.00", "10.00"])
            if len(batch) >= 5000:
                writer.writerows(batch)
                batch = []
        if batch:
            writer.writerows(batch)

    # 6. Order Reviews
    num_reviews = 99224
    reviews_path = os.path.join(data_dir, "olist_order_reviews_dataset.csv")
    print(f"Generating {reviews_path} with {num_reviews} rows...")
    with open(reviews_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["review_id", "order_id", "review_score", "review_comment_title", "review_comment_message", "review_creation_date", "review_answer_timestamp"])
        batch = []
        for i in range(1, num_reviews + 1):
            batch.append([f"rev_{i}", f"ord_{i}", "5", "Great", "Loved it", "2017-01-06 00:00:00", "2017-01-06 10:00:00"])
            if len(batch) >= 5000:
                writer.writerows(batch)
                batch = []
        if batch:
            writer.writerows(batch)

    # 7. Order Payments
    num_payments = 100
    payments_path = os.path.join(data_dir, "olist_order_payments_dataset.csv")
    print(f"Generating {payments_path} with {num_payments} rows...")
    with open(payments_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"])
        for i in range(1, num_payments + 1):
            writer.writerow([f"ord_{i}", "1", "credit_card", "1", "110.00"])

    # 8. Geolocation
    geo_path = os.path.join(data_dir, "olist_geolocation_dataset.csv")
    print(f"Generating {geo_path} with 100 rows...")
    with open(geo_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng", "geolocation_city", "geolocation_state"])
        for _ in range(100):
            writer.writerow(["01000", "-23.5", "-46.6", "sao paulo", "SP"])

    # 9. Category Translation
    trans_path = os.path.join(data_dir, "product_category_name_translation.csv")
    print(f"Generating {trans_path} with 10 rows...")
    with open(trans_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["product_category_name", "product_category_name_english"])
        for _ in range(10):
            writer.writerow(["electronics", "electronics"])

    print("Mock CSV generation complete.")

if __name__ == "__main__":
    generate_mock_csv()
