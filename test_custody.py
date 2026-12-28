"""Synthetic barriers are explicit calls between preparation and final effect."""
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from uuid import uuid4

import test_identity as f
from terra_foundation.custody_model import Model, Closed, Unknown, Addition, GenerationId

if f.HAS_DB_DEPS:
    import sqlalchemy as sa
    from terra_foundation import identity as auth, custody_catalog as cat


@unittest.skipUnless(f.HAS_DB_DEPS and os.getenv("TERRA_RUN_DB_TESTS") == "1", "Disposable only")
class Catalog(unittest.TestCase):
    seed = f.IdentityDB.seed
    find_actor = f.IdentityDB.find_actor

    def setUp(self):
        f.IdentityDB.setUp(self)
        self.resource = auth.Resource(self.workspace, self.workspace, self.actor)
        self.seed("owner")

    def register(self, asset=None):
        return cat.catalog(self.engine, self.request, origin=f.ORIGIN, inspect_id=asset)

    def permit(self, action):
        with self.engine.begin() as c:
            auth._guard(c, self.actor, exclusive=True)
            c.execute(cat.permissions.insert().values(
                actor=self.actor, workspace=self.workspace, action=action,
                epoch=1, expires=self.session_expiry(c), revoked=False))

    def session_expiry(self, c):
        return c.scalar(sa.select(auth.sessions.c.expires).where(
            auth.sessions.c.context == self.request.context))

    def test_separate_grants_and_revocation(self):
        self.assertRaises(auth.Denied, self.register)
        self.permit("register")
        asset, gen = self.register()
        self.assertRaises(auth.Denied, self.register, asset)
        self.permit("inspect")
        self.assertEqual(self.register(asset), (asset, gen))
        with self.engine.begin() as c:
            auth._guard(c, self.actor, exclusive=True)
            c.execute(cat.permissions.update().where(cat.permissions.c.actor == self.actor)
                      .values(revoked=True, epoch=2))
        self.assertRaises(auth.Denied, self.register, asset)

    def test_foreign_scopes(self):
        self.permit("register")
        asset, _ = self.register()
        for subject, workspace in [(str(uuid4()), self.workspace), (self.subject, uuid4())]:
            session = auth.login(self.engine, f.fixture(subject), workspace)
            self.actor = self.find_actor(session)
            self.workspace = workspace
            self.request = auth.RequestContext(session.token, session.csrf, session.context, workspace, f.ORIGIN)
            self.resource = auth.Resource(workspace, workspace, self.actor)
            self.seed("owner")
            self.permit("inspect")
            self.assertRaises(auth.Denied, self.register, asset)

    def test_immutable_and_composite_binding(self):
        self.permit("register")
        asset, gen = self.register()
        for stmt in [cat.assets.update().where(cat.assets.c.id == asset).values(actor=uuid4()),
                     cat.generations.update().where(cat.generations.c.id == gen)
                     .values(classification="known_derivative"),
                     cat.generations.delete().where(cat.generations.c.id == gen)]:
            with self.assertRaises(sa.exc.IntegrityError), self.engine.begin() as c:
                c.execute(stmt)
        with self.assertRaises(sa.exc.IntegrityError), self.engine.begin() as c:
            other = uuid4()
            c.execute(cat.assets.insert().values(id=other, actor=self.actor, workspace=self.workspace))
            c.execute(cat.generations.insert().values(id=uuid4(), asset=other, actor=self.actor,
                      workspace=uuid4(), classification="unknown_origin_derivative"))


    def test_e15_private_engine_capture(self):
        self.permit("register")
        self.permit("inspect")
        with self.assertLogs("sqlalchemy.engine", level="DEBUG") as captured:
            asset, generation = self.register()
            self.assertEqual(self.register(asset), (asset, generation))
        for value in (asset, generation, self.workspace, self.actor, self.request.token):
            self.assertNotIn(str(value), " ".join(captured.output))


