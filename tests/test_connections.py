"""MCP lifecycle and consent tests. Local isolated runner only."""

import base64
import hashlib
import os
import secrets
import time
from urllib.parse import parse_qs, urlsplit

import httpx
import jwt
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from sqlalchemy import update

from app.access import Provider
from app.db import connections, engine, secret

base = os.environ["BASE_URL"]


def auth(token):
    return {"Authorization": "Bearer " + token}


async def account(c):
    return auth(
        (await c.post("/api/eval/token", json={"city": "Mumbai"})).raise_for_status().json()["token"]
    )


@pytest.mark.asyncio
async def test_delegation():
    async with httpx.AsyncClient(base_url=base, trust_env=False, timeout=30) as c:
        a, b = await account(c), await account(c)

        async def new():
            r = await c.post(
                "/api/connections", headers=a, json=dict(scopes=["menu:read", "restaurants:read"])
            )
            return r.raise_for_status().json()["token"]

        token = await new()
        assert (await c.get("/api/profile", headers=auth(token))).status_code == 401
        assert (await c.post("/mcp", headers=auth("tg_invalid"))).status_code == 401
        async with (
            streamablehttp_client(base + "/mcp", headers=auth(token)) as (r, w, _),
            ClientSession(r, w) as s,
        ):
            init = await s.initialize()
            assert init.protocolVersion
            assert len((await s.list_tools()).tools) == 8
            data = (await s.call_tool("search_restaurants", {"query": "biryani"})).structuredContent
            assert data["ok"] and data["data"]["items"]
            blocked = (
                await s.call_tool("add_to_cart", {"dish_id": data["data"]["items"][0]["id"]})
            ).structuredContent
            assert not blocked["ok"]
        key = (await c.get("/api/connections", headers=a)).json()["grants"][0]["id"]
        path = "/api/connections/" + key
        assert (await c.delete(path, headers=b)).status_code == 404
        assert (await c.delete(path, headers=a)).status_code == 200
        assert (await c.post("/mcp", headers=auth(token))).status_code == 401
        token = await new()
        async with engine.begin() as db:
            await db.execute(
                update(connections)
                .where(connections.c.digest == hashlib.sha256(token.encode()).hexdigest())
                .values(expires=int(time.time()) - 10)
            )
        assert (await c.post("/mcp", headers=auth(token))).status_code == 401
        await engine.dispose()


@pytest.mark.asyncio
async def test_oauth():
    async with httpx.AsyncClient(base_url=base, trust_env=False, timeout=30) as c:
        a = await account(c)
        resource = base + "/mcp"
        assert (await c.get("/.well-known/oauth-protected-resource/mcp")).json()["resource"] == resource
        assert (await c.get("/.well-known/oauth-authorization-server")).json()[
            "code_challenge_methods_supported"
        ] == ["S256"]
        uri = "http://127.0.0.1:8891/callback"

        def reg(url):
            return dict(
                redirect_uris=[url], token_endpoint_auth_method="none", scope="menu:read cart:read"
            )

        assert (await c.post("/register", json=reg("https://example.org/invalid"))).status_code == 400
        cid = (await c.post("/register", json=reg(uri))).raise_for_status().json()["client_id"]
        verifier = secrets.token_urlsafe(48)
        challenge = (
            base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        )
        request = dict(
            client_id=cid,
            redirect_uri=uri,
            state="check",
            response_type="code",
            scope="cart:read",
            resource=resource,
            code_challenge_method="S256",
            code_challenge=challenge,
        )
        mismatch = dict(request, redirect_uri="http://127.0.0.1:8892/callback")
        assert (await c.get("/authorize", params=mismatch)).status_code == 400
        redirect = await c.get("/authorize", params=request)
        assert redirect.status_code in (302, 303, 307)
        key = parse_qs(urlsplit(redirect.headers["location"]).query)["ticket"][0]
        path = "/api/consent/" + key
        assert (await c.get(path)).status_code == 401
        assert (await c.get(path, headers=a)).json()["scopes"] == ["cart:read"]
        url = (await c.post(path + "/allow", headers=a)).json()["url"]
        assert (await c.post(path + "/allow", headers=a)).status_code == 400
        result = parse_qs(urlsplit(url).query)
        assert result["state"] == ["check"]
        body = dict(
            client_id=cid,
            redirect_uri=uri,
            code=result["code"][0],
            code_verifier=verifier,
            resource=resource,
            grant_type="authorization_code",
        )
        assert (
            await c.post("/token", data=dict(body, redirect_uri=mismatch["redirect_uri"]))
        ).status_code == 400
        assert (await c.post("/token", data=dict(body, resource=base))).status_code == 400
        assert (
            await c.post("/token", data=dict(body, code_verifier=secrets.token_urlsafe(48)))
        ).status_code == 400
        issued = await c.post("/token", data=body)
        assert issued.status_code == 200, issued.status_code
        assert (await c.post("/token", data=body)).status_code == 400
        async with (
            streamablehttp_client(resource, headers=auth(issued.json()["access_token"])) as (r, w, _),
            ClientSession(r, w) as s,
        ):
            await s.initialize()
            assert (await s.call_tool("view_cart", {})).structuredContent["ok"]
            assert not (await s.call_tool("track_order", {})).structuredContent["ok"]


@pytest.mark.asyncio
async def test_registration_identity():
    # Registration JWTs are client identifiers, never bearer access tokens.
    provider = Provider()
    meta = dict(
        redirect_uris=["http://127.0.0.1:8891/callback"],
        token_endpoint_auth_method="none",
        scope="menu:read",
    )
    claims = dict(meta=meta, aud="twiggy-registration")
    cid = jwt.encode(claims, secret, algorithm="HS256")
    assert await provider.get_client(cid)
    for payload, key in [
        (claims, secrets.token_urlsafe(48)),
        (dict(claims, aud="unrelated"), secret),
        (dict(claims, exp=1), secret),
    ]:
        assert await provider.get_client(jwt.encode(payload, key, algorithm="HS256")) is None
    async with httpx.AsyncClient(base_url=base, trust_env=False) as c:
        denied = await c.post("/mcp", headers=auth(cid))
        assert denied.status_code == 401 and "invalid_token" in denied.headers["www-authenticate"]
