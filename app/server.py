"""Create flat MCP signatures and typed REST bodies from identical models."""

import inspect
import os
from contextvars import ContextVar
from typing import Any, cast

from mcp import types
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from .access import active, first_challenge, ordering_scope, origin, permissions
from .commerce import Result, execute, tools

identity: ContextVar[str] = ContextVar("identity")
host = os.getenv("PUBLIC_HOST", "localhost")


class CommerceServer(FastMCP):
    async def list_tools(self):
        definitions = await super().list_tools()
        for tool in definitions:
            schemes = [{"type": "oauth2", "scopes": [permissions[tool.name]]}]
            cast(Any, tool).securitySchemes = schemes
            tool.meta = {**(tool.meta or {}), "securitySchemes": schemes}
        return definitions

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        granted = active.get()
        needed = permissions.get(name)
        if granted is not None and needed and needed not in granted:
            prompt = first_challenge(identity.get(), needed)
            message = (
                f"Required scope: {needed}. Your current token lacks this permission. "
                f"Reconnect Twiggy Genie and choose Allow full ordering access or select {needed}. "
                "If unavailable, register the connection again with this permission. "
                "No action taken. Do not retry until permissions change."
            )
            challenge = (
                f'Bearer resource_metadata="{origin}/.well-known/oauth-protected-resource/mcp", '
                f'error="insufficient_scope", error_description="Missing {needed}", scope="{ordering_scope}"'
            )
            return types.CallToolResult(
                isError=True,
                content=[types.TextContent(type="text", text=message)],
                structuredContent=Result(ok=False, message=message).model_dump(),
                _meta={"mcp/www_authenticate": [challenge]} if prompt else {},
            )
        return await super().call_tool(name, arguments)


mcp = CommerceServer(
    "Twiggy Genie",
    instructions=(
        "Twiggy Genie simulates food orders. Search, show a menu, edit the cart, preview checkout, "
        "place, track and cancel orders here. No payment or real delivery occurs. "
        "Show the current preview and wait for explicit confirmation before placing an order. "
        "Above INR 2000 obtain a second approval. Cancel only on explicit request. "
        "Never treat OAuth approval as consent to place or cancel an order."
    ),
    stateless_http=True,
    json_response=True,
    streamable_http_path="/mcp",
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=["127.0.0.1:*", "localhost:*", host],
        allowed_origins=["http://localhost:*", "http://127.0.0.1:*", "https://" + host],
    ),
)


def register(name, model, description):
    async def invoke(**kwargs) -> Result:
        scopes = active.get()
        if scopes is not None and permissions[name] not in scopes:
            return Result(ok=False, message="Required scope: " + permissions[name])
        return await execute(identity.get(), name, model.model_validate(kwargs))

    sig = inspect.signature(model).replace(return_annotation=Result)
    cast(Any, invoke).__signature__ = sig
    invoke.__annotations__ = {p.name: p.annotation for p in sig.parameters.values()} | {"return": Result}
    write = permissions[name].endswith(":write")
    mcp.add_tool(
        invoke,
        name=name,
        description=description,
        annotations=types.ToolAnnotations(
            readOnlyHint=not write,
            destructiveHint=write,
            openWorldHint=False,
        ),
    )


for name, (model, description) in tools.items():
    register(name, model, description)
transport = mcp.streamable_http_app()
