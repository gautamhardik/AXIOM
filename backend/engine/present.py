"""Turn a tool result into what the user sees: narrative, KPI tiles, chart spec, table.

Every sentence here is computed from the result rows; nothing is hard-coded.
"""

from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field
from typing import Any

from backend.engine.fmt import entity_name, fmt, fmt_key, label, pretty_category, unit
from backend.engine.parser import Plan, dataset_bounds, pretty_period, states_phrase
from backend.tools.common import ToolResult
from backend.tools.metrics import ADDITIVE, METRICS

SPARSE_FRACTION = 0.1  # periods with < 10% of the median order count are treated as sparse


@dataclass
class Presentation:
    answer: str
    kpis: list[dict[str, Any]] = field(default_factory=list)
    chart: dict[str, Any] | None = None
    table: dict[str, Any] | None = None
    notes: list[str] = field(default_factory=list)
    facts: dict[str, Any] = field(default_factory=dict)  # grounded numbers for the LLM narrator
    empty: bool = False  # nothing matched; the answer is an explanation, not a result


def _has_comparison_totals(plan: Plan, result: ToolResult) -> bool:
    if plan.kind != "comparison":
        return False
    m = result.summary.get("metric")
    return bool(result.summary.get("a", {}).get(m) or result.summary.get("b", {}).get(m))


def _all_zero_kpi(plan: Plan, result: ToolResult) -> bool:
    """A single summary row where every number is empty or zero means no orders matched (e.g. a year outside the data)."""
    if plan.kind != "kpi" or len(result.rows) != 1:
        return False
    nums = [v for v in result.rows[0].values() if isinstance(v, (int, float)) and not isinstance(v, bool)]
    empties = [v for v in result.rows[0].values() if v is None]
    return all(v == 0 for v in nums) and bool(nums or empties)


def present(plan: Plan, result: ToolResult, question: str) -> Presentation:
    if (not result.rows and not _has_comparison_totals(plan, result)) or _all_zero_kpi(plan, result):
        return Presentation(
            answer=_empty_message(plan),
            notes=list(dict.fromkeys(plan.notes + result.notes)),
            empty=True,
        )
    kind = plan.kind
    fn = {
        "kpi": _kpi,
        "timeseries": _timeseries,
        "ranking": _ranking,
        "distribution": _distribution,
        "share": _share,
        "relationship": _relationship,
        "comparison": _comparison,
        "metadata": _metadata,
        "status": _status,
    }[kind]
    p: Presentation = fn(plan, result, question)
    p.table = p.table or (build_table(result.rows, plan) if result.rows else None)
    _apply_chart_request(plan, p)
    p.notes = list(dict.fromkeys(plan.notes + result.notes + p.notes))
    return p


def _empty_message(plan: Plan) -> str:
    first, last = dataset_bounds()
    s = plan.slots
    bits = []
    if s.from_date:
        bits.append(f"the period {s.period_label or s.from_date}")
    if s.state:
        bits.append(f"customers in {s.state}")
    if s.states:
        bits.append(f"customers {states_phrase(s)}")
    if s.seller_state:
        bits.append(f"sellers in {s.seller_state}")
    if s.category_label:
        bits.append(f"the {s.category_label} category")
    scope = ", ".join(bits) or "this question"
    return (
        f"No delivered orders match {scope}. The data covers {first:%d %b %Y} to {last:%d %b %Y}; "
        "try widening the date range or removing a filter."
    )


def _apply_chart_request(plan: Plan, p: Presentation) -> None:
    want = plan.slots.chart
    if not want or not p.chart:
        return
    current = p.chart.get("type")
    if want in {"bar", "line"} and current in {"bar", "line"}:
        p.chart["type"] = want
    elif want == "bar" and current == "hbar":
        pass  # rankings are already bars
    elif want == "pie" and current in {"bar", "hbar"} and len(p.chart.get("labels") or []) <= 8 and len(p.chart.get("series") or []) == 1:
        p.chart["type"] = "doughnut"
    elif want != current and not (want == "pie" and current == "doughnut"):
        p.notes.append(f"A {want} chart doesn't suit this result, so the usual chart is shown.")


# ----------------------------------------------------------------- table


def build_table(rows: list[dict[str, Any]], plan: Plan) -> dict[str, Any]:
    keys = [k for k in rows[0].keys() if not k.startswith("_")]
    if plan.kind == "relationship":
        keys = [k for k in ["label", "x", "y"] if k in rows[0]]
    cols = []
    for k in keys:
        u = unit(k)
        lbl = label(k)
        if plan.kind == "relationship" and k in {"x", "y"}:
            lbl = plan.slots.rel_x if k == "x" else plan.slots.rel_y
            lbl = {
                "delivery_days": "Delivery days",
                "days_late": "Days late",
                "review_score": "Review score",
                "freight": "Freight (R$)",
                "order_value": "Order value (R$)",
                "items": "Items",
                "on_time_rate": "On-time %",
                "orders": "Orders",
                "revenue": "Revenue (R$)",
                "late_rate": "Late %",
            }.get(lbl, lbl)
        if plan.kind == "comparison" and k in {"period_a", "period_b", "change"}:
            mu = METRICS[plan.args.get("metric", "revenue")].unit
            u = mu
            labels = plan.meta.get("labels", {})
            lbl = {"period_a": labels.get("a", "Before"), "period_b": labels.get("b", "After"), "change": "Change"}[k]
        cols.append({"key": k, "label": lbl, "unit": u})
    return {"columns": cols, "rows": rows[:500], "total_rows": len(rows)}


# ----------------------------------------------------------------- KPI


def _kpi_tile(key: str, value: Any, hint: str | None = None) -> dict[str, Any]:
    return {"key": key, "label": label(key), "value": value, "unit": unit(key), "display": fmt_key(key, value, short=True), "hint": hint}


