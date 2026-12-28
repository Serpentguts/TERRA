"""Synthetic decision model. Single-process serialization, no external I/O or durability."""
from copy import deepcopy
from dataclasses import dataclass
from threading import RLock
from uuid import uuid4


class Closed(Exception):
    """Model cannot prove that an effect is authorized."""


class Unknown(Exception):
    """Committed model transition with simulated lost response."""


def require(ok):
    if not ok:
        raise Closed()


class Cell:
    """Independent failure domain. Restart only at test barriers."""
    def __init__(self, value):
        self.value = value
        self.head = uuid4()
        self.offline = self.lose_reply = False

    def snapshot(self):
        return self.head, deepcopy(self.value)

    def restart(self, image):
        self.head, self.value = deepcopy(image)
        self.offline = self.lose_reply = False


@dataclass(frozen=True)
class Snapshot:
    recovery: int
    mapping: int
    policies: frozenset
    mode: str
    heads: tuple


@dataclass(frozen=True)
class Work:
    scope: tuple
    asset: object
    purpose: str
    context: object
    grant: int
    expiry: int
    authority: Snapshot
    nonce: object


class Model:
    """Trusted fixture driver. Only opaque synthetic IDs. Never a provider adapter."""
    def __init__(self):
        self.lock = RLock()
        self.clock = 0
        self.policy = Cell(dict(epochs={}, markers={}))
        self.registry = Cell({})
        self.holds = Cell({})
        self.disposal = Cell({})
        self.primary = Cell(dict(owners={}, parents={}, lineage={}, grants={}, receipts={}, used=set(), streams={}, additions=set()))
        self.objects = Cell({})
        self.replica = Cell(1)
        self.control = Cell((1, "live"))
        self.cells = (self.policy, self.registry, self.holds, self.disposal,
                      self.primary, self.objects, self.replica, self.control)
        self.witness = Cell(self._heads())
        # Simulated independent non-rollback anchor outside the restartable images.
        self.anchor = self.witness.head
        self.tickets = {}
        self.consents = {}
        self.approvals = {}
        self.attempts = {}

    def _heads(self):
        return tuple(c.head for c in self.cells)

    def current(self):
        with self.lock:
            if (self.witness.offline or any(c.offline for c in self.cells)
                    or self.anchor != self.witness.head or self.witness.value != self._heads()):
                self.approvals.clear()
                raise Closed()
            r, mode = self.control.value
            return Snapshot(r, self.replica.value,
                            frozenset(self.policy.value["epochs"].items()), mode, self._heads())

    def _commit(self, expected, *changes):
        # Caller holds lock. Fault before commit leaves all participants unchanged.
        require(self.current() == expected)
        lost = False
        for cell, value in changes:
            cell.value, cell.head = deepcopy(value), uuid4()
            lost |= cell.lose_reply
            cell.lose_reply = False
        self.witness.value = self._heads()
        self.witness.head = uuid4()
        self.anchor = self.witness.head
        if lost or self.witness.lose_reply:
            self.witness.lose_reply = False
            raise Unknown()

    def mode(self, expected, target):
        with self.lock:
            require(expected == self.current())
            r = expected.recovery
            if target == "recovery":
                r += 1
            elif target == "migration":
                require(expected.mode == "live")
            else:
                raise Closed()
            self._commit(expected, (self.control, (r, target)))

    def cutover(self, expected):
        with self.lock:
            require(expected.mode == "migration" and not self.primary.value["streams"])
            require(all(v[0] in ("reconciled", "rejected", "retired")
                        for v in self.registry.value.values()))
            self._commit(expected, (self.replica, expected.mapping + 1),
                         (self.control, (expected.recovery, "live")))

    def approve_release(self, expected, role, operator):
        with self.lock:
            require(self.current() == expected and expected.mode == "recovery")
            require(role in ("privacy", "operations"))
            self.approvals[expected, role] = operator

    def release(self, expected):
        with self.lock:
            require(expected.mode == "recovery" and expected == self.current())
            people = {self.approvals.get((expected, k)) for k in ("privacy", "operations")}
            require(None not in people and len(people) == 2 and not self.primary.value["streams"])
            require(all(v[0] in ("reconciled", "rejected", "retired")
                        for v in self.registry.value.values()))
            require(not any(v[1] == "pending" for v in self.policy.value["markers"].values()))
            self._commit(expected, (self.control, (expected.recovery, "live")))

    def marker(self, scope, event, action):
        with self.lock:
            snap = self.current()
            policy = deepcopy(self.policy.value)
            marks = policy["markers"]
            require(event not in self.registry.value)
            if event in marks:
                require(marks[event] == (scope, action))
                return
            require(action in ("pending", "withdraw"))
            marks[event] = (scope, action)
            epochs = policy["epochs"]
            epochs[scope] = epochs.get(scope, 0) + 1
            self._commit(snap, (self.policy, policy))

    def resolve(self, event, *, proven_abort=None):
        with self.lock:
            snap = self.current()
            policy = deepcopy(self.policy.value)
            scope, state = policy["markers"][event]
            if state == "cancelled" and proven_abort is True:
                return
            require(state == "pending" and type(proven_abort) is bool)
            require(not proven_abort or snap.mode == "live")
            policy["markers"][event] = (scope, "cancelled" if proven_abort is True else "withdraw")
            policy["epochs"][scope] += 1
            self._commit(snap, (self.policy, policy))

    def denied(self, scope):
        with self.lock:
            self.current()
            return any(s == scope and status != "cancelled"
                       for s, status in self.policy.value["markers"].values())

    def grant(self, scope, context, action, until):
        """Fixture-only grant rotation. Zero expiry revokes."""
        with self.lock:
            snap = self.current()
            require(snap.mode == "live" and action in ("promote", "chunk", "add"))
            db = deepcopy(self.primary.value)
            grants = db["grants"]
            key = (scope, action)
            generation = grants.get(key, (None, 0, 0, 0))[1] + 1
            grants[key] = (context, generation, until, snap.recovery)
            self._commit(snap, (self.primary, db))

    def seed(self, scope, asset, parents=(), *, method=None, calibration=None):
        with self.lock:
            snap = self.current()
            require(snap.mode == "live" and asset not in self.primary.value["owners"] and not self.denied(scope))
            db = deepcopy(self.primary.value)
            require(type(parents) is tuple and len(set(parents)) == len(parents))
            require(all(db["owners"].get(parent) == scope and self._available(parent)
                        for parent in parents))
            db["parents"][asset] = parents
            db["lineage"][asset] = Lineage(parents, method, calibration)
            db["owners"][asset] = scope
            self._commit(snap, (self.primary, db))

    def erase_calibration(self, asset):
        """Steward fixture. Keep opaque transformation identity and deny stale restores."""
        with self.lock:
            snap = self.current()
            require(asset in self.primary.value["lineage"])
            db = deepcopy(self.primary.value)
            prior = db["lineage"][asset]
            db["lineage"][asset] = Lineage(prior.parents, prior.method, None, True)
            self._commit(snap, (self.primary, db))

    def _available(self, asset):
        todo, seen = [asset], set()
        while todo:
            item = todo.pop()
            if item in seen:
                continue
            if self.denied(item) or item in self.disposal.value:
                return False
            seen.add(item)
            todo.extend(self.primary.value["parents"][item])
        return True

    def issue(self, scope, asset, action, context):
        with self.lock:
            snap = self.current()
            db = self.primary.value
            require(snap.mode == "live" and db["owners"].get(asset) == scope)
            require(not self.denied(scope) and self._available(asset))
            require(asset not in self.disposal.value)
            grant = db["grants"].get((scope, action))
            require(grant and grant[0] == context and grant[2] > self.clock
                    and grant[3] == snap.recovery)
            work = Work(scope, asset, action, context, grant[1], grant[2], snap, uuid4())
            self.tickets[work.nonce] = work
            return work

    def admit(self, work, stream=None, *, terms=None):
        with self.lock:
            require(self.tickets.get(work.nonce) == work and work.authority == self.current())
            require(self.clock < work.expiry)
            db = deepcopy(self.primary.value)
            require(work.nonce not in db["used"])
            if work.purpose == "chunk":
                # Synthetic unit chunks, two simultaneous streams globally.
                require(stream is not None and stream not in db["streams"] and len(db["streams"]) < 2)
                db["streams"][stream] = work.nonce
            if work.purpose == "add":
                require(work.nonce in self.consents)
                approved, expiry = self.consents[work.nonce]
                require(type(terms) is Addition and approved == terms and self.clock < expiry)
                key = (work.scope, terms.operation)
                require(key not in db["additions"])
                db["additions"].add(key)
            db["used"].add(work.nonce)
            self._commit(work.authority, (self.primary, db))

    def finish(self, stream, nonce):
        with self.lock:
            snap = self.current()
            db = deepcopy(self.primary.value)
            require(db["streams"].get(stream) == nonce)
            del db["streams"][stream]
            self._commit(snap, (self.primary, db))

    def confirm_add(self, work, terms):
        """Trusted synthetic approval fixture. Immutable normalized terms, no real point."""
        with self.lock:
            require(work.purpose == "add" and self.tickets.get(work.nonce) == work)
            require(self.current() == work.authority and work.nonce not in self.consents)
            require(type(terms) is Addition and type(terms.old) is tuple and type(terms.new) is tuple)
            require(type(terms.revision) is int and terms.revision > 0 and terms.new.count(work.asset) == 1)
            require((work.scope, terms.operation) not in self.primary.value["additions"])
            require(len(set(terms.new)) == len(terms.new) and set(terms.old) < set(terms.new))
            require(set(terms.new) - set(terms.old) == {work.asset})
            require(all(self.primary.value["owners"].get(a) == work.scope
                        and self._available(a) for a in terms.new))
            self.consents[work.nonce] = (terms, self.clock + 300)

    def step(self, key, generation, target, *, abort_proven=False):
        """Trusted simulator driver. Key is (principal, workspace, operation)."""
        with self.lock:
            snap = self.current()
            registry = deepcopy(self.registry.value)
            state, old = registry.get(key, (None, generation))
            require(old == generation and type(key) is tuple and len(key) == 3)
            if state == target:
                return
            if snap.mode != "live":
                require(state is not None and target in ("unresolved", "reconciled", "rejected", "committed"))
            allowed = {
                None: ("reserved",),
                "reserved": ("executing", "unresolved", "rejected"),
                "executing": ("external", "unresolved", "rejected"),
                "external": ("committed", "unresolved", "rejected"),
                "unresolved": ("committed", "rejected"),
                "committed": ("reconciled",),
                "reconciled": ("retired",),
                "rejected": ("retired",),
            }
            require(target in allowed.get(state, ()))
            if state is None:
                require(key not in self.policy.value["markers"])
                require(not any(g == generation for _, g in registry.values()))
            if target in ("external", "committed", "reconciled"):
                require(self.objects.value.get(generation) == key)
            if target in ("committed", "reconciled"):
                require(self.primary.value["receipts"].get(key) == generation)
            if target == "rejected":
                require(abort_proven is True and key not in self.primary.value["receipts"])
            if target == "external":
                require(self.attempts.get(key) == (snap.recovery, snap.mapping, snap.policies))
            if target == "executing":
                self.attempts[key] = (snap.recovery, snap.mapping, snap.policies)
            registry[key] = (target, generation)
            self._commit(snap, (self.registry, registry))

    def simulate_write(self, expected, key, *, database=False):
        """Create a symbolic version or database witness at separate crash barriers."""
        with self.lock:
            require(expected == self.current() and expected.mode == "live")
            require(key in self.registry.value)
            require(self.attempts.get(key) == (expected.recovery, expected.mapping, expected.policies))
            state, generation = self.registry.value[key]
            require(not self.denied(key[:2]) and not self.denied(generation))
            if database:
                require(state == "external" and self.objects.value.get(generation) == key)
                db = deepcopy(self.primary.value)
                require(key not in db["receipts"])
                db["receipts"][key] = generation
                self._commit(expected, (self.primary, db))
            else:
                require(state == "executing" and generation not in self.objects.value)
                self._commit(expected, (self.objects, {**self.objects.value, generation: key}))

    def hold(self, asset):
        with self.lock:
            snap = self.current()
            require(asset in self.primary.value["owners"])
            late = self.disposal.value.get(asset) in ("deleting", "absent", "verified")
            self._commit(snap, (self.holds, {**self.holds.value, asset: "late" if late else "held"}))

    def dispose(self, expected, asset, target):
        """Fixture state only. No physical delete. Only unlinked placeholders exist."""
        with self.lock:
            require(expected == self.current() and expected.mode == "live")
            require(asset in self.primary.value["owners"] and asset not in self.holds.value)
            require(not self.primary.value["streams"])
            require(not any(asset in parents for parents in self.primary.value["parents"].values()))
            require(all(state in ("reconciled", "rejected", "retired")
                        for state, _ in self.registry.value.values()))
            prior = self.disposal.value.get(asset, "protected")
            require({"protected": "eligible", "eligible": "authorized", "authorized": "deleting",
                     "deleting": "absent", "absent": "verified"}.get(prior) == target
                    and target is not None)
            self._commit(expected, (self.disposal, {**self.disposal.value, asset: target}))


@dataclass(frozen=True)
class Addition:
    operation: object
    observation: object
    revision: int
    point_fixture: str
    old: tuple
    new: tuple


@dataclass(frozen=True)
class Lineage:
    parents: tuple
    method: object
    calibration: object
    erased: bool = False

    @property
    def uncertainty(self):
        return "unknown" if self.calibration is None else "requires assessment"
