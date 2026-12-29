"""Internal synthetic fixture only. One shared gate per disposable catalog."""
from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import timedelta
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert

from . import identity as auth, observation_store as st
from .acquisition import Acquisition, DERIVED
from .custody_model import Cell, Closed, Unknown, require

events, claims, members, holds, assets, generations = (
    st.metadata.tables[name] for name in (
        "association_events", "association_claims", "association_members",
        "association_holds", "custody_assets", "custody_generations"))


@dataclass(frozen=True, repr=False)
class Member:
    asset: UUID
    generation: UUID
    version: int = 1


@dataclass(frozen=True, repr=False)
class Change:
    command: st.Command
    previous: tuple
    selected: tuple | None = None


@dataclass(frozen=True, repr=False)
class Chunk:
    data: bytes
    acknowledgement: UUID
    last: bool


@dataclass(frozen=True, repr=False)
class Entry:
    ref: st.Revision
    selected: tuple
    removed: tuple
    event: UUID | None
    action: str
    pending: bool = True


def _check(items):
    require(type(items) is tuple and len(items) <= 6)
    for item in items:
        require(type(item) is Member and type(item.asset) is UUID
                and type(item.generation) is UUID and type(item.version) is int
                and item.version in (1, 2))
    require(len({i.asset for i in items}) == len({i.generation for i in items}) == len(items))


def _normalize(change):
    require(type(change) is Change and type(change.command) is st.Command)
    cmd = change.command.normalized()
    _check(change.previous)
    require(all(i.version == 2 for i in change.previous))
    if change.selected is not None:
        _check(change.selected)
    if cmd.action == "withdraw":
        require(change.selected is None)
    return replace(change, command=cmd)


class Gate(Acquisition):
    actions = Acquisition.actions + ("associate", "retract", "deliver")

    def __init__(self):
        super().__init__()
        self.journal = Cell({})
        self.cells += (self.journal,)
        self.witness = Cell(self._heads())
        self.anchor = self.witness.head
        self.prompts = {}
        self.cursors = {}

    def current(self):
        try:
            return super().current()
        except Closed:
            self.prompts.clear()
            self.cursors.clear()
            raise

    def check(self, scope, context, action):
        snap = self.current()
        grant = self.primary.value["grants"].get((scope, action))
        require(snap.mode == "live" and grant and grant[0] == context
                and self.clock < grant[2] and grant[3] == snap.recovery)
        if action != "retract":
            require(not self.denied(scope))
        return snap

    def _job_costs(self, jobs):
        # Per aggregate, one acknowledged retained pair can occupy the archive
        # lane. It still pays every byte, replica and processing charge. No
        # accumulating credits, no relief for mere holds or interrupted uploads.
        archived = {(i.asset, i.generation) for e in self.journal.value.values()
                    if not e.pending for i in e.removed}
        costs = []
        for job in jobs:
            cost = job.plan.cost
            if (job.state == "ready" and job.asset in self.holds.value
                    and (job.asset, job.output) in archived):
                cost = replace(cost, slots=0, abandoned=0)
                archived.clear()
            costs.append(cost)
        return costs

    def _check_replay(self, scope, entry):
        # Only the resulting set is live. Retracted members must remain denied.
        if entry.selected and self.denied(scope):
            raise st.Conflict()
        for member in entry.selected:
            asset = self._asset(member.asset, scope)
            if self.denied(asset) or not self._available(asset):
                raise st.Conflict()

    def _pending(self, asset):
        return super()._pending(asset) or any(
            asset in {i.asset for i in entry.selected + entry.removed}
            for entry in self.journal.value.values())

    def directly_denied(self, scope):
        with self.lock:
            if super().directly_denied(scope):
                return True
            target, _ = self._target(scope)
            return any(target == i.asset for entry in self.journal.value.values()
                       for i in entry.removed + (entry.selected if entry.pending else ()))

    def release(self, expected):
        with self.lock:
            require(not any(e.pending for e in self.journal.value.values()))
            super().release(expected)

    def cutover(self, expected):
        with self.lock:
            require(not any(e.pending for e in self.journal.value.values()))
            super().cutover(expected)

    def evidence(self, scope, member, *, verify):
        self._inventory()
        asset = self._asset(member.asset, scope)
        require(self._available(asset) and not self.denied(asset))
        found = [(k, j) for k, j in self.jobs.value.items()
                 if k[:2] == scope and j.asset == asset and j.state == "ready"]
        require(len(found) == 1)
        key, job = found[0]
        require(job.output == member.generation and job.source != job.output
                and job.lineage.derivative == job.output and job.lineage.source == job.source)
        if member.version == 1:
            snap = self.current()
            targets = self._dependencies(asset) | {scope}
            vector = frozenset(p for p in snap.policies if p[0] in targets)
            require(self.clock < job.deadline and job.epochs == (vector, snap.recovery, snap.mapping))
        if verify:
            return self._verified(key, job, "status", (job.output, DERIVED))[0]

    def _admit_chunk(self, snap, db, identity, offset, size):
        self._commit(snap, (self.primary, db))

    def _attempt_changes(self, key, entry, snap, command):
        return ()

    def _stage(self, key, entry, snap, command):
        policy = deepcopy(self.policy.value)
        for item in entry.removed:
            epochs = policy["epochs"]
            epochs[item.asset] = epochs.get(item.asset, 0) + 1
        self._commit(snap, self._reserve(key, ("association", entry.ref)),
                     (self.journal, {**self.journal.value, key: entry}), (self.policy, policy),
                     *self._attempt_changes(key, entry, snap, command))

    def _abort(self, key):
        # Only invoked for a confirmed noncommit by this still-fenced writer.
        # Never rewind epochs, unrelated restrictions or spent operation keys.
        journal = dict(self.journal.value)
        require(journal.pop(key).pending)
        self._commit(self.current(), (self.journal, journal))

    def _acknowledge(self, key):
        entry = self.journal.value[key]
        if entry.pending:
            retained = dict(self.holds.value)
            for item in entry.removed:
                retained.setdefault(item.asset, "held")
            self._commit(self.current(), (self.holds, retained),
                         (self.journal, {**self.journal.value, key: replace(entry, pending=False)}))