def _kpi(plan: Plan, result: ToolResult, question: str) -> Presentation:
    row = result.rows[0]
    if plan.tool == "get_customer_retention":
        return _retention(plan, result)
    metrics = [k for k in row if k in METRICS]
    tiles = [_kpi_tile(k, row[k], METRICS[k].definition) for k in metrics]
    first, last = dataset_bounds()
    period = plan.slots.period_label or f"{first:%b %Y} – {last:%b %Y}"
    scope = _scope_phrase(plan)
    lead = metrics[0]
    if plan.slots.intent == "overview":
        parts = [
            f"**Revenue** {fmt_key('revenue', row.get('revenue'))}",
            f"**orders** {fmt_key('orders', row.get('orders'))}",
            f"**average order value** {fmt_key('aov', row.get('aov'))}",
            f"**customers** {fmt_key('customers', row.get('customers'))}",
        ]
        answer = (
            f"Here is the business at a glance {_for_period(period)}{scope}: " + ", ".join(parts) + ". "
            f"Customers rated orders **{fmt_key('avg_review', row.get('avg_review'))}** on average, and "
            f"**{fmt_key('on_time_rate', row.get('on_time_rate'))}** of deliveries arrived on or before the estimated date."
        )
    else:
        verb = "were" if METRICS[lead].unit == "count" else "was"
        answer = f"**{label(lead)}** {verb} **{fmt_key(lead, row[lead])}** {_for_period(period)}{scope}."
        if lead == "review_rate" and re.search(r"without|unreviewed|no reviews?|not review", question.lower()) and row[lead] is not None:
            answer = f"**{100 - row[lead]:.1f}%** of delivered orders have no review {_for_period(period)}{scope} ({row[lead]:.1f}% do)."
        extras = [f"{label(k).lower()} {fmt_key(k, row[k])}" for k in metrics[1:] if row.get(k) is not None]
        if extras:
            answer += " For context: " + ", ".join(extras) + "."
        answer += f"\n\n*{METRICS[lead].definition}.*"
    return Presentation(answer=answer, kpis=tiles, facts={"period": period, **row})


def _for_period(label_: str) -> str:
    return label_ if re.match(r"(since|after|before|up to) ", label_) else f"for {label_}"


def _retention(plan: Plan, result: ToolResult) -> Presentation:
    row = result.rows[0]
    if not row.get("customers"):
        return Presentation(answer=_empty_message(plan), empty=True)
    row = {**row, "repeat_customers": row.get("repeat_customers") or 0, "repeat_rate": row.get("repeat_rate") or 0.0}
    tiles = [
        _kpi_tile("customers", row["customers"]),
        _kpi_tile("repeat_customers", row["repeat_customers"]),
        _kpi_tile("repeat_rate", row["repeat_rate"]),
    ]
    answer = (
        f"Of **{row['customers']:,}** customer{'s' if row['customers'] != 1 else ''} with a delivered order, **{row['repeat_customers']:,}** "
        f"(**{row['repeat_rate']:.1f}%**) came back for at least one more delivered order."
    )
    w = result.summary.get("window_days")
    if w and row.get("repeat_within_window_rate") is not None:
        tiles.append(
            {
                "key": "repeat_within_window_rate",
                "label": f"Repeat within {w} days",
                "value": row["repeat_within_window_rate"],
                "unit": "pct",
                "display": fmt(row["repeat_within_window_rate"], "pct"),
                "hint": None,
            }
        )
        answer += f" **{row['repeat_within_window_rate']:.1f}%** placed their second order within {w} days of the first."
    opc = row.get("orders_per_customer")
    if opc is not None:
        lead_in = "Repeat buying is rare in this selection: o" if (row["repeat_rate"] < 10 and row["customers"] >= 100) else "O"
        answer += f" {lead_in}n average a customer placed {opc:.2f} delivered orders."
    notes = []
    if w:
        notes.append(f"Customers whose first order came less than {w} days before the end of the data had less time to return.")
    return Presentation(answer=answer, kpis=tiles, facts=row, notes=notes)


def _scope_phrase(plan: Plan) -> str:
    s = plan.slots
    bits = []
    if s.category_label:
        bits.append(f"in {s.category_label}")
    if s.state:
        bits.append(f"for customers in {s.state}")
    if s.states:
        bits.append(f"for customers {states_phrase(s)}")
    if s.seller_state:
        bits.append(f"for sellers in {s.seller_state}")
    return (" " + " ".join(bits)) if bits else ""


# ----------------------------------------------------------------- time series


