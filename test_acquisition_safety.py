"""Independent review regressions for synthetic acquisition only."""
from dataclasses import replace
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
from unittest import TestCase

from terra_foundation.acquisition import Acquisition, fixture, preview
from terra_foundation.custody_model import Addition, Closed, Unknown


class Eligibility(TestCase):
    scope = (1, 2)
    key = (1, 2, 3)

    def setUp(self):
        self.data = fixture(64, 64)
        self.plan = preview(self.data, warned=True, confirmed=True)
        self.m = Acquisition()
        self.m.seed(self.scope, "parent")
        self.m.seed(self.scope, "a", ("parent",))
        self.m.seed(self.scope, "child", ("a",))
        self.m.seed(self.scope, "b")
        self.m.seed((3, 4), "foreign")
        for purpose in ("chunk", "add", "upload", "inventory", "inspect", "promote"):
            self.m.grant(self.scope, 7, purpose, 2000)

    def ticket(self, purpose="upload", asset="a"):
        return self.m.issue(self.scope, asset, purpose, 7)

    def stage(self, state):
        m, k = self.m, self.key
        m.reserve(self.ticket(), k, self.plan)
        if state == "reserved":
            return
        if state == "released":
            m.clock = 181
            m.reconcile(self.ticket("inventory"), k)
            return
        lease = m.claim(self.ticket(), k)
        m.upload(k, lease, (self.data,))
        m.quarantine(k, lease)
        if state == "quarantined":
            return
        lease = m.claim(self.ticket("inspect"), k)
        m.render(k, lease)
        m.promote(self.ticket("promote"), k, lease)
        if state == "corrupted":
            g = m.jobs.value[k].output
            m.store.value[g] = replace(m.store.value[g], data=self.data[:-1])
            self.assertRaises(Closed, m.status, self.ticket(), k)

    def check_effect(self, state, action):
        self.stage(state)
        m = self.m
        snap = m.current()
        with self.assertRaises(Closed):
            w = self.ticket(action)
            if action == "chunk":
                m.admit(w, stream=11)
            else:
                terms = Addition(12, "obs", 1, "point", (), ("a",))
                m.confirm_add(w, terms)
                m.admit(w, terms=terms)
        self.assertEqual(m.current(), snap)
        self.assertFalse(m.consents or m.primary.value["used"])
        self.assertFalse(m.primary.value["streams"] or m.primary.value["additions"])
        self.assertNotIn((*self.scope, 12), m.intents.value)

    def test_reserved_chunk(self):
        self.check_effect("reserved", "chunk")

    def test_reserved_add(self):
        self.check_effect("reserved", "add")

    def test_quarantined_chunk(self):
        self.check_effect("quarantined", "chunk")

    def test_quarantined_add(self):
        self.check_effect("quarantined", "add")

    def test_released_chunk(self):
        self.check_effect("released", "chunk")

    def test_released_add(self):
        self.check_effect("released", "add")

    def test_corrupt_chunk(self):
        self.check_effect("corrupted", "chunk")

    def test_corrupt_add(self):
        self.check_effect("corrupted", "add")

    def test_wrong_digest_exhausts_lease_once(self):
        self.stage("reserved")
        m, k = self.m, self.key
        lease = m.claim(self.ticket(), k)
        for _ in range(50):
            self.assertRaises(Closed, m.upload, k, lease, (fixture(64, 64, 99),))
        self.assertRaises(Closed, m.upload, k, lease, (self.data,))
        self.assertEqual(m.jobs.value[k].transferred, len(self.data))
        self.assertFalse(m.store.value)
        m.reconcile(self.ticket("inventory"), k)
        lease2 = m.claim(self.ticket(), k)
        self.assertNotEqual(lease, lease2)
        m.upload(k, lease2, (self.data,))
        self.assertEqual(m.jobs.value[k].transferred, 2 * len(self.data))
        self.assertEqual(m.jobs.value[k].hash_ticks, 2 * self.plan.cost.ticks)

    def check_other_scope(self, state):
        self.stage(state)
        m, k = self.m, self.key
        stale = self.ticket()
        m.marker("foreign", 22, "withdraw")
        self.assertRaises(Closed, m.status, stale, k)
        self.assertEqual(m.status(self.ticket(), k), (state, None))
        self.assertEqual(m.reserve(self.ticket(), k, self.plan), state)
        m.marker("b", 23, "withdraw")
        self.assertEqual(m.status(self.ticket(), k), (state, None))
        m.marker("parent", 24, "pending")
        self.assertRaises(Closed, self.ticket)
        m.resolve((1, 2, 24), proven_abort=True)
        self.assertRaises(Closed, m.status, self.ticket(), k)

    def test_foreign_marker_reserved(self):
        self.check_other_scope("reserved")

    def test_foreign_marker_ready(self):
        self.check_other_scope("ready")

    def test_unknown_failed_transfer_and_attempt_limit(self):
        self.stage("reserved")
        m, k = self.m, self.key
        m.limits["system"] = self.plan.cost
        for n in range(6):
            lease = m.claim(self.ticket(), k)
            m.jobs.lose_reply = True
            self.assertRaises(Unknown, m.upload, k, lease, (fixture(64, 64, 0),))
            self.assertEqual(m.status(self.ticket(), k), ("failed", None))
            self.assertRaises(Closed, m.reserve, self.ticket(asset="b"), (1, 2, 8), self.plan)
            m.reconcile(self.ticket("inventory"), k)
            self.assertEqual(m.jobs.value[k].transferred, (n+1)*len(self.data))
        self.assertRaises(Closed, m.claim, self.ticket(), k)
        self.assertRaises(Closed, m.reserve, self.ticket(), k, self.plan)
        m.reserve(self.ticket(asset="b"), (1, 2, 8), self.plan)

    def test_concurrent_failed_transfer_charged_once(self):
        self.stage("reserved")
        m, k = self.m, self.key
        lease = m.claim(self.ticket(), k)
        barrier = Barrier(2, timeout=5)

        def send(_):
            barrier.wait()
            self.assertRaises(Closed, m.upload, k, lease, (fixture(64, 64, 99),))

        with ThreadPoolExecutor(2) as executor:
            list(executor.map(send, range(2)))
        self.assertEqual(m.jobs.value[k].transferred, len(self.data))

    def test_member_and_ancestor_isolation(self):
        self.stage("ready")
        m = self.m
        self.assertRaises(Closed, self.ticket, "chunk", "child")
        self.assertRaises(Closed, m.admit, self.ticket("promote"))
        g = m.primary.value["bindings"]["child"].generation
        self.assertRaises(Closed, m.step, (1, 2, 5), g, "reserved")
        w = self.ticket("add", "b")
        terms = Addition(9, "obs", 1, "point", ("a",), ("a", "b"))
        self.assertRaises(Closed, m.confirm_add, w, terms)
        self.assertRaises(Closed, m.addition_receipt, w, terms)
        good = replace(terms, old=(), new=("b",))
        m.confirm_add(w, good)
        m.admit(w, terms=good)

    def test_reverse_order_and_historical_receipt(self):
        m = self.m
        terms = Addition(9, "obs", 1, "point", ("child",), ("child", "b"))
        w = self.ticket("add", "b")
        m.confirm_add(w, terms)
        m.admit(w, terms=terms)
        self.assertRaises(Closed, m.reserve, self.ticket(), self.key, self.plan)
        m.marker("foreign", 29, "withdraw")
        fresh = self.ticket("add", "b")
        self.assertEqual(m.addition_receipt(fresh, terms), "committed")
        m.marker("a", 30, "withdraw")
        self.assertRaises(Closed, m.addition_receipt, self.ticket("add", "b"), terms)

    def test_reverse_stream_and_preissued_ticket(self):
        m = self.m
        w = self.ticket("chunk", "child")
        m.admit(w, stream=10)
        self.assertRaises(Closed, m.reserve, self.ticket(), self.key, self.plan)
        m.finish(10, w.nonce)
        before = self.ticket("chunk", "b")
        m.reserve(self.ticket(asset="b"), self.key, self.plan)
        self.assertRaises(Closed, m.admit, before, stream=10)
