"""Synthetic regression schedules for E50 through E52. No real evidence."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from decimal import Decimal
from threading import Barrier
import unittest

from terra_foundation.custody_model import Addition, AssetId, Closed, GenerationId, Model


class CanonicalCustody(unittest.TestCase):
    owner = ("X", "W")
    key = (*owner, "event")

    def fixture(self):
        m = Model()
        m.seed(self.owner, "parent")
        m.seed(self.owner, "child", (AssetId("parent"),))
        m.seed(self.owner, "leaf", ("child",))
        m.seed(self.owner, "other")
        for action in ("chunk", "add", "promote"):
            m.grant(self.owner, "session", action, 500)
        return m

    def ticket(self, m, asset="leaf", action="chunk"):
        return m.issue(self.owner, asset, action, "session")

    def test_e50_aliases_and_descendants(self):
        for label, alias in (("parent", AssetId("parent")), (AssetId("parent"), "parent")):
            m = self.fixture()
            old = self.ticket(m)
            m.marker(label, self.key, "withdraw")
            current = m.current()
            self.assertEqual(m.marker(alias, self.key, "withdraw"), self.key)
            self.assertEqual(m.current(), current)
            self.assertTrue(m.denied(alias))
            self.assertRaises(Closed, m.admit, old, 1)
            for asset in ("parent", "child", "leaf"):
                for form in (asset, AssetId(asset)):
                    self.assertRaises(Closed, self.ticket, m, form)
            m.admit(self.ticket(m, "other"), 1)

    def test_e50_foreign_unknown_and_wrong_kind(self):
        m = self.fixture()
        snapshot = m.current()
        for scope in (("Y", "W"), ("X", "V")):
            for form in ("parent", AssetId("parent"), self.owner):
                self.assertRaises(Closed, m.marker, form, (*scope, "event"), "withdraw")
        for bad in ("missing", AssetId("missing"), AssetId(AssetId("parent")),
                    GenerationId("parent"), ("X",), (True, "W"), True, 1.0, []):
            self.assertRaises(Closed, m.marker, bad, self.key, "withdraw")
        self.assertEqual(m.current(), snapshot)
        m.marker(self.owner, self.key, "withdraw")
        self.assertRaises(Closed, self.ticket, m, "other")

    def test_e50_no_alias_duplicates_or_newer_floor_reversal(self):
        m = self.fixture()
        self.assertRaises(Closed, m.seed, self.owner, AssetId("parent"))
        self.assertRaises(Closed, m.seed, self.owner, "x", ("parent", AssetId("parent")))
        m.marker(AssetId("parent"), self.key, "pending")
        m.marker("parent", 2, "withdraw")
        m.resolve(self.key, proven_abort=True)
        self.assertRaises(Closed, self.ticket, m)

    def test_e51_pending_at_each_boundary(self):
        stages = ("eligible", "authorized", "deleting")
        for scope in (self.owner, "leaf", AssetId("child"), "parent"):
            for i, stage in enumerate(stages):
                with self.subTest(scope=scope, stage=stage):
                    m = self.fixture()
                    for previous in stages[:i]:
                        m.dispose(m.current(), "leaf", previous)
                    old = m.current()
                    m.marker(scope, self.key, "pending")
                    current = m.current()
                    for snapshot in (old, current):
                        self.assertRaises(Closed, m.dispose, snapshot, AssetId("leaf"), stage)
                    self.assertEqual(m.current(), current)
                    m.resolve(self.key, proven_abort=True)
                    m.dispose(m.current(), "leaf", stage)

    def claim(self, m):
        for stage in ("eligible", "authorized", "deleting"):
            claim = m.dispose(m.current(), "leaf", stage, operation="remove" if stage == "deleting" else None)
        return claim

    def test_e51_pending_after_claim_or_absence(self):
        for stage in ("absent", "verified"):
            m = self.fixture()
            claim = self.claim(m)
            if stage == "verified":
                m.reconcile_absence(m.current(), claim, confirmed_absent=True)
                m.dispose(m.current(), "leaf", "absent", claim=claim)
            m.marker(AssetId("parent"), self.key, "pending")
            if stage == "absent":
                m.reconcile_absence(m.current(), claim, confirmed_absent=True)
                self.assertEqual(m.confirmations.value[claim.token], claim)
            self.assertRaises(Closed, m.dispose, m.current(), "leaf", stage, claim=claim)
            self.assertNotEqual(m.disposal.value["leaf"], "verified")
            m.resolve(self.key, proven_abort=True)
            m.dispose(m.current(), "leaf", stage, claim=claim)

    def test_e51_pending_hold_and_obsolete_replica(self):
        m = self.fixture()
        claim = self.claim(m)
        m.marker("leaf", self.key, "pending")
        m.mode(m.current(), "migration")
        m.cutover(m.current())
        m.reconcile_absence(m.current(), claim, confirmed_absent=True)
        m.resolve(self.key, proven_abort=True)
        self.assertRaises(Closed, m.dispose, m.current(), "leaf", "absent", claim=claim)
        m.hold(AssetId("leaf"))
        self.assertEqual(m.holds.value["leaf"], "late")
        self.assertRaises(Closed, m.dispose, m.current(), "leaf", "absent", claim=claim)

    def test_e51_concurrent_claim_and_marker(self):
        m = self.fixture()
        for stage in ("eligible", "authorized"):
            m.dispose(m.current(), "leaf", stage)
        snapshot = m.current()
        barrier = Barrier(2, timeout=5)

        def race(worker):
            barrier.wait()
            if worker == 0:
                return m.marker(AssetId("child"), self.key, "pending")
            try:
                return m.dispose(snapshot, "leaf", "deleting")
            except Closed:
                return None

        with ThreadPoolExecutor(2) as pool:
            marker, claim = pool.map(race, (0, 1))
        self.assertEqual(marker, self.key)
        if claim is None:
            self.assertRaises(Closed, m.dispose, m.current(), "leaf", "deleting")
        else:
            m.reconcile_absence(m.current(), claim, confirmed_absent=True)
            self.assertRaises(Closed, m.dispose, m.current(), "leaf", "absent", claim=claim)

    def test_e51_unrelated_pending_does_not_block(self):
        m = self.fixture()
        m.marker("other", self.key, "pending")
        claim = self.claim(m)
        m.reconcile_absence(m.current(), claim, confirmed_absent=True)
        for stage in ("absent", "verified"):
            m.dispose(m.current(), "leaf", stage, claim=claim)

    def test_e52_reject_before_equality_and_preserve_valid_consent(self):
        m = self.fixture()
        terms = Addition(1, 1, 1, 1, ("other",), ("other", "leaf"))
        ticket = self.ticket(m, action="add")
        bad = [replace(terms, revision=v) for v in
               (True, False, 1.0, "1", Decimal(1), None, 0, -1, [], float("nan"))]
        bad += [replace(terms, operation=True), replace(terms, observation=1.0),
                replace(terms, point_fixture=True), replace(terms, old=["other"]),
                replace(terms, new=("other", AssetId("other"), "leaf"))]
        before = m.current()
        for malformed in bad:
            self.assertRaises(Closed, m.confirm_add, ticket, malformed)
        self.assertNotIn(ticket.nonce, m.consents)
        m.confirm_add(ticket, terms)
        for malformed in bad:
            self.assertRaises(Closed, m.admit, ticket, terms=malformed)
            self.assertNotIn(ticket.nonce, m.primary.value["used"])
            self.assertNotIn((*self.owner, 1), m.intents.value)
        self.assertEqual(m.current(), before)
        m.admit(ticket, terms=replace(terms, new=(AssetId("other"), "leaf")))
        fresh = self.ticket(m, action="add")
        current = m.current()
        for malformed in bad:
            self.assertRaises(Closed, m.addition_receipt, fresh, malformed)
        self.assertEqual(m.addition_receipt(fresh, terms), "committed")
        self.assertEqual(m.current(), current)

    def test_e52_credential_and_epoch_aliases(self):
        m = self.fixture()
        ticket = self.ticket(m)
        for fake in (replace(ticket, grant=True), replace(ticket, expiry=500.0)):
            self.assertRaises(Closed, m.admit, fake, 1)
        snap = m.current()
        self.assertRaises(Closed, m.mode, replace(snap, mapping=True), "migration")
        m.admit(ticket, 1)
        m.finish(1, ticket.nonce)
        claim = self.claim(m)
        self.assertRaises(Closed, m.reconcile_absence, m.current(),
                          replace(claim, recovery=True), confirmed_absent=True)

    def test_e52_operation_identity_is_strict_at_effect_boundary(self):
        m = self.fixture()
        version = m.primary.value["bindings"]["leaf"].generation
        key = (*self.owner, 1)
        m.step(key, version, "reserved")
        m.step(key, version, "executing", work=self.ticket(m, action="promote"))
        for database in (False, True):
            snapshot = m.current()
            for alias in (True, 1.0, Decimal(1)):
                self.assertRaises(Closed, m.simulate_write, snapshot,
                                  (*self.owner, alias), database=database)
            self.assertRaises(Closed, m.simulate_write, snapshot, key, database=int(database))
            self.assertEqual(m.current(), snapshot)
            m.simulate_write(snapshot, key, database=database)
            m.step(key, version, "committed" if database else "external")
