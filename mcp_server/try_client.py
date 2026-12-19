"""A tiny MCP client, so you can see what "connecting" actually does.

It starts mcp_server/server.py as a child process, shakes hands, asks for the
tool list, then calls both tools. This is exactly what Claude Desktop does
for you behind the scenes.
"""
import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = StdioServerParameters(
    command=sys.executable,
    args=["-m", "mcp_server.server"],
)


async def main():
    async with stdio_client(SERVER) as (read, write):
        async with ClientSession(read, write) as session:

            # 1. handshake
            info = await session.initialize()
            print("connected to:", info.server_info.name)

            # 2. ask the server what it can do
            tools = await session.list_tools()
            print("\ntools on this server:")
            for t in tools.tools:
                first_line = t.description.strip().splitlines()[0]
                print(f"  - {t.name}: {first_line}")

            # 3. call a tool
            print("\nfind_past_claims(expense_type='hotel', decision='reject', limit=3):")
            r = await session.call_tool(
                "find_past_claims",
                {"expense_type": "hotel", "decision": "reject", "limit": 3},
            )
            for c in r.content:
                print(" ", c.text)

            # 4. call the other one
            print("\nget_employee('E001'):")
            r = await session.call_tool("get_employee", {"employee_id": "E001"})
            for c in r.content:
                print(" ", c.text)


if __name__ == "__main__":
    asyncio.run(main())