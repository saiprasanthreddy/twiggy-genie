"""Isolated storefront acceptance run via scripts/check.py."""

import base64
import hashlib
import os
import secrets
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.sync_api import sync_playwright

base = os.environ["BASE_URL"]
assert base == "http://127.0.0.1:8794"
errors = []
shots = Path(os.getenv("TWIGGY_SCREENSHOTS", "docs"))
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport=dict(width=1390, height=920))
    page.set_default_timeout(13000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda msg: errors.append(msg.text[:150]) if msg.type == "error" else None)

    def click(t):
        page.get_by_text(t, exact=True).filter(visible=True).first.click()

    def snap(name):
        page.wait_for_timeout(700)
        assert page.locator("body").evaluate("(el)=>el.scrollWidth <= window.innerWidth")
        assert not page.locator("img").evaluate_all("(xs)=>xs.some(x=>x.complete && !x.naturalWidth)")
        page.screenshot(path=shots / (name + ".png"))

    email = secrets.token_hex(8) + "@example.org"
    password = secrets.token_hex(8)
    page.goto(base)
    click("Start ordering")
    for k, v in [
        ("Full name", "Asha"),
        ("Email", email),
        ("Password", password),
        ("Confirm password", password),
    ]:
        page.get_by_label(k).first.fill(v)
    page.wait_for_timeout(800)
    page.get_by_role("button", name="Create account").click()
    page.get_by_label("Delivery address", exact=True).fill("Market Road")
    page.wait_for_timeout(450)
    click("Finish signup")
    page.locator(".venue").first.wait_for()
    snap("market")
    page.set_viewport_size(dict(width=390, height=844))
    snap("mobile-home")
    page.set_viewport_size(dict(width=1390, height=920))
    click("View menu")
    page.locator(".cards .photo").first.wait_for()
    snap("menu")
    page.get_by_label("Max ₹").fill("500")
    click("Vegetarian")
    previous = page.locator(".cards").element_handle()
    click("Apply filters")
    previous.wait_for_element_state("hidden")
    page.locator(".cards").wait_for()
    page.locator(".cards").get_by_text("Add", exact=True).filter(visible=True).first.click()
    page.get_by_label("Increase", exact=True).filter(visible=True).first.click()
    page.get_by_text("Cart 2", exact=False).first.wait_for()
    click("Genie")
    page.locator(".popup .dish").first.wait_for()
    snap("assistant")
    page.get_by_label("Minimize").click()
    click("Genie")
    click("Full chat")
    page.locator(".sidecart").get_by_text("Clear cart", exact=True).click()
    page.locator(".sidecart").get_by_text("Add a dish to start your order.").wait_for()
    click("Log out")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").first.fill(password)
    page.wait_for_timeout(500)
    click("Sign in")
    page.locator(".venue").first.wait_for()
    page.reload()
    page.locator(".venue").first.wait_for()
    page.get_by_label("Account", exact=True).click()
    click("AI integrations")
    click("Select all ordering permissions")
    click("Generate access token")
    page.get_by_text("Save this token now", exact=True).wait_for()
    click("Done")
    snap("integrations")
    click("Regenerate with selected access")
    page.get_by_text("Save this token now", exact=True).wait_for()
    click("Done")
    click("Revoke token")
    page.get_by_text("0 active credentials", exact=False).wait_for()
    callback = "http://127.0.0.1:8891/callback"
    client = page.request.post(
        base + "/register", data=dict(redirect_uris=[callback], token_endpoint_auth_method="none")
    ).json()["client_id"]
    verifier = secrets.token_urlsafe(48)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    )
    params = dict(client_id=client, redirect_uri=callback, resource=base + "/mcp")
    page.route(
        callback + "*",
        lambda route: route.fulfill(status=200, content_type="text/plain", body="Callback"),
    )
    consent_url = (
        base
        + "/authorize?"
        + urlencode(
            dict(
                **params,
                response_type="code",
                state="market",
                code_challenge=challenge,
                code_challenge_method="S256",
            )
        )
    )
    page.goto(consent_url)
    page.get_by_text("Authorize AI access?", exact=True).wait_for()
    boxes = page.get_by_role("checkbox")
    assert boxes.count() == 6 and page.locator('[role="checkbox"][aria-checked="true"]').count() == 2
    boxes.filter(has_text="cart:read").click()
    click("Allow access")
    page.wait_for_url(callback + "*")
    code = parse_qs(urlsplit(page.url).query)["code"][0]
    grant = page.request.post(
        base + "/token",
        form=dict(**params, grant_type="authorization_code", code_verifier=verifier, code=code),
    )
    assert set(grant.json()["scope"].split()) == {"restaurants:read", "menu:read", "cart:read"}
    denied = page.request.post(
        base + "/mcp",
        headers={
            "Authorization": "Bearer " + grant.json()["access_token"],
            "Accept": "application/json, text/event-stream",
        },
        data={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "track_order", "arguments": {}},
        },
    )
    assert denied.json()["result"]["isError"]
    page.goto(consent_url)
    page.get_by_text("Recent requests needed orders:read", exact=False).wait_for()
    click("Allow access")
    page.get_by_text("Select the missing permissions", exact=False).wait_for()
    click("Select cart and order tracking")
    page.locator('[role="checkbox"][aria-checked="true"]').nth(4).wait_for()
    click("Allow access")
    page.wait_for_url(callback + "*")
    code = parse_qs(urlsplit(page.url).query)["code"][0]
    grant = page.request.post(
        base + "/token",
        form=dict(**params, grant_type="authorization_code", code_verifier=verifier, code=code),
    )
    assert set(grant.json()["scope"].split()) == {
        "restaurants:read",
        "menu:read",
        "cart:read",
        "cart:write",
        "orders:read",
    }
    page.goto(consent_url)
    click("Allow full ordering access")
    page.wait_for_url(callback + "*")
    code = parse_qs(urlsplit(page.url).query)["code"][0]
    full = page.request.post(
        base + "/token",
        form=dict(**params, grant_type="authorization_code", code_verifier=verifier, code=code),
    ).json()
    assert set(full["scope"].split()) == {
        "restaurants:read",
        "menu:read",
        "cart:read",
        "cart:write",
        "orders:read",
        "orders:write",
    }
    for name in ("view_cart", "track_order"):
        result = page.request.post(
            base + "/mcp",
            headers={
                "Authorization": "Bearer " + full["access_token"],
                "Accept": "application/json, text/event-stream",
            },
            data={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": name, "arguments": {}},
            },
        )
        assert result.json()["result"]["structuredContent"]["ok"]
    page.goto(consent_url + "&scope=menu%3Aread")
    page.get_by_text("Authorize AI access?", exact=True).wait_for()
    assert page.get_by_role("checkbox").filter(has_text="menu:read").count() == 1
    assert page.get_by_text("Allow full ordering access", exact=True).count() == 0
    click("Deny")
    page.wait_for_url(callback + "*")
    assert parse_qs(urlsplit(page.url).query)["error"] == ["access_denied"]
    print("OAuth limited consent, full ordering, restricted request and retry passed")
    assert not errors, errors
    print("Storefront, menu, quantity, assistant, login and session passed")
    browser.close()
