"""Processing-budget controls for generated SIM1 fixtures only."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from unittest import TestCase
from unittest.mock import patch

from terra_foundation import acquisition as ac
from terra_foundation.custody_model import Closed, Unknown


class BudgetTests(TestCase):
    scope = (1, 2)
    key = (1, 2, 3)

    def setUp(self):
        self.m = ac.Acquisition()
        self.data = ac.fixture(64, 64)
        self.bad = ac.fixture(64, 64, 99)
        self.plan = ac.preview(self.data, warned=True, confirmed=True)
        self.seed(self.scope, "a")
        self.m.reserve(self.ticket(), self.key, self.plan)

    def seed(self, scope, asset):
        self.m.seed(scope, asset)
        for role in (*self.m.actions, "promote"):
            self.m.grant(scope, 1, role, 1000)

    def ticket(self, role="upload", scope=scope, asset="a"):
        return self.m.issue(scope, asset, role, 1)

    def fail(self, key=key, scope=scope, asset="a"):
        m = self.m
        lease = m.claim(self.ticket("upload", scope, asset), key)
        self.assertRaises(Closed, m.upload, key, lease, (self.bad,))
        m.reconcile(self.ticket("inventory", scope, asset), key)

    def start(self):
        lease = self.m.claim(self.ticket(), self.key)
        self.m.upload(self.key, lease, (self.data,))
        return lease

    def inspect(self):
        lease = self.start()
        self.m.quarantine(self.key, lease)
        return self.m.claim(self.ticket("inspect"), self.key)

    def test_refused_create_is_spent(self):
        m, k = self.m, self.key
        l = m.claim(self.ticket(), k)
        with patch.object(m.store, "create", side_effect=Closed), patch.object(
                ac, "sha256", wraps=ac.sha256) as digest:
            for _ in range(8):
                self.assertRaises(Closed, m.upload, k, l, (self.data,))
            self.assertEqual(digest.call_count, 1)
        self.assertEqual(m.jobs.value[k].transferred, len(self.data))
        self.assertRaises(Closed, m.upload, k, l, (self.data,))
        m.reconcile(self.ticket("inventory"), k)
        self.assertNotEqual(self.start(), l)

    def corruption(self, phase):
        m, k = self.m, self.key
        l = self.start() if phase == "quarantine" else self.inspect()
        if phase == "promote":
            m.render(k, l)
        version = m.jobs.value[k].source
        good = m.store.value[version]
        m.store.value[version] = replace(good, data=self.bad)

        def run():
            if phase == "promote":
                m.promote(self.ticket("promote"), k, l)
            else:
                getattr(m, phase)(k, l)

        with patch.object(ac, "sha256", wraps=ac.sha256) as digest:
            for _ in range(8):
                self.assertRaises(Closed, run)
            self.assertEqual(digest.call_count, 1)
        charge = m.processing.state.value["charges"][k, phase]
        m.store.value[version] = good
        run()
        self.assertEqual(m.processing.state.value["charges"][k, phase], 2 * charge)

    def test_quarantine_meter(self):
        self.corruption("quarantine")

    def test_render_meter(self):
        self.corruption("render")

    def test_promotion_meter(self):
        self.corruption("promote")

    def test_last_upload_can_finish(self):
        m, k = self.m, self.key
        for _ in range(5):
            self.fail()
        m.processing.limits["system"] = (36 * ac.FILE.ticks, 0)
        l = self.inspect()
        m.render(k, l)
        m.promote(self.ticket("promote"), k, l)
        self.assertEqual(m.jobs.value[k].state, "ready")
        self.assertEqual(m.jobs.value[k].attempts, 6)
        self.assertRaises(Closed, m.reconcile, self.ticket("inventory"), k)
        self.assertFalse(m.orphans.value)

    def test_key_rotation_and_replenishment(self):
        m = self.m
        m.limits["system"] = ac.FILE
        with patch.object(ac, "sha256", wraps=ac.sha256) as digest:
            for _ in range(6):
                self.fail()
            for i in (4, 5):
                key = (*self.scope, i)
                m.reserve(self.ticket(), key, self.plan)
                self.assertRaises(Closed, m.claim, self.ticket(), key)
                m.grant(self.scope, 1, "upload", 1000)
                m.reconcile(self.ticket("inventory"), key)
            self.assertEqual(digest.call_count, 6)
        m.clock = 179
        key = (1, 2, 6)
        m.reserve(self.ticket(), key, self.plan)
        self.assertRaises(Closed, m.claim, self.ticket(), key)
        m.clock = 180
        self.fail(key)
        self.assertEqual(m.jobs.value[self.key].transferred, 6 * len(self.data))
        m.clock = 179
        self.assertRaises(Closed, m.current)

    def test_each_scope_is_independently_limiting(self):
        for level, scope in [("principal", (1, 3)), ("workspace", (2, 2)), ("system", (2, 3))]:
            with self.subTest(level=level):
                self.setUp()
                m = self.m
                self.seed(scope, "other")
                m.processing.limits[level] = (6 * ac.FILE.ticks, 0)
                self.fail()
                key = (*scope, 9)
                work = lambda: self.ticket("upload", scope, "other")
                m.reserve(work(), key, self.plan)
                self.assertRaises(Closed, m.claim, work(), key)

    def test_lost_debit_and_stale_snapshot(self):
        m, k = self.m, self.key
        l = m.claim(self.ticket(), k)
        meter = m.processing.state
        old = meter.snapshot()
        meter.lose_reply = True
        self.assertRaises(Unknown, m.upload, k, l, (self.data,))
        latest = meter.snapshot()
        meter.restart(old)
        self.assertRaises(Closed, m.current)
        meter.restart(latest)
        self.assertRaises(Closed, m.upload, k, l, (self.data,))
        self.assertFalse(m.store.value)
        m.clock = m.jobs.value[k].until
        m.reconcile(self.ticket("inventory"), k)
        self.start()
        self.assertEqual(meter.value["charges"][k, "upload"], 2 * ac.FILE.ticks)

    def test_unknown_adapter_outcome_stays_fenced(self):
        m, k = self.m, self.key
        l = m.claim(self.ticket(), k)
        with patch.object(m.store, "create", side_effect=Unknown):
            self.assertRaises(Unknown, m.upload, k, l, (self.data,))
        m.clock = 181
        self.assertRaises(Closed, m.reconcile, self.ticket("inventory"), k)
        self.assertRaises(Closed, m.dispose, m.current(), "a", "eligible")
        self.assertEqual(m.jobs.value[k].state, "uncertain")

    def test_retry_pool_and_independent_capacity(self):
        m, k = self.m, self.key
        l = self.inspect()
        m.render(k, l)
        m.promote(self.ticket("promote"), k, l)
        for _ in range(12):
            self.assertEqual(m.status(self.ticket(), k), ("ready", None))
        self.assertRaises(Closed, m.status, self.ticket(), k)
        m.clock = 180
        self.assertEqual(m.status(self.ticket(), k), ("ready", None))

    def test_competing_transfer_debits_once(self):
        m, k = self.m, self.key
        l = m.claim(self.ticket(), k)
        b = Barrier(2, timeout=5)

        def send(_):
            b.wait()
            self.assertRaises(Closed, m.upload, k, l, (self.bad,))

        with ThreadPoolExecutor(2) as pool:
            list(pool.map(send, range(2)))
        self.assertEqual(m.processing.state.value["charges"][k, "upload"], ac.FILE.ticks)

    def test_render_adapter_rejection_requires_fresh_claim(self):
        m, k = self.m, self.key
        l = self.inspect()
        with patch.object(m.store, "create", side_effect=Closed):
            self.assertRaises(Closed, m.render, k, l)
        self.assertRaises(Closed, m.render, k, l)
        m.reconcile(self.ticket("inventory"), k)
        fresh = m.claim(self.ticket("inspect"), k)
        m.render(k, fresh)
        m.promote(self.ticket("promote"), k, fresh)
        self.assertEqual(m.jobs.value[k].state, "ready")

    def test_key_rotation_with_spare_capacity(self):
        m = self.m
        m.seed(self.scope, "b")
        self.seed((1, 3), "other-workspace")
        self.seed((4, 2), "other-principal")
        self.seed((4, 3), "independent")
        for _ in range(6):
            self.fail()
        for i, (scope, asset) in enumerate([
                (self.scope, "a"), (self.scope, "b"),
                ((1, 3), "other-workspace"), ((4, 2), "other-principal")]):
            key = (*scope, 40+i)
            ticket = self.ticket("upload", scope, asset)
            self.assertEqual(m.reserve(ticket, key, self.plan), "reserved")
            self.assertRaises(Closed, m.claim, self.ticket("upload", scope, asset), key)
            self.assertEqual(m.jobs.value[key].attempts, 0)
        scope = (4, 3)
        key = (*scope, 50)
        m.reserve(self.ticket("upload", scope, "independent"), key, self.plan)
        for _ in range(2):
            self.fail(key, scope, "independent")
        self.assertRaises(Closed, m.claim, self.ticket("upload", scope, "independent"), key)
        self.assertEqual(m.processing.state.value["totals"][0, "system", None, 0], 3120)

    def test_only_consecutive_failed_image_is_suppressed(self):
        m = self.m
        lease = self.start()
        g = m.jobs.value[self.key].source
        good = m.store.value[g]
        a = replace(good, data=self.bad)
        b = replace(good, data=ac.fixture(64, 64, 33))
        with patch.object(ac, "sha256", wraps=ac.sha256) as digest:
            for image in (a, a, b, a):
                m.store.value[g] = image
                self.assertRaises(Closed, m.quarantine, self.key, lease)
            self.assertEqual(digest.call_count, 3)
        m.store.value[g] = good
        m.quarantine(self.key, lease)
