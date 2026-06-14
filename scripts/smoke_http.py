"""Live smoke test: start the ASGI app and drive it over Streamable HTTP.

Runs uvicorn in a background thread and connects with the official MCP
streamable-HTTP client to call both tools end-to-end. Not part of the pytest
suite; run manually with ``python scripts/smoke_http.py``.
"""

import asyncio
import os
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import boto3
import uvicorn
from moto import mock_aws

os.environ.setdefault("ORDERS_BUCKET", "smoke-bucket")
os.environ.setdefault("ORDERS_KEY", "orders.json")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")

from app import server  # noqa: E402

PORT = 8099
URL = f"http://127.0.0.1:{PORT}/mcp"


def _serve(srv: uvicorn.Server) -> None:
    asyncio.run(srv.serve())


async def main() -> None:
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    config = uvicorn.Config(server.app, host="127.0.0.1", port=PORT, log_level="error")
    srv = uvicorn.Server(config)
    thread = threading.Thread(target=_serve, args=(srv,), daemon=True)
    thread.start()
    while not srv.started:
        time.sleep(0.05)

    try:
        async with streamablehttp_client(URL) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()

                tools = await session.list_tools()
                print("tools:", [t.name for t in tools.tools])

                store_id = next(iter(server.STORE_INDEX))
                res = await session.call_tool("get_store_products", {"store_id": store_id})
                data = res.structuredContent
                print(f"get_store_products({store_id}) -> "
                      f"{data['name']!r}, {len(data['products'])} products")

                order = await session.call_tool(
                    "create_order",
                    {"store_id": store_id, "products": [{"product_id": "P001", "quantity": 2}]},
                )
                print("create_order ->", order.structuredContent)
    finally:
        srv.should_exit = True
        thread.join(timeout=5)


if __name__ == "__main__":
    with mock_aws():
        boto3.client("s3", region_name="us-east-1").create_bucket(
            Bucket=os.environ["ORDERS_BUCKET"]
        )
        asyncio.run(main())
