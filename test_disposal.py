"""Generated copies only. No filesystem, network or database effects."""
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Event
from uuid import uuid4

from terra_foundation.custody_model import Closed, Unknown
from terra_foundation.disposal import Allocation, Drill, Officer


class Disposal(unittest.TestCase):
    def setUp(self):
        self.roles = {role: Officer(uuid4()) for role in
                      ("hold", "release", "approve", "execute", "inspect")}
        self.h, self.r, self.a, self.x, self.i = self.roles.values()
        self.scope = (uuid4(), uuid4())
        self.p = Allocation(uuid4(), uuid4(), uuid4(), "derivative", 12, 5, 2)
        self.b = replace(self.p, replica=uuid4(), version=uuid4(), category="backup", deadline=20)
        self.d = Drill(self.scope, (self.p, self.b), self.roles)
        self.d.advance(7)
        self.key = uuid4()

    def reserve(self, copy=None, key=None):
        copy = copy or self.p
        key = key or self.key
        self.d.reserve(self.a, key, copy, "fixture-expiry", "expired")
        return key

    def ready(self):
        self.reserve()
        self.d.claim(self.key)
        self.d.witness(self.key)

    def test_e55_crash_and_lost_witness(self):
        d = self.d
        self.reserve()
        d.catalog.lose_reply = True
        self.assertRaises(Unknown, d.claim, self.key)
        d.catalog.restart(d.catalog.snapshot())
        token = d.claim(self.key)
        self.assertRaises(Closed, d.dispatch, self.x, self.key)
        d.proofs.lose_reply = True
        self.assertRaises(Unknown, d.witness, self.key)
        d.catalog.restart(d.catalog.snapshot())
        self.assertEqual(d.witness(self.key), token)
        d.dispatch(self.x, self.key)
        self.assertEqual(d.effects(), 1)

    def test_e55_stale_and_contradictory_history(self):
        d = self.d
        old = d.catalog.snapshot()
        self.ready()
        new = d.catalog.snapshot()
        d.catalog.restart(old)
        self.assertRaises(Closed, d.witness, self.key)
        self.assertRaises(Closed, d.dispatch, self.x, self.key)
        d.catalog.restart(new)
        d.proofs.value[self.key] = uuid4()
        self.assertRaises(Closed, d.dispatch, self.x, self.key)

    def test_e56_individual_release_and_retraction(self):
        d = self.d
        one = d.hold(self.h, "retract")
        two = d.hold(self.h, "legal")
        self.assertRaises(Closed, d.release, self.h, one)
        d.release(self.r, one)
        self.assertRaises(Closed, self.reserve)
        d.release(self.r, two)
        self.ready()
        self.assertTrue(d.retracted())
        self.assertRaises(Closed, d.reference, "link", True)

    def test_e56_orderings(self):
        for first in ("hold", "claim"):
            with self.subTest(first=first), ThreadPoolExecutor(2) as pool:
                self.setUp()
                d = self.d
                self.reserve()
                done = Event()

                def run(name, fn):
                    if first != name:
                        self.assertTrue(done.wait(5))
                    try:
                        return fn()
                    finally:
                        done.set()

                hold = pool.submit(run, "hold", lambda: d.hold(self.h, "legal"))
                claim = pool.submit(run, "claim", lambda: d.claim(self.key))
                decision = hold.result()
                if first == "hold":
                    self.assertRaises(Closed, claim.result)
                else:
                    claim.result()
                    d.witness(self.key)
                    self.assertTrue(d.incidents())
                d.release(self.r, decision)
                self.assertRaises(Closed, d.claim if first == "hold" else d.dispatch,
                                  *((self.key,) if first == "hold" else (self.x, self.key)))
                self.assertEqual(d.effects(), 0)

    def test_e57_two_lost_responses(self):
        d = self.d
        self.ready()
        d.storage.lose_reply = True
        self.assertRaises(Unknown, d.dispatch, self.x, self.key)
        self.assertEqual(d.charged(), 24)
        self.assertRaises(Closed, d.credit, self.key)
        d.inspect(self.i, self.key)
        d.ledger.lose_reply = True
        self.assertRaises(Unknown, d.credit, self.key)
        for _ in range(2):
            d.inspect(self.i, self.key)
            d.credit(self.key)
            self.assertEqual(d.charged(), 12)
            self.assertFalse(d.certified())
        self.assertRaises(Closed, self.reserve, self.b, uuid4())
        d.advance(22)
        k = self.reserve(self.b, uuid4())
        d.claim(k)
        d.witness(k)
        d.dispatch(self.x, k)
        d.inspect(self.i, k)
        d.credit(k)
        self.assertTrue(d.certified())
        self.assertEqual(d.charged(), 0)

    def test_exact_repair_with_current_authority_only(self):
        d = self.d
        image = d.storage.value[self.p][0]
        d.lose_copy(self.p)
        self.assertIn(self.p.version, d.incidents())
        self.assertRaises(Closed, self.reserve)
        key = d.approve_repair(self.a, self.p)
        d.fence("privacy")
        self.assertRaises(Closed, d.repair, self.x, key, image)
        key = d.approve_repair(self.a, self.p)
        self.assertRaises(Closed, d.repair, self.x, key, uuid4())
        d.repair(self.x, key, image)
        self.assertEqual(d.charged(), 24)
        self.assertEqual(d.effects(), 0)
        self.ready()

    def test_all_reference_barriers_and_fresh_approval(self):
        for kind in ("link", "lease", "stream", "repair", "relocation", "intent", "recovery"):
            with self.subTest(kind=kind):
                self.setUp()
                d = self.d
                self.reserve()
                d.reference(kind, True)
                self.assertRaises(Closed, d.claim, self.key)
                self.assertRaises(Closed, self.reserve, self.p, uuid4())
                d.reference(kind, False)
                self.assertRaises(Closed, d.claim, self.key)
                d.claim(self.reserve(self.p, uuid4()))
                self.assertRaises(Closed, d.reference, "link", True)

    def test_late_hold_during_partition_after_issue(self):
        d = self.d
        self.ready()
        d.dispatch(self.x, self.key)
        d.catalog.offline = True
        hold = d.hold(self.h, "pending")
        self.assertIn(self.key, d.incidents())
        self.assertRaises(Closed, d.release, self.r, hold)
        d.catalog.offline = False
        d.fence("mapping")
        d.inspect(self.i, self.key)
        d.credit(self.key)
        self.assertEqual(d.charged(), 12)
        self.assertFalse(d.certified())

    def test_fences_before_dispatch(self):
        for kind in ("privacy", "mapping", "recovery"):
            self.setUp()
            self.ready()
            self.d.fence(kind)
            self.assertRaises(Closed, self.d.dispatch, self.x, self.key)
            self.assertRaises(Closed, self.d.inspect, self.i, self.key)
            self.assertEqual(self.d.effects(), 0)

    def test_roles_versions_and_noncommit(self):
        d = self.d
        self.assertRaises(Closed, Drill, self.scope, (self.p,), dict(self.roles, hold=self.a))
        self.assertRaises(Closed, self.reserve, replace(self.p, size=12.0))
        self.assertRaises(Closed, d.hold, Officer(self.h.principal), "legal")
        self.reserve()
        self.assertRaises(Closed, self.reserve, self.b)
        d.abort(self.i, self.key)
        self.assertRaises(Closed, self.reserve)
        self.assertRaises(Closed, d.claim, self.key)
        self.key = uuid4()
        self.ready()
        self.assertRaises(Closed, d.abort, self.i, self.key)
        for actor in (self.h, self.r, self.a, self.i):
            self.assertRaises(Closed, d.dispatch, actor, self.key)

    def test_unknown_or_early_policy(self):
        for deadline in (None, False, 6, 5.0, -1):
            copy = replace(self.p, deadline=deadline)
            d = Drill(self.scope, (copy,), self.roles)
            d.advance(7)
            self.assertRaises(Closed, d.reserve, self.a, self.key, copy, "fixture-expiry", "expired")
        self.assertRaises(Closed, Drill, self.scope, (replace(self.p, category="original"),), self.roles)

    def test_independent_history_rollback(self):
        d = self.d
        snapshots = {cell: cell.snapshot() for cell in
                     (d.registry, d.catalog, d.proofs, d.storage, d.absence, d.ledger)}
        self.ready()
        d.dispatch(self.x, self.key)
        d.inspect(self.i, self.key)
        d.credit(self.key)
        for cell, old in snapshots.items():
            new = cell.snapshot()
            cell.restart(old)
            self.assertRaises(Closed, d.credit, self.key)
            self.assertRaises(Closed, d.certified)
            cell.restart(new)
            d.credit(self.key)
            self.assertEqual(d.charged(), 12)

    def test_parallel_claims_and_duplicate_effect(self):
        d = self.d
        keys = [self.reserve(), self.reserve(self.p, uuid4())]
        with ThreadPoolExecutor(2) as pool:
            results = [pool.submit(d.claim, k) for k in keys]
            self.assertEqual(sum(isinstance(f.exception(), Closed) for f in results), 1)
            key = next(k for k, f in zip(keys, results) if not f.exception())
            d.witness(key)
            list(pool.map(lambda _: d.dispatch(self.x, key), range(2)))
            self.assertEqual(d.effects(), 1)
            d.absence.lose_reply = True
            self.assertRaises(Unknown, d.inspect, self.i, key)
            d.inspect(self.i, key)
            list(pool.map(lambda _: d.credit(key), range(2)))
            self.assertEqual(d.charged(), 12)
