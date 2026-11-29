"""BIMRI 5.2.2: a completed update receipt keeps its folder's exact name.

An owner's agent folder on a Mac was named "GhostWriter Agent " with a
trailing space. BIMRI 5.1.2 installed there and its completed code-update
receipt recorded that exact path. The 5.2.1 updater then refused the receipt
with "completed code-update target is invalid." and kept 5.1.2, because the
validator rejected a target that differed from its stripped form.

Windows trims a trailing space from a folder name, so the end-to-end tests
rewrite only the target field of a real receipt. The POSIX-only test uses a
real folder. Earlier releases come from this repository's own history.
"""

import hashlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import unittest
import uuid
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]
ENGINE = REPOSITORY / "bimri-engine.py"
# Main at 2c936ec is the 5.1.2 comparison engine the 5.2 suites use. The 5.2.1
# release engine is byte-identical from db4abf7 through 02176fa.
RELEASES = {
    "5.1.2": "2c936ec",
    "5.2.0": "414a4d7ff820f6f4eb0f8a8c604157e42792a1c1",
    "5.2.1": "db4abf7e8e8e74995350f3636a935bfd13978251",
}
TARGET_ERROR = "BIMRI ERROR: completed code-update target is invalid."
SUBJECTS = (
    ("voice.tone", "Write in a warm, plain voice."),
    ("drafts.cadence", "Deliver two drafts each week."),
)
RUN_RE = re.compile(r"BIMRI RUN HANDLE: (R\d{6})")

_RELEASE_TEMP = None
_RELEASE_ENGINES = {}


def setUpModule():
    global _RELEASE_TEMP
    _RELEASE_TEMP = tempfile.TemporaryDirectory(prefix="bimri-v522-releases-")


def tearDownModule():
    _RELEASE_TEMP.cleanup()


def release_engine(version):
    """Materialise one earlier release with ``git archive`` and return its engine."""
    if version not in _RELEASE_ENGINES:
        commit = RELEASES[version]
        archived = subprocess.run(
            ["git", "-c", f"safe.directory={REPOSITORY.as_posix()}",
             "archive", "--format=tar", commit],
            cwd=str(REPOSITORY), capture_output=True, timeout=60,
        )
        if archived.returncode != 0:
            raise AssertionError(
                f"the checkout must contain release commit {commit}: {archived.stderr!r}"
            )
        destination = Path(_RELEASE_TEMP.name) / ("release-" + version)
        destination.mkdir()
        package_root = destination.resolve()
        with tarfile.open(fileobj=io.BytesIO(archived.stdout), mode="r:") as archive:
            for member in archive.getmembers():
                target = (destination / member.name).resolve()
                if target != package_root and package_root not in target.parents:
                    raise AssertionError(f"unsafe archive member: {member.name}")
            archive.extractall(str(destination))
        engine = destination / "bimri-engine.py"
        if f'ENGINE_VERSION = "{version}"'.encode("ascii") not in engine.read_bytes():
            raise AssertionError(f"{commit} is not BIMRI {version}")
        _RELEASE_ENGINES[version] = engine
    return _RELEASE_ENGINES[version]


def load_engine(label):
    name = f"bimri_v522_{label}_{uuid.uuid4().hex[:8]}"
    spec = importlib.util.spec_from_file_location(name, ENGINE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def folder_bytes(root):
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(Path(root).rglob("*")) if path.is_file()
    }


def receipt_paths(root):
    return sorted(Path(root).glob(".bimri-update-backups/*/install-manifest.json"))


def receipts(root):
    return [json.loads(path.read_text("utf-8")) for path in receipt_paths(root)]


def rewrite_receipt_target(test, path, target):
    """Change only the target value of one receipt, keeping every other byte."""
    raw = path.read_bytes().decode("utf-8")
    receipt = json.loads(raw)
    field = '"target": ' + json.dumps(receipt["target"])
    test.assertEqual(raw.count(field), 1, raw)
    rewritten = raw.replace(field, '"target": ' + json.dumps(target))
    changed = json.loads(rewritten)
    test.assertEqual(changed["target"], target)
    test.assertEqual(
        {key: value for key, value in changed.items() if key != "target"},
        {key: value for key, value in receipt.items() if key != "target"},
    )
    path.write_bytes(rewritten.encode("utf-8"))


