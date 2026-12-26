import os

import httpx
import pytest


@pytest.mark.asyncio
async def test_group():
    async with httpx.AsyncClient(
        base_url=os.getenv("BASE_URL", "http://127.0.0.1:8000"), timeout=40
    ) as client:

        async def person(diet):
            t = (await client.post("/api/eval/token", json={"city": "Bengaluru", "diet": diet})).json()[
                "token"
            ]
            return {"Authorization": "Bearer " + t}

        h, g, x = await person("nonveg"), await person("veg"), await person("veg")

        async def post(user, path, **params):
            return await client.post("/api/" + path, json=params, headers=user)

        start = (await post(h, "group", action="create")).json()

        async def act(user, op, status=200, **kwargs):
            r = await post(user, "group", group=start["group"], action=op, **kwargs)
            assert r.status_code == status, r.text[:100]
            return r.json()

        await act(x, "view", 409)
        await act(g, "join", invitation=start["invitation"])
        await act(h, "revoke")
        await act(x, "join", 409, invitation=start["invitation"])
        await act(g, "preview", 409)
        meat = (await post(h, "search_restaurants", query="chicken")).json()["data"]["items"][0]
        await post(h, "add_to_cart", dish_id=meat["id"])
        await act(h, "share", 409)
        await post(h, "add_to_cart", operation="clear")
        dish = (await post(g, "search_restaurants", max_price=350)).json()["data"]["items"][0]
        for user in (h, g):
            await post(user, "add_to_cart", dish_id=dish["id"])
            data = await act(user, "share")
        assert data["total"] == dish["price"] * 2 == sum(m["total"] for m in data["members"])
        cid = (await act(h, "preview"))["preview"]["confirmation_id"]
        await act(g, "confirm", 409, confirmation_id=cid)
        await act(g, "withdraw")
        await act(h, "confirm", 409, confirmation_id=cid)
        cid = (await act(h, "preview"))["preview"]["confirmation_id"]
        assert (await act(h, "confirm", confirmation_id=cid))["order_id"]
        assert (await post(h, "view_cart")).json()["data"]["total"] == dish["price"]
        await act(h, "confirm", 409, confirmation_id=cid)
