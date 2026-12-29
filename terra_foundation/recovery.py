"""Isolated recovery drills. All issuers are trusted, synthetic fixture capabilities."""
from copy import deepcopy
from dataclasses import dataclass, replace
from uuid import UUID, uuid4

import sqlalchemy as sa

from . import associations as a, observation_store as st
from .custody_model import Cell, Closed, Snapshot, require, valid_snapshot
from .db import require_private_logging


@dataclass(frozen=True, repr=False)
class Issuer:
    """Fixture handle, provisioned by reference. Its identifier alone gives no authority."""
    principal: UUID


@dataclass(frozen=True, repr=False)
class Attempt:
    key: tuple
    command: str
    entry: a.Entry
    original: Snapshot
    writer: UUID


@dataclass(frozen=True, repr=False)
class Admission:
    scope: tuple
    ref: st.Revision
    member: a.Member
    sender: UUID
    sequence: int
    size: int
    checkpoint: Snapshot


def _copies(jobs, objects, orphans):
    # Exact adapter image IDs distinguish replacements. No media or digest here.
    result = {}
    for key, job in jobs.items():
        for version in (job.source, job.output):
            if version in objects:
                obj = objects[version]
                require(version not in result)
                result[version] = (key, job.asset, obj.custody, obj.image)
    for version, (key, _) in orphans.items():
        obj = objects.get(version)
        require(obj and version not in result and key in jobs)
        result[version] = (key, jobs[key].asset, obj.custody, obj.image)
    require(result.keys() == objects.keys())
    return result