class ProcessHelpers:
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="bimri-v522-")
        self.addCleanup(temp.cleanup)
        self.workspace = Path(temp.name)

    def run_engine(self, engine, *arguments, check=True):
        result = subprocess.run(
            [sys.executable, str(engine), *map(str, arguments)],
            capture_output=True, text=True, encoding="utf-8", timeout=300,
        )
        if check and result.returncode != 0:
            self.fail(
                f"{Path(engine).parent.name} {arguments!r} exited {result.returncode}\n"
                f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
            )
        return result

    def install(self, root, *flags, engine=ENGINE, check=True):
        return self.run_engine(engine, "install", "--target", root, *flags, check=check)

    def cli(self, root, *arguments, engine=ENGINE, check=True):
        return self.run_engine(engine, "--root", root, *arguments, check=check)

    def seed_with_run(self, root, engine):
        """Write the subjects through the legacy run lane that 5.1.2 offers."""
        opened = self.cli(root, "start", "--actor", "ghostwriter", engine=engine)
        run = RUN_RE.search(opened.stdout).group(1)
        for key, text in SUBJECTS:
            self.cli(root, "propose", "--run", run, "--tier", "2", "--new-subject",
                     "--key", key, "--text", text, engine=engine)
        self.cli(root, "sync", "--run", run, engine=engine)
        self.cli(root, "close", "--run", run, "--outcome", "success",
                 "--summary", "Seeded the subjects.", engine=engine)

    def save(self, root, key, text, request, engine=ENGINE):
        got = self.cli(root, "get", "--key", key, "--json", engine=engine, check=False)
        self.assertIn(got.returncode, (0, 1), got.stdout + got.stderr)
        arguments = ["save", "--request", request, "--observed",
                     json.loads(got.stdout)["token"], "--tier", "2", "--key", key,
                     "--text", text, "--json"]
        if got.returncode == 1:
            arguments.append("--new-subject")
        saved = json.loads(self.cli(root, *arguments, engine=engine).stdout)
        self.assertEqual(saved["result"], "accepted", saved)
        return saved

    def accepted(self, root, keys, engine=ENGINE):
        values = {}
        for key in keys:
            found = json.loads(self.cli(root, "get", "--key", key, "--json",
                                        engine=engine).stdout)
            self.assertEqual(len(found["matches"]), 1, found)
            values[key] = found["matches"][0]["text"]
        return values

    def protected(self, root):
        engine = getattr(type(self), "_protected_engine", None)
        if engine is None:
            engine = load_engine("protected")
            type(self)._protected_engine = engine
        manifest = engine.protected_store_manifest(engine.Paths(root))
        return {key: manifest[key] for key in (
            "tree_digest", "protected_path_count", "bimri_md_sha256",
            "state_sha256", "accepted_head_revision", "accepted_head_hash",
        )}

    def state(self, root):
        return json.loads((Path(root) / ".bimri" / "state.json").read_text("utf-8"))

    def assert_updated(self, result, source_state):
        self.assertIn("BIMRI 5.2.2 installed.", result.stdout)
        self.assertIn(f"Existing authority store v{source_state} verified.", result.stdout)
        self.assertIn("Memory preservation: PASSED", result.stdout)
        self.assertIn("Read-only doctor passed.", result.stdout)

    def assert_doctor_passes(self, root):
        doctor = self.cli(root, "doctor")
        self.assertIn("BIMRI doctor: PASSED", doctor.stdout)


