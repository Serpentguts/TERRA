from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from unittest import TestCase
from uuid import uuid4

from terra_foundation.acquisition import Acquisition, FILE, fixture, inspect, preview, scale
from terra_foundation.custody_model import Closed, Unknown


def select(data):
    return preview(data, warned=True, confirmed=True)


class AcquisitionTests(TestCase):
    def setUp(self):
        self.m = Acquisition()
        self.key = (1, 2, 3)
        self.data = fixture()
        self.plan = select(self.data)
        self.seed("a")

    def seed(self, asset, scope=(1, 2)):
        self.m.seed(scope, asset)
        for action in (*self.m.actions, "promote"):
            self.m.grant(scope, 7, action, 2000)

    def ticket(self, action="upload", asset="a", scope=(1, 2)):
        return self.m.issue(scope, asset, action, 7)

    def start(self):
        self.m.reserve(self.ticket(), self.key, self.plan)
        return self.m.claim(self.ticket(), self.key)

    def stage(self):
        lease = self.start()
        self.m.upload(self.key, lease, (self.data[:2], self.data[2:]))
        self.m.quarantine(self.key, lease)
        return self.m.claim(self.ticket("inspect"), self.key)

    def candidate(self):
        lease = self.stage()
        self.m.render(self.key, lease)
        return lease

    def test_clean_output_lineage_and_no_original_change(self):
        lease = self.candidate()
        m = self.m
        m.promote(self.ticket("promote"), self.key, lease)
        j = m.jobs.value[self.key]
        self.assertEqual(j.lineage.source, j.source)
        self.assertEqual(j.lineage.derivative, j.output)
        self.assertNotEqual(j.source, j.output)
        self.assertEqual(self.data, fixture())
        self.assertEqual(m.store.value[j.output].data, self.data)
        self.assertNotEqual(m.store.value[j.output].custody, m.store.value[j.source].custody)
        self.assertEqual(m.reserve(self.ticket(), self.key, self.plan), "ready")
        self.assertRaises(Closed, m.dispose, m.current(), "a", "eligible")
        self.assertRaises(Closed, m.promote, self.ticket("promote"), self.key, lease)

    def test_strict_inspection(self):
        for bad in [b"GPS", b"EXIF", b"device", b"filename", b"http://", fixture()]:
            self.assertRaises(Closed, select, self.data + bad)
            self.assertRaises(Closed, select, bad + self.data)
        for data in [self.data[:-1], b"JPEG"+self.data[4:], b"SIM1\0\0", bytearray(self.data)]:
            self.assertRaises(Closed, select, data)
        for flags in [(False, True), (True, False), (1, True)]:
            self.assertRaises(Closed, preview, self.data, warned=flags[0], confirmed=flags[1])
        self.assertEqual(inspect(fixture(64, 64)), FILE)
        self.assertRaises(Closed, fixture, 64, 65)

    def test_transfer_bounds_and_wrong_hash(self):
        lease = self.start()
        for chunks in [(self.data[:-1],), (self.data, b"x"),
                       (b"X",)*65, (b"",), [self.data]]:
            self.assertRaises(Closed, self.m.upload, self.key, lease, chunks)
        self.assertRaises(Closed, self.m.upload, self.key, lease, (fixture(shade=9),))
        self.assertFalse(self.m.store.value)
        self.assertRaises(Closed, self.m.upload, self.key, lease, (self.data,))
        self.m.reconcile(self.ticket("inventory"), self.key)
        fresh = self.m.claim(self.ticket(), self.key)
        self.m.upload(self.key, fresh, (self.data,))

    def test_version_substitution_and_ready_corruption(self):
        lease = self.candidate()
        m = self.m
        out = m.jobs.value[self.key].output
        good = m.store.value[out]
        for bad in [replace(good, data=fixture(shade=3)), replace(good, version=uuid4()),
                    replace(good, custody="original"), replace(good, data=good.data+b"GPS")]:
            m.store.value[out] = bad
            self.assertRaises(Closed, m.promote, self.ticket("promote"), self.key, lease)
        m.store.value[out] = good
        m.promote(self.ticket("promote"), self.key, lease)
        m.store.value[out] = replace(good, data=b"")
        self.assertRaises(Closed, m.status, self.ticket(), self.key)
        self.assertRaises(Closed, m.reserve, self.ticket(), self.key, self.plan)

    def test_every_budget_before_reservation(self):
        for group in self.m.limits:
            for field, limit in vars(self.plan.cost).items():
                with self.subTest(group=group, resource=field):
                    self.m.limits[group] = replace(self.plan.cost, **{field: limit-1})
                    self.assertRaises(Closed, self.m.reserve, self.ticket(), self.key, self.plan)
                    self.assertFalse(self.m.intents.value)
                    self.m.limits[group] = self.plan.cost
        self.start()

    def test_race_last_slot(self):
        self.seed("b")
        self.m.limits["system"] = self.plan.cost
        barrier = Barrier(2)
        def run(asset):
            barrier.wait(5)
            try:
                return self.m.reserve(self.ticket(asset=asset), (1, 2, asset), self.plan)
            except Closed:
                return "closed"
        with ThreadPoolExecutor(2) as ex:
            self.assertCountEqual(ex.map(run, ["a", "b"]), ["reserved", "closed"])

    def test_expire_and_refund_once(self):
        m = self.m
        self.seed("b")
        m.limits["workspace"] = self.plan.cost
        late = self.start()
        m.clock = 181
        self.assertRaises(Closed, m.reserve, self.ticket(asset="b"), (1, 2, 4), self.plan)
        m.jobs.lose_reply = True
        self.assertRaises(Unknown, m.reconcile, self.ticket("inventory"), self.key)
        for _ in range(2):
            m.jobs.restart(m.jobs.snapshot())
            m.reconcile(self.ticket("inventory"), self.key)
        self.assertRaises(Closed, m.upload, self.key, late, (self.data,))
        self.assertRaises(Closed, m.reserve, self.ticket(), self.key, self.plan)
        m.reserve(self.ticket(asset="b"), (1, 2, 4), self.plan)

    def test_stale_uploader_residue_and_no_early_refund(self):
        m = self.m
        lease = self.start()
        m.store.lose_reply = True
        self.assertRaises(Unknown, m.upload, self.key, lease, (self.data,))
        m.clock = 10
        m.limits["system"] = self.plan.cost
        self.assertRaises(Closed, m.reconcile, self.ticket("inventory"), self.key)
        m.limits["system"] = scale(FILE, 3)
        m.reconcile(self.ticket("inventory"), self.key)
        current = m.claim(self.ticket(), self.key)
        self.assertRaises(Closed, m.quarantine, self.key, lease)
        m.upload(self.key, current, (self.data,))
        self.assertEqual(len(m.store.value), 2)
        self.assertEqual(len(m.orphans.value), 1)
        self.assertNotIn(m.jobs.value[self.key].source, m.orphans.value)

    def test_late_inspector_and_hold(self):
        m = self.m
        old = self.candidate()
        m.clock = 10
        m.reconcile(self.ticket("inventory"), self.key)
        new = m.claim(self.ticket("inspect"), self.key)
        m.render(self.key, new)
        self.assertRaises(Closed, m.promote, self.ticket("promote"), self.key, old)
        m.hold("a")
        m.clock = 190
        self.assertRaises(Closed, m.reconcile, self.ticket("inventory"), self.key)
        self.assertEqual(len(m.store.value), 3)

    def test_lost_responses_and_store_restart(self):
        m = self.m
        m.jobs.lose_reply = True
        self.assertRaises(Unknown, m.reserve, self.ticket(), self.key, self.plan)
        self.assertEqual(m.reserve(self.ticket(), self.key, self.plan), "reserved")
        m.jobs.lose_reply = True
        self.assertRaises(Unknown, m.claim, self.ticket(), self.key)
        state, lease = m.status(self.ticket(), self.key)
        self.assertEqual(state, "uploading")
        m.store.lose_reply = True
        self.assertRaises(Unknown, m.upload, self.key, lease, (self.data,))
        m.store.restart(m.store.snapshot())
        self.assertEqual(m.status(self.ticket(), self.key)[0], "written")
        self.assertRaises(Closed, m.upload, self.key, lease, (self.data,))
        m.quarantine(self.key, lease)
        lease = m.claim(self.ticket("inspect"), self.key)
        m.render(self.key, lease)
        m.jobs.lose_reply = True
        self.assertRaises(Unknown, m.promote, self.ticket("promote"), self.key, lease)
        self.assertEqual(m.status(self.ticket(), self.key), ("ready", None))
        self.assertEqual(len(m.store.value), 2)

    def test_revoke_inspector_before_promotion(self):
        lease = self.candidate()
        self.m.grant((1, 2), 7, "inspect", 0)
        self.assertRaises(Closed, self.m.promote, self.ticket("promote"), self.key, lease)
        self.assertEqual(self.m.jobs.value[self.key].state, "candidate")

    def test_revoke_after_promotion(self):
        lease = self.candidate()
        self.m.promote(self.ticket("promote"), self.key, lease)
        old = self.ticket()
        self.m.grant((1, 2), 7, "upload", 0)
        self.assertRaises(Closed, self.m.status, old, self.key)

    def test_pending_and_recovery(self):
        for mode in ("migration", "recovery", "marker"):
            self.setUp()
            lease = self.candidate()
            work = self.ticket("promote")
            if mode == "marker":
                self.m.marker("a", 17, "pending")
            else:
                self.m.mode(self.m.current(), mode)
            self.assertRaises(Closed, self.m.promote, work, self.key, lease)
            self.assertRaises(Closed, self.ticket, "promote")

    def test_outage_rollback_and_expiration(self):
        m = self.m
        old = m.store.snapshot()
        lease = self.candidate()
        work = self.ticket("promote")
        for cell in (m.store, m.witness, m.jobs, m.policy, m.orphans):
            cell.offline = True
            self.assertRaises(Closed, m.promote, work, self.key, lease)
            cell.offline = False
        m.clock = m.jobs.value[self.key].until
        self.assertRaises(Closed, m.promote, work, self.key, lease)
        m.store.restart(old)
        self.assertRaises(Closed, m.current)

    def test_operation_identity(self):
        m = self.m
        for plan in (replace(self.plan, cost=replace(self.plan.cost, slots=True)),
                     replace(self.plan, digest=None)):
            self.assertRaises(Closed, m.reserve, self.ticket(), self.key, plan)
        self.assertRaises(Closed, m.reserve, self.ticket(), (True, 2, 3), self.plan)
        self.assertRaises(Closed, m.admit, self.ticket())
        self.start()
        self.assertRaises(Closed, m.reserve, self.ticket(), self.key, select(fixture(shade=2)))
        self.assertRaises(Closed, m.marker, "a", self.key, "withdraw")

    def test_scope_isolation_and_no_dedup(self):
        m = self.m
        for i, scope in enumerate(((1, 2), (1, 4), (3, 2), (3, 4))):
            asset = str(i)
            self.seed(asset, scope)
            key = (*scope, 10)
            ticket = lambda: self.ticket("upload", asset, scope)
            self.assertRaises(Closed, m.status, ticket(), self.key)
            data = fixture(shade=i % 2)
            m.reserve(ticket(), key, select(data))
            lease = m.claim(ticket(), key)
            m.upload(key, lease, (data,))
            m.quarantine(key, lease)
        self.assertEqual(len(m.store.value), 4)
        self.assertTrue(all(j.plan.cost == self.plan.cost for j in m.jobs.value.values()))

    def test_six_interrupted_views_preserve_local_bytes(self):
        m = self.m
        originals = tuple(fixture(64, 64, i) for i in range(6))
        for i, data in enumerate(originals):
            self.seed(i)
            key = (1, 2, i)
            work = lambda: self.ticket("upload", i)
            plan = select(data)
            m.reserve(work(), key, plan)
            lease = m.claim(work(), key)
            if i == 5:
                self.assertRaises(Closed, m.upload, key, lease, (data[:-1],))
            m.upload(key, lease, (data,))
            for _ in range(2):
                m.jobs.restart(m.jobs.snapshot())
                self.assertEqual(m.status(work(), key), ("written", lease))
            m.quarantine(key, lease)
        self.assertEqual(originals, tuple(fixture(64, 64, i) for i in range(6)))
        self.assertEqual(len(m.store.value), 6)
        self.assertFalse(m.primary.value["additions"])
        self.assertRaises(Closed, m.reserve, self.ticket(), (1, 2, 7), self.plan)

    def test_inventory_gap_never_grants_capacity(self):
        lease = self.start()
        m = self.m
        m.upload(self.key, lease, (self.data,))
        version, obj = m.store.value.popitem()
        m.clock = 200
        self.assertRaises(Closed, m.reconcile, self.ticket("inventory"), self.key)
        m.store.value[version] = obj
        m.store.value[uuid4()] = obj
        self.assertRaises(Closed, m.reconcile, self.ticket("inventory"), self.key)
        self.assertEqual(m.jobs.value[self.key].state, "written")

    def test_interrupted_render_late_lease_and_deadline(self):
        m = self.m
        lease = self.stage()
        m.store.lose_reply = True
        self.assertRaises(Unknown, m.render, self.key, lease)
        self.assertEqual(m.status(self.ticket(), self.key), ("candidate", None))
        self.assertEqual(m.status(self.ticket("inspect"), self.key), ("candidate", lease))
        m.clock = 180
        self.assertRaises(Closed, m.promote, self.ticket("promote"), self.key, lease)
        m.reconcile(self.ticket("inventory"), self.key)
        self.assertEqual(len(m.orphans.value), 2)
        self.assertEqual(set(m.orphans.value), set(m.store.value))
        self.assertRaises(Closed, m.dispose, m.current(), "a", "eligible")

    def test_lease_bound_to_owner_and_key(self):
        m = self.m
        self.seed("foreign", (1, 4))
        lease = self.candidate()
        self.assertRaises(Closed, m.promote, self.ticket("promote", "foreign", (1, 4)),
                          self.key, lease)
        self.assertRaises(Closed, m.promote, self.ticket("promote"), self.key, uuid4())
        m.promote(self.ticket("promote"), self.key, lease)

    def test_inspection_retry_limit(self):
        m = self.m
        lease = self.stage()
        for _ in range(4):
            m.clock += 10
            m.reconcile(self.ticket("inventory"), self.key)
            lease = m.claim(self.ticket("inspect"), self.key)
        m.clock += 10
        m.reconcile(self.ticket("inventory"), self.key)
        self.assertRaises(Closed, m.render, self.key, lease)
        self.assertRaises(Closed, m.claim, self.ticket("inspect"), self.key)
        self.assertEqual(len(m.orphans.value), 1)

    def test_new_permission_cannot_adopt_old_reservation(self):
        for event in ("recovery", "migration", "rotate"):
            with self.subTest(event=event):
                self.setUp()
                m = self.m
                m.reserve(self.ticket(), self.key, self.plan)
                if event == "recovery":
                    m.mode(m.current(), event)
                    m.approve_release(m.current(), "privacy", 1)
                    m.approve_release(m.current(), "operations", 2)
                    m.release(m.current())
                    m.grant((1, 2), 7, "upload", 2000)
                elif event == "migration":
                    m.mode(m.current(), event)
                    m.cutover(m.current())
                else:
                    m.grant((1, 2), 7, "upload", 2000)
                self.assertRaises(Closed, m.claim, self.ticket(), self.key)
                self.assertFalse(m.store.value)

    def test_grant_expires_during_independent_inspection(self):
        self.m.grant((1, 2), 7, "upload", 1)
        lease = self.candidate()
        self.m.clock = 1
        self.assertRaises(Closed, self.m.promote, self.ticket("promote"), self.key, lease)
        self.m.reconcile(self.ticket("inventory"), self.key)
        self.assertEqual(len(self.m.orphans.value), 2)
