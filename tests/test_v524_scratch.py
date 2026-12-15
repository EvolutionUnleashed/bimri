"""Temporary files must never become unexplained drift after maintenance."""

import hashlib
import json
import shutil
import unittest
from unittest import mock

if __package__:
    from . import test_v523_patch as fixture
else:
    import test_v523_patch as fixture


class ScratchInventoryTest(unittest.TestCase):
    def setUp(self):
        self.store = fixture.V523PatchTest()
        self.addCleanup(self.store.doCleanups)
        self.store.setUp()
        self.store.save("seed", "audit.seed", "Seed.", observed="V000000:absent",
                        new_subject=True, check=True)
        self.engine = fixture.load_engine("scratch")
        self.paths = self.engine.Paths(self.store.root)

    def seed_litter(self, paths, sealed=False, old_policy=False):
        # Reproduce the old inventory independently of the new scanner.
        engine = self.engine
        with engine.engine_lock(paths):
            state = engine.load_or_initialize(paths)
            rows = engine.audit_witness_manifest(paths)
            scratch = []
            for root in engine.audit_witness_roots(paths):
                root.mkdir(exist_ok=True)
                for name in (".bimri-tmp-abc123", ".bimri-new-abc_1234"):
                    path = root / name
                    path.write_bytes(b"partial")
                    scratch.append(path)
                    rows.append({"path": path.relative_to(paths.root).as_posix(),
                                 "sha256": hashlib.sha256(b"partial").hexdigest()})
            if sealed:
                rows.sort(key=lambda row: row["path"])
                version = "5.2.3" if old_policy else engine.ENGINE_VERSION
                policy = "5.2.3-authority-1" if old_policy else engine.AUTHORITY_POLICY_VERSION
                with mock.patch.object(engine, "audit_witness_manifest", return_value=rows), \
                        mock.patch.multiple(engine, ENGINE_VERSION=version, AUTHORITY_POLICY_VERSION=policy):
                    self.assertTrue(engine.write_audit_witness(paths, state))
                prior = engine.load_sealed_audit_witness(paths, allow_prior_policy=True)
                self.assertEqual(engine.load_audit_manifest_evidence(paths, prior), rows)
        return scratch

    def test_repeated_audits_with_and_without_already_witnessed_litter(self):
        for sealed in (False, True):
            for command in (("doctor",), ("doctor", "--live"), ("maintain",)):
                with self.subTest(sealed=sealed, first=command):
                    root = self.store.workspace / ("-".join(command) + str(sealed))
                    shutil.copytree(self.store.root, root)
                    paths = self.engine.Paths(root)
                    scratch = self.seed_litter(paths, sealed=sealed)
                    witness = paths.audit_witness.read_bytes()
                    for step in (command, ("doctor", "--read-only"), ("doctor",)):
                        out = self.store.cli(*step, root=root).stdout
                        self.assertNotIn("checkpoint drift", out)
                        self.assertEqual(self.engine.list_audit_drift_receipts(paths), [])
                        self.assertFalse(any(path.exists() for path in scratch))
                    if command == ("doctor",):
                        self.assertEqual(paths.audit_witness.read_bytes(), witness)

    def test_pre_upgrade_witness_stays_verifiable_until_full_republication(self):
        paths = self.paths
        scratch = self.seed_litter(paths, sealed=True, old_policy=True)
        scratch[0].unlink()
        scratch[1].write_bytes(b"other partial content")
        before = paths.audit_witness.read_bytes()
        out = self.store.cli("doctor", "--read-only").stdout
        self.assertNotIn("checkpoint drift", out)
        self.assertEqual(paths.audit_witness.read_bytes(), before)
        self.assertTrue(scratch[1].exists())
        self.store.cli("doctor")
        self.store.cli("doctor", "--live")
        self.assertEqual(self.engine.list_audit_drift_receipts(paths), [])
        current = self.engine.load_sealed_audit_witness(paths)
        manifest = self.engine.load_audit_manifest_evidence(paths, current)
        self.assertFalse(any("/.bimri-" in row["path"] for row in manifest))
        self.assertEqual(manifest, self.engine.audit_witness_manifest(paths))

    def test_pre_upgrade_frozen_completion_recovers_its_exact_hash(self):
        engine, paths = self.engine, self.paths
        self.seed_litter(paths, sealed=True, old_policy=True)
        with engine.engine_lock(paths):
            state = self.store.state()
            with mock.patch.multiple(engine, ENGINE_VERSION="5.2.3",
                                     AUTHORITY_POLICY_VERSION="5.2.3-authority-1"):
                prior = engine.load_sealed_audit_witness(paths)
                rows = engine.load_audit_manifest_evidence(paths, prior)
                engine.begin_authority_checkpoint_transition(paths, state, "recover-save")
                with mock.patch.object(engine, "write_audit_facts_generation",
                                       side_effect=OSError("interrupted publication")):
                    self.assertFalse(engine.write_audit_witness(paths, state, manifest=rows))
            frozen = engine.load_audit_transition(paths)["scope"]["completion"]["witness"]
            engine.reconcile_audit_transition(paths, state)
            self.assertFalse(paths.audit_transition.exists())
            self.assertEqual(json.loads(paths.audit_witness.read_bytes()), frozen)
            self.assertEqual(engine.list_audit_drift_receipts(paths), [])

    def test_genuine_proposal_drift_survives_upgrade_with_scratch_cleanup(self):
        paths = self.paths
        self.seed_litter(paths, sealed=True, old_policy=True)
        proposal = next(paths.proposals.glob("R*.json"))
        prior = proposal.read_bytes()
        proposal.write_bytes(prior + b"\n")
        self.store.cli("doctor")
        self.store.cli("doctor")
        receipts = self.engine.list_audit_drift_receipts(paths)
        self.assertEqual(len(receipts), 1)
        record = json.loads(receipts[0].read_bytes())
        self.assertEqual(record["delta"], {"added": [], "deleted": [], "changed": [{
            "path": proposal.relative_to(paths.root).as_posix(),
            "prior_sha256": hashlib.sha256(prior).hexdigest(),
            "sha256": hashlib.sha256(prior + b"\n").hexdigest(),
        }]})

    def test_mixed_real_changes_survive_both_warning_and_receipt(self):
        paths = self.paths
        kept = paths.recovery / ".bimri-tmp-12345"
        missing = paths.recovery / ".bimri-new-123456789"
        added = paths.recovery / ".bimri-new-abc123.json"
        kept.write_bytes(b"before")
        missing.write_bytes(b"removed")
        scratch = self.seed_litter(paths, sealed=True)
        scratch[0].unlink()
        kept.write_bytes(b"after")
        missing.unlink()
        added.write_bytes(b"new")
        for _ in range(2):
            out = self.store.cli("doctor").stdout
            self.assertIn("checkpoint drift", out)
            receipts = self.engine.list_audit_drift_receipts(paths)
            self.assertEqual(len(receipts), 1)
            record = json.loads(receipts[0].read_text("utf-8"))
            self.assertIsNone(self.engine.validate_audit_drift_receipt(paths, receipts[0], record))
            for kind, path in (("changed", kept), ("deleted", missing), ("added", added)):
                relative = path.relative_to(paths.root).as_posix()
                self.assertIn(relative, out)
                self.assertEqual([item["path"] for item in record["delta"][kind]], [relative])
        self.assertEqual(kept.read_bytes(), b"after")
        self.assertEqual(added.read_bytes(), b"new")

    def test_bad_seal_on_an_old_scratch_row_still_refuses_rebaseline(self):
        paths = self.paths
        self.seed_litter(paths, sealed=True, old_policy=True)
        before = paths.audit_witness.read_bytes()
        generation = self.engine.audit_manifest_generation_path(
            paths, json.loads(before)["manifest_hash"]
        )
        record = json.loads(generation.read_text("utf-8"))
        next(row for row in record["manifest"] if "/.bimri-" in row["path"])["sha256"] = "0" * 64
        generation.write_text(json.dumps(record), encoding="utf-8")
        failed = self.store.cli("doctor", "--live", check=False)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("manifest evidence seal is invalid", failed.stdout + failed.stderr)
        self.assertEqual(paths.audit_witness.read_bytes(), before)

    def test_drift_filter_is_symmetric_and_only_matches_direct_protected_children(self):
        name = ".bimri-new-abc123"
        other_paths = [name, ".bimri/" + name, ".bimri/decisions/extra/" + name,
                       ".bimri/log/" + name, "elsewhere/decisions/" + name]
        rows = [{"path": path, "sha256": "a" * 64}
                for path in other_paths + [".bimri/decisions/" + name]]
        for prior, current, kind in ((rows, [], "deleted"), ([], rows, "added")):
            delta = self.engine.audit_checkpoint_drift_delta(prior, current)
            self.assertEqual([row["path"] for row in delta[kind]], sorted(other_paths))

    def test_scratch_name_never_exempts_an_unsafe_path_or_a_lookalike(self):
        paths = self.paths
        owner = paths.root / ".bimri-new-abc123"
        owner.write_bytes(b"owner")
        fake = paths.decisions / ".bimri-new-abc123"
        fake.mkdir()
        with self.assertRaisesRegex(self.engine.BimriError, "unexpected subdirectory"):
            self.engine.audit_witness_manifest(paths)
        fake.rmdir()
        fake.write_bytes(b"scratch")
        with mock.patch.object(self.engine, "path_is_redirected", side_effect=lambda p: p == fake):
            with self.assertRaisesRegex(self.engine.BimriError, "redirected"):
                self.engine.audit_witness_manifest(paths)
            self.assertEqual(self.engine.clean_safe_temp_litter(paths), [])
        for name in (".bimri-tmp-abc123", ".bimri-new-abcdefg", ".bimri-new-abc_1234"):
            (paths.decisions / name).write_bytes(b"partial")
        lookalike = paths.decisions / ".bimri-new-XYZ123"
        lookalike.write_bytes(b"private")
        rows = self.engine.audit_witness_manifest(paths)
        names = {row["path"] for row in rows}
        self.assertIn(lookalike.relative_to(paths.root).as_posix(), names)
        self.assertNotIn(fake.relative_to(paths.root).as_posix(), names)
        self.engine.clean_safe_temp_litter(paths)
        self.assertEqual(owner.read_bytes(), b"owner")
        self.assertEqual(lookalike.read_bytes(), b"private")


if __name__ == "__main__":
    unittest.main()
