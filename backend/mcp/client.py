import logging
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
        if not self.session:
            await self.initialize()
        return await self.session.list_tools()

    async def call_tool(self, name: str, arguments: dict):
        if not self.session:
            await self.initialize()
        return await self.session.call_tool(name, arguments)

    async def close(self):
        if self._exit_stack:
            await self._exit_stack.aclose()
            self.session = None

mcp_client = MCPClientManager()
