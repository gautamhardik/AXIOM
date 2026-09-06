import logging
import asyncio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import sys
import os
from contextlib import AsyncExitStack

logger = logging.getLogger(__name__)

class MCPClientManager:
    def __init__(self):
        self.session = None
        self._exit_stack = None
        self._read = None
        self._write = None
        self._lock = asyncio.Lock()

    async def initialize(self):
        if self.session:
            return
            
        self._exit_stack = AsyncExitStack()
        
        server_path = os.path.join(os.path.dirname(__file__), "server.py")
        
        server_params = StdioServerParameters(
            command=sys.executable,
            args=[server_path],
            env=os.environ.copy()
        )
        
        logger.info("Connecting to internal MCP server over stdio...")
        stdio_transport = await self._exit_stack.enter_async_context(stdio_client(server_params))
        self._read, self._write = stdio_transport
        
        self.session = await self._exit_stack.enter_async_context(ClientSession(self._read, self._write))
        await self.session.initialize()
        logger.info("MCP client initialized.")

    async def list_tools(self):
        async with self._lock:
            if not self.session:
                await self.initialize()
            return await self.session.list_tools()

    async def call_tool(self, name: str, arguments: dict):
        async with self._lock:
            for attempt in range(2):
                try:
                    if not self.session:
                        await self.initialize()
                    return await self.session.call_tool(name, arguments)
                except Exception as e:
                    err_str = str(e).lower()
                    if ("closed" in err_str or "broken" in err_str or attempt == 0):
                        logger.warning(f"MCP session error on attempt {attempt}: {e}. Reinitializing connection...")
                        await self.close()
                        if attempt == 1:
                            raise
                    else:
                        raise

    async def close(self):
        if self._exit_stack:
            try:
                await self._exit_stack.aclose()
            except Exception:
                pass
            self._exit_stack = None
            self.session = None

mcp_client = MCPClientManager()
