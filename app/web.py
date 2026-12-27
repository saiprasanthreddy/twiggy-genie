"""Server-driven NiceGUI views. No application JavaScript."""

import math
import os
import random
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import httpx
from nicegui import app as gui
from nicegui import ui

from . import facts
from .cart_checks import batch, verified
from .commerce import effective_limits, known
from .db import cities, production, secret
from .group_view import panel
from .insights import dashboard
from .stream import compare
from .voice import playback

base = "http://127.0.0.1:" + os.getenv("PORT", "8000")


def plate():
    rng = random.Random(22)
    svg = '<svg viewBox="0 0 420 420" width="100%" role="img" aria-label="Illustrated biryani bowl"><circle cx="215" cy="223" r="188" fill="#deac70"/><circle cx="207" cy="207" r="189" fill="#194d3c"/><circle cx="207" cy="207" r="175" stroke="#eab568" fill="#faf4de" stroke-width="5"/><circle cx="207" cy="207" r="155" fill="#e7a644"/>'
    for _ in range(1200):
        a = rng.random() * 6.283
        r = 148 * math.sqrt(rng.random())
        x = round(207 + r * math.cos(a))
        y = round(207 + r * math.sin(a))
        color = rng.choice(["#fff2bd", "#ffd26e", "#f6b94f", "#fff8dc", "#cc6220"])
        svg += f'<ellipse rx="8" ry="2.8" fill="{color}" transform="translate({x} {y}) rotate({rng.randrange(180)})"/>'
    for x, y in [(125, 145), (244, 301), (300, 153), (198, 216), (119, 258), (285, 218), (204, 106)]:
        svg += f'<g transform="translate({x} {y}) rotate({x})"><rect x="-22" y="-19" width="47" height="45" rx="9" fill="#a43613"/><rect x="-22" y="-23" width="42" height="39" rx="9" fill="#ef6023"/><path d="M-15 -14h23M-15 -4h23" stroke="#ffa940" stroke-width="5"/><ellipse cx="22" cy="18" rx="18" ry="8" fill="#176441"/><ellipse cx="8" cy="34" rx="8" ry="17" fill="#438a42"/></g>'
    return (
        svg
        + '<g transform="translate(320 304)"><circle r="50" fill="#749531"/><circle r="44" fill="#fff6be"/>'
        + "".join(
            f'<path d="M0 -4L-13 -36Q0 -42 13 -36Z" fill="#c2d754" transform="rotate({i * 45})"/>'
            for i in range(8)
        )
        + "</g></svg>"
    )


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


