import os
import secrets
from pathlib import Path

from playwright.sync_api import sync_playwright

shots = Path(os.getenv("TWIGGY_SCREENSHOTS", "docs"))
shots.mkdir(exist_ok=True, parents=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", headless=True)
    page = browser.new_context(viewport=dict(width=1350, height=900)).new_page()
    page.set_default_timeout(14000)
    page.on("pageerror", lambda e: print(str(e)[:200]))
    page.goto(os.environ["BASE_URL"])

    def click(text):
        page.get_by_text(text, exact=True).filter(visible=True).last.click()

    def shot(name):
        page.wait_for_timeout(800)
        page.screenshot(path=shots / (name + ".png"), full_page=True)

    try:
        page.get_by_text("Start ordering").wait_for()
        shot("welcome")
        click("Start ordering")
        page.get_by_label("Full name").wait_for()
        for label, val in [
            ("Email", secrets.token_hex(6) + "@example.org"),
            ("Password", "DemoPass123"),
            ("Full name", "Asha"),
            ("Confirm password", "DemoPass123"),
        ]:
            page.get_by_label(label).first.fill(val)
        page.wait_for_timeout(1200)
        page.get_by_role("button", name="Create account").click()
        page.get_by_label("Delivery address", exact=True).fill("Market Road")
        page.get_by_text("Finish signup", exact=True).click()
        page.locator(".venue").first.wait_for()
        page.goto(os.environ["BASE_URL"] + "/chat")
        page.get_by_text("Hello, Asha").wait_for()
        entry = page.get_by_placeholder("Ask Genie for a dish…")
        entry.fill(
            "order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian"
        )
        entry.press("Enter")
        page.get_by_text("Review order", exact=True).first.wait_for()
        shot("chat")
        click("Review order")
        click("Confirm order")
        page.get_by_text("Cancel order", exact=True).wait_for()
        shot("orders")
        click("Cancel order")
        page.get_by_text("CANCELLED", exact=True).first.wait_for()
        page.goto(os.environ["BASE_URL"] + "/genie")
        page.locator(".venue").first.wait_for()
        click("Explore food")
        page.get_by_text("Search", exact=True).wait_for()
        page.set_viewport_size(dict(width=390, height=844))
        page.wait_for_timeout(1000)
        assert page.locator("body").evaluate("(el)=>el.scrollWidth <= window.innerWidth")
        page.screenshot(path=shots / "mobile.png")
        page.get_by_label("Account", exact=True).click()
        click("Group")
        click("Start group")
        page.get_by_text("Private invitation", exact=True).wait_for()
        click("Close")
        click("Close group")
        page.get_by_text("Start group", exact=True).wait_for()
        page.get_by_label("Account", exact=True).click()
        click("Results")
        page.get_by_text("Evaluation results", exact=True).wait_for()
        page.get_by_text("Saved evaluation snapshot", exact=False).wait_for()
        page.goto(os.environ["BASE_URL"] + "/chat")
        page.get_by_label("Voice input").wait_for()
        assert not page.locator('input[type="file"]').count()
        page.set_viewport_size(dict(width=1350, height=900))

        def send(tab, text):
            box = tab.get_by_label("Message", exact=True)
            box.fill(text)
            box.press("Enter")
            tab.get_by_text(text, exact=True).last.wait_for()

        other = page.context.new_page()
        other.goto(page.url)
        other.get_by_label("Message", exact=True).wait_for()
        send(page, "Show the best rated vegetarian dishes")
        send(other, "Add the second")
        other.get_by_text("This conversation or profile changed.", exact=False).wait_for()
        other.close()
        page.get_by_text("Menu", exact=True).filter(visible=True).last.click()
        page.locator(".cards .dish").first.wait_for()
        page.get_by_text("Ask Genie", exact=True).filter(visible=True).first.click()
        page.locator(".question").filter(has_text="Menu").last.wait_for()
        page.reload()
        page.locator(".question").filter(has_text="Menu").last.wait_for()
        send(page, "Top two from this menu")
        page.locator(".question").last.locator("xpath=following-sibling::*[2]").filter(
            has_text="Highest dish rating"
        ).wait_for()
        page.get_by_role("button", name="Compare by value").last.click()
        page.get_by_text("Value is dish stars", exact=False).last.wait_for()
        print("Tab, menu refresh and value comparison passed")
        mirror = page.context.new_page()
        mirror.goto(page.url)
        mirror.locator(".sidecart").get_by_text("Add a dish to start your order.").wait_for()
        send(page, "Pehla wala add karo")
        mirror.locator(".sidecart").get_by_text("Clear cart", exact=True).wait_for()
        mirror.locator(".sidecart").get_by_text("Clear cart", exact=True).click()
        page.locator(".sidecart").get_by_text("Add a dish to start your order.").wait_for()
        mirror.close()
        print("Hinglish and two-tab cart refresh passed")
        click("Log out")
        page.get_by_text("Start ordering").wait_for()
        print("Browser checkout passed")
    except Exception:
        print(page.url, page.locator("body").inner_text()[-450:])
        raise
    finally:
        browser.close()