class CompletedReceiptTargetTest(ProcessHelpers, unittest.TestCase):
    """The validator itself, against a real completed receipt (in-process)."""

    @classmethod
    def setUpClass(cls):
        cls._class_temp = tempfile.TemporaryDirectory(prefix="bimri-v522-unit-")
        cls.root = Path(cls._class_temp.name) / "agent"
        cls.root.mkdir()
        for flags in ((), ("--quiescent",)):
            result = subprocess.run(
                [sys.executable, str(ENGINE), "install", "--target", str(cls.root), *flags],
                capture_output=True, text=True, encoding="utf-8", timeout=300,
            )
            if result.returncode != 0:
                raise AssertionError(result.stdout + result.stderr)
        cls.engine = load_engine("validator")
        cls.paths = cls.engine.Paths(cls.root)
        (cls.manifest_path,) = receipt_paths(cls.root)
        cls.manifest = json.loads(cls.manifest_path.read_text("utf-8"))
        assert cls.manifest["status"] == "installed", cls.manifest

    @classmethod
    def tearDownClass(cls):
        cls._class_temp.cleanup()

    def validate(self, target):
        return self.engine._validate_terminal_code_update_manifest(
            self.paths, self.manifest_path.parent, dict(self.manifest, target=target)
        )

    def test_completed_receipt_accepts_folder_names_with_edge_spaces(self):
        self.assertEqual(self.manifest["target"], str(self.paths.root))
        accepted = (
            # POSIX forms (the macOS owner's case first).
            "/Users/owner/GhostWriter Agent ",
            "/Users/owner/ GhostWriter Agent",
            "/Users/owner/ GhostWriter Agent ",
            "/Users/owner/GhostWriter Agent   ",
            "/Users/owner /GhostWriter Agent",
            "/Users/owner/GhostWriter Agent\u00a0",
            "/ edge",
            # Windows forms.
            "C:\\Users\\owner\\GhostWriter Agent ",
            "C:\\Users\\owner\\ GhostWriter Agent",
            "\\\\server\\share\\GhostWriter Agent ",
            # This receipt's own folder with a trailing space appended.
            str(self.paths.root) + " ",
        )
        for target in accepted:
            with self.subTest(target=target):
                self.assertEqual(self.validate(target)["target"], target)

    def test_completed_receipt_still_refuses_malformed_targets(self):
        refused = (
            None, 7, "",
            "GhostWriter Agent ", "relative/GhostWriter Agent ",
            " /Users/owner/GhostWriter Agent", " C:\\Users\\owner\\GhostWriter Agent",
            "\\Users\\owner\\GhostWriter Agent ",
            "/Users/owner/../GhostWriter Agent ", "C:\\Users\\owner\\..\\GhostWriter Agent ",
            "/Users/owner/GhostWriter Agent\n", "/Users/owner/GhostWriter Agent\t",
            "/Users/owner/GhostWriter Agent \x1f", "/Users/\x00owner/GhostWriter Agent",
            "/Users//owner/GhostWriter Agent ", "/Users/owner/./GhostWriter Agent ",
            "/Users/owner/GhostWriter Agent /", "C:\\Users\\owner\\GhostWriter Agent \\",
            "/", "C:\\",
            "/" + "a" * 4096,
        )
        for target in refused:
            with self.subTest(target=target):
                with self.assertRaises(self.engine.BimriError) as raised:
                    self.validate(target)
                self.assertEqual(
                    str(raised.exception), "completed code-update target is invalid."
                )

    def test_interrupted_receipt_still_requires_its_exact_folder(self):
        # Only completed receipts are inert history. An interrupted update
        # resumes in place, so its target must equal the folder exactly.
        engine_release, memory_format = self.engine.code_update_receipt_identity(
            self.manifest
        )
        prepared = dict(self.manifest, status="prepared")
        self.engine._validate_prepared_code_update_manifest(
            self.paths, self.manifest_path.parent, prepared,
            expected_engine=engine_release, expected_memory=memory_format,
        )
        for target in (str(self.paths.root) + " ", " " + str(self.paths.root)):
            with self.subTest(target=target):
                with self.assertRaises(self.engine.BimriError) as raised:
                    self.engine._validate_prepared_code_update_manifest(
                        self.paths, self.manifest_path.parent,
                        dict(prepared, target=target),
                        expected_engine=engine_release, expected_memory=memory_format,
                    )
                self.assertIn("identity is invalid", str(raised.exception))

    def test_abandoned_decisions_accept_each_supported_release(self):
        decision = {
            "bimri_version": "5.1.0", "proposal_id": "R000001-Q001",
            "outcome": "abandoned", "recorded_at": "2026-11-29T00:00:00Z",
            "authority": "human-asserted", "summary": "Owner closed the run.",
            "revision": 1,
        }
        for release in ("5.1.0", "5.1.1", "5.1.2", "5.2.0", "5.2.1", "5.2.2"):
            with self.subTest(release=release):
                self.engine.validate_decision(
                    dict(decision, engine_release=release), "R000001-Q001"
                )
        with self.assertRaises(self.engine.BimriError):
            self.engine.validate_decision(
                dict(decision, engine_release="5.2.3"), "R000001-Q001"
            )


