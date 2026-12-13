"""Current search constraints and save retries across the ticket boundary."""

import datetime as dt
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

if __package__:
    from . import test_v523_patch as fixture
    from .release_history import release_bytes
else:
    import test_v523_patch as fixture
    from release_history import release_bytes


class RetrievalReplayTest(unittest.TestCase):
    def setUp(self):
        self.store = fixture.V523PatchTest()
        self.addCleanup(self.store.doCleanups)
        self.store.setUp()

    def test_current_search_requires_the_region_and_unicode_words(self):
        self.store.save("eu", "policy.refunds", "EU refunds take five days in München.",
                        new_subject=True, source="user", trust="confirmed", check=True)

        def check(query, expected, *options):
            for command in ("search", "recall"):
                with self.subTest(command=command, query=query, options=options):
                    result = self.store.cli(command, "--current", "--query", query,
                                            "--json", *options, check=False)
                    self.assertEqual(result.returncode, 0 if expected else 1, result.stderr)
                    self.assertEqual([m["key"] for m in json.loads(result.stdout)["matches"]],
                                     expected)

        check("EU refunds", ["policy.refunds"])
        check("US refunds", [])
        check("IN refunds", [])
        for command in ("search", "recall"):
            # "user" in the source must not act as a US match in history.
            result = self.store.cli(command, "--query", "US refunds", "--json", check=False)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(json.loads(result.stdout)["matches"], [])
        self.store.save("it", "policy.italy", "Refunds take six days in Milano.",
                        extra=["--tags", "it"], new_subject=True, check=True)
        check("IT refunds", ["policy.italy"])
        for query, expected in (("IT refunds", ["policy.italy"]), ("IN refunds", [])):
            result = self.store.cli("search", "--query", query, "--json", check=False)
            self.assertEqual([m["key"] for m in json.loads(result.stdout)["matches"]], expected)
        self.store.save("us", "policy.terms", "Refunds take two days in Boston.",
                        extra=["--tags", "us"], new_subject=True, check=True)
        check("US refunds", ["policy.terms"])
        check("What are the EU refunds in MÜNCHEN?", ["policy.refunds"])
        check("us refunds München", [], "--audit")
        check("US refunds Boston", ["policy.terms"], "--audit")

    def test_capitalized_questions_preserve_word_and_region_constraints(self):
        def check(command, query, expected, *options):
            with self.subTest(command=command, query=query, options=options):
                result = self.store.cli(command, "--query", query, "--json",
                                        *options, check=False)
                self.assertEqual(result.returncode, 0 if expected else 1, result.stderr)
                self.assertEqual([m["key"] for m in json.loads(result.stdout)["matches"]],
                                 expected)

        self.store.save("price", "pricing.studio", "The Studio price is USD 345 per year.",
                        new_subject=True, check=True)
        self.store.save("card", "policy.refunds", "Refunds are paid to the card in five days. It takes time.",
                        new_subject=True, check=True)
        # There is no matching regional rule yet. A preposition or pronoun
        # in the general rule must never substitute for the requested code.
        for query in ("IN REFUNDS", "REFUNDS (IT)", "REFUNDS IN IT", "IT REFUNDS TO THE CARD"):
            for mode in ((), ("--current",)):
                check("search", query, [], *mode)
        self.store.save("italy", "policy.italy", "Refunds take six days in Milano.",
                        extra=["--tags", "it"], new_subject=True, check=True)
        self.store.save("india", "policy.india", "IN REFUNDS TAKE TWO DAYS.",
                        new_subject=True, check=True)
        self.store.save("stock", "product.stock", "What is this stock number?",
                        new_subject=True, check=True)

        for audit in ((), ("--audit",)):
            check("recall", "WHAT IS THE PRICE", ["pricing.studio"], "--current", *audit)
            check("search", "REFUNDS TO THE CARD", ["policy.refunds"], *audit)
            check("search", "REFUNDS TO THE CARD", ["policy.refunds"], "--current", *audit)
            check("recall", "WHAT IS THE US PRICE", [], "--current", *audit)
        # Literal search still requires all the words, including "what".
        check("search", "WHAT IS THE PRICE", [])
        check("recall", "IS IT IN STOCK?", ["product.stock"], "--current")
        check("recall", "IS IT USD 345", ["pricing.studio"], "--current")
        check("recall", "IS STUDIO PRICE USD 345", ["pricing.studio"], "--current")
        check("recall", "IN FIVE DAYS REFUNDS ARE PAID TO THE CARD", ["policy.refunds"], "--current")
        check("recall", "DO WE PRICE THE STUDIO", ["pricing.studio"], "--current")
        check("search", "WHAT IS THIS", ["product.stock"], "--current")
        check("search", "What are the IN refunds?", ["policy.india"], "--current")
        check("recall", "WHAT ARE THE IN REFUNDS?", ["policy.india"], "--current", "--limit", "1")
        check("search", "WHAT ARE THE IT REFUNDS?", ["policy.italy"], "--current", "--audit")
        check("recall", "WHAT ARE REFUNDS ( IN )?", ["policy.india"], "--current")
        check("recall", "REFUNDS (IN) (IT)", [], "--current")
        for mode in ((), ("--current",)):
            check("search", "IN", ["policy.india"], *mode)
            check("search", "IN REFUNDS", ["policy.india"], *mode)
            check("search", "IT REFUNDS", ["policy.italy"], *mode)
            check("search", "REFUNDS (IT)", ["policy.italy"], *mode)
            check("search", "REFUNDS (IN)", ["policy.india"], *mode)
            check("search", "REFUNDS IN IT", ["policy.italy"], *mode)
            check("search", "US REFUNDS", [], *mode)

    def compact(self, root, count):
        engine = fixture.load_engine("replay")
        paths = engine.Paths(root)
        future = dt.date.fromisoformat(engine.today()) + dt.timedelta(days=10)
        with patch.object(engine, "today", return_value=future.isoformat()), engine.engine_lock(paths):
            self.assertEqual(engine.compact_save_tickets(paths)["compacted"], count)

    def test_clear_and_inherit_are_distinct_before_and_after_compaction(self):
        key = "offer.terms"
        self.store.save("seed", key, "14 days.", new_subject=True,
                        extra=["--tags", "keep"], check=True)
        retries = []
        for request, text, flags, changed, expected in (
            ("inherit", "21 days.", [], ["--tags", ""], ["keep"]),
            ("clear", "30 days.", ["--tags", ""], [], []),
        ):
            args = ["save", "--request", request, "--key", key, "--tier", "2",
                    "--text", text, "--observed", self.store.key_token(key), "--json"]
            saved = json.loads(self.store.cli(*args, *flags).stdout)
            self.assertEqual(saved["result"], "accepted")
            self.assertEqual(self.store.get_json(key)[1]["matches"][0]["tags"], expected)
            retries.append((args + flags, args + changed))

        head = self.store.state()["head_revision"]
        for compacted in (False, True):
            if compacted:
                self.compact(self.store.root, 3)
            for same, changed in retries:
                with self.subTest(request=same[2], compacted=compacted):
                    replay = json.loads(self.store.cli(*same).stdout)
                    self.assertTrue(replay["replayed"])
                    self.assertEqual(replay["result"], "accepted")
                    refused = self.store.cli(*changed, check=False)
                    self.assertEqual(refused.returncode, 2)
                    self.assertIn("different content", refused.stdout + refused.stderr)
                    self.assertEqual(self.store.state()["head_revision"], head)

    def test_v522_interrupted_inheritance_and_compacted_replay(self):
        prior = release_bytes("50122e3", "bimri-engine.py")
        engine = self.store.workspace / "v522.py"
        engine.write_bytes(prior)
        worker = fixture.REPOSITORY / "tests" / "crash_worker.py"
        for stage, exit_code in (("ticket", 121), ("epoch", 123)):
            with self.subTest(stage=stage):
                root = self.store.workspace / stage
                root.mkdir()
                old = [sys.executable, str(engine), "--root", str(root)]
                subprocess.run(old + ["doctor", "--live"], cwd=root, check=True, capture_output=True)
                key = "policy.terms"
                seed = subprocess.run(old + ["save", "--request", "seed", "--key", key,
                                      "--new-subject", "--tier", "2", "--observed", "V000000:absent",
                                      "--text", "7 days.", "--tags", "keep", "--json"],
                                      cwd=root, check=True, capture_output=True)
                update = ["save", "--request", "update", "--key", key, "--tier", "2",
                          "--text", "14 days.", "--observed", json.loads(seed.stdout)["token"], "--json"]
                crash = subprocess.run([sys.executable, str(worker), str(engine),
                                        "save_crash_after_" + stage, str(root), *update],
                                       cwd=root, capture_output=True, timeout=60)
                self.assertEqual(crash.returncode, exit_code, crash.stderr + crash.stdout)
                resumed = json.loads(self.store.cli(*update, root=root).stdout)
                self.assertEqual(resumed["result"], "accepted")
                entry = self.store.get_json(key, root=root)[1]["matches"][0]
                self.assertEqual((entry["text"], entry["tags"]), ("14 days.", ["keep"]))
                self.assertTrue(json.loads(self.store.cli(*update, root=root).stdout)["replayed"])
                self.compact(root, 2)
                self.assertTrue(json.loads(self.store.cli(*update, root=root).stdout)["replayed"])


if __name__ == "__main__":
    unittest.main()
