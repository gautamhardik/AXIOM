import asyncio
from backend.agents.agent_router import agent_router
from backend.mcp.client import mcp_client

async def main():
    print("Testing route_query directly...")
    res = await agent_router.route_query("What are the top 5 product categories by revenue?", {})
    print("STATUS:", res.status)
    print("DATA LEN:", len(res.data))
    print("CHART:", bool(res.chart))
    if res.chart:
        print("LABELS:", res.chart.get("chart_js", {}).get("data", {}).get("labels"))
    await mcp_client.close()
    print("Closed cleanly.")

if __name__ == "__main__":
    asyncio.run(main())