def _timeseries(plan: Plan, result: ToolResult, question: str) -> Presentation:
    key = result.summary.get("group_key") or "period"
    rows = [{**r, key: pretty_period(r[key])} if key in {"period", "cohort"} else r for r in result.rows]
    shown = [m for m in (plan.meta.get("show") or plan.args.get("metrics", [])) if m in rows[0]]
    if plan.tool == "get_customer_retention":
        shown = ["repeat_rate"]
    lead = shown[0]
    support = "orders" if "orders" in rows[0] else None
    labels = [str(r[key]) for r in rows]

    # Sparse / partial periods
    sparse: set[str] = set()
    raw_labels = [str(r[key]) for r in result.rows]
    if support and key == "period" and len(rows) >= 3:
        med = statistics.median([r[support] or 0 for r in rows])
        sparse = {str(r[key]) for r in rows if (r[support] or 0) < SPARSE_FRACTION * med}
    elif key == "period" and len(rows) >= 3 and plan.slots.dimension in {"month", "quarter", "year", "week", "day"}:
        sparse = _known_sparse(labels)
    if key == "period":
        sparse |= _known_sparse(labels)
    partial = _partial_label(raw_labels, plan.slots.dimension)
    partial = pretty_period(partial) if partial else None
    valid = [r for r in rows if str(r[key]) not in sparse and str(r[key]) != partial and r.get(lead) is not None]
    if not valid:
        valid = [r for r in rows if r.get(lead) is not None]

    u = METRICS[lead].unit if lead in METRICS else unit(lead)
    peak = max(valid, key=lambda r: r[lead])
    low = min(valid, key=lambda r: r[lead])
    total_line = ""
    if lead in ADDITIVE:
        total = sum(r[lead] or 0 for r in rows)
        total_line = f"Total over the period: **{fmt(total, u)}**. "
    is_cyclic = key in {"weekday", "hour"}
    what = label(lead).lower()
    lines = []
    if is_cyclic:
        at = "at" if key == "hour" else "on"
        hi, lo = ("most", "fewest") if u == "count" else ("highest", "lowest")
        h = "h" if key == "hour" else ""
        lines.append(
            f"The {hi} {what} come {at} **{peak[key]}{h}** ({fmt(peak[lead], u)}) "
            f"and the {lo} {at} **{low[key]}{h}** ({fmt(low[lead], u)})."
            if u == "count"
            else f"{label(lead)} is {hi} {at} **{peak[key]}{h}** ({fmt(peak[lead], u)}) and {lo} {at} **{low[key]}{h}** ({fmt(low[lead], u)})."
        )
    elif len(valid) < 2:
        listing = ", ".join(f"{r[key]} {fmt(r[lead], u)}" for r in rows if r.get(lead) is not None)
        lines.append(f"{total_line}{label(lead)} by {_grain_word(plan)}: {listing}.")
    else:
        first_v, last_v = valid[0], valid[-1]
        change = _pct(first_v[lead], last_v[lead])
        trend = ""
        if change is not None and len(valid) >= 3:
            direction = "rose" if change > 0 else "fell"
            trend = (
                f" Between {first_v[key]} and {last_v[key]}, {what} {direction} "
                f"from {fmt(first_v[lead], u)} to {fmt(last_v[lead], u)} ({change:+.0f}%)."
            )
        lines.append(
            f"{total_line}{label(lead)} peaked in **{peak[key]}** at **{fmt(peak[lead], u)}**; "
            f"the lowest {_grain_word(plan)} was {low[key]} ({fmt(low[lead], u)}).{trend}"
        )
    if len(shown) > 1 and len(valid) >= 2:
        m2 = shown[1]
        u2 = METRICS[m2].unit if m2 in METRICS else unit(m2)
        v2 = [r for r in valid if r.get(m2) is not None]
        if v2:
            p2 = max(v2, key=lambda r: r[m2])
            l2 = min(v2, key=lambda r: r[m2])
            lines.append(f"{label(m2)} ranged from {fmt(l2[m2], u2)} ({l2[key]}) to {fmt(p2[m2], u2)} ({p2[key]}).")
            if len(v2) >= 6:
                from backend.tools.stats import pearson

                r = pearson([x[lead] for x in v2], [x[m2] for x in v2])
                if r == r and abs(r) >= 0.3:
                    lines.append(
                        f"Across {_grain_word(plan)}s the two move {'together' if r > 0 else 'in opposite directions'} "
                        f"(r = {r:.2f}, {len(v2)} periods); with this few points that is descriptive only."
                    )
    if plan.slots.growth and not is_cyclic and len(rows) >= 2:
        ch_key = f"{lead}_change_pct"
        prev = None
        for r in rows:
            r[ch_key] = round(_pct(prev, r.get(lead)), 1) if prev not in (None, 0) and r.get(lead) is not None else None
            prev = r.get(lead)
        moves = [r for r in rows if r.get(ch_key) is not None and str(r[key]) not in sparse and str(r[key]) != partial]
        if moves:
            up = max(moves, key=lambda r: r[ch_key])
            down = min(moves, key=lambda r: r[ch_key])
            last_move = moves[-1]
            lines.append(
                f"Period-over-period change: the largest rise was **{up[key]}** ({up[ch_key]:+.1f}%), the largest fall "
                f"{down[key]} ({down[ch_key]:+.1f}%); the latest full period, {last_move[key]}, changed {last_move[ch_key]:+.1f}%."
            )
    notes = []
    if sparse:
        few = sorted(sparse)
        shown_few = ", ".join(few) if len(few) <= 6 else f"{len(few)} of them, e.g. {', '.join(few[:3])}"
        notes.append(f"Periods with very few orders ({shown_few}) are shown but left out of peak and trend statements.")
    if partial:
        notes.append(f"{partial} is incomplete in the data, so it is left out of peak and trend statements.")

    chart = {
        "type": "bar" if is_cyclic or len(rows) <= 3 else "line",
        "labels": labels,
        "x_label": label(key),
        "series": [
            {
                "key": m,
                "label": label(m),
                "unit": METRICS[m].unit if m in METRICS else unit(m),
                "data": [r.get(m) for r in rows],
                "axis": "y" if i == 0 else "y2",
            }
            for i, m in enumerate(shown[:2])
        ],
        "highlight": [labels.index(str(peak[key]))],
        "zoom": len(rows) >= 24,
    }
    if len(shown) > 1 and (METRICS.get(shown[0]) and METRICS.get(shown[1]) and METRICS[shown[0]].unit == METRICS[shown[1]].unit):
        chart["series"][1]["axis"] = "y"
    kpis = []
    if total_line:
        kpis.append(
            {
                "key": lead,
                "label": f"Total {what}",
                "value": sum(r[lead] or 0 for r in rows),
                "unit": u,
                "display": fmt(sum(r[lead] or 0 for r in rows), u, short=True),
                "hint": None,
            }
        )
    kpis.append(
        {
            "key": lead,
            "label": f"{'Highest' if len(valid) < 2 else 'Peak'} · {peak[key]}",
            "value": peak[lead],
            "unit": u,
            "display": fmt(peak[lead], u, short=True),
            "hint": None,
        }
    )
    if not is_cyclic and len(valid) >= 2:
        ch = _pct(valid[0][lead], valid[-1][lead])
        if ch is not None:
            kpis.append(
                {
                    "key": "change",
                    "label": f"{valid[0][key]} → {valid[-1][key]}",
                    "value": ch,
                    "unit": "pct_signed",
                    "display": f"{ch:+.0f}%",
                    "hint": None,
                }
            )
    table = build_table(rows, plan) if plan.slots.growth else None
    return Presentation(
        answer=" ".join(lines),
        kpis=kpis,
        chart=chart,
        table=table,
        notes=notes,
        facts={"peak": peak, "low": low, "first": valid[0], "last": valid[-1], "periods": len(rows)},
    )


