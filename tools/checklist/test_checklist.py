"""Black-box tests for the packaged command, optionally with a real Track v1 CLI."""

import argparse
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

parser = argparse.ArgumentParser()
parser.add_argument("tool", type=Path)
parser.add_argument("--track", type=Path)
options = parser.parse_args()
tool = options.tool.resolve(strict=True)


class Checklist(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.vault = self.root / "vault"
        self.config = self.root / "config.yml"
        self.config.touch()
        self.env = {
            "HOME": str(self.root),
            "PATH": str(self.root),
            "TRACK_CONFIG": str(self.config),
            "TRACK_VAULT": str(self.vault),
            "TRACK_CACHE_DIR": str(self.root / "cache"),
        }
        self.file = self.root / "todo.md"
        self.out = self.root / "review.md"

    def call(self, *args, error=False):
        result = subprocess.run([tool, *args], cwd=self.root, env=self.env, capture_output=True, check=False)
        if error:
            self.assertNotEqual(result.returncode, 0, args)
            self.assertFalse(result.stdout)
            self.assertNotIn(b"Traceback", result.stderr)
            return result.stderr.decode()
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_explicit_scope_and_complete_reads(self):
        self.file.write_text("- [ ] Visible")
        for args in (
            [],
            ["--a"],
            ["--all", "--file", self.file],
            ["--file", self.file, "--id", "2"],
            ["--file", self.file, "--vault", "team"],
            ["--id", "0"],
            ["--file", self.file, "--state", "later"],
        ):
            self.call("list", *args, error=True)
        for invalid in (b"\xff", b"oops\0"):
            self.out.write_bytes(invalid)
            self.call("list", "--file", self.file, "--file", self.out, error=True)
        self.call("list", "--file", self.file, "--file", "missing", error=True)
        self.out.write_text("nothing to do")
        docs = self.call("list", "--file", self.file, "--file", self.out)["documents"]
        self.assertEqual([doc["path"] for doc in docs], [str(self.file), str(self.out)])
        self.assertEqual(docs[1]["items"], [])

    def test_only_plain_checkboxes(self):
        self.file.write_text(
            "---\n- [ ] metadata\n---\n\n    - [ ] code\n\n"
            "- [ ] Parent\n  - [x] Child\n    - [ ] Nested\n"
            "  ~~~md\n  - [ ] example\n  ~~~\n\n"
            "- [>] WIP\n- [X] Legacy\n> - [ ] Quote\n\n"
            "<!--\n- [ ] Comment\n-->\n"
            "- [ ]missing space\n* [ ] Star\n- [-] Cancelled\n"
            "```\n- [ ] fenced\n```\n"
        )
        args = ["--file", self.file]
        items = self.call("list", *args)["documents"][0]["items"]
        self.assertEqual([i["line"] for i in items], [7, 8, 9])
        done = self.call("list", *args, "--state", "done")["documents"][0]["items"]
        self.assertEqual(done, [{"line": 8, "state": "done", "text": "Child"}])
        for line in (5, 11, 14, 15, 23, 25, 999):
            self.call("preview", *args, "--line", str(line), "--to", "done", error=True)
        self.call("preview", *args, "--line", "7", "--to", "open", error=True)
        self.call("preview", *args, "--line", "7", "--to", "blocked", error=True)

    def test_stage_preserves_bytes_and_reopens(self):
        body = "\ufeff- [ ] Parent\r\n  - [x] 子 [[Project]] ^link  \r\n- [?] keep\u2028this\n- [ ] End"
        self.file.write_bytes(body.encode())
        args = ["--file", self.file, "--line", "2", "--to", "open"]
        preview = self.call("preview", *args)
        self.assertEqual(preview["before"], "  - [x] 子 [[Project]] ^link  ")
        self.assertEqual(preview["after"], "  - [ ] 子 [[Project]] ^link  ")
        self.assertFalse(self.out.exists())
        apply = ["apply", *args, "--expect", preview["token"], "--out"]
        self.call(*apply, self.file, error=True)
        link = self.root / "dangling"
        link.symlink_to(self.out)
        self.call(*apply, link, error=True)
        self.assertFalse(self.out.exists())
        result = self.call(*apply, self.out)
        self.assertEqual(result["copy"], str(self.out))
        self.assertEqual(self.out.read_bytes(), body.replace("[x]", "[ ]").encode())
        self.assertEqual(self.out.stat().st_mode & 0o077, 0)
        self.out.write_text("other work")
        self.call(*apply, self.out, error=True)
        self.assertEqual(self.out.read_text(), "other work")
        self.assertEqual(self.file.read_bytes(), body.encode())

    def test_reject_stale_or_retargeted_preview(self):
        body = "- [ ] TODO\n- [ ] TODO\n- [x] done"
        self.file.write_text(body)
        other = self.root / "same.md"
        other.write_text(body)
        args = ["--file", self.file, "--line", "1", "--to", "done"]
        token = self.call("preview", *args)["token"]
        self.call("apply", *args, "--out", self.out, error=True)
        self.call("preview", *args, "--file", other, error=True)
        for path, line, state in ((other, "1", "done"), (self.file, "2", "done"), (self.file, "3", "open")):
            self.call(
                "apply",
                "--file",
                path,
                "--line",
                line,
                "--to",
                state,
                "--expect",
                token,
                "--out",
                self.out,
                error=True,
            )
        for changed in (body + "\nmore", "new\n" + body, body.replace("[ ]", "[?]")):
            self.file.write_text(changed)
            message = self.call("apply", *args, "--expect", token, "--out", self.out, error=True)
            self.assertIn("preview again", message)
            self.assertEqual(self.file.read_text(), changed)
        self.assertFalse(self.out.exists())

    def test_incomplete_track_response(self):
        self.vault.mkdir()
        stub = self.root / "track"
        stub.write_text(
            f"#!{sys.executable}\n"
            "import json, os, sys\n"
            "if sys.argv[1:] == ['vault', 'current']:\n"
            "    print(json.dumps({'path': os.environ['TRACK_VAULT']}))\n"
            "else:\n"
            "    print(os.environ['RESPONSE'])\n"
        )
        stub.chmod(0o700)
        self.file.write_text("- [ ] outside")
        for response in (
            {"notes": [], "read_state": {"partial": True}},
            {"notes": None},
            {"notes": [{"note_id": 1, "title": "outside", "path": str(self.file)}]},
        ):
            self.env["RESPONSE"] = json.dumps(response)
            self.call("list", "--all", error=True)

    def track_fixture(self):
        binary = options.track.resolve(strict=True)
        (self.root / "track").symlink_to(binary)

        def track(*args, body=b""):
            result = subprocess.run(
                [binary, *args], input=body, cwd=self.root, env=self.env, capture_output=True, check=False
            )
            self.assertEqual(result.returncode, 0, f"{binary} {args[0]} failed\n{result.stderr.decode()}")
            return json.loads(result.stdout)

        self.assertEqual(track("vault", "current")["path"], str(self.vault))
        return track

    @unittest.skipUnless(options.track, "pass --track for a disposable Track vault")
    def test_imported_markdown(self):
        track = self.track_fixture()
        source = self.root / "markdown"
        source.mkdir()
        original = "---\ntitle: 予定\n---\n\n- [ ] 詳細は [[参考]]\n~~~\n- [ ] example\n~~~\n"
        (source / "plans.md").write_text(original, encoding="utf-8")
        (source / "data.md").write_text("# 参考\n", encoding="utf-8")
        command = ["import-dir", "--src", source, "--out", self.vault]
        plan = track(*command)
        result = track(*command, "--apply", plan["token"])
        ids = {item["source"]: str(item["id"]) for item in result["files"]}
        note_id = ids["plans.md"]
        link = f"[[id:{ids['data.md']}|参考]]"
        imported = original.replace("[[参考]]", link)
        args = ["--id", note_id]
        doc = self.call("list", *args)["documents"][0]
        self.assertEqual(doc["items"], [{"line": 5, "state": "open", "text": "詳細は " + link}])
        args += ["--line", "5", "--to", "done"]
        preview = self.call("preview", *args)
        self.call("apply", *args, "--expect", preview["token"], "--out", self.out)
        self.assertEqual(self.out.read_bytes(), imported.replace("[ ]", "[x]", 1).encode())
        self.assertEqual(track("cite", "--id", note_id)["body"], imported)
        self.assertEqual((source / "plans.md").read_bytes(), original.encode())

    @unittest.skipUnless(options.track, "pass --track for a disposable Track vault")
    def test_track_vault(self):
        track = self.track_fixture()
        track("init")
        self.assertEqual(self.call("list", "--all"), {"documents": []})
        self.config.write_text(f"vaults:\n  demo: {self.vault}\n")
        page = track(
            "new", "--kind", "page", "--id", "11", "--title", "Plans", body=b"- [ ] Buy milk\n- [~] Wait\n"
        )
        track("new", "--kind", "record", "--id", "12", "--title", "Log", body=b"- [x] Read\n")
        docs = self.call("list", "--vault", "demo", "--all")["documents"]
        self.assertEqual({d["id"] for d in docs}, {11, 12})
        docs = self.call("list", "--id", "12", "--id", "11")["documents"]
        self.assertEqual([d["title"] for d in docs], ["Log", "Plans"])
        self.assertEqual(docs[1]["items"], [{"line": 1, "state": "open", "text": "Buy milk"}])
        self.call("list", "--id", "11", "--id", "999", error=True)
        self.call("list", "--vault", "absent", "--all", error=True)
        args = ["--vault", "demo", "--id", "11", "--line", "1", "--to", "done"]
        preview = self.call("preview", *args)
        self.assertEqual(preview["path"], page["path"])
        apply = ["apply", *args, "--expect", preview["token"], "--out"]
        self.call(*apply, self.vault / "draft.md", error=True)
        self.call(*apply, self.out)
        self.assertEqual(self.out.read_bytes(), b"- [x] Buy milk\n- [~] Wait\n")
        self.assertEqual(track("cite", "--id", "11")["body"], "- [ ] Buy milk\n- [~] Wait\n")
        track("update", "--id", "11", body=b"- [ ] Buy milk\nChanged below\n")
        stale = self.root / "stale.md"
        self.call(*apply, stale, error=True)
        self.assertFalse(stale.exists())
        self.assertEqual(track("cite", "--id", "11")["body"], "- [ ] Buy milk\nChanged below\n")
        (self.vault / "page" / "33.md").symlink_to(self.root / "missing")
        message = self.call("list", "--all", error=True)
        self.assertIn("incomplete Track response", message)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
