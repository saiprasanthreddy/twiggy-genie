"""Never substitute silently. Keep hard filters and return a choice, not a cart."""


async def options(call, filters, quantity, total):
    criteria = {
        k: v for k, v in filters.items() if k not in ("query", "cuisine", "sort", "limit", "offset")
    }
    words = filters.get("query", "").split()
    queries = words if 1 < len(words) <= 4 else []
    if filters.get("cuisine") or (words and len(words) == 1):
        queries.append("")
    for query in queries:
        response = await call("search_restaurants", **criteria, query=query, sort="price", limit=50)
        cap = response["filters"]["budget"]
        seen = set()
        items = []
        for d in response["items"]:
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