def _known_sparse(labels: list[str]) -> set[str]:
    """2016 holds only a few hundred orders, so its periods never count as peaks or trend end points."""
    first, _ = dataset_bounds()
    if first.year != 2016:
        return set()
    return {lbl for lbl in labels if lbl.endswith("2016") or lbl.startswith("2016")}


def _partial_label(labels: list[str], dim: str | None) -> str | None:
    _, last = dataset_bounds()
    if not labels:
        return None
    lab = labels[-1]
    if dim == "year" and lab == str(last.year) and last.month < 12:
        return lab
    if dim == "quarter" and lab == f"{last.year}-Q{(last.month + 2) // 3}" and last.month % 3 != 0:
        return lab
    return None


def _grain_word(plan: Plan) -> str:
    return {"day": "day", "week": "week", "month": "month", "quarter": "quarter", "year": "year"}.get(plan.slots.dimension or "", "period")


def _pct(a: float | None, b: float | None) -> float | None:
    if a in (None, 0) or b is None:
        return None
    return 100.0 * (b - a) / abs(a)


# ----------------------------------------------------------------- rankings


def _ranking(plan: Plan, result: ToolResult, question: str) -> Presentation:
    rows = result.rows
    if plan.tool == "get_customer_retention":
        key, m = "state", "repeat_rate"
    elif plan.tool == "get_payment_breakdown":
        key, m = "installments", "total_value"
    else:
        key = result.summary.get("group_key")
        m = result.summary.get("sort_by") or next(k for k in rows[0] if k in METRICS)
    u = METRICS[m].unit if m in METRICS else unit(m)
    order = result.summary.get("sort_order", "desc")
    lead, runner = rows[0], rows[1] if len(rows) > 1 else None
    tail = rows[-1]
    word = ("most" if order == "desc" else "fewest") if u == "count" else ("highest" if order == "desc" else "lowest")
    what = label(m).lower()
    total_groups = result.summary.get("total_groups") or len(rows)

    if plan.tool == "get_payment_breakdown":
        single = next((r for r in rows if r["installments"] == 1), None)
        modal = max(rows, key=lambda r: r["payments"])
        answer = (
            f"Credit-card payments are most often made in **{modal['installments']} installment{'s' if modal['installments'] != 1 else ''}** "
            f"({modal['payments']:,} payments)."
        )
        if single:
            answer += f" Single-payment purchases account for {single['value_share']:.1f}% of credit-card value."
        many = sum(r["value_share"] for r in rows if r["installments"] >= 6)
        answer += f" Plans of 6 or more installments make up {many:.1f}% of credit-card value."
        n_pay = sum(r["payments"] for r in rows)
        if n_pay:
            avg_inst = sum(r["installments"] * r["payments"] for r in rows) / n_pay
            answer += f" The average is **{avg_inst:.2f} installments** per credit-card payment."
        chart = {
            "type": "bar",
            "labels": [str(r["installments"]) for r in rows],
            "x_label": "Installments",
            "series": [{"key": "payments", "label": "Payments", "unit": "count", "data": [r["payments"] for r in rows], "axis": "y"}],
        }
        return Presentation(answer=answer, chart=chart, kpis=[])

    if key == "delivery":
        by_status = {r["delivery"]: r for r in rows}
        late, ontime = by_status.get("Late"), by_status.get("On time")
        if late and ontime and late.get(m) is not None and ontime.get(m) is not None:
            answer = (
                f"Late deliveries average **{fmt(late[m], u)}**, against **{fmt(ontime[m], u)}** for on-time ones "
                f"({late.get('reviews') or 0:,} late and {ontime.get('reviews') or 0:,} on-time reviewed orders)."
            )
            return Presentation(
                answer=answer,
                chart={
                    "type": "bar",
                    "labels": [r["delivery"] for r in rows],
                    "x_label": "Delivery",
                    "series": [{"key": m, "label": label(m), "unit": u, "data": [r.get(m) for r in rows], "axis": "y"}],
                },
                kpis=[
                    {"key": m, "label": "Late deliveries", "value": late[m], "unit": u, "display": fmt(late[m], u), "hint": None},
                    {"key": m, "label": "On-time deliveries", "value": ontime[m], "unit": u, "display": fmt(ontime[m], u), "hint": None},
                ],
                facts={"late": late, "on_time": ontime},
            )
    answer = f"**{entity_name(lead, key)}** has the {word} {what}: **{fmt(lead[m], u)}**"
    noun = "order" if plan.tool == "get_order_status" else "delivered order"
    if "orders" in lead and m != "orders" and lead["orders"] is not None:
        answer += f" across {lead['orders']:,} {noun}{'s' if lead['orders'] != 1 else ''}"
    answer += "."
    if runner and lead.get(m) is not None and runner.get(m) is not None:
        answer += f" Next is {entity_name(runner, key)} at {fmt(runner[m], u)}"
        gap = _pct(lead[m], runner[m])  # runner relative to the leader
        if gap is not None and u in {"brl", "count"} and abs(gap) >= 1:
            answer += f" ({abs(gap):.0f}% {'lower' if gap < 0 else 'higher'})"
        answer += "."
    bullets = []
    share_key = next((k for k in rows[0] if k.endswith("_share") and k not in {"positive_share", "negative_share"}), None)
    if share_key and share_key != f"{m}_share":
        share_key = None  # a revenue share next to an orders ranking would mix two measures
    s_ = plan.slots
    filtered = s_.states or s_.state or s_.seller_state or s_.categories or s_.from_date or s_.to_date or s_.exclude_categories
    of_what = f"{what} in this selection" if filtered else f"all {what}"
    focus = plan.meta.get("focus")
    if focus and share_key:
        hit = next((r for r in result.rows if str(r.get(key)) == str(focus)), None)
        if hit is not None and hit.get(share_key) is not None:
            rank = result.rows.index(hit) + 1
            answer = (
                f"**{entity_name(hit, key)}** accounts for **{hit[share_key]:.1f}%** of {of_what} "
                f"({fmt(hit[m], u)}), ranking #{rank} of {total_groups}.\n\n" + answer
            )
    if share_key:
        top3 = sum(r[share_key] or 0 for r in rows[:3])
        if order == "desc" and len(rows) >= 3 and total_groups > 3:
            bullets.append(f"The top 3 account for **{top3:.1f}%** of {of_what}.")
            if 3 < len(rows) < total_groups:
                topn = sum(r[share_key] or 0 for r in rows)
                bullets.append(f"The {len(rows)} shown account for **{topn:.1f}%**.")
        elif lead.get(share_key) is not None:
            bullets.append(f"{entity_name(lead, key)} holds {lead[share_key]:.1f}% of {of_what}.")
    if len(rows) >= 4:
        bullets.append(f"At the other end of this list, {entity_name(tail, key)} has {fmt(tail[m], u)}.")
    if (
        m in {"on_time_rate", "late_rate", "avg_delivery_days", "avg_review", "aov", "avg_freight"}
        and "orders" in lead
        and len(rows) == total_groups
        and total_groups > 1
    ):
        weighted = sum((r[m] or 0) * r["orders"] for r in rows) / max(1, sum(r["orders"] for r in rows))
        bullets.append(f"The order-weighted average across all {total_groups} {_entity_plural(key)} is {fmt(weighted, u)}.")
    extra = [k for k in (plan.args.get("metrics") or [])[1:] if k in rows[0]]
    if extra:
        x = extra[0]
        from backend.tools.stats import pearson

        pts = [r for r in rows if r.get(m) is not None and r.get(x) is not None]
        if len(pts) >= 6:
            r = pearson([p[m] for p in pts], [p[x] for p in pts])
            if r == r:
                bullets.append(
                    f"Across these {len(pts)} {_entity_plural(key)}, {what} and {label(x).lower()} have a correlation of {r:.2f} "
                    f"({'little' if abs(r) < 0.3 else 'a noticeable'} relationship; observational)."
                )
    if bullets:
        answer += "\n\n" + "\n".join(f"- {b}" for b in bullets)

    names = [entity_name(r, key) for r in rows]
    if key == "seller_id":
        names = [f"{str(r['seller_id'])[:8]} · {str(r.get('seller_city') or '').title()}" for r in rows]
    series = [{"key": m, "label": label(m), "unit": u, "data": [r.get(m) for r in rows], "axis": "x"}]
    tooltip_extra = [k for k in [*extra, "orders", "revenue", "avg_review"] if k in rows[0] and k != m][:3]
    chart = {
        "type": "hbar",
        "labels": names,
        "x_label": label(m),
        "series": series,
        "extra": [{"key": k, "label": label(k), "unit": unit(k), "data": [r.get(k) for r in rows]} for k in tooltip_extra],
        "highlight": [0],
    }
    kpis = [{"key": m, "label": f"#1 · {names[0]}", "value": lead[m], "unit": u, "display": fmt(lead[m], u, short=True), "hint": None}]
    if share_key and lead.get(share_key) is not None:
        kpis.append(
            {
                "key": share_key,
                "label": "#1 share of total",
                "value": lead[share_key],
                "unit": "pct",
                "display": fmt(lead[share_key], "pct"),
                "hint": None,
            }
        )
    kpis.append(
        {
            "key": "groups",
            "label": f"{_entity_plural(key).capitalize()} compared",
            "value": total_groups,
            "unit": "count",
            "display": f"{total_groups:,}",
            "hint": None,
        }
    )
    return Presentation(answer=answer, kpis=kpis, chart=chart, facts={"top": rows[:5], "metric": m, "order": order})


