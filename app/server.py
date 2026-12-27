"""Create flat MCP signatures and typed REST bodies from identical models."""

import inspect
import os
from contextvars import ContextVar
from typing import Any, cast

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from .access import active, permissions
from .commerce import Result, execute, tools

identity: ContextVar[str] = ContextVar("identity")
host = os.getenv("PUBLIC_HOST", "localhost")
mcp = FastMCP(
    "Twiggy Genie",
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
    mcp.add_tool(invoke, name=name, description=description)


for name, (model, description) in tools.items():
    register(name, model, description)
transport = mcp.streamable_http_app()
