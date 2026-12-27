#!/usr/bin/env python3
"""Exercise the CLI examples in track-note-index-review in an isolated vault."""
import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path


NOTES = {
    701: ("page", "端末移行", "運用メモ"),
    711: ("page", "移行手順", "up:: [[端末移行]]\n\n## 準備\n鍵を確認する。"),
    712: ("record", "実機試験", "up:: [[端末移行]]\n\n印刷できた。 ^ok"),
    713: ("record", "雑記", "関連 [[端末移行]] と [[別表記]]\n\n## 所見\n一つ目。\n\n## 所見\n二つ目。"),
    714: ("page", "別表記", "up:: 端末移行"),
}


def check(binary, root):
    vault = root / "vault"
    config = root / "config.yaml"
    for directory in ("home", "config", "cache", "vault"):
        (root / directory).mkdir()
    env = {
        "PATH": os.defpath,
        "HOME": str(root / "home"),
        "XDG_CONFIG_HOME": str(root / "config"),
        "XDG_CACHE_HOME": str(root / "cache"),
        "TRACK_CONFIG": str(config),
        "TRACK_CACHE_DIR": str(root / "cache"),
        "TRACK_VAULT": str(vault),
    }
    registry = f"vaults:\n  review: {json.dumps(str(vault))}\n"
    config.write_text(registry, encoding="utf-8")

    def track(*args, name="review", error=False):
        result = subprocess.run(
            [binary, "--vault", name, *args], cwd=root, env=env,
            stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=15,
        )
        data = json.loads(result.stdout or result.stderr)
        if error:
            assert result.returncode != 0 and data.get("error"), (args, data)
        else:
            assert result.returncode == 0 and "error" not in data, (args, data)
        return data

    current = track("vault", "current")
    if current.get("name") != "review" or Path(current["path"]).resolve() != vault:
        raise SystemExit("Refusing to initialize a vault outside the fixture")
    track("init")
    for note_id, (kind, title, body) in NOTES.items():
        track("new", "--kind", kind, "--id", str(note_id), "--title", title, "--body", body)

    def documents():
        files = list(vault.glob("*/*.md")) + list((vault / ".track/notes").glob("*.yaml"))
        return {path: path.read_bytes() for path in files}

    def rows(entries):
        assert all(note["file_kind"] == "note" for note in entries)
        return {
            note["note_id"]: (Path(note["path"]).parent.name, note["title"])
            for note in entries
        }

    def review_parent():
        children = rows(track("nav", "--id", "701")["children"])
        assert children == {711: ("page", "移行手順"), 712: ("record", "実機試験")}
        assert track("nav", "--id", "712")["children"] == []
        return children

    def review_references():
        page = track("cite", "--id", "711", "--heading=準備", "--level", "2")
        assert (page["note_id"], page["start_line"], page["end_line"]) == (711, 3, 4)
        assert page["pinned"] is False
        assert track("resolve", "--term=移行")["found"] is False
        for note_id, selector, count in [
            ("711", ["--heading=準備", "--level", "3"], 0),
            ("712", ["--block=no"], 0),
            ("713", ["--heading=所見", "--level", "2"], 2),
        ]:
            failure = track("cite", "--id", note_id, *selector, error=True)
            assert f"(found {count})" in failure["error"], failure
        block = track("cite", "--id", "712", "--block=ok")
        assert (block["note_id"], block["start_line"], block["end_line"]) == (712, 3, 3)
        assert block["pinned"] is False

    baseline = documents()
    for note_id, (kind, _, _) in NOTES.items():
        assert vault / kind / f"{note_id}.md" in baseline
        assert vault / ".track/notes" / f"{note_id}.yaml" in baseline
    for _ in range(2):
        for note_id, (_, title, _) in NOTES.items():
            resolved = track("resolve", f"--term={title}")
            assert resolved["found"] is True and resolved["note_id"] == note_id
            meta = track("meta", "--id", str(note_id))
            assert (meta["id"], meta["title"]) == (note_id, title)
        children = review_parent()
        links = track("backlinks", "--id", "701")
        assert links["unavailable"] == []
        sources = rows(links["backlinks"])
        assert sources == {**children, 713: ("record", "雑記")}
        assert sources.keys() - children.keys() == {713}
        # The link in 713 was written before the target 714 existed. The current
        # index can omit this edge even though the title resolves and cite finds it.
        earlier = track("backlinks", "--id", "714")
        assert not earlier["unavailable"]
        assert set(rows(earlier["backlinks"])) <= {713}
        source = track("cite", "--id", "713")
        assert source["note_id"] == 713 and source["pinned"] is False
        assert "[[別表記]]" in source["body"]
        review_references()
        assert documents() == baseline, "a read changed a note or sidecar"

    unknown = track("vault", "current", name="missing", error=True)
    assert "unknown vault" in unknown["error"]
    track("meta", "--id", "799", error=True)

    # An unavailable registered vault makes backlink coverage uncertain.
    offline = f"  offline: {json.dumps(str(root / 'absent'))}\n"
    config.write_text(registry + offline, encoding="utf-8")
    incomplete = track("backlinks", "--id", "701")
    assert [entry["vault"] for entry in incomplete["unavailable"]] == ["offline"]
    assert review_parent() == children
    config.write_text(registry, encoding="utf-8")

    # A missing body must not be mistaken for a missing heading.
    body = vault / "page/711.md"
    saved = body.rename(root / "saved.md")
    failure = track("cite", "--id", "711", "--heading=準備", "--level", "2", error=True)
    assert "(found 0)" not in failure["error"]
    assert track("cite", "--id", "712", "--block=ok")["start_line"] == 3
    saved.rename(body)
    assert documents() == baseline


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track", type=Path, help="path to a reviewed Track v1 binary")
    binary = parser.parse_args().track.absolute()
    if not binary.is_file() or not os.access(binary, os.X_OK):
        parser.error(f"not run: Track CLI unavailable at {binary}")
    if not __debug__:
        parser.error("not run: enable Python assertions")
    with tempfile.TemporaryDirectory(prefix="track-index-review-") as tmp:
        check(binary, Path(tmp).resolve())
    print("Note index review: CLI checks passed (agent responses not exercised)")