def _membership(c, gate, scope, ref):
    history = [e for k, e in gate.journal.value.items()
               if e.ref.observation_id == ref.observation_id and k[:2] == scope]
    latest = c.scalar(sa.select(sa.func.max(events.c.revision)).where(
        events.c.observation_id == ref.observation_id))
    if not history and latest is None:
        return ()
    require(history and latest == ref.revision and not any(e.pending for e in history))
    entry = max(history, key=lambda e: e.ref.revision)
    require(entry.ref == ref)
    rows = c.execute(sa.select(members.c.asset, claims.c.generation, claims.c.version)
                     .select_from(members.join(claims)).where(
                         members.c.observation_id == ref.observation_id,
                         members.c.revision == ref.revision).order_by(members.c.ordinal))
    result = tuple(Member(*row) for row in rows)
    require(entry.selected == result)
    return result


def _plan(c, gate, scope, change, verify):
    cmd, old, selected = change.command, change.previous, change.selected
    before = None
    if cmd.target:
        head = st._owner_row(c, *scope, cmd.target)
        if head["withdrawn"] or head["revision"] != cmd.expected:
            raise st.Stale()
        before = st._projection(c, head)
        require(old == _membership(c, gate, scope, before.ref))
    else:
        require(not old and selected)
    if selected is None:
        selected = () if cmd.action == "withdraw" else old
    removed = tuple(i for i in old if i not in selected)
    for i in selected:
        require((i in old) == (i.version == 2))
    privacy = cmd.privacy or before.privacy
    point = cmd.point if cmd.privacy else before.point
    levels = ("hidden", "approximate", "exact")
    narrowing = cmd.action == "withdraw" or (before and
                levels.index(privacy) < levels.index(before.privacy))
    if narrowing or removed:
        require(selected == tuple(i for i in old if i not in removed))
        require(narrowing or (privacy, point) == (before.privacy, before.point))
        require(not cmd.facts or cmd.facts == before.facts)
        action = "retract"
    else:
        action = "associate"
        for i in selected:
            gate.evidence(scope, i, verify=verify)
            if i.version == 1 and c.scalar(sa.select(claims.c.asset).where(claims.c.asset == i.asset)):
                raise st.Conflict()
    facts_only = cmd.action == "edit" and selected == old
    after = tuple(replace(i, version=2) for i in selected)
    return action, after, removed, None if facts_only else (
        st.PURPOSE, st.DESTINATION, action, change, privacy, point, after)


