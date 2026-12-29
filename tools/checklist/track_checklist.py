"""Review and stage a one-character change to a Markdown checklist."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from markdown_it import MarkdownIt

MARK = {"open": " ", "done": "x"}
ITEM = re.compile(r"^[ \t]*- \[([ x])\](?:[ \t]+(.*)|$)")
MARKDOWN = MarkdownIt("commonmark")


def arguments():
    parser = argparse.ArgumentParser(prog="track-checklist", allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (
        ("list", "list checkboxes in selected documents"),
        ("preview", "review one change and get its token"),
        ("apply", "apply a preview to a new copy, leaving the source alone"),
    ):
        cmd = commands.add_parser(name, help=help_text, allow_abbrev=False)
        scope = cmd.add_mutually_exclusive_group(required=True)
        scope.add_argument("--file", action="append", type=Path, metavar="PATH")
        scope.add_argument("--id", action="append", type=int, metavar="N")
        cmd.add_argument("--vault", help="registered Track vault name")
        if name == "list":
            scope.add_argument("--all", action="store_true", help="all notes in this vault")
            cmd.add_argument("--state", choices=MARK)
        else:
            cmd.add_argument("--line", type=int, required=True, help="one-based line number")
            cmd.add_argument("--to", choices=MARK, required=True)
        if name == "apply":
            cmd.add_argument("--expect", required=True, help="token from preview")
            cmd.add_argument("--out", type=Path, required=True, help="new file for the copy")
    args = parser.parse_args()
    if args.vault is not None and (args.file or not args.vault.strip()):
        parser.error("--vault requires a name and a Track scope")
    if any(i <= 0 for i in args.id or []):
        parser.error("--id must be positive")
    if args.command != "list" and (len(args.file or args.id) != 1 or args.line <= 0):
        parser.error("select one source and one positive line number")
    return args


def track(vault, *command):
    prefix = ["track", "--vault", vault] if vault else ["track"]
    result = subprocess.run(
        prefix + list(command), stdin=subprocess.DEVNULL, capture_output=True, check=False
    )
    if result.returncode:
        raise ValueError((result.stderr or result.stdout).decode().strip() or "track failed")
    data = json.loads(result.stdout)
    if not isinstance(data, dict):
        raise TypeError("invalid Track response")
    if any(data.get(key) for key in ("error", "partial", "truncated", "unavailable", "read_state")):
        detail = result.stderr.decode().strip() or data.get("error")
        raise ValueError(f"incomplete Track response: {detail}" if detail else "incomplete Track response")
    return data


def source_path(value):
    path = Path(value).resolve(strict=True)
    if not path.is_file():
        raise ValueError(f"not a regular file: {path}")
    return path


def sources(args):
    if args.file:
        for path in args.file:
            yield {"path": str(source_path(path))}
        return

    current = track(args.vault, "vault", "current")
    if args.vault and current["name"] != args.vault:
        raise ValueError("unexpected Track vault")
    vault = Path(current["path"])
    if not vault.is_absolute():
        raise ValueError("expected an absolute Track vault path")
    vault = vault.resolve(strict=True)
    if args.id:
        notes = []
        for number in args.id:
            meta = track(args.vault, "meta", "--id", str(number))
            if meta["id"] != number:
                raise ValueError("unexpected note ID")
            notes.append({"note_id": number, "path": meta["path"], "title": meta["title"]})
    else:
        notes = track(args.vault, "notes", "--limit", "0")["notes"]
    if not isinstance(notes, list):
        raise TypeError("invalid note list")
    for note in notes:
        number = note["note_id"]
        path = source_path(note["path"])
        if type(number) is not int or number <= 0 or not path.is_relative_to(vault):
            raise ValueError("invalid note ID or path outside the selected vault")
        yield {"id": number, "title": note["title"], "vault": str(vault), "path": str(path)}


def items(lines):
    # Keep exact line endings and use the parser only to locate real list items.
    start = 0
    if lines[0].rstrip() == "---":
        for index, line in enumerate(lines[1:], 1):
            if line.rstrip() in ("---", "..."):
                start = index + 1
                break
    for token in MARKDOWN.parse("".join(lines[start:])):
        if token.type != "list_item_open" or token.markup != "-":
            continue
        index = start + token.map[0]
        match = ITEM.fullmatch(lines[index].rstrip("\r\n"))
        if match:
            state = "open" if match[1] == " " else "done"
            yield {"line": index + 1, "state": state, "text": match[2] or ""}, match.start(1)


def stage(out, source, raw, revised):
    parent = out.parent.resolve(strict=True)
    if "vault" in source and parent.is_relative_to(source["vault"]):
        raise ValueError("--out must be outside the selected vault")
    destination = parent / out.name

    def check_source():
        if Path(source["path"]).read_bytes() != raw:
            raise ValueError("source changed while staging the copy, preview again")

    # Link a complete, private file without replacing even a dangling symlink.
    with NamedTemporaryFile(dir=parent) as copy:
        copy.write(revised)
        copy.flush()
        check_source()
        try:
            os.link(copy.name, destination)
        except FileExistsError:
            raise ValueError(f"{out} already exists, choose a new output file") from None

        def unchanged_copy():
            copy.seek(0)
            return copy.read() == revised and os.path.samestat(os.fstat(copy.fileno()), destination.lstat())

        # An editor can save between the first check and link(). Only
        # withdraw our own unmodified copy in the private output directory.
        try:
            check_source()
        except (OSError, ValueError):
            if unchanged_copy():
                destination.unlink()
            raise
        if not unchanged_copy():
            raise ValueError(f"{out} output changed while staging the copy, preview again")


def review(args, source):
    raw = Path(source["path"]).read_bytes()
    text = raw.decode("utf-8")
    if "\0" in text:
        raise ValueError("expected UTF-8 Markdown without NUL bytes")
    # splitlines() treats Unicode separators as extra rows, unlike CommonMark.
    lines = re.findall(r"[^\r\n]*(?:\r\n?|\n|$)", text.removeprefix("\ufeff"))
    if args.command == "list":
        found = [row for row, _ in items(lines) if not args.state or row["state"] == args.state]
        return {**source, "items": found}

    if "id" in source:
        cite = track(args.vault, "cite", "--id", str(source["id"]))
        if (cite["note_id"], cite["title"], cite["body"]) != (source["id"], source["title"], text):
            raise ValueError("note and current Markdown disagree, read the note again")
    intent = json.dumps([source, args.line, args.to], sort_keys=True).encode()
    token = hashlib.sha256(intent + b"\0" + raw).hexdigest()
    if args.command == "apply" and args.expect != token:
        raise ValueError("source or request changed, preview again")
    for row, offset in items(lines):
        if row["line"] != args.line:
            continue
        if row["state"] == args.to:
            raise ValueError(f"item is already {args.to}")
        before = lines[args.line - 1]
        after = before[:offset] + MARK[args.to] + before[offset + 1 :]
        result = {**source, "line": args.line, "before": before.rstrip("\r\n"), "after": after.rstrip("\r\n")}
        if args.command == "preview":
            return {**result, "token": token}
        lines[args.line - 1] = after
        bom = "\ufeff" if text.startswith("\ufeff") else ""
        stage(args.out, source, raw, (bom + "".join(lines)).encode())
        return {**result, "copy": str(args.out.absolute())}
    raise ValueError("line is not a supported Markdown checkbox")


def main():
    args = arguments()
    try:
        documents = [review(args, source) for source in sources(args)]
        result = {"documents": documents} if args.command == "list" else documents[0]
        print(json.dumps(result, ensure_ascii=False))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        sys.exit(f"track-checklist: {exc}")


if __name__ == "__main__":
    main()
