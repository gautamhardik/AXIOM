import logging
from typing import List

logger = logging.getLogger(__name__)

# Global application state
APP_STATE = {
    "status": "STARTING",
    "mcp_tools_verified": False,
    "errors": []
}

REQUIRED_TOOLS = {
    "get_order_trends",
    "get_product_category_performance",
    "get_seller_performance",
    "get_customer_review_analysis",
    "get_payment_breakdown",
    "get_delivery_performance"
}

async def verify_mcp_health(mcp_client) -> bool:
    """
    Verifies that the MCP subprocess is running and exposes all 6 required analytical tools.
    Expects an initialized async MCP client.
    """
    try:
        logger.info("Fetching available tools from MCP server...")
        # We assume mcp_client has a list_tools() method (to be implemented in P1.8)
        tools = await mcp_client.list_tools()
        
        # Tools typically have a 'name' attribute
        available_tools = {tool.name for tool in tools.tools}
        
        missing_tools = REQUIRED_TOOLS - available_tools
        if missing_tools:
            error_msg = f"MCP server is missing required tools: {missing_tools}"
            logger.error(error_msg)
            APP_STATE["status"] = "MCP_UNAVAILABLE"
            APP_STATE["errors"].append(error_msg)
            return False
            
        APP_STATE["status"] = "READY"
        APP_STATE["mcp_tools_verified"] = True
        logger.info("MCP Health Check Passed: All 6 required tools verified.")
        return True
        
    except Exception as e:
        error_msg = f"Failed to verify MCP health: {str(e)}"
        logger.error(error_msg)
        APP_STATE["status"] = "MCP_UNAVAILABLE"
        APP_STATE["errors"].append(error_msg)
        return False
