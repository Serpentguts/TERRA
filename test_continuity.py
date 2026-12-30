"""Synthetic continuity tests on migrated disposable PostgreSQL only."""
from dataclasses import replace
import os
import unittest
from unittest.mock import patch
from uuid import uuid4

import test_associations as t

if t.f.f.HAS_DB_DEPS:
    from terra_foundation.continuity import ContinuityGate
    from terra_foundation.custody_model import Closed, Unknown
    from terra_foundation.recovery import Issuer


@unittest.skipUnless(t.f.f.HAS_DB_DEPS and os.getenv("TERRA_RUN_DB_TESTS") == "1", "Disposable DB")
class Continuity(unittest.TestCase):
    def setUp(self):
        self.f = f = t.Links()
        self.addCleanup(f.doCleanups)
        self.roles = {k: Issuer(uuid4()) for k in ("fence", "gateway", "outcome", "maintenance",
                                                   "copy", "inspect", "privacy", "operations")}

        def build():
            return ContinuityGate(f.engine, f.scope, self.roles)

        with patch.object(t.a, "Gate", build):
            f.setUp()
        self.g = f.g
        self.other = f.stage(size=48)
        self.link = replace(self.other, version=2)
        self.ref = f.submit(replace(f.new, selected=(f.one, self.other)))
        self.g.seal(self.g.current(), self.roles["copy"])
        self.origin = self.g.serving.value
        self.version = f.one.generation
        self.size = self.g.charged()
        self.batch = sum(len(self.g.store.value[j.output].data)
                         for j in self.g.jobs.value.values())

    def start(self):
        self.g.mode(self.g.current(), "migration")
        return self.g.stage_copy(self.g.current(), self.roles["copy"])

    def permit(self, target):
        return self.g.approve_map(self.g.current(), self.roles["inspect"], target)

    def publish(self, target):
        token = self.permit(target)
        self.g.cutover(self.g.current(), self.roles["copy"], token)

    def recover(self):
        self.g.mode(self.g.current(), "recovery")

    def sign(self, role):
        self.g.approve_release(self.g.current(), role, self.roles[role])

    def release(self):
        self.sign("privacy")
        self.sign("operations")
        self.g.release(self.g.current())

    def repair(self, target, source):
        g = self.g
        token = g.approve_repair(g.current(), self.roles["inspect"], target, source, self.version)
        g.repair(g.current(), self.roles["maintenance"], token)

    def test_relocation_and_return(self):
        g, f = self.g, self.f
        prior = g.current()
        job = g.jobs.snapshot()
        receipt = f.store.lookup(f.request, f.create.operation)
        old = g.issue(f.scope, f.one.asset, "inventory", f.request.context)
        target = self.start()
        self.assertEqual(g.charged(), self.size + self.batch)
        self.publish(target)
        self.assertEqual(g.current().mapping, prior.mapping+1)
        self.assertEqual(g.serving.value, target)
        self.assertEqual(g.jobs.snapshot(), job)
        self.assertRaises(Closed, g.reconcile, old, next(iter(g.jobs.value)))
        self.assertEqual(receipt, f.store.lookup(f.request, f.create.operation))
        chunk = f.deliver(self.ref)
        self.assertTrue(chunk.last)
        g.finish(f.one.asset, chunk.acknowledgement)
        g.mode(g.current(), "migration")
        self.publish(self.origin)
        self.assertEqual(g.charged(), self.size + self.batch)
        self.assertEqual(g.current().mapping, prior.mapping+2)
        self.assertEqual(g.serving.value, self.origin)

    def test_restrictions_and_holds_follow_map(self):
        g, f = self.g, self.f
        target = self.start()
        permit = self.permit(target)
        g.marker(f.one.asset, uuid4(), "withdraw")
        g.hold(f.one.asset)
        self.assertRaises(Closed, g.cutover, g.current(), self.roles["copy"], permit)
        g.pool.restart(g.pool.snapshot())
        self.publish(target)
        self.assertTrue(g.denied(f.one.asset))
        self.assertIn(f.one.asset, g.holds.value)
        self.assertRaises(t.auth.Denied, f.deliver, self.ref)
        self.assertTrue(f.deliver(self.ref, self.link).data)

    def test_e59_index_rollback_and_repair(self):
        g, f = self.g, self.f
        target = self.start()
        self.publish(target)
        g.marker(f.one.asset, uuid4(), "withdraw")
        g.hold(f.one.asset)
        prior = g.current()
        g.inventory.restart((uuid4(), {}))
        self.assertRaises(Closed, g.current)
        self.assertRaises(Closed, g.restore_index, Issuer(uuid4()))
        g.restore_index(self.roles["maintenance"])
        self.assertGreater(g.current().recovery, prior.recovery)
        g.restore_index(self.roles["maintenance"])
        del g.store.value[self.version]
        self.assertRaises(Closed, g.verify_inventory)
        self.assertRaises(Closed, self.sign, "privacy")
        self.assertEqual(g.charged(), self.size + self.batch)
        self.repair(target, self.origin)
        self.assertEqual(g.verify_inventory(), 4)
        self.assertEqual(g.verify_inventory(), 4)
        self.release()
        self.assertIn(f.one.asset, g.holds.value)
        self.assertTrue(g.denied(f.one.asset))
        self.assertEqual(g.charged(), self.size + self.batch)

    def test_e59_incomplete_or_corrupt_target(self):
        g = self.g
        target = self.start()
        ticket = self.permit(target)
        obj = g.pool.value[target].pop(self.version)
        self.assertRaises(Closed, g.cutover, g.current(), self.roles["copy"], ticket)
        g.pool.value[target][self.version] = replace(obj, data=b"bad")
        self.assertRaises(Closed, self.permit, target)
        self.recover()
        self.repair(target, self.origin)
        self.release()
        g.mode(g.current(), "migration")
        self.publish(target)
        self.assertEqual(g.charged(), self.size + self.batch)

    def test_e60_recovery_supersedes_migration(self):
        g = self.g
        target = self.start()
        token = self.permit(target)
        before = g.current()
        self.recover()
        self.assertRaises(Closed, g.cutover, before, self.roles["copy"], token)
        self.sign("privacy")
        g.marker(self.f.one.asset, uuid4(), "withdraw")
        self.sign("operations")
        g.witness.offline = True
        self.assertRaises(Closed, self.sign, "privacy")
        g.witness.offline = False
        self.sign("privacy")
        self.assertRaises(Closed, g.release, g.current())
        self.sign("operations")
        snap = g.current()
        g.release(snap)
        self.assertRaises(Closed, g.release, snap)
        self.assertEqual(g.current().mapping, before.mapping)
        self.assertTrue(g.denied(self.f.one.asset))
        self.assertEqual(g.serving.value, self.origin)
        self.assertEqual(g.charged(), self.size + self.batch)

    def terminal(self, ident, status="fenced"):
        g = self.g
        actor = self.roles["fence" if status == "fenced" else "gateway"]
        g.terminal(g.current(), actor, ident, status)
        return g.attest(ident, actor, status, g.current())

    def settle(self, ident, proof):
        return self.g.reconcile_effect(ident, self.roles["maintenance"], proof)

    def test_e58_both_slots_and_sender_restart(self):
        g, f = self.g, self.f
        old = g.sender
        first = f.deliver(self.ref)
        second = f.deliver(self.ref, self.link)
        one, two = g.active.value.values()
        self.assertEqual(g.sender_current(old, two), 1024)
        total = len(first.data) + len(second.data)
        self.assertRaises(Closed, g.mode, g.current(), "migration")
        old.offline = True
        g.restart_sender()
        old.offline = False
        self.assertRaises(Closed, g.sender_current, old, two)
        self.assertRaises(Closed, g.finish, self.version, first.acknowledgement)
        self.assertRaises(Closed, g.finish, f.one.asset, first.acknowledgement)
        self.assertRaises(t.auth.Denied, f.deliver, self.ref, self.link, second.acknowledgement)
        self.recover()
        g.clock += 900
        self.assertRaises(Closed, g.attest, one, self.roles["fence"], "fenced", g.current())
        self.assertEqual(len(g.active.value), 2)
        proof = self.terminal(one)
        self.assertRaises(Closed, self.settle, two, proof)
        g.active.lose_reply = True
        self.assertRaises(Unknown, self.settle, one, proof)
        g.channel.restart(g.channel.snapshot())
        self.assertEqual(self.settle(one, proof), "fenced")
        self.assertEqual(len(g.primary.value["streams"]), 1)
        proof = self.terminal(two, "drained")
        self.assertEqual(self.settle(two, proof), "drained")
        self.assertEqual(self.settle(two, proof), "drained")
        self.assertFalse(g.active.value)
        self.assertEqual(sum(a.size for a in g.admissions.value.values()), total)
        self.release()
        self.assertRaises(Closed, g.sender_current, old, two)
        self.assertRaises(t.auth.Denied, f.deliver, self.ref)
        g.grant(f.scope, f.request.context, "deliver", 2000)
        self.assertTrue(f.deliver(self.ref).last)

    def test_repair_stream_ordering_and_stale_proof(self):
        g, f = self.g, self.f
        target = self.start()
        self.publish(target)
        f.deliver(self.ref)
        ident = g.active.value[f.one.asset]
        g.restart_sender()
        self.recover()
        del g.store.value[self.version]
        self.assertRaises(Closed, self.repair, target, self.origin)
        proof = self.terminal(ident)
        self.assertRaises(Closed, self.settle, ident, proof)
        self.repair(target, self.origin)
        self.assertRaises(Closed, self.settle, ident, proof)
        self.assertEqual(self.settle(ident, self.terminal(ident)), "fenced")
        self.release()

    def test_repair_wrong_role_and_lost_reply(self):
        g = self.g
        target = self.start()
        self.recover()
        g.hold(self.f.one.asset)
        del g.pool.value[target][self.version]
        def permit():
            return g.approve_repair(g.current(), self.roles["inspect"], target,
                                    self.origin, self.version)
        token = permit()
        self.assertRaises(Closed, g.repair, g.current(), self.roles["copy"], token)
        g.marker(self.f.one.asset, uuid4(), "withdraw")
        self.assertRaises(Closed, g.repair, g.current(), self.roles["maintenance"], token)
        token = permit()
        g.history.lose_reply = True
        self.assertRaises(Unknown, g.repair, g.current(), self.roles["maintenance"], token)
        self.assertRaises(Closed, g.repair, g.current(), self.roles["maintenance"], token)
        self.assertEqual(sum(x[0] == "repair" for x in g.history.value), 1)
        self.assertEqual(g.charged(), self.size + self.batch)
        self.assertTrue(g.denied(self.f.one.asset))
        self.assertIn(self.f.one.asset, g.holds.value)

    def test_double_loss_no_fabrication(self):
        g = self.g
        target = self.start()
        self.recover()
        del g.pool.value[target][self.version]
        del g.store.value[self.version]
        self.assertRaises(Closed, self.repair, self.origin, target)
        self.assertRaises(Closed, self.sign, "operations")
        self.assertEqual(g.charged(), self.size + self.batch)

    def test_stale_authority_not_restored_from_inventory(self):
        g = self.g
        policy = g.policy.snapshot()
        g.marker(self.f.one.asset, uuid4(), "withdraw")
        latest = g.policy.snapshot()
        g.policy.restart(policy)
        g.inventory.restart((uuid4(), {}))
        self.assertRaises(Closed, g.restore_index, self.roles["maintenance"])
        g.policy.restart(latest)
        g.witness.offline = True
        self.assertRaises(Closed, g.restore_index, self.roles["maintenance"])
        g.witness.offline = False
        g.restore_index(self.roles["maintenance"])
        self.assertTrue(g.denied(self.f.one.asset))
        self.assertEqual(g.verify_inventory(), 4)

    def test_private_copies_bounded_after_response_loss(self):
        g = self.g
        g.mode(g.current(), "migration")
        snap = g.current()
        g.pool.lose_reply = True
        self.assertRaises(Unknown, g.stage_copy, snap, self.roles["copy"])
        self.assertRaises(Closed, g.stage_copy, snap, self.roles["copy"])
        self.assertEqual(g.charged(), self.size + self.batch)
        target = next(iter(g.pool.value))
        self.assertEqual(g.stage_copy(g.current(), self.roles["copy"]), target)
        token = self.permit(target)
        g.replica.lose_reply = True
        self.assertRaises(Unknown, g.cutover, g.current(), self.roles["copy"], token)
        self.assertEqual(g.current().mapping, snap.mapping+1)
        self.assertRaises(Closed, g.cutover, g.current(), self.roles["copy"], token)
        self.publish(self.start())
        g.mode(g.current(), "migration")
        self.assertRaises(Closed, g.stage_copy, g.current(), self.roles["copy"])
        self.assertEqual(g.charged(), self.size + 2*self.batch)

    def test_corruption_retires_signoff(self):
        g = self.g
        target = self.start()
        self.recover()
        self.sign("operations")
        self.sign("privacy")
        exact = g.pool.snapshot()
        del g.pool.value[target][self.version]
        self.assertRaises(Closed, g.release, g.current())
        g.pool.restart(exact)
        self.assertRaises(Closed, g.release, g.current())
        self.assertRaises(Closed, g.approve_release, g.current(), "privacy",
                          Issuer(self.roles["privacy"].principal))
        self.release()

    def test_e60_closed_sender_and_ordered_restriction(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        f, g = self.f, self.g
        f.deliver(self.ref)
        ident = g.active.value[f.one.asset]
        sender = g.sender
        g.restart_sender()
        self.assertRaises(t.auth.Denied, f.deliver, self.ref, self.link)
        self.recover()
        self.settle(ident, self.terminal(ident))
        self.release()
        target = self.start()
        snap = g.current()
        token = self.permit(target)
        ready = Event()

        def publish():
            ready.set()
            g.cutover(snap, self.roles["copy"], token)

        with ThreadPoolExecutor(1) as executor:
            with g.lock:
                future = executor.submit(publish)
                self.assertTrue(ready.wait(5))
                self.recover()
            self.assertRaises(Closed, future.result)
        self.sign("operations")
        g.marker(f.one.asset, uuid4(), "withdraw")
        release_snap = g.current()
        g.witness.offline = True
        self.assertRaises(Closed, g.release, release_snap)
        self.assertRaises(Closed, g.current)
        g.witness.offline = False
        g.verify_inventory()
        g.verify_inventory()
        self.sign("privacy")
        self.assertRaises(Closed, g.release, g.current())
        self.sign("operations")
        g.release(g.current())
        self.assertRaises(Closed, g.sender_current, sender, ident)
        self.assertTrue(g.denied(f.one.asset))
        self.assertEqual(g.current().mapping, snap.mapping)
        self.assertEqual(g.decisions.value[ident], "fenced")

    def test_pending_policy_blocks_publication(self):
        g = self.g
        target = self.start()
        g.marker(self.other.asset, uuid4(), "pending")
        token = self.permit(target)
        self.assertRaises(Closed, g.cutover, g.current(), self.roles["copy"], token)
        self.assertEqual(g.serving.value, self.origin)
        self.assertRaises(Closed, g.cutover, g.current())

    def test_prior_grant_not_revived(self):
        g = self.g
        target = self.start()
        self.recover()
        self.release()
        self.assertRaises(t.auth.Denied, self.f.deliver, self.ref)
        self.assertIn(target, g.pool.value)
        self.assertEqual(g.charged(), self.size + self.batch)

    def test_no_quarantine_relocation_or_repair(self):
        g = self.g
        raw = {j.source for j in g.jobs.value.values()}
        outputs = {j.output for j in g.jobs.value.values()}
        self.assertEqual(raw, set(g.allocations.value[g.quarantine_id]))
        target = self.start()
        self.assertEqual(outputs, set(g.pool.value[target]))
        self.publish(target)
        self.assertEqual(outputs, set(g.pool.value[self.origin]))
        self.assertEqual(raw | outputs, set(g.store.value))
        self.assertEqual(g.charged(), self.size + self.batch)
        self.recover()
        self.assertRaises(Closed, g.approve_repair, g.current(), self.roles["inspect"],
                          g.quarantine_id, target, next(iter(raw)))
        self.assertRaises(Closed, g.approve_repair, g.current(), self.roles["inspect"],
                          target, self.origin, next(iter(raw)))

    def _reserve_symbolic(self):
        g = self.g
        asset = uuid4()
        key = (*g.scope, uuid4())
        version = g.seed(g.scope, asset)
        g.grant(g.scope, "session", "promote", g.clock + 1000)
        g.step(key, version, "reserved")
        return key, version, g.issue(g.scope, asset, "promote", "session")

    def _exercise_checkpoint(self, interrupt):
        g = self.g
        key, version, work = self._reserve_symbolic()

        def transition(cell, fn, *args, **kwargs):
            if interrupt:
                cell.lose_reply = True
                self.assertRaises(Unknown, fn, *args, **kwargs)
            else:
                fn(*args, **kwargs)

        transition(g.registry, g.step, key, version, "executing", work=work)
        attempt = g.attempts[key]
        self.assertEqual(attempt.checkpoint, g.current())
        self.assertEqual(attempt.work, work)
        g.step(key, version, "executing", work=work)
        self.assertEqual(g.current(), attempt.checkpoint)
        transition(g.objects, g.simulate_write, g.current(), key)
        self.assertEqual(g.attempts[key].checkpoint, g.current())
        self.assertRaises(Closed, g.simulate_write, g.current(), key)
        transition(g.registry, g.step, key, version, "external")
        g.step(key, version, "external")
        self.assertEqual(g.attempts[key].checkpoint, g.current())
        transition(g.primary, g.simulate_write, g.current(), key, database=True)
        self.assertRaises(Closed, g.simulate_write, g.current(), key, database=True)
        for state in ("committed", "reconciled"):
            g.step(key, version, state)
            g.step(key, version, state)
        self.assertEqual(g.registry.value[key], ("reconciled", version))
        self.assertEqual(g.primary.value["receipts"][key], version)
        self.assertEqual([v for v, k in g.objects.value.items() if k == key], [version])
        self.assertEqual(g.charged(), self.size)

    def test_checkpoint_normal(self):
        self._exercise_checkpoint(False)

    def test_checkpoint_interrupted(self):
        self._exercise_checkpoint(True)

    def test_checkpoint_retry_cannot_refresh_authority(self):
        g = self.g
        key, version, work = self._reserve_symbolic()
        g.step(key, version, "executing", work=work)
        prior = g.current()
        g.marker(work.asset, uuid4(), "withdraw")
        g.step(key, version, "executing", work=work)
        self.assertEqual(g.attempts[key].checkpoint, prior)
        for snap in (prior, g.current()):
            self.assertRaises(Closed, g.simulate_write, snap, key)
        self.assertNotIn(version, g.objects.value)
        self.assertNotIn(key, g.primary.value["receipts"])
