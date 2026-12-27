# Copy a Track quote from Neovim

This optional plugin copies one Visual selection as JSON. It calls the Track v1
CLI and does not require the Track editor plugin or a background service.

## Try it

Start Neovim 0.12 or later with `track` on PATH. Load the plugin from a Lab
checkout for this session.

```vim
:source /path/to/track-lab/tools/nvim-quote/plugin/track_quote.lua
```

Open a saved page or record. Select text with `v` or whole lines with `V`, press
`:` and type `TrackQuote`. Keep the Visual range Neovim inserts. The default
target is the system clipboard (`+`). Use `TrackQuote a` to keep the result in
register `a` instead. Review it with `:echo getreg('a')` before sharing.

The payload contains just these five fields.

| Field | Meaning |
| --- | --- |
| `note_id` | Numeric ID within the source vault |
| `content_hash` | Full SHA-256 from `track cite` for the saved Markdown body |
| `quote` | Selected source text, including markup and internal line endings |
| `start`, `end` | Zero-based UTF-8 offsets in that body, end exclusive |

To verify a quote, choose the same vault, run `track cite --id ID`, compare the
full hash and check that the byte slice `[start, end)` in the UTF-8 body equals
the quote. A repeated phrase has a distinct range. A later edit can invalidate
the citation. This command does not archive a source version.

If the saved hash has changed, select the passage again. A single match in the
new body could be a different copy. Track flags a comment with repeated wording
and identical surrounding text as `passage.repeated_context`. The quote JSON
identifies the original selection by byte range and hash.

The command resolves title symlinks before selecting the vault. It requires
an unmodified UTF-8 file with LF or CRLF and no byte-order mark. Linewise
quotes omit the final line ending. Empty, blockwise and unmappable selections
are rejected. A closed fold can hide an entire note in a diff window. If the
selection touches one, the command leaves the register unchanged. Open the fold
with `zo` and select the visible text again. Save or reconcile the file first if
the saved body differs.
The clipboard may be shared with other applications. The payload omits the
title, local path, vault name and unselected text.

## Test

Run the following command from the repository root with a Track v1 build that
supports `passage.repeated_context` on PATH. The test uses temporary vaults and an
in-memory clipboard provider. It checks the copied byte range against a comment
created in a disposable note. The plugin itself only reads the saved note.

```sh
nvim --headless -u NONE -i NONE -n -l tools/nvim-quote/test.lua
```
