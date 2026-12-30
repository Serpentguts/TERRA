"""Isolated SIM1 continuity lab. One supervisor, one scope, no provider or route."""
from copy import deepcopy
from dataclasses import dataclass, fields, is_dataclass, replace
from uuid import UUID, uuid4

from .acquisition import DERIVED, RAW, FILE, MemoryAdapter, Object
from .custody_model import Cell, Closed, Model, require, valid_snapshot
from .recovery import RecoveryGate, Issuer


def _same(a, b):
    """Exact authority comparison, including types in nested records."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return _same(tuple(a.items()), tuple(b.items()))
    if isinstance(a, tuple):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    if isinstance(a, (set, frozenset)):
        return len(a) == len(b) and all(any(_same(x, y) for y in b) for x in a)
    if is_dataclass(a):
        return all(_same(getattr(a, f.name), getattr(b, f.name)) for f in fields(a))
    return a == b


@dataclass(frozen=True, repr=False)
class Allocation:
    owner: tuple
    asset: UUID
    image: UUID
    custody: str
    size: int


class Sender:
    """Volatile sender incarnation. Restarts never recover send permission."""
    def __init__(self):
        self.incarnation = uuid4()
        self.cursors = {}
        self.pending = set()
        self.offline = False


class ContinuityGate(RecoveryGate):
    """Opt-in frozen cohort. Objects stay private even when copied or repaired."""
    def __init__(self, engine, scope, roles):
        names = {"maintenance", "outcome", "fence", "gateway", "copy",
                 "inspect", "privacy", "operations"}
        require(type(scope) is tuple and len(scope) == 2 and
                all(type(x) is UUID for x in scope) and set(roles) == names)
        require(all(type(v) is Issuer and type(v.principal) is UUID
                    and v.principal != scope[0] for v in roles.values()))
        require(len({v.principal for v in roles.values()}) == len(names))
        super().__init__(engine, {(scope, k): roles[k] for k in
                                 ("maintenance", "outcome", "fence", "gateway")})
        self.scope = scope
        self.staff = dict(roles)
        self.sender = Sender()
        self.cursors = self.sender.cursors
        self.channel = Cell({})  # admission -> (incarnation, terminal fact or None)
        self.pool = Cell({})  # private non-serving replica sets
        self.quarantine_id = uuid4()  # Fixed, non-portable namespace.
        self.serving = Cell(uuid4())
        self.allocations = Cell({})
        self.history = Cell(())
        self.cells += (self.channel, self.pool, self.serving, self.allocations, self.history)
        self.witness = Cell(self._heads())
        self.anchor = self.witness.head
        self._last = {}
        self._remember()
        self._permits = {}
        self._window = self._reads = 0

    def _staff(self, who, role):
        require(type(who) is Issuer and self.staff[role] is who)

    def _remember(self):
        # Independent surviving supervisor, no second copy of payload bytes.
        self._last = {c: c.snapshot() for c in self.cells if c not in (self.store, self.pool)}

    def _invalidate(self):
        self.approvals.clear()
        self._permits.clear()
        self.prompts.clear()

    def current(self):
        with self.lock:
            try:
                snap = super().current()
                require(all(c.head == head and _same(c.value, value)
                            for c, (head, value) in self._last.items()))
                return snap
            except Closed:
                self._invalidate()
                raise

    def _write(self, snap, *changes, repair=False, advance=None):
        before = self.anchor
        try:
            # A repair has already validated the entire proposed replacement.
            writer = Model._commit if repair else RecoveryGate._commit
            writer(self, snap, *changes)
        finally:
            if before != self.anchor:
                self._remember()
                self._invalidate()
                if advance is not None:
                    key, attempt = advance
                    self.attempts[key] = replace(attempt, checkpoint=self.current())

    def _commit(self, expected, *changes, advance=None):
        updates = dict(changes)
        if self.allocations.value:
            require(not {self.jobs, self.orphans, self.store}.intersection(updates))
        if self.active in updates:
            state = dict(self.channel.value)
            for ident in updates[self.active].values():
                state.setdefault(ident, (self.sender.incarnation, None))
            changes += ((self.channel, state),)
        self._write(expected, *changes, advance=advance)

    def _guard(self, work, key, action):
        job = super()._guard(work, key, action)
        require(work.scope == self.scope)
        return job

    def check(self, scope, context, action):
        require(scope == self.scope)
        snap = super().check(scope, context, action)
        if action == "deliver":
            require(not self.sender.offline and all(
                self.channel.value[i] == (self.sender.incarnation, None)
                and i in self.sender.pending for i in self.active.value.values()))
        return snap

    def _stable(self):
        require(not self.disposal.value and not self.claims.value and not self.orphans.value)
        require(not self.active.value and not self.primary.value["streams"])
        require(not self.disputes.value and not any(e.pending for e in self.journal.value.values()))
        require(all(v[0] in ("reconciled", "rejected", "retired")
                    for v in self.registry.value.values()))
        require(self.jobs.value and all(k[:2] == self.scope and j.state == "ready"
                                       and j.lease is None for k, j in self.jobs.value.items()))

    def _manifest(self, custody=DERIVED):
        result = {}
        for key, job in self.jobs.value.items():
            require(key[:2] == self.scope and job.state == "ready")
            self._asset(job.asset, self.scope)
            require(job.lineage and (job.lineage.source, job.lineage.derivative)
                    == (job.source, job.output))
            for version, kind in ((job.source, RAW), (job.output, DERIVED)):
                record = self.inventory.value.get(version)
                require(record and record[:3] == (key, job.asset, kind) and version not in result)
                result[version] = Allocation(self.scope, job.asset, record[3], kind,
                                             job.plan.cost.compressed)
        require(result.keys() == self.inventory.value.keys())
        return {v: item for v, item in result.items() if item.custody == custody}

    def _partition(self):
        # Route by immutable job binding, never by a supplied object's label.
        transient = {job.source for job in self.jobs.value.values()}
        raw, outputs = {}, {}
        for version, obj in self.store.value.items():
            (raw if version in transient else outputs)[version] = obj
        return raw, outputs

    def _sets(self):
        require(self.serving.value not in self.pool.value)
        raw, outputs = self._partition()
        return {self.quarantine_id: raw, self.serving.value: outputs, **self.pool.value}

    def _verify(self, sets, ledger):
        require(sets.keys() == ledger.keys() and 2 <= len(sets) <= 4)
        for replica, objects in sets.items():
            manifest = self._manifest(RAW if replica == self.quarantine_id else DERIVED)
            require(type(replica) is UUID and _same(ledger[replica], manifest)
                    and type(objects) is dict and objects.keys() == manifest.keys())
            adapter = MemoryAdapter()
            adapter.value = objects
            for version, item in manifest.items():
                obj = objects[version]
                require(type(obj) is Object and obj.image == item.image and
                        type(obj.data) is bytes and len(obj.data) == item.size)
                # Independent bounded maintenance allowance. Never refund work.
                window = self.clock // 180
                require(window >= self._window)
                if window > self._window:
                    self._window, self._reads = window, 0
                self._reads += 1
                require(self._reads <= 512)
                key = self.inventory.value[version][0]
                adapter.verify(version, self.jobs.value[key].plan, item.custody)

    def _inventory(self):
        try:
            super()._inventory()
            if self.allocations.value:
                self._verify(self._sets(), self.allocations.value)
        except Closed:
            self._invalidate()
            raise

    def seal(self, expected, officer):
        with self.lock:
            self._staff(officer, "copy")
            require(valid_snapshot(expected) and expected == self.current()
                    and expected.mode == "live" and not self.allocations.value)
            self._stable()
            self.verify_inventory()
            ledger = {self.serving.value: self._manifest(), self.quarantine_id: self._manifest(RAW)}
            self._verify(self._sets(), ledger)
            self._commit(expected, (self.allocations, ledger))

    def charged(self):
        with self.lock:
            self.current()
            return sum(a.size for group in self.allocations.value.values() for a in group.values())

    def mode(self, expected, target):
        with self.lock:
            if target == "migration":
                require(self.allocations.value)
                self._stable()
                self.verify_inventory()
            super().mode(expected, target)

    def stage_copy(self, expected, officer):
        with self.lock:
            self._staff(officer, "copy")
            require(valid_snapshot(expected) and expected == self.current()
                    and expected.mode == "migration")
            self._stable()
            self.verify_inventory()
            # One private staging intent per immutable migration incarnation.
            control = self.cells.index(self.control)
            for event in self.history.value:
                if event[0] == "stage" and event[2].heads[control] == self.control.head:
                    return event[1]
            require(len(self.allocations.value) < 4)
            target = uuid4()
            ledger = {**self.allocations.value, target: self._manifest()}
            require(self.charged() + sum(v.size for v in ledger[target].values())
                    <= 3 * 6 * FILE.replicas)
            pool = {**self.pool.value, target: deepcopy(self._partition()[1])}
            self._verify({**self._sets(), **pool}, ledger)
            self._commit(expected, (self.pool, pool), (self.allocations, ledger),
                         (self.history, self.history.value + (("stage", target, expected),)))
            return target

    def _permit(self, kind, terms, snap):
        token = uuid4()
        self._permits[token] = kind, terms, snap
        return token

    def approve_map(self, expected, inspector, target):
        with self.lock:
            self._staff(inspector, "inspect")
            require(valid_snapshot(expected) and expected == self.current()
                    and expected.mode == "migration" and type(target) is UUID
                    and target in self.pool.value)
            self._stable()
            self.verify_inventory()
            return self._permit("map", target, expected)

    def cutover(self, expected, officer=None, token=None):
        with self.lock:
            self._staff(officer, "copy")
            require(valid_snapshot(expected) and expected == self.current()
                    and expected.mode == "migration" and type(token) is UUID)
            kind, target, snap = self._permits.get(token, (None, None, None))
            require(kind == "map" and snap == expected)
            self._stable()
            self.verify_inventory()
            require(not any(s == "pending" for _, s in self.policy.value["markers"].values()))
            old = self.serving.value
            raw, outputs = self._partition()
            pool = {**self.pool.value, old: outputs}
            destination = {**raw, **pool.pop(target)}
            self._write(expected, (self.store, destination), (self.pool, pool),
                         (self.serving, target), (self.replica, expected.mapping + 1),
                         (self.control, (expected.recovery, "live")),
                         (self.history, self.history.value + (("publish", old, target, expected),)))

    def approve_release(self, expected, role, operator):
        require(type(role) is str and role in ("privacy", "operations"))
        self._staff(operator, role)
        super().approve_release(expected, role, operator.principal)

    def restart_sender(self):
        """Crash injection. No authority to settle the outstanding admission."""
        with self.lock:
            self.sender = Sender()
            self.cursors = self.sender.cursors

    def _admit_chunk(self, snap, db, identity, offset, size):
        require(not self.sender.offline)
        asset = identity[3].asset
        if asset in self.active.value:
            require(self.channel.value[self.active.value[asset]] ==
                    (self.sender.incarnation, None))
        previous = self.active.value.get(asset)
        super()._admit_chunk(snap, db, identity, offset, size)
        self.sender.pending.discard(previous)
        self.sender.pending.add(self.active.value[asset])

    def sender_current(self, sender, ident):
        """Check a simulated transport incarnation. Never a second admission."""
        with self.lock:
            snap = self.current()
            require(type(ident) is UUID and snap.mode == "live" and sender is self.sender
                    and not sender.offline and ident in sender.pending
                    and ident in self.active.value.values()
                    and self.channel.value[ident] == (sender.incarnation, None))
            row = self.admissions.value[ident]
            require(not self.denied(row.member.asset) and self._available(row.member.asset))
            return row.size

    def finish(self, stream, nonce):
        with self.lock:
            if stream in self.active.value:
                require(self.channel.value[self.active.value[stream]] ==
                        (self.sender.incarnation, None))
            ident = self.active.value.get(stream)
            super().finish(stream, nonce)
            self.sender.pending.discard(ident)

    def terminal(self, expected, issuer, ident, status):
        """A separate gateway or fence fixture reports an actual terminal outcome."""
        with self.lock:
            require(valid_snapshot(expected) and expected == self.current()
                    and expected.mode == "recovery" and type(ident) is UUID
                    and type(status) is str and status in ("drained", "fenced"))
            self._authorize(ident, "gateway" if status == "drained" else "fence", issuer)
            require(ident in self.active.value.values())
            incarnation, prior = self.channel.value[ident]
            outcome = (status, expected.recovery, issuer.principal)
            if prior == outcome:
                return
            require(prior is None or (prior[0] == status and prior[1] < expected.recovery))
            self.sender.pending.discard(ident)
            self._commit(expected, (self.channel, {**self.channel.value,
                                                    ident: (incarnation, outcome)}))

    def attest(self, ident, issuer, status, expected):
        with self.lock:
            require(type(ident) is UUID and valid_snapshot(expected))
            if ident in self.admissions.value:
                require(type(issuer) is Issuer and type(status) is str and
                        self.channel.value[ident][1] == (status, expected.recovery, issuer.principal))
            return super().attest(ident, issuer, status, expected)

    def restore_index(self, officer):
        """Recover only the inventory index from the surviving independent image.

        No other store is trusted on its own. Fence all old effects with a new R
        before leaving the lock, even if recovery was already in progress.
        """
        with self.lock:
            self._staff(officer, "maintenance")
            self._invalidate()
            self.processing.check(self.clock)
            head, image = self._last[self.inventory]
            require(not self.witness.offline and self.anchor == self.witness.head
                    and all(not c.offline for c in self.cells))
            require(self.witness.value == tuple(head if c is self.inventory else c.head
                                                for c in self.cells))
            require(all(_same(c.value, value) and c.head == h
                        for c, (h, value) in self._last.items() if c is not self.inventory))
            require(self.allocations.value)
            if self.inventory.head == head and _same(self.inventory.value, image):
                require(self.current().mode == "recovery")
                return
            self.inventory.restart((head, image))
            snap = self.current()
            self._commit(snap, (self.control, (snap.recovery + 1, "recovery")),
                         (self.history, self.history.value + (("restore-index", head, snap),)))

    def _proposal(self, target, source, version):
        sets = self._sets()
        require(target != source and target in sets and source in sets
                and self.quarantine_id not in (target, source))
        require(version in self.allocations.value[target] and version in sets[source])
        replacement = sets[source][version]
        require(type(replacement) is Object and type(sets[target]) is dict)
        require(sets[target].get(version) != replacement or
                getattr(sets[target].get(version), "image", None) != replacement.image)
        sets[target] = {**sets[target], version: replacement}
        try:
            self._verify(sets, self.allocations.value)
        except Closed:
            self._invalidate()
            raise
        return sets

    def approve_repair(self, expected, inspector, target, source, version):
        with self.lock:
            self._staff(inspector, "inspect")
            require(valid_snapshot(expected) and expected == self.current()
                    and expected.mode == "recovery" and all(
                        self.channel.value[i][1] and self.channel.value[i][1][1] == expected.recovery
                        for i in self.active.value.values())
                    and all(type(x) is UUID for x in (target, source, version)))
            self._invalidate()
            self._proposal(target, source, version)
            return self._permit("repair", (target, source, version), expected)

    def repair(self, expected, officer, token):
        with self.lock:
            self._staff(officer, "maintenance")
            require(valid_snapshot(expected) and expected == self.current()
                    and expected.mode == "recovery" and type(token) is UUID)
            kind, terms, snap = self._permits.get(token, (None, None, None))
            require(kind == "repair" and expected == snap)
            target, source, version = terms
            sets = self._proposal(target, source, version)
            serving = {**sets.pop(self.quarantine_id), **sets.pop(self.serving.value)}
            event = ("repair", token, target, source, version, expected)
            self._write(expected, (self.pool, sets), (self.store, serving),
                        (self.history, self.history.value + (event,)), repair=True)
