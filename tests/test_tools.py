"""Tool correctness on the synthetic dataset (expected values worked out by hand in conftest)."""

from __future__ import annotations

import pytest
from conftest import EXPECTED as E

from backend.tools.common import ToolError
from backend.tools.registry import run_tool


def one(tool, **args):
    return run_tool(tool, args).rows


def test_totals_count_each_order_once():
    row = one("get_order_trends", metrics=["revenue", "orders", "aov", "customers"], group_by="none")[0]
    assert row == {"revenue": E["revenue"], "orders": E["orders"], "aov": E["aov"], "customers": E["customers"]}


def test_cancelled_orders_are_excluded():
    rows = one("get_order_trends", metrics=["revenue"], group_by="month", from_date="2017-02-01", to_date="2017-02-28")
    assert rows == [{"period": "2017-02", "revenue": 160.0}]


def test_to_date_includes_the_whole_last_day():
    row = one("get_order_trends", metrics=["revenue", "orders"], group_by="none", from_date="2017-01-01", to_date="2017-01-31")[0]
    assert row["revenue"] == E["jan_2017_revenue"]
    assert row["orders"] == E["jan_2017_orders"]


def test_category_filter_counts_only_matching_items():
    row = one("get_order_trends", metrics=["revenue", "orders"], group_by="none", categories=["health_beauty"])[0]
    assert row["revenue"] == E["health_beauty_revenue"]
    assert row["orders"] == E["health_beauty_orders"]


def test_category_ranking_and_reviews_not_multiplied():
    rows = {r["category"]: r for r in one("get_product_category_performance", limit=10)}
    assert rows["health_beauty"]["revenue"] == E["health_beauty_revenue"]
    assert rows["health_beauty"]["avg_review"] == E["health_beauty_review"]
    assert rows["computers_accessories"]["revenue"] == E["computers_revenue"]
    assert rows["pc_gamer"]["revenue"] == E["pc_gamer_revenue"]
    assert rows["pc_gamer"]["items"] == E["pc_gamer_items"]
    assert "uncategorized" in rows
    assert sum(r["revenue_share"] for r in rows.values()) == pytest.approx(100.0, abs=0.05)


def test_sort_order_and_limit_respected():
    rows = one("get_product_category_performance", sort_by="revenue", sort_order="asc", limit=2)
    assert [r["category"] for r in rows] == ["uncategorized", "computers_accessories"]


def test_delivery_definitions():
    row = one("get_order_trends", metrics=["on_time_rate", "late_rate", "avg_days_late"], group_by="none")[0]
    assert row["on_time_rate"] == E["on_time_rate"]
    assert row["late_rate"] == E["late_rate"]
    assert row["avg_days_late"] == E["avg_days_late"]


def test_reviews_are_order_level_and_distribution_uses_review_rows():
    row = one("get_customer_review_analysis", group_by="overall")[0]
    assert row["avg_review"] == E["avg_review"]
    assert row["reviews"] == E["reviewed_orders"]
    dist = {r["score"]: r for r in one("get_customer_review_analysis", group_by="score")}
    assert sum(r["reviews"] for r in dist.values()) == E["review_rows"]
    assert dist[5]["share"] == 50.0


def test_payments_by_type():
    rows = {r["payment_type"]: r for r in one("get_payment_breakdown")}
    assert sum(r["total_value"] for r in rows.values()) == E["payments_total"]
    assert rows["credit card"]["total_value"] == E["credit_card_value"]
    assert rows["credit card"]["value_share"] == pytest.approx(100 * 329 / 638, abs=0.01)


def test_seller_and_state_rankings():
    sellers = {r["seller_id"]: r for r in one("get_seller_performance", limit=5)}
    assert sellers["s1"]["revenue"] == E["s1_revenue"] and sellers["s1"]["orders"] == E["s1_orders"]
    assert sellers["s1"]["seller_state"] == "SP"
    only_rj = one("get_seller_performance", seller_state="RJ")
    assert [r["seller_id"] for r in only_rj] == ["s2"]
    states = {r["state"]: r for r in one("get_state_performance")}
    assert states["SP"]["revenue"] == E["sp_revenue"]


def test_retention():
    row = one("get_customer_retention")[0]
    assert row["customers"] == E["customers"]
    assert row["repeat_customers"] == E["repeat_customers"]
    assert row["repeat_rate"] == 25.0


def test_compare_periods_decomposition():
    res = run_tool("compare_periods", {"a_from": "2017-01-01", "a_to": "2017-01-31", "b_from": "2017-02-01", "b_to": "2017-02-28"})
    assert res.summary["a"]["revenue"] == 350.0 and res.summary["b"]["revenue"] == 160.0
    assert res.summary["change"] == -190.0
    changes = {r["category"]: r["change"] for r in res.rows}
    assert changes["health_beauty"] == -300.0 and changes["pc_gamer"] == 160.0


