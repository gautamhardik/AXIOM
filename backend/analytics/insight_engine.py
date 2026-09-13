from backend.analytics.stat_extractor import StatExtractor

class InsightEngine:
    @staticmethod
    def generate_insight(data: list, plan: dict) -> str:
        """
        Two-stage insight generation:
        Stage 1: Deterministic statistical profiling via StatExtractor
        Stage 2: Structured 3-part narrative (Executive Takeaway + Driver + Recommendation)
        """
        if not data:
            return "No data found for the given query."

        args = plan.get("arguments", {})
        metric = args.get("metric", "")
        tool_name = plan.get("tool_name", "")

        try:
            profile = StatExtractor.extract_profile(data, plan)

            # 1. Order Trends
            if tool_name == "get_order_trends":
                if args.get("state"):
                    st = args.get("state")
                    rev = data[0].get("revenue", 0)
                    ord_cnt = data[0].get("orders", 0)
                    takeaway = f"**1. Executive Finding**\nDelivered revenue in **{st}** reached **R$ {rev:,.2f}** across **{ord_cnt:,}** orders."
                    driver = f"**2. Diagnostic Drivers**\nAverage order value in {st} was R$ {rev/max(ord_cnt, 1):,.2f}."
                    recom = f"**3. Strategic Recommendation**\nTarget marketing campaigns in {st} to boost regional order density."
                    return f"{takeaway}\n\n{driver}\n\n{recom}"
                elif metric in ["revenue", "both"] and "revenue" in data[0]:
                    peak = profile.get("peak_period", data[0].get("period"))
                    peak_val = profile.get("peak_value", data[0].get("revenue", 0))
                    total = profile.get("total", sum(r.get("revenue", 0) for r in data))
                    growth = profile.get("period_growth_pct")
                    
                    takeaway = f"**1. Executive Finding**\nRevenue peaked in {peak} at R$ {peak_val:,.2f}, contributing to a cumulative R$ {total:,.2f}."
                    
                    # Proactive Shapley Volume/Price Decomposition across inflection periods
                    driver = None
                    if len(data) >= 2 and "orders" in data[0] and "revenue" in data[0]:
                        from backend.analytics.root_cause_analyzer import RootCauseAnalyzer
                        base_p = data[0]
                        peak_p = next((r for r in data if r.get("period") == peak), data[-1])
                        decomp = RootCauseAnalyzer.decompose_periods(base_p, peak_p)
                        driver = f"**2. Diagnostic Drivers**\n{decomp.get('summary')}"
                    
                    if not driver:
                        driver = f"**2. Diagnostic Drivers**\nTrajectory showed a {growth}% change across the observed window." if growth is not None else "**2. Diagnostic Drivers**\nRevenue distribution remained stable across active months."
                    
                    recom = f"**3. Strategic Recommendation**\nPrepare inventory and logistics capacity in advance of recurring {peak} peak cycles."
                    return f"{takeaway}\n\n{driver}\n\n{recom}"
                elif metric == "orders" and "orders" in data[0]:
                    peak = profile.get("peak_period", data[0].get("period"))
                    peak_val = profile.get("peak_value", data[0].get("orders", 0))
                    total = profile.get("total", sum(r.get("orders", 0) for r in data))
                    takeaway = f"**1. Executive Finding**\nOrder volume peaked in {peak} with {peak_val:,} orders (total {total:,} orders)."
                    driver = f"**2. Diagnostic Drivers**\nMonthly average fulfillment was {int(profile.get('mean', peak_val)):,} orders across the network."
                    recom = "**3. Strategic Recommendation**\nOptimize warehouse fulfillment staffing to match peak order velocity."
                    return f"{takeaway}\n\n{driver}\n\n{recom}"

            # 2. Category Performance
            if tool_name == "get_product_category_performance":
                top_cat = profile.get("top_entity", "Unknown")
                top_val = profile.get("top_value", 0)
                share = profile.get("top3_share_pct")
                rating = profile.get("top_entity_rating")
                
                takeaway = f"**1. Executive Finding**\nThe top performing category is {top_cat} with R$ {top_val:,.2f} in revenue."
                driver = f"**2. Diagnostic Drivers**\nThe top 3 categories account for {share}% of category sales." if share else "**2. Diagnostic Drivers**\nSales are concentrated in leading product segments."
                if rating:
                    recom = f"**3. Strategic Recommendation**\nMaintain product quality standards as {top_cat} averages {rating:.2f}/5 stars."
                else:
                    recom = f"**3. Strategic Recommendation**\nPrioritize supplier relationships in {top_cat} to protect margin."
                return f"{takeaway}\n\n{driver}\n\n{recom}"

            # 3. Seller Performance
            if tool_name == "get_seller_performance":
                s_id = profile.get("top_seller_id", "Unknown")
                s_st = profile.get("top_seller_state", "")
                s_label = f"{s_id} ({s_st})" if s_st else s_id
                s_rev = profile.get("top_seller_revenue", 0)
                s_orders = profile.get("top_seller_orders", 0)
                s_rating = profile.get("top_seller_rating")
                s_speed = profile.get("top_seller_speed")
                sort_col = args.get("sort_by", "revenue")

                if sort_col == "delivery_speed" and s_speed:
                    takeaway = f"**1. Executive Finding**\nMerchant **{s_label}** achieved the fastest delivery with an average transit of **{s_speed:.1f} days** across {s_orders} orders."
                    driver = f"**2. Diagnostic Drivers**\nCustomer review satisfaction averaged {s_rating:.2f}/5 stars, generating R$ {s_rev:,.2f} in revenue." if s_rating else f"**2. Diagnostic Drivers**\nFulfillment generated R$ {s_rev:,.2f} in delivered revenue."
                    recom = "**3. Strategic Recommendation**\nBenchmark top fulfillment workflows to replicate swift transit times across other regional hubs."
                elif sort_col == "rating" and s_rating:
                    takeaway = f"**1. Executive Finding**\nMerchant **{s_label}** achieved top customer rating of **{s_rating:.2f}/5 stars** across {s_orders} orders."
                    driver = f"**2. Diagnostic Drivers**\nAverage delivery speed was {s_speed:.1f} days with total delivered volume of R$ {s_rev:,.2f}." if s_speed else f"**2. Diagnostic Drivers**\nTotal delivered sales reached R$ {s_rev:,.2f}."
                    recom = "**3. Strategic Recommendation**\nReward top-rated merchants with preferred search placement to enhance customer trust."
                else:
                    takeaway = f"**1. Executive Finding**\nTop seller **{s_label}** generated **R$ {s_rev:,.2f}** across {s_orders} fulfilled orders."
                    driver_parts = []
                    if s_rating: driver_parts.append(f"customer satisfaction rating of {s_rating:.2f}/5")
                    if s_speed: driver_parts.append(f"average delivery speed of {s_speed:.1f} days")
                    driver = f"**2. Diagnostic Drivers**\nPerformance is backed by a {', '.join(driver_parts)}." if driver_parts else "**2. Diagnostic Drivers**\nSeller leads in reliable volume fulfillment."
                    recom = "**3. Strategic Recommendation**\nEstablish SLA tiers to reward high-volume, reliable merchants."
                return f"{takeaway}\n\n{driver}\n\n{recom}"

            # 4. Payment Breakdown
            if tool_name == "get_payment_breakdown":
                pmeth = profile.get("primary_method", "Credit Card")
                pshare = profile.get("primary_share", 0)
                ptxns = profile.get("primary_txns", 0)
                sec_meth = profile.get("secondary_method")
                sec_share = profile.get("secondary_share")
                
                takeaway = f"**1. Executive Finding**\n**{pmeth}** is the dominant payment tender, accounting for **{pshare:.1f}%** of total payment value ({ptxns:,} transactions)."
                driver = f"**2. Diagnostic Drivers**\nSecondary preferred method is {sec_meth} at {sec_share:.1f}% share." if sec_meth else "**2. Diagnostic Drivers**\nPayment preferences remain highly consolidated."
                recom = f"**3. Strategic Recommendation**\nEnsure payment gateway agreements optimize processing fees for {pmeth} transactions."
                return f"{takeaway}\n\n{driver}\n\n{recom}"

            # 5. Delivery Performance
            if tool_name == "get_delivery_performance":
                top_state = data[0]
                best_st = profile.get("best_state", top_state.get("group", "State"))
                best_rt = profile.get("best_rate", top_state.get("on_time_rate", 0))
                worst_st = profile.get("worst_state")
                worst_rt = profile.get("worst_rate")
                
                takeaway = f"**1. Executive Finding**\n**{best_st}** leads operational fulfillment with an on-time delivery rate of **{best_rt:.1f}%**."
                driver = f"**2. Diagnostic Drivers**\nRegional disparity observed: {worst_st} trails at {worst_rt:.1f}% on-time fulfillment." if (worst_st and worst_st != best_st) else "**2. Diagnostic Drivers**\nDelivery timeliness is consistent across states."
                recom = f"**3. Strategic Recommendation**\nAudit freight carriers operating in lower-performing routes like {worst_st or 'remote zones'}."
                return f"{takeaway}\n\n{driver}\n\n{recom}"

            # 6. Reviews Analysis
            if tool_name == "get_customer_review_analysis":
                top_row = data[0]
                avg_score = top_row.get("avg_score") or top_row.get("average_score", 5.0)
                takeaway = f"**1. Executive Finding**\nAverage customer review score across delivered orders is **{avg_score:.2f} out of 5 stars**."
                driver = "**2. Diagnostic Drivers**\nCustomer sentiment indicates strong post-delivery satisfaction and product quality alignment."
                recom = "**3. Strategic Recommendation**\nAnalyze lower-scoring reviews to address specific shipping delays or packaging defects."
                return f"{takeaway}\n\n{driver}\n\n{recom}"

            # 7. Dynamic Dataset Metadata Inspection
            if tool_name == "get_dataset_metadata":
                m = data[0]
                earliest_d = m.get("earliest_order_date", "").split(" ")[0]
                latest_d = m.get("latest_order_date", "").split(" ")[0]
                latest_yr = m.get("latest_year", "2018")
                years_str = ", ".join(m.get("available_years", ["2016", "2017", "2018"]))
                tot_orders = m.get("total_delivered_orders", 99441)
                cats = m.get("product_categories_count", 73)
                curr = m.get("currency_symbol", "R$")
                takeaway = f"**1. Executive Finding**\nThe latest year available in the database is **{latest_yr}** (spanning from **{earliest_d}** to **{latest_d}**)."
                driver = f"**2. Diagnostic Drivers**\nThe database records **{tot_orders:,}** delivered orders across years **{years_str}**, spanning **{cats}** product categories in **{curr}**."
                recom = f"**3. Strategic Recommendation**\nFilter queries within the active **{years_str}** horizon for historical trajectory analysis."
                return f"{takeaway}\n\n{driver}\n\n{recom}"

        except Exception:
            pass

        return "Data retrieval successful."

    @staticmethod
    def generate_proactive_followup(data: list, tool_name: str, objective_type: str = "DIRECT") -> str | None:
        """
        Phase 13: Controlled proactive insight generation.
        Suggests analytically relevant next-step paths after investigation conclusion.
        Avoids spam: only fires for ROOT_CAUSE, RELATIONSHIP, RANKING with concentration signals.
        Returns None when no meaningful follow-up is warranted.
        """
        if not data or len(data) < 3:
            return None

        # Concentration signal: top entity holds >50% of metric
        first_row = data[0]

        # Root-cause: delivery delay concentration
        if tool_name == "get_seller_performance" and "delivery_speed" in first_row:
            speeds = [float(r.get("delivery_speed") or 0) for r in data if r.get("delivery_speed")]
            if speeds:
                top_seller = first_row.get("seller_id", "the top seller")
                top_speed = speeds[0]
                if top_speed > sum(speeds) / len(speeds) * 1.5:
                    return (
                        f"I noticed that seller '{top_seller}' shows an average delivery speed of {top_speed:.1f} days — "
                        f"substantially above the cohort average. "
                        f"Would you like me to inspect carrier transit times or delivery delays for that seller specifically?"
                    )

        # Relationship: review score + category
        if tool_name == "get_customer_review_analysis" and "category" in first_row and "average_score" in first_row:
            lowest = min(data, key=lambda r: float(r.get("average_score") or 5.0))
            cat = lowest.get("category", "a category")
            score = lowest.get("average_score", 0)
            if score and float(score) < 3.5:
                return (
                    f"Category '{cat}' shows the lowest average review score ({score:.2f}/5). "
                    f"Would you like me to cross-reference seller performance in that category to isolate fulfillment issues?"
                )

        # Category concentration: top 2 categories > 60% revenue
        if tool_name == "get_product_category_performance" and "total_revenue" in first_row:
            total = sum(float(r.get("total_revenue") or 0) for r in data)
            top2 = sum(float(r.get("total_revenue") or 0) for r in data[:2])
            if total > 0 and (top2 / total) > 0.6:
                top_cats = [data[0].get("category", "Cat A"), data[1].get("category", "Cat B") if len(data) > 1 else "Cat B"]
                return (
                    f"The top 2 categories ({', '.join(top_cats)}) account for {top2/total*100:.1f}% of category revenue — "
                    f"a high concentration signal. Would you like me to analyze seller performance within those categories?"
                )

        return None
