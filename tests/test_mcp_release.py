"""Official SDK over HTTP. Run with scripts/check.py in an isolated database."""

import asyncio
import base64
import hashlib
import os
import secrets
import time
from contextlib import asynccontextmanager
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from sqlalchemy import update

from app.access import default, permissions, scopes
from app.db import engine, official_dishes, previews

base = os.environ["BASE_URL"]


def auth(token):
    return {"Authorization": "Bearer " + token}


@asynccontextmanager
async def connect(url, token):
    async with (
        httpx.AsyncClient(headers=auth(token), trust_env=False, timeout=65) as http,
        streamable_http_client(url + "/mcp", http_client=http) as (r, w, _),
        ClientSession(r, w) as session,
    ):
        await session.initialize()
        yield session


async def new_user(c, **kwargs):
    body = {"city": "Mumbai", "name": "mcp-" + secrets.token_hex(12), **kwargs}
    return auth((await c.post("/api/eval/token", json=body)).raise_for_status().json()["token"])


async def authorize(c, owner, selected, requested=None, invalid=False):
    uri = "http://127.0.0.1:8891/callback"
    client = (
        (await c.post("/register", json={"redirect_uris": [uri], "token_endpoint_auth_method": "none"}))
        .raise_for_status()
        .json()
    )
    assert set(client["scope"].split()) == set(scopes)
    verifier = secrets.token_urlsafe(48)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    )
    args = dict(
        client_id=client["client_id"],
        redirect_uri=uri,
        resource=base + "/mcp",
        response_type="code",
        code_challenge=challenge,
        code_challenge_method="S256",
        state="release",
    )
    if requested:
        args["scope"] = " ".join(requested)
    r = await c.get("/authorize", params=args)
    key = parse_qs(urlsplit(r.headers["location"]).query)["ticket"][0]
    path = "/api/consent/" + key
    info = (await c.get(path, headers=owner)).raise_for_status().json()
    assert set(info["available"]) == set(requested or scopes)
    assert set(info["scopes"]) == set(requested or default)
    result = await c.post(path + "/allow", headers=owner, json={"scopes": selected} if selected else {})
    if invalid:
        assert result.status_code == 400
        return
    code = parse_qs(urlsplit(result.raise_for_status().json()["url"]).query)["code"][0]
    response = await c.post(
        "/token",
        data=dict(
            client_id=client["client_id"],
            redirect_uri=uri,
            resource=base + "/mcp",
            code=code,
            code_verifier=verifier,
            grant_type="authorization_code",
        ),
    )
    token = response.raise_for_status().json()
    assert set(token["scope"].split()) == set(selected or default)
    return token["access_token"]


async def call(session, name, ok=True, **args):
    result = await session.call_tool(name, args)
    assert result.structuredContent is not None and result.structuredContent["ok"] == ok, (
        name,
        result.isError,
    )
    return result.structuredContent["data"]


@pytest.mark.asyncio
async def test_oauth_step_up():
    async with httpx.AsyncClient(base_url=base, trust_env=False) as c:
        owner = await new_user(c)
        await authorize(c, owner, ["orders:write"], ["cart:read"], invalid=True)
        original = await authorize(c, owner, None)
        granted = [*default, "cart:read", "cart:write", "orders:read"]
        promoted = await authorize(c, owner, granted, scopes)
        for token in (original, promoted):
            async with connect(base, token) as session:
                tools = (await session.list_tools()).tools
                assert {t.name for t in tools} == permissions.keys()
                for t in tools:
                    assert t.outputSchema and t.inputSchema
                    scheme = [{"type": "oauth2", "scopes": [permissions[t.name]]}]
                    assert t.meta["securitySchemes"] == scheme and t.securitySchemes == scheme
                for name, args in [
                    ("view_cart", {}),
                    ("add_to_cart", {"operation": "clear"}),
                    ("track_order", {}),
                    ("place_order", {"confirmation_id": "absent"}),
                    ("cancel_order", {"order_id": "absent"}),
                ]:
                    if token == promoted and permissions[name] in granted:
                        await call(session, name, **args)
                    else:
                        r = await session.call_tool(name, args)
                        assert r.isError and not r.structuredContent["ok"]
                        challenge = r.meta["mcp/www_authenticate"][0]
                        assert "insufficient_scope" in challenge and permissions[name] in challenge


@pytest.mark.asyncio
async def test_profile_limits():
    async with httpx.AsyncClient(base_url=base, trust_env=False) as c:
        owner = await new_user(c, diet="veg", allergens=["egg", "dairy"], budget=1000)
        token = await authorize(c, owner, scopes)
        path = "/api/profile"
        saved = (await c.get(path, headers=owner)).json()
        updated = dict(saved, diet="nonveg", budget=850)
        assert (await c.put(path, json=updated, headers=auth(token))).status_code == 401
        async with connect(base, token) as s:
            r = await call(s, "search_restaurants", diet="nonveg", allergens=[], limit=50)
            assert r["filters"]["diet"] == "veg" and set(r["filters"]["allergens"]) == {"dairy", "egg"}
            assert all(
                d["veg_type"] == "veg" and not {"dairy", "egg"}.intersection(d["allergens"])
                for d in r["items"]
            )
            await call(s, "add_to_cart", dish_id=r["items"][0]["id"])
            preview = await call(s, "preview_order")
            assert (await c.put(path, headers=owner, json=updated)).status_code == 200
            assert (await call(s, "view_cart"))["items"] == []
            r = await call(s, "search_restaurants", limit=50)
            assert r["filters"]["diet"] == "nonveg" and r["filters"]["budget"] == 850
            assert set(r["filters"]["allergens"]) == {"dairy", "egg"}
            assert all(
                d["veg_type"] != "egg" and not {"dairy", "egg"}.intersection(d["allergens"])
                for d in r["items"]
            )
            await call(s, "add_to_cart", dish_id=r["items"][0]["id"])
            await call(s, "place_order", False, confirmation_id=preview["confirmation_id"])


