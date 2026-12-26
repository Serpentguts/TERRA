"""Internal services only. No Flask integration or concrete authentication provider.

Only a trusted composition root may supply the adapter, workspace and resource
resolver. No client chooses an action, actor, owner, credential or assignment.
All authority changes must take the principal guard before dependent rows.
"""
from dataclasses import dataclass, field
from datetime import timedelta
from enum import Enum
from hashlib import sha256
import secrets
from typing import Protocol
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert

from .schema import metadata

principals, sessions, grants, audit = (
    metadata.tables["identity_" + name] for name in ("principals", "sessions", "grants", "audit")
)
IDLE = timedelta(minutes=30)
LIFETIME = timedelta(hours=12)


class Denied(PermissionError):
    def __init__(self):
        super().__init__("Access denied")


@dataclass(frozen=True)
class Identity:
    issuer: str
    subject: str = field(repr=False)


class IdentityAdapter(Protocol):
    def authenticate(self) -> Identity:
        """Consume a validated, single-use login. Raise Denied on failure."""
        ...


@dataclass(frozen=True)
class Session:
    token: str = field(repr=False)
    csrf: str = field(repr=False)
    context: UUID
    workspace: UUID


@dataclass(frozen=True)
class Resource:
    """Trusted in-transaction projection, never deserialized from a request."""
    id: UUID
    workspace: UUID
    owner: UUID
    contributors: frozenset[UUID] = frozenset()
    assigned: UUID | None = None
    qualified: bool = False
    consented: bool = False
    independent: bool = False


class Action(Enum):
    READ_OWN = "read_own"
    EDIT_OWN = "edit_own"
    REVIEW = "review"
    ASSIGN = "assign"
    CERTIFY = "certify"


_ROLES = {Action.READ_OWN: "owner", Action.EDIT_OWN: "owner",
          Action.REVIEW: "reviewer", Action.ASSIGN: "coordinator",
          Action.CERTIFY: "certifier"}


def _allowed(actor, resource, action, roles):
    if (not isinstance(resource.owner, UUID) or not isinstance(resource.id, UUID)
            or not isinstance(action, Action) or _ROLES.get(action) not in roles):
        return False
    if action in (Action.READ_OWN, Action.EDIT_OWN):
        return actor == resource.owner
    if actor == resource.owner or actor in resource.contributors or resource.independent is not True:
        return False
    if action == Action.REVIEW and not roles.isdisjoint({"coordinator", "certifier"}):
        return False
    if action == Action.REVIEW:
        return (resource.assigned == actor and resource.qualified is True
                and resource.consented is True)
    if action in (Action.ASSIGN, Action.CERTIFY) and "reviewer" not in roles:
        # The target is the proposed reviewer. Never self-appoint or self-certify.
        return (isinstance(resource.assigned, UUID) and resource.assigned != actor
                and len(roles & {"coordinator", "certifier"}) == 1)
    return False


def _digest(value):
    if not isinstance(value, str) or not value or len(value) > 128 or not value.isascii():
        raise Denied()
    return sha256(value.encode("ascii")).digest()


def _now(conn):
    return conn.scalar(sa.select(sa.func.clock_timestamp()))


def _record(conn, actor, action, outcome):
    conn.execute(audit.insert().values(id=uuid4(), occurred=_now(conn), actor=actor,
                                       action=action, outcome=outcome))


def _guard(conn, actor, *, exclusive=False):
    row = conn.execute(sa.select(principals).where(principals.c.id == actor)
                       .with_for_update(read=not exclusive)).mappings().one_or_none()
    if not row or not row["active"]:
        raise Denied()


def _invalidate(conn, actor):
    conn.execute(sessions.update().where(sessions.c.actor == actor).values(revoked=True))


def suspend(conn, actor):
    """Trusted internal control plane. Caller owns transaction."""
    _guard(conn, actor, exclusive=True)
    conn.execute(principals.update().where(principals.c.id == actor).values(active=False))
    _invalidate(conn, actor)
    _record(conn, actor, "suspend", "revoked")


def revoke_session(conn, actor, context):
    _guard(conn, actor, exclusive=True)
    conn.execute(sessions.update().where(sessions.c.actor == actor,
                                         sessions.c.context == context).values(revoked=True))
    _record(conn, actor, "session", "revoked")


def revoke_grant(conn, actor, workspace, resource, role):
    _guard(conn, actor, exclusive=True)
    conn.execute(grants.update().where(grants.c.actor == actor, grants.c.workspace == workspace,
                                       grants.c.resource == resource, grants.c.role == role)
                 .values(revoked=True))
    _invalidate(conn, actor)
    _record(conn, actor, "grant", "revoked")


