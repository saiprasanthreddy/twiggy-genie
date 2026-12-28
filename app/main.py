import asyncio
import logging
import mimetypes
import re
import secrets
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field
from sqlalchemy import select, true
from sqlalchemy.exc import IntegrityError

from . import access, context
from .agent import respond
from .commerce import Change, Menu, Profile, Result, Search, Strict, execute, tools
from .db import engine, messages, secret, seed, users, verify_catalog
from .groups import install
from .server import identity, mcp, transport
from .startup import initialize
from .web import mount


@asynccontextmanager
async def life(app):
    await initialize(seed)
    async with mcp.session_manager.run():
        yield
    await engine.dispose()


app = FastAPI(title="Twiggy Commerce", lifespan=life)
hasher = PasswordHasher()
rates: dict[tuple, deque] = defaultdict(deque)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    logging.warning("Validation failed for %d fields", len(exc.errors()))
    return JSONResponse(
        {"detail": "Check input fields, city, supported allergies and password length."}, 422
    )


@app.exception_handler(Exception)
async def internal(request, exc):
    logging.error('{"error":"%s"}', type(exc).__name__)
    return JSONResponse({"detail": "Service unavailable"}, 500)


async def authenticate(request: Request):
    kind, _, raw = request.headers.get("authorization", "").partition(" ")
    try:
        if kind.lower() != "bearer":
            raise jwt.InvalidTokenError()
        payload = jwt.decode(raw, secret, algorithms=["HS256"], options={"require": ["exp", "sub", "v"]})
        async with engine.connect() as c:
            version = await c.scalar(select(users.c.version).where(users.c.id == payload["sub"]))
        if version is None or version != payload["v"]:
            raise jwt.InvalidTokenError()
        return payload["sub"]
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Sign in again") from None


@app.middleware("http")
async def guard(request, call_next):
    path = request.url.path
    if path.startswith("/plates/"):
        response = await call_next(request)
        if response.status_code == 200:
            response.headers["Cache-Control"] = "public, max-age=604800"
        return response
    if path in ("/token", "/register", "/authorize", "/mcp", "/mcp/"):
        if int(request.headers.get("content-length") or 0) > 131072:
            return JSONResponse({"error": "request_too_large"}, 413)
        if path == "/token" and request.method == "POST":
            from urllib.parse import parse_qs

            fields = parse_qs((await request.body()).decode("utf8", "replace"), keep_blank_values=True)
            if fields.get("resource") != [access.resource]:
                return JSONResponse({"error": "invalid_target"}, 400)
    if path.startswith(("/api/", "/mcp")) or path in ("/token", "/register", "/authorize"):
        key = (
            request.client.host if request.client else "local",
            path
            if path
            in (
                "/api/login",
                "/api/signup",
                "/api/eval/token",
                "/token",
                "/register",
                "/authorize",
                "/api/connections",
            )
            else "other",
        )
        q = rates[key]
        now = time.monotonic()
        while q and q[0] < now - 60:
            q.popleft()
        if len(q) >= (180 if key[1] == "/api/eval/token" else 30 if key[1] != "other" else 6000):
            return JSONResponse({"detail": "Try again shortly"}, 429)
        q.append(now)
    if path.rstrip("/") == "/mcp":
        try:
            raw = request.headers.get("authorization", "").split()
            allowed = None
            if len(raw) == 2 and raw[0].lower() == "bearer" and raw[1].startswith("tg_"):
                grant = await access.delegated(raw[1])
                if not grant:
                    raise HTTPException(401)
                uid = grant.owner
                allowed = frozenset(grant.scopes)
            else:
                uid = await authenticate(request)
        except HTTPException:
            challenge = (
                f'Bearer resource_metadata="{access.origin}/.well-known/oauth-protected-resource/mcp", '
                f'scope="{access.ordering_scope}"'
            )
            if raw:
                challenge += (
                    ', error="invalid_token", error_description="Expired, revoked or invalid token"'
                )
            return JSONResponse(
                {"detail": "Bearer required"},
                401,
                headers={"WWW-Authenticate": challenge},
            )
        label = access.client_label.set(grant.label if allowed is not None else "")
        granted = access.active.set(allowed)
        token = identity.set(uid)
        try:
            return await call_next(request)
        finally:
            identity.reset(token)
            access.active.reset(granted)
            access.client_label.reset(label)
    return await call_next(request)


access.install_access(app, authenticate)
app.router.routes.extend(transport.routes)


@app.get("/health/live")
async def live():
    return {"live": True}


@app.get("/health/ready")
async def ready():
    async with engine.connect() as c:
        try:
            await verify_catalog(c)
        except ValueError:
            raise HTTPException(503, "Catalogue integrity check failed") from None
    return {"ready": True}


class Login(Strict):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=200)
    password: str = Field(min_length=8, max_length=128)


class Signup(Login):
    profile: Profile


def issue(uid, v=0):
    return {
        "token": jwt.encode(dict(sub=uid, v=v, exp=int(time.time()) + 86400), secret, algorithm="HS256")
    }


async def create(p, email=None, password=None):
    uid = secrets.token_hex(16)
    try:
        async with engine.begin() as c:
            await c.execute(
                users.insert().values(id=uid, email=email, password=password, profile=p.model_dump())
            )
    except IntegrityError:
        raise HTTPException(409, "Account already exists") from None
    return issue(uid)


@app.post("/api/eval/token")
async def evaluation(profile: Profile):
    return await create(profile)


