"""Exercise the publication boundary with real files and a controlled link call."""

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from track_checklist import stage


class Stage(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.source = self.root / "todo.md"
        self.out = self.root / "review.md"
        self.raw = b"- [ ] original\n"
        self.source.write_bytes(self.raw)

    def publish(self, during_link):
        link = os.link

        def publish_copy(src, dst):
            link(src, dst)
            during_link()

        with patch("os.link", publish_copy):
            stage(self.out, {"path": str(self.source)}, self.raw, b"- [x] original\n")

    def test_edit_after_last_preflight_read(self):
        with self.assertRaisesRegex(ValueError, "source changed"):
            self.publish(lambda: self.source.write_bytes(b"new edits"))
        self.assertEqual(self.source.read_bytes(), b"new edits")
        self.assertEqual(list(self.root.iterdir()), [self.source])

    def test_failed_final_read(self):
        with self.assertRaises(FileNotFoundError):
            self.publish(self.source.unlink)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_replaced_copy_is_preserved(self):
        def replace():
            self.source.write_bytes(b"new edits")
            self.out.unlink()
            self.out.symlink_to(self.source)

        with self.assertRaises(ValueError):
            self.publish(replace)
        self.assertTrue(self.out.is_symlink())
        self.assertEqual(self.source.read_bytes(), b"new edits")

    def test_in_place_edits_are_preserved(self):
        def edit():
            self.source.write_bytes(b"new edits")
            self.out.write_bytes(b"edited copy")

        with self.assertRaises(ValueError):
            self.publish(edit)
        self.assertEqual(self.out.read_bytes(), b"edited copy")

    def test_success_requires_the_original_link(self):
        def replace():
            self.out.unlink()
            self.out.write_bytes(b"unrelated")

        with self.assertRaisesRegex(ValueError, "output changed"):
            self.publish(replace)
        self.assertEqual(self.out.read_bytes(), b"unrelated")


if __name__ == "__main__":
    unittest.main()
