"""Server-driven NiceGUI views. No application JavaScript."""

import asyncio
import math
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import httpx
from nicegui import app as gui
from nicegui import ui

from . import facts
from .artwork import art
from .cart_checks import batch, verified
from .commerce import effective_limits, known
from .db import cities, production, secret
from .group_view import panel
from .insights import dashboard
from .stream import compare
from .voice import playback

base = "http://127.0.0.1:" + os.getenv("PORT", "8000")


def picture(d, css="photo"):
    src = art.get(d["id"])
    if src:
        image = (
            ui.element("img")
            .props(f'src="{src}" alt="Illustration of {d["name"]}" loading=lazy')
            .classes(css)
        )
        image.on("error", lambda: image.set_visibility(False))
    else:
        ui.icon("restaurant_menu")


def button(label, fn, icon=None, flat=False):
    return ui.button(label, icon=icon, on_click=fn).props("flat" if flat else "unelevated")


def heading(text):
    return ui.label(text).classes("title")


def note(text):
    return ui.label(text).classes("muted")


def brand():
    with ui.row().classes("items-center gap-2"):
        ui.icon("restaurant", size="26px", color="white").classes("bg-primary rounded-xl p-2")
        ui.label("Twiggy Genie").classes("logo")


def style():
    ui.colors(primary="#c74411", secondary="#204a37")
    ui.add_css(Path(__file__).with_name("style.css").read_text())


def fields(p, onboard=False):
    controls: dict = {}
    if not onboard:
        controls["name"] = ui.input("Your name", value=p.get("name", ""))
    controls["city"] = ui.select(cities, label="City", value=p.get("city", cities[0]))
    controls["address"] = ui.input("Delivery address", value=p.get("address", ""))
    controls["diet"] = ui.select(
        ["veg", "jain", "eggetarian", "nonveg"], label="Diet", value=p.get("diet", "veg")
    )
    controls["allergens"] = ui.select(
        sorted(known), label="Avoid allergens", multiple=True, value=p.get("allergens", [])
    ).props("use-chips")
    controls["budget"] = ui.number("Budget in ₹ (optional)", value=p.get("budget"), min=1, precision=0)
    with ui.expansion("Delivery coordinates (optional)").classes("w-full"):
        for k in ("lat", "lng"):
            controls[k] = ui.number(k, value=p.get(k), precision=6)
    for entry in controls.values():
        entry.props("outlined dense").classes("w-full")
    return lambda: {
        k: (None if isinstance(v.value, float) and math.isnan(v.value) else v.value)
        for k, v in controls.items()
    }


async def api(path, body=None, method=None):
    headers = {"Authorization": "Bearer " + gui.storage.user.get("jwt", "")}
    try:
        from .main import app

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=base, timeout=55
        ) as c:
            r = await c.request(
                method or ("POST" if body is not None else "GET"),
                "/api/" + path,
                json=body,
                headers=headers,
            )
            if r.status_code == 401 and path != "login":
                gui.storage.user.clear()
                ui.navigate.to("/")
                return None
            if r.is_error:
                print("API failure", path, r.status_code, flush=True)
                ui.notify(r.json().get("detail", "Request failed"), type="negative")
                return None
            data = r.json()
            if isinstance(data, dict) and not facts.valid(data.get("data", data)):
                facts.event("display", "render", False, 0)
                ui.notify("Unable to verify these details. Refresh and try again.", type="warning")
                return None
            if isinstance(data, dict) and "ok" in data and "data" in data:
                if not data["ok"]:
                    ui.notify(data["message"], type="negative")
                    return None
                return data["data"]
            return data
    except (httpx.HTTPError, ValueError) as exc:
        print(type(exc).__name__, flush=True)
        ui.notify("Connection interrupted. Check your order history before retrying.", type="negative")


