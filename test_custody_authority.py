"""Combined synthetic schedules for the independent 02.3.1 review."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
import unittest

from terra_foundation.custody_model import (
    Addition, AssetId, Closed, GenerationId, Model, Unknown,
)


class AuthorityReview(unittest.TestCase):
    def setUp(self):
        self.m = Model()
        self.x = ("X", "W")
        self.y = ("Y", "W")
        self.key = (*self.x, "k")
        self.g = self.m.seed(self.x, "A", generation=GenerationId("G"))
        self.m.seed(self.x, "B")
        for action in ("add", "promote"):
            self.m.grant(self.x, "session", action, 500)
        self.terms = Addition("k", "obs", 2, "synthetic", (), ("A",))

    def work(self, action="promote"):
        return self.m.issue(self.x, "A", action, "session")

    def start(self):
        self.m.step(self.key, self.g, "reserved")
        self.m.step(self.key, self.g, "executing", work=self.work())

    def claim(self):
        for state in ("eligible", "authorized", "deleting"):
            result = self.m.dispose(self.m.current(), "A", state, operation="k" if state == "deleting" else None)
        return result

    def approvals(self):
        current = self.m.current()
        self.m.approve_release(current, "privacy", 1)
        self.m.approve_release(current, "operations", 2)
        return current

    def test_e45_recovery_cancellation(self):
        m = self.m
        event = m.marker("A", self.key, "pending")
        m.mode(m.current(), "recovery")
        self.assertRaises(Closed, m.resolve, event, proven_abort=True, expected=m.current())
        self.assertRaises(Closed, m.attest_abort, m.current(), event,
                          writer_fenced=False, noncommit=True)
        m.attest_abort(m.current(), event, writer_fenced=True, noncommit=True)
        first = self.approvals()
        m.marker("A", 2, "withdraw")
        for expected in (first, m.current()):
            self.assertRaises(Closed, m.resolve, event, proven_abort=True, expected=expected)
        m.attest_abort(m.current(), event, writer_fenced=True, noncommit=True)
        old = self.approvals()
        m.policy.lose_reply = True
        self.assertRaises(Unknown, m.resolve, event, proven_abort=True, expected=old)
        m.resolve(event, proven_abort=True, expected=old)
        self.assertTrue(m.denied("A"))
        self.assertRaises(Closed, m.release, old)
        self.assertRaises(Closed, m.release, m.current())
        m.release(self.approvals())
        self.assertTrue(m.denied("A"))

    def test_e45_no_invented_withdrawal(self):
        m = self.m
        m.marker("A", self.key, "pending")
        m.mode(m.current(), "recovery")
        m.attest_abort(m.current(), self.key, writer_fenced=True, noncommit=True)
        m.confirmations.offline = True
        self.assertRaises(Closed, m.current)
        m.confirmations.offline = False
        m.resolve(self.key, proven_abort=True, expected=m.current())
        self.assertRaises(Closed, self.work)
        m.release(self.approvals())
        self.assertFalse(m.denied("A"))
        self.assertRaises(Closed, self.work)

    def test_e46_old_replica_and_recovery_never_inherit_absence(self):
        for mode in ("migration", "recovery"):
            with self.subTest(mode=mode):
                self.setUp()
                m = self.m
                claim = self.claim()
                prior = m.current()
                m.mode(prior, mode)
                if mode == "migration":
                    m.cutover(m.current())
                else:
                    m.release(self.approvals())
                self.assertRaises(Closed, m.dispose, prior, "A", "absent", claim=claim)
                self.assertRaises(Closed, m.dispose, m.current(), "A", "absent")
                self.assertRaises(Closed, m.dispose, m.current(), "A", "absent", claim=claim)
                self.assertRaises(Closed, m.reconcile_absence, m.current(),
                                  replace(claim, token="other"), confirmed_absent=True)
                m.reconcile_absence(m.current(), claim, confirmed_absent=True)
                self.assertEqual(m.confirmations.value[claim.token], claim)
                self.assertRaises(Closed, m.dispose, m.current(), "A", "absent", claim=claim)
                self.assertEqual(m.disposal.value["A"], "deleting")

    def test_e46_lost_claim_and_hold(self):
        m = self.m
        for stage in ("eligible", "authorized"):
            m.dispose(m.current(), "A", stage)
        m.disposal.lose_reply = True
        self.assertRaises(Unknown, m.dispose, m.current(), "A", "deleting", operation="k")
        claim = m.dispose(m.current(), "A", "deleting", operation="k")
        self.assertEqual(claim.binding.generation, self.g)
        self.assertRaises(Closed, m.reconcile_absence, m.current(), claim, confirmed_absent=False)
        self.assertRaises(Closed, m.marker, "A", self.key, "withdraw")
        m.hold("A")
        self.assertEqual(m.holds.value["A"], "late")
        self.assertRaises(Closed, m.reconcile_absence, m.current(), claim, confirmed_absent=True)

    def test_e47_attempt_is_frozen(self):
        for fault in ("grant", "clock", "hold", "registry", "policy", "recovery", "session"):
            with self.subTest(fault=fault):
                self.setUp()
                m = self.m
                self.start()
                prior = m.current()
                if fault == "grant":
                    m.grant(self.x, "session", "promote", 0)
                elif fault == "session":
                    m.grant(self.x, "other", "promote", 500)
                elif fault == "clock":
                    m.clock = 501
                elif fault == "hold":
                    m.hold("A")
                elif fault == "policy":
                    m.marker("B", 5, "withdraw")
                elif fault == "registry":
                    m.step((*self.x, "second"), m.primary.value["bindings"]["B"].generation, "reserved")
                else:
                    m.mode(m.current(), "recovery")
                for snap in (prior, m.current()):
                    self.assertRaises(Closed, m.simulate_write, snap, self.key)
                self.assertFalse(m.objects.value)

    def test_e47_after_external_write(self):
        m = self.m
        self.start()
        m.simulate_write(m.current(), self.key)
        m.registry.lose_reply = True
        self.assertRaises(Unknown, m.step, self.key, self.g, "external")
        m.grant(self.x, "session", "promote", 0)
        m.step(self.key, self.g, "external")
        self.assertRaises(Closed, m.simulate_write, m.current(), self.key, database=True)
        self.assertFalse(m.primary.value["receipts"])
        m.step(self.key, self.g, "unresolved")
        m.step(self.key, self.g, "rejected", abort_proven=True)

    def test_e48_retired_identity(self):
        m = self.m
        self.start()
        m.simulate_write(m.current(), self.key)
        m.step(self.key, self.g, "external")
        m.simulate_write(m.current(), self.key, database=True)
        for state in ("committed", "reconciled", "retired"):
            m.step(self.key, self.g, state)
        self.assertRaises(Closed, m.confirm_add, self.work("add"), self.terms)
        self.assertRaises(Closed, m.marker, "A", self.key, "pending")
        self.assertRaises(Closed, m.step, self.key, self.g, "reserved")

    def test_e48_addition_lost_reply(self):
        m = self.m
        ticket = self.work("add")
        m.confirm_add(ticket, self.terms)
        m.primary.lose_reply = True
        self.assertRaises(Unknown, m.admit, ticket, terms=self.terms)
        fresh = self.work("add")
        self.assertEqual(m.addition_receipt(fresh, self.terms), "committed")
        self.assertRaises(Closed, m.addition_receipt, fresh, replace(self.terms, revision=3))
        self.assertRaises(Closed, m.step, self.key, self.g, "reserved")
        self.assertRaises(Closed, m.marker, "A", self.key, "withdraw")
        m.marker(self.y, (*self.y, "k"), "withdraw")

    def test_e48_marker_and_racing_reservation(self):
        m = self.m
        barrier = Barrier(2, timeout=5)

        def compete(index):
            barrier.wait()
            try:
                if index:
                    m.step(self.key, self.g, "reserved")
                else:
                    m.marker("B", self.key, "withdraw")
                return 1
            except Closed:
                return 0

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(compete, (0, 1))), 1)
        self.assertEqual(len(m.intents.value), 1)
        second = (*self.x, "other")
        m.marker("B", second, "withdraw")
        snap = m.current()
        m.marker("B", second, "withdraw")
        self.assertEqual(m.current(), snap)
        self.assertRaises(Closed, m.confirm_add, self.work("add"),
                          replace(self.terms, operation="other"))

    def test_e49_foreign_and_colliding_ids(self):
        m = self.m
        foreign = (*self.y, "k")
        m.marker(self.x, self.key, "withdraw")
        for bad in ("A", AssetId("A"), self.g, GenerationId("missing")):
            self.assertRaises(Closed, m.step, foreign, bad, "reserved")
        self.assertRaises(Closed, m.seed, self.y, "C", generation=self.g)
        version = m.seed(self.y, "C", generation=GenerationId("A"))
        m.grant(self.y, "other", "promote", 300)
        m.step(foreign, version, "reserved")
        self.assertRaises(Closed, m.step, foreign, version, "executing")
        m.step(foreign, version, "executing", work=m.issue(self.y, "C", "promote", "other"))
        m.simulate_write(m.current(), foreign)
        self.assertEqual(m.objects.value, {version: foreign})

    def test_e47_disposal_checkpoint_blocks_unrelated_ticket(self):
        ticket = self.work()
        self.m.dispose(self.m.current(), "B", "eligible")
        self.assertRaises(Closed, self.m.admit, ticket)
        self.assertRaises(Closed, self.m.admit, replace(ticket, authority=self.m.current()))

    def test_e48_same_scoped_key_cannot_change_delete_intent(self):
        m = self.m
        m.marker("B", self.key, "pending")
        for stage in ("eligible", "authorized"):
            m.dispose(m.current(), "A", stage)
        self.assertRaises(Closed, m.dispose, m.current(), "A", "deleting", operation="k")
        self.assertEqual(m.disposal.value["A"], "authorized")
        self.assertNotIn("A", m.claims.value)
