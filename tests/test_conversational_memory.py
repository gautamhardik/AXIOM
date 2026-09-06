import pytest
from backend.core.session_store import SessionStore
from backend.agents.agent_router import agent_router

@pytest.mark.asyncio
async def test_session_store_crud(tmp_path):
    db_file = str(tmp_path / "test_sessions.db")
    store = SessionStore(db_path=db_file)
    sid = "test_user_session_1"

    # 1. Record Turn 1
    store.record_turn(
        session_id=sid,
        query="Top categories by revenue",
        plan={"tool_name": "get_product_category_performance", "arguments": {"limit": 10, "sort_by": "revenue"}},
        insight="The top performing category is electronics."
    )

    history = store.get_history(sid)
    assert len(history) == 1
    assert history[0]["query"] == "Top categories by revenue"
    assert history[0]["plan"]["tool_name"] == "get_product_category_performance"

    # 2. Test Follow-Up Resolution: "Only electronics"
    follow_up = store.resolve_follow_up(sid, "Only electronics")
    assert follow_up["is_follow_up"] is True
    assert follow_up["inherited_tool"] == "get_product_category_performance"
    assert "categories" in follow_up["inherited_args"]
    assert "computers_accessories" in follow_up["inherited_args"]["categories"]

    # 3. Test Follow-Up Resolution: "Now top 3"
    follow_up_limit = store.resolve_follow_up(sid, "Now top 3")
    assert follow_up_limit["is_follow_up"] is True
    assert follow_up_limit["inherited_args"]["limit"] == 3

    # 4. Test Follow-Up Resolution: "Reverse the ranking"
    follow_up_sort = store.resolve_follow_up(sid, "Reverse the ranking")
    assert follow_up_sort["is_follow_up"] is True
    assert follow_up_sort["inherited_args"]["sort_order"] == "asc"

    # 5. Clear Session
    store.clear_session(sid)
    assert len(store.get_history(sid)) == 0

@pytest.mark.asyncio
async def test_end_to_end_conversational_turn_inheritance():
    sid = "e2e_session_test_99"
    
    from backend.mcp.client import mcp_client
    try:
        # Turn 1: Establish baseline category performance
        res1 = await agent_router.route_query("Show category revenue", context={"session_id": sid})
        assert res1.status == "SUCCESS"
        assert len(res1.data) > 0

        # Turn 2: Follow-up with state filter (omitting metric and tool)
        res2 = await agent_router.route_query("Only in SP", context={"session_id": sid})
        assert res2.status == "SUCCESS"
        assert len(res2.data) > 0
        # Verified plan inherited category performance tool
        plan2 = res2.query_context.get("plan", {})
        assert plan2.get("tool_name") == "get_product_category_performance"

        # Turn 3: Follow-up changing limit
        res3 = await agent_router.route_query("Top 3", context={"session_id": sid})
        assert res3.status == "SUCCESS"
        assert len(res3.data) <= 3
    finally:
        await mcp_client.close()