class EdgeSpaceUpdateTest(ProcessHelpers, unittest.TestCase):
    """Install and update through the public command, as an owner would."""

    def mac_scenario(self, root, rewrite):
        old = release_engine("5.1.2")
        self.install(root, engine=old)
        self.seed_with_run(root, old)
        self.install(root, "--quiescent", engine=old)
        (receipt_path,) = receipt_paths(root)
        receipt = json.loads(receipt_path.read_text("utf-8"))
        self.assertEqual(
            (receipt["engine_release"], receipt["memory_format"], receipt["status"]),
            ("5.1.2", "5.1.0", "installed"),
        )
        if rewrite:
            rewrite_receipt_target(self, receipt_path, receipt["target"] + " ")
        self.assertTrue(
            json.loads(receipt_path.read_text("utf-8"))["target"].endswith("GhostWriter Agent ")
        )
        receipt_bytes = receipt_path.read_bytes()
        keys = [key for key, _text in SUBJECTS]
        before_values = self.accepted(root, keys, engine=root / "bimri-engine.py")

        # 5.2.1 refuses the receipt and leaves every byte of the folder alone.
        untouched = folder_bytes(root)
        refused = self.install(root, "--quiescent", engine=release_engine("5.2.1"),
                               check=False)
        self.assertEqual(refused.returncode, 2, refused.stdout + refused.stderr)
        self.assertEqual(refused.stderr.strip(), TARGET_ERROR)
        self.assertEqual(folder_bytes(root), untouched)

        # 5.2.2 accepts it and carries memory across whole.
        memory = self.protected(root)
        hot = (root / "bimri.md").read_bytes()
        self.assert_updated(self.install(root, "--quiescent"), "5.1.0")
        self.assertEqual(self.protected(root), memory)
        self.assertEqual((root / "bimri.md").read_bytes(), hot)
        self.assertEqual(receipt_path.read_bytes(), receipt_bytes)
        self.assertIn(b'ENGINE_VERSION = "5.2.2"', (root / "bimri-engine.py").read_bytes())
        (new_path,) = set(receipt_paths(root)) - {receipt_path}
        new_receipt = json.loads(new_path.read_text("utf-8"))
        self.assertEqual(
            (new_receipt["engine_release"], new_receipt["memory_format"],
             new_receipt["status"], new_receipt["target"]),
            ("5.2.2", "5.1.0", "installed", str(root.resolve())),
        )
        self.assert_doctor_passes(root)
        self.assertEqual(self.accepted(root, keys), before_values)
        self.assertEqual(self.state(root)["bimri_version"], "5.1.0")

        # New memory works, and the next update reads the same receipts.
        self.save(root, "drafts.cadence", "Deliver three drafts each week.", "after-update")
        self.assertEqual(self.state(root)["bimri_version"], "5.2.1")
        self.assert_doctor_passes(root)
        self.assert_updated(self.install(root, "--quiescent"), "5.2.1")
        self.assertEqual(receipt_path.read_bytes(), receipt_bytes)
        self.assertEqual(
            self.accepted(root, keys),
            dict(before_values, **{"drafts.cadence": "Deliver three drafts each week."}),
        )

    def test_trailing_space_receipt_blocks_5_2_1_and_updates_on_5_2_2(self):
        root = self.workspace / "GhostWriter Agent"
        root.mkdir()
        self.mac_scenario(root, rewrite=True)

    @unittest.skipUnless(os.name == "posix", "Windows trims trailing spaces from folder names")
    def test_real_trailing_space_folder_updates_on_5_2_2(self):
        root = self.workspace / "GhostWriter Agent "
        root.mkdir()
        self.assertEqual(root.resolve().name, "GhostWriter Agent ")
        self.mac_scenario(root, rewrite=False)

    def test_update_from_5_2_1_keeps_memory(self):
        old = release_engine("5.2.1")
        root = self.workspace / "agent"
        root.mkdir()
        self.install(root, engine=old)
        for index, (key, text) in enumerate(SUBJECTS):
            self.save(root, key, text, f"seed-{index}", engine=old)
        self.install(root, "--quiescent", engine=old)
        keys = [key for key, _text in SUBJECTS]
        values = self.accepted(root, keys, engine=old)
        memory = self.protected(root)
        self.assert_updated(self.install(root, "--quiescent"), "5.2.1")
        self.assertEqual(self.protected(root), memory)
        self.assertCountEqual(
            [(r["engine_release"], r["memory_format"]) for r in receipts(root)],
            [("5.2.1", "5.2.1"), ("5.2.2", "5.2.1")],
        )
        self.assert_doctor_passes(root)
        self.assertEqual(self.accepted(root, keys), values)
        self.save(root, "voice.tone", "Write in a warm, direct voice.", "after-update")
        self.assertEqual(self.state(root)["bimri_version"], "5.2.1")
        self.assert_doctor_passes(root)

    def test_fresh_install_and_repeated_updates_on_5_2_2(self):
        root = self.workspace / "agent"
        root.mkdir()
        fresh = self.install(root)
        self.assertIn("BIMRI 5.2.2 installed.", fresh.stdout)
        self.assertIn("Doctor passed.", fresh.stdout)
        self.assertRegex(
            self.cli(root, "status").stdout,
            r"(?m)^BIMRI engine v5\.2\.2 \| memory format v5\.1\.0 \| state v5\.2\.1 \| ",
        )
        for index, (key, text) in enumerate(SUBJECTS):
            self.save(root, key, text, f"seed-{index}")
        keys = [key for key, _text in SUBJECTS]
        values = self.accepted(root, keys)
        memory = self.protected(root)
        for attempt in (1, 2):
            with self.subTest(attempt=attempt):
                self.assert_updated(self.install(root, "--quiescent"), "5.2.1")
                self.assertEqual(self.protected(root), memory)
                self.assertEqual(
                    [(r["engine_release"], r["memory_format"], r["status"])
                     for r in receipts(root)],
                    [("5.2.2", "5.2.1", "installed")] * attempt,
                )
        self.assert_doctor_passes(root)
        self.assertEqual(self.accepted(root, keys), values)

    def test_receipts_from_each_release_validate_with_edge_spaces(self):
        root = self.workspace / "agent"
        root.mkdir()
        r512, r520, r521 = (release_engine(v) for v in ("5.1.2", "5.2.0", "5.2.1"))
        self.install(root, engine=r512)
        self.seed_with_run(root, r512)
        self.install(root, "--quiescent", engine=r512)
        self.install(root, "--quiescent", engine=r520)
        self.save(root, "voice.tone", "Write in a calm voice.", "ladder-520", engine=r520)
        self.install(root, "--quiescent", engine=r520)
        self.install(root, "--quiescent", engine=r521)
        self.save(root, "voice.tone", "Write in a bright voice.", "ladder-521", engine=r521)
        self.install(root, "--quiescent", engine=r521)
        self.assertCountEqual(
            [(r["engine_release"], r["memory_format"], r["status"]) for r in receipts(root)],
            [("5.1.2", "5.1.0", "installed"), ("5.2.0", "5.1.0", "installed"),
             ("5.2.0", "5.2.0", "installed"), ("5.2.1", "5.2.0", "installed"),
             ("5.2.1", "5.2.1", "installed")],
        )
        # Every historical receipt now names a folder with an edge space.
        historical_paths = receipt_paths(root)
        for index, path in enumerate(historical_paths):
            target = json.loads(path.read_text("utf-8"))["target"]
            parent, name = os.path.split(target)
            edged = target + " " if index % 2 == 0 else os.path.join(parent, " " + name)
            rewrite_receipt_target(self, path, edged)
        keys = [key for key, _text in SUBJECTS]
        values = self.accepted(root, keys, engine=r521)
        memory = self.protected(root)
        self.assert_updated(self.install(root, "--quiescent"), "5.2.1")
        self.assertEqual(self.protected(root), memory)
        (new_path,) = set(receipt_paths(root)) - set(historical_paths)
        self.assertEqual(json.loads(new_path.read_text("utf-8"))["engine_release"], "5.2.2")
        self.assert_doctor_passes(root)
        self.assertEqual(self.accepted(root, keys), values)


if __name__ == "__main__":
    unittest.main()
