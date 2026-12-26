import base64
import json

import httpx
import pytest

from app import agent, voice
from app.commerce import travel
from app.db import center, official_dishes, official_venues
from app.stream import ranking


@pytest.mark.asyncio
async def test_stream(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test")

    def response(request):
        chunks = ["D99", "99 D0", "002 D0002", " D0001"]
        lines = ["data: " + json.dumps({"choices": [{"delta": {"content": c}}]}) for c in chunks]
        return httpx.Response(200, text="\n".join(lines))

    items = []
    for d in list(official_dishes.values())[:2]:
        v = official_venues[d["restaurant_id"]]
        items.append(dict(d, eta=d["prep_minutes"] + travel(*center(v["city"]), v["lat"], v["lng"])))
    async with httpx.AsyncClient(transport=httpx.MockTransport(response)) as client:
        assert [d["id"] async for d in ranking(items, client)] == ["D0002", "D0001"]


@pytest.mark.asyncio
async def test_audio(monkeypatch):
    async def fake(model, body):
        if "generationConfig" in body:
            return {"inlineData": {"data": base64.b64encode(bytes(64)).decode()}}

    monkeypatch.setattr(voice, "generate", fake)
    assert (await voice.speak("test")).startswith("data:audio/wav;base64,UklG")


@pytest.mark.asyncio
async def test_timeout(monkeypatch):
    async def fail(*a, **kw):
        raise httpx.ReadTimeout("provider")

    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(httpx.AsyncClient, "post", fail)
    assert await agent.plan({"action": "search", "text": "dinner"}) == {}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "proposal",
    [
        {},
        {"query": "delightful"},
        {"query": "delightful", "scope": "dish"},
        {"diet": "nonveg"},
        {"query": "meal"},
    ],
)
async def test_vague_search_asks_before_catalog_access(proposal):
    async def call(name, **kw):
        assert name == "view_cart"
        return {"items": [], "total": 0}

    result = await agent.act(
        dict(
            action="search",
            text="anything delightful",
            filters=agent.grounded_filters({}, proposal, "anything delightful"),
            call=call,
            quantity=1,
            previous={},
            model="test",
            usage={},
        )
    )
    assert result["answer"]["kind"] == "clarify"


def test_meal_description_keeps_restrictions_and_dish_names():
    parsed = {"allergens": ["soy"], "budget": 250, "diet": "veg"}
    result = agent.grounded_filters(
        parsed,
        {"query": "vegetarian breakfast", "budget": 400, "diet": "nonveg"},
        "vegetarian breakfast",
    )
    assert result == parsed
    assert (
        agent.grounded_filters(parsed, {"query": "masala dosa"}, "find masala dosas")["query"]
        == "masala dosa"
    )


def test_model_cannot_pick_an_unrequested_dish_or_cuisine():
    limits = {"diet": "veg", "budget": 325}
    assert (
        agent.grounded_filters(limits, {"query": "lasagna", "cuisine": "Italian"}, "a vegetarian lunch")
        == limits
    )


def test_diet_label_does_not_filter_out_restaurants():
    limits = {"diet": "jain", "max_minutes": 45}
    assert agent.grounded_filters(limits, {"cuisine": "Jain"}, "Jain lunch") == limits
    assert (
        agent.grounded_filters(limits, {"cuisine": "Chinese"}, "Jain Chinese lunch")["cuisine"]
        == "Chinese"
    )
