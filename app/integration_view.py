"""Connection management for signed-in customers."""

from datetime import datetime, timezone

from nicegui import ui

from .access import default, permissions, resource, scopes


async def settings(api, button, heading, note, reload_page):
    data = await api("connections")
    if not data:
        return
    heading("AI integrations")
    with ui.card().classes("w-full"):
        ui.label("Twiggy Genie · MCP connection").classes("text-lg font-bold")
        note("Streamable HTTP · Bearer or OAuth with S256 PKCE")
        ui.label(resource).classes("break-all")
        button("Copy server URL", lambda: ui.clipboard.write(resource), "content_copy", True)
        note(f"{len(data['grants'])} active credentials · Activity below includes in-app requests")
        with ui.expansion("Available tools & permissions").classes("w-full"):
            for k, v in permissions.items():
                note(k + " · " + v)
        with ui.expansion("How to connect").classes("w-full"):
            note(
                "For a client with custom headers, select Streamable HTTP, copy the server URL and set Authorization to Bearer followed by a space and the token. Keep secrets out of chat."
            )
            note(
                "OAuth clients must support public dynamic registration, the exact registered callback, S256 and the MCP resource URL. Sign in here and review each permission. Never approve a request you did not initiate."
            )
        note(
            "Choose the minimum permissions. Cart and order data can include your address. Orders write access allows placement and cancellation."
        )
        options = (
            ui.select(scopes, multiple=True, value=default.copy(), label="Access for 24 hours")
            .classes("w-full")
            .props("outlined use-chips")
        )

        button("Select all ordering permissions", lambda: options.set_value(scopes.copy()), flat=True)

        async def issue(key=None):
            if not options.value:
                ui.notify("Select at least one permission.")
                return
            issued = await api("connections", {"scopes": options.value, "replace": key})
            if not issued:
                return
            with ui.dialog() as dialog, ui.card().classes("w-96 max-w-full"):
                heading("Save this token now")
                note("Shown once. Store it privately.")
                ui.input(
                    "Personal token", value=issued["token"], password=True, password_toggle_button=True
                ).props("readonly").classes("w-full")
                button("Copy token", lambda: ui.clipboard.write(issued["token"]), "content_copy")
                button("Done", dialog.close, flat=True)
            dialog.on("hide", reload_page)
            dialog.open()

        button("Generate access token", lambda: issue(), "key")

    async def revoke(key):
        if await api("connections/" + key, method="DELETE"):
            await reload_page()

    for item in data["grants"]:
        with ui.card().classes("w-full"):
            ui.label(item["label"]).classes("font-bold")
            note(
                "Expires "
                + datetime.fromtimestamp(item["expires"], timezone.utc).strftime("%d %b %Y %H:%M UTC")
            )
            note(" · ".join(item["scopes"]))
            with ui.row():
                if item["label"] == "Personal bearer":
                    button(
                        "Regenerate with selected access", lambda key=item["id"]: issue(key), flat=True
                    )
                button("Revoke token", lambda key=item["id"]: revoke(key), "link_off", True)
    heading("Recent tool activity")
    if not data["history"]:
        note("No tool calls yet.")
    for row in data["history"]:
        note(f"{row['created_at'][:19]} · {row['tool']} · {'Succeeded' if row['ok'] else 'Denied'}")
