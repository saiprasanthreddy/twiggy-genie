"""MCP-only delegated access. OAuth state is deliberately transient on the single worker."""

import hashlib
import re
import secrets
import time
from collections import OrderedDict
from contextvars import ContextVar
from urllib.parse import urlsplit

import jwt
from fastapi import Depends, HTTPException
from fastapi.responses import JSONResponse
from mcp.server.auth.provider import (
    AuthorizationCode,
    AuthorizeError,
    OAuthAuthorizationServerProvider,
    TokenError,
    construct_redirect_uri,
)
from mcp.server.auth.routes import create_auth_routes, create_protected_resource_routes
from mcp.shared.auth import OAuthClientInformationFull, OAuthClientMetadata, OAuthToken
from pydantic import AnyHttpUrl, Field
from sqlalchemy import select
from starlette.routing import Route

from .artwork import origin
from .commerce import Strict
from .db import connections, engine, logs, production, secret, users

resource = origin + "/mcp"
permissions = dict(
    search_restaurants="restaurants:read",
    get_menu="menu:read",
    view_cart="cart:read",
    add_to_cart="cart:write",
    preview_order="cart:read",
    place_order="orders:write",
    track_order="orders:read",
    cancel_order="orders:write",
)
scopes = sorted(set(permissions.values()))
# Advertise the complete ordering workflow. This is a request, never a grant.
ordering_scope = " ".join(scopes)
default = ["restaurants:read", "menu:read"]
active: ContextVar[frozenset | None] = ContextVar("scopes", default=None)


# UI hints only. Never merge these into offered, selected or granted permissions.
client_label: ContextVar[str] = ContextVar("client_label", default="")
prompts: OrderedDict[tuple[str, str, str], float] = OrderedDict()


def missing_permissions(uid, label):
    now = time.monotonic()
    while prompts and next(iter(prompts.values())) <= now:
        prompts.popitem(last=False)
    return [scope for scope in scopes if (uid, label, scope) in prompts]


def first_challenge(uid, needed):
    # Reissuing the same narrow token must not restart the auth dialog.
    label = client_label.get()
    if needed in missing_permissions(uid, label):
        return False
    prompts[uid, label, needed] = time.monotonic() + 600
    if len(prompts) > 4096:
        prompts.popitem(last=False)
    return True


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Consent(Strict):
    scopes: list[str] | None = Field(None, min_length=1, max_length=len(scopes))


class Grant(Strict):
    scopes: list[str] = Field(min_length=1, max_length=6)
    replace: str | None = None


async def mint(uid, label, allowed, replace=None, lifetime=86400, version=None):
    if not allowed or not set(allowed) <= set(scopes):
        raise HTTPException(400, "Invalid scope")
    raw = "tg_" + secrets.token_urlsafe(36)
    expires = int(time.time()) + lifetime
    async with engine.begin() as c:
        current = await c.scalar(select(users.c.version).where(users.c.id == uid).with_for_update())
        if current is None or (version is not None and version != current):
            raise TokenError("invalid_grant")
        if replace:
            old = await c.scalar(
                connections.delete()
                .where(connections.c.id == replace, connections.c.owner == uid)
                .returning(connections.c.id)
            )
            if not old:
                raise HTTPException(404, "Unknown connection")
        await c.execute(
            connections.insert().values(
                id=secrets.token_hex(16),
                owner=uid,
                label=label,
                digest=digest(raw),
                version=current,
                expires=expires,
                scopes=allowed,
            )
        )
    return dict(token=raw, expires=expires)


async def delegated(raw):
    async with engine.connect() as c:
        return (
            await c.execute(
                select(connections)
                .join(users, users.c.id == connections.c.owner)
                .where(
                    connections.c.digest == digest(raw),
                    connections.c.expires > int(time.time()),
                    connections.c.version == users.c.version,
                )
            )
        ).first()


pending: dict = {}
codes: dict = {}


def expire():
    now = time.time()
    for bucket in (pending, codes):
        for k in list(bucket):
            if bucket[k][0] <= now:
                bucket.pop(k)
    if len(pending) >= 500:
        raise HTTPException(429, "Too many connection requests")


