"""Optional Gemini speech playback. Dictation runs entirely in the browser."""

import base64
import io
import os
import time
import wave

import httpx
from nicegui import ui

from . import facts


def wav(pcm):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setparams((1, 2, 24000, 0, "NONE", "NONE"))
        out.writeframes(pcm)
    return buf.getvalue()


async def generate(model, body):
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise ValueError("Gemini is not configured")
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.post(
            "https://generativelanguage.googleapis.com/v1beta/models/" + model + ":generateContent",
            headers={"x-goog-api-key": key},
            json=body,
        )
        return r.raise_for_status().json()["candidates"][0]["content"]["parts"][0]


async def speak(text):
    config = {
        "responseModalities": ["AUDIO"],
        "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Kore"}}},
    }
    part = await generate(
        os.getenv("GEMINI_TTS_MODEL", "gemini-3.1-flash-tts-preview"),
        {
            "contents": [{"parts": [{"text": "Read aloud exactly: " + text[:600]}]}],
            "generationConfig": config,
        },
    )
    return (
        "data:audio/wav;base64,"
        + base64.b64encode(wav(base64.b64decode(part["inlineData"]["data"]))).decode()
    )


async def playback(answer):
    start = time.monotonic()
    try:
        text = facts.spoken(answer)
        if len(text) > 600:
            raise ValueError("Summary too long")
        source = await speak(text)
        facts.event("speech", "playback", True, (time.monotonic() - start) * 1000)
        with ui.dialog() as dialog, ui.card():
            audio = ui.audio(source)

            def stop():
                audio.pause()
                dialog.close()

            ui.button("Stop", on_click=stop)
        dialog.open()
    except (ValueError, IndexError, KeyError, httpx.HTTPError):
        facts.event("speech", "playback", False, (time.monotonic() - start) * 1000)
        ui.notify("Audio unavailable. Please use the verified on-screen details.", type="warning")
