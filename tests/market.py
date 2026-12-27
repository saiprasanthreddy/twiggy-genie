"""Isolated storefront acceptance run via scripts/check.py."""

import os
import secrets
from pathlib import Path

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
    click("Generate access token")
    page.get_by_text("Save this token now", exact=True).wait_for()
    click("Done")
    snap("integrations")
    click("Regenerate with selected access")
    page.get_by_text("Save this token now", exact=True).wait_for()
    click("Done")
    click("Revoke token")
    page.get_by_text("0 active credentials", exact=False).wait_for()
    assert not errors, errors
    print("Storefront, menu, quantity, assistant, login and session passed")
    browser.close()
