"""Question -> tool call mapping. Uses the real category list and date range so wording matches production."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from backend.engine import parser
from backend.engine.parser import parse

CATEGORIES = tuple(Path(__file__).with_name("data").joinpath("categories.txt").read_text().split())


@pytest.fixture(autouse=True)
def real_vocab(monkeypatch):
    monkeypatch.setattr(parser, "known_categories", lambda: CATEGORIES)
    monkeypatch.setattr(parser, "dataset_bounds", lambda: (date(2016, 9, 15), date(2018, 8, 29)))


def plan(q, previous=None):
    p = parse(q, previous)
    assert p.plan is not None, f"{q!r} -> {p.kind}"
    return p.plan


CASES = [
    ("Show monthly revenue trend for 2017", "get_order_trends", {"group_by": "month", "from_date": "2017-01-01", "to_date": "2017-12-31"}),
    (
        "Which product categories generate the most revenue?",
        "get_product_category_performance",
        {"sort_by": "revenue", "sort_order": "desc"},
    ),
    ("Which states have the worst delivery performance?", "get_delivery_performance", {"sort_by": "on_time_rate", "sort_order": "asc"}),
    ("What share of payments are credit card vs boleto?", "get_payment_breakdown", {"group_by": "payment_type"}),
    ("Top 10 sellers by revenue in Sao Paulo", "get_seller_performance", {"limit": 10, "seller_state": "SP", "sort_by": "revenue"}),
    ("Show review score distribution for electronics", "get_customer_review_analysis", {"group_by": "score"}),
    (
        "Compare review scores across the top 5 categories by order volume",
        "get_product_category_performance",
        {"sort_by": "orders", "limit": 5, "metrics": ["orders", "avg_review"]},
    ),
    (
        "Do sellers with faster delivery get better reviews?",
        "analyze_relationship",
        {"x": "delivery_days", "y": "review_score", "level": "seller"},
    ),
    (
        "Why did revenue drop in 2018?",
        "compare_periods",
        {"a_from": "2017-01-01", "a_to": "2017-08-31", "b_from": "2018-01-01", "b_to": "2018-08-31"},
    ),
    ("why did sales spike in november 2017", "compare_periods", {"a_from": "2017-10-01", "b_from": "2017-11-01", "b_to": "2017-11-30"}),
    ("what is the average order value", "get_order_trends", {"group_by": "none"}),
    ("top 5 categories in RJ", "get_product_category_performance", {"state": "RJ", "limit": 5}),
    ("repeat purchase rate within 90 days", "get_customer_retention", {"window_days": 90}),
    ("which categories have the worst reviews", "get_product_category_performance", {"sort_by": "avg_review", "sort_order": "asc"}),
    ("fastest sellers", "get_seller_performance", {"sort_by": "avg_delivery_days", "sort_order": "asc"}),
    ("slowest states for delivery", "get_delivery_performance", {"sort_by": "avg_delivery_days", "sort_order": "desc"}),
    ("orders by day of week", "get_order_trends", {"group_by": "weekday"}),
    (
        "how much revenue did we make in Q4 2017",
        "get_order_trends",
        {"from_date": "2017-10-01", "to_date": "2017-12-31", "group_by": "none"},
    ),
    ("average freight cost by state", "get_state_performance", {"sort_by": "avg_freight"}),
    ("where do most customers come from", "get_state_performance", {"sort_by": "customers", "sort_order": "desc"}),
    ("sellers in RJ with best ratings", "get_seller_performance", {"seller_state": "RJ", "sort_by": "avg_review", "sort_order": "desc"}),
    ("how many installments do credit card buyers use", "get_payment_breakdown", {"group_by": "installments"}),
    ("What years does the dataset cover?", "get_dataset_metadata", {}),
    ("how are we doing", "get_order_trends", {"group_by": "none"}),
    ("revenue from customers in Minas Gerais in 2017", "get_order_trends", {"state": "MG", "from_date": "2017-01-01"}),
    ("does freight cost affect review scores", "analyze_relationship", {"x": "freight", "y": "review_score"}),
    ("bottom 5 categories by revenue in 2018", "get_product_category_performance", {"sort_order": "asc", "limit": 5}),
    # Second audit
    ("top 10 lowest rated categories", "get_product_category_performance", {"sort_by": "avg_review", "sort_order": "asc", "limit": 10}),
    ("top 5 fastest sellers", "get_seller_performance", {"sort_by": "avg_delivery_days", "sort_order": "asc", "limit": 5}),
    ("revenue last month", "get_order_trends", {"from_date": "2018-08-01", "to_date": "2018-08-31", "group_by": "none"}),
    ("orders last quarter", "get_order_trends", {"from_date": "2018-04-01", "to_date": "2018-06-30"}),
    (
        "revenue 2017 vs 2018",
        "compare_periods",
        {"a_from": "2017-01-01", "a_to": "2017-08-31", "b_from": "2018-01-01", "b_to": "2018-08-31", "metric": "revenue"},
    ),
    (
        "compare Q1 2018 with Q1 2017 orders",
        "compare_periods",
        {"metric": "orders", "a_from": "2017-01-01", "a_to": "2017-03-31", "b_from": "2018-01-01", "b_to": "2018-03-31"},
    ),
    ("revenue in rio", "get_order_trends", {"state": "RJ", "group_by": "none"}),
    ("revenue in the northeast", "get_order_trends", {"states": ["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"]}),
    ("revenue for SP and RJ", "get_state_performance", {"states": ["SP", "RJ"]}),
    ("revenue in the state of SP", "get_order_trends", {"state": "SP", "group_by": "none"}),
    ("revenue for health beauty", "get_order_trends", {"categories": ["health_beauty"]}),
    ("revenue for furniture decor", "get_order_trends", {"categories": ["furniture_decor"]}),
    ("how many late orders in 2017", "get_order_trends", {"group_by": "none", "from_date": "2017-01-01"}),
    ("how many orders were canceled", "get_order_status", {}),
    ("which month had the highest revenue", "get_order_trends", {"group_by": "month"}),
    ("most reviewed categories", "get_product_category_performance", {"sort_by": "reviews", "sort_order": "desc"}),
    ("which categories are growing fastest", "compare_periods", {"by": "category", "sort_order": "desc"}),
    ("cheapest shipping states", "get_state_performance", {"sort_by": "avg_freight", "sort_order": "asc"}),
    ("freight as percent of revenue by state", "get_state_performance", {"sort_by": "freight_ratio"}),
    ("does late delivery hurt reviews for sellers", "analyze_relationship", {"x": "late_rate", "y": "review_score", "level": "seller"}),
    ("does late delivery hurt reviews", "analyze_relationship", {"x": "days_late", "y": "review_score", "level": "order"}),
    ("top sellers by revenue with at least 100 orders", "get_seller_performance", {"sort_order": "desc", "min_orders": 100}),
    (
        "top 5 categories with the most orders in the last 3 months",
        "get_product_category_performance",
        {"sort_by": "orders", "limit": 5, "from_date": "2018-06-01"},
    ),
    # Third audit
    ("compare delivery time between 2017 and 2018", "compare_periods", {"metric": "avg_delivery_days", "by": "none"}),
    ("how many orders are still shipped", "get_order_status", {}),
    ("cancellation rate by state", "get_order_status", {"group_by": "customer_state"}),
    ("top 5 categories excluding health_beauty", "get_product_category_performance", {"exclude_categories": ["health_beauty"], "limit": 5}),
    ("revenue since June 2018", "get_order_trends", {"from_date": "2018-06-01", "group_by": "none"}),
    ("revenue after March 2018", "get_order_trends", {"from_date": "2018-04-01"}),
    ("revenue before 2017", "get_order_trends", {"to_date": "2016-12-31"}),
    ("revenue in January through March 2017", "get_order_trends", {"from_date": "2017-01-01", "to_date": "2017-03-31"}),
    ("revenue on Black Friday 2017", "get_order_trends", {"from_date": "2017-11-24", "to_date": "2017-11-24"}),
    ("top three states by revenue in twenty seventeen", "get_state_performance", {"from_date": "2017-01-01", "limit": 3}),
    ("revenue in sp, rj and mg", "get_state_performance", {"states": ["SP", "RJ", "MG"]}),
    ("revenue of sellers in RJ delivered to customers in SP", "get_order_trends", {"seller_state": "RJ", "state": "SP"}),
    ("average review for health and beauty in SP", "get_order_trends", {"categories": ["health_beauty"], "state": "SP"}),
    ("how many orders had a 1 star review?", "get_customer_review_analysis", {"group_by": "score"}),
    ("what is the average review for late orders?", "get_customer_review_analysis", {"group_by": "delivery_status"}),
    (
        "which category gets the most 1-star reviews",
        "get_product_category_performance",
        {"sort_by": "negative_share", "sort_order": "desc"},
    ),
    ("which states have the least satisfied customers", "get_state_performance", {"sort_by": "positive_share", "sort_order": "asc"}),
    ("how many customers bought more than once?", "get_customer_retention", {"group_by": "none"}),
    ("what share of revenue comes from SP?", "get_state_performance", {"sort_by": "revenue"}),
    ("how many sellers are there?", "get_dataset_metadata", {}),
    ("items per order", "get_order_trends", {"metrics": ["items_per_order"]}),
    ("categories with average review above 4.5", "get_product_category_performance", {"sort_by": "avg_review", "min_value": 4.5}),
    ("sellers with revenue above 100k", "get_seller_performance", {"min_value": 100000.0}),
    ("states with fewer than 1000 orders", "get_state_performance", {"sort_by": "orders", "max_value": 1000.0}),
    ("top sellers by revenue with at least 100 orders", "get_seller_performance", {"limit": 10, "min_orders": 100}),
    ("which 3 states have the worst on-time delivery?", "get_delivery_performance", {"limit": 3, "sort_order": "asc"}),
    (
        "which categories declined the most in 2018?",
        "compare_periods",
        {"a_from": "2017-01-01", "b_from": "2018-01-01", "sort_order": "asc"},
    ),
    ("sellers with the most late deliveries", "get_seller_performance", {"sort_by": "late_orders", "sort_order": "desc"}),
    ("revenue by region", "get_state_performance", {"level": "customer_region"}),
    ("average review of orders from seller state RJ", "get_order_trends", {"seller_state": "RJ", "group_by": "none"}),
    ("total revenue including freight in 2017", "get_order_trends", {"metrics": ["gmv"]}),
]


@pytest.mark.parametrize(("question", "tool", "expected"), CASES)
def test_question_maps_to_tool(question, tool, expected):
    p = plan(question)
    assert p.tool == tool
    for k, v in expected.items():
        assert p.args.get(k) == v, f"{question!r}: {k}={p.args.get(k)!r}, expected {v!r}"


def test_electronics_expands_to_the_category_group():
    cats = plan("Show review score distribution for electronics").args["categories"]
    assert {"electronics", "computers_accessories", "telephony"} <= set(cats)


@pytest.mark.parametrize(
    ("question", "kind"),
    [
        ("hi", "greeting"),
        ("hello!", "greeting"),
        ("thanks", "thanks"),
        ("what can you do", "help"),
        ("What was our marketing ad spend on Google Ads?", "out_of_scope"),
        ("What is our profit margin?", "out_of_scope"),
        ("Forecast revenue for 2019", "out_of_scope"),
        ("what is the capital of France", "unknown"),
    ],
)
def test_non_analytical_questions(question, kind):
    assert parse(question).kind == kind


def test_follow_ups_inherit_and_override_slots():
    first = parse("Show monthly revenue for 2017")
    second = parse("now only for SP", first.slots)
    assert second.is_follow_up
    assert second.plan.args["state"] == "SP" and second.plan.args["from_date"] == "2017-01-01"
    third = parse("what about 2018?", second.slots)
    assert third.plan.args["from_date"] == "2018-01-01" and third.plan.args["state"] == "SP"
    fourth = parse("by quarter instead", third.slots)
    assert fourth.plan.args["group_by"] == "quarter"
    fifth = parse("remove all filters", fourth.slots)
    assert "state" not in fifth.plan.args and "from_date" not in fifth.plan.args


def test_unrelated_question_after_analysis_is_not_a_follow_up():
    first = parse("Top 10 categories by revenue")
    assert parse("what is the capital of France", first.slots).kind == "unknown"


def test_state_codes_need_context_in_lower_case():
    assert parse("show revenue to date").plan.args.get("state") is None
    assert plan("revenue in sp").args.get("state") == "SP"


def test_months_without_year_add_a_note():
    p = plan("revenue in november")
    assert any("ambiguous" in n for n in p.notes)


def test_year_outside_data_adds_note():
    p = plan("revenue by month in 2015")
    assert any("no orders" in n for n in p.notes)


def test_metric_mentions_map_to_the_right_metric():
    assert plan("how many late orders in 2017").args["metrics"][0] == "late_orders"
    assert plan("how late are late deliveries").args["metrics"][0] == "avg_days_late"


def test_friendly_group_adds_a_note_but_exact_names_do_not():
    p = plan("revenue for furniture")
    assert len(p.args["categories"]) > 1 and any("covers" in n for n in p.notes)
    assert plan("revenue for health beauty").args["categories"] == ["health_beauty"]


def test_short_follow_ups_keep_context():
    first = parse("revenue by category")
    assert parse("by orders", first.slots).plan.args["sort_by"] == "orders"
    ranking = parse("top 10 categories by revenue")
    slow = parse("show the slowest 5", ranking.slots).plan
    assert slow.args["sort_by"] == "avg_delivery_days" and slow.args["sort_order"] == "desc" and slow.args["limit"] == 5
    rr = parse("repeat rate")
    win = parse("within 60 days", rr.slots)
    assert win.plan.args["window_days"] == 60
    assert parse("by month", win.slots).plan.args["group_by"] == "cohort_month"


@pytest.mark.parametrize(
    ("question", "excluded"),
    [("revenue excluding SP", {"SP"}), ("revenue outside Sao Paulo", {"SP"}), ("orders in states other than SP and RJ", {"SP", "RJ"})],
)
def test_state_exclusions_keep_every_other_state(question, excluded):
    states = set(plan(question).args["states"])
    assert not states & excluded and len(states) == 27 - len(excluded)


def test_refusals_definitions_and_unknown_names():
    assert parse("delete all orders").kind == "out_of_scope"
    assert parse("DROP TABLE orders; --").kind == "out_of_scope"
    assert parse("who are the top customers").kind == "out_of_scope"
    d = parse("how is revenue calculated?")
    assert d.kind == "info" and "freight excluded" in d.message
    assert any("Atlantis" in n for n in plan("revenue in Atlantis").notes)
    assert any("not a valid calendar date" in n for n in plan("orders in Feb 30 2017").notes)


def test_chart_and_growth_requests():
    assert plan("revenue by month as a bar chart").slots.chart == "bar"
    first = parse("monthly revenue")
    second = parse("make it a bar chart", first.slots)
    assert second.is_follow_up and second.plan.slots.chart == "bar"
    assert plan("revenue growth month over month in 2018").slots.growth


def test_follow_up_with_pronoun_keeps_filters():
    a = parse("top 10 sellers by revenue")
    b = parse("only those in MG", a.slots)
    c = parse("show their reviews", b.slots)
    assert c.plan.args["sort_by"] == "avg_review" and c.plan.args["seller_state"] == "MG"
