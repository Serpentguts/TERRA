"""Internal owner-only observation commands. No Flask registration or provider.

Only a trusted composition root supplies the HTTPS origin and synthetic approval
resolver. The resolver is local, read-only and must never perform external I/O.
"""
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Protocol
from uuid import UUID, uuid4

import psycopg
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert

from . import identity as auth
from .schema import metadata, observations
from .db import require_private_logging

heads = metadata.tables["observation_heads"]
operations = metadata.tables["observation_operations"]
revisions = metadata.tables["observation_revisions"]
WINDOW = timedelta(days=90)
GROUPS = frozenset(("plant", "fungus", "animal", "insect", "bird", "microorganism", "other"))
PURPOSE = "private-observation"
DESTINATION = "terra-owner-store-v1"
_RETRYABLE_ABORTS = frozenset(("55P03", "40001", "40P01"))


class StorageFailure(Exception):
    """Safe diagnostic. Never forward driver messages, parameters or SQL."""

    def __init__(self, *, sqlstate=None, uncertain=False):
        self.sqlstate = sqlstate if sqlstate in _RETRYABLE_ABORTS else None
        self.uncertain = uncertain
        self.retryable = not uncertain and self.sqlstate is not None
        super().__init__("Reconcile operation receipt" if uncertain else "Observation storage failed")


def _confirmed_abort(state):
    # Positive PostgreSQL rejection, independent of whether retry is safe.
    # Do not treat the whole class 40 as rollback: 40003 is completion unknown.
    return (isinstance(state, str) and len(state) == 5
            and (state.startswith(("22", "23"))
                 or state in ("40000", "40001", "40002", "40P01", "55P03", "P0001")))


def _failure(error, committing):
    state = getattr(getattr(error, "orig", error), "sqlstate", None)
    return StorageFailure(sqlstate=state, uncertain=committing and not _confirmed_abort(state))


class Conflict(Exception):
    """Reconcile the original operation. Never silently generate another key."""


class Stale(Conflict):
    """Refresh the authorized owner projection before a new intent."""


@dataclass(frozen=True, repr=False)
class Point:
    """WGS84 longitude then latitude in signed hundred-thousandths of a degree."""
    x: int
    y: int

    def __post_init__(self):
        for value, limit in ((self.x, 18000000), (self.y, 9000000)):
            if type(value) is not int or abs(value) > limit:
                raise ValueError("Invalid WGS84 point")

    @classmethod
    def from_decimal(cls, longitude, latitude):
        def units(value):
            if (type(value) is not Decimal or not value.is_finite() or value.copy_abs() > 180
                    or value.as_tuple().exponent < -5):
                raise ValueError("Invalid coordinate precision")
            numerator, denominator = value.as_integer_ratio()
            return numerator * 100000 // denominator
        return cls(units(longitude), units(latitude))


@dataclass(frozen=True, repr=False)
class Facts:
    observed_on: date
    group: str
    name: str
    notes: str = ""

    def normalized(self):
        if (type(self.observed_on) is not date or self.observed_on > datetime.now(timezone.utc).date()
                or type(self.group) is not str or self.group not in GROUPS
                or type(self.name) is not str or not self.name.strip() or len(self.name) > 120
                or type(self.notes) is not str or len(self.notes) > 2000
                or "\x00" in self.name + self.notes):
            raise ValueError("Invalid observation facts")
        return replace(self, name=self.name.strip(),
                       notes=self.notes.replace("\r\n", "\n").replace("\r", "\n"))


