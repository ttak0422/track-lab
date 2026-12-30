# Track Checklist

Use `track-checklist` to collect ordinary Markdown checkboxes and review a change
to one item. It keeps no task database. You can edit the Markdown in any editor.

The default `track-lab` Nix package includes the command. To try it from a Lab
checkout, run `nix run .#track-checklist -- --help`. Without Nix, install
`markdown-it-py` 4.x in a Python 3.10+ virtual environment and use
`python3 tools/checklist/track_checklist.py` in place of `track-checklist`.
Track note scopes also require the Track v1 `track` executable on `PATH`.

## List a scope

```sh
track-checklist list --file project.md --file backlog.md
track-checklist list --id 42 --id 81 --state open
track-checklist list --vault work --all --state done
```

Choose files, note IDs, or an explicit `--all` for every note returned by
`track notes --limit 0` in the selected vault. Track commands use your current
vault by default. Repeat the same `--vault NAME` on every step for a named vault.
For files, the tool works offline without calling Track.

The JSON `documents` array has one entry per source. Each includes the absolute
`path` and an `items` array with one-based `line`, `state` and the first line of
`text`. Track entries also include `id`, `title` and the vault path. An empty array
means no match in that scope. A failed read stops the command with a nonzero exit
status and no partial listing.

Only hyphen list items starting with `- [ ]` (open) or `- [x]` (done) qualify.
Nested items count. Fenced and indented code, quoted examples, initial YAML
front matter, `[X]` and custom markers such as `[-]` or `[?]` stay untouched.
An open checkbox can still have a blocker or owner. Read the surrounding text
and verify completion before marking it done.

For a vault created by `track import-dir`, use the imported page ID to review the
new copy. The original Markdown and the imported page can differ. For example,
Track can rewrite a link inside a checkbox to `[[id:503|Reference]]`. Preview the
page you intend to edit. Staging changes only the checkbox marker.

## Review and stage one change

Suppose the item to complete is on line 4 of note 42. These shell examples use
`jq` to read the JSON response.

```sh
preview=$(track-checklist preview --id 42 --line 4 --to done)
printf '%s\n' "$preview" | jq .
```

Check the note, `before` and `after`. To reopen an item, use `--to open` on both
commands. To work with a standalone file, replace `--id 42` with `--file project.md`.
After reviewing the preview, stage the edit in a new private file.

```sh
workdir=$(mktemp -d)
token=$(printf '%s\n' "$preview" | jq -er .token)
original=$(printf '%s\n' "$preview" | jq -er .path)
track-checklist apply --id 42 --line 4 --to done \
  --expect "$token" --out "$workdir/review.md"
```

`apply` writes **only the copy**. Track v1 lacks a conditional whole-note write.
The token covers the selected document, its full contents, the line and the
desired state. If any of them change, read the current source and preview again.
An unsupported marker, an item already in the requested state or an existing
output path also stops the command. For Track IDs, keep the copy outside the vault.
The destination filesystem must support hard links. Use a private directory
and wait for a successful exit before opening the copy. The command checks the
source bytes immediately before and after creating the link. If the second
check fails, it removes the copy when the name still refers to the same file
and its bytes are unchanged. Inspect any remaining output and preview again
with a new path. Other programs can still edit the source after that check.

## Take the change into your editor

After a successful `apply`, open the original on the left and the copy on the right.

```sh
nvim -d -- "$original" "$workdir/review.md"
```

In the original buffer, run `:checktime` and inspect the entire diff. Expect
exactly one changed checkbox. If the source changed after staging, or another
buffer has unsaved edits, reconcile those edits and start a fresh preview.
Otherwise, put the cursor on the changed line, run `:diffget`, then `:checktime`
and `:update`. Stop on a file-change warning. Never force a write over newer work.

For a Track note, read it back with `track cite --id 42`. For either source type,
rerun `list` and verify the item. Remove the private copy when finished.

## Run the checks

```sh
package=$(nix build .#track-checklist --no-link --print-out-paths)
nix build .#checks.$(nix eval --impure --raw --expr builtins.currentSystem).track-lab --no-link
python3 tools/checklist/test_checklist.py "$package/bin/track-checklist"
python3 tools/checklist/test_checklist.py "$package/bin/track-checklist" \
  --track "$(command -v track)"
```

The Nix check also exercises concurrent edits during staging. The first Python
command exercises local files and a simulated CLI. The second creates a
temporary vault with an isolated home, config and cache. Verify that the
supplied Track v1 binary supports `track import-dir --help` before running it.
