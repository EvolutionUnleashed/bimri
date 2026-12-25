"""Every check there is, in groups that run side by side.

    python tests/run.py                    all of them, a few minutes
    python tests/run.py finding apps       only these files or groups
    python tests/run.py --part 2/3         one of three equal parts, for computers that share the work

LOUD=1 shows every check, not only the ones that failed. JOBS=4 runs four groups at a time. BIMRI_ENGINE checks
another copy of the program. KEEP=1 leaves the temporary folder where it is.
"""
import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SILENT = int(
    os.environ.get("SILENT", 400)
)  # after this many seconds without a word a group counts as stuck, however slow the computer is


def groups_in(path):
    """The names in a file's GROUPS list, without running the file."""
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "GROUPS":
            return [x.id for x in node.value.elts]
    return []


def main():
    args = sys.argv[1:]
    part = (1, 1)
    if "--part" in args:
        i = args.index("--part")
        part = tuple(int(x) for x in args[i + 1].split("/"))
        del args[i : i + 2]
    jobs = []
    for name in sorted(os.listdir(HERE)):
        if name.startswith("test_") and name.endswith(".py"):
            for group in groups_in(os.path.join(HERE, name)):
                if not args or name[5:-3] in args or group in args:
                    jobs.append((name, group))
    jobs = jobs[part[0] - 1 :: part[1]]
    if not jobs:
        sys.exit(
            "No file or group of checks is called that. They are the test_*.py files in tests/, and the names in each one's GROUPS."
        )
    temp = tempfile.mkdtemp(prefix="bimri-tests-")
    # a copy of the program as it is now, so that it can be worked on while the checks run
    engine = os.path.join(temp, "bimri.py")
    shutil.copyfile(os.environ.get("BIMRI_ENGINE") or os.path.join(os.path.dirname(HERE), "bimri.py"), engine)

    def run(job):
        name, group = job
        began = time.time()
        own = os.path.join(temp, name[5:-3] + "-" + group)  # no two groups can meet
        os.makedirs(own)
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
        env.update(BIMRI_TESTS=own, BIMRI_ENGINE=engine)
        command = [sys.executable, os.path.join(HERE, name), group]
        with open(own + ".txt", "w+b") as out:
            p = subprocess.Popen(command, stdout=out, stderr=subprocess.STDOUT, env=env)
            size, heard = 0, began
            while p.poll() is None and time.time() - heard < SILENT:
                time.sleep(0.1)
                if os.fstat(out.fileno()).st_size != size:
                    size, heard = os.fstat(out.fileno()).st_size, time.time()
            stuck = p.poll() is None
            if stuck:
                p.kill()
                p.wait()
            out.seek(0)
            said = out.read() + (b"\nNothing more came from it, and it was stopped." if stuck else b"")
        return job, said.decode("utf-8", "replace").replace("\r\n", "\n"), time.time() - began

    total = failed = 0
    began = time.time()
    slow = []
    with ThreadPoolExecutor(int(os.environ.get("JOBS") or min(8, os.cpu_count() or 2))) as pool:
        for (name, group), said, took in pool.map(run, jobs):
            m = re.search(r"(?m)^(\d+) checks, (\d+) failed$", said)
            n, bad = (int(m.group(1)), int(m.group(2))) if m else (0, 1)
            total += n
            failed += bad
            slow.append((took, group))
            title = "%s, %s" % (name[5:-3], group)
            if os.environ.get("LOUD"):
                print("== %s\n%s\n" % (title, said.rstrip()))
            if bad:
                print("%s: %s" % (title, m.group(0) if m else "it broke\n" + said[-1500:]))
                print(
                    "".join("  %s\n" % x.strip()[:1500] for x in said.split("\n") if x.startswith("  FAIL")),
                    end="",
                )
            sys.stdout.flush()
    if not os.environ.get("KEEP"):
        sys.path.insert(0, HERE)
        os.environ["BIMRI_TESTS"] = temp
        from helpers import wipe

        if not wipe(temp):
            print("Still held by another program: " + temp)
    longest = ", ".join("%s %.0f s" % (group, took) for took, group in sorted(slow, reverse=True)[:5])
    print(
        "%d checks in %d groups, %d failed, in %.0f s. The longest: %s."
        % (total, len(jobs), failed, time.time() - began, longest)
    )
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    if set(sys.argv[1:]) & {"-h", "--help"}:
        print(__doc__)
    else:
        main()
