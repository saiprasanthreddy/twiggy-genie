"""Meal suggestions are preferences over catalogue fields, never availability claims."""

import re
from collections import Counter
from typing import Literal

from .db import official_dishes

Occasion = Literal["breakfast", "lunch", "dinner", "snack", "quick", "general"]
reasons = {
    "breakfast": "For breakfast I favoured shorter prep and milder options",
    "lunch": "For lunch I balanced price and delivery time with ratings",
    "dinner": "For dinner I favoured highly rated dishes and menu combos",
    "snack": "For a snack I favoured lower prices and shorter prep",
    "quick": "For an easy meal I prioritised a short delivery estimate",
    "general": "I balanced dish and restaurant ratings, price and delivery time",
}


def occasion(text):
    for name, pattern in (
        ("breakfast", r"breakfast|morning meal|nashta"),
        ("lunch", r"lunch|midday meal|dopahar"),
        ("dinner", r"dinner|supper|evening meal|tonight|raat ka khana"),
        ("snack", r"snacks?|something to munch"),
        ("quick", r"tired|exhausted|worn out|in a hurry|quick bite|too lazy|low on energy"),
        (
            "general",
            r"recommend(?:ations?)?|suggest(?:ions?)?|hungry|surprise me|pick for me|you (?:choose|decide)|what (?:should|can) i (?:eat|have|order)|good food|meal",
        ),
    ):
        if re.search(r"\b(?:" + pattern + r")\b", text):
            return name
    return None


def family(row):
    return row["name"].partition(" (")[0].casefold()


families = sorted({family(d) for d in official_dishes.values()})


def recommend(rows, mode, recent, favourites, preferred, fresh_only=False):
    if not rows:
        return []
    # Score only after every hard constraint. Normalise within this eligible set.
    scales = {k: max(1, max(d[k] for d in rows)) for k in ("price", "prep_minutes", "eta")}
    past = Counter(favourites)
    seen: dict[str, int] = {}
    for index, key in enumerate(recent):
        if key in official_dishes:
            seen.setdefault(family(official_dishes[key]), index)

    def score(d):
        price = d["price"] / scales["price"]
        prep = d["prep_minutes"] / scales["prep_minutes"]
        eta = d["eta"] / scales["eta"]
        quality = (d["rating"] * 0.8 + d["restaurant_rating"] * 0.2) / 5
        base = quality - 0.12 * price - 0.12 * eta + 0.02 * min(2, past[d["id"]])
        if mode == "breakfast":
            base -= 0.32 * prep + 0.05 * d["spice_level"]
        elif mode == "lunch":
            base -= 0.25 * price + 0.2 * eta
        elif mode == "dinner":
            base += quality + 0.18 * ("(combo)" in d["name"].casefold())
        elif mode == "snack":
            base -= 0.35 * price + 0.24 * prep
        elif mode == "quick":
            base -= 0.9 * eta
        if family(d) in preferred:
            base += 0.45
        return base

    def category(d):
        # Catalogue cuisine categories are soft preferences, not nutritional labels.
        snack = d["cuisine"].casefold() in {"desserts", "street food"}
        if mode == "breakfast" and not preferred:
            return d["cuisine"].casefold() not in {"south indian", "healthy"}
        return mode != "general" and snack != (mode == "snack")

    def preference(d):
        previous = seen.get(family(d))
        return (
            previous is not None,
            mode in ("breakfast", "lunch", "dinner", "quick") and d["cuisine"].casefold() == "desserts",
            category(d),
            -(previous or 0),
            -score(d),
            -d["rating"],
            d["price"],
            d["eta"],
            d["id"],
        )

    # First pass spreads picks across restaurants and cuisines. Keep all variants for pagination.
    preferred = set(preferred) & {family(d) for d in rows}
    names = set()
    places = set()
    cuisines = set()
    tiers: list[list[dict]] = [[], [], [], [], [], []]
    for d in sorted(rows, key=preference):
        name = family(d)
        if fresh_only and name in seen:
            continue
        if name in names:
            tiers[5].append(d)
            continue
        names.add(name)
        if name in seen:
            tiers[4].append(d)
        elif category(d):
            tiers[3].append(d)
        elif preferred and name not in preferred:
            tiers[2].append(d)
        elif d["restaurant_id"] in places:
            tiers[2].append(d)
        elif d["cuisine"] in cuisines:
            tiers[1].append(d)
            places.add(d["restaurant_id"])
        else:
            tiers[0].append(d)
            cuisines.add(d["cuisine"])
            places.add(d["restaurant_id"])
    return [d for tier in tiers for d in tier]


def venue_picks(rows, nearby, best_dish, distances):
    # A restaurant's best eligible dish need not be its fastest dish.
    picks: dict[str, dict] = {}

    def dish_key(d):
        if best_dish:
            return (-d["rating"], d["price"], d["eta"], d["id"])
        return (d["eta"], -d["rating"], d["price"], d["id"])

    for d in sorted(rows, key=dish_key):
        picks.setdefault(d["restaurant_id"], d)

    def preference(d):
        distance = distances[d["restaurant_id"]]
        primary = distance if nearby == "nearest" else -d["restaurant_rating"]
        return (
            primary,
            -d["restaurant_rating"],
            distance if nearby else 0,
            -d["rating"] if best_dish else 0,
            d["eta"],
            d["restaurant_id"],
        )

    return sorted(picks.values(), key=preference)
