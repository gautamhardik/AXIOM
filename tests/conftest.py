"""Test setup.

Most tests run against a tiny synthetic Olist dataset (written below) whose
expected figures are worked out by hand in ``EXPECTED``. It deliberately
contains the traps that break naive SQL: multi-item orders, split payments,
two reviews on one order, a review id shared by two orders, a cancelled order,
an order at 23:30 on the last day of a month, a delivered order with no
delivery date, and a category with no English translation.

Tests marked ``realdata`` use the full database at ``data/olist.db`` and are
skipped when it is absent.
"""

from __future__ import annotations

import csv
import os
import tempfile
from pathlib import Path

import pytest

TMP = Path(tempfile.mkdtemp(prefix="axiom-test-"))
os.environ["DATA_DIR"] = str(TMP)
os.environ["AGENT_MODE"] = "offline"
os.environ["RATE_LIMIT_PER_MINUTE"] = "0"
os.environ["WARM_UP"] = "false"
for key in ("NVIDIA_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY", "LLM_BASE_URL"):
    os.environ.pop(key, None)

REPO = Path(__file__).resolve().parents[1]
REAL_DB = REPO / "data" / "olist.db"

H = {
    "customers": ["customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"],
    "orders": [
        "order_id",
        "customer_id",
        "order_status",
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ],
    "items": ["order_id", "order_item_id", "product_id", "seller_id", "shipping_limit_date", "price", "freight_value"],
    "payments": ["order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"],
    "reviews": [
        "review_id",
        "order_id",
        "review_score",
        "review_comment_title",
        "review_comment_message",
        "review_creation_date",
        "review_answer_timestamp",
    ],
    "products": [
        "product_id",
        "product_category_name",
        "product_name_lenght",
        "product_description_lenght",
        "product_photos_qty",
        "product_weight_g",
        "product_length_cm",
        "product_height_cm",
        "product_width_cm",
    ],
    "sellers": ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"],
    "translation": ["product_category_name", "product_category_name_english"],
}

DATA = {
    "olist_customers_dataset.csv": (
        "customers",
        [
            ["c1", "u1", "01000", "sao paulo", "SP"],
            ["c2", "u2", "01001", "sao paulo", "SP"],
            ["c3", "u3", "20000", "rio de janeiro", "RJ"],
            ["c4", "u4", "30000", "belo horizonte", "MG"],
            ["c5", "u5", "20001", "niteroi", "RJ"],
            ["c6", "u1", "01000", "sao paulo", "SP"],
        ],
    ),
    "olist_orders_dataset.csv": (
        "orders",
        [
            ["o1", "c1", "delivered", "2017-01-05 10:00:00", "", "", "2017-01-10 15:00:00", "2017-01-15 00:00:00"],
            ["o2", "c2", "delivered", "2017-01-31 23:30:00", "", "", "2017-02-20 09:00:00", "2017-02-10 00:00:00"],
            ["o3", "c3", "canceled", "2017-02-02 08:00:00", "", "", "", "2017-02-20 00:00:00"],
            ["o4", "c4", "delivered", "2017-02-15 12:00:00", "", "", "2017-02-18 12:00:00", "2017-03-01 00:00:00"],
            ["o5", "c5", "delivered", "2018-03-01 12:00:00", "", "", "", "2018-03-20 00:00:00"],
            ["o6", "c6", "delivered", "2017-03-10 09:00:00", "", "", "2017-03-12 09:00:00", "2017-03-20 00:00:00"],
        ],
    ),
    "olist_order_items_dataset.csv": (
        "items",
        [
            ["o1", "1", "p1", "s1", "", "100.00", "10.00"],
            ["o1", "2", "p2", "s2", "", "50.00", "5.00"],
            ["o2", "1", "p1", "s1", "", "200.00", "20.00"],
            ["o3", "1", "p2", "s2", "", "999.00", "9.00"],
            ["o4", "1", "p3", "s3", "", "80.00", "8.00"],
            ["o4", "2", "p3", "s3", "", "80.00", "8.00"],
            ["o5", "1", "p4", "s1", "", "40.00", "4.00"],
            ["o6", "1", "p2", "s1", "", "30.00", "3.00"],
        ],
    ),
    "olist_order_payments_dataset.csv": (
        "payments",
        [
            ["o1", "1", "credit_card", "2", "120.00"],
            ["o1", "2", "voucher", "1", "45.00"],
            ["o2", "1", "boleto", "1", "220.00"],
            ["o3", "1", "credit_card", "1", "1008.00"],
            ["o4", "1", "credit_card", "1", "176.00"],
            ["o5", "1", "debit_card", "1", "44.00"],
            ["o6", "1", "credit_card", "1", "33.00"],
        ],
    ),
    "olist_order_reviews_dataset.csv": (
        "reviews",
        [
            ["r1", "o1", "5", "", "", "2017-01-11", ""],
            ["r5", "o1", "5", "", "", "2017-01-11", ""],
            ["r2", "o2", "1", "", "", "2017-02-21", ""],
            ["r3", "o2", "3", "", "", "2017-02-22", ""],
            ["r4", "o4", "4", "", "", "2017-02-19", ""],
            ["r5", "o6", "5", "", "", "2017-03-13", ""],
        ],
    ),
    "olist_products_dataset.csv": (
        "products",
        [
            ["p1", "beleza_saude", "", "", "", "", "", "", ""],
            ["p2", "informatica_acessorios", "", "", "", "", "", "", ""],
            ["p3", "pc_gamer", "", "", "", "", "", "", ""],
            ["p4", "", "", "", "", "", "", "", ""],
        ],
    ),
    "olist_sellers_dataset.csv": (
        "sellers",
        [
            ["s1", "01000", "sao paulo", "SP"],
            ["s2", "20000", "rio de janeiro", "RJ"],
            ["s3", "30000", "belo horizonte", "MG"],
        ],
    ),
    "product_category_name_translation.csv": (
        "translation",
        [
            ["beleza_saude", "health_beauty"],
            ["informatica_acessorios", "computers_accessories"],
        ],
    ),
}

