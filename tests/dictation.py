"""Headless Chrome uses a synthetic WAV as its microphone, never the real device."""

import os
import secrets
import time
from pathlib import Path

from playwright.sync_api import sync_playwright


def check():
    base = os.environ.get("BASE_URL", "http://127.0.0.1:8794")
    if not base.startswith(("http://127.0.0.1:8794", "http://localhost:8794")):
        raise RuntimeError("Use scripts/check.py for an isolated test account")
    with sync_playwright() as pw:
        audio = Path(__file__).with_suffix(".wav").resolve()
        browser = pw.chromium.launch(
            channel="chrome",
            headless=True,
            args=[
                "--use-fake-device-for-media-stream",
                "--use-file-for-fake-audio-capture=" + str(audio),
            ],
        )
        context = browser.new_context()
        context.grant_permissions(["microphone"], origin=base)
        page = context.new_page()
        page.set_default_timeout(30000)
        frames = []
        requests = []
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("websocket", lambda ws: ws.on("framesent", lambda f: frames.append(f)))
        page.on("request", lambda r: requests.append((r.method, r.url)))
        page.goto(base)
        page.get_by_text("Start ordering", exact=True).click()
        page.get_by_label("Full name").wait_for()
        for label, val in [
            ("Email", secrets.token_hex(6) + "@example.org"),
            ("Password", "test-only-voice"),
            ("Full name", "Test"),
            ("Confirm password", "test-only-voice"),
        ]:
            page.get_by_label(label).first.fill(val)
        page.wait_for_timeout(1200)
        page.get_by_role("button", name="Create account").click()
        page.get_by_label("Delivery address", exact=True).fill("Market Road")
        page.wait_for_timeout(600)
        page.get_by_text("Finish signup", exact=True).click()
        page.locator(".venue").first.wait_for()
        page.goto(os.environ["BASE_URL"] + "/chat")
        box = page.get_by_placeholder("Ask Genie for a dish…")
        box.wait_for()
        page.wait_for_function(
            "()=>typeof window.Vosk !== 'undefined' && typeof window.brython !== 'undefined'"
        )
        box.fill("Please")
        page.wait_for_timeout(450)
        frames.clear()
        requests.clear()
        mic = page.locator(".genie-mic")
        mic.click()
        page.get_by_text("Listening in English", exact=False).wait_for()
        changes = []
        start = time.monotonic()
        while time.monotonic() - start < 18:
            value = box.input_value()
            if value != "Please" and value not in changes:
                changes.append(value)
            if "dinner" in value and len(changes) > 1:
                break
            page.wait_for_timeout(110)
        assert len(changes) > 1 and "spicy" in value and value.startswith("Please "), changes
        mic.click()
        page.get_by_text("Review your words", exact=False).wait_for()
        assert box.is_editable()
        assert mic.get_attribute("aria-pressed") == "false"
        draft = box.input_value()
        assert "spicy" in draft
        print("before edit", draft, flush=True)
        box.focus()
        box.press("End")
        box.press_sequentially(" today")
        print("edited", box.input_value(), flush=True)
        page.wait_for_timeout(500)
        assert not page.locator(".question").count()
        assert all(
            isinstance(frame, str)
            and len(frame) < 2048
            and "spicy" not in frame
            and "today" not in frame
            for frame in frames
        )
        assert all(
            method == "GET" and url.removeprefix("blob:").startswith(base + "/")
            for method, url in requests
        ), requests
        assert not errors, errors
        print("Live partial drafts:", changes, "No audio or transcript upload before Send.", flush=True)
        print("pre-send", box.input_value(), flush=True)
        page.get_by_label("Send", exact=True).click()
        page.get_by_text(draft + " today", exact=True).wait_for()
        mic.click()
        page.get_by_text("Listening in English", exact=False).wait_for()
        page.keyboard.press("Escape")
        page.get_by_label("Voice input").wait_for()
        assert box.is_editable()
        print("Manual send, restart and Escape passed.", flush=True)
        context.clear_permissions()
        context.grant_permissions([], origin=base)
        print(
            "Mic permission:",
            page.evaluate("async () => (await navigator.permissions.query({name:'microphone'})).state"),
            flush=True,
        )
        mic.click()
        page.wait_for_timeout(900)
        print(page.locator(".dictation-status").inner_text(), errors, flush=True)
        page.get_by_text("Microphone unavailable", exact=False).wait_for(timeout=4000)
        assert box.is_editable()
        assert not errors, errors
        print("Permission denial passed.", flush=True)
        browser.close()


if __name__ == "__main__":
    check()