def _entity_singular(key: str | None) -> str:
    return {"category": "category", "state": "state", "seller_state": "seller state", "seller_id": "seller", "region": "region"}.get(
        key or "", "group"
    )


def _entity_plural(key: str | None) -> str:
    return {
        "category": "categories",
        "seller_id": "sellers",
        "state": "states",
        "seller_state": "seller states",
        "installments": "installment plans",
        "region": "regions",
        "delivery": "delivery groups",
    }.get(key or "", "groups")


# ----------------------------------------------------------------- distribution & share


def _distribution(plan: Plan, result: ToolResult, question: str) -> Presentation:
    rows = sorted(result.rows, key=lambda r: r["score"])
    by = {r["score"]: r for r in rows}
    total = result.summary.get("total_reviews") or sum(r["reviews"] for r in rows)
    mean = result.summary.get("mean_score")
    five, one = by.get(5, {}).get("share", 0), by.get(1, {}).get("share", 0)
    pos = sum(by.get(s, {}).get("share", 0) for s in (4, 5))
    neg = sum(by.get(s, {}).get("share", 0) for s in (1, 2))
    scope = _scope_phrase(plan)
    asked_star = re.search(r"\b(1|2|3|4|5|one|two|three|four|five)[- ]stars?\b", question.lower())
    lead_in = ""
    if asked_star:
        k = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}.get(asked_star.group(1)) or int(asked_star.group(1))
        hit = by.get(k)
        if hit:
            lead_in = f"**{hit['reviews']:,}** reviews ({hit['share']:.1f}%) gave {k} star{'s' if k != 1 else ''}. "
    mid = by.get(3, {}).get("share", 0)
    shape = ", so ratings are polarised" if (five + one) > 60 and mid < 15 else ""
    answer = lead_in + (
        f"Across **{total:,}** reviews{scope}, the average score is **{mean:.2f} / 5**. "
        f"**{five:.1f}%** are 5-star and **{one:.1f}%** are 1-star{shape}: "
        f"{pos:.1f}% positive (4–5) versus {neg:.1f}% negative (1–2)."
    )
    chart = {
        "type": "bar",
        "labels": [f"{r['score']}★" for r in rows],
        "x_label": "Score",
        "series": [{"key": "share", "label": "Share of reviews", "unit": "pct", "data": [r["share"] for r in rows], "axis": "y"}],
        "palette": "score",
    }
    kpis = [
        {"key": "avg_review", "label": "Average score", "value": mean, "unit": "score", "display": f"{mean:.2f} / 5", "hint": None},
        {"key": "share", "label": "5-star share", "value": five, "unit": "pct", "display": f"{five:.1f}%", "hint": None},
        {"key": "share", "label": "1–2 star share", "value": neg, "unit": "pct", "display": f"{neg:.1f}%", "hint": None},
        {"key": "reviews", "label": "Reviews", "value": total, "unit": "count", "display": f"{total:,}", "hint": None},
    ]
    return Presentation(answer=answer, chart=chart, kpis=kpis, facts={"rows": rows, "mean": mean, "total": total})