def test_metadata():
    row = one("get_dataset_metadata")[0]
    assert row["delivered_orders"] == 5 and row["first_order_date"] == "2017-01-05" and row["last_order_date"] == "2018-03-01"


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("get_order_trends", {"metrics": ["profit"]}),
        ("get_order_trends", {"group_by": "decade"}),
        ("get_product_category_performance", {"sort_by": "revenue; DROP TABLE orders"}),
        ("get_product_category_performance", {"limit": "abc"}),
        ("get_seller_performance", {"state": "XX"}),
        ("get_order_trends", {"from_date": "2017-13-01"}),
        ("get_order_trends", {"from_date": "2018-01-01", "to_date": "2017-01-01"}),
        ("analyze_relationship", {"x": "review_score", "y": "review_score"}),
        ("compare_periods", {"a_from": "2017-01-01"}),
        ("no_such_tool", {}),
    ],
)
def test_invalid_arguments_are_rejected_cleanly(tool, args):
    with pytest.raises(ToolError):
        run_tool(tool, args)


def test_limit_is_clamped_and_category_names_are_bound_parameters():
    assert len(one("get_product_category_performance", limit=-5)) == 1
    assert one("get_order_trends", metrics=["revenue"], group_by="none", categories=["x' OR '1'='1"]) == []


def test_sql_and_definitions_are_returned():
    res = run_tool("get_order_trends", {"metrics": ["revenue"], "group_by": "month"})
    assert "fact_orders" in res.sql and "?" not in res.sql.split("WHERE")[0]
    assert "freight excluded" in res.definitions["revenue"]


def test_ranking_share_uses_the_whole_selection_as_denominator():
    # health_beauty has 300 of 580 revenue; dropping small categories with min_orders must not inflate its share.
    rows = one("get_product_category_performance", min_orders=2)
    hb = next(r for r in rows if r["category"] == "health_beauty")
    assert hb["revenue_share"] == pytest.approx(100 * 300 / 580, abs=0.01)


def test_several_states_filter():
    row = one("get_order_trends", metrics=["revenue"], group_by="none", states=["SP", "MG"])[0]
    assert row["revenue"] == E["sp_revenue"] + 160.0
    ranked = one("get_state_performance", states=["SP", "RJ"])
    assert {r["state"] for r in ranked} == {"SP", "RJ"}


def test_order_status_counts_every_order():
    rows = {r["status"]: r for r in one("get_order_status")}
    assert rows["delivered"]["orders"] == 5 and rows["canceled"]["orders"] == 1
    assert rows["canceled"]["share"] == pytest.approx(100 / 6, abs=0.01)


def test_late_orders_metric():
    row = one("get_order_trends", metrics=["late_orders", "late_rate"], group_by="none")[0]
    assert row["late_orders"] == 1 and row["late_rate"] == E["late_rate"]


def test_retention_with_no_customers_returns_no_rows():
    assert one("get_customer_retention", from_date="2016-01-01", to_date="2016-12-31") == []


def test_compare_periods_non_additive_metric_has_no_contribution():
    res = run_tool(
        "compare_periods",
        {"metric": "avg_review", "by": "none", "a_from": "2017-01-01", "a_to": "2017-01-31", "b_from": "2017-02-01", "b_to": "2017-03-31"},
    )
    assert res.summary["a"]["avg_review"] == 3.5 and res.summary["additive"] is False
    assert any("differ in length" in n for n in res.notes)


def test_compare_periods_rejects_reversed_period():
    with pytest.raises(ToolError):
        run_tool("compare_periods", {"a_from": "2017-02-01", "a_to": "2017-01-01", "b_from": "2017-03-01", "b_to": "2017-03-31"})


def test_exclude_categories_and_value_thresholds():
    row = one("get_order_trends", metrics=["revenue"], group_by="none", exclude_categories=["health_beauty"])[0]
    assert row["revenue"] == E["revenue"] - E["health_beauty_revenue"]
    rows = one("get_product_category_performance", min_value=100)
    assert {r["category"] for r in rows} == {"health_beauty", "pc_gamer"}
    rows = one("get_product_category_performance", sort_by="revenue", max_value=100)
    assert all(r["revenue"] <= 100 for r in rows) and rows


def test_reviews_split_by_delivery_status():
    rows = {r["delivery"]: r for r in one("get_customer_review_analysis", group_by="delivery_status")}
    # late: o2 (reviews 1 and 3 -> 2.0); on time: o1 (5), o4 (4), o6 (5)
    assert rows["Late"]["avg_review"] == 2.0 and rows["On time"]["avg_review"] == pytest.approx(14 / 3, abs=0.01)


def test_region_grouping_and_status_by_month():
    rows = one("get_state_performance", level="customer_region")
    assert rows[0]["region"] == "Southeast" and rows[0]["revenue"] == E["revenue"]
    months = {r["period"]: r for r in one("get_order_status", group_by="month")}
    assert months["2017-02"]["canceled"] == 1 and months["2017-02"]["orders"] == 2


def test_query_results_are_cached_per_database_file():
    from backend.tools import common

    common.clear_result_cache()
    sql = "SELECT COUNT(*) AS n FROM fact_orders"
    rows, _ = common.run(sql, [])
    calls = []
    real = common._run_uncached
    common._run_uncached = lambda *a: calls.append(a) or real(*a)
    try:
        again, _ = common.run(sql, [])
        assert again == rows and not calls  # served from memory
        again[0]["n"] = -1  # callers get copies
        assert common.run(sql, [])[0] == rows
        common.run(sql + " WHERE 1 = 1", [])
        assert len(calls) == 1  # different SQL runs for real
    finally:
        common._run_uncached = real
        common.clear_result_cache()
