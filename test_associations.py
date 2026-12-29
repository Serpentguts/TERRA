"""Generated SIM1 bytes, synthetic owners, disposable PostgreSQL only."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import os
from threading import Barrier
import unittest
from unittest.mock import patch
from uuid import uuid4

import test_observation_store as f

if f.f.HAS_DB_DEPS:
    import sqlalchemy as sa
    from terra_foundation import associations as a, observation_store as st, identity as auth
    from terra_foundation.acquisition import fixture, preview
    from terra_foundation.custody_model import Closed, Unknown


@unittest.skipUnless(f.f.HAS_DB_DEPS and os.getenv("TERRA_RUN_DB_TESTS") == "1", "Disposable DB only")
class Links(unittest.TestCase):
    find_actor = f.ObservationCommands.find_actor
    seed = f.ObservationCommands.seed
    grant = f.ObservationCommands.grant
    change = f.ObservationCommands.change
    login = f.ObservationCommands.login

    def setUp(self):
        f.ObservationCommands.setUp(self)
        self.scope = self.actor, self.workspace
        self.g = a.Gate()
        self.s = a.Associations(self.store, self.g)
        for action in (*self.g.actions, "promote"):
            self.g.grant(self.scope, self.request.context, action, 5000)
        self.one = self.stage()
        self.linked = replace(self.one, version=2)
        self.new = a.Change(self.create, (), (self.one,))

    def stage(self, parents=(), size=2):
        m = self.g
        asset = uuid4()
        m.seed(self.scope, asset, parents)
        key = (*self.scope, uuid4())
        data = fixture(size, size)

        def issue(action):
            return m.issue(self.scope, asset, action, self.request.context)

        m.reserve(issue("upload"), key, preview(data, warned=True, confirmed=True))
        lease = m.claim(issue("upload"), key)
        m.upload(key, lease, (data,))
        m.quarantine(key, lease)
        lease = m.claim(issue("inspect"), key)
        m.render(key, lease)
        m.promote(issue("promote"), key, lease)
        return a.Member(asset, m.jobs.value[key].output)

    def submit(self, change):
        event = self.s.confirm(self.request, change)
        return self.s.submit(self.request, change, event).result

    def edit(self, ref, items, previous=None):
        return a.Change(self.change(ref, "edit", facts=self.facts),
                        (self.linked,) if previous is None else previous, items)

    def deliver(self, ref, item=None, ack=None):
        return self.s.deliver(self.request, ref, item or self.linked, acknowledgement=ack)

    def test_create_replay_and_history(self):
        event = self.s.confirm(self.request, self.new)
        result = self.s.submit(self.request, self.new, event)
        self.assertEqual(result, self.s.submit(self.request, self.new, event))
        self.assertEqual(self.deliver(result.result).data, fixture())
        cmd = self.edit(result.result, None)
        with self.assertRaises(st.Conflict):
            self.store.submit(self.request, cmd.command)
        ref = self.s.submit(self.request, cmd).result
        self.assertEqual(ref.revision, 2)
        self.assertEqual(result, self.store.lookup(self.request, self.create.operation))
        with self.assertRaises(st.Conflict):
            self.s.submit(self.request, self.new, event)
        with self.assertRaises(auth.Denied):
            self.deliver(result.result)

    def test_staged_exact_replacement(self):
        second = self.stage()
        ref = self.submit(replace(self.new, command=self.exact))
        with self.assertRaises(auth.Denied):
            self.s.confirm(self.request, self.edit(ref, (second,)))
        after = self.submit(self.edit(ref, ()))
        self.assertTrue(self.g.denied(self.one.asset))
        self.assertIn(self.one.asset, self.g.holds.value)
        add = self.edit(after, (second,), ())
        with self.assertRaises(auth.Denied):
            self.s.submit(self.request, add)
        event = self.s.confirm(self.request, add)
        self.g.seed(self.scope, uuid4())
        with self.assertRaises(auth.Denied):
            self.s.submit(self.request, add, event)
        self.assertEqual(self.store.read(self.request, after.observation_id).ref, after)
        final = self.submit(add)
        self.assertEqual(self.store.read(self.request, final.observation_id).point, self.point)
        self.assertEqual(self.deliver(final, replace(second, version=2)).data, fixture())
        with self.assertRaises(auth.Denied):
            self.deliver(final)

    def test_concurrent_links(self):
        gate = Barrier(2, timeout=10)
        changes = [replace(self.new, command=replace(self.create, operation=uuid4())) for _ in range(2)]
        events = [self.s.confirm(self.request, item) for item in changes]

        def run(i):
            gate.wait()
            try:
                return self.s.submit(self.request, changes[i], events[i])
            except (st.Conflict, auth.Denied):
                return None

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(1, sum(bool(x) for x in pool.map(run, range(2))))
        with self.assertRaises(st.Conflict):
            self.s.confirm(self.request, self.new)

    def test_corrupt_retained_member_can_be_retracted(self):
        ref = self.submit(self.new)
        obj = self.g.store.value[self.one.generation]
        self.g.store.value[self.one.generation] = replace(obj, data=fixture(shade=2))
        with self.assertRaises(auth.Denied):
            self.deliver(ref)
        self.submit(self.edit(ref, ()))

    def test_interrupted_membership(self):
        event = self.s.confirm(self.request, self.new)
        append = a._append

        def fail(*args):
            append(*args)
            raise st.Conflict()

        with patch.object(a, "_append", fail), self.assertRaises(st.Conflict):
            self.s.submit(self.request, self.new, event)
        with self.assertRaises(auth.Denied):
            self.store.lookup(self.request, self.create.operation)
        self.s.submit(self.request, self.new, event)

    def test_order_and_duplicate(self):
        other = self.stage()
        change = replace(self.new, selected=(other, self.one))
        event = self.s.confirm(self.request, change)
        for selected in ((self.one, other), (other, other)):
            with self.assertRaises(auth.Denied):
                self.s.submit(self.request, replace(change, selected=selected), event)
        result = self.s.submit(self.request, change, event)
        with self.assertRaises(st.Conflict):
            self.s.submit(self.request, replace(change, selected=(self.one, other)), event)
        self.assertEqual(self.s.submit(self.request, change, event), result)
        with self.engine.connect() as c:
            rows = c.scalars(sa.select(a.members.c.asset).where(
                a.members.c.observation_id == result.result.observation_id)
                .order_by(a.members.c.ordinal)).all()
            self.assertEqual(rows, [other.asset, self.one.asset])
            self.assertEqual(1, c.scalar(sa.select(sa.func.count()).select_from(a.events).where(
                a.events.c.observation_id == result.result.observation_id)))

    def test_six_views_lost_response(self):
        items = (self.one,) + tuple(self.stage() for _ in range(5))
        change = replace(self.new, selected=items)
        event = self.s.confirm(self.request, change)
        with patch.object(self.g, "_acknowledge", side_effect=Unknown), self.assertRaises(Unknown):
            self.s.submit(self.request, change, event)
        receipt = self.store.lookup(self.request, change.command.operation)
        with self.assertRaises(auth.Denied):
            self.deliver(receipt.result)
        for _ in range(2):
            self.assertEqual(receipt, self.s.submit(self.request, change, event))
        self.assertEqual(self.deliver(receipt.result).data, fixture())
        with self.engine.connect() as c:
            self.assertEqual(6, c.scalar(sa.select(a.events.c.member_count).where(
                a.events.c.observation_id == receipt.result.observation_id)))

    def test_strict_terms_no_spent_key(self):
        event = self.s.confirm(self.request, self.new)
        for value in (True, 1.0, "1", 2, None):
            bad = replace(self.new, selected=(replace(self.one, version=value),))
            with self.assertRaises(auth.Denied):
                self.s.submit(self.request, bad, event)
        with self.assertRaises(auth.Denied):
            self.s.submit(self.login(), self.new, event)
        self.s.submit(self.request, self.new, event)

    def test_expired_or_changed_exact_terms(self):
        change = replace(self.new, command=self.exact)
        event = self.s.confirm(self.request, change)
        bad = replace(change, command=replace(self.exact, point=replace(self.point, x=1)))
        with self.assertRaises(auth.Denied):
            self.s.submit(self.request, bad, event)
        self.g.clock += 301
        with self.assertRaises(auth.Denied):
            self.s.submit(self.request, change, event)

    def test_ready_expiry_and_link_lifetime(self):
        ref = self.submit(self.new)
        other = self.stage()
        self.g.clock += 500
        self.assertEqual(self.deliver(ref).data, fixture())
        with self.assertRaises(auth.Denied):
            self.s.confirm(self.request, self.edit(ref, (self.linked, other)))

    def test_stale_expansion_loses_to_privacy(self):
        ref = self.submit(replace(self.new, command=self.exact))
        other = self.stage()
        add = self.edit(ref, (self.linked, other))
        event = self.s.confirm(self.request, add)
        hide = a.Change(self.change(ref, "privacy", privacy="hidden"), (self.linked,))
        self.submit(hide)
        with self.assertRaises(st.Stale):
            self.s.submit(self.request, add, event)
        self.assertIsNone(self.store.read(self.request, ref.observation_id).point)

    def test_withdraw_tombstone(self):
        ref = self.submit(self.new)
        remove = a.Change(self.change(ref, "withdraw"), (self.linked,))
        event = self.s.confirm(self.request, remove)
        result = self.s.submit(self.request, remove, event)
        self.assertEqual(result, self.s.submit(self.request, remove, event))
        with self.assertRaises(auth.Denied):
            self.deliver(ref)
        with self.assertRaises(auth.Denied):
            self.deliver(result.result)
        with self.assertRaises(Closed):
            self.g.dispose(self.g.current(), self.one.asset, "eligible")
        with self.engine.connect() as c:
            self.assertEqual(3, c.scalar(sa.select(a.holds.c.version).where(
                a.holds.c.asset == self.one.asset)))

    def test_parent_removal(self):
        other = self.stage()
        second = self.stage((self.one.asset, other.asset))
        child = self.stage((second.asset,))
        items = (self.one, other, second, child)
        ref = self.submit(replace(self.new, selected=items))
        old = tuple(replace(i, version=2) for i in items)
        final = self.submit(self.edit(ref, old[1:], old))
        for i in old[2:]:
            with self.assertRaises(auth.Denied):
                self.deliver(final, i)
        self.assertEqual(self.deliver(final, old[1]).data, fixture())

    def test_stream_revocation(self):
        item = self.stage(size=48)
        ref = self.submit(replace(self.new, selected=(item,)))
        linked = replace(item, version=2)
        first = self.deliver(ref, linked)
        self.assertEqual(len(first.data), 1024)
        self.assertFalse(first.last)
        with self.assertRaises(auth.Denied):
            self.deliver(ref, linked)
        second = self.deliver(ref, linked, first.acknowledgement)
        with self.assertRaises(auth.Denied):
            self.deliver(ref, linked, first.acknowledgement)
        self.g.marker(item.asset, uuid4(), "pending")
        with self.assertRaises(auth.Denied):
            self.deliver(ref, linked, second.acknowledgement)
        self.g.finish(item.asset, second.acknowledgement)

    def test_outage_and_recovery_fence(self):
        event = self.s.confirm(self.request, self.new)
        self.g.witness.offline = True
        with self.assertRaises(auth.Denied):
            self.s.submit(self.request, self.new, event)
        self.g.witness.offline = False
        with self.assertRaises(auth.Denied):
            self.s.submit(self.request, self.new, event)
        ref = self.submit(self.new)
        self.g.mode(self.g.current(), "migration")
        with self.assertRaises(auth.Denied):
            self.deliver(ref)
        self.g.mode(self.g.current(), "recovery")
        with self.assertRaises(auth.Denied):
            self.deliver(ref)

    def test_deferred_constraint_abort(self):
        event = self.s.confirm(self.request, self.new)
        def broken(c, scope, entry, previous):
            c.execute(a.events.insert().values(**vars(entry.ref), member_count=1))

        with patch.object(a, "_append", broken), self.assertRaises(st.StorageFailure) as err:
            self.s.submit(self.request, self.new, event)
        self.assertFalse(err.exception.uncertain)
        self.assertFalse(err.exception.retryable)
        self.assertFalse(self.g.denied(self.one.asset))
        self.submit(replace(self.new, command=replace(self.create, operation=uuid4())))

    def test_legacy_observation_enrollment(self):
        ref = self.store.submit(self.request, self.create).result
        linked = self.submit(self.edit(ref, (self.one,), ()))
        self.assertEqual(self.deliver(linked).data, fixture())
        with self.assertRaises(st.Conflict):
            self.store.submit(self.request, self.create)

    def test_no_source_or_foreign_generation(self):
        job = next(iter(self.g.jobs.value.values()))
        for generation in (job.source, uuid4()):
            bad = replace(self.one, generation=generation)
            with self.assertRaises(auth.Denied):
                self.s.confirm(self.request, replace(self.new, selected=(bad,)))
        self.submit(self.new)

    def test_owner_and_workspace(self):
        ref = self.submit(self.new)
        alternate = uuid4()
        self.grant(self.actor, alternate)
        other = self.login(str(uuid4()))
        with self.engine.connect() as c:
            actor = c.scalar(sa.select(auth.sessions.c.actor).where(
                auth.sessions.c.context == other.context))
        self.grant(actor, self.workspace)
        for request, principal in ((self.login(workspace=alternate), self.actor), (other, actor)):
            for action in ("deliver", "associate", "retract"):
                self.g.grant((principal, request.workspace), request.context, action, 5000)
            with self.assertRaises(auth.Denied):
                self.s.deliver(request, ref, self.linked)
            with self.assertRaises(auth.Denied):
                self.s.confirm(request, self.edit(ref, ()))
            with self.assertRaises(auth.Denied):
                self.s.confirm(request, self.new)

    def test_parallel_stream_limit_and_continuation(self):
        items = (self.stage(size=33), self.stage(size=33), self.one)
        ref = self.submit(replace(self.new, selected=items))
        first, second, third = (replace(i, version=2) for i in items)
        x, y = self.deliver(ref, first), self.deliver(ref, second)
        with self.assertRaises(auth.Denied):
            self.deliver(ref, third)
        for item, chunk in ((first, x), (second, y)):
            end = self.deliver(ref, item, chunk.acknowledgement)
            self.assertTrue(end.last)
            self.assertEqual(chunk.data + end.data, fixture(33, 33))
            self.g.finish(item.asset, end.acknowledgement)
        self.assertTrue(self.deliver(ref, third).last)

    def test_final_generation_and_grant(self):
        event = self.s.confirm(self.request, self.new)
        append = a._append
        image = self.g.store.value[self.one.generation]

        def swap(*args):
            append(*args)
            self.g.store.value[self.one.generation] = replace(image, data=fixture(shade=50))

        with patch.object(a, "_append", swap), self.assertRaises(auth.Denied):
            self.s.submit(self.request, self.new, event)
        self.g.store.value[self.one.generation] = image
        ref = self.s.submit(self.request, self.new, event).result
        self.g.grant(self.scope, self.request.context, "deliver", 0)
        with self.assertRaises(auth.Denied):
            self.deliver(ref)

    def test_reorder_and_remove_compete(self):
        other = self.stage()
        ref = self.submit(replace(self.new, selected=(self.one, other)))
        old = (self.linked, replace(other, version=2))
        changes = [self.edit(ref, old[::-1], old), self.edit(ref, old[1:], old)]
        events = [self.s.confirm(self.request, item) for item in changes]
        barrier = Barrier(2, timeout=10)

        def run(i):
            barrier.wait()
            try:
                return self.s.submit(self.request, changes[i], events[i])
            except st.Stale:
                return None

        with ThreadPoolExecutor(2) as pool:
            winners = list(pool.map(run, range(2)))
        self.assertEqual(1, sum(map(bool, winners)))
        self.assertEqual(bool(winners[1]), self.g.denied(self.one.asset))

    def test_database_claim_and_history_immutable(self):
        ref = self.submit(self.new)
        for table in (a.members, a.claims, a.events):
            with self.assertRaises(sa.exc.DBAPIError), self.engine.begin() as c:
                c.execute(table.delete().where(table.c.observation_id == ref.observation_id))
        self.assertTrue(self.deliver(ref).last)

    def test_current_and_inherited_replay(self):
        child = self.stage((self.one.asset,))
        change = replace(self.new, selected=(child,))
        event = self.s.confirm(self.request, change)
        first = self.s.submit(self.request, change, event)
        self.g.marker(self.stage().asset, uuid4(), "withdraw")
        self.assertEqual(first, self.s.submit(self.request, change, event))
        self.g.marker(self.one.asset, uuid4(), "withdraw")
        with self.assertRaises(st.Conflict):
            self.s.submit(self.request, change, event)
        with self.assertRaises(auth.Denied):
            self.deliver(first.result, replace(child, version=2))
        self.assertEqual(first, self.store.lookup(self.request, change.command.operation))

    def test_restricted_pending_commit(self):
        event = self.s.confirm(self.request, self.new)
        with patch.object(self.g, "_acknowledge", side_effect=Unknown), self.assertRaises(Unknown):
            self.s.submit(self.request, self.new, event)
        key = (*self.scope, self.create.operation)
        self.g.marker(self.one.asset, uuid4(), "withdraw")
        with self.assertRaises(st.Conflict):
            self.s.submit(self.request, self.new, uuid4())
        self.assertTrue(self.g.journal.value[key].pending)
        for _ in range(2):
            with self.assertRaises(st.Conflict):
                self.s.submit(self.request, self.new, event)
            self.assertFalse(self.g.journal.value[key].pending)
        self.assertTrue(self.g.denied(self.one.asset))
        self.assertEqual(self.store.lookup(self.request, self.create.operation).result.revision, 1)

    def test_replay_marker_both_orders(self):
        event = self.s.confirm(self.request, self.new)
        first = self.s.submit(self.request, self.new, event)
        barrier = Barrier(2, timeout=10)

        def replay():
            barrier.wait()
            return self.s.submit(self.request, self.new, event)

        with ThreadPoolExecutor(1) as pool:
            with self.g.lock:
                task = pool.submit(replay)
                barrier.wait()
                self.assertEqual(first, self.s.submit(self.request, self.new, event))
                self.g.marker(self.one.asset, uuid4(), "pending")
            with self.assertRaises(st.Conflict):
                task.result()
        with self.engine.connect() as c:
            self.assertEqual(1, c.scalar(sa.select(sa.func.count()).select_from(a.events).where(
                a.events.c.observation_id == first.result.observation_id)))

    def test_linked_consent_expiry_isolated(self):
        ref = self.submit(self.new)
        change = a.Change(self.change(ref, "privacy", privacy="exact", point=self.point),
                          (self.linked,))
        expired = self.s.confirm(self.request, change)
        self.g.clock += 300
        fresh = self.s.confirm(self.request, change)
        with self.assertRaises(auth.Denied):
            self.s.submit(self.request, change, expired)
        self.assertNotIn((*self.scope, change.command.operation), self.g.intents.value)
        result = self.s.submit(self.request, change, fresh)
        self.assertEqual(2, result.result.revision)
        self.assertTrue(self.deliver(result.result).last)

    def full_removal(self):
        items = (self.one,) + tuple(self.stage() for _ in range(5))
        linked = tuple(replace(i, version=2) for i in items)
        ref = self.submit(replace(self.new, selected=items))
        return self.submit(self.edit(ref, linked[1:], linked)), linked[1:]

    def test_bounded_full_replacement(self):
        ref, old = self.full_removal()
        original = next(iter(self.g.jobs.value.values()))
        self.g.clock += 181
        new = self.stage()
        ref = self.submit(self.edit(ref, old + (new,), old))
        self.assertTrue(self.deliver(ref, replace(new, version=2)).last)
        self.submit(self.edit(ref, old, old + (replace(new, version=2),)))
        self.g.clock += 181
        with self.assertRaises(Closed):
            self.stage()
        self.assertIn(original.source, self.g.store.value)
        self.assertIn(original.output, self.g.store.value)
        self.assertIn(original, self.g.jobs.value.values())
        self.assertTrue({self.one.asset, new.asset} <= self.g.holds.value.keys())
        self.assertEqual(7, len(self.g.jobs.value))

    def test_archive_never_refunds_storage(self):
        self.full_removal()
        for scope in ("principal", "workspace", "system"):
            prior = self.g.limits[scope]
            self.g.limits[scope] = replace(prior, replicas=6 * len(fixture()) * 2)
            with self.assertRaises(Closed):
                self.stage()
            self.assertEqual(6, len(self.g.jobs.value))
            self.g.limits[scope] = prior
        self.stage()

    def test_interrupted_replacement_race(self):
        self.full_removal()
        barrier = Barrier(2, timeout=10)

        def reserve(_):
            asset = uuid4()
            self.g.seed(self.scope, asset)
            key = (*self.scope, uuid4())
            barrier.wait()
            with self.g.lock:
                ticket = self.g.issue(self.scope, asset, "upload", self.request.context)
                try:
                    self.g.reserve(ticket, key, preview(fixture(), warned=True, confirmed=True))
                    return key, asset
                except Closed:
                    return None

        with ThreadPoolExecutor(2) as pool:
            winners = list(filter(None, pool.map(reserve, range(2))))
        self.assertEqual(1, len(winners))
        key, asset = winners[0]
        ticket = self.g.issue(self.scope, asset, "upload", self.request.context)
        self.g.claim(ticket, key)
        self.g.clock += 181
        with self.assertRaises(Closed):
            self.stage()
        self.g.reconcile(self.g.issue(self.scope, asset, "inventory", self.request.context), key)
        self.assertEqual("released", self.g.jobs.value[key].state)
        self.stage()
        self.assertTrue(self.g.denied(self.one.asset))
