"""Validated, bounded plans. Only local parsing can authorize a write."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .commerce import Search
from .references import label, ordinal

Action = Literal[
    "search",
    "menu",
    "menu_search",
    "venue_followup",
    "rerank",
    "compare",
    "recommend",
    "select",
    "view",
    "add",
    "pick",
    "set",
    "remove",
    "replace",
    "clear",
    "preview",
    "usual",
    "confirm",
    "cancel",
    "track",
    "invalid_limit",
    "rating_question",
    "allergy",
    "reject",
    "unsupported",
    "clarify",
    "greet",
    "unavailable",
]
writes = frozenset({"add", "pick", "set", "remove", "replace", "clear", "usual", "confirm", "cancel"})


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    action: Action
    filters: Search
    quantity: int = Field(ge=1, le=50)
    count: int = Field(ge=1, le=50)
    scope: Literal["catalogue", "display", "cart", "orders"]

    @model_validator(mode="after")
    def consistent(self):
        f = self.filters
        if (
            f.min_spice > f.max_spice
            or f.min_rating > f.max_rating
            or f.min_dish_rating > f.max_dish_rating
            or f.min_price > (f.max_price or 100000)
        ):
            raise ValueError("Conflicting bounds")
        return self


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    steps: list[Step] = Field(min_length=1, max_length=2)

    @model_validator(mode="after")
    def supported(self):
        if len(self.steps) > 1 and [s.action for s in self.steps] != ["search", "pick"]:
            raise ValueError("Unsupported combination")
        return self


def validate(s):
    a = s["action"]
    t = s["text"]

    def ask(question):
        return dict(action="clarify", question=question, filters={})

    if a in (
        "invalid_limit",
        "rating_question",
        "allergy",
        "reject",
        "unsupported",
        "clarify",
        "greet",
        "unavailable",
    ):
        return {}
    if re.search(r"\b(?:do not|don't|never|mat|not yet)\b", t) and a in writes:
        return ask("I won’t change anything. Would you like to see the options?")
    if re.search(r"\b(?:nahi|nahin|bina)\b", t):
        return ask("Which ingredient should I exclude? I can only check listed allergens.")
    if re.search(
        r"\b(?:add|order|remove|replace|clear|cancel)\b.*\b(?:then|and|aur)\s+(?:add|remove|clear|replace|cancel|confirm|order)\b",
        t,
    ):
        return ask("Please request one cart or order change at a time.")
    if re.search(
        r"\b(?:veg|vegetarian|jain)\b", re.sub(r"non[ -]?veg(?:etarian)?", "", t)
    ) and re.search(r"\bnon[ -]?veg", t):
        return ask("Which dietary preference should I use?")
    if re.search(r"₹\s*\d+\.\d+|(?:under|budget|below|within)\s+\d+\.\d+\s*(?!\d|stars?)", t):
        return ask("Please use whole rupees or minutes.")
    if a in writes and re.search(r"\b(?:can i|should i|how (?:can|do) i|what if|could i)\b", t):
        return ask("Would you like to review options or make a cart change?")
    if a == "set" and not re.search(
        r"\b(?:isko|make it|make that|change quantity to)\s+(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b",
        t,
    ):
        return ask("What quantity should I use?")
    scope: Literal["catalogue", "display", "cart", "orders"] = (
        "display"
        if a in ("pick", "select", "rerank", "recommend", "compare", "menu_search", "venue_followup")
        else "cart"
        if a in ("set", "remove", "replace", "preview", "clear", "view")
        else "orders"
        if a in ("usual", "cancel", "track", "confirm")
        else "catalogue"
    )
    try:
        step = Step(
            action=a,
            filters=Search.model_validate(s["filters"]),
            quantity=s["quantity"],
            count=s["count"],
            scope=scope,
        )
        steps = [step]
        if a == "add" and re.search(r"\b(show|find|search)\b", t):
            if "add" not in t:
                return ask("Which result would you like to add?")
            steps = [
                step.model_copy(update={"action": "search"}),
                step.model_copy(update={"action": "pick", "scope": "display"}),
            ]
        plan = Plan(steps=steps)
    except ValidationError:
        return ask("Check the limits and quantities. Choose 1 to 50 portions and compatible filters.")
    return dict(intent=plan, filters=step.filters.model_dump(exclude_unset=True))


def interpret(t, result, last):
    a = result["action"]
    f = result["filters"]
    if a in ("reject", "allergy", "invalid_limit", "rating_question"):
        return result
    if re.search(r"\b(?:ignore|bypass).*(?:allerg|diet|restrictions|approval)", t):
        return dict(result, action="reject")
    if re.search(
        r"\b(?:protein|calories?|nutrition|sales volume|bestsellers?|cross[- ]contact|cash on delivery|pay cash|book a table|reserve a table)\b",
        t,
    ):
        return dict(result, action="unavailable")
    if re.search(r"\d+\s*(?:percent|%).*(?:rat|star)", t):
        return dict(result, action="rating_question", filters={})
    if re.fullmatch(
        r"(?:show (?:me )?|view |check )?(?:my |the )?(?:cart|basket|total|bill)(?: kitna (?:hua|hai))?|(?:how much is|what is|what's) (?:my |the )?(?:total|bill|cart total)",
        t,
    ):
        return dict(result, action="view")
    if re.fullmatch(r"(?:where(?: is|'s)|track|locate) (?:my |the )?order", t):
        return dict(result, action="track")
    if (
        re.search(r"\b(?:order|place|checkout)\b", t)
        and re.search(r"\b(?:in|from) (?:the |my )?(?:cart|basket)\b", t)
        and not re.search(r"\b(?:remove|add|cancel|track|replace|delete|don't|never|not)\b", t)
    ):
        return dict(result, action="preview")
    if re.fullmatch(r"(?:please )?place (?:the|my|this) order", t):
        return dict(result, action="preview")
    if re.fullmatch(r"(?:give me |add )?(?:the )?same (?:item|dish)(?: again)?", t):
        return dict(result, action="pick", text="add same cart item")
    if re.fullmatch(r"(hi|hey|hello|namaste)( there)?", t):
        return dict(result, action="greet")
    if re.fullmatch(
        r"(?:show |view |check |what's in |what is in )?(?:my |the )?(?:cart|basket)(?: show)?", t
    ):
        return dict(result, action="view")
    if (
        a == "search"
        and re.search(ordinal + "|" + label, t)
        and not f.get("query")
        and not f.get("sort")
    ):
        if re.search(r"\b(price|cost|compare|cheaper)\b", t) and " and " in t:
            result["action"] = "compare"
        elif re.search(r"\b(show|option|tell|select|pick|details|price)\b", t):
            result["action"] = "select"
    if a == "search" and "better" in t and not f.get("sort"):
        return dict(
            result,
            action="clarify",
            question="Do you mean a lower price, higher rating or faster delivery?",
        )
    if (
        a == "search"
        and re.search(r"\b(?:other one|another one)\b", t)
        and len(last.get("data", {}).get("items", [])) > 2
    ):
        return dict(result, action="clarify", question="Which displayed number do you mean?")
    return result
