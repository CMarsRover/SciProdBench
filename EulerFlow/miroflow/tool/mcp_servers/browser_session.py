# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

from mcp import StdioServerParameters
from mcp.client.session import ClientSession
from mcp.client.sse import sse_client
from mcp.client.stdio import stdio_client


class PlaywrightSession:
    """Class to maintain a persistent Playwright MCP session."""

    def __init__(self, server_params):
        self.server_params = server_params
        self.read = None
        self.write = None
        self.session = None
        self._client = None

    async def connect(self):
        """Connect to the MCP server and initialize the session."""
        if self.session is None:
            if isinstance(self.server_params, StdioServerParameters):
                self._client = stdio_client(self.server_params)
            else:
                self._client = sse_client(self.server_params)
            self.read, self.write = await self._client.__aenter__()
            self.session = ClientSession(self.read, self.write, sampling_callback=None)
            await self.session.__aenter__()
            await self.session.initialize()

    async def call_tool(self, tool_name, arguments=None):
        """Call a tool while maintaining the session."""
        if self.session is None:
            await self.connect()

        tool_result = await self.session.call_tool(tool_name, arguments=arguments)
        result_content = tool_result.content[0].text if tool_result.content else ""
        return result_content

    async def close(self):
        """Close the session and connection."""
        if self.session:
            await self.session.__aexit__(None, None, None)
            self.session = None

        if self._client:
            await self._client.__aexit__(None, None, None)
            self._client = None
            self.read = None
            self.write = None