@dataclass(frozen=True, repr=False)
class Command:
    operation: UUID  # Also the client ID for create.
    action: str
    target: UUID | None = None
    expected: int = 0
    facts: Facts | None = None
    privacy: str | None = None
    point: Point | None = None

    def normalized(self):
        create = self.action == "create"
        if (type(self.operation) is not UUID or type(self.action) is not str
                or self.action not in ("create", "edit", "privacy", "withdraw")
                or type(self.expected) is not int or not 0 <= self.expected < 2**63 - 1
                or (create and (self.target is not None or self.expected != 0))
                or (not create and (type(self.target) is not UUID or self.expected == 0))):
            raise ValueError("Invalid observation command")
        if create or self.action == "edit":
            if type(self.facts) is not Facts:
                raise ValueError("Complete facts required")
        elif self.facts is not None:
            raise ValueError("Unexpected facts")
        if create or self.action == "privacy":
            if type(self.privacy) is not str or self.privacy not in ("hidden", "approximate", "exact"):
                raise ValueError("Invalid privacy")
        elif self.privacy is not None:
            raise ValueError("Unexpected privacy")
        if self.privacy == "exact":
            if type(self.point) is not Point:
                raise ValueError("Exact point required")
        elif self.point is not None:
            raise ValueError("Unexpected location")
        return replace(self, facts=self.facts.normalized() if self.facts else None)


@dataclass(frozen=True, repr=False)
class Approval:
    """Synthetic reauthentication result. Never accept this structure from a client."""
    event: UUID
    actor: UUID
    workspace: UUID
    context: UUID
    intent: Command
    issued: datetime
    expires: datetime
    purpose: str = PURPOSE
    destination: str = DESTINATION


class SyntheticApprovals(Protocol):
    def __call__(self, event: UUID) -> Approval | None:
        """Resolve confirmed terms from trusted test memory. Event IDs are not bearer tokens."""
        ...


@dataclass(frozen=True)
class Revision:
    """Stable FK target for future versioned science inputs."""
    observation_id: UUID
    revision: int

    def __post_init__(self):
        if type(self.observation_id) is not UUID or type(self.revision) is not int or self.revision < 1:
            raise ValueError("Invalid observation reference")


@dataclass(frozen=True)
class Receipt:
    operation: UUID
    action: str
    result: Revision | None  # None means retired.


@dataclass(frozen=True, repr=False)
class Projection:
    ref: Revision
    facts: Facts
    privacy: str
    point: Point | None


def _scope(table, key):
    return sa.and_(*(table.c[k] == v for k, v in key.items()))


def _owner_row(c, actor, workspace, target):
    if type(target) is not UUID:
        raise auth.Denied()
    # Lock only the authorized head. Receipt lookup never needs private facts.
    row = c.execute(sa.select(heads.c.observation_id, heads.c.revision, heads.c.withdrawn)
                    .select_from(heads.join(auth.owners)).where(
                        heads.c.workspace == workspace, heads.c.observation_id == target,
                        auth.owners.c.actor == actor).with_for_update(of=heads)).mappings().one_or_none()
    if row is None:
        raise auth.Denied()
    return row


def _projection(c, head):
    # At READ COMMITTED always fetch facts in a fresh statement after locking
    # the head, so a concurrent privacy restriction cannot leave stale geometry.
    row = c.execute(sa.select(observations.c.observed_on, observations.c.organism_group,
                              observations.c.organism_name, observations.c.notes, observations.c.privacy,
                              sa.func.ST_X(observations.c.location).label("x"),
                              sa.func.ST_Y(observations.c.location).label("y"))
                    .where(observations.c.id == head["observation_id"])).mappings().one()
    point = None
    if row["x"] is not None:
        point = Point.from_decimal(Decimal(str(row["x"])), Decimal(str(row["y"])))
    return Projection(Revision(head["observation_id"], head["revision"]),
                      Facts(row["observed_on"], row["organism_group"],
                            row["organism_name"], row["notes"]), row["privacy"], point)


