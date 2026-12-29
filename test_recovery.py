"""Independent fixture histories. Disposable databases only."""
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import os
import unittest
from unittest.mock import patch
from uuid import uuid4

import test_associations as t

if t.f.f.HAS_DB_DEPS:
    from terra_foundation.recovery import RecoveryGate, Closed, Issuer
    from terra_foundation.custody_model import Unknown


@unittest.skipUnless(t.f.f.HAS_DB_DEPS and os.getenv("TERRA_RUN_DB_TESTS") == "1", "Disposable DB")
class Recovery(unittest.TestCase):
    def setUp(self):
        self.f = f = t.Links()
        self.addCleanup(f.doCleanups)
        self.roles = {k: Issuer(uuid4()) for k in ("fence", "gateway", "outcome", "maintenance")}

        def build():
            roles = {(f.scope, k): v for k, v in self.roles.items()}
            self.foreign = Issuer(uuid4())
            roles[((f.actor, uuid4()), "outcome")] = self.foreign
            return RecoveryGate(f.engine, roles)

        with patch.object(t.a, "Gate", build):
            f.setUp()
        self.g = f.g

    def pending(self, change=None, abort=False):
        f, g = self.f, self.g
        if abort:
            g.journal.lose_reply = True
            hook = patch.object(g, "_abort", return_value=None)
        else:
            hook = patch.object(g, "_acknowledge", side_effect=Unknown)
        with hook, self.assertRaises(Unknown):
            f.submit(change or f.new)
        g.prompts.clear()
        g.applied.clear()
        return next(reversed(g.attempt_log.value))

    def recover(self):
        self.g.mode(self.g.current(), "recovery")

    def proof(self, ident):
        return self.g.attest(ident, self.roles["fence"], "fenced", self.g.current())

    def settle(self, ident, token):
        return self.g.reconcile_effect(ident, self.roles["maintenance"], token)

    def test_e53_positive_abort_only(self):
        g = self.g
        ident = self.pending(abort=True)
        self.recover()
        self.assertRaises(Closed, self.proof, ident)
        self.assertRaises(Closed, g.record_outcome, ident, self.f.actor, "aborted")
        g.record_outcome(ident, self.roles["outcome"], "aborted")
        token = self.proof(ident)
        self.assertRaises(Closed, g.reconcile_effect, ident, self.roles["outcome"], token)
        self.assertEqual(self.settle(ident, token), "aborted")
        key = g.attempt_log.value[ident].key
        self.assertNotIn(key, g.journal.value)
        self.assertIn(key, g.intents.value)

    def test_e53_contradiction(self):
        ident = self.pending()
        self.g.record_outcome(ident, self.roles["outcome"], "aborted")
        self.recover()
        self.assertRaises(Closed, self.settle, ident, self.proof(ident))
        self.assertNotIn(ident, self.g.decisions.value)
        self.assertTrue(self.g.denied(self.f.one.asset))

    def test_e53_missing_commit(self):
        ident = self.pending(abort=True)
        self.g.record_outcome(ident, self.roles["outcome"], "committed")
        self.recover()
        self.assertRaises(Closed, self.settle, ident, self.proof(ident))

    def test_e54_lost_reply(self):
        g = self.g
        ident = self.pending()
        g.record_outcome(ident, self.roles["outcome"], "committed")
        self.recover()
        token = self.proof(ident)
        self.recover()
        self.assertRaises(Closed, self.settle, ident, token)
        token = self.proof(ident)
        g.marker(self.f.one.asset, uuid4(), "withdraw")
        self.assertRaises(Closed, self.settle, ident, token)
        token = self.proof(ident)
        g.decisions.lose_reply = True
        self.assertRaises(Unknown, self.settle, ident, token)
        checkpoint = g.current()
        self.assertEqual(self.settle(ident, token), "committed")
        self.assertEqual(g.current(), checkpoint)
        self.assertTrue(g.denied(self.f.one.asset))

    def test_e54_hold_restored(self):
        f, g = self.f, self.g
        ref = f.submit(f.new)
        ident = self.pending(f.edit(ref, ()))
        old = g.outcomes.snapshot()
        g.record_outcome(ident, self.roles["outcome"], "committed")
        latest = g.outcomes.snapshot()
        self.recover()
        g.outcomes.restart(old)
        self.assertRaises(Closed, self.proof, ident)
        g.outcomes.restart(latest)
        self.assertEqual(self.settle(ident, self.proof(ident)), "committed")
        self.assertIn(f.one.asset, g.holds.value)

    def test_e58_close_once(self):
        f, g = self.f, self.g
        second = f.stage()
        ref = f.submit(replace(f.new, selected=(f.one, second)))
        chunk = f.deliver(ref)
        f.deliver(ref, replace(second, version=2))
        g.cursors.clear()
        self.recover()
        self.assertRaises(Closed, g.finish, f.one.asset, chunk.acknowledgement)
        first, second = g.active.value.values()
        g.clock += 500
        self.assertRaises(Closed, self.settle, first, uuid4())
        self.assertEqual(len(g.active.value), 2)
        token = self.proof(first)
        self.assertRaises(Closed, self.settle, second, token)
        g.active.lose_reply = True
        self.assertRaises(Unknown, self.settle, first, token)
        self.assertEqual(self.settle(first, token), "fenced")
        self.assertEqual(len(g.primary.value["streams"]), 1)
        token = g.attest(second, self.roles["gateway"], "drained", g.current())
        self.assertEqual(self.settle(second, token), "drained")
        self.assertFalse(g.primary.value["streams"])
        self.assertEqual(sum(x.size for x in g.admissions.value.values()), 20)

    def test_e58_stream_continuation(self):
        f, g = self.f, self.g
        item = f.stage(size=48)
        ref = f.submit(replace(f.new, selected=(item,)))
        linked = replace(item, version=2)
        chunk = f.deliver(ref, linked)
        prior = g.active.value[item.asset]
        next_chunk = f.deliver(ref, linked, chunk.acknowledgement)
        self.assertEqual(g.decisions.value[prior], "acknowledged")
        self.assertEqual(g.admissions.value[g.active.value[item.asset]].sequence, 2)
        g.finish(item.asset, next_chunk.acknowledgement)
        self.assertFalse(g.active.value)

    def test_e59_inventory(self):
        f, g = self.f, self.g
        old = g.inventory.snapshot()
        f.stage()
        current = g.inventory.snapshot()
        g.inventory.restart(old)
        self.assertRaises(Closed, g.verify_inventory)
        g.inventory.restart(current)
        image = g.store.snapshot()
        del g.store.value[f.one.generation]
        self.assertRaises(Closed, g.verify_inventory)
        g.store.restart(image)
        g.store.value[f.one.generation] = replace(g.store.value[f.one.generation])
        self.assertRaises(Closed, g.verify_inventory)
        g.store.restart(image)
        checkpoint = g.current()
        for _ in range(2):
            self.assertEqual(g.verify_inventory(), 4)
        self.assertEqual(checkpoint, g.current())

    def test_e53_scoped_proof_and_competing_reconciliation(self):
        g = self.g
        ident = self.pending()
        self.recover()
        issuer = self.roles["outcome"]
        for wrong in (issuer.principal, replace(issuer), self.foreign):
            self.assertRaises(Closed, g.record_outcome, ident, wrong, "committed")
        g.record_outcome(ident, issuer, "committed")
        token = self.proof(ident)
        barrier = Barrier(2, timeout=10)

        def reconcile(_):
            barrier.wait()
            return self.settle(ident, token)

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(list(pool.map(reconcile, range(2))), ["committed"] * 2)
        self.assertEqual(g.decisions.value, {ident: "committed"})
        self.assertEqual(len(g.journal.value), 1)

    def test_e59_release_requires_inventory_and_fresh_approvals(self):
        g = self.g
        self.recover()
        snap = g.current()
        g.approve_release(snap, "privacy", 1)
        g.approve_release(snap, "operations", 2)
        g.inventory.offline = True
        self.assertRaises(Closed, g.release, snap)
        g.inventory.offline = False
        self.assertRaises(Closed, g.release, snap)
        g.approve_release(snap, "privacy", 1)
        g.approve_release(snap, "operations", 2)
        g.release(snap)
        self.assertEqual(g.current().mode, "live")

    def test_e58_lost_admission_reply(self):
        f, g = self.f, self.g
        ref = f.submit(f.new)
        g.admissions.lose_reply = True
        self.assertRaises(Unknown, f.deliver, ref)
        self.assertFalse(g.cursors)
        self.assertRaises(t.auth.Denied, f.deliver, ref)
        ident = g.active.value[f.one.asset]
        self.recover()
        self.assertEqual(self.settle(ident, self.proof(ident)), "fenced")
        self.assertEqual(len(g.admissions.value), 1)
        self.assertFalse(g.active.value)

    def test_e53_conflicting_terminal_reports(self):
        g = self.g
        ident = self.pending()
        issuer = self.roles["outcome"]
        g.record_outcome(ident, issuer, "committed")
        self.recover()
        proof = self.proof(ident)
        self.assertRaises(Closed, g.record_outcome, ident, issuer, "aborted")
        self.assertEqual(g.outcomes.value[ident][1], "committed")
        self.assertEqual(g.disputes.value[ident][1], "aborted")
        self.assertRaises(Closed, self.settle, ident, proof)
        self.assertRaises(Closed, self.proof, ident)
        self.assertTrue(g.denied(self.f.one.asset))

    def test_e59_restoration_cannot_reuse_release_decisions(self):
        g = self.g
        g.hold(self.f.one.asset)
        self.recover()
        snap = g.current()
        image = g.store.snapshot()
        preserved = [c.snapshot() for c in (g.holds, g.decisions, g.processing.state)]
        g.approve_release(snap, "operations", 1)
        g.approve_release(snap, "privacy", 2)
        del g.store.value[self.f.one.generation]
        self.assertRaises(Closed, g.release, snap)
        g.store.restart(image)
        self.assertEqual(g.verify_inventory(), 2)
        self.assertFalse(g.approvals)
        self.assertRaises(Closed, g.release, snap)
        g.approve_release(snap, "operations", 1)
        self.assertRaises(Closed, g.release, snap)
        g.approve_release(snap, "privacy", 1)
        self.assertRaises(Closed, g.release, snap)
        g.approve_release(snap, "privacy", 2)
        g.release(snap)
        self.assertEqual(g.current().mode, "live")
        self.assertEqual(preserved, [c.snapshot() for c in (g.holds, g.decisions, g.processing.state)])

    def test_e59_standalone_inventory_retires_approvals(self):
        g = self.g
        self.recover()
        snap = g.current()
        image = g.store.snapshot()
        for fault in ("missing", "unexpected", "substituted"):
            with self.subTest(fault=fault):
                g.approve_release(snap, "privacy", 1)
                g.approve_release(snap, "operations", 2)
                key = self.f.one.generation
                if fault == "missing":
                    del g.store.value[key]
                elif fault == "unexpected":
                    extra = uuid4()
                    g.store.value[extra] = replace(g.store.value[key], version=extra)
                else:
                    g.store.value[key] = replace(g.store.value[key])
                self.assertRaises(Closed, g.verify_inventory)
                self.assertFalse(g.approvals)
                self.assertRaises(Closed, g.verify_inventory)
                g.store.restart(image)
                self.assertRaises(Closed, g.release, snap)

    def test_e59_no_approval_during_discrepancy(self):
        g = self.g
        self.recover()
        snap = g.current()
        image = g.store.snapshot()
        g.approve_release(snap, "privacy", 1)
        del g.store.value[self.f.one.generation]
        self.assertRaises(Closed, g.approve_release, snap, "operations", 2)
        self.assertFalse(g.approvals)
        g.store.restart(image)
        g.approve_release(snap, "operations", 2)
        self.assertRaises(Closed, g.release, snap)
        g.approve_release(snap, "privacy", 1)
        g.release(snap)