# Hand-computed from DATA (delivered orders only: o1, o2, o4, o5, o6).
EXPECTED = {
    "orders": 5,
    "revenue": 580.0,
    "aov": 116.0,
    "customers": 4,
    "repeat_customers": 1,
    "jan_2017_revenue": 350.0,
    "jan_2017_orders": 2,
    "health_beauty_revenue": 300.0,
    "health_beauty_orders": 2,
    "health_beauty_review": 3.5,
    "computers_revenue": 80.0,
    "pc_gamer_revenue": 160.0,
    "pc_gamer_items": 2,
    "on_time_rate": 75.0,
    "late_rate": 25.0,
    "avg_days_late": 10.0,
    "avg_review": 4.0,
    "reviewed_orders": 4,
    "review_rows": 6,
    "payments_total": 638.0,
    "credit_card_value": 329.0,
    "s1_revenue": 370.0,
    "s1_orders": 4,
    "sp_revenue": 380.0,
}


def write_csvs(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for filename, (kind, rows) in DATA.items():
        with (folder / filename).open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(H[kind])
            w.writerows(rows)
    return folder


def _build_synthetic() -> None:
    from backend.core.config import settings
    from backend.db.loader import load_all

    load_all(write_csvs(TMP / "raw"), force=True, db_path=settings.db_path, verify_counts=False)


_build_synthetic()


@pytest.fixture(autouse=True)
def _clear_caches():
    from backend.engine import parser

    parser.dataset_bounds.cache_clear()
    parser.known_categories.cache_clear()
    yield


@pytest.fixture
def real_db(monkeypatch):
    if not REAL_DB.exists():
        pytest.skip("full Olist database not built (run `python -m backend.db.setup`)")
    from backend.core.config import settings
    from backend.engine import parser

    monkeypatch.setattr(settings, "DATA_DIR", REPO / "data")
    parser.dataset_bounds.cache_clear()
    parser.known_categories.cache_clear()
    yield REAL_DB
    parser.dataset_bounds.cache_clear()
    parser.known_categories.cache_clear()


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from backend.main import app

    with TestClient(app) as c:
        yield c


WS = {"X-Workspace-Id": "test-workspace-000001"}
