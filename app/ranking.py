"""Explicit ranking uses verified, eligible rows only."""

import re
from fractions import Fraction

labels = {
    "rating": "Highest dish rating first",
    "restaurant_rating": "Highest restaurant rating first, one dish per restaurant",
    "price": "Lowest price first",
    "expensive": "Highest price first",
    "eta": "Shortest estimated delivery time first",
    "spice": "Lowest spice level first",
    "value": "Value is dish stars per ₹100, highest first",
}


def ranked(rows, mode):
    def key(d):
        price, stars, eta = d["price"], d["rating"], d["eta"]
        if mode == "rating":
            return (-stars, price, eta, d["id"])
        if mode == "restaurant_rating":
            return (-d["restaurant_rating"], eta, d["restaurant_id"], -stars, price, d["id"])
        if mode == "value":
            return (-Fraction(str(stars)) * 100 / price, -stars, price, d["id"])
        primary = {"price": price, "expensive": -price, "eta": eta, "spice": d["spice_level"]}
        return (primary[mode], -stars, d["id"])

    ordered = sorted(rows, key=key)
    if mode != "restaurant_rating":
        return ordered
    unique: dict = {}
    for d in ordered:
        unique.setdefault(d["restaurant_id"], d)
    return list(unique.values())


def interpret(t, f):
    t = t.replace("-", " ")
    venue = re.search(r"\b(places?|restaurants?|venues?)\b", t)
    if re.search(r"review count|number of reviews|most reviews|popular", t):
        return "unsupported"
    t = re.sub(r"(?<=\d)-(?=rated|star)", " ", t)
    t = re.sub(r"highest[- ]rating|highest-rated|top-rated", "highest rated", t)
    threshold = re.search(
        r"(?:(?:rated|rating of|at least|exactly|above|over)\s+(\d+(?:\.\d+)?)\b(?!\s*(?:min|rupees))|(\d+(?:\.\d+)?)\s*(?:stars?|/5|rated)\b)",
        t,
    )
    if threshold and re.search(r"stars?|rat(?:ed|ing)|/5", t):
        value = float(threshold[1] or threshold[2])
        if value > 5:
            return "rating_question"
        field = "rating" if venue else "dish_rating"
        f["min_" + field] = value
        if "exactly" in t:
            f["max_" + field] = value
        if re.match("above|over", threshold[0]):
            f["strict_rating"] = True
    if re.search(r"least spicy|lowest spice", t):
        f.pop("min_spice", None)
        mode = "spice"
    elif re.search(r"cheapest|lowest price|least expensive|by price", t):
        mode = "price"
    elif re.search(r"most expensive|highest price", t):
        mode = "expensive"
    elif re.search(r"quickest|fastest|by (?:eta|delivery time)|shortest (?:eta|delivery)", t):
        mode = "eta"
    elif re.search(r"\bvalue\b", t):
        mode = "value"
    elif threshold or re.search(r"\b(top|best|highly rated|highest rated|by rating)\b", t):
        mode = "restaurant_rating" if venue else "rating"
    else:
        return None
    f["sort"] = mode
    return None
