"""Exercise the textlint lockfile guard offline."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("update-textlint-deps.py")


class LockfileTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root / "nix/textlint"
        self.folder.mkdir(parents=True)
        self.manifest = {"dependencies": {"textlint": "1.0.0"}}
        self.packages = {
            "": {"dependencies": {"textlint": "1.0.0"}},
            "node_modules/textlint": self.package("textlint"),
            "node_modules/indirect": self.package("indirect"),
        }

    @staticmethod
    def package(name):
        return {
            "version": "1.0.0",
            "resolved": f"https://registry.npmjs.org/{name}/-/{name}-1.0.0.tgz",
            "integrity": "sha512-" + "A" * 86 + "==",
        }

    def run_cli(self, *args, error=None):
        manifest = self.folder / "package.json"
        lock = self.folder / "package-lock.json"
        manifest.write_text(json.dumps(self.manifest))
        lock.write_text(json.dumps({"packages": self.packages}))
        before = {p: p.read_bytes() for p in self.folder.iterdir()}
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(self.root), *args],
            check=False, text=True, capture_output=True,
        )
        self.assertEqual({p: p.read_bytes() for p in self.folder.iterdir()}, before)
        self.assertFalse((self.root / "flake.nix").exists())
        if error is None:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_lockfile_update_needs_no_separate_hash(self):
        self.run_cli("--check")
        self.packages["node_modules/indirect"]["integrity"] = "sha512-" + "B" * 85 + "A=="
        self.run_cli()

    def test_manifest_and_lock_root_must_agree(self):
        self.manifest["dependencies"]["textlint"] = "2.0.0"
        self.run_cli("--check", error="disagree")

    def test_resolved_version_must_match_the_pin(self):
        self.packages["node_modules/textlint"]["version"] = "2.0.0"
        self.run_cli("--check", error="exact lockfile pin for textlint")

    def test_transitive_tarballs_need_both_inputs(self):
        for key in ("resolved", "integrity"):
            with self.subTest(key=key):
                package = self.packages["node_modules/indirect"]
                saved = package.pop(key)
                self.run_cli(error="node_modules/indirect")
                package[key] = saved


if __name__ == "__main__":
    unittest.main()