def callback(uri):
    if re.fullmatch(
        r"https://(?:claude\.ai/api/mcp/auth_callback|chatgpt\.com/(?:connector/oauth/[\w-]+|connector_platform_oauth_redirect))",
        uri,
    ):
        return True
    return not production and bool(re.fullmatch(r"http://127\.0\.0\.1:\d{1,5}/callback", uri))


class Provider(OAuthAuthorizationServerProvider):
    """Use the SDK handlers only for authorization and exchange. Registration and grant revocation are separate."""

    async def exchange_refresh_token(self, *args, **kwargs):
        raise TokenError("unsupported_grant_type")

    async def register_client(self, *args, **kwargs):
        raise NotImplementedError("Use public client registration")

    async def load_access_token(self, *args, **kwargs):
        return None

    async def revoke_token(self, *args, **kwargs):
        raise NotImplementedError("Revoke through the account")

    async def get_client(self, client_id):
        try:
            claims = jwt.decode(client_id, secret, algorithms=["HS256"], audience="twiggy-registration")
            return OAuthClientInformationFull.model_validate(dict(claims["meta"], client_id=client_id))
        except (jwt.InvalidTokenError, KeyError, ValueError):
            return None

    async def authorize(self, client, params):
        expire()
        if (
            params.resource != resource
            or not re.fullmatch("[A-Za-z0-9_-]{43}", params.code_challenge)
            or not params.redirect_uri_provided_explicitly
        ):
            raise AuthorizeError(
                "invalid_request", "Use S256, an explicit redirect and the MCP resource URL."
            )
        if not callback(str(params.redirect_uri)):
            raise AuthorizeError("invalid_request")
        key = secrets.token_urlsafe(32)
        # Registration is a ceiling. Only an authorization request and the user's
        # approval issue a credential. Older restricted registrations stay restricted.
        registered = set((client.scope or "").split())
        offered = set(params.scopes) if params.scopes is not None else registered
        if not offered or not offered <= registered <= set(scopes):
            raise AuthorizeError("invalid_scope", "Select a supported permission.")
        selected = offered if params.scopes is not None else offered.intersection(default)
        pending[key] = (time.time() + 300, client.client_id, params, sorted(offered), sorted(selected))
        return origin + "/connect?ticket=" + key

    async def load_authorization_code(self, client, authorization_code):
        item = codes.get(digest(authorization_code))
        if item and item[0] > time.time() and item[1].client_id == client.client_id:
            return item[1]
        return None

    async def exchange_authorization_code(self, client, authorization_code):
        item = codes.pop(digest(authorization_code.code), None)
        if not item or item[0] <= time.time() or item[1].client_id != client.client_id:
            raise TokenError("invalid_grant")
        code = item[1]
        issued = await mint(
            code.subject,
            urlsplit(str(code.redirect_uri)).netloc,
            code.scopes,
            lifetime=3600,
            version=item[2],
        )
        return OAuthToken(
            access_token=issued["token"],
            token_type="Bearer",
            expires_in=3600,
            scope=" ".join(code.scopes),
        )

    async def load_refresh_token(self, *args, **kwargs):
        return None


