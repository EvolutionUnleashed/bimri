"""A closed key is absent again, but a creation predating its close is stale."""

import contextlib
import datetime as dt
import io
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest import mock

if __package__:
    from . import test_v523_patch as fixture
else:
    import test_v523_patch as fixture


class AbsenceGenerationTest(unittest.TestCase):
    key = "quote.followup"

    def setUp(self):
        workspace = tempfile.TemporaryDirectory(prefix="bimri-absence-")
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name).resolve()
        self.engine = fixture.load_engine("absence")
        self.paths = self.engine.Paths(self.root)
        self.command("migrate")
        self.absent = self.token()
        self.head = self.data("start", "--actor", "beta")["token"]
        self.create = self.creation("original", self.absent)

    def command(self, *args, code=0):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            result = self.engine.main(["--root", str(self.root), *args])
        self.assertEqual(result, code, (args, out.getvalue(), err.getvalue()))
        return out.getvalue() + err.getvalue()

    def data(self, *args, code=0):
        return json.loads(self.command(*args, "--json", code=code))

    def token(self, exists=False):
        return self.data("get", "--key", self.key, code=0 if exists else 1)["token"]

    def creation(self, rid, token, key=None):
        return ["save", "--request", rid, "--key", key or self.key, "--tier", "2",
                "--observed", token, "--new-subject", "--text", "Call tomorrow."]

    def close_key(self):
        closed = self.data("save", "--request", "closed", "--key", self.key,
                           "--observed", self.token(True), "--tier", "2",
                           "--operation", "close", "--source", "user", "--trust", "confirmed")
        self.assertEqual(closed["result"], "accepted")

    def cycle(self):
        self.assertEqual(self.data(*self.create)["result"], "accepted")
        self.close_key()

    def test_expired_create_retry_preserves_close_and_accepts_fresh_reopen(self):
        self.cycle()
        after = self.token()
        ticket = self.paths.saves_done / "original.json"
        finished = dt.date.fromisoformat(json.loads(ticket.read_bytes())["finished_at"][:10])
        with mock.patch.object(self.engine, "today", return_value=(finished + dt.timedelta(days=8)).isoformat()):
            self.command("maintain")
            self.assertFalse(ticket.exists())
            self.assertTrue(self.data(*self.create)["replayed"])
        with mock.patch.object(self.engine, "today", return_value=(finished + dt.timedelta(days=70)).isoformat()):
            reply = self.data(*self.create, code=1)
            self.assertEqual(reply["result"], "stale")
            self.assertFalse(reply["replayed"])
            self.assertEqual(self.token(), after)
        self.assertEqual(self.data(*self.creation("reopen", after))["result"], "accepted")
        self.assertIn("PASSED", self.command("doctor", "--live"))

    def test_delayed_first_submission_key_and_brief_without_history_scan(self):
        self.cycle()
        after = self.token()
        with mock.patch.object(self.engine, "accepted_writers_for_key",
                               side_effect=AssertionError("scanned history on warm store")):
            for label, observed in [("key", self.absent), ("brief", self.head)]:
                args = self.creation(label, observed) + ["--actor", "beta"]
                self.assertEqual(self.data(*args, code=1)["result"], "stale")
            self.assertEqual(self.token(), after)
            self.assertEqual(self.data(*self.creation("other", self.head, "other.key"))["result"],
                             "accepted")
            self.assertEqual(self.data(*self.creation("again", after))["result"], "accepted")
        self.assertFalse(list(self.paths.conflicts.glob("C*.json")))

    def test_without_checkpoint_same_rule_after_live_rebuild(self):
        self.cycle()
        with self.engine.engine_lock(self.paths):
            state = self.engine.load_or_initialize(self.paths)
            with mock.patch.object(self.engine, "checkpoint_facts", return_value=None):
                changed = self.engine.absence_changed_since
                self.assertTrue(changed(self.paths, state, self.key, 0))
                self.assertFalse(changed(self.paths, state, "another.key", 0))
        self.command("doctor", "--live")
        self.assertEqual(self.data(*self.creation("later", self.absent), code=1)["result"], "stale")

    def test_recreated_subject_rejects_older_different_intent(self):
        self.cycle()
        replacement = self.creation("replacement", self.token())
        replacement[-1] = "Send a letter instead."
        self.data(*replacement)
        before = self.token(True)
        reply = self.data(*self.creation("other-agent", self.absent), code=1)
        self.assertEqual(reply["result"], "stale")
        self.assertEqual(self.token(True), before)
        self.assertIn("already exists", self.command(*self.creation("duplicate", before), code=2))

    def test_close_of_a_cold_subject_invalidates_earlier_observations(self):
        self.create[-1] = "q" * 445
        self.data(*self.create, "--importance", "1")
        state = json.loads(self.paths.state.read_bytes())
        state["hot_max_bytes"] = self.paths.hot.stat().st_size + 32
        self.engine.atomic_write_json(self.paths.state, state)
        pressure = self.creation("pressure", self.head, "sample.other")
        pressure[-1] = "x" * 445
        self.data(*pressure, "--importance", "5")
        self.assertIn(":cold:", self.token(True))
        while_cold = self.data("start", "--actor", "beta")["token"]
        self.close_key()
        for name, token in [("old", self.absent), ("cold-head", while_cold)]:
            self.assertEqual(self.data(*self.creation(name, token), code=1)["result"], "stale")
        self.assertIn("PASSED", self.command("doctor", "--live"))

    def test_legacy_before_and_after_staging(self):
        pending, late = [
            re.search(r"R\d{6}", self.command("start", "--open-run", "--actor", actor))[0]
            for actor in ("pending", "late")
        ]
        proposal = ["--key", self.key, "--tier", "2", "--text", "Call.", "--new-subject"]
        self.command("propose", "--run", pending, *proposal)
        self.cycle()
        after = self.token()
        self.assertIn("sync", self.command("propose", "--run", late, *proposal, code=2))
        self.command("sync", "--run", pending)
        decision = json.loads((self.paths.decisions / (pending + "-Q001.json")).read_bytes())
        self.assertEqual((decision["outcome"], decision["reason"]), ("held", "subject-closed"))
        self.assertEqual(self.token(), after)
        self.assertFalse(list(self.paths.conflicts.glob("C*.json")))
        self.command("sync", "--run", late)
        self.command("propose", "--run", late, *proposal)
        self.command("sync", "--run", late)
        self.assertIn(":hot:", self.token(True))
        self.assertIn("PASSED", self.command("doctor", "--live"))