def _share(plan: Plan, result: ToolResult, question: str) -> Presentation:
    rows = result.rows
    lead = rows[0]
    second = rows[1] if len(rows) > 1 else None
    asked = next(
        (r for r in rows if re.search(rf"\b{re.escape(r['payment_type'].split()[0])}", question.lower())),
        None,
    )
    if asked is not None and asked is not lead:
        total_orders = result.summary.get("total_orders") or 0
        order_share = f" (**{100 * asked['orders'] / total_orders:.1f}%** of {total_orders:,} delivered orders)" if total_orders else ""
        focus = (
            f"**{asked['payment_type'].title()}** was used on **{asked['orders']:,}** delivered orders{order_share}, "
            f"with {asked['payments']:,} payments worth {fmt(asked['total_value'], 'brl')}: "
            f"**{asked['value_share']:.1f}%** of payment value.\n\n"
        )
    else:
        focus = ""
    verb = "dominates" if lead["value_share"] >= 50 else "leads"
    answer = focus + (
        f"**{lead['payment_type'].title()}** {verb}, with **{lead['value_share']:.1f}%** of payment value "
        f"({fmt(lead['total_value'], 'brl')} over {lead['payments']:,} payments)."
    )
    if second:
        answer += f" {second['payment_type'].title()} follows at {second['value_share']:.1f}%."
    cc = next((r for r in rows if r["payment_type"] == "credit card"), None)
    if cc:
        answer += f"\n\n- Credit-card buyers spread payments over **{cc['avg_installments']:.1f} installments** on average."
    vouchers = next((r for r in rows if r["payment_type"] == "voucher"), None)
    if vouchers and vouchers["payments"] > vouchers["orders"]:
        answer += f"\n- Vouchers are often combined: {vouchers['payments']:,} voucher payments across {vouchers['orders']:,} orders."
    answer += "\n\n*Payment values include freight, so they total more than revenue.*"
    chart = {
        "type": "doughnut",
        "labels": [r["payment_type"].title() for r in rows],
        "x_label": "Method",
        "series": [{"key": "value_share", "label": "Share of value", "unit": "pct", "data": [r["value_share"] for r in rows], "axis": "y"}],
    }
    kpis = [
        {
            "key": "value_share",
            "label": r["payment_type"].title(),
            "value": r["value_share"],
            "unit": "pct",
            "display": f"{r['value_share']:.1f}%",
            "hint": fmt(r["total_value"], "brl", short=True),
        }
        for r in rows[:4]
    ]
    return Presentation(answer=answer, chart=chart, kpis=kpis, facts={"rows": rows})


# ----------------------------------------------------------------- relationship


def _relationship(plan: Plan, result: ToolResult, question: str) -> Presentation:
    s = result.summary
    st = s["stats"]
    rho, p, n, r2 = st["spearman_rho"], st["spearman_p"], st["n"], st.get("r_squared")
    p_txt = "p < 0.001" if (p is not None and p < 0.001) else f"p = {p:.3f}"
    xl, yl = s["x_label"], s["y_label"]
    unit_word = {"seller": "sellers", "category": "categories", "customer_state": "states", "order": "orders"}[s["level"]]
    direction = "higher" if rho > 0 else "lower"
    significant = p is not None and p < 0.05
    x_more = {
        "delivery_days": "longer delivery times",
        "days_late": "later deliveries",
        "freight": "higher freight charges",
        "order_value": "larger orders",
        "items": "more items per order",
        "review_score": "higher review scores",
        "on_time_rate": "higher on-time rates",
        "orders": "more orders",
        "revenue": "more revenue",
        "late_rate": "higher late-delivery rates",
    }.get(s["x"], f"higher {xl.lower()}")
    y_noun = {
        "review_score": "review scores",
        "delivery_days": "delivery times",
        "days_late": "delays",
        "freight": "freight charges",
        "order_value": "order values",
        "on_time_rate": "on-time rates",
        "orders": "order counts",
        "revenue": "revenue",
        "items": "item counts",
        "late_rate": "late-delivery rates",
    }.get(s["y"], yl.lower())
    yes = "Yes — " if re.match(r"\s*(do|does|did|is|are|was|were|can|has|have)\b", question.lower()) else ""
    if st["strength"] in {"negligible", "undefined"}:
        answer = (
            f"{'No — t' if yes else 'T'}here is **no meaningful relationship** between {xl.lower()} and {yl.lower()} across {n:,} {unit_word} "
            f"(Spearman ρ = {rho:.2f}, {p_txt})."
        )
    elif not significant:
        answer = (
            f"{'Not clearly — a' if yes else 'A'}cross {n:,} {unit_word} there is a {st['strength']} {st['direction']} pattern between "
            f"{xl.lower()} and {yl.lower()} (Spearman ρ = {rho:.2f}), but it is **not statistically significant** ({p_txt}), "
            "so it could be chance."
        )
    else:
        answer = (
            f"{'Yes — across' if yes else 'Across'} **{n:,} {unit_word}**, {x_more} go with **{direction} {y_noun}**: "
            f"Spearman ρ = **{rho:.2f}** ({p_txt}), a {st['strength']} {st['direction']} relationship."
        )
        if r2 is not None:
            answer += f" A straight-line fit explains about {100 * r2:.0f}% of the variation (Pearson r = {st['pearson_r']:.2f})."
    answer += "\n\n*This is a correlation in observational data; it does not show that one causes the other.*"
    pts = result.rows
    xs, ys = [r["x"] for r in pts], [r["y"] for r in pts]
    fit = _ols(xs, ys)
    chart = {
        "type": "scatter",
        "x_label": xl,
        "y_label": yl,
        "labels": [r.get("label") for r in pts],
        "points": [{"x": r["x"], "y": r["y"], "label": r.get("label")} for r in pts],
        "fit": fit,
        "series": [],
    }
    kpis = [
        {"key": "rho", "label": "Spearman ρ", "value": rho, "unit": "number", "display": f"{rho:.2f}", "hint": "Rank correlation, -1 to 1"},
        {
            "key": "p",
            "label": "p-value",
            "value": p,
            "unit": "number",
            "display": "< 0.001" if p is not None and p < 0.001 else f"{p:.3f}",
            "hint": None,
        },
        {"key": "n", "label": unit_word.capitalize(), "value": n, "unit": "count", "display": f"{n:,}", "hint": None},
    ]
    if s["points_shown"] < s["points_total"]:
        kpis.append(
            {
                "key": "shown",
                "label": "Points plotted",
                "value": s["points_shown"],
                "unit": "count",
                "display": f"{s['points_shown']:,} of {s['points_total']:,}",
                "hint": "Evenly sampled for readability",
            }
        )
    return Presentation(answer=answer, chart=chart, kpis=kpis, facts={"stats": st, "x": xl, "y": yl, "level": s["level"]})