@ui.page("/")
def landing():
    style()
    if gui.storage.user.get("jwt"):
        ui.navigate.to("/genie")
        return

    with ui.element("section").classes("welcome"):
        with ui.column().classes("poster"):
            brand()
            ui.label("Great food,\none wish away.").classes("big whitespace-pre-line")
            ui.image("/plates/veg-dum-biryani.webp").classes("heroart")
        form = ui.column().classes("sign")

    def auth(signup=False):
        form.clear()
        with form:
            heading("Create account" if signup else "Welcome back")
            if signup:
                name = ui.input("Full name").props("outlined").classes("w-full")
            email = ui.input("Email").props("outlined type=email autocomplete=email").classes("w-full")
            password = (
                ui.input("Password · 8+ characters", password=True, password_toggle_button=True)
                .props("outlined")
                .classes("w-full")
            )
            if signup:
                confirm = (
                    ui.input("Confirm password", password=True, password_toggle_button=True)
                    .props("outlined")
                    .classes("w-full")
                )

            async def submit():
                from pydantic import ValidationError

                from .main import Login

                data = dict(email=email.value, password=password.value)
                try:
                    Login(**data)
                except ValidationError:
                    ui.notify("Enter a valid email and an 8–128 character password.", type="warning")
                    return

                async def finish(btn):
                    btn.props("loading")
                    try:
                        if signup:
                            profile = values()
                            if not profile["address"].strip():
                                ui.notify("Enter your delivery address.")
                                return
                            data["profile"] = dict(profile, name=name.value)
                        result = await api("signup" if signup else "login", data)
                        if result:
                            gui.storage.user["jwt"] = result["token"]
                            ui.navigate.to(
                                "/connect?ticket=" + gui.storage.user.pop("pending_consent")
                                if gui.storage.user.get("pending_consent")
                                else "/genie"
                            )
                    finally:
                        btn.props(remove="loading")

                if not signup:
                    await finish(send)
                    return
                if not 1 <= len(name.value.strip()) <= 60 or confirm.value != password.value:
                    ui.notify("Check your full name and make sure passwords match.")
                    return
                with ui.dialog() as dialog, ui.card().classes("w-96 max-w-full"):
                    heading("Delivery & preferences")
                    note("Confirm your diet and allergies. You can edit these later.")
                    values = fields({}, True)
                    create: ui.button = button("Finish signup", lambda: finish(create), "check").classes(
                        "w-full"
                    )
                    button("Back", dialog.close, flat=True)
                dialog.open()

            send = button("Create account" if signup else "Sign in", submit).classes("w-full")
            button(
                "Back to sign in" if signup else "Start ordering", lambda: auth(not signup), flat=True
            ).classes("w-full")
            if not signup:
                note("New here? Create an account in two steps.")

    auth()


@ui.page("/connect")
async def connect(ticket: str):
    import re

    style()
    if not re.fullmatch("[a-zA-Z0-9_-]{43}", ticket):
        note("Invalid connection request.")
        return
    if not gui.storage.user.get("jwt"):
        gui.storage.user["pending_consent"] = ticket
        ui.navigate.to("/")
        return
    await ui.context.client.connected()
    data = await api("consent/" + ticket)
    profile = await api("profile")
    if not data or not profile:
        return
    with ui.card().classes("w-[490px] max-w-full mx-auto"):
        brand()
        heading("Authorize AI access?")
        note(profile["name"] + " · " + profile["city"])
        ui.label(data["redirect"]).classes("font-bold break-all")
        note(
            "Only approve a connection you started. The client will have these permissions for one hour."
        )
        descriptions = {
            "restaurants:read": "Search restaurants and dishes",
            "menu:read": "Read restaurant menus",
            "cart:read": "Read your cart and preview checkout",
            "cart:write": "Add, edit, replace or clear cart items",
            "orders:read": "Read your order history and tracking",
            "orders:write": "Place confirmed orders and cancel eligible orders",
        }
        full_access = set(data["available"]) == set(descriptions)
        if full_access:
            note(
                "Full ordering access includes menus, cart changes, your delivery address, "
                "order history, tracking, placement and cancellation. Confirm each order or "
                "cancellation in chat. This simulator has no payments or real deliveries."
            )
            button("Allow full ordering access", lambda: decide("allow", full=True))
            ui.label("Or choose individual permissions").classes("font-bold")
        missing = set(data.get("missing", []))
        if missing:
            note(
                "Recent requests needed "
                + ", ".join(sorted(missing))
                + ". Signing in again alone will not unlock them."
            )
            if missing.difference(data["available"]):
                note(
                    "Some permissions are unavailable. Deny and recreate the connection with the required scopes."
                )
        choices = {
            scope: ui.checkbox(f"{descriptions[scope]} ({scope})", value=scope in data["scopes"])
            for scope in data["available"]
        }
        shopping = {"cart:read", "cart:write", "orders:read"}
        if shopping <= choices.keys():

            def select_shopping():
                for scope in shopping:
                    choices[scope].value = True

            button("Select cart and order tracking", select_shopping, flat=True)
        if set(choices) != set(descriptions):
            note(
                "Only permissions requested by this client are available. Reconnect with the required scopes to request more."
            )
        note(
            "Cart and order access can reveal your delivery address. Write access permits changes, orders and cancellations."
        )

        keep_limited = None
        if missing:
            keep_limited = ui.checkbox("Continue even if recent requests will remain blocked")

        async def decide(choice, *, full=False):
            chosen = (
                list(choices)
                if full and full_access
                else [scope for scope, box in choices.items() if box.value]
            )
            if choice == "allow" and not chosen:
                ui.notify("Choose at least one permission or deny access.")
                return
            if (
                choice == "allow"
                and missing.difference(chosen)
                and keep_limited
                and not keep_limited.value
            ):
                ui.notify("Select the missing permissions or confirm limited access.")
                return
            result = await api(
                "consent/" + ticket + "/" + choice, {"scopes": chosen} if choice == "allow" else {}
            )
            if result:
                ui.navigate.to(result["url"])

        button("Allow access", lambda: decide("allow"), flat=full_access)
        button("Deny", lambda: decide("deny"), flat=True)


