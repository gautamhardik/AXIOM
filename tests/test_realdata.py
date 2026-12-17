"""Checks against the full Olist database (skipped if data/olist.db is missing).

Reference values are computed here directly from the raw CSV tables with
independent SQL, not from the derived fact tables the tools use.
"""

from __future__ import annotations

import sqlite3

import pytest

from backend.engine.parser import parse
from backend.engine.present import present
from backend.tools.registry import run_tool

pytestmark = pytest.mark.realdata


def ref(db, sql, *params):
    with sqlite3.connect(db) as c:
        return c.execute(sql, params).fetchone()


def test_raw_row_counts(real_db):
    assert ref(real_db, "SELECT COUNT(*) FROM orders")[0] == 99_441
    assert ref(real_db, "SELECT COUNT(*) FROM order_items")[0] == 112_650


def test_revenue_orders_payments_match_raw_tables(real_db):
    rev, orders = ref(
        real_db,
        """SELECT SUM(i.price), COUNT(DISTINCT o.order_id) FROM orders o
                                  JOIN order_items i ON i.order_id = o.order_id WHERE o.order_status = 'delivered'""",
    )
    pay = ref(
        real_db,
        """SELECT SUM(p.payment_value) FROM order_payments p
                          JOIN orders o ON o.order_id = p.order_id WHERE o.order_status = 'delivered'""",
    )[0]
    row = run_tool("get_order_trends", {"metrics": ["revenue", "orders", "payment_value"], "group_by": "none"}).rows[0]
    assert row["revenue"] == pytest.approx(rev, abs=0.01)
    assert row["orders"] == orders == 96_478
    assert row["payment_value"] == pytest.approx(pay, abs=0.01)


def test_december_2017_includes_the_31st(real_db):
    rev = ref(
        real_db,
        """SELECT SUM(i.price) FROM orders o JOIN order_items i ON i.order_id = o.order_id
                          WHERE o.order_status = 'delivered' AND o.order_purchase_timestamp >= '2017-12-01'
                          AND o.order_purchase_timestamp < '2018-01-01'""",
    )[0]
    row = run_tool(
        "get_order_trends", {"metrics": ["revenue"], "group_by": "none", "from_date": "2017-12-01", "to_date": "2017-12-31"}
    ).rows[0]
    assert row["revenue"] == pytest.approx(rev, abs=0.01) == pytest.approx(726_033.19, abs=0.01)


def test_category_revenue_in_rj_matches_reference(real_db):
    rev = ref(
        real_db,
        """SELECT SUM(i.price) FROM orders o JOIN order_items i ON i.order_id = o.order_id
                          JOIN customers c ON c.customer_id = o.customer_id JOIN products p ON p.product_id = i.product_id
                          WHERE o.order_status = 'delivered' AND c.customer_state = 'RJ' AND p.product_category_name = 'relogios_presentes'""",
    )[0]
    rows = run_tool("get_product_category_performance", {"state": "RJ", "limit": 3}).rows
    watches = next(r for r in rows if r["category"] == "watches_gifts")
    assert watches["revenue"] == pytest.approx(rev, abs=0.01)


def test_average_review_is_per_order(real_db):
    avg = ref(
        real_db,
        """SELECT AVG(s) FROM (SELECT AVG(r.review_score) s FROM order_reviews r
                          JOIN orders o ON o.order_id = r.order_id WHERE o.order_status = 'delivered' GROUP BY r.order_id)""",
    )[0]
    row = run_tool("get_customer_review_analysis", {"group_by": "overall"}).rows[0]
    assert row["avg_review"] == pytest.approx(avg, abs=0.005)


def test_customers_are_unique_people(real_db):
    n = ref(
        real_db,
        """SELECT COUNT(DISTINCT c.customer_unique_id) FROM orders o
                        JOIN customers c ON c.customer_id = o.customer_id WHERE o.order_status = 'delivered'""",
    )[0]
    assert run_tool("get_order_trends", {"metrics": ["customers"], "group_by": "none"}).rows[0]["customers"] == n


def answer(q):
    p = parse(q).plan
    return p, present(p, run_tool(p.tool, p.args), q)


def test_regressions_from_the_original_audit(real_db):
    p, pres = answer("Do sellers with faster delivery get better reviews?")
    assert pres.facts["stats"]["spearman_rho"] < -0.3 and pres.facts["stats"]["spearman_p"] < 0.001
    p, pres = answer("fastest sellers")
    rows = run_tool(p.tool, p.args).rows
    assert rows[0]["avg_delivery_days"] < 8 and rows[0]["orders"] >= 30
    p, pres = answer("Compare review scores across the top 5 categories by order volume")
    assert "R$" not in pres.answer.split(":")[1].split(" across")[0]  # orders are not money
    p, pres = answer("revenue by quarter")
    assert "1264277" not in pres.answer and "Q3 2018 is incomplete" in " ".join(pres.notes)
    p, pres = answer("Why did revenue drop in 2018?")
    assert pres.answer.startswith("Revenue did **not** drop.")
