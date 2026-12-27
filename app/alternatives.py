"""Never substitute silently. Keep hard filters and return a choice, not a cart."""


async def options(call, filters, quantity, total, recent=None):
    criteria = {
        k: v for k, v in filters.items() if k not in ("query", "cuisine", "sort", "limit", "offset")
    }
    words = filters.get("query", "").split()
    queries = words if 1 < len(words) <= 4 else []
    if filters.get("cuisine") or (words and len(words) == 1):
        queries.append("")
    for query in queries:
        if recent is not None:
            criteria.update(occasion=filters.get("occasion") or "general", recent_ids=recent[:100])
        response = await call(
            "search_restaurants",
            **criteria,
            query=query,
            sort="rating" if recent is not None else "price",
            limit=50,
        )
        cap = response["filters"]["budget"]
        seen = set()
        items = []
        rows = response["items"]
        if recent is not None:
            rows = sorted(rows, key=lambda d: d["cuisine"].casefold() in {"desserts", "street food"})
        for d in rows:
            label = d["name"].split(" (")[0]
            if label in seen or (cap and total + d["price"] * quantity > cap):
                continue
            seen.add(label)
            items.append(d)
            if len(items) == 3:
                break
        if items:
            return items
    return []
