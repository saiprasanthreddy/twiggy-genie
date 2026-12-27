import asyncio
import os

from nicegui import app, ui

from .db import production


@ui.page("/join")
def invitation(group: str = "", code: str = ""):
    app.storage.user["join"] = {"group": group[:80], "invitation": code[:120]}
    ui.navigate.to("/")


async def panel(api, refresh, heading, note, button):
    store = app.storage.user
    pending = store.get("join") or {}
    dialogs = ui.column().classes("gap-0")
    box = ui.column().classes("w-full")
    last: dict = {}

    lock = asyncio.Lock()
    review_dialog = None

    async def send(action, **fields):
        if lock.locked():
            if action != "view":
                ui.notify("The group is updating. Please retry after refresh.")
            return
        async with lock:
            await dispatch(action, **fields)

    async def dispatch(action, **fields):
        nonlocal review_dialog
        if action not in ("create", "join", "view") and "revision" in last:
            fields["expected_revision"] = last["revision"]
        args = {"group": store.get("group", ""), **fields, "action": action}
        result = await api("group", args)
        if not result:
            if review_dialog:
                review_dialog.close()
                review_dialog = None
            if action == "view":
                box.clear()
                with box:
                    note("Group unavailable. Check the invitation or try again.")
                    button("Retry", lambda: send("view"))

                    def leave_view():
                        store.pop("group", None)
                        ui.navigate.to("/genie")

                    button("Leave this view", leave_view, flat=True)
                last.clear()
            elif store.get("group"):
                await dispatch("view")
            return
        if review_dialog and (
            result.get("revision") != last.get("revision")
            or result.get("warning")
            or result.get("items") != last.get("items")
        ):
            review_dialog.close()
            review_dialog = None
        if result.get("closed"):
            store.pop("group", None)
            if result.get("order_id"):
                ui.notify("Placed " + result["order_id"], type="positive")
            await refresh()
            await draw({})
            return
        store["group"] = result["group"]
        if action == "join":
            store.pop("join", None)
        if result.get("invitation"):
            origin = (
                "https://" + os.environ["PUBLIC_HOST"]
                if production
                else str(ui.context.client.request.base_url).rstrip("/")
            )
            link = origin + "/join?group=" + result["group"] + "&code=" + result.pop("invitation")
            with dialogs, ui.dialog() as dialog, ui.card().classes("w-96 max-w-full"):
                heading("Private invitation")
                note("Copy this link. It expires in 30 minutes. Generating another revokes this link.")
                ui.input(value=link).props("readonly outlined").classes("w-full")
                button("Close", dialog.close)
            dialog.open()
        if "preview" in result:
            p = result.pop("preview")
            with dialogs, ui.dialog() as review, ui.card().classes("w-96 max-w-full"):
                heading(f"Group total ₹{p['total']}")
                for d in p["items"]:
                    ui.label(f"{d['quantity']} × {d['name']} · ₹{d['line_total']}")
                note(f"{p['address']} · {p['eta']} min. {p['warning']}")
                extra = ui.checkbox("Separately approve over ₹2,000") if p["high_value"] else None

                async def confirm():
                    if extra is not None and not extra.value:
                        ui.notify("Check the additional approval first")
                        return
                    review.close()
                    await send(
                        "confirm",
                        confirmation_id=p["confirmation_id"],
                        confirm_high_value=p["high_value"],
                    )

                button("Confirm group order", confirm)
                button("Back", review.close, flat=True)
            review_dialog = review
            review.open()
        if last != result:
            await draw(result)

    async def draw(data):
        last.clear()
        last.update(data)
        box.clear()
        with box:
            heading("Group order")
            note(
                "Add dishes to your personal cart, then share a copy. Only the host can check out. Personal carts stay separate."
            )
            if store.get("join"):
                button("Accept invitation", lambda: send("join", **pending), "group_add")
            if not data:
                button("Start group", lambda: send("create"), "groups")
                return
            if data.get("warning"):
                note(data["warning"])
            with ui.row():
                button("Share my cart", lambda: send("share"))
                button("Withdraw my dishes", lambda: send("withdraw"), flat=True)
            for member in data["members"]:
                with ui.row().classes("items-center"):
                    ui.label(
                        member["name"]
                        + (" · host" if member["owner"] else "")
                        + (" · you" if member["mine"] else "")
                        + (f" · ₹{member['total']}" if member["total"] is not None else " · unavailable")
                    )
                    if data["host"] and not member["mine"]:
                        button(
                            "Remove", lambda key=member["member"]: send("remove", member=key), flat=True
                        )
            for d in data.get("items", []):
                note(f"{d['quantity']} × {d['name']} · ₹{d['line_total']}")
            if "total" in data:
                heading("₹" + str(data["total"]))
                note(f"Estimated delivery {data['eta']} min · shared revision {data['revision']}")
            if data["host"]:
                if data.get("items"):
                    button("Review shared cart", lambda: send("preview"))
                with ui.row():
                    button("New invite", lambda: send("invite"), flat=True)
                    button("Revoke invite", lambda: send("revoke"), flat=True)
                    button("Close group", lambda: send("close"), flat=True)

    async def poll():
        if store.get("group"):
            await send("view")

    await draw({})
    await poll()
    ui.timer(4, poll)