def install_access(app, authenticate):
    @app.get("/api/connections")
    async def listing(uid=Depends(authenticate)):
        async with engine.connect() as c:
            rows = (
                (
                    await c.execute(
                        select(
                            connections.c.id,
                            connections.c.label,
                            connections.c.scopes,
                            connections.c.expires,
                        )
                        .join(users, users.c.id == connections.c.owner)
                        .where(
                            connections.c.owner == uid,
                            connections.c.version == users.c.version,
                            connections.c.expires > time.time(),
                        )
                    )
                )
                .mappings()
                .all()
            )
            history = (
                (
                    await c.execute(
                        select(logs.c.tool, logs.c.ok, logs.c.created_at)
                        .where(logs.c.owner == uid)
                        .order_by(logs.c.id.desc())
                        .limit(8)
                    )
                )
                .mappings()
                .all()
            )
            return dict(grants=rows, history=history)

    @app.post("/api/connections")
    async def issue_grant(body: Grant, uid=Depends(authenticate)):
        return JSONResponse(
            await mint(uid, "Personal bearer", body.scopes, body.replace),
            headers={"Cache-Control": "no-store"},
        )

    @app.delete("/api/connections/{key}")
    async def revoke(key: str, uid=Depends(authenticate)):
        async with engine.begin() as c:
            row = await c.scalar(
                connections.delete()
                .where(connections.c.owner == uid, connections.c.id == key)
                .returning(connections.c.id)
            )
            if not row:
                raise HTTPException(404, "Unknown connection")
        return {"revoked": True}

    @app.get("/api/consent/{key}")
    async def info(key: str, uid=Depends(authenticate)):
        expire()
        if key not in pending:
            raise HTTPException(400, "Expired connection request")
        _, _, params, offered, selected = pending[key]
        uri = str(params.redirect_uri)
        return JSONResponse(
            dict(
                redirect=uri,
                scopes=selected,
                available=offered,
                missing=missing_permissions(uid, urlsplit(uri).netloc),
            ),
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/consent/{key}/{decision}")
    async def approve(key: str, decision: str, body: Consent | None = None, uid=Depends(authenticate)):
        expire()
        item = pending.pop(key, None)
        if not item:
            raise HTTPException(400, "Expired connection request")
        _, cid, params, offered, selected = item
        uri = str(params.redirect_uri)
        if decision != "allow":
            return dict(url=construct_redirect_uri(uri, state=params.state, error="access_denied"))
        approved = sorted(set(body.scopes if body is not None and body.scopes is not None else selected))
        if not approved or not set(approved).issubset(offered):
            raise HTTPException(400, "Select permissions from the requested scopes.")
        async with engine.connect() as c:
            version = await c.scalar(select(users.c.version).where(users.c.id == uid))
        raw = secrets.token_urlsafe(32)
        code = AuthorizationCode(
            code=raw,
            scopes=approved,
            client_id=cid,
            subject=uid,
            expires_at=time.time() + 90,
            resource=resource,
            code_challenge=params.code_challenge,
            redirect_uri=params.redirect_uri,
            redirect_uri_provided_explicitly=True,
        )
        codes[digest(raw)] = (code.expires_at, code, version)
        return JSONResponse(
            dict(url=construct_redirect_uri(uri, state=params.state, code=raw)),
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/.well-known/oauth-authorization-server")
    async def metadata():
        return dict(
            issuer=str(issuer),
            authorization_endpoint=origin + "/authorize",
            registration_endpoint=origin + "/register",
            token_endpoint=origin + "/token",
            token_endpoint_auth_methods_supported=["none"],
            scopes_supported=scopes,
            response_types_supported=["code"],
            grant_types_supported=["authorization_code"],
            code_challenge_methods_supported=["S256"],
        )

    @app.post("/register")
    async def register(body: OAuthClientMetadata):
        uris = [str(u) for u in body.redirect_uris or []]
        if len(uris) != 1 or not callback(uris[0]) or body.token_endpoint_auth_method != "none":
            return JSONResponse({"error": "invalid_client_metadata"}, 400)
        # A scope-omitting client can request individual scopes later. This is
        # only client metadata, never an access token or an automatic grant.
        requested = scopes if body.scope is None else body.scope.split()
        if not requested or not set(requested) <= set(scopes):
            return JSONResponse({"error": "invalid_client_metadata"}, 400)
        data = dict(
            redirect_uris=uris,
            scope=" ".join(sorted(set(requested))),
            token_endpoint_auth_method="none",
            grant_types=["authorization_code"],
            response_types=["code"],
        )
        cid = jwt.encode(
            {"aud": "twiggy-registration", "nonce": secrets.token_hex(12), "meta": data},
            secret,
            algorithm="HS256",
        )
        return JSONResponse(dict(data, client_id=cid), 201)

    issuer = AnyHttpUrl(origin)
    protected = create_protected_resource_routes(AnyHttpUrl(resource), [issuer], scopes, "Twiggy Genie")
    app.router.routes.extend(protected)
    app.router.routes.append(
        Route(
            "/.well-known/oauth-protected-resource",
            endpoint=protected[0].endpoint,
            methods=["GET", "OPTIONS"],
        )
    )
    for route in create_auth_routes(Provider(), issuer):
        if route.path in ("/authorize", "/token"):
            app.router.routes.append(route)
