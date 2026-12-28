"""Internal services only. No Flask integration or concrete authentication provider.

Only a trusted composition root may supply the adapter, workspace and resource
resolver. No client chooses an action, actor, owner, credential or assignment.
All authority changes must take the principal guard before dependent rows.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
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
bindings = metadata.tables["identity_bindings"]
owners = metadata.tables["observation_owners"]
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
    conn.execute(sessions.update().where(sessions.c.actor == actor).values(
        revoked=True, discard_until=None))


def suspend(conn, actor):
    """Trusted internal control plane. Caller owns transaction."""
    _guard(conn, actor, exclusive=True)
    conn.execute(principals.update().where(principals.c.id == actor).values(active=False))
    _invalidate(conn, actor)
    _record(conn, actor, "suspend", "revoked")


def revoke_session(conn, actor, context):
    _guard(conn, actor, exclusive=True)
    changed = conn.execute(sessions.update().where(
        sessions.c.actor == actor, sessions.c.context == context,
        sessions.c.revoked.is_(False)).values(revoked=True)).rowcount
    _record(conn, actor, "session", "revoked" if changed else "unchanged")
    return bool(changed)


def revoke_grant(conn, actor, workspace, resource, role):
    _guard(conn, actor, exclusive=True)
    changed = conn.execute(grants.update().where(
        grants.c.actor == actor, grants.c.workspace == workspace,
        grants.c.resource == resource, grants.c.role == role,
        grants.c.revoked.is_(False)).values(revoked=True)).rowcount
    if changed:
        _invalidate(conn, actor)
    _record(conn, actor, "grant", "revoked" if changed else "unchanged")
    return bool(changed)


def _validate(identity):
    if not isinstance(identity, Identity):
        raise Denied()
    for value, limit in ((identity.issuer, 256), (identity.subject, 255)):
        if (not isinstance(value, str) or not value.strip() or len(value) > limit
                or chr(0) in value):
            raise Denied()


def _key(identity):
    return sa.and_(bindings.c.issuer == identity.issuer, bindings.c.subject == identity.subject)


def _binding(conn, identity):
    return conn.execute(sa.select(bindings).where(_key(identity))).mappings().one_or_none()


def _resolve_actor(conn, identity):
    found = _binding(conn, identity)
    if found:
        if found["revoked"]:
            raise Denied()
        return found["actor"]
    # Legacy issuer/subject are immutable enrollment history only. An
    # enrollment and its authoritative binding must win together or roll back.
    with conn.begin_nested() as enrollment:
        actor = uuid4()
        created = conn.scalar(insert(principals).values(
            id=actor, issuer=identity.issuer, subject=identity.subject, active=True
        ).on_conflict_do_nothing().returning(principals.c.id))
        if created and conn.scalar(insert(bindings).values(
            issuer=identity.issuer, subject=identity.subject, actor=actor, revoked=False
        ).on_conflict_do_nothing().returning(bindings.c.actor)):
            return actor
        enrollment.rollback()
    winner = _binding(conn, identity)
    if not winner or winner["revoked"]:
        raise Denied()
    return winner["actor"]


def _issue(conn, identity, workspace, previous):
    _validate(identity)
    if not isinstance(workspace, UUID):
        raise Denied()
    actor = _resolve_actor(conn, identity)
    old = None
    if previous is not None:
        old = conn.scalar(sa.select(sessions.c.actor).where(
            sessions.c.lookup == _digest(previous.token), sessions.c.context == previous.context))
        if old is None:
            raise Denied()
    old_active = True
    for pid in sorted({actor, old} if old else {actor}):
        active = conn.scalar(sa.select(principals.c.active).where(
            principals.c.id == pid).with_for_update())
        if pid == actor and not active:
            raise Denied()
        if pid == old:
            old_active = active
    # A replacement may have committed while this login waited on the guard.
    current = _binding(conn, identity)
    if not current or current["revoked"] or current["actor"] != actor:
        raise Denied()
    if old and old_active:
        # Only the initiating handle of a credential change can be discarded.
        # This is not authentication. The adapter and active binding above
        # independently determine the new actor. Ordinary rotations still race once.
        discarded = old == actor and conn.execute(sessions.update().where(
            sessions.c.actor == actor, sessions.c.context == previous.context,
            sessions.c.workspace == workspace, sessions.c.revoked.is_(True),
            sessions.c.discard_until > _now(conn)
        ).values(discard_until=None)).rowcount == 1
        if discarded:
            _record(conn, actor, "discard_replaced", "allowed")
        elif not revoke_session(conn, old, previous.context):
            raise Denied()
    elif old:
        # A suspended actor has no authority over a fresh independent login.
        # Never copy the old scope or reactivate the suspended session.
        _invalidate(conn, old)
        _record(conn, old, "discard_suspended", "unchanged")
    now = _now(conn)
    result = Session(secrets.token_urlsafe(32), secrets.token_urlsafe(32), uuid4(), workspace)
    conn.execute(sessions.insert().values(lookup=_digest(result.token), actor=actor,
                 workspace=workspace, context=result.context, csrf=_digest(result.csrf),
                 expires=now + LIFETIME, idle_until=now + IDLE, revoked=False))
    _record(conn, actor, "login", "allowed")
    return result


def _verify(engine, action, verify):
    """Record provider failure separately from an explicit denial, without provider data."""
    try:
        return verify()
    except Denied:
        raise
    except Exception:
        with engine.begin() as conn:
            _record(conn, None, action, "error")
        raise


def login(engine, adapter: IdentityAdapter, workspace: UUID, previous: Session | None = None):
    """Never adopt a caller-selected session handle. Authenticate before taking locks."""
    try:
        identity = _verify(engine, "login", adapter.authenticate)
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


def _authorize(conn, request, origin, action, resolve, *, renew=True):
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
    if renew:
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


@dataclass(frozen=True)
class VerifiedChange:
    """Output of a trusted, fresh dual-authentication ceremony, never request JSON."""
    current: Identity
    proposed: Identity
    context: UUID
    workspace: UUID
    replace: bool
    verified_at: datetime
    retire: bool = False


class ChangeAdapter(Protocol):
    def consume(self) -> VerifiedChange:
        """Verify both credentials and explicit intent once, bound to the current session."""
        ...


def observation_owner(conn, observation_id):
    """Missing adjudicated ownership never falls back to a browser owner_ref."""
    actor = conn.scalar(sa.select(owners.c.actor).where(
        owners.c.observation_id == observation_id))
    if actor is None:
        raise Denied()
    return actor


def _change(conn, request, origin, proof, replace, retire=False):
    if (not isinstance(proof, VerifiedChange) or type(replace) is not bool
            or type(retire) is not bool or proof.retire is not retire or (retire and replace)
            or proof.replace is not replace or not isinstance(request, RequestContext)
            or proof.context != request.context or proof.workspace != request.workspace
            or not isinstance(origin, str) or not origin.startswith("https://")
            or request.origin != origin or not isinstance(proof.verified_at, datetime)
            or proof.verified_at.tzinfo is None):
        raise Denied()
    _validate(proof.current)
    _validate(proof.proposed)
    lookup = _digest(request.token)
    actor = conn.scalar(sa.select(sessions.c.actor).where(sessions.c.lookup == lookup))
    if actor is None:
        raise Denied()
    _guard(conn, actor, exclusive=True)
    session = conn.execute(sa.select(sessions).where(sessions.c.lookup == lookup)
                           .with_for_update()).mappings().one_or_none()
    if (not session or session["actor"] != actor or session["revoked"]
            or session["workspace"] != proof.workspace or session["context"] != proof.context
            or not secrets.compare_digest(session["csrf"], _digest(request.csrf))):
        raise Denied()
    current = _binding(conn, proof.current)
    if not current or current["actor"] != actor or current["revoked"]:
        raise Denied()
    # Retired credentials are reserved permanently. Never silently transfer a binding.
    if retire:
        alternate = _binding(conn, proof.proposed)
    else:
        alternate = conn.execute(insert(bindings).values(
            actor=actor, issuer=proof.proposed.issuer, subject=proof.proposed.subject, revoked=False
        ).on_conflict_do_nothing().returning(bindings)).mappings().one_or_none()
    # The exclusive principal guard serializes changes to both methods.
    # Compare persisted primary keys, independent of adapter record types.
    if (not alternate or alternate["revoked"] or alternate["actor"] != actor
            or (alternate["issuer"], alternate["subject"]) == (current["issuer"], current["subject"])):
        raise Denied()
    now = _now(conn)
    if (now >= min(session["idle_until"], session["expires"])
            or not timedelta(0) <= now - proof.verified_at < timedelta(minutes=5)):
        raise Denied()
    if replace or retire:
        result = conn.execute(bindings.update().where(
            bindings.c.issuer == current["issuer"], bindings.c.subject == current["subject"],
            bindings.c.actor == actor,
            bindings.c.revoked.is_(False)).values(revoked=True))
        if result.rowcount != 1:
            raise Denied()
    _invalidate(conn, actor)
    if replace or retire:
        conn.execute(sessions.update().where(sessions.c.lookup == lookup).values(
            discard_until=min(session["expires"], session["idle_until"], now + timedelta(minutes=5))))
    _record(conn, actor, "retire" if retire else "replace" if replace else "link", "allowed")
    return actor


def change_binding(engine, request, *, trusted_origin, ceremony: ChangeAdapter,
                   replace: bool, retire: bool = False):
    """Trusted composition only. Successful changes require a new session."""
    try:
        proof = _verify(engine, "binding_change", ceremony.consume)
        with engine.begin() as conn:
            return _change(conn, request, trusted_origin, proof, replace, retire)
    except Denied:
        with engine.begin() as conn:
            _record(conn, None, "binding_change", "denied")
        raise