def _ols(xs: list[float], ys: list[float]) -> dict[str, float] | None:
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return None
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=False)) / sxx
    intercept = my - slope * mx
    lo, hi = min(xs), max(xs)
    return {
        "slope": round(slope, 4),
        "intercept": round(intercept, 4),
        "x0": lo,
        "y0": round(intercept + slope * lo, 3),
        "x1": hi,
        "y1": round(intercept + slope * hi, 3),
    }


# ----------------------------------------------------------------- comparison


def _share_txt(pct: float) -> str:
    return "<1%" if abs(pct) < 1 else f"{abs(pct):.0f}%"


def _comparison(plan: Plan, result: ToolResult, question: str) -> Presentation:
    s = result.summary
    metric = s["metric"]
    u = METRICS[metric].unit
    labels = plan.meta.get("labels", {"a": "before", "b": "after"})
    va, vb = s["a"].get(metric) or 0, s["b"].get(metric) or 0
    ch = s.get("change_pct")
    q = question.lower()
    asked_drop = bool(re.search(r"drop|fall|fell|decline|decrease|down|dip|slump|lose|lost|shrink", q))
    asked_rise = bool(re.search(r"rise|rose|increase|grow|grew|growth|up\b|spike|jump|surge|boom", q))
    went = "rose" if vb > va else "fell" if vb < va else "was flat"
    answer = ""
    ranked_groups = s.get("sort_order") in {"desc", "asc"}  # "which categories grew / fell the most": the question is about groups
    if asked_drop and vb > va and not ranked_groups:
        answer += f"{label(metric)} did **not** drop. "
    elif asked_rise and vb < va and not ranked_groups:
        answer += f"{label(metric)} did **not** rise. "
    answer += (
        f"{label(metric)} **{went}{f' {abs(ch):.0f}%' if (ch is not None and round(abs(ch)) > 0) else ''}**, from {fmt(va, u)} in {labels['a']} "
        f"to **{fmt(vb, u)}** in {labels['b']}."
    )
    bullets = []
    additive = s.get("additive", True)
    if not additive and ch is not None:
        ch_pts = vb - va
        if u == "pct":
            answer = answer.replace(f" {abs(ch):.0f}%**", f" {abs(ch_pts):.1f} points**", 1)
    if metric == "revenue" and s.get("orders_change_pct") is not None:
        bullets.append(f"Orders changed {s['orders_change_pct']:+.1f}% and average order value {s.get('aov_change_pct', 0):+.1f}%.")
        if s.get("volume_effect_pct") is not None:
            main = "order volume" if abs(s["volume_effect_pct"]) >= abs(s.get("value_effect_pct") or 0) else "order value"
            bullets.append(
                f"On a log scale, **{main}** explains most of the change "
                f"(volume {s['volume_effect_pct']:.0f}%, order value {s['value_effect_pct']:.0f}%)."
            )
    rows = result.rows
    key = s.get("group_key")
    if rows and key and not additive:
        movers = sorted((r for r in rows if r["change"]), key=lambda r: -abs(r["change"]))[:3]
        if movers:
            bullets.append(
                "Largest changes: "
                + "; ".join(f"{entity_name(r, key)} {fmt(r['period_a'], u)} → {fmt(r['period_b'], u)}" for r in movers)
                + "."
            )
    elif rows and key:
        movers = [r for r in rows if r["change"]]
        drivers = sorted(movers, key=lambda r: -r["change"] if vb >= va else r["change"])[:3]
        if s.get("sort_order") == "desc":
            drivers = [r for r in movers if r["change"] > 0][:3]
        elif s.get("sort_order") == "asc":
            drivers = [r for r in movers if r["change"] < 0][:3]
        if ranked_groups and not drivers:
            bullets.append(f"No {_entity_plural(key)} {'grew' if s.get('sort_order') == 'desc' else 'fell'} between the two periods.")
        if drivers and ranked_groups:
            word = "gains" if s.get("sort_order") == "desc" else "falls"
            listing = "; ".join(
                f"**{entity_name(r, key)}** {fmt(r['change'], u)}"
                + (f" ({r['change_pct']:+.0f}%)" if r.get("change_pct") is not None else "")
                for r in drivers
            )
            answer = f"Biggest {word} by {_entity_singular(key)}: {listing}.\n\nOverall, " + answer[0].lower() + answer[1:]
        elif drivers:
            lead_in = "Biggest contributors"
            bullets.append(
                f"{lead_in}: "
                + "; ".join(
                    f"{entity_name(r, key)} {fmt(r['change'], u if u != 'count' else 'count')} "
                    f"({_share_txt(r['contribution_pct'])} of the net {'rise' if vb >= va else 'fall'}"
                    f"{'' if (r['change'] >= 0) == (vb >= va) else ', against the trend'})"
                    if r.get("contribution_pct") is not None
                    else f"{entity_name(r, key)} {fmt(r['change'], u)}"
                    for r in drivers
                )
                + "."
            )
        against = [r for r in movers if (r["change"] < 0) == (vb >= va)]
        if against and not ranked_groups:
            w = against[0]
            bullets.append(f"Moving against the trend: {entity_name(w, key)} ({fmt(w['change'], u)}).")
    if bullets:
        answer += "\n\n" + "\n".join(f"- {b}" for b in bullets)
    chart = None
    if rows and key:
        names = [entity_name(r, key) for r in rows]
        chart = {
            "type": "hbar",
            "labels": names,
            "x_label": f"Change in {label(metric).lower()}",
            "series": [
                {
                    "key": "change",
                    "label": f"Change in {label(metric).lower()}",
                    "unit": u,
                    "data": [r["change"] for r in rows],
                    "axis": "x",
                }
            ],
            "palette": "diverging",
            "extra": [
                {"key": "period_a", "label": labels["a"], "unit": u, "data": [r["period_a"] for r in rows]},
                {"key": "period_b", "label": labels["b"], "unit": u, "data": [r["period_b"] for r in rows]},
            ],
        }
    kpis = [
        {"key": metric, "label": labels["a"], "value": va, "unit": u, "display": fmt(va, u, short=True), "hint": None},
        {"key": metric, "label": labels["b"], "value": vb, "unit": u, "display": fmt(vb, u, short=True), "hint": None},
    ]
    if ch is not None:
        kpis.append({"key": "change_pct", "label": "Change", "value": ch, "unit": "pct_signed", "display": f"{ch:+.0f}%", "hint": None})
    return Presentation(answer=answer, chart=chart, kpis=kpis, facts={"a": s["a"], "b": s["b"], "change_pct": ch, "drivers": rows[:5]})


