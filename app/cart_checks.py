"""Compare actual cart deltas, not just a tool status or monetary total."""


def lines(cart):
    return {r["id"]: r["quantity"] for r in cart["items"]}


def verified(before, change, result, current):
    if not result or not current or result != current:
        return False
    expected = lines(before)
    op = change.get("operation", "add")
    key = change.get("dish_id")
    if op == "clear":
        expected.clear()
    else:
        if op in ("remove", "replace"):
            if key not in expected:
                return False
            del expected[key]
            key = change.get("replace_id")
        if op != "remove":
            expected[key] = (expected.get(key, 0) if op == "add" else 0) + change.get("quantity", 1)
        for k, v in (change.get("additional") or {}).items():
            expected[k] = expected.get(k, 0) + v
    return (
        current["revision"] == before["revision"] + 1
        and lines(current) == expected
        and current["total"] == sum(d["price"] * d["quantity"] for d in current["items"])
    )


def batch(rows):
    first, *others = rows
    return dict(
        dish_id=first["id"],
        quantity=first.get("quantity", 1),
        additional={r["id"]: r.get("quantity", 1) for r in others},
    )