def fields(p):
    controls: dict = {}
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

    def auth(signup):
        with ui.dialog() as dialog, ui.card().classes("w-96 max-w-full"):
            heading("Create account" if signup else "Welcome back")
            email = ui.input("Email").props("outlined dense").classes("w-full")
            password = (
                ui.input("Password · 8+ characters", password=True, password_toggle_button=True)
                .props("outlined dense")
                .classes("w-full")
            )
            if signup:
                values = fields({})

            async def submit():

                send.disable()
                try:
                    data = dict(email=email.value, password=password.value)
                    if signup:
                        data["profile"] = values()
                    result = await api("signup" if signup else "login", data)
                    if result:
                        gui.storage.user["jwt"] = result["token"]
                        ui.navigate.to("/genie")
                finally:
                    send.enable()

            send = button("Create account" if signup else "Sign in", submit).classes("w-full")
        dialog.open()

    with ui.row().classes("w-full items-center justify-between"):
        brand()
        button("Sign in", lambda: auth(False), "login", True)
    with ui.element("section").classes("hero"):
        with ui.column().classes("gap-6"):
            ui.label("YOUR PERSONAL FOOD ASSISTANT").classes("eyebrow")
            ui.label("What are you craving?").classes("big")
            ui.label(
                "Tell Genie your budget, tastes and dietary needs. Review every dish before you order."
            ).classes("text-lg max-w-md")
            button("Start ordering", lambda: auth(True), "arrow_forward").classes("px-6 py-3 text-base")
        ui.html(plate(), sanitize=False).classes("w-full")
    with ui.row().classes("w-full"):
        for icon, title, example in [
            ("local_fire_department", "Something spicy", "Find spicy veg food under ₹300"),
            ("eco", "Made for you", "Jain dinner without dairy"),
            ("schedule", "Short on time", "Order biryani within 35 minutes"),
        ]:
            with ui.card().classes("flex-1 min-w-60"):
                ui.icon(icon, size="26px", color="primary")
                ui.label(title).classes("font-bold text-lg")
                note(example)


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
    version = ""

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
        ui.navigate.to("/genie")

    async def show_profile():
        with ui.dialog() as dialog, ui.card().classes("w-96 max-w-full"):
            heading("Your preferences")
            values = fields(p)
            note("Saving changes clears this cart and its previews.")

            async def save():
                if await api("profile", values(), "PUT"):
                    ui.navigate.to("/genie")

            button("Save preferences", save)
        dialog.open()

    with ui.row().classes("w-full items-center justify-between"):
        brand()
        with ui.row().classes("items-center gap-1"):
            button(p["city"], show_profile, "place", True)
            button("Cart", lambda: page("Cart"), "shopping_bag")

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

    def dish(d, edit=False, adding=True, rules=None, portions=1, revision=None):
        with ui.column().classes("dish"):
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
                with ui.row():
                    button("Add", lambda: change(dish_id=k, quantity=portions, **(rules or {})), "add")
                    button("Menu", lambda: menu(d, rules), "restaurant_menu", True)
            else:
                note(f"Quantity {d.get('quantity', 1)}")

    async def menu(d, rules=None):
        data = await browse(dict(restaurant_id=d["restaurant_id"], **(rules or {})), True)
        if data:
            with ui.dialog() as dialog, ui.card().classes("w-[520px] max-w-full"):
                heading(d["restaurant"])
                note(d["cuisine"] + " · " + d["open_hours"])
                for row in data["items"]:
                    dish(row, rules=rules)

            async def closed():
                if current["page"] == "Chat":
                    await page("Chat")

            dialog.on("hide", closed)
            dialog.open()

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

    def answer(q, a, send):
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
        for d in a["data"].get("items", []):
            dish(
                d,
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
        nonlocal version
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
                        answer(text, result, send)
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
                answer(row["question"], row["answer"], send)

    async def explore():
        heading("Explore " + p["city"])
        q = ui.input("Restaurant, cuisine or dish").props("outlined dense").classes("w-full")
        with ui.row():
            budget = ui.number("Max ₹", min=1).classes("w-24")
            eta = ui.number("Max minutes", min=1).classes("w-28")
            sort = ui.select(["rating", "eta", "price"], value="rating", label="Sort by").classes("w-28")

        async def find(offset=0):
            data = await browse(
                dict(
                    query=q.value,
                    max_price=budget.value,
                    max_minutes=eta.value,
                    sort=sort.value,
                    offset=offset,
                ),
            )
            if not data:
                return
            results.clear()
            with results:
                note(str(data["count"]) + " matches")
                for d in data["items"]:
                    dish(
                        d,
                        rules={
                            k: v
                            for k, v in {"budget": budget.value, "max_minutes": eta.value}.items()
                            if v
                        },
                    )
                with ui.row():
                    if offset:
                        button("Previous", lambda: find(offset - 10))
                    if offset + 10 < data["count"]:
                        button("Next", lambda: find(offset + 10))

        button("Search", lambda: find(), "search")
        results = ui.column().classes("w-full")
        await find()

    current = {"page": "Chat"}

    async def page(name):
        current["page"] = name
        middle.clear()
        with middle:
            if name == "Chat":
                await conversation()
            elif name == "Explore":
                await explore()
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

    with ui.element("div").classes("shell"):
        with ui.column().classes("rail"):
            button("New chat", lambda: switch(secrets.token_hex(8)), "add")
            for name, icon in [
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
    await page("Group" if gui.storage.user.get("join") else "Chat")
    ui.timer(8, tick)


def mount(app):
    ui.run_with(
        app,
        title="Twiggy Genie",
        storage_secret=secret,
        session_middleware_kwargs=dict(https_only=production, same_site="lax"),
        show_welcome_message=False,
    )
