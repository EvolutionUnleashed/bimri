"""Regression tests for BIMRI v5.2.3 reliability, recovery, review, and retrieval."""

import datetime as dt
import errno
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock


REPOSITORY = Path(__file__).resolve().parents[1]
ENGINE = REPOSITORY / "bimri-engine.py"


def load_engine(label="v523"):
    spec = importlib.util.spec_from_file_location(f"bimri_patch_{label}", ENGINE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class V523PatchTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="bimri-v523-test-")
        self.addCleanup(self._tmp.cleanup)
        self.workspace = Path(self._tmp.name)
        self.root = self.workspace / "store"
        self.root.mkdir()
        self.cli("install", "--target", self.root, root=REPOSITORY, timeout=120)

    def bdir(self, root=None):
        return Path(root or self.root) / ".bimri"

    def cli(self, *args, root=None, check=True, timeout=60, input_text=None):
        target = Path(root or self.root)
        cmd = [sys.executable, str(ENGINE)]
        if args and args[0] != "install":
            cmd.extend(["--root", str(target)])
        cmd.extend(str(a) for a in args)
        result = subprocess.run(
            cmd,
            cwd=str(target),
            text=True,
            input=input_text,
            capture_output=True,
            timeout=timeout,
            encoding="utf-8",
        )
        if check and result.returncode != 0:
            raise AssertionError(
                f"bimri-engine.py {' '.join(map(str, args))} exited {result.returncode}\n"
                f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
            )
        return result

    def state(self, root=None):
        return json.loads((self.bdir(root) / "state.json").read_text("utf-8"))

    def start_json(self, actor="agent", root=None):
        return json.loads(self.cli("start", "--actor", actor, "--json", root=root).stdout)

    def get_json(self, key, root=None, history=False):
        args = ["get", "--key", key, "--json"]
        if history:
            args.append("--history")
        res = self.cli(*args, root=root, check=False)
        return res.returncode, json.loads(res.stdout)

    def key_token(self, key, root=None):
        _, payload = self.get_json(key, root=root)
        return payload["token"]

    def save(
        self,
        request_id,
        key,
        text,
        *,
        observed=None,
        new_subject=False,
        tier=2,
        source="agent",
        trust="working",
        operation="set",
        extra=(),
        root=None,
        check=False,
    ):
        if observed is None:
            observed = self.key_token(key, root=root)
        args = [
            "save",
            "--request", request_id,
            "--observed", observed,
            "--operation", operation,
            "--tier", str(tier),
            "--key", key,
            "--source", source,
            "--trust", trust,
            "--json",
        ]
        if operation == "set":
            args.extend(["--text", text])
        if new_subject:
            args.append("--new-subject")
        args.extend(extra)
        res = self.cli(*args, root=root, check=check)
        return res.returncode, json.loads(res.stdout)

    # ------------------------------------------------------------------
    # Area 1: Truthful recovery & save-blocking wedges
    # ------------------------------------------------------------------

    def test_unsealed_interrupted_authority_transition_withdrawn_when_clean(self):
        self.save("req-seed", "offer.name", "Starter plan.", new_subject=True)
        doc = self.cli("doctor", "--live")
        self.assertIn("BIMRI doctor: PASSED", doc.stdout)
        before_witness = json.loads((self.bdir() / "audit-witness.json").read_text("utf-8"))

        engine = load_engine("withdraw")
        paths = engine.Paths(self.root)
        with engine.engine_lock(paths):
            state = engine.load_or_initialize(paths)
            # Simulate crash immediately after begin_scoped_authority_write bumped epoch
            # and wrote unsealed audit-transition.json without advancing head or leaving
            # applying/failed records.
            engine.begin_authority_checkpoint_transition(
                paths,
                state,
                "propose",
                run_id="R000099",
                scope={
                    "proposal_ids": ["R000099-Q001"],
                    "proposal_hashes": {"R000099-Q001": "0" * 64},
                    "declared_paths": sorted([
                        ".bimri/proposals/R000099-Q001.json",
                        ".bimri/decisions/R000099-Q001.json",
                    ]),
                    "dependency_hashes": {},
                },
            )
            engine.save_state(paths, state)
            self.assertTrue(paths.audit_transition.exists())
            (paths.bdir / "audit-witness.json").unlink(missing_ok=True)

        healed = self.cli("doctor")
        self.assertEqual(healed.returncode, 0, healed.stdout + healed.stderr)
        self.assertIn("PASSED", healed.stdout)
        self.assertFalse((self.bdir() / "audit-transition.json").exists())
        status = self.cli("status")
        self.assertNotIn("AUTHORITY RECOVERY NEEDED", status.stdout)
        self.assertEqual(self.state()["head_revision"], before_witness["head_revision"])

    def test_doctor_never_reports_passed_while_live_transition_marker_blocks_writes(self):
        # Create an interrupted resolution left in 'applying' state alongside its live
        # audit-transition.json marker; doctor --read-only and doctor MUST NOT print PASSED.
        run_re = re.compile(r"R\d{6}")
        r1 = run_re.search(self.cli("start", "--open-run", "--actor", "a1").stdout).group(0)
        r2 = run_re.search(self.cli("start", "--open-run", "--actor", "a2").stdout).group(0)
        self.cli("propose", "--run", r1, "--tier", "2", "--new-subject", "--key", "cfg.mode", "--text", "Fast.")
        self.cli("propose", "--run", r2, "--tier", "2", "--new-subject", "--key", "cfg.mode", "--text", "Safe.")
        self.cli("sync", "--run", r1)
        self.cli("sync", "--run", r2)
        cpath = sorted((self.bdir() / "conflicts").glob("C*.json"))[0]
        cid = cpath.stem

        engine = load_engine("live_marker")
        paths = engine.Paths(self.root)
        with engine.engine_lock(paths):
            state = engine.load_or_initialize(paths)
            conflict = engine.read_json_strict(cpath, cpath.name)
            pids = conflict["proposal_ids"]
            res = {
                "bimri_version": engine.MEMORY_FORMAT_VERSION,
                "conflict_id": cid,
                "choice": pids[0],
                "status": "applying",
                "started_at": engine.now_iso(),
                "by": "user",
                "proposal_ids": pids,
                "revision_before": state["head_revision"],
                "intended_revision_after": state["head_revision"] + 1,
                "authority": "human-asserted",
            }
            engine.begin_resolve_write(paths, state, cid)
            engine.atomic_write_json(engine.resolution_file_path(paths, cid), res)

        self.assertTrue(paths.audit_transition.exists())
        ro = self.cli("doctor", "--read-only", check=False)
        self.assertNotEqual(ro.returncode, 0, ro.stdout + ro.stderr)
        self.assertNotIn("PASSED", ro.stdout)
        rw = self.cli("doctor", check=False)
        self.assertNotEqual(rw.returncode, 0, rw.stdout + rw.stderr)
        self.assertNotIn("PASSED", rw.stdout)
        self.assertFalse(engine.write_audit_witness(paths, self.state()))

    def test_exclusive_and_atomic_write_temp_cleanup_and_windows_unlink_retry(self):
        engine = load_engine("io_cleanup")
        target_dir = self.workspace / "io"
        target_dir.mkdir()
        target_file = target_dir / "sample.json"

        class SimulatedInterrupt(BaseException):
            pass

        with mock.patch.object(engine.os, "fsync", side_effect=SimulatedInterrupt("boom")):
            with self.assertRaises(SimulatedInterrupt):
                engine.atomic_write_text(target_file, "hello")
            with self.assertRaises(SimulatedInterrupt):
                engine.atomic_write_bytes(target_file, b"hello")
            with self.assertRaises(SimulatedInterrupt):
                engine.atomic_write_json(target_file, {"ok": True})
            with self.assertRaises(SimulatedInterrupt):
                engine.exclusive_write_bytes(target_file, b"hello")
        leftover = [p.name for p in target_dir.iterdir() if p.name.startswith(".bimri-")]
        self.assertEqual(leftover, [])
        self.assertFalse(target_file.exists())

        calls = {"count": 0}
        real_unlink = os.unlink

        def flaky_unlink(path):
            calls["count"] += 1
            if calls["count"] <= 2 and os.name == "nt":
                err = PermissionError(13, "sharing violation")
                err.winerror = 32
                raise err
            return real_unlink(path)

        victim = target_dir / "unlink-me.tmp"
        victim.write_text("temp", encoding="utf-8")
        with mock.patch.object(engine.os, "unlink", side_effect=flaky_unlink):
            with mock.patch.object(engine.time, "sleep"):
                engine._unlink_with_windows_retry(victim)
        self.assertFalse(victim.exists())
        self.assertGreaterEqual(calls["count"], 3 if os.name == "nt" else 1)

    def test_settlement_in_authority_kinds_and_quarantine_restore(self):
        engine = load_engine("settlement_kind")
        self.assertIn("settlement", engine.AUTHORITY_KINDS)

        key = "policy.refund"
        self.save("owner-rule", key, "No refunds after 14 days.", tier=1, new_subject=True, source="user", trust="confirmed")
        rc, held = self.save("agent-edit", key, "Allow 30 day refunds.", tier=1)
        self.assertEqual(rc, 1)
        pid = held["proposal"]
        self.cli("dismiss-held", pid, "--summary", "Keep 14 day rule.", "--human-approved")

        spath = self.bdir() / "settlements" / f"{pid}.json"
        good_bytes = spath.read_bytes()
        repaired = self.workspace / "repaired-settlement.json"
        repaired.write_bytes(good_bytes)
        spath.write_text("{corrupt", encoding="utf-8")

        failed = self.cli("doctor", "--read-only", check=False)
        self.assertNotEqual(failed.returncode, 0)
        self.cli("quarantine-authority", "--kind", "settlement", "--id", pid, "--human-approved")
        self.cli("restore-authority", "--kind", "settlement", "--id", pid, "--from", str(repaired), "--human-approved")
        passed = self.cli("doctor")
        self.assertIn("BIMRI doctor: PASSED", passed.stdout)

    def test_dotfiles_ignored_by_authority_checks_and_cleaned_when_healthy(self):
        self.save("req-temp", "work.item", "Clean temp files.", new_subject=True)
        self.cli("doctor", "--live")
        engine = load_engine("dotfiles")
        paths = engine.Paths(self.root)
        # Ensure settlements/ exists and place atomic temp dotfiles inside protected dirs.
        (self.bdir() / "settlements").mkdir(exist_ok=True)
        tmp_settlement = self.bdir() / "settlements" / ".bimri-new-abc123"
        tmp_decision = self.bdir() / "decisions" / ".bimri-tmp-xyz789"
        tmp_root = self.bdir() / ".bimri-new-root11"
        owner_notes = self.root / ".bimri-new-notes.md"
        owner_notes.write_text("Owner notes", encoding="utf-8")
        for p in (tmp_settlement, tmp_decision, tmp_root):
            p.write_text("partial", encoding="utf-8")

        issues = engine._authority_storage_issues(paths, self.state())
        self.assertEqual(issues, [])

        # Healthy maintain cleans temp litter cleanly and does not enter recovery.
        maint = self.cli("maintain")
        self.assertEqual(maint.returncode, 0, maint.stdout + maint.stderr)
        for p in (tmp_settlement, tmp_decision, tmp_root):
            self.assertFalse(p.exists(), f"{p} should have been cleaned")
        self.assertEqual(owner_notes.read_text("utf-8"), "Owner notes")

        # Put them back and verify doctor also cleans safely and passes.
        for p in (tmp_settlement, tmp_decision, tmp_root):
            p.write_text("partial", encoding="utf-8")
        witness = self.bdir() / "audit-witness.json"
        before = witness.read_bytes()
        doc = self.cli("doctor")
        self.assertIn("PASSED as of", doc.stdout)
        self.assertEqual(witness.read_bytes(), before)
        self.assertEqual(owner_notes.read_text("utf-8"), "Owner notes")
        for p in (tmp_settlement, tmp_decision, tmp_root):
            self.assertFalse(p.exists(), f"{p} should have been cleaned by doctor")

    def test_audit_facts_ignores_fake_proposal_id_inside_conflict_text(self):
        # Create a conflict whose entry text mentions R999999-Q001.
        r1 = re.search(r"R\d{6}", self.cli("start", "--open-run", "--actor", "a").stdout).group(0)
        r2 = re.search(r"R\d{6}", self.cli("start", "--open-run", "--actor", "b").stdout).group(0)
        self.cli("propose", "--run", r1, "--tier", "2", "--new-subject", "--key", "doc.ref",
                 "--text", "Check ticket R999999-Q001 later.")
        self.cli("propose", "--run", r2, "--tier", "2", "--new-subject", "--key", "doc.ref",
                 "--text", "Alternative ref for R888888-Q009.")
        self.cli("sync", "--run", r1)
        self.cli("sync", "--run", r2)
        self.cli("doctor", "--live")

        facts_files = sorted((self.bdir() / "audit-manifests").glob("facts-*.json"))
        self.assertTrue(facts_files)
        facts = json.loads(facts_files[-1].read_text("utf-8"))
        self.assertLess(facts["watermarks"]["run"], 10)
        self.assertNotIn("R999999", facts["watermarks"]["proposal"])
        self.assertNotIn("R888888", facts["watermarks"]["proposal"])

        _, saved = self.save("req-after-fake-id", "next.key", "Sequential allocation.", new_subject=True)
        run_num = int(saved["run"][1:])
        self.assertLess(run_num, 10)

    def test_default_doctor_recovers_large_done_ticket_backlog_without_exit3(self):
        engine = load_engine("backlog")
        paths = engine.Paths(self.root)

        # Save one real recent (<7d) entry whose token/result we will retry after compaction.
        rc, recent = self.save("recent-keep-001", "keep.recent", "Stay retryable.", new_subject=True)
        self.assertEqual(rc, 0)
        recent_token = recent["token"]

        # Create one real unchanged ticket as a clean schema/seal template.
        rc2, template_res = self.save(
            "seed-template-001",
            "keep.recent",
            "Stay retryable.",
            observed=recent_token,
        )
        self.assertEqual(rc2, 0)
        self.assertEqual(template_res["result"], "unchanged")
        template_path = self.bdir() / "saves" / "done" / "seed-template-001.json"
        template = json.loads(template_path.read_text("utf-8"))
        template_path.unlink()

        old_day = (dt.date.today() - dt.timedelta(days=30)).isoformat()
        old_ts = f"{old_day}T12:00:00Z"
        done_dir = self.bdir() / "saves" / "done"
        backlog_count = 3600
        for idx in range(backlog_count):
            rid = f"old-backlog-{idx:04d}"
            ticket = dict(template)
            ticket["request_id"] = rid
            ticket["created_at"] = old_ts
            ticket["updated_at"] = old_ts
            ticket["started_on"] = old_day
            ticket["finished_at"] = old_ts
            if ticket["run_id"] is not None:
                ticket["planned_at"] = old_ts
                ticket["archive_months"] = [old_day[:7]]
            ticket = engine.seal_save_ticket(ticket)
            (done_dir / f"{rid}.json").write_text(
                json.dumps(ticket, separators=(",", ":"), sort_keys=True) + "\n",
                encoding="utf-8",
            )

        # Remove witness to exercise default doctor without --budget-ms or --live.
        (self.bdir() / "audit-witness.json").unlink(missing_ok=True)
        doc = self.cli("doctor", timeout=180)
        self.assertEqual(doc.returncode, 0, doc.stdout + doc.stderr)
        self.assertIn("BIMRI doctor: PASSED", doc.stdout)

        # Old (>7d) tickets compacted into monthly receipt; recent (<7d) ticket remains.
        receipts_file = self.bdir() / "saves" / f"receipts-{old_day[:7]}.tsv"
        self.assertTrue(receipts_file.exists())
        self.assertGreaterEqual(len(receipts_file.read_text("utf-8").splitlines()), backlog_count)
        self.assertTrue((done_dir / "recent-keep-001.json").exists())
        self.assertEqual(len(list(done_dir.glob("old-backlog-*.json"))), 0)

        # Retrying the recent (<7d) save request returns exact original result & token.
        retry_exact_rc, retry_exact = self.save(
            "recent-keep-001",
            "keep.recent",
            "Stay retryable.",
            observed="V000000:absent",
            new_subject=True,
        )
        self.assertEqual(retry_exact_rc, 0)
        self.assertTrue(retry_exact["replayed"])
        self.assertEqual(retry_exact["result"], recent["result"])
        self.assertEqual(retry_exact["token"], recent_token)

        # Also exercise the explicit AuditCopyDeferred("budget") -> compact -> retry path
        # under default doctor_writable_checked(budget_ms=None).
        old_ticket = dict(template)
        old_ticket["request_id"] = "budget-trigger-001"
        old_ticket["created_at"] = old_ts
        old_ticket["updated_at"] = old_ts
        old_ticket["started_on"] = old_day
        old_ticket["finished_at"] = old_ts
        if old_ticket["run_id"] is not None:
            old_ticket["planned_at"] = old_ts
            old_ticket["archive_months"] = [old_day[:7]]
        old_ticket = engine.seal_save_ticket(old_ticket)
        (done_dir / "budget-trigger-001.json").write_text(
            json.dumps(old_ticket, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        real_capture = engine.capture_audit_copy
        capture_calls = {"n": 0}

        def deferred_first_capture(p, budget_ms=None):
            capture_calls["n"] += 1
            if capture_calls["n"] == 1:
                raise engine.AuditCopyDeferred("budget", 1600, 1500, 500)
            return real_capture(p, budget_ms)

        with mock.patch.object(engine, "capture_audit_copy", side_effect=deferred_first_capture):
            rc_doc = engine.doctor_writable(paths, live=False, budget_ms=None)
        self.assertEqual(rc_doc, 0)
        self.assertEqual(capture_calls["n"], 2)
        self.assertFalse((done_dir / "budget-trigger-001.json").exists())

    def test_pipe_tolerant_console_flush_failure_returns_exit_2(self):
        # Invoke the __main__ exit path when the command returns 1 (search miss)
        # and flush_console_streams detects a non-FIFO stream flush error.
        code = "\n".join([
            "import errno, io, sys",
            "class BadOut:",
            "    def write(self, s): return len(s)",
            "    def flush(self): raise OSError(errno.ENOSPC, 'No space left on device')",
            "    def fileno(self): raise io.UnsupportedOperation('no fd')",
            "    def reconfigure(self, **kw): pass",
            "ns = {}",
            f"source = open(r'{ENGINE}', 'r', encoding='utf-8').read()",
            f"exec(compile(source, r'{ENGINE}', 'exec'), ns)",
            "sys.stdout = ns['PipeTolerantConsole'](BadOut())",
            f"ec = ns['main'](['--root', r'{self.root}', 'search', '--query', 'nomatchword'])",
            "ok = ns['flush_console_streams']()",
            "sys.exit(2 if not ok else ec)",
        ])
        res = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(res.returncode, 2, res.stdout + res.stderr)
        self.assertIn("output failed", res.stderr)

    def test_windows_engine_lock_concurrent_initial_creation(self):
        fresh = self.workspace / "concurrent-lock"
        fresh.mkdir()
        engine = load_engine("lock_race")
        errors = []
        barrier = threading.Barrier(6)

        def worker():
            try:
                barrier.wait(timeout=5)
                paths = engine.Paths(fresh)
                with engine.engine_lock(paths):
                    engine.load_or_initialize(paths, audit_when_cold=False)
            except BaseException as exc:
                errors.append(repr(exc))

        threads = [threading.Thread(target=worker) for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)
        self.assertEqual(errors, [])

    def test_recover_run_requires_human_approved_and_abandon_crash_retry(self):
        r1 = re.search(r"R\d{6}", self.cli("start", "--open-run", "--actor", "orphan1").stdout).group(0)
        self.cli("propose", "--run", r1, "--tier", "2", "--new-subject", "--key", "orphan.k1", "--text", "Staged item.")
        no_flag = self.cli("recover-run", "--run", r1, "--summary", "Close without flag.", check=False)
        self.assertEqual(no_flag.returncode, 2, no_flag.stdout + no_flag.stderr)
        self.assertIn("--human-approved", no_flag.stderr)
        self.assertIn(r1, self.state()["active_runs"])

        # Simulate crash inside --abandon after begin_scoped_authority_write wrote abandon-run marker.
        engine = load_engine("abandon_crash")
        paths = engine.Paths(self.root)
        with engine.engine_lock(paths):
            state = engine.load_current_state_read_only(paths, allow_checkpoint=True)
            records = engine.legacy_cleanup_inputs(paths, state, r1)
            scope = engine.abandon_scope(paths, state, r1, records, "partial", "Owner stopped run.")
            engine.begin_scoped_authority_write(
                paths, state, "abandon-run", run_id=r1, scope=scope, require_transition=True
            )
            self.assertTrue(paths.audit_transition.exists())

        retried = self.cli(
            "recover-run", "--run", r1, "--abandon", "--human-approved", "--summary", "Owner stopped run."
        )
        self.assertIn(f"run {r1} closed", retried.stdout)
        self.assertFalse((self.bdir() / "audit-transition.json").exists())
        self.assertNotIn(r1, self.state()["active_runs"])
        self.assertIn("PASSED", self.cli("doctor", "--live").stdout)

    def test_live_pointer_and_windows_backslash_validation(self):
        # Backslash or escaping pointer rejected in saves and in live/copy audits.
        engine = load_engine("pointers")
        paths = engine.Paths(self.root)
        self.assertIsNotNone(engine.pointer_validation_error(paths, {"id": "R000001-E001", "ptr": ".bimri\\log\\R000001.md"}))
        self.assertIsNotNone(engine.pointer_validation_error(paths, {"id": "R000001-E001", "ptr": "..\\outside.txt"}))

        # Plant a conflict record carrying an archive_path with a Windows backslash
        # and verify both doctor --read-only and doctor reject it.
        r1 = re.search(r"R\d{6}", self.cli("start", "--open-run", "--actor", "a").stdout).group(0)
        r2 = re.search(r"R\d{6}", self.cli("start", "--open-run", "--actor", "b").stdout).group(0)
        self.cli("propose", "--run", r1, "--tier", "2", "--new-subject", "--key", "ptr.test", "--text", "One.")
        self.cli("propose", "--run", r2, "--tier", "2", "--new-subject", "--key", "ptr.test", "--text", "Two.")
        self.cli("sync", "--run", r1)
        self.cli("sync", "--run", r2)
        cpath = sorted((self.bdir() / "conflicts").glob("C*.json"))[0]
        cdata = json.loads(cpath.read_text("utf-8"))
        cdata["extra"] = {"current_storage": "hot", "current_pointer": ".bimri\\log\\R000001.md"}
        cpath.write_text(json.dumps(cdata, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        (self.bdir() / "audit-witness.json").unlink(missing_ok=True)
        ro = self.cli("doctor", "--read-only", check=False)
        self.assertNotEqual(ro.returncode, 0, ro.stdout + ro.stderr)
        rw = self.cli("doctor", check=False)
        self.assertNotEqual(rw.returncode, 0, rw.stdout + rw.stderr)

    # ------------------------------------------------------------------
    # Area 2: Obsolete review closure & held visibility
    # ------------------------------------------------------------------

    def test_derive_contested_satisfaction_ephemeral_no_fake_approval(self):
        r1 = re.search(r"R\d{6}", self.cli("start", "--open-run", "--actor", "a1").stdout).group(0)
        r2 = re.search(r"R\d{6}", self.cli("start", "--open-run", "--actor", "a2").stdout).group(0)
        p1 = re.search(r"R\d{6}-Q\d{3}", self.cli(
            "propose", "--run", r1, "--tier", "2", "--new-subject", "--key", "offer.promo", "--text", "Promo Alpha."
        ).stdout).group(0)
        p2 = re.search(r"R\d{6}-Q\d{3}", self.cli(
            "propose", "--run", r2, "--tier", "2", "--new-subject", "--key", "offer.promo", "--text", "Promo Beta."
        ).stdout).group(0)
        self.cli("sync", "--run", r1)
        self.cli("sync", "--run", r2)

        cid = sorted((self.bdir() / "conflicts").glob("C*.json"))[0].stem
        d2_before = (self.bdir() / "decisions" / f"{p2}.json").read_bytes()
        # Later independent confirmed owner save sets the same post-state "Promo Beta."
        rc, saved = self.save(
            "owner-promo", "offer.promo", "Promo Beta.", source="user", trust="confirmed"
        )
        self.assertEqual(rc, 0)

        # Conflict is satisfied ephemerally: absent from default review, present as satisfied in --all,
        # NO synthetic resolution created, and p2 decision & proposal provenance untouched.
        default_review = self.cli("review")
        self.assertNotIn(cid, default_review.stdout)
        all_review = self.cli("review", "--all")
        self.assertIn(cid, all_review.stdout)
        self.assertFalse((self.bdir() / "resolutions" / f"{cid}.json").exists())
        self.assertEqual((self.bdir() / "decisions" / f"{p2}.json").read_bytes(), d2_before)
        p2_data = json.loads((self.bdir() / "proposals" / f"{p2}.json").read_text("utf-8"))
        self.assertEqual((p2_data["source"], p2_data["trust"]), ("agent", "working"))
        self.assertIn("PASSED", self.cli("doctor", "--live").stdout)

    def test_resolve_dismiss_and_current_allowed_after_move_proposal_refused(self):
        conflicts = []
        for idx, (k, a_txt, b_txt) in enumerate((
            ("k.one", "One A.", "One B."),
            ("k.two", "Two A.", "Two B."),
        ), 1):
            ra = re.search(r"R\d{6}", self.cli("start", "--open-run", "--actor", f"a{idx}").stdout).group(0)
            rb = re.search(r"R\d{6}", self.cli("start", "--open-run", "--actor", f"b{idx}").stdout).group(0)
            self.cli("propose", "--run", ra, "--tier", "2", "--new-subject", "--key", k, "--text", a_txt)
            pb = re.search(r"R\d{6}-Q\d{3}", self.cli(
                "propose", "--run", rb, "--tier", "2", "--new-subject", "--key", k, "--text", b_txt
            ).stdout).group(0)
            self.cli("sync", "--run", ra)
            self.cli("sync", "--run", rb)
            cid = sorted((self.bdir() / "conflicts").glob("C*.json"))[-1].stem
            conflicts.append((cid, k, pb))

        # Advance live memory past the conflict snapshots on both keys.
        self.save("move-one", "k.one", "One Latest.")
        _, two_latest = self.save("move-two", "k.two", "Two Latest.")
        live_head = self.state()["head_revision"]
        live_hash = two_latest["token"].split(":", 2)[2]

        c_dismiss, _, p_old = conflicts[0]
        c_current, _, _ = conflicts[1]

        # Old proposal choice remains refused after live movement.
        refused = self.cli("resolve", c_dismiss, "--choose", p_old, "--human-approved", check=False)
        self.assertEqual(refused.returncode, 2)
        self.assertIn("memory changed after this question was raised", refused.stderr)

        # --choose dismiss succeeds after movement without altering live memory.
        self.cli("resolve", c_dismiss, "--choose", "dismiss", "--human-approved")
        self.assertIn("One Latest.", self.cli("get", "--key", "k.one").stdout)

        # --choose current succeeds after movement and binds to the actual live revision/hash.
        self.assertEqual(
            self.cli("resolve", c_current, "--choose", "current", "--human-approved",
                     check=False).returncode, 2
        )
        self.cli("resolve", c_current, "--choose", "current", "--human-approved",
                 "--observed", two_latest["token"])
        res_cur = json.loads((self.bdir() / "resolutions" / f"{c_current}.json").read_text("utf-8"))
        self.assertEqual(res_cur["status"], "resolved")
        self.assertEqual(res_cur["revision_after"], live_head)
        self.assertEqual(res_cur["kept_hash"], live_hash)
        self.assertIn("Two Latest.", res_cur["kept_line"])
        self.assertIn("Two Latest.", self.cli("get", "--key", "k.two").stdout)
        self.assertIn("PASSED", self.cli("doctor", "--live").stdout)

    def test_resolve_proposal_with_settles_creates_settlement(self):
        key = "offer.terms"
        self.save("seed-owner", key, "Standard 14-day terms.", new_subject=True, source="user", trust="confirmed")
        rc, held_res = self.save("agent-suggest", key, "Proposed 30-day terms.")
        self.assertEqual(rc, 1)
        held_id = held_res["proposal"]

        r1 = re.search(r"R\d{6}", self.cli("start", "--open-run", "--actor", "u1").stdout).group(0)
        r2 = re.search(r"R\d{6}", self.cli("start", "--open-run", "--actor", "u2").stdout).group(0)
        p1 = re.search(r"R\d{6}-Q\d{3}", self.cli(
            "propose", "--run", r1, "--tier", "2", "--key", key, "--text", "21-day terms.",
            "--source", "user", "--trust", "confirmed", "--settles", held_id,
        ).stdout).group(0)
        self.cli(
            "propose", "--run", r2, "--tier", "2", "--key", key, "--text", "7-day terms.",
            "--source", "user", "--trust", "confirmed",
        )
        self.cli("sync", "--run", r2)
        self.cli("sync", "--run", r1)
        cid = sorted((self.bdir() / "conflicts").glob("C*.json"))[-1].stem

        self.cli("resolve", cid, "--choose", p1, "--human-approved")
        self.assertTrue((self.bdir() / "settlements" / f"{held_id}.json").exists())
        self.assertEqual(json.loads(self.cli("held", "--json").stdout)["total"], 0)
        self.assertIn("PASSED", self.cli("doctor", "--live").stdout)

    def test_held_command_and_status_held_without_start_prompt(self):
        held_pids = []
        for idx in range(6):
            key = f"tone.style.{idx}"
            self.save(f"owner-{idx}", key, f"Direct rule {idx}.", tier=1, new_subject=True, source="user", trust="confirmed")
            rc, held = self.save(f"agent-{idx}", key, f"Chatty suggestion {idx}.", tier=1)
            self.assertEqual(rc, 1)
            held_pids.append(held["proposal"])

        start_txt = self.cli("start", "--actor", "reader").stdout
        for pid in held_pids:
            self.assertNotIn(pid, start_txt)
        self.assertNotIn("Chatty suggestion", start_txt)

        held_tsv = self.cli("held")
        self.assertIn("Chatty suggestion 0.", held_tsv.stdout)
        self.assertIn(held_pids[0], held_tsv.stdout)

        held_json = json.loads(self.cli("held", "--json").stdout)
        self.assertEqual(held_json["total"], 6)
        self.assertEqual([row["proposal_id"] for row in held_json["held"]], held_pids)

        # status caps at 5 unless --held is given, which shows all 6.
        status_default = self.cli("status")
        self.assertIn("Held candidates: 6", status_default.stdout)
        self.assertEqual(status_default.stdout.count("  held "), 5)

        status_held = self.cli("status", "--held")
        self.assertEqual(status_held.stdout.count("  held "), 6)
        for pid in held_pids:
            self.assertIn(pid, status_held.stdout)

        for idx, pid in enumerate(held_pids):
            self.cli("dismiss-held", pid, "--summary", f"Owner rejected {idx}.", "--human-approved")
        self.assertEqual(json.loads(self.cli("held", "--json").stdout)["total"], 0)

    # ------------------------------------------------------------------
    # Area 3: Practical retrieval & small save contract fixes
    # ------------------------------------------------------------------

    def test_search_and_recall_json_emit_token_on_hot_and_cold(self):
        self.cli("doctor", "--live")
        # Write one subject, then lower hot_max_bytes enough via normal state setup? No, fill buffer cleanly.
        self.save("cold-target", "cold.special", "Amber fox waits outside.", new_subject=True, extra=["--importance", "1"])
        # Push hot memory to cool cold.special cleanly.
        pad = "Pad detail " + ("x" * 440)
        for i in range(110):
            self.save(f"pad-{i:03d}", f"pad.k{i:03d}", pad, new_subject=True, extra=["--importance", "5"])
            if self.get_json("cold.special")[1]["matches"][0]["location"] == "COLD":
                break
        cold_row = self.get_json("cold.special")[1]["matches"][0]
        self.assertEqual(cold_row["location"], "COLD")
        self.save("hot-target", "hot.special", "Amber owl stays warm.", new_subject=True, extra=["--importance", "5"])
        self.cli("doctor", "--live")

        for cmd in (
            ("search", "--query", "Amber", "--current", "--json"),
            ("recall", "--query", "Amber", "--current", "--json"),
            ("search", "--query", "Amber", "--json"),
            ("recall", "--query", "Amber", "--audit", "--json"),
        ):
            payload = json.loads(self.cli(*cmd).stdout)
            locs = {m["key"]: m for m in payload["matches"]}
            self.assertIn("hot.special", locs)
            self.assertIn("cold.special", locs)
            self.assertRegex(locs["hot.special"]["token"], r"^V\d{6}:hot:[0-9a-f]{64}$")
            self.assertRegex(locs["cold.special"]["token"], r"^V\d{6}:cold:[0-9a-f]{64}$")

        # Token returned by search --json works directly with save --observed.
        cold_tok = json.loads(self.cli("search", "--query", "Amber", "--current", "--json").stdout)
        cold_match = next(m for m in cold_tok["matches"] if m["key"] == "cold.special")
        rc, updated = self.save("use-search-tok", "cold.special", "Amber fox returned updated.", observed=cold_match["token"])
        self.assertEqual(rc, 0)
        self.assertEqual(updated["result"], "accepted")

    def test_unicode_contractions_possessives_filler_current_and_history_order(self):
        self.save("u1", "locale.note", "Owner's München café cancellation rule holds.", new_subject=True)
        self.save("filler-only", "meta.question", "What is this policy about?", new_subject=True)

        # Unicode + possessive/contraction normalization on search and recall --current.
        res_uni = self.cli("search", "--query", "München", "--current", "--json")
        self.assertEqual(res_uni.returncode, 0)
        self.assertEqual(json.loads(res_uni.stdout)["matches"][0]["key"], "locale.note")

        res_poss = self.cli("search", "--query", "What's the owner's café rule?", "--current", "--json")
        self.assertEqual(res_poss.returncode, 0)
        self.assertEqual(json.loads(res_poss.stdout)["matches"][0]["key"], "locale.note")

        # All-filler query falls back safely instead of failing with token-count error.
        res_filler = self.cli("search", "--query", "what is this", "--current", "--json")
        self.assertEqual(res_filler.returncode, 0)
        self.assertIn("meta.question", [m["key"] for m in json.loads(res_filler.stdout)["matches"]])

        # --current excludes replaced HISTORY and newest-first ordering on --history.
        self.save("hist-1", "story.line", "Chapter one alpha.", new_subject=True)
        self.save("hist-2", "story.line", "Chapter two beta.", observed=self.key_token("story.line"))
        self.save("hist-3", "story.line", "Chapter three gamma.", observed=self.key_token("story.line"))

        miss_cur = self.cli("search", "--query", "alpha", "--current", "--json", check=False)
        self.assertEqual(miss_cur.returncode, 1)
        hit_all = self.cli("search", "--query", "alpha", "--json")
        self.assertEqual(json.loads(hit_all.stdout)["matches"][0]["location"], "HISTORY")

        _, hist = self.get_json("story.line", history=True)
        texts = [m["text"] for m in hist["matches"]]
        self.assertEqual(texts, ["Chapter three gamma.", "Chapter two beta.", "Chapter one alpha."])

    def test_tier3_close_supported_via_save_and_propose(self):
        _, ev_saved = self.save("ev-seed", "ev.seed", "Saw burst retries cause 429.", new_subject=True)
        ev1 = ev_saved["run"] + "-E001"
        rc_create, created = self.save(
            "p-create-1", "pattern.one", "Retrying too fast causes rate limits.",
            tier=3, new_subject=True,
            extra=["--confidence", "emerging", "--observations", "2", "--evidence", ev1, "--falsifier", "No 429s under burst."],
        )
        self.assertEqual(rc_create, 0)
        engine = load_engine("pattern_validation")
        path = self.bdir() / "proposals" / (created["proposal"] + ".json")
        proposal = json.loads(path.read_text("utf-8"))
        engine.validate_proposal(proposal, self.state())
        for invalid in ({"operation": "touch"}, {"evidence": []},
                        {"falsifier": ""}, {"pattern_id": "bad"}):
            with self.subTest(invalid=invalid), self.assertRaises(engine.BimriError):
                engine.validate_proposal(dict(proposal, **invalid), self.state())
        rc, closed = self.save(
            "p-close-1", "pattern.one", "", tier=3, operation="close",
            extra=["--rationale", "Falsified after fixing backoff."],
        )
        self.assertEqual(rc, 0)
        self.assertEqual(closed["result"], "accepted")
        rc_get, _ = self.get_json("pattern.one")
        self.assertEqual(rc_get, 1)

        # Also test legacy propose --operation close on Tier 3.
        run = re.search(r"R\d{6}", self.cli("start", "--open-run", "--actor", "pat").stdout).group(0)
        self.cli(
            "propose", "--run", run, "--operation", "set", "--tier", "3", "--new-subject",
            "--key", "pattern.two", "--text", "Weekend jobs spike latency.",
            "--confidence", "emerging", "--observations", "1", "--evidence", ev1, "--falsifier", "Flat weekend p99.",
        )
        self.cli("sync", "--run", run)
        self.cli(
            "propose", "--run", run, "--operation", "close", "--tier", "3",
            "--key", "pattern.two", "--rationale", "Falsified.",
        )
        self.cli("close", "--run", run, "--outcome", "success", "--summary", "Retired falsified pattern.")
        self.assertIn("PASSED", self.cli("doctor", "--live").stdout)

    def test_head_token_allows_save_after_unchanged_hot_entry_cooled(self):
        self.save("target-hot", "cool.target", "Cool me unchanged.", new_subject=True, extra=["--importance", "1"])
        brief = self.start_json("observer")
        head_token = brief["token"]
        self.assertRegex(head_token, r"^V\d{6}:head:[0-9a-f]{64}$")

        # Push target-hot unchanged into cold_current.
        pad = "Cushion " + ("p" * 440)
        for i in range(110):
            self.save(f"push-{i:03d}", f"push.k{i:03d}", pad, new_subject=True, extra=["--importance", "5"])
            if self.get_json("cool.target")[1]["matches"][0]["location"] == "COLD":
                break
        self.assertEqual(self.get_json("cool.target")[1]["matches"][0]["location"], "COLD")

        # Because cool.target was HOT at observation and cooled unchanged, head_token works!
        rc, saved = self.save("save-after-cool", "cool.target", "Updated via brief head token.", observed=head_token)
        self.assertEqual(rc, 0)
        self.assertEqual(saved["result"], "accepted")

        # Contrast: observing start --json AFTER cool2 is already COLD still yields stale on V*:head:*.
        self.save("target-already-cold", "cold.already", "Starts cold.", new_subject=True, extra=["--importance", "1"])
        for i in range(110):
            self.save(f"push2-{i:03d}", f"push2.k{i:03d}", pad, new_subject=True, extra=["--importance", "5"])
            if self.get_json("cold.already")[1]["matches"][0]["location"] == "COLD":
                break
        late_brief = self.start_json("late-observer")
        rc_stale, stale_res = self.save(
            "save-already-cold", "cold.already", "Should be stale.", observed=late_brief["token"]
        )
        self.assertEqual(rc_stale, 1)
        self.assertEqual(stale_res["result"], "stale")

    def test_tags_empty_string_clears_tags_while_omitted_tags_inherits(self):
        self.save("t-1", "tagged.item", "Initial text.", new_subject=True, extra=["--tags", "alpha,beta"])
        rc_inh, _ = self.save("t-2", "tagged.item", "Inherited text.")
        self.assertEqual(rc_inh, 0)
        _, row_inh = self.get_json("tagged.item")
        self.assertEqual(row_inh["matches"][0]["tags"], ["alpha", "beta"])

        rc_clr, _ = self.save("t-3", "tagged.item", "Cleared text.", extra=["--tags", ""])
        self.assertEqual(rc_clr, 0)
        _, row_clr = self.get_json("tagged.item")
        self.assertEqual(row_clr["matches"][0]["tags"], [])

    def test_non_head_observed_revision_ahead_of_head_refused(self):
        head = self.state()["head_revision"]
        fake_tok = f"V{head + 50:06d}:absent"
        res = self.cli(
            "save", "--request", "future-rev", "--observed", fake_tok,
            "--tier", "2", "--new-subject", "--key", "future.k", "--text", "Impossible future base.",
            check=False,
        )
        self.assertEqual(res.returncode, 2, res.stdout + res.stderr)
        self.assertIn("names no accepted revision", res.stderr)
        self.assertEqual(self.state()["head_revision"], head)


if __name__ == "__main__":
    unittest.main()