def _fields(cmd):
    if cmd.action == "withdraw":
        return dict(privacy="hidden", location=None, notes="", organism_name="withdrawn",
                    organism_group="other", observed_on=date(1970, 1, 1))
    values = {}
    if cmd.facts:
        values.update(observed_on=cmd.facts.observed_on, organism_group=cmd.facts.group,
                      organism_name=cmd.facts.name, notes=cmd.facts.notes)
    if cmd.privacy:
        point = cmd.point
        values.update(privacy=cmd.privacy, location=None if point is None else
                      sa.func.ST_SetSRID(sa.func.ST_MakePoint(point.x / 100000,
                                                             point.y / 100000), 4326))
    return values


def _receipt(c, key, *, replay=False):
    fields = [revisions.c.observation_id, revisions.c.revision, revisions.c.action, revisions.c.committed]
    if replay:
        fields.append(revisions.c.consent_event)
    row = c.execute(sa.select(*fields).where(_scope(revisions, key))).mappings().one_or_none()
    if not row:
        raise auth.Denied()
    current = _owner_row(c, key["actor"], key["workspace"], row["observation_id"])
    ref = Revision(row["observation_id"], row["revision"])
    if auth._now(c) >= row["committed"] + WINDOW:
        ref = None
    return Receipt(key["operation"], row["action"], ref), current, row.get("consent_event")


def _unmanaged(c, target):
    events = metadata.tables["association_events"]
    if c.scalar(sa.select(events.c.revision).where(events.c.observation_id == target).limit(1)):
        raise Conflict()


def _replay(c, key, cmd, event, *, managed=False):
    receipt, row, used = _receipt(c, key, replay=True)
    ref = receipt.result
    if not managed:
        _unmanaged(c, row["observation_id"])
    if (not ref or receipt.action != cmd.action or used != event
            or (cmd.target is not None and cmd.target != ref.observation_id)
            or cmd.expected + 1 != ref.revision or row["revision"] != ref.revision
            or row["withdrawn"] != (cmd.action == "withdraw")):
        raise Conflict()
    if cmd.action == "withdraw":
        return receipt
    view = _projection(c, row)
    if ((cmd.facts and cmd.facts != view.facts)
            or (cmd.privacy and (cmd.privacy, cmd.point) != (view.privacy, view.point))):
        raise Conflict()
    return receipt


def _persist(c, actor, request, cmd, key, target, consent_event):
    ref = Revision(target, cmd.expected + 1)
    values = _fields(cmd)
    if cmd.target is None:
        c.execute(observations.insert().values(
            id=target, owner_ref="account:" + str(target), client_id=str(cmd.operation), **values))
        c.execute(auth.owners.insert().values(observation_id=target, actor=actor))
        c.execute(heads.insert().values(observation_id=target, workspace=request.workspace,
                                       revision=1, withdrawn=False))
    else:
        changed = c.execute(heads.update().where(
            heads.c.observation_id == target, heads.c.revision == cmd.expected,
            heads.c.withdrawn.is_(False)).values(
                revision=ref.revision, withdrawn=cmd.action == "withdraw"))
        if changed.rowcount != 1:
            raise Stale()
        if c.execute(observations.update().where(
                observations.c.id == target).values(**values)).rowcount != 1:
            raise Conflict()
    # One unique consent event per revision. A collision aborts the whole write.
    recorded = c.scalar(insert(revisions).values(
        **key, observation_id=target, revision=ref.revision, action=cmd.action,
        committed=auth._now(c), consent_event=consent_event
    ).on_conflict_do_nothing().returning(revisions.c.operation))
    if recorded is None:
        raise Conflict()
    return ref


