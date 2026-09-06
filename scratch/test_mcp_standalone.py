import asyncio
from backend.mcp.client import MCPClientManager

async def main():
    c = MCPClientManager()
    print("Initializing...")
    await c.initialize()
    print("Initialized. Listing tools...")
    tools = await c.list_tools()
    print("Tools count:", len(tools.tools) if hasattr(tools, 'tools') else tools)
    print("Calling tool get_product_category_performance...")
    res = await c.call_tool("get_product_category_performance", {"limit": 5, "sort_by": "revenue", "sort_order": "desc"})
    print("Call response:", res.content[0].text[:120] if res and res.content else res)
    await c.close()
    print("Closed cleanly.")

if __name__ == "__main__":
    asyncio.run(main())
