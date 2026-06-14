"""Smoke test against a deployed MCP endpoint.

Usage::

    python scripts/smoke_remote.py https://xxxx.execute-api.us-east-1.amazonaws.com/mcp

Drives the live Streamable HTTP endpoint with the official MCP client: lists
tools, fetches a store's products, and places an order.
"""

import asyncio
import sys


async def main(url: str) -> None:
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    async with streamablehttp_client(url) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            print("tools:", [t.name for t in tools.tools])

            store = await session.call_tool("get_store_products", {"store_id": "1005156"})
            data = store.structuredContent
            print(f"store: {data['name']!r} ({data['city']}, {data['countryCode']}) "
                  f"- {len(data['products'])} products")
            sample = data["products"][0]
            print(f"  e.g. {sample['product_id']} {sample['product_name']} "
                  f"${sample['product_price']}")

            order = await session.call_tool(
                "create_order",
                {"store_id": "1005156", "products": [
                    {"product_id": sample["product_id"], "quantity": 2},
                ]},
            )
            print("order:", order.structuredContent)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