@app.post("/api/signup")
async def signup(a: Signup):
    return await create(a.profile, a.email.lower(), await asyncio.to_thread(hasher.hash, a.password))


@app.post("/api/login")
async def login(a: Login):
    async with engine.connect() as c:
        u = (await c.execute(select(users).where(users.c.email == a.email.lower()))).first()
    if u:
        try:
            await asyncio.to_thread(hasher.verify, u.password, a.password)
            return issue(u.id, u.version)
        except VerificationError:
            pass
    raise HTTPException(401, "Invalid credentials")


@app.post("/api/logout")
async def logout(uid=Depends(authenticate)):
    async with engine.begin() as c:
        await c.execute(users.update().where(users.c.id == uid).values(version=users.c.version + 1))
    return {"ok": True}


@app.get("/api/profile")
async def profile(uid=Depends(authenticate)):
    async with engine.connect() as c:
        return await c.scalar(select(users.c.profile).where(users.c.id == uid))


@app.put("/api/profile")
async def save(p: Profile, uid=Depends(authenticate)):
    async with context.guard(uid), engine.begin() as c:
        await context.invalidate(c, uid)
        await c.execute(
            users.update()
            .where(users.c.id == uid)
            .values(profile=p.model_dump(), cart={}, revision=users.c.revision + 1)
        )
    return p


def endpoint(name, model, description):

    async def call(request: Request, a, uid=Depends(authenticate)) -> Result:
        if isinstance(a, Change) and (key := request.headers.get("Idempotency-Key")):
            if len(key) > 128 or (a.operation_id and key != a.operation_id):
                raise HTTPException(400, "Invalid operation key")
            a = a.model_copy(update={"operation_id": key})
        return await execute(uid, name, a)

    call.__annotations__["a"] = model
    app.post("/api/" + name, name=name, description=description)(call)


for name, (model, description) in tools.items():
    endpoint(name, model, description)


@app.get("/api/messages")
async def conversations(thread: str | None = None, uid=Depends(authenticate)):
    async with engine.connect() as c:
        rows = (
            (
                await c.execute(
                    select(messages.c.thread, messages.c.question, messages.c.answer)
                    .where(
                        messages.c.owner == uid,
                        messages.c.thread == thread if thread is not None else true(),
                    )
                    .order_by(messages.c.id.desc())
                    .limit(50)
                )
            )
            .mappings()
            .all()
        )
        return list(reversed(rows))


@app.get("/api/conversation")
async def current_conversation(thread: str, uid=Depends(authenticate)):
    async with context.guard(uid):
        async with engine.connect() as c:
            h = await context.head(c, uid, thread)
        return dict(version=h.version if h else "", rows=await conversations(thread, uid))


@app.get("/api/market")
async def market(uid=Depends(authenticate)):
    from .commerce import catalog, combine, distance_km, eligible_row
    from .db import center

    p = await profile(uid)
    point = center(p["city"]) if p["lat"] is None else (p["lat"], p["lng"])
    search = Search.model_validate({"open_only": False})
    async with engine.connect() as c:
        return {
            "items": [
                dict(d, distance_km=round(distance_km(point[0], point[1], d["lat"], d["lng"]), 2))
                async for d in catalog(c, p)
                if eligible_row(d, combine(p), search)
            ]
        }


class Browse(Strict):
    thread: str = Field(min_length=1, max_length=80)
    context_version: str = Field(max_length=32)
    search: Search
    menu: bool = False


@app.post("/api/browse")
async def browse(a: Browse, uid=Depends(authenticate)):
    async with context.guard(uid):
        async with engine.connect() as c:
            h = await context.head(c, uid, a.thread)
        if (h.version if h else "") != a.context_version:
            raise HTTPException(409, "Conversation changed. Refresh first.")
        _, latest, _ = await context.load(uid, a.thread, await profile(uid))
        avoid = latest.get("thread_allergens", [])
        a.search.allergens = sorted(set(a.search.allergens + avoid))
        name = "get_menu" if a.menu else "search_restaurants"
        if a.menu and not re.fullmatch(r"R[0-9]{3}", a.search.restaurant_id or ""):
            raise HTTPException(422, "Choose a restaurant.")
        filters = a.search.model_dump(exclude_unset=True)
        result = await execute(uid, name, Menu(**filters) if a.menu else a.search)
        if not result.ok:
            return result
        filters.pop("limit", None)
        filters.pop("offset", None)
        answer = dict(
            kind="suggest",
            text=result.message,
            thread_allergens=avoid,
            data=result.data,
            filters=filters,
            trace=[dict(tool=name, ok=True)],
            model="rules",
        )
        await context.record(uid, a.thread, "Menu" if a.menu else "Explore", answer)
        result.data["context_version"] = answer["context_version"]
        return result


class Chat(Strict):
    context_version: str | None = Field(None, max_length=32)
    text: str = Field(min_length=1, max_length=600)
    thread: str = Field("main", min_length=1, max_length=80)


@app.post("/api/chat")
async def chat(request: Request, a: Chat, uid=Depends(authenticate)):
    return await respond(
        uid,
        request.headers["authorization"].split()[1],
        await profile(uid),
        a.text,
        a.thread,
        context_version=a.context_version,
        operation_id=request.headers.get("Idempotency-Key"),
    )


install(app, authenticate)
app.mount("/voice", StaticFiles(directory=Path(__file__).with_name("voice_assets")), name="voice")
mimetypes.add_type("image/webp", ".webp")
app.mount("/plates", StaticFiles(directory=Path(__file__).with_name("plates")), name="plates")
mount(app)
