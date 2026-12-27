"""Single authority for API and MCP operations. All prices in whole rupees."""

import hashlib
import json
import math
import os
import re
import secrets
import time
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select

from . import facts
from .artwork import art, origin
from .db import (
    center,
    cities,
    dishes,
    engine,
    logs,
    official_dishes,
    official_venues,
    orders,
    previews,
    receipts,
    users,
    venues,
)
from .ranking import ranked
from .recommendations import Occasion, recommend, venue_picks

Diet = Literal["veg", "jain", "nonveg", "eggetarian"]
known = {"peanut", "tree_nut", "dairy", "soy", "gluten", "egg", "shellfish"}


def normalize(values):
    out = set()
    for value in values:
        x = value.lower().strip().replace("-", "_").replace(" ", "_").removesuffix("s")
        if x == "nut":
            out.update(["peanut", "tree_nut"])
            continue
        x = {
            "milk": "dairy",
            "groundnut": "peanut",
            "soya": "soy",
            "wheat": "gluten",
            "treenut": "tree_nut",
        }.get(x, x)
        if x not in known:
            raise ValueError("Unsupported allergy. Cannot verify safety.")
        out.add(x)
    return sorted(out)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Constraints(Strict):
    diet: Diet = "nonveg"
    allergens: list[str] = Field(default=[], max_length=20)
    budget: int | None = Field(None, gt=0, le=100000)
    max_minutes: int | None = Field(None, gt=0, le=1440)
    _clean = field_validator("allergens")(normalize)


