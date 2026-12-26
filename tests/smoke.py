import asyncio
import os

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

base = os.getenv("BASE_URL", "http://127.0.0.1:8000")


async def smoke():
    async with httpx.AsyncClient(base_url=base, timeout=30) as client:
        assert (await client.post("/mcp")).status_code == 401
        token = (
            await client.post(
                "/api/eval/token",
                json={"city": "Bengaluru", "diet": "veg", "allergens": ["peanuts"], "budget": 500},
            )
        ).json()["token"]
        async with (
            streamablehttp_client(base + "/mcp", headers={"Authorization": "Bearer " + token}) as (
                r,
                w,
                _,
            ),
            ClientSession(r, w) as s,
        ):
            await s.initialize()
            names = (await s.list_tools()).tools
            print([t.name for t in names])
            assert len(names) == 8 and all(t.outputSchema for t in names)

            async def call(name, **args):
                out = await s.call_tool(name, args)
                assert not out.isError and out.structuredContent["ok"], str(out)[:500]
                return out.structuredContent["data"]

            d = (await call("search_restaurants"))["items"][0]
            await call("get_menu", restaurant_id=d["restaurant_id"])
            await call("add_to_cart", dish_id=d["id"])
            assert (await call("view_cart"))["total"] == d["price"]
            p = await call("preview_order")
            o = await call("place_order", confirmation_id=p["confirmation_id"])
            await call("track_order", order_id=o["order_id"])
            assert (await call("cancel_order", order_id=o["order_id"]))["status"] == "CANCELLED"
            print("MCP checkout and cancellation passed")


if __name__ == "__main__":
    asyncio.run(smoke())
