"""Presentation checks for catalogue snapshots. Never read client-provided prices."""

import hashlib
import json
import logging

from .db import manifest, official_dishes, official_venues


def event(source, operation, ok, ms):
    # Bounded, allowlisted fields only. No arguments, identifiers or exception strings.
    if source not in {"agent", "tool", "group", "speech", "display"}:
        return
    operations = {
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
        "create",
        "join",
        "share",
        "view",
        "remove",
        "withdraw",
        "confirm",
        "close",
        "invite",
        "revoke",
        "preview",
        "playback",
        "render",
        "read",
        "write",
        "clarify",
    }
    logging.getLogger("twiggy").info(
        "source=%s operation=%s ok=%s ms=%d",
        source,
        operation if operation in operations else "other",
        bool(ok),
        max(0, int(ms)),
    )


def row_ok(d):
    dish = official_dishes.get(d["id"])
    venue = official_venues.get(d["restaurant_id"])
    if not dish or not venue or any(d[k] != v for k, v in dish.items()):
        return False
    for k in ("name", "rating", "cuisine", "lat", "lng", "city", "is_open", "open_hours"):
        if d[{"name": "restaurant", "rating": "restaurant_rating"}.get(k, k)] != venue[k]:
            return False
    if type(d["eta"]) is not int or d["eta"] < dish["prep_minutes"]:
        return False
    if "travel_minutes" in d and d["eta"] != dish["prep_minutes"] + d["travel_minutes"]:
        return False
    if "quantity" in d or "line_total" in d:
        return (
            type(d["quantity"]) is int
            and 1 <= d["quantity"] <= 50
            and d["line_total"] == d["price"] * d["quantity"]
        )
    return True


def valid(data):
    try:
        rows = data.get("items", [])
        if not all(row_ok(d) for d in [*rows, *data.get("candidates", [])]):
            return False
        if "total" in data:
            total = sum(d["line_total"] for d in rows)
            if (
                total != data["total"]
                or total != data.get("subtotal", total)
                or data.get("high_value", total > 2000) != (total > 2000)
            ):
                return False
            if data["eta"] != max((d["eta"] for d in rows), default=0):
                return False
            if "members" in data and sum(m["total"] for m in data["members"]) != total:
                return False
        if "preview" in data and (
            not valid(data["preview"])
            or any(data[k] != data["preview"][k] for k in ("items", "total", "eta"))
        ):
            return False
        return all(valid(o) for o in data.get("orders", []))
    except (KeyError, TypeError, AttributeError):
        return False


def provenance(answer):
    data = answer["data"]
    rows = data.get("items", []) + data.get("candidates", [])
    # Detect changed display text or values on re-render, including captions used by speech.
    content = [
        answer["kind"],
        answer["text"],
        rows,
        data.get("total"),
        data.get("eta"),
        data.get("quantity"),
        answer.get("filters"),
    ]
    return dict(
        catalogue=manifest,
        records=[[d["id"], d["restaurant_id"]] for d in rows],
        formulas=dict(eta="prep_minutes + travel_minutes", total="sum(price * quantity)"),
        digest=hashlib.sha256(
            json.dumps(content, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest(),
    )


def checked(answer):
    if not valid(answer["data"]):
        return False
    return "source" not in answer or answer["source"] == provenance(answer)


def spoken(answer):
    if not checked(answer) or "source" not in answer:
        raise ValueError("Unverified answer")
    data = answer["data"]
    if "total" in data:
        lines = [
            f"{d['quantity']} times {d['name']} for {d['line_total']} rupees" for d in data["items"]
        ]
        return ". ".join(
            [
                *lines,
                f"Total {data['total']} rupees. Estimated delivery {data['eta']} minutes.",
                "Review before confirming." if answer["kind"] in ("preview", "second") else "",
            ]
        )
    if data.get("items"):
        return ". ".join(
            f"{d['name']} from {d['restaurant']}, {d['price']} rupees per portion, rated {d['rating']} out of five, estimated {d['eta']} minutes"
            for d in data["items"][:4]
        )
    return answer["text"]
