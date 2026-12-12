"""A warm doctor must leave room for fresh readers during ticket cleanup."""

import concurrent.futures
import datetime as dt
import json
import subprocess
import sys
import time
import unittest
from unittest import mock

if __package__:
    from . import test_v523_patch as fixture
else:
    import test_v523_patch as fixture


class WarmDoctorTest(unittest.TestCase):
    def setUp(self):
        self.store = fixture.V523PatchTest()
        self.addCleanup(self.store.doCleanups)
        self.store.setUp()
        self.engine = fixture.load_engine("warm_doctor")
        self.paths = self.engine.Paths(self.store.root)

    def seed(self, count):
        _, recent = self.store.save(
            "recent", "keep.recent", "Stay retryable.", observed="V000000:absent",
            new_subject=True, check=True,
        )
        _, unchanged = self.store.save(
            "template", "keep.recent", "Stay retryable.",
            observed=recent["token"], check=True,
        )
        self.assertEqual(unchanged["result"], "unchanged")
        done = self.paths.saves_done
        template = json.loads((done / "template.json").read_text("utf-8"))
        day = (dt.date.fromisoformat(self.engine.today()) - dt.timedelta(days=10)).isoformat()
        stamp = day + "T12:00:00Z"
        template.update(created_at=stamp, updated_at=stamp, finished_at=stamp,
                        started_on=day)
        if template["run_id"] is not None:
            template.update(planned_at=stamp, archive_months=[day[:7]])
        for index in range(count):
            name = f"old-{index:04d}"
            ticket = self.engine.seal_save_ticket(dict(template, request_id=name))
            (done / (name + ".json")).write_text(json.dumps(ticket), encoding="utf-8")
        self.assertTrue(self.paths.audit_witness.is_file())
        return recent, self.engine.save_receipts_path(self.paths, day[:7])

    def test_warm_default_doctor_yields_to_fresh_starts(self):
        recent, receipt = self.seed(3600)

        def start(number):
            began = time.monotonic()
            brief = self.store.cli("start", "--actor", f"reader-{number}", timeout=30)
            self.assertIn("Observed:", brief.stdout)
            return time.monotonic() - began

        began = time.monotonic()
        with subprocess.Popen(
            [sys.executable, str(fixture.ENGINE), "--root", str(self.store.root), "doctor"],
            cwd=self.store.root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8",
        ) as doctor, concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
            try:
                # The first fsynced batch marks the part of the audit that
                # previously ran under one unbroken lock even after capture.
                while not receipt.exists() and doctor.poll() is None:
                    self.assertLess(time.monotonic() - began, 180)
                    time.sleep(0.01)
                self.assertIsNone(doctor.poll(), "doctor ended before compaction")
                starts = [pool.submit(start, i) for i in range(10)]
                out, err = doctor.communicate(timeout=180)
                duration = time.monotonic() - began
                elapsed = [job.result() for job in starts]
            finally:
                if doctor.poll() is None:
                    doctor.kill()
                    doctor.communicate()
        self.assertEqual(doctor.returncode, 0, out + err)
        self.assertIn("PASSED as of", out)
        self.assertNotIn("no valid checkpoint", out)
        lines = receipt.read_text("utf-8").splitlines()
        self.assertEqual(len(lines), 3600)
        self.assertEqual(
            {self.engine.parse_save_receipt_line(line)["request_id"] for line in lines},
            {f"old-{index:04d}" for index in range(3600)},
        )
        self.assertFalse(any(self.paths.saves_done.glob("old-*.json")))
        _, replay = self.store.save(
            "recent", "keep.recent", "Stay retryable.", observed="V000000:absent",
            new_subject=True, check=True,
        )
        self.assertTrue(replay["replayed"])
        self.assertEqual(replay, dict(recent, replayed=True, lock_held_ms=replay["lock_held_ms"]))
        if __name__ == "__main__":
            print(out.strip(), f"total {duration:.2f}s, starts (seconds)",
                  [round(t, 3) for t in elapsed], replay["result"], replay["token"])

    def test_compaction_rechecks_for_recovery_between_batches(self):
        _, receipt = self.seed(3)
        with mock.patch.object(self.engine, "SAVE_COMPACTION_BATCH_SIZE", 1), \
                mock.patch.object(self.engine, "load_audit_blocked_issues",
                                  side_effect=[[], ["new blocker"]]):
            count, notices = self.engine.doctor_compact_in_batches(self.paths)
        self.assertEqual(count, 1)
        self.assertTrue(notices)
        self.assertEqual(len(receipt.read_text("utf-8").splitlines()), 1)
        self.assertEqual(len(list(self.paths.saves_done.glob("old-*.json"))), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