class RecoveryGate(a.Gate):
    """Opt-in single-process simulator. No public routes or autonomous dispatch."""
    def __init__(self, engine, roles):
        super().__init__()
        require_private_logging(engine)
        self.engine = engine
        # Provisioned by the fixture, never inferred from request parameters.
        self._roles = dict(roles)
        require(len(set(self._roles.values())) == len(self._roles))
        for (scope, role), issuer in self._roles.items():
            require(type(scope) is tuple and len(scope) == 2 and
                    all(type(x) is UUID for x in scope) and type(issuer) is Issuer
                    and type(issuer.principal) is UUID and issuer.principal != scope[0]
                    and type(role) is str and role in ("outcome", "fence", "gateway", "maintenance"))
        self.attempt_log = Cell({})
        self.outcomes = Cell({})
        self.disputes = Cell({})
        self.fences = Cell({})
        self.proofs = Cell({})
        self.decisions = Cell({})
        self.inventory = Cell({})
        self.admissions = Cell({})
        self.active = Cell({})
        self.cells += (self.attempt_log, self.outcomes, self.disputes, self.fences, self.proofs,
                       self.decisions, self.inventory, self.admissions, self.active)
        self.witness = Cell(self._heads())
        self.anchor = self.witness.head

    def _commit(self, expected, *changes, advance=None):
        updates = dict(changes)
        if self.jobs in updates or self.store in updates or self.orphans in updates:
            self.verify_inventory()
            copies = _copies(*(updates.get(c, c.value)
                               for c in (self.jobs, self.store, self.orphans)))
            changes += ((self.inventory, copies),)
        super()._commit(expected, *changes, advance=advance)

    def _inventory(self):
        try:
            super()._inventory()
            require(self.inventory.value == _copies(self.jobs.value, self.store.value,
                                                    self.orphans.value))
        except Closed:
            # Restoring an identical image can restore the same checkpoint.
            # Retire both decisions even when the cell heads never changed.
            self.approvals.clear()
            raise

    def approve_release(self, expected, role, operator):
        with self.lock:
            self.verify_inventory()
            super().approve_release(expected, role, operator)

    def verify_inventory(self):
        with self.lock:
            self.current()
            self._inventory()
            return len(self.inventory.value)

    def release(self, expected):
        with self.lock:
            self.verify_inventory()
            require(not self.active.value and not self.disputes.value)
            super().release(expected)

    def _attempt_changes(self, key, entry, snap, command):
        attempt = Attempt(key, command, entry, snap, uuid4())
        return ((self.attempt_log, {**self.attempt_log.value, uuid4(): attempt}),)

    def _acknowledge(self, key):
        # A live user retry cannot clear a contradictory maintenance record.
        for ident, attempt in self.attempt_log.value.items():
            if attempt.key == key and ident in self.outcomes.value:
                require(ident not in self.disputes.value and
                        self.outcomes.value[ident][1] == "committed")
        super()._acknowledge(key)

    def _admit_chunk(self, snap, db, identity, offset, size):
        scope, _, ref, member, *_ = identity
        ident = uuid4()
        previous = self.active.value.get(member.asset)
        last = self.admissions.value.get(previous)
        row = Admission(scope, ref, member, last.sender if last else uuid4(),
                        last.sequence + 1 if last else 1, size, snap)
        changes = [(self.primary, db), (self.admissions, {**self.admissions.value, ident: row}),
                   (self.active, {**self.active.value, member.asset: ident})]
        if previous:
            changes.append((self.decisions, {**self.decisions.value, previous: "acknowledged"}))
        self._commit(snap, *changes)

    def finish(self, stream, nonce):
        with self.lock:
            snap = self.current()
            if stream not in self.active.value:
                return super().finish(stream, nonce)
            require(snap.mode == "live" and type(nonce) is UUID and
                    self.primary.value["streams"].get(stream) == nonce)
            self._close(snap, self.active.value[stream], "acknowledged")

    def _close(self, snap, ident, status):
        asset = self.admissions.value[ident].member.asset
        active = dict(self.active.value)
        require(active.pop(asset, None) == ident)
        db = deepcopy(self.primary.value)
        require(asset in db["streams"])
        del db["streams"][asset]
        self.cursors.pop(asset, None)
        self._commit(snap, (self.primary, db), (self.active, active),
                     (self.decisions, {**self.decisions.value, ident: status}))

    def _scope(self, ident):
        require(type(ident) is UUID)
        attempt = self.attempt_log.value.get(ident)
        if attempt:
            return attempt.key[:2]
        row = self.admissions.value.get(ident)
        require(row is not None)
        return row.scope

    def _authorize(self, ident, role, issuer):
        require(type(issuer) is Issuer and self._roles.get((self._scope(ident), role)) is issuer)

    def _pending_id(self, ident):
        require(ident not in self.decisions.value and ident not in self.disputes.value)
        if ident in self.attempt_log.value:
            attempt = self.attempt_log.value[ident]
            require(self.journal.value.get(attempt.key) == attempt.entry)
        else:
            asset = self.admissions.value[ident].member.asset
            require(self.active.value.get(asset) == ident)

    def record_outcome(self, ident, issuer, result):
        """Independent test authority supplies a positive terminal fact before recovery."""
        with self.lock:
            snap = self.current()
            self._authorize(ident, "outcome", issuer)
            self._pending_id(ident)
            require(ident in self.attempt_log.value and type(result) is str
                    and result in ("committed", "aborted"))
            fact = (issuer.principal, result)
            if ident in self.outcomes.value:
                if self.outcomes.value[ident] != fact:
                    self._commit(snap, (self.disputes, {**self.disputes.value, ident: fact}))
                    raise Closed()
                return
            self._commit(snap, (self.outcomes, {**self.outcomes.value, ident: fact}))

    def attest(self, ident, issuer, status, expected):
        """Trusted fixture reports actual drain or fence, never timeout inference."""
        with self.lock:
            snap = self.current()
            require(valid_snapshot(expected) and snap == expected and snap.mode == "recovery")
            require(type(status) is str and status in ("fenced", "drained"))
            self._authorize(ident, "gateway" if status == "drained" else "fence", issuer)
            self._pending_id(ident)
            attempt = self.attempt_log.value.get(ident)
            if attempt:
                require(status == "fenced" and ident in self.outcomes.value)
            token = uuid4()
            fence = (issuer.principal, status, snap.recovery, uuid4())
            self._commit(snap, (self.fences, {**self.fences.value, ident: fence}),
                         (self.proofs, {**self.proofs.value, token: (ident, fence, snap)}))
            return token

    def _validate(self, token, ident, snap):
        require(type(token) is UUID and token in self.proofs.value)
        target, fence, before = self.proofs.value[token]
        require(target == ident and self.fences.value.get(ident) == fence)
        # Proof registration changes exactly these two heads. The newest token
        # alone can refer to their current images, including after a restart.
        require(token == next(reversed(self.proofs.value)))
        heads = tuple(now if cell in (self.proofs, self.fences) else old
                      for cell, now, old in zip(self.cells, snap.heads, before.heads))
        require(replace(before, heads=heads) == snap)
        return fence[1]

    def reconcile_effect(self, ident, issuer, token):
        with self.lock:
            snap = self.current()
            require(snap.mode == "recovery")
            self._authorize(ident, "maintenance", issuer)
            if ident in self.decisions.value:
                return self.decisions.value[ident]
            self._pending_id(ident)
            status = self._validate(token, ident, snap)
            self.verify_inventory()
            attempt = self.attempt_log.value.get(ident)
            if not attempt:
                self._close(snap, ident, status)
                return status
            outcome = self.outcomes.value[ident][1]
            try:
                with self.engine.begin() as c:
                    _compare(c, attempt, outcome)
            except sa.exc.SQLAlchemyError:
                pass
            else:
                # Recovery has fenced writers. No SQL connection during gate commit.
                journal = dict(self.journal.value)
                holds = dict(self.holds.value)
                if outcome == "committed":
                    journal[attempt.key] = replace(attempt.entry, pending=False)
                    for item in attempt.entry.removed:
                        holds.setdefault(item.asset, "held")
                else:
                    del journal[attempt.key]
                self._commit(snap, (self.journal, journal), (self.holds, holds),
                             (self.decisions, {**self.decisions.value, ident: outcome}))
                return outcome
            raise Closed()


def _compare(c, attempt, outcome):
    actor, workspace, op = attempt.key
    key = dict(actor=actor, workspace=workspace, operation=op)
    e = attempt.entry
    rev = st.revisions
    row = c.execute(sa.select(rev.c.observation_id, rev.c.revision, rev.c.action,
                              rev.c.consent_event).where(st._scope(rev, key))).one_or_none()
    reserved = c.scalar(sa.select(st.operations.c.operation).where(st._scope(st.operations, key)))
    if outcome == "aborted":
        require(row is None and reserved is None)
        return
    require(reserved == op and row == (e.ref.observation_id, e.ref.revision,
                                       attempt.command, e.event))
    where = vars(e.ref)
    require(c.scalar(sa.select(a.events.c.member_count).filter_by(**where)) == len(e.selected))
    m, cl = a.members, a.claims
    rows = c.execute(sa.select(m.c.ordinal, m.c.asset, cl.c.generation, cl.c.version)
                     .select_from(m.join(cl)).where(st._scope(m, where),
                        cl.c.actor == actor, cl.c.workspace == workspace).order_by(m.c.ordinal))
    require(list(rows) == [(i, v.asset, v.generation, v.version) for i, v in enumerate(e.selected)])
    held = c.scalars(sa.select(a.holds.c.asset).filter_by(**where))
    require(set(held) == {i.asset for i in e.removed})
