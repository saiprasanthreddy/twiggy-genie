"""Resolve only visible rows. None means ask, never guess a different item."""

import re

positions = (
    "first",
    "second",
    "third",
    "fourth",
    "fifth",
    "sixth",
    "seventh",
    "eighth",
    "ninth",
    "tenth",
)
numbers = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")


def number(word):
    if word in numbers:
        return numbers.index(word) + 1
    if word in positions:
        return positions.index(word) + 1
    return int(word) if word.isdecimal() and len(word) < 5 else 0


ordinal = (
    r"\b(?:" + "|".join(positions) + r"|\d+(?:st|nd|rd|th)|last|top one|pehla|dusra|doosra|teesra)\b"
)
label = r"\b(?:option|number|item|#)\s*(\d+|" + "|".join(numbers) + r")\b"
comparisons = {
    "cheapest": ("price", 1),
    "least expensive": ("price", 1),
    "most expensive": ("price", -1),
    "highest rated": ("rating", -1),
    "best rated": ("rating", -1),
    "fastest": ("eta", 1),
    "least spicy": ("spice_level", 1),
}


def comparison(text):
    return next((v for k, v in comparisons.items() if k in text.replace("-", " ")), None)


def is_reference(text):
    return bool(
        re.search(ordinal + "|" + label + r"|\b(that|it|this|those|same one|recommended one)\b", text)
        or (comparison(text) and re.search(r"\b(one|option|item|of these)\b", text))
    )


def resolve(text, rows):
    if not rows:
        return []
    text = text.replace("second to last", "second last").replace("second-last", "second last")
    if "second last" in text:
        return (
            [rows[-2]]
            if len(rows) > 1 and not re.search(ordinal, text.replace("second last", ""))
            else []
        )
    selectors = []
    for m in re.finditer(label + "|" + ordinal, text):
        token = m[1] or m[0]
        token = {
            "pehla": "first",
            "dusra": "second",
            "doosra": "second",
            "teesra": "third",
            "top one": "first",
        }.get(token, token)
        n = len(rows) if token == "last" else number(re.sub(r"(?<=\d)(st|nd|rd|th)$", "", token))
        if not 1 <= n <= len(rows):
            return []
        selectors.append(n - 1)
    if selectors:
        if len(set(selectors)) != len(selectors) or re.search(r"\bor\b", text):
            return []
        if "except" in text:
            if "all" not in text:
                return []
            selectors = [i for i in range(len(rows)) if i not in selectors]
        return [rows[i] for i in selectors]
    comp = comparison(text)
    if comp:
        field, sign = comp
        return [min(rows, key=lambda r: sign * r[field])]
    return rows if len(rows) == 1 else []
