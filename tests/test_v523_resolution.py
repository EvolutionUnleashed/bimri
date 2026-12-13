"""Verify owner choices against the reviewed value and across real process exits."""

import json
import re
import subprocess
import sys
import unittest

if __package__:
    from . import test_v523_patch as fixture
else:
    import test_v523_patch as fixture


class ResolutionTest(unittest.TestCase):
    key = "offer.terms"

    def setUp(self):
        self.store = fixture.V523PatchTest()
        self.addCleanup(self.store.doCleanups)
        self.store.setUp()
        self.cli = self.store.cli
        self.bdir = self.store.bdir()

    def conflict(self, linked=()):
        runs = []
        for actor in ("first", "second"):
            out = self.cli("start", "--open-run", "--actor", actor).stdout
            runs.append(re.search(r"R\d{6}", out).group())
        for run, text in zip(runs, ("7 days.", "21 days.")):
            flags = ["--source", "user", "--trust", "confirmed"] if linked else ["--new-subject"]
            if linked and run == runs[1]:
                flags += ["--settles", ",".join(linked)]
            out = self.cli("propose", "--run", run, "--tier", "2", "--key", self.key,
                           "--text", text, *flags).stdout
        for run in runs:
            self.cli("sync", "--run", run)
        self.pid = re.search(r"R\d{6}-Q\d{3}", out).group()
        [conflict] = (self.bdir / "conflicts").glob("C*.json")
        self.cid = conflict.stem
        self.record = self.bdir / "resolutions" / conflict.name

    def review(self):
        out = self.cli("review", self.cid).stdout
        token = re.search(r"--choose current --observed (\S+)", out).group(1)
        self.assertEqual(token, self.store.key_token(self.key))
        return token

    def choice(self, name, seen=None):
        args = ["resolve", self.cid, "--choose", name, "--human-approved"]
        if seen is not None:
            args.extend(["--observed", seen])
        return args

    def interrupt(self, args, phase, code):
        worker = fixture.REPOSITORY / "tests" / "crash_worker.py"
        result = subprocess.run(
            [sys.executable, str(worker), str(fixture.ENGINE),
             "resolution_crash_after_" + phase, str(self.store.root), *args],
            cwd=self.store.root, capture_output=True, text=True, timeout=90)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)

    def test_peer_edit_requires_review_but_other_subjects_can_move(self):
        self.conflict()
        self.store.save("move", self.key, "14 days.", check=True)
        seen = self.review()
        self.store.save("peer", self.key, "30 days.", check=True)
        for invalid in (seen, self.store.start_json()["token"],
                        "V999999:" + self.store.key_token(self.key).split(":", 1)[1]):
            refused = self.cli(*self.choice("current", invalid), check=False)
            self.assertEqual(refused.returncode, 2)
            self.assertIn("review", refused.stderr)
            self.assertFalse(self.record.exists())
        self.assertIn(self.cid, self.cli("review").stdout)
        fresh = self.review()
        self.store.save("other", "billing.cycle", "Monthly.", new_subject=True, check=True)
        self.cli(*self.choice("current", fresh))
        kept = json.loads(self.record.read_text("utf-8"))
        self.assertEqual(kept["kept_hash"], fresh.split(":")[2])
        self.assertEqual(kept["revision_after"], self.store.state()["head_revision"])
        entry = self.store.get_json(self.key)[1]["matches"][0]
        self.assertEqual((entry["text"], entry["source"], entry["trust"]),
                         ("30 days.", "agent", "working"))

    def test_reviewed_absence_cannot_authorize_a_new_value(self):
        self.conflict()
        self.store.save("close", self.key, None, operation="close", check=True)
        absent = self.review()
        self.assertTrue(absent.endswith(":absent"))
        self.store.save("reopen", self.key, "90 days.", new_subject=True, check=True)
        self.assertEqual(self.cli(*self.choice("current", absent), check=False).returncode, 2)
        self.assertFalse(self.record.exists())
        self.assertIn("90 days.", self.cli("get", "--key", self.key).stdout)

    def test_unchanged_reviewed_line_can_cool_before_approval(self):
        self.conflict()
        seen = self.review()
        # Leave room for either line by itself in this disposable fixture.
        engine = fixture.load_engine("pressure")
        state = self.store.state()
        state["hot_max_bytes"] = (self.store.root / "bimri.md").stat().st_size + 12
        engine.atomic_write_json(self.bdir / "state.json", state)
        self.store.save("pressure", "other.item", "Keep hot. " + "x" * 80, new_subject=True,
                        extra=["--importance", "5"], check=True)
        self.assertIn(":hot:", self.store.key_token("other.item"))
        cold = self.store.key_token(self.key)
        self.assertIn(":cold:", cold)
        self.assertEqual(cold.split(":")[2], seen.split(":")[2])
        self.cli(*self.choice("current", seen))
        self.assertEqual(self.store.key_token(self.key), cold)
        self.assertIn("PASSED", self.cli("doctor", "--live").stdout)

    def recover_after_move(self, choice):
        self.conflict()
        self.store.save("move", self.key, "14 days.", check=True)
        args = self.choice(choice, self.review() if choice == "current" else None)
        head = self.store.state()["head_revision"]
        self.interrupt(args, "applying_record", 107)
        self.assertIn("PASSED", self.cli("doctor").stdout)
        resolved = json.loads(self.record.read_text("utf-8"))
        self.assertEqual((resolved["status"], resolved["choice"], resolved["revision_after"]),
                         ("resolved", choice, head))
        self.assertLess(resolved["revision_before"], head)
        self.assertEqual(self.store.state()["head_revision"], head)
        self.assertIn("14 days.", self.cli("get", "--key", self.key).stdout)
        self.store.save("later", self.key, "60 days.", check=True)
        self.cli(*args)
        self.assertEqual(json.loads(self.record.read_text("utf-8")), resolved)
        self.assertIn("60 days.", self.cli("get", "--key", self.key).stdout)
        self.assertIn("PASSED", self.cli("doctor").stdout)

    def test_interrupted_keep_after_move(self):
        self.recover_after_move("current")

    def test_interrupted_dismiss_after_move(self):
        self.recover_after_move("dismiss")

    def settle_after_exit(self, phase, code, doctor_first):
        self.store.save("seed", self.key, "14 days.", new_subject=True, source="user",
                        trust="confirmed", check=True)
        held = []
        for period in ("30", "60"):
            rc, result = self.store.save("suggest-" + period, self.key, period + " days.")
            self.assertEqual(rc, 1)
            held.append(result["proposal"])
        self.conflict(held)
        args = self.choice(self.pid)
        self.interrupt(args, phase, code)
        original = self.record.read_bytes()
        paths = [self.bdir / "settlements" / (pid + ".json") for pid in held]
        existing = {p: p.read_bytes() for p in paths if p.exists()}
        self.assertEqual(len(existing), 0 if phase == "resolved_record" else 1)
        if doctor_first:
            self.assertIn("PASSED", self.cli("doctor").stdout)
        else:
            self.cli(*args)
        self.assertEqual(json.loads(self.cli("held", "--json").stdout)["total"], 0)
        self.assertIn("21 days.", self.cli("get", "--key", self.key).stdout)
        for path in paths:
            self.assertEqual(json.loads(path.read_text("utf-8"))["settled_by"], self.pid)
            if path in existing:
                self.assertEqual(path.read_bytes(), existing[path])
        settled = [p.read_bytes() for p in paths]
        self.cli(*args)
        self.assertEqual(self.record.read_bytes(), original)
        self.assertEqual([p.read_bytes() for p in paths], settled)
        self.assertIn("PASSED", self.cli("doctor", "--live").stdout)

    def test_doctor_finishes_linked_settlements_after_resolved_record(self):
        self.settle_after_exit("resolved_record", 120, True)

    def test_retry_finishes_only_remaining_settlements(self):
        self.settle_after_exit("first_settlement", 132, False)

    def test_losing_candidate_never_settles_on_sync_or_close(self):
        self.store.save("seed", self.key, "14 days.", new_subject=True,
                        source="user", trust="confirmed", check=True)
        _, suggestion = self.store.save("suggest", self.key, "30 days.")
        held = suggestion["proposal"]
        self.conflict([held])
        self.cli(*self.choice("dismiss"))
        run = self.pid.split("-")[0]
        self.cli("sync", "--run", run)
        self.cli("close", "--run", run, "--outcome", "success", "--summary", "Dismissed.")
        self.assertFalse((self.bdir / "settlements" / (held + ".json")).exists())
        self.assertEqual(json.loads(self.cli("held", "--json").stdout)["total"], 1)
        self.assertIn("PASSED", self.cli("doctor", "--live").stdout)

    def test_applying_resolution_checks_kept_and_archived_evidence(self):
        engine = fixture.load_engine()
        record = dict(bimri_version=engine.MEMORY_FORMAT_VERSION,
                      status="applying", conflict_id="C000001", proposal_ids=[],
                      choice="current", by="user", authority="human-asserted",
                      revision_before=1, intended_revision_after=2,
                      started_at=engine.now_iso())
        engine.validate_resolution_record(record)
        for bad in ({"archived_raw": []}, {"kept_hash": "absent", "kept_line": "present"}):
            with self.assertRaises(engine.BimriError):
                engine.validate_resolution_record(dict(record, **bad))
