import logging
from mcp.server.mcpserver import MCPServer
from backend.mcp.tools import orders, products, sellers, reviews, payments, delivery, metadata
from backend.core.validator import QueryPlanValidator
from backend.models.query_plan import QueryPlan
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mcp_server")

app = MCPServer("ecommerce-mcp")

def execute_with_validation(tool_name: str, args: dict, execute_func):
    try:
        plan = QueryPlan(tool_name=tool_name, arguments=args)
        QueryPlanValidator.validate(plan)
        return execute_func(args)
    except ValueError as e:
        logger.warning(f"Validation failed for {tool_name}: {e}")
        return json.dumps({
            "success": False,
            "data": None,
            "error": {"code": "INVALID_INPUT", "message": str(e)},
            "metadata": {}
        })
    except Exception as e:
        logger.error(f"Execution error in {tool_name}: {e}")
        return json.dumps({
            "success": False,
            "data": None,
            "error": {"code": "INTERNAL_ERROR", "message": str(e)},
            "metadata": {}
        })

@app.tool()
def get_order_trends(metric: str, group_by: str, from_date: str = None, to_date: str = None, state: str = None) -> str:
    """Get order volume and revenue trends over time."""
    args = {"metric": metric, "group_by": group_by}
    if from_date: args["from_date"] = from_date
    if to_date: args["to_date"] = to_date
    if state: args["state"] = state
    return execute_with_validation("get_order_trends", args, orders.execute)

@app.tool()
def get_product_category_performance(limit: int = 10, sort_by: str = "revenue", sort_order: str = "desc", categories: list[str] = None) -> str:
    """Get product categories performance metrics."""
    args = {"limit": limit, "sort_by": sort_by, "sort_order": sort_order}
    if categories: args["categories"] = categories
    return execute_with_validation("get_product_category_performance", args, products.execute)

@app.tool()
def get_seller_performance(limit: int = 10, state: str = None, sort_by: str = "revenue", sort_order: str = "desc") -> str:
    """Get seller performance metrics."""
    args = {"limit": limit, "sort_by": sort_by, "sort_order": sort_order}
    if state: args["state"] = state
    return execute_with_validation("get_seller_performance", args, sellers.execute)

@app.tool()
def get_customer_review_analysis(group_by: str = "overall", categories: list[str] = None, seller_ids: list[str] = None, state: str = None, from_date: str = None, to_date: str = None) -> str:
    """Get customer review distributions."""
    args = {"group_by": group_by}
    if categories: args["categories"] = categories
    if seller_ids: args["seller_ids"] = seller_ids
    if state: args["state"] = state
    if from_date: args["from_date"] = from_date
    if to_date: args["to_date"] = to_date
    return execute_with_validation("get_customer_review_analysis", args, reviews.execute)

@app.tool()
def get_payment_breakdown(from_date: str = None, to_date: str = None, payment_types: list[str] = None) -> str:
    """Get payment methods distribution."""
    args = {}
    if from_date: args["from_date"] = from_date
    if to_date: args["to_date"] = to_date
    if payment_types: args["payment_types"] = payment_types
    return execute_with_validation("get_payment_breakdown", args, payments.execute)

@app.tool()
def get_delivery_performance(group_by: str = "state", state: str = None, sort_by: str = "on_time_rate", sort_order: str = "asc") -> str:
    """Get delivery speed and delay metrics."""
    args = {"group_by": group_by, "sort_by": sort_by, "sort_order": sort_order}
    if state: args["state"] = state
    return execute_with_validation("get_delivery_performance", args, delivery.execute)

@app.tool()
def get_dataset_metadata() -> str:
    """Get dynamic database metadata: min/max dates, available years, total orders, sellers, categories, and currency."""
    return execute_with_validation("get_dataset_metadata", {}, metadata.execute)

if __name__ == "__main__":
    app.run(transport="stdio")
