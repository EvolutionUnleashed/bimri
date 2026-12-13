"""Read release fixtures without hiding Git failures in a checkout."""

import re
import subprocess
import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]


def release_bytes(commit, filename=None, timeout=60):
    """Read one file or the full tar archive from a pinned release."""
    if not re.fullmatch(r"[0-9a-f]{7,40}", commit):
        raise AssertionError(f"invalid release commit: {commit!r}")
    try:
        # An unpacked archive may itself be inside an unrelated checkout.
        (REPOSITORY / ".git").lstat()
    except FileNotFoundError:
        raise unittest.SkipTest("release history unavailable in source archive")
    git = ["git", "-c", f"safe.directory={REPOSITORY.as_posix()}"]
    options = dict(cwd=REPOSITORY, capture_output=True, timeout=timeout)
    # The batch protocol reports an absent object separately from a command
    # failure. Never infer that history is missing from show/archive errors.
    probe = subprocess.run(git + ["cat-file", "--batch-check"], **options,
                           input=(commit + "\n").encode("ascii"), check=True)
    if probe.stdout.strip() == f"{commit} missing".encode("ascii") and not probe.stderr:
        raise unittest.SkipTest(f"release commit {commit} missing in this checkout")
    command = (["archive", "--format=tar", commit] if filename is None
               else ["show", f"{commit}:{filename}"])
    result = subprocess.run(git + command, **options)
    if result.returncode:
        raise AssertionError(f"git {command} exited {result.returncode}: {result.stderr!r}")
    return result.stdout