class Decisions(unittest.TestCase):
    def setUp(self):
        self.m = Model()
        self.scope = ("X", "W")
        self.key = self.scope + ("op",)
        self.m.seed(self.scope, "A")
        self.g = self.m.seed(self.scope, "write", generation=GenerationId("G"))
        self.m.grant(self.scope, "session", "promote", 1000)

    def job(self, purpose="promote"):
        return self.m.issue(self.scope, "A", purpose, "session")

    def test_e01_e23_e24(self):
        m = self.m
        for scope in [("Y", "W"), ("X", "Z")]:
            m.grant(scope, "session", "promote", 1000)
            self.assertRaises(Closed, m.issue, scope, "A", "promote", "session")
        job = self.job()
        m.grant(self.scope, "session", "promote", 0)
        self.assertRaises(Closed, m.admit, job)
        m.grant(self.scope, "other", "promote", 1000)
        self.assertRaises(Closed, self.job)
        self.assertRaises(Closed, m.admit, job)
        self.assertFalse(m.primary.value["used"])

    def test_expiry(self):
        job = self.job()
        self.m.clock = 1000
        self.assertRaises(Closed, self.m.admit, job)

    def test_e20_e21_e22(self):
        m = self.m
        job = self.job()
        m.policy.lose_reply = True
        self.assertRaises(Unknown, m.marker, "A", 1, "pending")
        self.assertRaises(Closed, m.admit, job)
        m.marker("A", 2, "withdraw")
        self.assertRaises(Closed, m.resolve, self.scope + (1,))
        m.resolve(self.scope + (1,), proven_abort=True)
        snap = m.current()
        m.resolve(self.scope + (1,), proven_abort=True)
        self.assertEqual(m.current(), snap)
        self.assertTrue(m.denied("A"))
        self.assertRaises(Closed, self.job)

    def test_e37_e30(self):
        m = self.m
        m.mode(m.current(), "migration")
        old = m.current()
        m.mode(old, "recovery")
        self.assertRaises(Closed, m.cutover, old)
        self.assertEqual(m.current().mapping, 1)
        self.assertEqual(m.current().mode, "recovery")

    def test_e38_e36(self):
        m = self.m
        m.mode(m.current(), "recovery")
        snap = m.current()
        m.approve_release(snap, "operations", "one")
        m.policy.offline = True
        self.assertRaises(Closed, m.approve_release, snap, "privacy", "two")
        m.policy.offline = False
        m.approve_release(snap, "privacy", "two")
        self.assertRaises(Closed, m.release, snap)
        m.approve_release(snap, "operations", "one")
        m.marker("A", 1, "withdraw")
        self.assertRaises(Closed, m.release, snap)
        fresh = m.current()
        self.assertRaises(Closed, m.release, fresh)
        m.approve_release(fresh, "privacy", "one")
        m.approve_release(fresh, "operations", "one")
        self.assertRaises(Closed, m.release, fresh)
        m.approve_release(fresh, "operations", "two")
        m.release(fresh)
        self.assertTrue(m.denied("A"))

    def test_e39_e29(self):
        m = self.m
        job = self.job()
        for change in [dict(mapping=0), dict(recovery=0), dict(policies=frozenset({("A", 2)}))]:
            stale = replace(job.authority, **change)
            self.assertRaises(Closed, m.admit, replace(job, authority=stale))
            self.assertRaises(Closed, m.mode, stale, "migration")
        m.mode(m.current(), "migration")
        m.cutover(m.current())
        self.assertRaises(Closed, m.admit, job)
        self.assertRaises(Closed, m.admit, replace(job, authority=m.current()))
        m.mode(m.current(), "recovery")
        self.assertRaises(Closed, m.admit, job)

    def test_e41_e12(self):
        m = self.m
        old = [c.snapshot() for c in m.cells]
        m.marker("A", 3, "withdraw")
        latest = m.policy.snapshot()
        intents = m.intents.snapshot()
        for cell, image in zip(m.cells, old):
            cell.restart(image)
        self.assertRaises(Closed, m.current)
        m.policy.restart(latest)
        self.assertRaises(Closed, m.current)
        m.intents.restart(intents)
        self.assertTrue(m.denied("A"))
        for cell in (*m.cells, m.witness):
            cell.offline = True
            self.assertRaises(Closed, m.current)
            cell.offline = False

    def test_e40_e26(self):
        m = self.m
        m.seed(self.scope, "old")
        m.seed(self.scope, "unrelated")
        m.grant(self.scope, "session", "add", 1000)
        terms = Addition("new", "obs", 2, "synthetic", (), ("A",))
        job = self.job("add")
        self.assertRaises(Closed, m.admit, job, terms=terms)
        m.confirm_add(job, terms)
        m.marker("old", 1, "withdraw")
        self.assertRaises(Closed, m.admit, job, terms=terms)
        job = self.job("add")
        m.confirm_add(job, terms)
        m.marker("unrelated", self.scope + (2,), "withdraw")
        self.assertRaises(Closed, m.admit, job, terms=terms)
        job = self.job("add")
        m.confirm_add(job, terms)
        self.assertRaises(Closed, m.admit, job, terms=replace(terms, revision=3))
        m.admit(job, terms=terms)
        self.assertRaises(Closed, m.admit, job, terms=terms)
        self.assertTrue(m.denied("old"))

    def test_e27_e42(self):
        for early in (True, False):
            m = Model()
            m.seed(self.scope, "A")
            for stage in ("eligible", "authorized"):
                m.dispose(m.current(), "A", stage)
            snap = m.current()
            if early:
                m.hold("A")
                self.assertRaises(Closed, m.dispose, snap, "A", "deleting")
                self.assertRaises(Closed, m.dispose, m.current(), "A", "deleting")
                self.assertEqual(m.holds.value["A"], "held")
            else:
                m.disposal.lose_reply = True
                self.assertRaises(Unknown, m.dispose, snap, "A", "deleting")
                m.hold("A")
                self.assertEqual(m.holds.value["A"], "late")
                self.assertEqual(m.disposal.value["A"], "deleting")
                self.assertRaises(Closed, m.dispose, m.current(), "A", "absent")

    def test_e43_e28(self):
        m = self.m
        for state in ("reserved", "executing"):
            m.step(self.key, self.g, state, work=m.issue(self.scope, "write", "promote", "session")
                   if state == "executing" else None)
        m.simulate_write(m.current(), self.key)
        m.registry.lose_reply = True
        self.assertRaises(Unknown, m.step, self.key, self.g, "external")
        m.step(self.key, self.g, "external")
        self.assertRaises(Closed, m.step, self.key, self.g, "committed")
        self.assertRaises(Closed, m.simulate_write, m.current(), self.key)
        before = m.primary.snapshot()
        m.primary.lose_reply = True
        self.assertRaises(Unknown, m.simulate_write, m.current(), self.key, database=True)
        m.step(self.key, self.g, "unresolved")
        self.assertRaises(Closed, m.step, self.key, self.g, "rejected", abort_proven=True)
        m.step(self.key, self.g, "committed")
        latest = m.primary.snapshot()
        m.primary.restart(before)
        self.assertRaises(Closed, m.step, self.key, self.g, "reserved")
        m.primary.restart(latest)
        m.step(self.key, self.g, "reconciled")
        m.step(self.key, self.g, "retired")
        self.assertRaises(Closed, m.step, self.key, self.g, "reserved")
        self.assertEqual(m.objects.value, {self.g: self.key})

    def test_e44_e11(self):
        m = self.m
        m.grant(self.scope, "session", "chunk", 100)
        for stream in (1, 2):
            m.admit(self.job("chunk"), stream)
        late = self.job("chunk")
        self.assertRaises(Closed, m.admit, late, 3)
        m.marker("A", 4, "withdraw")
        for stream, nonce in list(m.primary.value["streams"].items()):
            m.finish(stream, nonce)
        self.assertRaises(Closed, m.admit, late, 3)
        self.assertRaises(Closed, self.job, "chunk")
        self.assertEqual(len(m.primary.value["used"]), 2)

    def test_one_use_concurrent(self):
        job = self.job()
        barrier = Barrier(2, timeout=5)

        def race(_):
            barrier.wait()
            try:
                self.m.admit(job)
                return 1
            except Closed:
                return 0

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(race, range(2))), 1)

    def test_e14_e33_lineage(self):
        m = self.m
        m.seed(self.scope, "B")
        m.seed(self.scope, "C", ("A", "B"))
        m.seed(self.scope, "D", ("C",))
        self.assertRaises(Closed, m.seed, self.scope, "A", ("D",))
        self.assertRaises(Closed, m.seed, ("Y", "W"), "E", ("A",))
        self.assertRaises(Closed, m.seed, self.scope, "F", ("missing",))
        self.assertRaises(Closed, m.dispose, m.current(), "A", "eligible")
        job = m.issue(self.scope, "D", "promote", "session")
        m.marker("A", 3, "withdraw")
        self.assertRaises(Closed, m.admit, job)
        self.assertRaises(Closed, m.issue, self.scope, "D", "promote", "session")
        m.admit(m.issue(self.scope, "B", "promote", "session"))

    def test_marker_resolution_requires_explicit_outcome(self):
        self.m.marker("A", 1, "pending")
        self.assertRaises(Closed, self.m.resolve, self.scope + (1,))
        self.m.resolve(self.scope + (1,), proven_abort=False)
        self.assertTrue(self.m.denied("A"))
        self.assertRaises(Closed, self.m.resolve, self.scope + (1,), proven_abort=True)

    def test_e15_decision_errors(self):
        sentinel = "SYNTHETIC_PRIVATE_FIELD"
        with self.assertRaises(Closed) as caught:
            self.m.issue(self.scope, sentinel, "promote", "session")
        self.assertNotIn(sentinel, repr(caught.exception))
        self.assertIsNone(caught.exception.__context__)

    def test_all_independent_restarts_and_reply_loss(self):
        m = self.m
        images = [c.snapshot() for c in m.cells]
        m.marker("A", 1, "withdraw")
        m.seed(self.scope, "B")
        m.hold("B")
        m.step(self.key, self.g, "reserved")
        m.step(self.key, self.g, "executing", work=m.issue(self.scope, "write", "promote", "session"))
        m.simulate_write(m.current(), self.key)
        m.step(self.key, self.g, "external")
        m.simulate_write(m.current(), self.key, database=True)
        m.step(self.key, self.g, "committed")
        m.step(self.key, self.g, "reconciled")
        m.seed(self.scope, "C")
        for stage in ("eligible", "authorized", "deleting"):
            claim = m.dispose(m.current(), "C", stage)
        m.reconcile_absence(m.current(), claim, confirmed_absent=True)
        m.mode(m.current(), "migration")
        m.cutover(m.current())
        for cell, old in zip(m.cells, images):
            current = cell.snapshot()
            cell.restart(old)
            self.assertRaises(Closed, m.current)
            cell.restart(current)
            self.assertTrue(m.denied("A"))

    def test_stale_operation_and_marker_collision(self):
        m = self.m
        m.seed(self.scope, "other")
        m.step(self.key, self.g, "reserved")
        self.assertRaises(Closed, m.marker, "A", self.key, "withdraw")
        m.step(self.key, self.g, "executing", work=m.issue(self.scope, "write", "promote", "session"))
        m.marker("other", self.scope + (5,), "withdraw")
        self.assertRaises(Closed, m.simulate_write, m.current(), self.key)
        self.assertFalse(m.objects.value)

    def test_approval_expiry_and_duplicate_intent(self):
        m = self.m
        m.grant(self.scope, "session", "add", 1000)
        terms = Addition("op", "obs", 1, "fixture", (), ("A",))
        job = self.job("add")
        m.confirm_add(job, terms)
        m.clock = 300
        self.assertRaises(Closed, m.admit, job, terms=terms)
        job = self.job("add")
        m.confirm_add(job, terms)
        m.admit(job, terms=terms)
        self.assertRaises(Closed, m.confirm_add, self.job("add"), terms)

    def test_disposal_order(self):
        m = self.m
        self.assertRaises(Closed, m.dispose, m.current(), "A", "deleting")
        for target in ("eligible", "authorized", "deleting"):
            claim = m.dispose(m.current(), "A", target)
        m.reconcile_absence(m.current(), claim, confirmed_absent=True)
        for target in ("absent", "verified"):
            m.dispose(m.current(), "A", target, claim=claim)
        self.assertRaises(Closed, self.job)
        self.assertRaises(Closed, m.dispose, m.current(), "A", "eligible")

    def test_rollback_of_witness_itself(self):
        m = self.m
        witness = m.witness.snapshot()
        old = m.policy.snapshot()
        m.marker("A", 9, "withdraw")
        m.policy.restart(old)
        m.witness.restart(witness)
        self.assertRaises(Closed, m.current)
        self.assertRaises(Closed, self.job)

    def test_recovery_requires_fresh_grant(self):
        m = self.m
        old = self.job()
        m.mode(m.current(), "recovery")
        snap = m.current()
        m.approve_release(snap, "operations", 1)
        m.approve_release(snap, "privacy", 2)
        m.release(snap)
        self.assertRaises(Closed, m.admit, old)
        self.assertRaises(Closed, self.job)
        m.grant(self.scope, "fresh", "promote", 100)
        m.admit(m.issue(self.scope, "A", "promote", "fresh"))

    def test_e34_erasure_survives_stale_restore(self):
        m = self.m
        m.seed(self.scope, "derived", ("A",), method="transform-v1", calibration="fixture")
        old = m.primary.snapshot()
        m.erase_calibration("derived")
        latest = m.primary.snapshot()
        m.primary.restart(old)
        self.assertRaises(Closed, m.current)
        m.primary.restart(latest)
        m.current()
        record = m.primary.value["lineage"]["derived"]
        self.assertTrue(record.erased)
        self.assertIsNone(record.calibration)
        self.assertEqual((record.parents, record.method, record.uncertainty),
                         (("A",), "transform-v1", "unknown"))

    def test_e30_stale_delete_after_cutover_and_rollback(self):
        m = self.m
        for stage in ("eligible", "authorized", "deleting"):
            m.dispose(m.current(), "A", stage)
        old = m.current()
        for _ in range(2):
            m.mode(m.current(), "migration")
            m.cutover(m.current())
            self.assertRaises(Closed, m.dispose, old, "A", "absent")
            self.assertEqual(m.disposal.value["A"], "deleting")
        self.assertEqual(m.current().mapping, old.mapping + 2)
