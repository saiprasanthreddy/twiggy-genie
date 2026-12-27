"""Turn user language into a bounded search vocabulary. Never fuzzy-match safety terms."""

import re
import unicodedata
from functools import lru_cache

from .db import official_dishes
from .references import numbers

vocab = frozenset(
    w
    for row in official_dishes.values()
    for w in re.findall("[a-z]+", row["name"].casefold())
    if len(w) >= 5
)
digits = dict(zip(numbers, range(1, 11)))
digits.update(
    ek=1, do=2, teen=3, char=4, chaar=4, paanch=5, panch=5, chhe=6, saat=7, aath=8, nau=9, das=10
)
aliases = {
    "pehla": "first",
    "pehli": "first",
    "pehle": "first",
    "dusra": "second",
    "dusri": "second",
    "doosra": "second",
    "doosre": "second",
    "dusre": "second",
    "teesra": "third",
    "teesre": "third",
    "teesri": "third",
    "chautha": "fourth",
    "aakhri": "last",
    "aur": "and",
    "dikhao": "show",
    "dikhana": "show",
    "dikhaao": "show",
    "batao": "tell",
    "sirf": "only",
    "hatao": "remove",
    "hata": "remove",
    "sasta": "cheaper",
    "sasti": "cheaper",
    "teekha": "spicy",
    "tikha": "spicy",
    "jaldi": "quick",
    "shakahari": "vegetarian",
    "khana": "food",
    "chahiye": "please",
    "chahie": "please",
    "chahiyeh": "please",
    "mujhe": "please",
    "milegi": "available",
    "milega": "available",
    "moongfali": "peanut",
    "mungfali": "peanut",
    "doodh": "milk",
    "anda": "egg",
    "ande": "egg",
}


@lru_cache(maxsize=512)
def repair(word):
    if word in vocab or not 5 <= len(word) <= 18 or any(word == w + "s" for w in vocab):
        return word

    # Unique edit within the same initial and final letters of a catalogue token.
    def close(w):
        if word[0] != w[0] or word[-1] != w[-1]:
            return False
        if len(word) == len(w):
            delta = [i for i, (a, b) in enumerate(zip(word, w)) if a != b]
            return (
                len(delta) == 2
                and delta[1] == delta[0] + 1
                and word[delta[0] : delta[1] + 1][::-1] == w[delta[0] : delta[1] + 1]
            )
        a, b = sorted((word, w), key=len)
        return len(a) + 1 == len(b) and any(b[:i] + b[i + 1 :] == a for i in range(len(b)))

    matches = [w for w in vocab if close(w)]
    return matches[0] if len(matches) == 1 else word


def normalize_text(raw, spelling=True):
    t = " ".join(unicodedata.normalize("NFKC", raw).casefold().replace("’", "'").split()).strip(" .!?")
    t = re.sub(
        r"\b(" + "|".join(digits) + r")\s+(hundred|sau|thousand|hazaar|hazar)\b",
        lambda m: str(digits[m[1]] * (100 if m[2] in ("hundred", "sau") else 1000)),
        t,
    )
    t = re.sub(r"\b(?:rs\.?|inr)\s*(?=\d)", "₹", t)
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    t = re.sub(r"\b(\d+)\s*(?:rupees?|rupaye|rs)\b", r"₹\1", t)
    t = re.sub(r"\b(?:budget (?:of|is)|no more than|at most)\b", "up to", t)
    t = re.sub(r"\b(?:sabse|sab se) (?:ach+h?a|badhiya|badiya)\b", "best", t)
    t = re.sub(r"\b(?:kon|kaun)\s*sa\b", "which one", t)
    t = re.sub(r"\b(?:sabse|sab se) sast[ai]\b", "cheapest", t)
    t = re.sub(r"\b[a-z]+\b", lambda m: aliases.get(m[0], m[0]), t)
    t = re.sub(r"\b(?:kam spicy|spicy (?:kam|nahi))\b", "less spicy", t)
    t = re.sub(
        r"\b(tree nuts?|nuts?|peanuts?|dairy|milk|gluten|shellfish|soy|eggs?|wheat|groundnuts?) (?:nahi|nahin|mat dalna)\b",
        r"without \1",
        t,
    )
    t = re.sub(r"\bbina\s+(?=\w)", "without ", t)
    t = re.sub(
        r"\b(tree nuts?|nuts?|peanuts?|dairy|milk|gluten|shellfish|soy|eggs?|wheat|groundnuts?) ke bina\b",
        r"without \1",
        t,
    )
    t = re.sub(r"\bremove do\b", "remove", t)
    t = re.sub(
        r"\b(isko|make it|make that|add|remove) (" + "|".join(digits) + r")\b(?! (?:hundred|sau))",
        lambda m: m[1] + " " + str(digits[m[2]]),
        t,
    )
    t = re.sub(
        r"\b(" + "|".join(digits) + r") (?=(?:of the |portions?|plates?|servings?))",
        lambda m: str(digits[m[1]]),
        t,
    )
    t = re.sub(r"\b(?:near me|nearby)\b", "nearby", t)
    t = re.sub(r"\b(?:ka|ki) (?:price|daam) (?:tell|bata)\b", "price", t)
    t = re.sub(r"\b(bhai|thoda|wala|wali|zara)\b", " ", t)
    t = " ".join(t.split())
    if spelling and not re.search(
        r"\b(no|avoid|without|exclude|allergic|allergy|free|nahi|nahin|mat|bina)\b", t
    ):
        t = re.sub(r"\b[a-z]{5,18}\b", lambda m: repair(m[0]), t)
    return t