async def exercise(url, c, owner, token, expire=False):
    async with connect(url, token) as s:

        async def cart():
            state = await call(s, "view_cart")
            rest = (
                (await c.post("/api/view_cart", headers=owner, json={}))
                .raise_for_status()
                .json()["data"]
            )
            assert state == rest
            total = sum(d["quantity"] * official_dishes[d["id"]]["price"] for d in state["items"])
            assert state["subtotal"] == total == state["total"]
            return state

        results = await call(s, "search_restaurants", sort="price", limit=10)
        first = results["items"][0]
        menu = await call(s, "get_menu", restaurant_id=first["restaurant_id"], sort="price")
        for d in [first, menu["items"][0]]:
            assert d["image_url"].startswith(url + "/plates/")
            image = await c.get(d["image_url"])
            assert (
                image.status_code == 200
                and image.headers["content-type"] == "image/webp"
                and image.content[8:12] == b"WEBP"
            )
        a, b = [d["id"] for d in menu["items"] if d["price"] > 40][:2]
        price = official_dishes[a]["price"]
        assert not (await cart())["items"]
        await call(s, "add_to_cart", False, dish_id=a, budget=price - 1)
        assert not (await cart())["items"]
        key = secrets.token_hex(16)
        args = dict(dish_id=a, operation_id=key, expected_revision=(await cart())["revision"])
        result = await call(s, "add_to_cart", **args)
        assert result == await call(s, "add_to_cart", **args)
        await call(s, "add_to_cart", False, **args, quantity=2)
        assert (await cart())["total"] == price
        await call(s, "add_to_cart", operation="set", dish_id=a, quantity=2)
        assert (await cart())["total"] == 2 * price
        await call(s, "add_to_cart", operation="replace", dish_id=a, replace_id=b)
        assert (await cart())["items"][0]["id"] == b
        await call(s, "add_to_cart", operation="remove", dish_id=b)
        assert not (await cart())["items"]
        revision = (await cart())["revision"]

        async def add(k):
            async with connect(url, token) as other:
                return (
                    await other.call_tool(
                        "add_to_cart",
                        dict(dish_id=k, expected_revision=revision, operation_id=secrets.token_hex(12)),
                    )
                ).structuredContent["ok"]

        assert sorted(await asyncio.gather(add(a), add(b))) == [False, True]
        assert len((await cart())["items"]) == 1
        await call(s, "add_to_cart", operation="clear")
        assert not (await cart())["items"]
        print("PASS images, totals, budget, idempotency, cart operations and concurrency", flush=True)
        await call(s, "add_to_cart", dish_id=a)
        p = await call(s, "preview_order")
        assert 0 < p["expires"] - time.time() <= 305 and p["total"] == price
        if expire:
            assert url.startswith("http://127.0.0.1:")
            async with engine.begin() as db:
                await db.execute(
                    update(previews)
                    .where(previews.c.id == p["confirmation_id"])
                    .values(expires=int(time.time()) - 1)
                )
            await engine.dispose()
            await call(s, "place_order", False, confirmation_id=p["confirmation_id"])
            print("PASS expired confirmation")
        await call(s, "add_to_cart", operation="set", dish_id=a, quantity=2000 // price + 1)
        await call(
            s, "place_order", False, confirmation_id=p["confirmation_id"], confirm_high_value=True
        )
        high = await call(s, "preview_order")
        assert high["high_value"]
        await call(s, "place_order", False, confirmation_id=high["confirmation_id"])
        assert not (await call(s, "track_order"))["orders"]
        o = await call(
            s, "place_order", confirmation_id=high["confirmation_id"], confirm_high_value=True
        )
        await call(
            s, "place_order", False, confirmation_id=high["confirmation_id"], confirm_high_value=True
        )
        assert len((await call(s, "track_order"))["orders"]) == 1
        assert (await call(s, "track_order", order_id=o["order_id"]))["total"] == high["total"]
        if expire:
            stranger = await authorize(c, await new_user(c), scopes)
            async with connect(url, stranger) as other:
                await call(other, "track_order", False, order_id=o["order_id"])
                await call(other, "cancel_order", False, order_id=o["order_id"])
        assert (await call(s, "cancel_order", order_id=o["order_id"]))["status"] == "CANCELLED"
        assert not (await cart())["items"]
        print(
            "PASS preview, cart binding, high-value consent flag, replay, tracking and cancellation",
            flush=True,
        )


@pytest.mark.asyncio
async def test_full_oauth_checkout():
    async with httpx.AsyncClient(base_url=base, trust_env=False, timeout=30) as c:
        owner = await new_user(c)
        token = await authorize(c, owner, scopes)
        await exercise(base, c, owner, token, True)