def _issue(conn, identity, workspace, previous):
    if not isinstance(identity, Identity) or not isinstance(workspace, UUID):
        raise Denied()
    for value, limit in ((identity.issuer, 256), (identity.subject, 255)):
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise Denied()
    conn.execute(insert(principals).values(id=uuid4(), issuer=identity.issuer,
                  subject=identity.subject, active=True).on_conflict_do_nothing(
                      constraint="identity_subject_key"))
    actor = conn.scalar(sa.select(principals.c.id).where(
        principals.c.issuer == identity.issuer, principals.c.subject == identity.subject))
    old = None
    if previous is not None:
        old = conn.scalar(sa.select(sessions.c.actor).where(
            sessions.c.lookup == _digest(previous.token), sessions.c.context == previous.context))
        if old is None:
            raise Denied()
    for pid in sorted({actor, old} if old else {actor}):
        _guard(conn, pid, exclusive=True)
    if old:
        changed = conn.execute(sessions.update().where(
            sessions.c.context == previous.context, sessions.c.actor == old,
            sessions.c.revoked.is_(False)).values(revoked=True))
        if not changed.rowcount:
            raise Denied()
        _record(conn, old, "rotate", "revoked")
    now = _now(conn)
    result = Session(secrets.token_urlsafe(32), secrets.token_urlsafe(32), uuid4(), workspace)
    conn.execute(sessions.insert().values(lookup=_digest(result.token), actor=actor,
                 workspace=workspace, context=result.context, csrf=_digest(result.csrf),
                 expires=now + LIFETIME, idle_until=now + IDLE, revoked=False))
    _record(conn, actor, "login", "allowed")
    return result


def login(engine, adapter: IdentityAdapter, workspace: UUID, previous: Session | None = None):
    """Never adopt a caller-selected session handle. Authenticate before taking locks."""
    try:
        identity = adapter.authenticate()
        with engine.begin() as conn:
            return _issue(conn, identity, workspace, previous)
    except Denied:
        with engine.begin() as conn:
            _record(conn, None, "login", "denied")
        raise


@dataclass(frozen=True)
class RequestContext:
    token: str = field(repr=False)
    csrf: str = field(repr=False)
    context: UUID
    workspace: UUID
    origin: str


def _authorize(conn, request, origin, action, resolve):
    if (not isinstance(request, RequestContext) or not isinstance(action, Action)
            or not isinstance(origin, str) or not origin.startswith("https://")
            or request.origin != origin):
        raise Denied()
    lookup = _digest(request.token)
    actor = conn.scalar(sa.select(sessions.c.actor).where(sessions.c.lookup == lookup))
    if actor is None:
        raise Denied()
    _guard(conn, actor)
    session = conn.execute(sa.select(sessions).where(sessions.c.lookup == lookup)
                           .with_for_update()).mappings().one_or_none()
    if (not session or session["actor"] != actor or session["revoked"]
            or session["context"] != request.context or session["workspace"] != request.workspace
            or not secrets.compare_digest(session["csrf"], _digest(request.csrf))):
        raise Denied()
    if _now(conn) >= min(session["idle_until"], session["expires"]):
        raise Denied()
    # All grant mutations must take the exclusive principal guard first.
    # Lock scoped permissions before the domain resolver takes any object lock.
    rows = conn.execute(sa.select(grants).where(grants.c.actor == actor,
        grants.c.workspace == request.workspace,
        grants.c.revoked.is_(False)).with_for_update(read=True)).mappings().all()
    checked_at = _now(conn)
    if not any(row["role"] == _ROLES[action] and row["expires"] > checked_at for row in rows):
        raise Denied()
    # Resolver locks current domain state. No external I/O or cached authority.
    resource = resolve(conn)
    if not isinstance(resource, Resource) or resource.workspace != request.workspace:
        raise Denied()
    rows = [row for row in rows if row["resource"] == resource.id]
    now = _now(conn)
    roles = {row["role"] for row in rows if now < row["expires"]}
    if (now >= min(session["idle_until"], session["expires"])
            or not _allowed(actor, resource, action, roles)):
        raise Denied()
    conn.execute(sessions.update().where(sessions.c.lookup == lookup)
                 .values(idle_until=min(now + IDLE, session["expires"])))
    return actor, resource


def execute(engine, request, *, trusted_origin, action, resolve, operation):
    """Internal transaction wrapper. Operation must use this connection, no external effects."""
    label = action.value if isinstance(action, Action) else "unknown"
    try:
        with engine.begin() as conn:
            actor, resource = _authorize(conn, request, trusted_origin, action, resolve)
            result = operation(conn, actor, resource)
            _record(conn, actor, label, "allowed")
            return result
    except Denied:
        # Roll back the protected transaction before recording a sanitized denial.
        with engine.begin() as conn:
            _record(conn, None, label, "denied")
        raise