# ----------------------------------------------------------------- order status


def _status(plan: Plan, result: ToolResult, question: str) -> Presentation:
    rows = result.rows
    total = result.summary.get("total_orders") or sum(r["orders"] for r in rows)
    by = {r["status"]: r for r in rows}
    scope = _scope_phrase(plan)
    pl = plan.slots.period_label
    period = (f" {pl}" if re.match(r"(since|after|before|up to) ", pl) else f" in {pl}") if pl else ""
    delivered = by.get("delivered")
    answer = f"Of **{total:,}** orders placed{period}{scope}"
    answer += f", **{delivered['orders']:,}** ({delivered['share']:.1f}%) were delivered." if delivered else ", none were delivered."
    others = [r for r in rows if r["status"] != "delivered"]
    if others:
        answer += " The rest: " + ", ".join(f"{r['status']} {r['orders']:,} ({r['share']:.1f}%)" for r in others) + "."
    canceled = by.get("canceled")
    if canceled:
        answer += f"\n\n- Canceled orders held {fmt(canceled['item_value'], 'brl')} of item value."
    chart = {
        "type": "hbar",
        "labels": [r["status"].capitalize() for r in rows],
        "x_label": "Orders",
        "series": [{"key": "orders", "label": "Orders", "unit": "count", "data": [r["orders"] for r in rows], "axis": "x"}],
        "extra": [{"key": "share", "label": "Share", "unit": "pct", "data": [r["share"] for r in rows]}],
        "highlight": [i for i, r in enumerate(rows) if r["status"] == "canceled"],
    }
    kpis = [{"key": "orders", "label": "Orders placed", "value": total, "unit": "count", "display": f"{total:,}", "hint": None}]
    for st in ("delivered", "canceled", "unavailable"):
        if st in by:
            kpis.append(
                {
                    "key": "share",
                    "label": f"{st.capitalize()} share",
                    "value": by[st]["share"],
                    "unit": "pct",
                    "display": f"{by[st]['share']:.1f}%",
                    "hint": f"{by[st]['orders']:,} orders",
                }
            )
    return Presentation(answer=answer, chart=chart, kpis=kpis, facts={"rows": rows, "total": total})


# ----------------------------------------------------------------- metadata


def _metadata(plan: Plan, result: ToolResult, question: str) -> Presentation:
    r = result.rows[0]
    answer = (
        f"The dataset is the public **Olist Brazilian e-commerce** release. It holds **{r['total_orders']:,}** orders, "
        f"of which **{r['delivered_orders']:,}** were delivered, placed between **{r['first_order_date']}** and "
        f"**{r['last_order_date']}** (years {', '.join(r['years'])}). They come from **{r['customers']:,}** customers "
        f"in {r['states']} states, sold by **{r['sellers']:,}** sellers across {r['categories']} product categories. "
        f"Amounts are in Brazilian reais (R$).\n\n"
        f"- Revenue means item prices on delivered orders, excluding freight: {fmt(r['delivered_revenue'], 'brl')} in total.\n"
        f"- 2016 has only a few hundred orders, and 2018 ends in late August."
    )
    kpis = [
        _kpi_tile("delivered_orders", r["delivered_orders"]),
        _kpi_tile("delivered_revenue", r["delivered_revenue"]),
        _kpi_tile("customers", r["customers"]),
        _kpi_tile("sellers", r["sellers"]),
    ]
    table = {
        "columns": [{"key": "field", "label": "Field", "unit": "text"}, {"key": "value", "label": "Value", "unit": "text"}],
        "rows": [
            {"field": label(k), "value": ", ".join(v) if isinstance(v, list) else (fmt_key(k, v) if unit(k) != "text" else str(v))}
            for k, v in r.items()
        ],
        "total_rows": len(r),
    }
    return Presentation(answer=answer, kpis=kpis, table=table, facts=r)


def category_label(name: str) -> str:
    return pretty_category(name)
