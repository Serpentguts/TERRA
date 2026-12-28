"""Synthetic catalog fixtures only. No media, commands, dispatch or HTTP."""
from uuid import uuid4

import sqlalchemy as sa

from . import identity as auth
from .db import require_private_logging
from .schema import metadata

permissions, assets, generations = (
    metadata.tables["custody_" + name] for name in ("permissions", "assets", "generations")
)


def catalog(engine, request, *, origin, inspect_id=None):
    """Seed one synthetic placeholder or inspect it. Never accept an owner or bytes."""
    require_private_logging(engine)
    action = "register" if inspect_id is None else "inspect"
    role = auth.Action.EDIT_OWN if inspect_id is None else auth.Action.READ_OWN
    try:
        with engine.begin() as c:
            def workspace(conn):
                actor = conn.scalar(sa.select(auth.sessions.c.actor).where(
                    auth.sessions.c.lookup == auth._digest(request.token)))
                return auth.Resource(request.workspace, request.workspace, actor)

            def check():
                actor, _ = auth._authorize(c, request, origin, role, workspace, renew=False)
                grant = c.execute(sa.select(permissions).where(
                    permissions.c.actor == actor, permissions.c.workspace == request.workspace,
                    permissions.c.action == action).with_for_update(read=True)).mappings().first()
                if not grant or grant.revoked or grant.expires <= auth._now(c):
                    raise auth.Denied()
                return actor

            actor = check()
            if inspect_id is None:
                asset, version = uuid4(), uuid4()
                scope = dict(actor=actor, workspace=request.workspace)
                c.execute(assets.insert().values(id=asset, **scope))
                c.execute(generations.insert().values(
                    id=version, asset=asset, classification="unknown_origin_derivative", **scope))
            else:
                asset = inspect_id
                version = c.scalar(sa.select(generations.c.id).where(
                    generations.c.asset == asset, generations.c.actor == actor,
                    generations.c.workspace == request.workspace))
                if version is None:
                    raise auth.Denied()
            check()
            auth._record(c, actor, "custody_" + action, "allowed")
            return asset, version
    except auth.Denied:
        with engine.begin() as c:
            auth._record(c, None, "custody_" + action, "denied")
        raise
    except sa.exc.SQLAlchemyError:
        pass
    raise RuntimeError("Catalog outcome unknown. Do not retry blindly.") from None
