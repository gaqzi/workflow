import unittest

from cli import main


class TestRun(unittest.TestCase):
    def test_dry_run_says_would_sync(self):
        self.assertIn("would sync", main.run(["--dry-run"]))

    def test_plain_run_says_synced(self):
        self.assertIn("synced", main.run([]))


if __name__ == "__main__":
    unittest.main()
