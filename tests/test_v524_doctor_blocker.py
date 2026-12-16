"""A passing copy cannot certify a live store now blocked for recovery."""

import contextlib
import io
import json
import shutil
import unittest
from unittest import mock

if __package__:
    from . import test_v523_patch as fixture
    from . import test_v523_resolution as resolution
else:
    import test_v523_patch as fixture
    import test_v523_resolution as resolution


class CopyDoctorBlockerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed = resolution.ResolutionTest()
        cls.addClassCleanup(cls.seed.doCleanups)
        cls.seed.setUp()
        cls.seed.conflict()
        cls.seed.cli("doctor", "--live")
        cls.engine = fixture.load_engine("doctor_blocker")

    def fresh(self, label):
        self.store = fixture.V523PatchTest()
        self.store.root = self.seed.store.workspace / (self._testMethodName + label)
        shutil.copytree(self.seed.store.root, self.store.root)
        self.paths = self.engine.Paths(self.store.root)
        self.verdict = self.paths.audit_verdict.read_bytes()
        self.index = self.paths.index.read_bytes()
        self.head = self.store.state()["head_revision"]

    def interrupt(self):
        # The existing crash worker leaves the real applying record and
        # unsealed marker before the owner's proposal can commit.
        resolver = resolution.ResolutionTest()
        resolver.store = self.store
        resolver.interrupt(self.seed.choice(self.seed.pid), "applying_record", 107)
        self.marker = self.paths.audit_transition.read_bytes()
        self.assertEqual(json.loads(self.marker)["operation"], "resolve")

    def during(self, action, read_only, target="doctor_copy_audit"):
        engine = self.engine
        original = getattr(engine, target)

        def interleave(*args, **kwargs):
            result = original(*args, **kwargs)
            action()
            return result

        out = io.StringIO()
        with mock.patch.object(engine, target, side_effect=interleave) as hook, \
                contextlib.redirect_stdout(out):
            rc = engine.cmd_doctor(self.paths, read_only=read_only)
        hook.assert_called_once()
        return rc, out.getvalue()

    def assert_superseded(self, rc, out):
        self.assertEqual(rc, 3, out)
        self.assertIn("SUPERSEDED", out)
        self.assertNotIn("PASSED", out)
        self.assertEqual(self.paths.audit_verdict.read_bytes(), self.verdict)
        self.assertEqual(self.paths.index.read_bytes(), self.index)
        self.assertFalse(list(self.store.root.glob(".bimri-audit-copy-*")))

    def test_interrupted_resolution_during_copy_or_cleanup(self):
        for read_only, target in ((True, "doctor_copy_audit"),
                                  (False, "doctor_copy_audit"),
                                  (False, "doctor_compact_in_batches")):
            with self.subTest(read_only=read_only, target=target):
                self.fresh(target + str(read_only))
                self.assert_superseded(*self.during(self.interrupt, read_only, target))
                self.assertEqual(self.paths.audit_transition.read_bytes(), self.marker)
                save = self.store.cli(
                    "save", "--key", "other.key", "--request", "other",
                    "--observed", f"V{self.head:06d}:absent", "--tier", "2",
                    "--new-subject", "--text", "Unrelated.", check=False,
                )
                self.assertEqual(save.returncode, 2)
                self.assertIn("unfinished resolution", save.stderr)
                self.assertEqual(self.store.state()["head_revision"], self.head)

    def test_interrupted_resolution_before_capture(self):
        self.fresh("before")
        self.interrupt()
        for args in (("--read-only",), (), ("--live",)):
            with self.subTest(args=args):
                result = self.store.cli("doctor", *args, check=False)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertNotIn("PASSED", result.stdout)
                self.assertEqual(self.paths.audit_transition.read_bytes(), self.marker)
                if self.paths.audit_verdict.read_bytes() != self.verdict:
                    self.assertEqual(self.engine.load_audit_verdict(self.paths)["status"], "failed")

    def test_checkpoint_blocked_during_copy(self):
        def block():
            with self.engine.engine_lock(self.paths):
                self.engine.record_audit_blocked(self.paths, None, ["repair in progress"])

        for read_only in (True, False):
            with self.subTest(read_only=read_only):
                self.fresh(str(read_only))
                self.assert_superseded(*self.during(block, read_only))
                self.assertTrue(self.paths.audit_blocked.is_file())

    def test_completed_writer_still_allows_as_of_success(self):
        def save():
            self.store.save("normal", "other.key", "Concurrent.", new_subject=True, check=True)

        for read_only in (True, False):
            with self.subTest(read_only=read_only):
                self.fresh(str(read_only))
                rc, out = self.during(save, read_only)
                self.assertEqual(rc, 0, out)
                self.assertIn(f"PASSED as of V{self.head:06d}", out)
                self.assertEqual(self.store.state()["head_revision"], self.head + 1)
                if read_only:
                    self.assertEqual(self.paths.audit_verdict.read_bytes(), self.verdict)
                else:
                    verdict = self.engine.load_audit_verdict(self.paths)
                    self.assertEqual(verdict["source"], "copy")
                    self.assertEqual(verdict["head_revision"], self.head)
                    self.assertIn("index not rewritten", out)
