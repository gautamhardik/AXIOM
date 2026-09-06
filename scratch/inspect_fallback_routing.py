import asyncio
from backend.agents.fallback_agent import FallbackAgent
from backend.agents.parameter_resolver import ParameterResolver

async def inspect_fallback_routing():
    agent = FallbackAgent()
    queries = [
        "What is total revenue?",
        "What is GMV?",
        "What is the number of orders?",
        "How many items were sold?",
        "What is the average item price?",
        "What is average order value?",
        "What percentage of payment value was credit card?",
        "What percentage of payment transactions were credit card?",
        "What is the average review score?",
        "What is the average delivery time?",
        "What percentage of orders were delivered on time?",
        "What is average delivery delay?",
        "Revenue excluding freight",
        "Revenue including freight",
        "Top categories by revenue",
        "Top categories by order volume",
        "Top sellers by revenue",
        "Worst sellers by delivery speed"
    ]
    
    print(f"{'QUERY':55} | {'ROUTED TOOL':32} | {'ARGUMENTS'}")
    print("-" * 115)
    for q in queries:
        resp = await agent.query(q, {})
        plan = resp.query_context.get("plan", {})
        tool = plan.get("tool_name", "none")
        args = plan.get("arguments", {})
        print(f"{q:55} | {tool:32} | {args}")

if __name__ == "__main__":
    asyncio.run(inspect_fallback_routing())
