"""Closed synthetic dependency family. No acquired media or live capacity is mutated."""
from dataclasses import dataclass
from threading import RLock
from uuid import UUID, uuid4

from .custody_model import Cell, Unknown, require


@dataclass(frozen=True)
class Officer:
    principal: UUID


@dataclass(frozen=True)
class Allocation:
    generation: UUID
    replica: UUID
    version: UUID
    category: str
    size: int
    deadline: int | None
    grace: int | None


@dataclass(frozen=True)
class Decision:
    scope: tuple
    allocation: Allocation
    policy: str
    reason: str
    checkpoint: tuple
    approver: UUID


@dataclass(frozen=True)
class Claim:
    operation: UUID
    decision: Decision
    token: UUID


class Drill:
    """One immutable, fixture-provisioned dependency closure per guard.

    A surviving supervisor pins each independent cell's latest exact image.
    Lose that assumption and this simulator cannot establish a latest history.
    """
    def __init__(self, scope, allocations, officers):
        require(type(scope) is tuple and len(scope) == 2 and
                all(type(x) is UUID for x in scope))
        require(set(officers) == {"hold", "release", "approve", "execute", "inspect"})
        require(all(type(x) is Officer and type(x.principal) is UUID and
                    x.principal != scope[0] for x in officers.values()))
        require(len(set(officers.values())) == len(officers))
        self._roles = dict(officers)
        self._scope = scope
        self._manifest = tuple(allocations)
        require(self._manifest)
        for a in self._manifest:
            require(type(a) is Allocation and all(type(x) is UUID for x in
                    (a.generation, a.replica, a.version)) and type(a.size) is int and a.size > 0
                    and type(a.category) is str and a.category in ("derivative", "backup"))
        require(len({a.version for a in self._manifest}) == len(self._manifest))
        self._lock = RLock()
        self._time = 0
        self._epochs = (0, 0, 0)
        self._refs = set()
        self._sequence = 0
        self._events = ()
        self._holds = set()
        self._incidents = set()
        self._aborted = set()
        self._missing = set()
        self._repairs = {}
        self.registry = Cell({})
        self.catalog = Cell({})  # claim is itself the unique outbox row
        self.proofs = Cell({})
        self.storage = Cell({a: (uuid4(), None) for a in self._manifest})
        self.absence = Cell({})
        self.ledger = Cell({})
        self._anchors = {c: c.snapshot() for c in (
            self.registry, self.catalog, self.proofs, self.storage, self.absence, self.ledger)}

    def _check(self):
        require(not self._missing)
        for cell, image in self._anchors.items():
            require(not cell.offline and cell.snapshot() == image)

    def _write(self, cell, key, value):
        cell.value = {**cell.value, key: value}
        cell.head = uuid4()
        self._anchors[cell] = cell.snapshot()
        if cell.lose_reply:
            cell.lose_reply = False
            raise Unknown()

    def lose_copy(self, allocation):
        """Inject unexpected loss at a deterministic adapter barrier."""
        with self._lock:
            self._check()
            require(any(a is allocation for a in self._manifest))
            require(self.storage.value[allocation][1] is None)
            self._missing.add(allocation)
            self._incidents.add(allocation.version)
            self._event("loss", allocation.version)
            del self.storage.value[allocation]

    def _repairable(self, allocation):
        require(type(allocation) is Allocation and any(a is allocation for a in self._missing))
        require(not self._refs and not self.catalog.value)
        for cell, (head, image) in self._anchors.items():
            if cell is self.storage:
                image = {a: v for a, v in image.items() if a != allocation}
            require(not cell.offline and cell.head == head and cell.value == image)

    def approve_repair(self, actor, allocation):
        with self._lock:
            self._role(actor, "approve")
            self._repairable(allocation)
            key = uuid4()
            self._repairs[key] = (allocation, self._checkpoint())
            return key

    def repair(self, actor, key, image):
        with self._lock:
            self._role(actor, "execute")
            require(type(key) is UUID and key in self._repairs and type(image) is UUID)
            allocation, checkpoint = self._repairs[key]
            self._repairable(allocation)
            require(checkpoint == self._checkpoint())
            require(self._anchors[self.storage][1][allocation] == (image, None))
            self._missing.remove(allocation)
            self._event("identical-repair", allocation.version)
            self._write(self.storage, allocation, (image, None))

    def _role(self, actor, role):
        require(actor is self._roles[role])

    def _event(self, kind, value):
        self._sequence += 1
        self._events += ((kind, value),)

    def advance(self, now):
        with self._lock:
            require(type(now) is int and now >= self._time)
            self._time = now

    def fence(self, domain):
        with self._lock:
            require(domain in ("privacy", "recovery", "mapping"))
            self._epochs = tuple(v + int(k == domain) for k, v in
                                 zip(("privacy", "recovery", "mapping"), self._epochs))

    def hold(self, actor, reason):
        with self._lock:
            self._role(actor, "hold")
            require(type(reason) is str and reason in ("legal", "retract", "pending"))
            ident = uuid4()
            self._holds.add(ident)
            self._event(reason, ident)
            # Accept protection even if the catalog is offline or rolled back.
            self._incidents.update(self._anchors[self.catalog][1])
            return ident

    def release(self, actor, ident):
        with self._lock:
            self._role(actor, "release")
            self._check()
            require(type(ident) is UUID and ident in self._holds)
            self._holds.remove(ident)
            self._event("release", ident)

    def retracted(self):
        with self._lock:
            return any(k == "retract" for k, _ in self._events)

    def incidents(self):
        with self._lock:
            return frozenset(self._incidents)

    def reference(self, kind, active):
        """Fixture barrier. Each kind represents the aggregate across all descendants."""
        with self._lock:
            require(type(active) is bool and type(kind) is str and kind in (
                "link", "lease", "stream", "repair", "relocation", "intent", "recovery"))
            if active and kind in ("link", "lease", "stream"):
                self._check()
                require(not self.catalog.value and not self.retracted() and not self._refs.intersection(
                    {"intent", "recovery", "relocation", "repair"}))
            if not active:
                self._check()
                require(kind in self._refs)
            (self._refs.add if active else self._refs.remove)(kind)
            self._event(kind, active)

    def _checkpoint(self):
        return self._epochs, self._sequence

    def _eligible(self, decision):
        a = decision.allocation
        require(not self._holds and not self._refs and decision.checkpoint == self._checkpoint())
        require(all(type(x) is int and x >= 0 for x in (a.deadline, a.grace)))
        require(self._time >= a.deadline + a.grace and self.storage.value[a][1] is None)

    def reserve(self, actor, key, allocation, policy, reason):
        with self._lock:
            self._role(actor, "approve")
            self._check()
            require(type(key) is UUID and type(allocation) is Allocation and
                    any(allocation is a for a in self._manifest))
            require(type(policy) is str and policy == "fixture-expiry" and
                    type(reason) is str and reason == "expired" and key not in self._aborted)
            decision = Decision(self._scope, allocation, policy, reason,
                                self._checkpoint(), actor.principal)
            if key in self.registry.value:
                require(self.registry.value[key] == decision)
                return
            self._eligible(decision)
            require(all(c.decision.allocation != allocation for c in self.catalog.value.values()))
            self._write(self.registry, key, decision)

    def abort(self, actor, key):
        with self._lock:
            self._role(actor, "inspect")
            self._check()
            require(type(key) is UUID and key in self.registry.value and key not in self.catalog.value)
            self._aborted.add(key)

    def claim(self, key):
        with self._lock:
            self._check()
            require(type(key) is UUID and key in self.registry.value and key not in self._aborted)
            if key in self.catalog.value:
                return self.catalog.value[key].token
            decision = self.registry.value[key]
            self._eligible(decision)
            require(all(c.decision.allocation != decision.allocation for c in self.catalog.value.values()))
            claim = Claim(key, decision, uuid4())
            self._write(self.catalog, key, claim)
            return claim.token

    def witness(self, key):
        with self._lock:
            self._check()
            require(type(key) is UUID and key in self.catalog.value)
            claim = self.catalog.value[key]
            if key not in self.proofs.value:
                self._write(self.proofs, key, claim)
            require(self.proofs.value[key] == claim)
            return claim.token

    def _issued(self, key):
        self._check()
        require(type(key) is UUID and key in self.catalog.value)
        claim = self.catalog.value[key]
        require(self.proofs.value.get(key) == claim)
        return claim, claim.decision.allocation

    def dispatch(self, actor, key):
        with self._lock:
            self._role(actor, "execute")
            claim, a = self._issued(key)
            image, token = self.storage.value[a]
            if token is not None:
                require(token == claim.token)
                return
            self._eligible(claim.decision)
            # Exact version tombstone. Only a symbolic image identity survives.
            self._write(self.storage, a, (image, claim.token))

    def inspect(self, actor, key):
        with self._lock:
            self._role(actor, "inspect")
            claim, a = self._issued(key)
            require(self.storage.value[a][1] == claim.token)
            if a not in self.absence.value:
                self._write(self.absence, a, claim)

    def credit(self, key):
        with self._lock:
            claim, a = self._issued(key)
            require(self.absence.value.get(a) == claim)
            if a not in self.ledger.value:
                self._write(self.ledger, a, a.size)

    def charged(self):
        with self._lock:
            self._check()
            return sum(a.size for a in self._manifest) - sum(self.ledger.value.values())

    def effects(self):
        with self._lock:
            self._check()
            return sum(token is not None for _, token in self.storage.value.values())

    def certified(self):
        with self._lock:
            self._check()
            return not self._holds and not self._refs and self.charged() == 0