@ui.page("/chat")
@ui.page("/genie")
async def home():
    style()
    if not gui.storage.user.get("jwt"):
        ui.navigate.to("/")
        return
    ui.add_head_html("""
        <script type="text/python" src="/voice/dictate.py"></script>
        <script defer src="/voice/vosk.js"></script>
        <script defer src="/voice/brython.js"></script>
    """)
    await ui.context.client.connected()
    p = await api("profile")
    if not p:
        return
    thread = gui.storage.tab.get("thread", "main")
    version = (await api("conversation?thread=" + quote(thread, safe="")) or {}).get("version", "")
    sender = None
    snapshot: dict = {}
    controls = []

    def remember(d):
        key = "seen:" + p["city"]
        gui.storage.user[key] = [d["id"]] + [k for k in gui.storage.user.get(key, []) if k != d["id"]][
            :11
        ]

    async def browse(search, menu=False):
        nonlocal version
        data = await api(
            "browse", dict(thread=thread, context_version=version, search=search, menu=menu)
        )
        if data:
            version = data["context_version"]
        return data

    async def logout():
        await api("logout", {})
        gui.storage.user.clear()
        ui.navigate.to("/")

    def switch(key):
        gui.storage.tab["thread"] = key
        ui.navigate.to("/chat")

    async def page_settings(dialog):
        dialog.close()
        await page("AI integrations")

    async def show_profile():
        with ui.dialog() as dialog, ui.card().classes("w-96 max-w-full"):
            heading("Your preferences")
            button("Settings · AI integrations", lambda: page_settings(dialog), "link", True)
            values = fields(p)
            note("Saving changes clears this cart and its previews.")

            async def save():
                if await api("profile", values(), "PUT"):
                    ui.navigate.to("/genie")

            button("Save preferences", save)
        dialog.open()

    async def ask(prompt=""):
        await page("Chat")
        if prompt and sender:
            await sender(prompt)

    async def search_nav():
        await page("Explore")

    with ui.row().classes("nav w-full items-center"):
        with ui.element("div").classes("cursor-pointer").on("click", lambda: page("Home")):
            brand()
        button(p["city"], show_profile, "place", True)
        nav = ui.input(placeholder="Search for food").props("outlined dense").classes("flex-1 min-w-36")
        nav.on("keydown.enter", search_nav)
        button("Search", search_nav, "search", True)
        button("Ask Genie", lambda: ask(), "auto_awesome")
        button("Orders", lambda: page("Orders"), "receipt_long", True)
        badge = button("Cart", lambda: page("Cart"), "shopping_bag")
        with (
            ui.button(icon="account_circle").props('flat aria-label="Account"'),
            ui.menu() as account,
        ):
            for dest in ["Home", "Explore", "History", "Group", "Results", "AI integrations"]:
                button(dest, lambda n=dest: open_account(n), flat=True).classes("w-full")
            ui.menu_item("Profile", show_profile)
            ui.menu_item("Log out", logout)

    async def open_account(n):
        account.close()
        await page(n)

    editing = False

    async def change(display_revision=None, **args):
        nonlocal editing
        if editing:
            return
        editing = True
        try:
            before = await api("view_cart", {})
            if not before and args.get("operation") != "clear":
                return
            if display_revision is not None and (not before or before["revision"] != display_revision):
                await refresh()
                ui.notify("Your cart changed. Review the current quantities first.", type="warning")
                return
            if before:
                args["expected_revision"] = before["revision"]
            args["operation_id"] = secrets.token_hex(16)
            result = await api("add_to_cart", args)
            updated = await refresh()
            if (
                result
                and updated
                and (
                    (before and verified(before, args, result, updated))
                    or (not before and result == updated and not updated["items"])
                )
            ):
                ui.notify("Cart updated", type="positive")
            elif result:
                ui.notify("Cart update could not be verified. Check your cart.", type="warning")
            if current["page"] == "Cart":
                await page("Cart")
        finally:
            editing = False

    def controls_for(box, d, rules, portions):
        k = d["id"]
        line = next((i for i in snapshot.get("items", []) if i["id"] == k), None)
        rev = snapshot.get("revision")
        box.clear()
        with box:
            if line:
                qty = line["quantity"]
                button(
                    "",
                    lambda: change(
                        display_revision=rev,
                        operation="set" if qty > 1 else "remove",
                        dish_id=k,
                        quantity=max(1, qty - 1),
                    ),
                    "remove",
                    True,
                ).props('aria-label="Decrease"')
                ui.label(str(qty))
                button(
                    "",
                    lambda: change(display_revision=rev, dish_id=k, quantity=1, **(rules or {})),
                    "add",
                    True,
                ).props('aria-label="Increase"')
            else:
                button(
                    "Add",
                    lambda: change(display_revision=rev, dish_id=k, quantity=portions, **(rules or {})),
                    "add",
                )
            button("Menu", lambda: menu(d, rules), "restaurant_menu", True)

    async def replace(d, rev):
        data = await api("get_menu", dict(restaurant_id=d["restaurant_id"], **snapshot["filters"]))
        if not data:
            return
        with ui.dialog() as window, ui.card():
            heading("Replace " + d["name"])

            async def choose(k):
                window.close()
                await change(
                    display_revision=rev,
                    operation="replace",
                    dish_id=d["id"],
                    replace_id=k,
                    quantity=d["quantity"],
                )

            choices = [i for i in data["items"] if i["id"] not in {a["id"] for a in snapshot["items"]}]
            if not choices:
                note("No other eligible dishes here.")
            for item in choices:
                button(f"{item['name']} · ₹{item['price']}", lambda k=item["id"]: choose(k), flat=True)
            button("Close", window.close)
        window.open()

    def dish(d, edit=False, adding=True, rules=None, portions=1, revision=None, position=None):
        with ui.column().classes("dish"):
            picture(d, "thumb" if edit or not adding else "photo")
            if position:
                ui.label(str(position)).classes("rank")
            if edit:
                note(f"Line total ₹{d['line_total']}")
                button("Replace", lambda: replace(d, revision), flat=True)
            with ui.row().classes("w-full justify-between items-center"):
                ui.label(d["name"]).classes("font-bold text-base")
                ui.label("₹" + str(d["price"])).classes("font-bold")
            if "distance_km" in d:
                origin = "city centre" if p.get("lat") is None else "saved location"
                note(f"About {d['distance_km']} km from {origin}")
            note(
                f"{d['restaurant']} · Dish ★ {d['rating']} · Restaurant ★ {d['restaurant_rating']} · {d['eta']} min estimate ({d.get('eta_origin', 'delivery area')})"
            )
            note(
                f"{d['veg_type']} {'· Jain' if d['jain_friendly'] else ''} · Spice {d['spice_level']}/5 · Prep {d['prep_minutes']} min"
            )
            note("Listed allergens — " + (", ".join(d["allergens"]) or "none listed"))
            k = d["id"]
            if edit:
                q = d["quantity"]
                with ui.row().classes("items-center gap-1"):
                    button(
                        "",
                        lambda: change(
                            display_revision=revision,
                            operation="set" if q > 1 else "remove",
                            dish_id=k,
                            quantity=max(1, q - 1),
                        ),
                        "remove",
                        True,
                    )
                    ui.label(str(q))
                    button(
                        "",
                        lambda: change(
                            display_revision=revision, operation="set", dish_id=k, quantity=q + 1
                        ),
                        "add",
                        True,
                    )
                    button(
                        "",
                        lambda: change(display_revision=revision, operation="remove", dish_id=k),
                        "delete_outline",
                        True,
                    )
            elif adding:
                box = ui.row().classes("items-center gap-1")
                controls.append((box, d, rules, portions))
                controls_for(box, d, rules, portions)
            else:
                note(f"Quantity {d.get('quantity', 1)}")

    async def menu(d, rules=None):
        remember(d)
        await page("Menu", d, rules)

    async def review():
        data = await api("preview_order", {})
        if not data:
            return
        with ui.dialog() as dialog, ui.card().classes("w-[500px] max-w-full"):
            heading("Review your order")
            for d in data["items"]:
                dish(d, adding=False)
            note(f"{data['address']}, {data['city']} · {data['eta']} min")
            note("Diet and listed allergens checked. " + data["warning"])
            heading(f"Total ₹{data['total']}")
            extra = (
                ui.checkbox("I separately approve this order over ₹2,000")
                if data["high_value"]
                else None
            )

            async def confirm():
                if extra is not None and not extra.value:
                    ui.notify("Additional approval required")
                    return
                submit.disable()
                result = await api(
                    "place_order",
                    dict(confirmation_id=data["confirmation_id"], confirm_high_value=data["high_value"]),
                )
                dialog.close()
                await refresh()
                if result:
                    await page("Orders")

            submit = button("Confirm order", confirm, "check")
            button("Go back", dialog.close, flat=True)
        dialog.open()

    def cart(data):
        heading("Your cart")
        if not data["items"]:
            note("Add a dish to start your order.")
            return
        for d in data["items"]:
            dish(d, True, revision=data["revision"])
        cap = data["filters"]["budget"]
        if cap:
            ui.linear_progress(value=min(data["total"] / cap, 1), show_value=False)
            note(f"Budget ₹{cap}")
        note(f"Subtotal ₹{data['subtotal']} · {data['eta']} min")
        heading(f"Total ₹{data['total']}")
        note(f"{data['address']}, {data['city']} · Charges ₹{data['total'] - data['subtotal']}")
        button("Review order", review, "receipt_long").classes("w-full")
        button(
            "Clear cart", lambda: change(display_revision=data["revision"], operation="clear"), flat=True
        )

    shown_revision = -1
    refresh_seq = 0

    async def refresh():
        nonlocal shown_revision, refresh_seq
        refresh_seq += 1
        seq = refresh_seq
        data = await api("view_cart", {})
        if seq != refresh_seq or (data and data["revision"] < shown_revision):
            return None
        changed = not data or shown_revision != data["revision"]
        if changed:
            snapshot.clear()
            snapshot.update(data or {})
            badge.text = (
                f"Cart {sum(i['quantity'] for i in snapshot.get('items', []))} · ₹{snapshot.get('total', 0)}"
                if data
                else "Cart unavailable"
            )
            controls[:] = [t for t in controls if not t[0].is_deleted]
            for t in controls:
                controls_for(*t)
            side.clear()
            with side:
                if data:
                    shown_revision = data["revision"]
                    cart(data)
                else:
                    shown_revision = -1
                    note("Cart details unavailable.")
                    button("Retry", refresh)
                    button("Reset unavailable cart", lambda: change(operation="clear"))
            if current["page"] == "Cart":
                middle.clear()
                with middle:
                    if data:
                        cart(data)
                    else:
                        note("Refresh to verify your cart.")
        return data

    async def cancel(oid):
        if await api("cancel_order", dict(order_id=oid)):
            await page("Orders")

    async def reorder(order):
        await change(**batch(order["items"]))
        await page("Cart")

    async def orders():
        data = await api("track_order", {})
        if not data:
            return
        if not data["orders"]:
            note("Your orders will appear here.")
        for o in data["orders"]:
            with ui.card().classes("w-full"):
                ui.label(o["status"].replace("_", " ")).classes("text-green-800 font-bold")
                note(o["order_id"] + " · ₹" + str(o["total"]))
                note("Simulated tracking · " + " → ".join(i["status"] for i in o["history"]))
                for d in o["items"]:
                    ui.label(f"{d['quantity']} × {d['name']}")
                button("Reorder", lambda row=o: reorder(row), flat=True)
                if o["status"] in ("PLACED", "ACCEPTED"):
                    button("Cancel order", lambda oid=o["order_id"]: cancel(oid), flat=True)

    async def answer(q, a, send, live_turn=False):
        ui.label(q).classes("question")
        if not facts.checked(a):
            facts.event("display", "render", False, 0)
            note("This answer could not be verified. Please repeat your search.")
            return
        note(" → ".join(x["tool"].replace("_", " ") for x in a["trace"]) + " · " + a["model"])
        ui.label(a["text"]).classes("font-bold text-lg")
        if a["data"].get("candidates"):
            note("Matching options")
            for row in a["data"]["candidates"]:
                note(f"{row['name']} · {row['restaurant']} · ₹{row['price']} · ★ {row['rating']}")
        for pos, d in enumerate(a["data"].get("items", []), 1):
            if live_turn:
                # Yield between verified cards so the UI can flush updates in display order.
                await asyncio.sleep(0)
                if ui.context.slot.parent.is_deleted:
                    return
            dish(
                d,
                position=a["data"].get("position") or pos,
                adding=a["kind"] in ("suggest", "alternatives") or bool(a["data"].get("alternative")),
                portions=a["data"].get("quantity", 1),
                rules={
                    k: v
                    for k, v in effective_limits(a["filters"]).items()
                    if k in ("diet", "budget", "max_minutes", "allergens")
                },
            )
        if a["kind"] == "suggest" and a["data"].get("items"):
            compare(send, a.get("context_version"), lambda: version)
        if os.getenv("GEMINI_API_KEY"):
            if a.get("source"):
                button("Listen", lambda: playback(a), "volume_up", True)
        if a["kind"] == "preview":
            note(f"{a['data']['address']} · {a['data']['eta']} min · " + a["data"]["warning"])
            button("Review order", review)
        if a["kind"] == "order":
            note(a["data"]["order_id"] + " · " + a["data"]["status"])

    async def conversation():
        nonlocal version, sender
        state = await api("conversation?thread=" + quote(thread, safe=""))
        if not state:
            return
        rows = state["rows"]
        version = state["version"]
        heading(f"Hello, {p['name']}")
        hour = datetime.now(timezone(timedelta(hours=5, minutes=30))).hour
        meal = (
            "breakfast" if hour < 11 else "lunch" if hour < 16 else "snacks" if hour < 19 else "dinner"
        )
        note("Ideas for " + meal + " · " + p["diet"] + " · " + p["city"])
        with ui.row().classes("gap-1"):
            for prompt in ["Spicy under ₹300", "Recommend " + meal, "Order my usual"]:
                button(prompt, lambda msg=prompt: send(msg), flat=True)
        feed = ui.column().classes("w-full")

        async def send(text):
            nonlocal version
            if not text.strip() or not submit.enabled:
                return
            submit.disable()
            busy.visible = True
            try:
                from starlette.requests import Request

                from .agent import respond
                from .main import authenticate

                token = gui.storage.user.get("jwt", "")
                req = Request(
                    {"type": "http", "headers": [(b"authorization", ("Bearer " + token).encode())]}
                )
                uid = await authenticate(req)

                def emit(step):
                    progress.text = step["tool"].replace("_", " ").capitalize() + (
                        " ✓" if step["ok"] else " failed"
                    )

                result = await respond(uid, token, p, text[:600], thread, emit, context_version=version)
                if result:
                    version = result.get("context_version", version)
                    with feed:
                        await answer(text, result, send, True)
                    await refresh()
                    entry.run_method("focus")
            except Exception as exc:
                import logging

                logging.warning("Chat interrupted %s", type(exc).__name__)
                await refresh()
                ui.notify(
                    "Chat interrupted. Check your cart and orders before retrying.", type="negative"
                )
            finally:
                submit.enable()
                busy.visible = False
                progress.text = ""

        sender = send
        progress = note("")
        busy = ui.spinner()
        busy.visible = False
        ui.label("").classes("dictation-status").props('role="status" aria-live="polite"')
        with ui.row().classes("w-full items-center no-wrap composer"):
            entry = (
                ui.element("input")
                .classes("genie-entry flex-1 min-w-0 px-2 py-3 text-base")
                .props(
                    'placeholder="Ask Genie for a dish…" aria-label="Message" autocomplete="off" maxlength=600'
                )
            )
            entry.on("twiggy-submit", lambda event: send(event.args["detail"]), ["detail"])
            ui.button(icon="mic").props('flat aria-label="Voice input" aria-pressed="false"').classes(
                "genie-mic"
            )
            submit = ui.button(icon="send").classes("genie-send").props('unelevated aria-label="Send"')

        with feed:
            for row in rows:
                await answer(row["question"], row["answer"], send)

    async def storefront():
        from .recommendations import recommend

        loader = ui.skeleton().classes("w-full h-60")
        data = await api("market")
        loader.delete()
        if not data:
            return
        rows = [d for d in data["items"] if d["is_open"]]
        history = await api("track_order", {})
        previous = [o for o in (history or {}).get("orders", []) if o["status"] != "CANCELLED"]
        seen = gui.storage.user.get("seen:" + p["city"], [])
        fav = [i["id"] for o in previous for i in o["items"]]
        picks = recommend(rows, "general", seen, fav, []) if rows else []
        with ui.element("section").classes("hero"):
            with ui.column():
                ui.label("DELIVERING IN " + p["city"].upper()).classes("eyebrow")
                ui.label("What are you craving?").classes("big")
                wish = (
                    ui.input(placeholder="Tell Genie what you feel like eating…")
                    .props("outlined")
                    .classes("w-full")
                )
                wish.on("keydown.enter", lambda: ask(wish.value))
                with ui.row():
                    button("Ask Genie", lambda: ask(wish.value), "auto_awesome")
                    button("Explore food", lambda: page("Explore"), "east", True)
                with ui.row().classes("gap-1"):
                    for hint in ["Quick lunch", "Best rated", "Dinner under ₹300"]:
                        button(hint, lambda h=hint: ask(h), flat=True).classes("chip")
            if picks:
                picture(picks[0], "heroart")
        if not rows:
            note("No eligible dishes here. Check your location or preferences.")
            return
        heading("Explore cuisines")

        async def category(c):
            nav.value = c
            await page("Explore", category_name=c)

        with ui.row().classes("strip"):
            for cuisine in sorted({d["cuisine"] for d in rows}):
                with ui.button(on_click=lambda c=cuisine: category(c)).props("flat").classes("tile"):
                    picture(next(d for d in rows if d["cuisine"] == cuisine), "roundart")
                    ui.label(cuisine)
        note("Representative illustrations · Menus follow your saved preferences")

        def shelf(title, items):
            if not items:
                return
            heading(title)
            with ui.row().classes("strip"):
                for item in items[:6]:
                    dish(item)

        def restaurants(title, key):
            heading(title)
            with ui.row().classes("strip"):
                grouped: dict = {}
                for row in sorted(data["items"], key=lambda i: (not i["is_open"], key(i))):
                    grouped.setdefault(row["restaurant_id"], []).append(row)
                for group in list(grouped.values())[:8]:
                    item = min(group, key=lambda i: i["price"])
                    with ui.card().classes("venue"):
                        picture(item)
                        ui.label(item["restaurant"]).classes("font-bold text-lg")
                        note(
                            f"★ {item['restaurant_rating']} · {item['cuisine']} · {'Open' if item['is_open'] else 'Closed'}"
                        )
                        note(
                            f"From ₹{item['price']} · {min(i['eta'] for i in group)}+ min · {item['distance_km']} km from {item['eta_origin']}"
                        )
                        if any(i["veg_type"] == "veg" for i in group):
                            note("● Vegetarian options")
                        button("View menu", lambda i=item: menu(i), "restaurant_menu")

        shelf("Recommended for you", picks)
        restaurants("Top-rated restaurants", lambda i: -i["restaurant_rating"])
        shelf("Highest-rated dishes", sorted(rows, key=lambda i: -i["rating"]))
        shelf("Recently viewed menus", [i for k in seen for i in rows if i["id"] == k])
        if previous:
            heading("Order again")
            for o in previous[:3]:
                button(
                    ", ".join(i["name"] for i in o["items"]),
                    lambda order=o: reorder(order),
                    "replay",
                    True,
                )
        restaurants("Nearby restaurants", lambda i: i["distance_km"])
        shelf("Budget friendly", sorted(rows, key=lambda i: i["price"]))
        shelf("Fast delivery", sorted(rows, key=lambda i: i["eta"]))
        shelf("Vegetarian picks", [i for i in picks if i["veg_type"] == "veg"])

    async def explore(venue=None, rules=None, category_name=""):
        if venue:
            with ui.row().classes("items-center w-full"):
                picture(venue, "thumb")
                with ui.column().classes("gap-1"):
                    heading(venue["restaurant"])
                    note(
                        f"{venue['cuisine']} · {venue['city']} · ★ {venue['restaurant_rating']} · {venue['open_hours']} · {'Open' if venue['is_open'] else 'Closed'}"
                    )
                    note("Delivery varies with preparation time · See each dish")
            button("All restaurants", lambda: page("Home"), "west", True)
        else:
            heading("Explore " + p["city"])
        q = (
            ui.input("Restaurant, cuisine or dish", value="" if venue else nav.value)
            .props("outlined dense")
            .classes("w-full")
        )
        with ui.row().classes("items-center"):
            budget = ui.number("Max ₹ / dish", min=1).classes("w-24")
            eta = ui.number("Max minutes", min=1).classes("w-28")
            sort = ui.select(
                ["rating", "eta", "price", "value", "spice"], value="rating", label="Sort by"
            ).classes("w-28")
            stars = ui.select([0, 3, 4, 4.5, 4.8], value=0, label="Min stars").classes("w-24")
            spice = ui.select(list(range(6)), value=5, label="Max spice").classes("w-24")
            avoid = (
                ui.select(sorted(known), multiple=True, value=[], label="Avoid allergens")
                .classes("w-40")
                .props("use-chips")
            )
            veg = ui.checkbox("Vegetarian")

        async def family_filter(name):
            q.value = name
            await find()

        async def find(offset=0):
            if not apply.enabled:
                return
            apply.disable()
            results.clear()
            with results:
                ui.skeleton().classes("w-full h-48")
            try:
                await load_results(offset)
            finally:
                if not apply.is_deleted:
                    apply.enable()

        async def load_results(offset):
            from .commerce import combine

            limits = combine(
                rules or {},
                dict(
                    diet="veg" if veg.value else "nonveg",
                    allergens=avoid.value,
                    max_minutes=eta.value or None,
                ),
            )
            args = dict(
                **limits,
                query=q.value,
                max_price=budget.value or None,
                sort=sort.value,
                max_spice=spice.value,
                min_dish_rating=stars.value,
                offset=offset,
                limit=25 if venue else 10,
            )
            if category_name and category_name == q.value:
                args["scope"] = "cuisine"
            if venue:
                args.update(restaurant_id=venue["restaurant_id"], open_only=venue["is_open"])
            data = await browse(args, bool(venue))
            if results.is_deleted:
                return
            results.clear()
            if not data:
                with results:
                    note("Could not load results. Check filters and try again.")
                return
            if venue and not families.default_slot.children:
                names = sorted({row["name"].partition(" (")[0] for row in data["items"]})
                with families:
                    button("All dishes", lambda: family_filter(""), flat=True).classes("chip")
                    for family_name in names:
                        button(family_name, lambda n=family_name: family_filter(n), flat=True).classes(
                            "chip"
                        )
            with results:
                note(
                    str(data["count"]) + " matches · Representative illustrations"
                    if data["count"]
                    else "No matches. Try changing your filters."
                )
                with ui.element("div").classes("cards"):
                    for pos, d in enumerate(data["items"], 1):
                        dish(d, rules=limits, position=pos, adding=d["is_open"])
                with ui.row():
                    if offset:
                        button("Previous", lambda: find(offset - 10))
                    if offset + 10 < data["count"] and not venue:
                        button("Next", lambda: find(offset + 10))

        q.on("keydown.enter", lambda: find())
        apply = button("Apply filters", lambda: find(), "tune")
        families = ui.row().classes("strip")
        families.visible = bool(venue)
        results = ui.column().classes("w-full")
        await find()

    current = {"page": "Home"}

    async def page(name, venue=None, rules=None, category_name=""):
        current["page"] = name
        popup.clear()
        popup.visible = False
        fab.visible = name != "Chat"
        shell.classes(
            add="chatlayout" if name == "Chat" else "", remove="" if name == "Chat" else "chatlayout"
        )
        rail.visible = side.visible = name == "Chat"
        middle.clear()
        controls[:] = [t for t in controls if not t[0].is_deleted]
        with middle:
            if name == "Home":
                await storefront()
            elif name == "Chat":
                await conversation()
            elif name in ("Explore", "Menu"):
                await explore(venue, rules, category_name)
            elif name == "AI integrations":
                from .integration_view import settings

                await settings(api, button, heading, note, lambda: page(name))
            elif name == "Results":
                dashboard()
            elif name == "Group":
                await panel(api, refresh, heading, note, button)
            elif name == "Cart":
                data = await api("view_cart", {})
                if data:
                    cart(data)
            elif name == "Orders":
                heading("My orders")
                await orders()
            else:
                heading("Conversations")
                seen = set()
                for row in reversed(await api("messages") or []):
                    if row["thread"] not in seen:
                        button(row["question"][:55], lambda key=row["thread"]: switch(key), flat=True)
                        seen.add(row["thread"])
                if not seen:
                    note("No conversations yet.")

    async def toggle():
        if popup.visible:
            popup.visible = False
            return
        popup.clear()
        popup.visible = True
        with popup:
            with ui.row().classes("items-center gap-1"):
                button("Full chat", lambda: page("Chat"), "open_in_full", True)
                button("Cart", lambda: page("Cart"), "shopping_bag", True).bind_text_from(badge, "text")
                button("", toggle, "close", True).props('aria-label="Minimize"')
            with ui.expansion("Cart preview").classes("w-full"):
                ui.label().bind_text_from(
                    badge,
                    "text",
                    backward=lambda _: (
                        ", ".join(f"{i['quantity']} × {i['name']}" for i in snapshot.get("items", []))
                        or "Your cart is empty"
                    ),
                )
                button("Review order", review, "receipt_long", True)
            await conversation()

    fab = button("Genie", toggle, "auto_awesome").classes("fab")
    popup = ui.card().classes("popup")
    popup.visible = False
    with ui.element("div").classes("shell") as shell:
        with ui.column().classes("rail") as rail:
            button("New chat", lambda: switch(secrets.token_hex(8)), "add")
            for name, icon in [
                ("Home", "home"),
                ("Chat", "auto_awesome"),
                ("Explore", "travel_explore"),
                ("Orders", "receipt_long"),
                ("History", "history"),
                ("Group", "groups"),
                ("Results", "insights"),
            ]:
                button(name, lambda n=name: page(n), icon, True)
            button("Profile", show_profile, "person", True)
            button("Log out", logout, "logout", True)
        middle = ui.column().classes("w-full")
        side = ui.card().classes("sidecart w-full")
    live = note("")

    async def tick():
        if not editing:
            await refresh()
        data = await api("track_order", {})
        if data and data["orders"]:
            last = data["orders"][0]
            value = (
                last["order_id"]
                + " · "
                + last["status"]
                + " · ETA "
                + datetime.fromtimestamp(
                    last["estimated_at"], timezone(timedelta(hours=5, minutes=30))
                ).strftime("%H:%M IST")
            )
            if live.text != value:
                live.text = value
                if current["page"] == "Orders":
                    await page("Orders")

    await refresh()
    await page(
        "Group"
        if gui.storage.user.get("join")
        else "Chat"
        if ui.context.client.request.url.path == "/chat"
        else "Home"
    )
    ui.timer(8, tick)


def mount(app):
    ui.run_with(
        app,
        title="Twiggy Genie",
        storage_secret=secret,
        session_middleware_kwargs=dict(https_only=production, same_site="lax"),
        show_welcome_message=False,
    )