def _append(c, scope, entry, previous):
    owner = dict(actor=scope[0], workspace=scope[1])
    ref = vars(entry.ref)
    c.execute(events.insert().values(**ref, member_count=len(entry.selected)))
    for i in sorted(set(entry.selected) - set(previous), key=lambda item: item.asset):
        for table, values in (
                (assets, dict(id=i.asset)),
                (generations, dict(id=i.generation, asset=i.asset, classification="known_derivative")),
                (claims, dict(**ref, **vars(i)))):
            if not c.scalar(insert(table).values(**owner, **values).on_conflict_do_nothing()
                            .returning(table.c.actor)):
                raise st.Conflict()
    for ordinal, item in enumerate(entry.selected):
        c.execute(members.insert().values(**ref, ordinal=ordinal, asset=item.asset))
    for item in entry.removed:
        c.execute(holds.insert().values(**ref, asset=item.asset, version=3))


class Associations:
    def __init__(self, store, gate):
        self.store, self.gate = store, gate

    def _run(self, request, permission, work, final=None):
        def guarded(c, actor):
            try:
                return work(c, (actor, request.workspace))
            except Closed:
                raise auth.Denied() from None

        def boundary(c, actor):
            try:
                final(c, (actor, request.workspace))
            except Closed:
                raise auth.Denied() from None

        return self.store._run(request, permission, guarded, final=boundary if final else None)

    def confirm(self, request, change):
        """Trusted fixture simulating an explicit owner decision, never a public endpoint."""
        gate = self.gate

        def work(c, scope):
            intent = _normalize(change)
            action, _, _, terms = _plan(c, gate, scope, intent, False)
            snap = gate.check(scope, request.context, action)
            require(terms and (*scope, intent.command.operation) not in gate.intents.value)
            event = uuid4()
            gate.prompts[event] = (scope, request.context, terms, snap, gate.clock,
                                   auth._now(c))
            return event, "allowed"

        with gate.lock:
            return self._run(request, auth.Action.EDIT_OWN, work)

    def submit(self, request, change, event=None):
        gate = self.gate
        state = {}

        def work(c, scope):
            intent = _normalize(change)
            require(event is None or type(event) is UUID)
            cmd = intent.command
            key = (*scope, cmd.operation)
            sql = dict(actor=scope[0], workspace=scope[1], operation=cmd.operation)
            reserved = c.scalar(insert(st.operations).values(**sql).on_conflict_do_nothing()
                                .returning(st.operations.c.operation))
            state["key"] = key
            if reserved is None:
                entry = gate.journal.value.get(key)
                require(entry is not None)
                snap = gate.check(scope, request.context, entry.action)
                receipt = st._replay(c, sql, cmd, event, managed=True)
                if (entry.ref != receipt.result or entry.event != event
                        or gate.applied.get(key) != (intent.previous, intent.selected)):
                    raise st.Conflict()
                if not entry.pending:
                    gate._check_replay(scope, entry)
                state.update(entry=entry, snap=snap, replay=True)
                return receipt, "replay"
            require(key not in gate.intents.value)
            action, selected, removed, terms = _plan(c, gate, scope, intent, False)
            snap = gate.check(scope, request.context, action)
            if terms is None:
                require(event is None)
            else:
                prompt = gate.prompts.get(event)
                require(prompt and prompt[:4] == (scope, request.context, terms, snap))
                state["issued"] = prompt[4:]
                timely(c)
            _plan(c, gate, scope, intent, True)
            state["pinned"] = {i.generation: gate.store.value[i.generation]
                               for i in selected if action == "associate"}
            ref = st._persist(c, scope[0], request, cmd, sql, cmd.target or uuid4(), event)
            entry = Entry(ref, selected, removed, event, action)
            _append(c, scope, entry, intent.previous)
            state.update(entry=entry, snap=snap, replay=False, intent=intent)
            return st.Receipt(cmd.operation, cmd.action, ref), "allowed"

        def timely(c):
            if "issued" in state:
                tick, issued = state["issued"]
                require(tick <= gate.clock < tick + 300 and
                        issued <= auth._now(c) < issued + timedelta(minutes=5))

        def final(c, scope):
            entry = state["entry"]
            require(gate.check(scope, request.context, entry.action) == state["snap"])
            if not state["replay"]:
                timely(c)
                intent = state["intent"]
                if entry.action == "associate":
                    for item in intent.selected if intent.selected is not None else intent.previous:
                        gate.evidence(scope, item, verify=False)
                    require(all(gate.store.value.get(g) is image
                                for g, image in state["pinned"].items()))
                gate.applied[state["key"]] = (intent.previous, intent.selected)
                state["staging"] = True
                gate._stage(state["key"], entry, state["snap"], intent.command.action)

        with gate.lock:
            try:
                result = self._run(request, auth.Action.EDIT_OWN, work, final)
            except (st.StorageFailure, Unknown) as exc:
                # Unknown from stage itself precedes SQL COMMIT. An uncertain
                # database COMMIT instead leaves the marker for primary replay.
                if (state.get("staging") and state["key"] in gate.journal.value
                        and (isinstance(exc, Unknown) or not exc.uncertain)):
                    gate._abort(state["key"])
                raise
            gate._acknowledge(state["key"])
            if state["replay"] and state["entry"].pending:
                # Resolve only the matching primary commit. Its own pending
                # marker is gone now. Suppress the reply under any other fence.
                gate._check_replay(state["key"][:2], state["entry"])
            return result

    def deliver(self, request, ref, member, *, acknowledgement=None):
        gate = self.gate
        state = {}

        def work(c, scope):
            require(type(ref) is st.Revision and (acknowledgement is None
                    or type(acknowledgement) is UUID))
            _check((member,))
            head = st._owner_row(c, *scope, ref.observation_id)
            require(not head["withdrawn"] and ref.revision == head["revision"]
                    and member in _membership(c, gate, scope, ref))
            snap = gate.check(scope, request.context, "deliver")
            streams = gate.primary.value["streams"]
            # Other streams may advance cell heads. Pin the relevant authority
            # across chunks and take a fresh full checkpoint per admission.
            grant = gate.primary.value["grants"][(scope, "deliver")]
            identity = (scope, request.context, ref, member, grant, snap.recovery,
                        snap.mapping, snap.policies)
            offset = 0
            if acknowledgement is None:
                require(member.asset not in streams and len(streams) < 2)
            else:
                require(streams.get(member.asset) == acknowledgement)
                prior = gate.cursors.get(member.asset)
                require(prior and prior[:2] == (identity, acknowledgement))
                offset = prior[2]
            data = gate.evidence(scope, member, verify=True)
            require(offset < len(data))
            end = min(offset + 1024, len(data))
            state.update(identity=identity, offset=end, snap=snap,
                         image=gate.store.value[member.generation])
            return Chunk(data[offset:end], uuid4(), end == len(data)), "allowed"

        def final(c, scope):
            require(state["snap"] == gate.check(scope, request.context, "deliver"))
            require(gate.store.value.get(member.generation) is state["image"])

        with gate.lock:
            chunk = self._run(request, auth.Action.READ_OWN, work, final)
            # No database lock across egress. Each call admits exactly one chunk.
            db = deepcopy(gate.primary.value)
            db["streams"][member.asset] = chunk.acknowledgement
            gate._admit_chunk(state["snap"], db, state["identity"], state["offset"], len(chunk.data))
            gate.cursors[member.asset] = (state["identity"], chunk.acknowledgement,
                                          state["offset"])
            return chunk
