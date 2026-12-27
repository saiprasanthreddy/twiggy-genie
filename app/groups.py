"""Shared draft cart. Each member contributes a copy of their own validated cart."""

import hashlib
import secrets
import time
from types import SimpleNamespace
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import Field
from sqlalchemy import select

from . import facts
from .commerce import Confirm, Denied, Preview, Strict, combine, require, run, summary
from .db import engine, groups, users


class GroupAction(Strict):
    action: Literal[
        "create",
        "join",
        "view",
        "share",
        "withdraw",
        "remove",
        "revoke",
        "invite",
        "preview",
        "confirm",
        "close",
    ]
    expected_revision: int | None = Field(None, ge=0, strict=True)
    group: str = Field("", max_length=80)
    invitation: str = Field("", max_length=120)
    member: str = Field("", max_length=80)
    confirmation_id: str = Field("", max_length=100)
    confirm_high_value: bool = Field(False, strict=True)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


async def action(c, uid, a):
    now = time.time()
    op = a.action
    if op == "create":
        gid = secrets.token_hex(12)
        await c.execute(
            groups.insert().values(id=gid, owner=uid, members={uid: {}}, expires=0, revision=0)
        )
    else:
        gid = a.group
    group = (await c.execute(select(groups).where(groups.c.id == gid).with_for_update())).first()
    require(group, "Group unavailable")
    members = dict(group.members)
    host = group.owner == uid
    update = groups.update().where(groups.c.id == gid)
    if op == "join":
        require(
            group.expires > now and secrets.compare_digest(group.invite or "", digest(a.invitation)),
            "Invalid or expired invitation",
        )
        require(len(members) < 12, "Group full")
        members.setdefault(uid, {})
    require(uid in members, "Group unavailable")
    if op in ("close", "remove", "preview", "confirm", "invite", "revoke"):
        require(host, "Host only")
    if a.expected_revision is not None and op not in ("view", "join", "create"):
        require(
            a.expected_revision == group.revision,
            "The group changed. Review the latest shared cart first.",
        )
    if op == "close":
        await c.execute(groups.delete().where(groups.c.id == gid))
        return {"closed": True}
    result: dict = {"group": gid, "host": host, "revision": group.revision}
    if op in ("invite", "create", "revoke"):
        code = secrets.token_urlsafe(24) if op != "revoke" else ""
        await c.execute(
            update.values(invite=digest(code) if code else None, expires=now + 1800 if code else 0)
        )
        if code:
            result["invitation"] = code
    if op == "remove":
        target = next((k for k in members if digest(k)[:16] == a.member), None)
        require(target and target != uid, "Invalid member")
        del members[target]
    if op == "withdraw":
        members[uid] = {}
    people = {
        r.id: r
        for r in (
            await c.execute(
                select(users).where(users.c.id.in_(members)).order_by(users.c.id).with_for_update()
            )
        ).all()
    }
    leader = people[group.owner]
    if op == "share":
        require(people[uid].cart.get("lines"), "Add dishes to your personal cart first")
        members[uid] = people[uid].cart
    if op in ("join", "share", "withdraw", "remove"):
        result["revision"] = group.revision + 1
        await c.execute(update.values(members=members, revision=group.revision + 1, pending=None))
    lines: dict[str, int] = {}
    entries = []
    try:
        for key, part in members.items():
            person = people[key]
            require(
                person.profile["city"] == leader.profile["city"], "All members must use the same city"
            )
            info = await summary(c, person.profile, part)
            for k, v in part.get("lines", {}).items():
                lines[k] = lines.get(k, 0) + v
            entries.append(
                dict(
                    name=person.profile["name"],
                    member=digest(key)[:16],
                    total=info["total"],
                    mine=uid == key,
                    owner=key == leader.id,
                )
            )
        # Use all dietary restrictions, each contributor's own budget and the host's total cap.
        rules = combine(
            *[p.profile for p in people.values()], *[part.get("rules", {}) for part in members.values()]
        )
        rules["budget"] = leader.profile.get("budget")
        draft = dict(lines=lines, rules=rules)
        snapshot = await summary(c, leader.profile, draft)
    except Denied as err:
        if op not in ("view", "remove", "withdraw", "revoke", "invite"):
            raise
        return dict(
            result,
            warning=str(err),
            members=[
                dict(
                    name=p.profile["name"],
                    member=digest(p.id)[:16],
                    total=None,
                    mine=p.id == uid,
                    owner=p.id == leader.id,
                )
                for p in people.values()
            ],
        )
    result.update(members=entries, total=snapshot["total"], items=snapshot["items"], eta=snapshot["eta"])
    if op in ("preview", "confirm"):
        # Negative revisions cannot match personal previews. Bind this group to its own nonce as well.
        proxy = SimpleNamespace(
            id=leader.id, profile=leader.profile, cart=draft, revision=-(1 + group.revision)
        )
        if op == "preview":
            preview = (await run(c, proxy, Preview())).data
            await c.execute(update.values(pending=preview["confirmation_id"]))
            result["preview"] = preview
        else:
            require(group.pending and group.pending == a.confirmation_id, "Review the shared cart again")
            placed = await run(
                c,
                proxy,
                Confirm(confirmation_id=a.confirmation_id, confirm_high_value=a.confirm_high_value),
            )
            # Group checkout must not consume or replace anyone's personal cart.
            await c.execute(
                users.update()
                .where(users.c.id == leader.id)
                .values(cart=leader.cart, revision=leader.revision + 1)
            )
            await c.execute(groups.delete().where(groups.c.id == gid))
            return {"closed": True, "order_id": placed.data["order_id"]}
    return result


def install(app, authenticate):
    @app.post("/api/group")
    async def shared(a: GroupAction, uid=Depends(authenticate)):
        start = time.monotonic()
        try:
            async with engine.begin() as c:
                if engine.dialect.name == "sqlite":
                    await c.exec_driver_sql("BEGIN IMMEDIATE")
                result = await action(c, uid, a)
                require(facts.valid(result), "Shared cart verification failed")
            facts.event("group", a.action, True, (time.monotonic() - start) * 1000)
            return result
        except Denied as exc:
            facts.event("group", a.action, False, (time.monotonic() - start) * 1000)
            raise HTTPException(409, str(exc)) from None
