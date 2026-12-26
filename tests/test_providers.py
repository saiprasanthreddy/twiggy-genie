import base64
import json

import httpx
import pytest

from app import agent, voice
from app.stream import ranking


@pytest.mark.asyncio
async def test_stream(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test")

    def response(request):
        chunks = ["D99", "99 D0", "002 D0002", " D0001"]
        lines = ["data: " + json.dumps({"choices": [{"delta": {"content": c}}]}) for c in chunks]
        return httpx.Response(200, text="\n".join(lines))

    items = [dict(id=k, price=25, rating=4, eta=20, spice_level=2) for k in ["D0001", "D0002"]]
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
