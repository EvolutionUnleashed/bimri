"""Legacy conflicts must survive an unchanged hot-to-cold move, even on retry."""

import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

if __package__:
    from . import test_v523_patch as fixture
else:
    import test_v523_patch as fixture


class LegacyResolutionTest(unittest.TestCase):
    key = "fixture.concurrent"
    cid = "C000001"
    pid = "R000005-Q001"
    choices = ("dismiss", "current", pid)

    @classmethod
    def setUpClass(cls):
        workspace = tempfile.TemporaryDirectory(prefix="bimri-v524-")
        cls.addClassCleanup(workspace.cleanup)
        cls.seed = Path(workspace.name) / "seed"
        cls.engine = fixture.load_engine("legacy_resolution")
        store = fixture.V523PatchTest()
        store.root = cls.seed
        shutil.copytree(fixture.REPOSITORY / "tests/fixtures/v5.0.2-populated", cls.seed)
        store.cli("install", "--target", cls.seed, "--quiescent")
        store.cli("sync", "--run", "R000011")
        cls.hot = store.key_token(cls.key)
        decision = store.bdir() / "decisions" / (cls.pid + ".json")
        cls.snapshot = json.loads(decision.read_bytes())["revision"]
        cls.head = cls.cool(store, "pressure")
        cls.cold = store.key_token(cls.key)

    @classmethod
    def cool(cls, store, label):
        # One genuine pressure save suffices with a smaller byte budget.
        state = store.state()
        ceiling = state["hot_max_bytes"]
        state["hot_max_bytes"] = (store.root / "bimri.md").stat().st_size + 32
        cls.engine.atomic_write_json(store.bdir() / "state.json", state)
        store.save(label, "sample." + label, "P" * 445, new_subject=True,
                   extra=["--importance", "5"], check=True)
        state = store.state()
        state["hot_max_bytes"] = ceiling
        cls.engine.atomic_write_json(store.bdir() / "state.json", state)
        store.cli("doctor", "--live")
        return state["head_revision"]

    def fresh(self, label):
        self.store = fixture.V523PatchTest()
        self.store.root = self.seed.parent / label
        shutil.copytree(self.seed, self.store.root)
        self.cli = self.store.cli
        self.bdir = self.store.bdir()
        self.record = self.bdir / "resolutions" / (self.cid + ".json")
        self.marker = self.bdir / "audit-transition.json"
        self.assertIn(":hot:", self.hot)
        self.assertIn(":cold:", self.cold)
        self.assertEqual(self.cold.split(":")[2], self.hot.split(":")[2])
        self.assertLess(self.snapshot, self.head)

    def choice(self, name):
        args = ["resolve", self.cid, "--choose", name, "--human-approved"]
        if name == "current":
            args.extend(["--observed", self.cold])
        return args

    def assert_complete(self, choice):
        self.assertFalse(self.marker.exists())
        data = self.record.read_bytes()
        record = json.loads(data)
        self.assertEqual((record["status"], record["choice"]), ("resolved", choice))
        self.assertEqual(record["revision_before"], self.snapshot)
        expected = self.head + int(choice == self.pid)
        self.assertEqual(record["revision_after"], expected)
        self.assertEqual(self.store.state()["head_revision"], expected)
        if choice == "current":
            self.assertEqual(record["kept_hash"], self.cold.split(":")[2])
        for path in ("conflicts/" + self.cid + ".json", "proposals/" + self.pid + ".json"):
            self.assertEqual((self.bdir / path).read_bytes(),
                             (self.seed / ".bimri" / path).read_bytes())
        _, saved = self.store.save("after", "other.key", "Independent.",
                                   new_subject=True, check=True)
        self.assertEqual(saved["result"], "accepted")
        self.cli(*self.choice(choice))
        self.assertEqual(self.record.read_bytes(), data)
        self.assertEqual(self.store.state()["head_revision"], expected + 1)
        entry = self.store.get_json(self.key)[1]["matches"][0]
        if choice == self.pid:
            self.assertEqual((entry["text"], entry["source"], entry["trust"]),
                             ("Second concurrent value.", "agent", "confirmed"))
        else:
            self.assertEqual(entry["token"].split(":", 1)[1], self.cold.split(":", 1)[1])
        self.assertIn("PASSED", self.cli("doctor", "--live").stdout)

    def test_unchanged_cold_legacy_conflict(self):
        for choice in self.choices:
            with self.subTest(choice=choice):
                self.fresh("direct-" + choice)
                self.cli(*self.choice(choice))
                self.assert_complete(choice)

    def test_update_does_not_blame_earlier_cold_choice_for_later_damage(self):
        self.fresh("later-damage")
        self.cli(*self.choice("current"))
        before = set((self.bdir / "proposals").glob("*.json"))
        self.store.save("after", "sample.after", "After.", new_subject=True, check=True)
        later, = set((self.bdir / "proposals").glob("*.json")) - before
        damaged = json.loads(later.read_bytes())
        damaged["base_hash"] = "1" * 64
        later.write_text(json.dumps(damaged), encoding="utf-8")
        engine = self.engine
        paths = engine.Paths(self.store.root)
        version = self.store.state()["bimri_version"]
        with engine.existing_store_lock(paths):
            ordinary = engine.read_only_store_audit(paths, accepted_versions={version})
            cached = engine._update_audit(paths, version)
            self.assertIsNone(paths.diagnostic_read_cache)
        self.assertTrue(ordinary[1])
        self.assertIn(later.stem, str(ordinary[1]))
        self.assertNotIn(self.cid, str(ordinary[1]))
        self.assertEqual(cached, ordinary)

    def test_installer_audits_are_independent_across_writes_and_activation(self):
        engine = self.engine
        target = self.seed.parent / "upgrade"
        shutil.copytree(fixture.REPOSITORY / "tests/fixtures/v5.0.2-populated", target)
        audit = engine.read_only_store_audit
        manifest = engine.protected_store_manifest
        versions, caches, targets = [], [], []

        def inspect_pass(paths, accepted_versions):
            targets.append(paths)
            versions.append(accepted_versions)
            self.assertEqual(paths.diagnostic_read_cache, {})
            self.assertFalse(any(paths.diagnostic_read_cache is c for c in caches))
            caches.append(paths.diagnostic_read_cache)
            return audit(paths, accepted_versions=accepted_versions)

        def inspect_manifest(paths):
            self.assertIsNone(paths.diagnostic_read_cache)
            return manifest(paths)

        with mock.patch.object(engine, "read_only_store_audit", inspect_pass), \
                mock.patch.object(engine, "protected_store_manifest", inspect_manifest), \
                contextlib.redirect_stdout(io.StringIO()):
            for _ in range(2):
                engine.cmd_install(engine.Paths(fixture.REPOSITORY), target, quiescent=True)
                self.assertIsNone(targets[-1].diagnostic_read_cache)
        self.assertEqual(versions, [{"5.0.2"}] * 2 + [{"5.1.0"}] * 3)

    def test_failed_post_audit_exits_read_scope_before_rollback(self):
        self.fresh("audit-rollback")
        engine = self.engine
        paths = engine.Paths(self.store.root)
        original = engine.protected_store_manifest(paths)
        program = self.store.root / "bimri-engine.py"
        program.write_bytes(b"# Previous program\n")
        audit = engine.read_only_store_audit
        rollback = engine._rollback_code_update
        calls = []

        def interrupt(paths, accepted_versions):
            calls.append("audit")
            if len(calls) == 2:
                raise engine.BimriError("test audit interrupted")
            return audit(paths, accepted_versions=accepted_versions)

        def check_rollback(paths, *args, **kwargs):
            self.assertIsNone(paths.diagnostic_read_cache)
            calls.append("rollback")
            return rollback(paths, *args, **kwargs)

        with mock.patch.object(engine, "read_only_store_audit", interrupt), \
                mock.patch.object(engine, "_rollback_code_update", check_rollback):
            with self.assertRaisesRegex(engine.BimriError, "test audit interrupted"):
                engine.cmd_install(engine.Paths(fixture.REPOSITORY), self.store.root,
                                   quiescent=True)
        self.assertEqual(calls, ["audit", "audit", "rollback"])
        self.assertEqual(program.read_bytes(), b"# Previous program\n")
        self.assertEqual(engine.protected_store_manifest(paths), original)

    def test_bad_starting_snapshot_rejected_before_intent_or_effect(self):
        self.fresh("preflight")
        engine = self.engine
        paths = engine.Paths(self.store.root)

        def evidence():
            return {p: p.read_bytes() for p in self.bdir.rglob("*")
                    if p.is_file() and p.name != "engine.lock"}

        before = evidence()
        # Inject the exact bad selection from 5.2.3. The line is cold at
        # this revision and a legacy conflict can only prove a hot start.
        with mock.patch.object(engine, "conflict_snapshot_revision", return_value=self.head):
            with self.assertRaises(engine.BimriError):
                engine.cmd_resolve(paths, self.cid, self.pid, human_approved=True)
        self.assertFalse(self.marker.exists())
        self.assertFalse(self.record.exists())
        self.assertEqual(before, evidence())

    def test_missing_cooling_decision_refused_before_recording_choice(self):
        for choice in self.choices:
            with self.subTest(choice=choice):
                self.fresh("missing-cooling-" + choice)
                cooled_by = self.store.state()["cold_current"][self.key]["archived_by"]
                (self.bdir / "decisions" / (cooled_by + ".json")).unlink()
                original = (self.bdir / "state.json").read_bytes()
                result = self.cli(*self.choice(choice), check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.record.exists())
                self.assertFalse(self.marker.exists())
                self.assertEqual((self.bdir / "state.json").read_bytes(), original)

    def strand(self, choice, commit=True, failed=False):
        """Write the old applying intent through the real transition boundary.

        5.2.3 used the cooled head and omitted kept_hash/kept_line. A proposal
        could already have committed before the final effect check failed.
        """
        engine = self.engine
        paths = engine.Paths(self.store.root)
        with engine.engine_lock(paths):
            state = engine.load_or_initialize(paths)
            engine.require_governance_for_resolution_retry(paths, state, self.cid)
            intent = dict(
                bimri_version=engine.MEMORY_FORMAT_VERSION, conflict_id=self.cid,
                choice=choice, status="applying", started_at=engine.now_iso(),
                by="user", authority="human-asserted", proposal_ids=[self.pid],
                revision_before=self.head,
                intended_revision_after=self.head + int(choice == self.pid),
            )
            engine.begin_resolve_write(paths, state, self.cid)
            engine.atomic_write_json(self.record, intent)
            if failed:
                self.assertEqual(choice, self.pid)
                self.assertFalse(commit)
                intent.update(status="failed", failed_at=engine.now_iso(),
                              error="Interrupted during proposal application.")
                engine.atomic_write_json(self.record, intent)
            if choice == self.pid and commit:
                proposal = engine.authority_proposal(paths, state, self.pid)
                proposed = engine.human_confirmed_proposal(proposal, preserve_source=True)
                engine.apply_proposal(paths, state, proposed,
                                      force=True, human_confirmed=True)
        self.assertTrue(self.marker.exists())
        self.assertEqual(json.loads(self.record.read_bytes()), intent)
        self.assertEqual(self.store.state()["head_revision"],
                         self.head + int(choice == self.pid and commit))

    def test_stranded_legacy_intent_retries_and_doctor(self):
        for mode in ("retry", "doctor"):
            for choice in self.choices:
                with self.subTest(mode=mode, choice=choice):
                    self.fresh(mode + "-" + choice)
                    self.strand(choice)
                    if mode == "retry":
                        self.cli(*self.choice(choice))
                    else:
                        self.assertIn("PASSED", self.cli("doctor").stdout)
                    self.assert_complete(choice)

    def test_uncommitted_choice_cannot_be_substituted_or_silently_applied(self):
        self.fresh("uncommitted")
        self.strand(self.pid, commit=False)
        intent = self.record.read_bytes()
        self.assertNotEqual(self.cli(*self.choice("dismiss"), check=False).returncode, 0)
        self.assertNotEqual(self.cli("doctor", check=False).returncode, 0)
        self.assertEqual(self.record.read_bytes(), intent)
        self.assertEqual(self.store.state()["head_revision"], self.head)
        self.cli(*self.choice(self.pid))
        self.assert_complete(self.pid)

    def test_old_failed_proposal_requires_exact_retry_after_cooling(self):
        self.fresh("old-failed")
        self.strand(self.pid, commit=False, failed=True)
        self.check_failed_retry()

    def test_new_failed_proposal_requires_exact_retry(self):
        self.fresh("new-failed")
        paths = self.engine.Paths(self.store.root)
        with mock.patch.object(self.engine, "apply_proposal",
                               side_effect=OSError("Interrupted write")):
            with self.assertRaisesRegex(OSError, "Interrupted write"):
                self.engine.cmd_resolve(paths, self.cid, self.pid, human_approved=True)
        self.check_failed_retry()

    def check_failed_retry(self):
        original = self.record.read_bytes()
        self.assertEqual(json.loads(original)["status"], "failed")
        self.assertNotEqual(self.cli("doctor", check=False).returncode, 0)
        for choice in ("dismiss", "current"):
            self.assertNotEqual(self.cli(*self.choice(choice), check=False).returncode, 0)
        self.assertNotEqual(self.cli(*self.choice(self.pid)[:-1], check=False).returncode, 0)
        self.assertEqual(self.record.read_bytes(), original)
        self.assertEqual(self.store.state()["head_revision"], self.head)
        self.cli(*self.choice(self.pid))
        self.assert_complete(self.pid)

    def test_different_cold_generation_cannot_prove_a_legacy_intent(self):
        self.fresh("different")
        self.store.save("change", self.key, "Later value.", check=True,
                        extra=["--importance", "1"])
        self.head = self.cool(self.store, "again")
        changed = self.store.key_token(self.key)
        self.assertIn(":cold:", changed)
        self.assertNotEqual(changed.split(":")[2], self.cold.split(":")[2])
        # This intent cannot come from the old bug. The recorded starting
        # revision has the right subject but a different generation.
        self.strand("dismiss")
        original = self.record.read_bytes()
        self.assertNotEqual(self.cli(*self.choice("dismiss"), check=False).returncode, 0)
        self.assertNotEqual(self.cli("doctor", check=False).returncode, 0)
        self.assertEqual(self.record.read_bytes(), original)
        self.assertEqual(self.store.state()["head_revision"], self.head)