class Profile(Constraints):
    city: str
    name: str = Field("Guest", min_length=1, max_length=60)
    address: str = Field("City centre", min_length=1, max_length=250)
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)

    @field_validator("city")
    @classmethod
    def city_ok(cls, v):
        if v.title() not in cities:
            raise ValueError("Unsupported city")
        return v.title()

    @model_validator(mode="after")
    def pair(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError("Provide both coordinates")
        return self


def effective_limits(values):
    # Keep the stated ceiling for display. Enforce an exclusive bound in whole rupees.
    below = values.get("below")
    if not below:
        return values
    return dict(values, budget=min(values.get("budget") or below, below - 1))


class Search(Constraints):
    below: int | None = Field(None, ge=2, le=100000)
    occasion: Occasion | None = None
    fresh_only: bool = False
    preferred_families: list[str] = Field(default=[], max_length=12)
    recent_ids: list[str] = Field(default=[], max_length=100)
    favourite_ids: list[str] = Field(default=[], max_length=100)
    proximity: Literal["nearby", "nearest"] | None = None
    best_dish: bool = False
    min_dish_rating: float = Field(0, ge=0, le=5)
    max_dish_rating: float = Field(5, ge=0, le=5)
    max_rating: float = Field(5, ge=0, le=5)
    strict_rating: bool = False
    exclude_ids: list[str] = Field(default=[], max_length=50)
    scope: Literal["auto", "dish", "restaurant", "cuisine"] = "auto"
    query: str = Field("", max_length=120)
    city: str | None = None
    restaurant_id: str | None = None
    cuisine: str = ""
    min_price: int = Field(0, ge=0)
    max_price: int | None = Field(None, gt=0)
    min_rating: float = Field(0, ge=0, le=5)
    min_spice: int = Field(0, ge=0, le=5)
    max_spice: int = Field(5, ge=0, le=5)
    open_only: bool = True
    sort: Literal["rating", "price", "eta", "restaurant_rating", "value", "expensive", "spice"] = (
        "rating"
    )
    offset: int = Field(0, ge=0)
    limit: int = Field(10, ge=1, le=50)


class Menu(Search):
    restaurant_id: str = Field(pattern="^R[0-9]{3}$")
    limit: int = Field(25, ge=1, le=50)


class Change(Constraints):
    operation_id: str | None = Field(None, min_length=1, max_length=128)
    expected_revision: int | None = Field(None, ge=0)
    additional: dict[str, int] | None = Field(None, max_length=49)

    @field_validator("additional", mode="before")
    @classmethod
    def validate_lines(cls, value):
        if value is not None and (
            not isinstance(value, dict)
            or any(type(n) is not int or not 1 <= n <= 50 for n in value.values())
        ):
            raise ValueError("Invalid additional quantities")
        return value

    operation: Literal["add", "set", "replace", "remove", "clear"] = "add"
    dish_id: str | None = None
    replace_id: str | None = None
    quantity: int = Field(1, ge=1, le=50, strict=True)


class Empty(Strict):
    pass


class Confirm(Strict):
    confirmation_id: str = Field(min_length=1, max_length=100)
    confirm_high_value: bool = Field(False, strict=True)


class Track(Strict):
    order_id: str | None = None


class Cancel(Strict):
    order_id: str = Field(min_length=1, max_length=100)


class Result(BaseModel):
    ok: bool = True
    message: str
    data: dict[str, Any] = Field(default_factory=dict)


class Denied(Exception):
    pass


def require(check, reason):
    if not check:
        raise Denied(reason)


def distance_km(lat, lng, a, b):
    x, y, u, v = map(math.radians, (lat, lng, a, b))
    h = math.sin((x - u) / 2) ** 2 + math.cos(x) * math.cos(u) * math.sin((y - v) / 2) ** 2
    return 12742 * math.asin(math.sqrt(min(h, 1)))


def travel(lat, lng, a, b):
    return math.ceil(distance_km(lat, lng, a, b) * 60 / float(os.getenv("SPEED_KMH", "22")))


def combine(*rules):
    def minimum(key):
        return min((r[key] for r in rules if r.get(key) is not None), default=None)

    return dict(
        diet=min(
            (r.get("diet", "nonveg") for r in rules), key=["jain", "veg", "eggetarian", "nonveg"].index
        ),
        allergens=sorted(set().union(*(r.get("allergens", []) for r in rules))),
        budget=minimum("budget"),
        max_minutes=minimum("max_minutes"),
    )


def allowed(row, rule):
    typ = row["veg_type"]
    if typ not in {"veg", "nonveg", "egg"}:
        return False
    if rule["diet"] == "jain" and not row["jain_friendly"]:
        return False
    if rule["diet"] in ("veg", "jain") and typ != "veg":
        return False
    if rule["diet"] == "eggetarian" and typ == "nonveg":
        return False
    allergens = row["allergens"]
    if not isinstance(allergens, list) or not set(allergens) <= known:
        return False
    return not (set(rule["allergens"]) & (set(allergens) | ({"egg"} if typ == "egg" else set())))


async def catalog(c, p, ids=None, restaurant_id=None):
    r = venues.c
    stmt = (
        select(
            *[col for col in dishes.c if col.name not in ("created_at", "updated_at")],
            *[r[k].label("source_" + k) for k in ("description", "price_band")],
            r.name.label("restaurant"),
            r.cuisine,
            r.is_open,
            r.rating.label("restaurant_rating"),
            r.lat,
            r.lng,
            r.city,
            r.open_hours,
        )
        .join_from(dishes, venues)
        .where(r.city == p["city"])
    )
    if ids is not None:
        stmt = stmt.where(dishes.c.id.in_(ids))
    if restaurant_id:
        stmt = stmt.where(r.id == restaurant_id)
    loc = center(p["city"]) if p["lat"] is None else (p["lat"], p["lng"])
    for row in (await c.execute(stmt)).mappings():
        row = dict(row)
        dish = official_dishes.get(row["id"])
        venue = official_venues.get(row["restaurant_id"])
        fields = dict(
            id="restaurant_id",
            rating="restaurant_rating",
            name="restaurant",
            description="source_description",
            price_band="source_price_band",
        )
        require(
            dish
            and venue
            and all(row[k] == v for k, v in dish.items())
            and all(row[fields.get(k, k)] == v for k, v in venue.items()),
            "Catalogue record unavailable",
        )
        row.pop("source_description")
        row.pop("source_price_band")
        minutes = travel(loc[0], loc[1], row["lat"], row["lng"])
        yield dict(
            row,
            eta=row["prep_minutes"] + minutes,
            travel_minutes=minutes,
            eta_origin="city centre" if p["lat"] is None else "saved location",
        )


def tokens(text):
    parts = re.findall(r"[\w]+", text.casefold().replace("'s", ""))
    return [w.removesuffix("s") if len(w) > 3 else w for w in parts]


dish_terms = {w for row in official_dishes.values() for w in tokens(row["name"])}
venue_names = {r["name"].casefold() for r in official_venues.values()}
cuisines = {r["cuisine"].casefold() for r in official_venues.values()}


def matches(row, scope, query):
    q = query.strip().casefold()
    if not q:
        return True
    if q in (row["id"].casefold(), row["restaurant_id"].casefold()):
        return True
    terms = tokens(q)
    if not terms:
        return False
    if scope == "auto":
        if q in venue_names:
            scope = "restaurant"
        elif set(terms) & dish_terms:
            scope = "dish"
        elif q in cuisines:
            scope = "cuisine"
        else:
            scope = "any"
    fields = (
        ["name", "restaurant", "cuisine"] if scope == "any" else ["name" if scope == "dish" else scope]
    )
    return any(
        all(any(w == v or (len(w) >= 3 and v.startswith(w)) for v in tokens(row[k])) for w in terms)
        for k in fields
    )


def eligible_row(d, rule, a):
    if (a.open_only and not d["is_open"]) or not allowed(d, rule):
        return False
    if not a.min_price <= d["price"] <= min(a.max_price or 100000, rule["budget"] or 100000):
        return False
    if (
        not a.min_spice <= d["spice_level"] <= a.max_spice
        or d["id"] in a.exclude_ids
        or not a.min_rating <= d["restaurant_rating"] <= a.max_rating
        or not a.min_dish_rating <= d["rating"] <= a.max_dish_rating
        or (
            a.strict_rating
            and (d["rating"] == a.min_dish_rating or d["restaurant_rating"] == a.min_rating)
        )
        or d["eta"] > (rule["max_minutes"] or 99999)
    ):
        return False
    if a.cuisine.lower() not in d["cuisine"].lower():
        return False
    if not matches(d, a.scope, a.query):
        return False
    return True


async def discover(c, p, a):
    require(not a.city or a.city.title() == p["city"], "Update delivery city first")
    rule = combine(p, effective_limits(a.model_dump()))
    hits = []
    async for d in catalog(c, p, restaurant_id=a.restaurant_id):
        if not eligible_row(d, rule, a):
            continue
        hits.append(d)
    if a.sort == "restaurant_rating" and (a.proximity or a.best_dish):
        loc = center(p["city"]) if p["lat"] is None else (p["lat"], p["lng"])
        distances = {d["restaurant_id"]: distance_km(loc[0], loc[1], d["lat"], d["lng"]) for d in hits}
        hits = venue_picks(hits, a.proximity, a.best_dish, distances)
        if a.proximity:
            hits = [dict(d, distance_km=round(distances[d["restaurant_id"]], 2)) for d in hits]
    elif a.occasion and a.sort == "rating":
        hits = recommend(
            hits, a.occasion, a.recent_ids, a.favourite_ids, a.preferred_families, a.fresh_only
        )
        if (
            a.fresh_only
            and not (a.query or a.cuisine)
            and a.occasion in ("breakfast", "lunch", "dinner", "quick")
        ):
            hits = [d for d in hits if d["cuisine"].casefold() != "desserts"]
    else:
        hits = ranked(hits, a.sort)
    return Result(
        message=f"{len(hits)} matching dishes",
        data=dict(
            items=[
                dict(d, image_url=origin + art[d["id"]], image_type="representative illustration")
                for d in hits[a.offset : a.offset + a.limit]
            ],
            count=len(hits),
            filters=rule,
        ),
    )


async def summary(c, p, cart):
    lines = cart.get("lines", {})
    rule = combine(p, cart.get("rules", {}))
    items: list[dict] = []
    async for d in catalog(c, p, lines):
        require(d["is_open"], "Restaurant closed")
        require(allowed(d, rule), "Diet or allergy conflict")
        require(d["eta"] <= (rule["max_minutes"] or 99999), "Delivery estimate exceeds limit")
        require(
            not items or items[0]["restaurant_id"] == d["restaurant_id"],
            "Clear cart before changing restaurants",
        )
        q = lines[d["id"]]
        require(1 <= q <= 50, "Invalid quantity")
        items.append(dict(d, quantity=q, line_total=q * d["price"]))
    require(len(items) == len(lines), "Item unavailable in your city")
    # Preserve visible selection order, including after storage formats reorder object keys.
    sequence = cart.get("sequence") or sorted(lines)
    positions = {key: i for i, key in enumerate(sequence)}
    items.sort(key=lambda d: (positions.get(d["id"], len(sequence)), d["id"]))
    total = sum(i["line_total"] for i in items)
    require(
        not rule["budget"] or total <= rule["budget"],
        "Budget exceeded. Reduce quantity or explicitly change your budget.",
    )
    return dict(
        items=items,
        total=total,
        subtotal=total,
        eta=max((i["eta"] for i in items), default=0),
        high_value=total > 2000,
        filters=rule,
        address=p["address"],
        city=p["city"],
        checks_passed=True,
        warning="Based on listed allergens only. Cross-contact is unknown.",
    )


def timeline(o, now):
    duration = o.snapshot["eta"] * 60
    events = [
        dict(status=s, at=o.placed + duration * f)
        for s, f in zip(
            ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"],
            [0, 0.05, 0.15, 0.65, 1],
        )
        if o.placed + duration * f <= (o.cancelled or now)
    ]
    if o.cancelled:
        events.append(dict(status="CANCELLED", at=o.cancelled))
    return events


async def history(c, uid, oid=None, cancel=False):
    stmt = select(orders).where(orders.c.owner == uid).order_by(orders.c.placed.desc())
    if oid:
        stmt = stmt.where(orders.c.id == oid)
    result = []
    for o in (await c.execute(stmt)).all():
        now = time.time()
        events = timeline(o, now)
        if cancel:
            require(events[-1]["status"] in ("PLACED", "ACCEPTED"), "Cancellation unavailable")
            events.append(dict(status="CANCELLED", at=now))
        if events != o.history:
            await c.execute(
                orders.update()
                .where(orders.c.id == o.id)
                .values(history=events, cancelled=now if cancel else o.cancelled)
            )
        result.append(
            dict(
                order_id=o.id,
                status=events[-1]["status"],
                history=events,
                estimated_at=o.placed + o.snapshot["eta"] * 60,
                **o.snapshot,
            )
        )
    require(not oid or result, "Order not found")
    return Result(message="Order status", data=result[0] if oid else {"orders": result})


async def run(c, u, a):
    p = u.profile
    if isinstance(a, Search):
        return await discover(c, p, a)
    if isinstance(a, (Track, Cancel)):
        return await history(c, u.id, a.order_id, isinstance(a, Cancel))
    update = users.update().where(users.c.id == u.id)
    if isinstance(a, Change):
        lines = dict(u.cart.get("lines", {}))
        fingerprint = hashlib.sha256(
            json.dumps(a.model_dump(exclude={"expected_revision"}), sort_keys=True).encode()
        ).hexdigest()
        if a.operation_id:
            receipt = (
                await c.execute(
                    select(receipts).where(
                        receipts.c.owner == u.id, receipts.c.operation_id == a.operation_id
                    )
                )
            ).first()
            if receipt:
                require(receipt.payload == fingerprint, "Operation ID already used for a different edit")
                require(
                    receipt.after_revision == u.revision and receipt.lines == lines,
                    "Cart changed since that edit. Refresh before continuing.",
                )
                return Result(
                    message="Already applied",
                    data=dict(await summary(c, p, u.cart), revision=u.revision),
                )
        require(
            a.expected_revision is None or a.expected_revision == u.revision,
            "Cart changed. Refresh before continuing.",
        )
        require(
            not a.additional or (a.operation == "add" and a.dish_id not in a.additional), "Invalid batch"
        )
        key = a.dish_id
        if a.operation == "clear":
            lines.clear()
        else:
            require(key, "Specify dish_id")
            if a.operation != "add":
                require(key in lines, "Item not in cart")
            if a.operation in ("remove", "replace"):
                del lines[key]
            if a.operation == "replace":
                key = a.replace_id
                require(key and key not in lines, "Specify a different replacement")
            if a.operation != "remove":
                lines[key] = (lines.get(key, 0) if a.operation == "add" else 0) + a.quantity
        for extra, qty in (a.additional or {}).items():
            lines[extra] = lines.get(extra, 0) + qty
        prior = u.cart.get("sequence") or sorted(u.cart.get("lines", {}))
        sequence = list(dict.fromkeys([k for k in prior if k in lines] + list(lines)))
        cart = (
            dict(lines=lines, sequence=sequence, rules=combine(u.cart.get("rules", {}), a.model_dump()))
            if lines
            else {}
        )
        data = await summary(c, p, cart)
        await c.execute(update.values(cart=cart, revision=u.revision + 1))
        if a.operation_id:
            await c.execute(
                receipts.insert().values(
                    owner=u.id,
                    operation_id=a.operation_id,
                    payload=fingerprint,
                    before_revision=u.revision,
                    after_revision=u.revision + 1,
                    lines=lines,
                )
            )
        return Result(message="Cart updated", data=dict(data, revision=u.revision + 1))
    data = await summary(c, p, u.cart)
    if isinstance(a, Empty):
        return Result(message="Cart", data=dict(data, revision=u.revision))
    require(data["items"], "Cart is empty")
    now = time.time()
    if isinstance(a, Confirm):
        preview = (
            await c.execute(
                select(previews)
                .where(previews.c.id == a.confirmation_id, previews.c.owner == u.id)
                .with_for_update()
            )
        ).first()
        require(
            preview
            and not preview.used
            and preview.expires > now
            and preview.revision == u.revision
            and preview.snapshot == data,
            "Invalid or expired preview. Review again.",
        )
        require(
            not data["high_value"] or a.confirm_high_value, "Separate approval required above ₹2,000"
        )
        await c.execute(previews.update().where(previews.c.id == preview.id).values(used=True))
        oid = secrets.token_hex(10)
        await c.execute(
            orders.insert().values(
                id=oid,
                owner=u.id,
                confirmation=preview.id,
                snapshot=data,
                placed=now,
                history=[dict(status="PLACED", at=now)],
            )
        )
        await c.execute(update.values(cart={}, revision=u.revision + 1))
        return await history(c, u.id, oid)
    cid = secrets.token_urlsafe(24)
    await c.execute(
        previews.insert().values(
            id=cid, owner=u.id, revision=u.revision, snapshot=data, expires=now + 300
        )
    )
    return Result(
        message="Review and explicitly confirm" + (" twice" if data["high_value"] else ""),
        data=dict(data, confirmation_id=cid, expires=now + 300),
    )


class Preview(Strict):
    pass


tools = {
    "search_restaurants": (
        Search,
        "Find matching dishes with restaurant details. Use scope=dish for food and restaurant for venue names, structured filters for constraints. Prices in INR.",
    ),
    "get_menu": (Menu, "Show matching menu for Rxxx with dietary labels, allergens and ETA."),
    "add_to_cart": (
        Change,
        "Edit one restaurant cart. For replace give old dish_id and new replace_id. Include budget and restrictions. Reuse operation_id on retries. Additional maps other dish IDs to quantities for an atomic add.",
    ),
    "view_cart": (Empty, "Inspect current items, delivery, checks and total."),
    "preview_order": (
        Preview,
        "Review the exact cart. Show details and wait for explicit user consent.",
    ),
    "place_order": (
        Confirm,
        "Consume a preview only after explicit consent. Above INR 2000 obtain a second approval before setting confirm_high_value.",
    ),
    "track_order": (Track, "Read an owned order timeline or omit order_id for history."),
    "cancel_order": (Cancel, "Cancel an explicitly requested owned order before preparation."),
}


async def execute(uid, name, args):
    start = time.monotonic()
    async with engine.begin() as c:
        if engine.dialect.name == "sqlite":
            await c.exec_driver_sql("BEGIN IMMEDIATE")
        u = (await c.execute(select(users).where(users.c.id == uid).with_for_update())).one()
        try:
            result = await run(c, u, args)
        except Denied as e:
            result = Result(ok=False, message=str(e))
        if result.ok and not facts.valid(result.data):
            facts.event("tool", name, False, (time.monotonic() - start) * 1000)
            raise Denied("Catalogue verification failed")
        facts.event("tool", name, result.ok, (time.monotonic() - start) * 1000)
        await c.execute(
            logs.insert().values(
                owner=uid, tool=name, ok=result.ok, ms=int((time.monotonic() - start) * 1000)
            )
        )
        return result