class Store:
    def __init__(self, engine, *, trusted_origin, synthetic_approvals: SyntheticApprovals | None = None):
        require_private_logging(engine)
        self.engine = engine.execution_options(isolation_level="READ COMMITTED")
        self.origin = trusted_origin
        self.approvals = synthetic_approvals

    def _run(self, request, action, work, *, final=None):
        # Workspace owner authority is provisioned explicitly with resource=workspace.
        # Never infer authority from a legacy owner_ref or a grant for another object.
        def resource(c):
            actor = c.scalar(sa.select(auth.sessions.c.actor).where(
                auth.sessions.c.lookup == auth._digest(request.token)))
            return auth.Resource(request.workspace, request.workspace, actor)

        committing = False
        try:
            try:
                with self.engine.begin() as c:
                    actor, _ = auth._authorize(c, request, self.origin, action, resource, renew=False)
                    conflict = None
                    try:
                        result, outcome = work(c, actor)
                    except Conflict as exc:
                        # Leave the exception handler before checking authority.
                        # Even a chained Stale exception would disclose a precondition.
                        conflict = type(exc)
                    auth._authorize(c, request, self.origin, action, resource,
                                    renew=conflict is None)
                    if conflict is not None:
                        raise conflict()
                    auth._record(c, actor, "observation_" + action.value, outcome)
                    if final is not None:
                        final(c, actor)
                    committing = action == auth.Action.EDIT_OWN
                return result
            except (auth.Denied, Conflict, ValueError) as exc:
                with self.engine.begin() as c:
                    auth._record(c, None, "observation_" + action.value,
                                 "conflict" if isinstance(exc, Conflict) else "denied")
                raise
        except (sa.exc.SQLAlchemyError, psycopg.Error) as error:
            failure = _failure(error, committing)
        # Raise outside the handler so even __context__ cannot expose driver details.
        raise failure from None

    def read(self, request, observation_id):
        def work(c, actor):
            row = _owner_row(c, actor, request.workspace, observation_id)
            if row["withdrawn"]:
                raise auth.Denied()
            return _projection(c, row), "allowed"
        return self._run(request, auth.Action.READ_OWN, work)

    def is_current(self, request, ref: Revision):
        """Owner-only snapshot check. Never a grant to read evidence or issue rewards."""
        if type(ref) is not Revision:
            raise ValueError("Expected revision reference")
        return self.read(request, ref.observation_id).ref == ref

    def lookup(self, request, operation):
        def work(c, actor):
            if type(operation) is not UUID:
                raise auth.Denied()
            key = dict(actor=actor, workspace=request.workspace, operation=operation)
            return _receipt(c, key)[0], "allowed"
        return self._run(request, auth.Action.READ_OWN, work)

    def _consent(self, c, actor, request, cmd, event):
        if cmd.point is None:
            if event is not None:
                raise auth.Denied()
            return
        approval = self.approvals(event) if self.approvals and event else None
        now = auth._now(c)
        if (type(approval) is not Approval or approval.event != event
                or approval.actor != actor or approval.workspace != request.workspace
                or approval.context != request.context or approval.intent != cmd
                or approval.purpose != PURPOSE or approval.destination != DESTINATION
                or not approval.issued <= now < approval.expires <= approval.issued + timedelta(minutes=5)):
            raise auth.Denied()

    def submit(self, request, command, *, consent_event=None):
        def work(c, actor):
            if type(command) is not Command or (consent_event is not None and type(consent_event) is not UUID):
                raise ValueError("Invalid command")
            cmd = command.normalized()
            key = dict(actor=actor, workspace=request.workspace, operation=cmd.operation)
            reserved = c.scalar(insert(operations).values(**key).on_conflict_do_nothing()
                                .returning(operations.c.operation))
            if reserved is None:
                return _replay(c, key, cmd, consent_event), "replay"
            target = cmd.target or uuid4()
            if cmd.target:
                row = _owner_row(c, actor, request.workspace, target)
                _unmanaged(c, target)
                if row["withdrawn"]:
                    raise Conflict()
                if row["revision"] != cmd.expected:
                    raise Stale()
            self._consent(c, actor, request, cmd, consent_event)
            ref = _persist(c, actor, request, cmd, key, target, consent_event)
            if consent_event is not None:
                self._consent(c, actor, request, cmd, consent_event)
            return Receipt(cmd.operation, cmd.action, ref), "allowed"
        return self._run(request, auth.Action.EDIT_OWN, work)
