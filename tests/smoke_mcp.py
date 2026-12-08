import asyncio

from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = "http://127.0.0.1:8000/mcp"


async def main():
    async with streamable_http_client(URL) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            print("server:", init.server_info.name, init.server_info.version)

            tools = await session.list_tools()
            print("tools:", [tool.name for tool in tools.tools])

            pong = await session.call_tool("ping", {})
            print("ping:", pong.content[0].text)

            updates = await session.call_tool("telegram_get_updates", {})
            print("telegram_get_updates structured:", updates.structured_content)


if __name__ == "__main__":
    asyncio.run(main())
