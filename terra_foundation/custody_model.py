"""Synthetic decision model. Single-process serialization, no external I/O or durability."""
from copy import deepcopy
from dataclasses import dataclass, replace
from threading import RLock
from uuid import UUID, uuid4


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


def identifier(value):
    return type(value) in (str, int, UUID) and value != ""


def scoped(key):
    require(type(key) is tuple and len(key) == 3 and all(map(identifier, key)))
    return key


@dataclass(frozen=True)
class AssetId:
    value: object


@dataclass(frozen=True)
class GenerationId:
    value: object

    def __post_init__(self):
        require(identifier(self.value))


@dataclass(frozen=True)
class Binding:
    scope: tuple
    asset: AssetId
    generation: GenerationId


@dataclass(frozen=True)
class Attempt:
    work: Work
    binding: Binding
    checkpoint: Snapshot


@dataclass(frozen=True)
class Claim:
    binding: Binding
    replica: UUID
    recovery: int
    mapping: int
    operation: tuple
    token: UUID


class Model:
    """Trusted fixture driver. Only opaque synthetic IDs. Never a provider adapter."""
    def __init__(self):
        self.lock = RLock()
        self.clock = 0
        self.policy = Cell(dict(epochs={}, markers={}))
        self.registry = Cell({})
        self.intents = Cell({})
        self.confirmations = Cell({})
        self.claims = Cell({})
        self.holds = Cell({})
        self.disposal = Cell({})
        self.primary = Cell(dict(owners={}, bindings={}, versions={}, parents={}, lineage={},
                                 grants={}, receipts={}, used=set(), streams={}, additions={}))
        self.objects = Cell({})
        self.replica = Cell(1)
        self.control = Cell((1, "live"))
        self.cells = (self.policy, self.registry, self.holds, self.disposal,
                      self.primary, self.objects, self.replica, self.control,
                      self.intents, self.confirmations, self.claims)
        self.witness = Cell(self._heads())
        # Simulated independent non-rollback anchor outside the restartable images.
        self.anchor = self.witness.head
        self.tickets = {}
        self.consents = {}
        self.applied = {}  # Volatile synthetic comparison terms, never a durable payload.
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

    def _commit(self, expected, *changes, advance=None):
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
        if advance is not None:
            # Only this attempt's own witnessed transition may advance its checkpoint.
            key, attempt = advance
            self.attempts[key] = replace(attempt, checkpoint=self.current())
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

    def _reserve(self, key, intent):
        require(scoped(key) not in self.intents.value)
        return self.intents, {**self.intents.value, key: intent}

    def marker(self, scope, event, action):
        with self.lock:
            snap = self.current()
            policy = deepcopy(self.policy.value)
            owner = scope if type(scope) is tuple else self.primary.value["owners"].get(scope)
            if type(event) is not tuple:
                require(owner is not None)
                event = (*owner, event)
            key = scoped(event)
            require(owner is None or key[:2] == owner)
            require(action in ("pending", "withdraw"))
            intent = ("marker", scope, action)
            if key in policy["markers"]:
                require(self.intents.value[key] == intent)
                return key
            policy["markers"][key] = (scope, action)
            epochs = policy["epochs"]
            epochs[scope] = epochs.get(scope, 0) + 1
            self._commit(snap, (self.policy, policy), self._reserve(key, intent))
            return key

    def attest_abort(self, expected, event, *, writer_fenced, noncommit):
        """Trusted independent witness fixture. Caller supplies verified external facts."""
        with self.lock:
            require(expected == self.current() and expected.mode == "recovery")
            require(writer_fenced is True and noncommit is True)
            require(self.policy.value["markers"].get(scoped(event), (None, None))[1] == "pending")
            proof = (event, expected.recovery, self.policy.head, self.primary.head)
            self._commit(expected, (self.confirmations, {**self.confirmations.value, event: proof}))

    def resolve(self, event, *, proven_abort=None, expected=None):
        with self.lock:
            snap = self.current()
            policy = deepcopy(self.policy.value)
            require(scoped(event) in policy["markers"])
            scope, state = policy["markers"][event]
            require(type(proven_abort) is bool)
            result = "cancelled" if proven_abort else "withdraw"
            if state == result:
                return
            require(state == "pending")
            if proven_abort and snap.mode != "live":
                require(snap.mode == "recovery" and snap == expected)
                require(self.confirmations.value.get(event) ==
                        (event, snap.recovery, self.policy.head, self.primary.head))
            policy["markers"][event] = (scope, result)
            policy["epochs"][scope] += 1
            self.approvals.clear()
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

    def seed(self, scope, asset, parents=(), *, method=None, calibration=None, generation=None):
        with self.lock:
            snap = self.current()
            require(type(scope) is tuple and len(scope) == 2 and all(map(identifier, scope)))
            require(identifier(asset) and snap.mode == "live" and not self.denied(scope))
            require(asset not in self.primary.value["owners"])
            version = GenerationId(uuid4()) if generation is None else generation
            require(type(version) is GenerationId and version not in self.primary.value["versions"])
            db = deepcopy(self.primary.value)
            require(type(parents) is tuple and len(set(parents)) == len(parents))
            require(all(db["owners"].get(parent) == scope and self._available(parent)
                        for parent in parents))
            db["parents"][asset] = parents
            db["lineage"][asset] = Lineage(parents, method, calibration)
            binding = Binding(scope, AssetId(asset), version)
            db["bindings"][asset] = binding
            db["versions"][version] = binding
            db["owners"][asset] = scope
            self._commit(snap, (self.primary, db))
            return version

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
            changes = []
            if work.purpose == "chunk":
                # Synthetic unit chunks, two simultaneous streams globally.
                require(stream is not None and stream not in db["streams"] and len(db["streams"]) < 2)
                db["streams"][stream] = work.nonce
            if work.purpose == "add":
                require(work.nonce in self.consents)
                approved, expiry = self.consents[work.nonce]
                require(type(terms) is Addition and approved == terms and self.clock < expiry)
                key = (*work.scope, terms.operation)
                changes.append(self._reserve(key, ("add", work.asset)))
                db["additions"][key] = work.authority.policies
                self.applied[key] = terms
            db["used"].add(work.nonce)
            self._commit(work.authority, (self.primary, db), *changes)

    def addition_receipt(self, work, terms):
        """Reconcile a lost reply with a fresh ticket, never reapply an addition."""
        with self.lock:
            require(type(work) is Work and self.tickets.get(work.nonce) == work)
            require(work.authority == self.current() and work.purpose == "add")
            require(self.clock < work.expiry and type(terms) is Addition)
            key = scoped((*work.scope, terms.operation))
            require(self.intents.value.get(key) == ("add", work.asset))
            require(self.primary.value["additions"].get(key) == work.authority.policies)
            require(self.applied.get(key) == terms)
            return "committed"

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
            require(self.clock < work.expiry)
            require(type(terms) is Addition and type(terms.old) is tuple and type(terms.new) is tuple)
            require(all(map(identifier, terms.old + terms.new)))
            require(identifier(terms.observation) and identifier(terms.point_fixture))
            require(len(set(terms.old)) == len(terms.old))
            require(type(terms.revision) is int and terms.revision > 0 and terms.new.count(work.asset) == 1)
            require(scoped((*work.scope, terms.operation)) not in self.intents.value)
            require(len(set(terms.new)) == len(terms.new) and set(terms.old) < set(terms.new))
            require(set(terms.new) - set(terms.old) == {work.asset})
            require(all(self.primary.value["owners"].get(a) == work.scope
                        and self._available(a) for a in terms.new))
            self.consents[work.nonce] = (terms, self.clock + 300)

    def _attempt(self, key, snap):
        attempt = self.attempts.get(key)
        require(attempt and attempt.checkpoint == snap)
        work = attempt.work
        require(work.scope == key[:2] and work.purpose == "promote" and self.clock < work.expiry)
        require(self.primary.value["grants"].get((work.scope, work.purpose)) ==
                (work.context, work.grant, work.expiry, snap.recovery))
        require(self.primary.value["bindings"].get(work.asset) == attempt.binding)
        require(not self.denied(work.scope) and self._available(work.asset))
        return attempt

    def step(self, key, generation, target, *, abort_proven=False, work=None):
        """Trusted simulator driver. Key is (principal, workspace, operation)."""
        with self.lock:
            snap = self.current()
            require(type(generation) is GenerationId)
            binding = self.primary.value["versions"].get(generation)
            require(binding and binding.scope == scoped(key)[:2])
            changes, advance = [], None
            registry = deepcopy(self.registry.value)
            state, old = registry.get(key, (None, generation))
            require(old == generation and type(key) is tuple and len(key) == 3)
            require(target is not None)
            if state == target:
                require(state != "retired")
                if work is not None:
                    require(state == "executing" and self.attempts[key].work == work)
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
                require(self._available(binding.asset.value) and not self.denied(binding.scope))
                changes.append(self._reserve(key, ("write", binding)))
                require(not any(g == generation for _, g in registry.values()))
            if target in ("external", "committed", "reconciled"):
                require(self.objects.value.get(generation) == key)
            if target in ("committed", "reconciled"):
                require(self.primary.value["receipts"].get(key) == generation)
            if target == "rejected":
                require(abort_proven is True and key not in self.primary.value["receipts"])
            if target == "external":
                advance = (key, self._attempt(key, snap))
            if target == "executing":
                require(type(work) is Work and self.tickets.get(work.nonce) == work)
                require(work.authority == snap and work.asset == binding.asset.value)
                require(work.scope == binding.scope and work.purpose == "promote")
                require(self.clock < work.expiry)
                advance = (key, Attempt(work, binding, snap))
            registry[key] = (target, generation)
            self._commit(snap, (self.registry, registry), *changes, advance=advance)

    def simulate_write(self, expected, key, *, database=False):
        """Create a symbolic version or database witness at separate crash barriers."""
        with self.lock:
            require(expected == self.current() and expected.mode == "live")
            require(key in self.registry.value)
            attempt = self._attempt(key, expected)
            state, generation = self.registry.value[key]
            require(attempt.binding.generation == generation)
            if database:
                require(state == "external" and self.objects.value.get(generation) == key)
                db = deepcopy(self.primary.value)
                require(key not in db["receipts"])
                db["receipts"][key] = generation
                self._commit(expected, (self.primary, db))
            else:
                require(state == "executing" and generation not in self.objects.value)
                self._commit(expected, (self.objects, {**self.objects.value, generation: key}),
                             advance=(key, attempt))

    def hold(self, asset):
        with self.lock:
            snap = self.current()
            require(asset in self.primary.value["owners"])
            if asset in self.holds.value:
                return
            late = self.disposal.value.get(asset) in ("deleting", "absent", "verified")
            self._commit(snap, (self.holds, {**self.holds.value, asset: "late" if late else "held"}))

    def reconcile_absence(self, expected, claim, *, confirmed_absent):
        """Maintenance-only evidence about the old replica. Cannot issue a delete."""
        with self.lock:
            require(expected == self.current() and confirmed_absent is True)
            require(type(claim) is Claim)
            asset = claim.binding.asset.value
            require(self.claims.value.get(asset) == claim and asset not in self.holds.value)
            require(self.disposal.value.get(asset) == "deleting")
            require(self.intents.value.get(claim.operation) == ("delete", claim))
            if self.confirmations.value.get(claim.token) == claim:
                return
            # Never transfer an old absence to the new replica.
            self._commit(expected, (self.confirmations,
                         {**self.confirmations.value, claim.token: claim}))

    def dispose(self, expected, asset, target, *, claim=None, operation=None):
        """Fixture state only. No physical delete. Only unlinked placeholders exist."""
        with self.lock:
            require(expected == self.current() and expected.mode == "live")
            require(asset in self.primary.value["owners"] and asset not in self.holds.value)
            require(not self.primary.value["streams"])
            require(not any(asset in parents for parents in self.primary.value["parents"].values()))
            require(all(state in ("reconciled", "rejected", "retired")
                        for state, _ in self.registry.value.values()))
            prior = self.disposal.value.get(asset, "protected")
            changes = []
            binding = self.primary.value["bindings"][asset]
            if target == "deleting" and prior == "deleting":
                existing = self.claims.value[asset]
                require(operation is not None and existing.operation == scoped((*binding.scope, operation)))
                require(existing.recovery == expected.recovery and existing.replica == self.replica.head)
                return existing
            require({"protected": "eligible", "eligible": "authorized", "authorized": "deleting",
                     "deleting": "absent", "absent": "verified"}.get(prior) == target
                    and target is not None)
            if target == "deleting":
                key = scoped((*binding.scope, uuid4() if operation is None else operation))
                claim = Claim(binding, self.replica.head, expected.recovery,
                              expected.mapping, key, uuid4())
                changes = [(self.claims, {**self.claims.value, asset: claim}),
                           self._reserve(key, ("delete", claim))]
            if target in ("absent", "verified"):
                require(type(claim) is Claim and self.claims.value.get(asset) == claim)
                require(claim.binding == binding and claim.replica == self.replica.head)
                require(claim.mapping == expected.mapping and claim.recovery == expected.recovery)
                require(self.confirmations.value.get(claim.token) == claim)
            self._commit(expected, (self.disposal, {**self.disposal.value, asset: target}), *changes)
            return claim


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
