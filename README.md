# track-lab

> [!CAUTION]
> Track Lab is experimental. Review changes to installed skills before updating.

Track Lab adds research, writing and project workflows to **Track v1**. The
[official Track plugin](https://github.com/ttak0422/track/tree/main/plugins/track)
provides six skills for CLI use, document kinds, search, comments, source versions and migration.
Install these alongside the Lab plugins you use. Lab adds 18 skills across two plugins.

| Plugin | Workflows |
| --- | --- |
| [note](plugins/note/) (13 skills) | Write [Track Markdown](plugins/note/skills/track-markdown/SKILL.md), [review note indexes and citations](plugins/note/README.md#note-index-review), clip Web pages and PDFs, write reports and explainers, review recurring observations, edit Japanese prose and embed HTML tools. |
| [task](plugins/task/) (5 skills) | Triage requests, maintain Markdown checklists, work through open items and review dated worklogs. |

The official `track-create-note` skill chooses the document kind by purpose. For example,
a benchmark observation goes in a **Record**. The decision that cites the observation goes
in a **Page**. The same rule applies to people and agents. Explicit choices take priority,
and existing documents keep their kind.

The [task plugin](plugins/task/README.md#conventions) works with plain Markdown checkboxes.
It reads the current note, checks the intended change and writes the revised Markdown.
Leave older markers and dates in place. Activity by date is available through `track agenda`.
The reader displays saved notes without running code or evaluating saved note queries.
Use [`track-checklist`](tools/checklist/) to list items in selected files or notes
and stage a one-item change for review in your editor.

## Installation

Use one installation method per skill name. All methods distribute the same skill directories.
The `track` CLI is a separate prerequisite for vault operations. Web and PDF tools are optional.

### Without Nix

Start with a Track v1 binary and a reviewed checkout of this repository. To export the
official skills bundled with that binary, run the following in a directory you control.

```sh
track skills
track skills --out ./track-skills
```

The output directory must be new. Copy or link each **complete skill folder** in
`track-skills/`, `plugins/note/skills/` and `plugins/task/skills/` into your agent's skill
directory. For example, Codex uses `~/.agents/skills/` and Claude Code uses `~/.claude/skills/`.
Keep siblings together so that references within each plugin resolve. If your binary predates
`track skills`, take the official folders from `plugins/track/skills/` in a matching v1 checkout.
See [Track's installation guide](https://github.com/ttak0422/track/blob/main/docs/spec/agent-workflows.md#installing-skills)
for a shell example that skips existing entries.

Codex and Claude Code can also load the native marketplaces from the official and Lab
repositories. See the [note](plugins/note/README.md#install) and [task](plugins/task/README.md#install)
instructions. For agents that read `AGENTS.md`, see [OpenSkills](#openskills).

### With Nix

From a Lab checkout, `nix build` builds `track-lab`. It includes all 18 Lab skills,
the five [fetch commands](#fetch-tools) and [PDF extraction](#pdf-extraction).
It also bundles [`track-checklist`](tools/checklist/) with its Markdown parser.
To try the Web converter on a local file without installing anything, use `nix shell`.

```sh
nix build
ls result/bin
ls result/share/agent-skills
nix shell .#track-lab -c track-fetch-web --note tools/fetch/internal/web/testdata/minimal.html
```

| Package | Contents |
| --- | --- |
| `track-lab` (default) | Lab skills and all seven commands |
| `track-lab-skills` | Only the skills under `share/agent-skills/` |
| `track-checklist` | [List and review Markdown checkboxes](tools/checklist/) |
| `fetch-tools` | All five `track-fetch-*` commands, also available individually |
| `extract-pdf` | `track-extract-pdf` with Python and the PDF engine |

If a script used `nix build` to get the linter, switch it to `nix build .#lint`.
Plain `nix run` still runs the linter. The build leaves your agent configuration alone.

#### With Home Manager

Use flake inputs named `track` and `track-lab` pinned to revisions that provide these
packages. Pass `inputs` to Home Manager through `extraSpecialArgs`. This module installs
the Track CLI and Lab commands, then links the official and Lab skills for Codex.

```nix
{ inputs, pkgs, ... }:
let
  system = pkgs.stdenv.hostPlatform.system;
  core = inputs.track.packages.${system};
  lab = inputs.track-lab.packages.${system};
  skills = pkgs.buildEnv {
    name = "track-agent-skills";
    paths = [ core.track-skills lab.track-lab-skills ];
    pathsToLink = [ "/share/agent-skills" ];
  };
in
{
  home.packages = [ core.track-cli lab.track-lab ];
  home.file.".agents/skills" = {
    source = "${skills}/share/agent-skills";
    recursive = true;
  };
}
```

For Claude Code, change the target to `.claude/skills`. If a marketplace already
manages those skills, omit the `home.file` entry. You can also omit `lab.track-lab`
from `home.packages` to use the skills without building the converters or PDF engine.
Run `nix flake update track track-lab` in your configuration repository, review the
lock file and apply your Home Manager generation. On machines without Nix, you can
check out the same Git revisions and use the [manual steps](#without-nix).

The Lab flake supports Linux (`x86_64-linux`, `aarch64-linux`) and Apple Silicon macOS
(`aarch64-darwin`).

### Upgrading from an earlier Lab install

Back up local edits and check which installer owns each directory before replacing it.

- `track`, `track-create-note` and `track-search-notes` moved to the official plugin.
  Retire the old Lab copies when switching these names to Track.
- Install `track-markdown` from Lab's [note plugin](plugins/note/). If an earlier Track v1
  build supplied it, retire that copy when switching to Lab.
- `track-timeline` and `track-timeline-interval-reports` have been retired. Remove only
  copies that came from Lab. Project checklists and worklogs remain in `task`.
- Rebuild your agent's skill index and check that every active name appears once.
  This changes the skill installation only. Vault migration is a separate operation.

## OpenSkills

Use Node.js 20.6+ and Git. Start in a clean consuming project with reviewed sibling
checkouts at `../track` (v1) and `../track-lab`. Install both sources before syncing.

```sh
npx --yes openskills@1.5.0 install ../track/plugins/track --universal -y
npx --yes openskills@1.5.0 install ../track-lab/plugins --universal -y
npx --yes openskills@1.5.0 sync -y
npx --yes openskills@1.5.0 read track-create-note
npx --yes openskills@1.5.0 read track-markdown
npx --yes openskills@1.5.0 read track-report
npx --yes openskills@1.5.0 read track-task-runner
```

OpenSkills copies folders into `.agent/skills/` and updates `AGENTS.md`. This directory
is separate from native plugin paths. The agent needs to read `AGENTS.md` and run OpenSkills.
Review the generated section before sharing it, since `sync` can include private names
and descriptions from globally installed skills.

Version 1.5.0 overlays existing directories. With `-y` it can overwrite matching files
and leave removed skills or obsolete references behind. Before updating an existing project,
back up the copies and `AGENTS.md`, rehearse in a clean directory with an isolated `HOME`,
then reconcile the [retired files](#upgrading-from-an-earlier-lab-install) you own.
Reinstall, sync and check the result. Preserve anything of uncertain ownership.

The generated `AGENTS.md` invokes `npx openskills read`. For reproducible runs, lock
OpenSkills and its dependencies locally. Pinning only the CLI version still allows
transitive dependency changes.

## Fetch tools

The [fetch tools](docs/spec/fetch.md) live in Track Lab. Existing scripts can keep
the same command names. If you used a Track flake output such as `track-fetch-web`,
switch that package to the Lab flake. Installing the skills alone leaves these
binaries off your `PATH`.

| Command | Input |
| --- | --- |
| `track-fetch-web` | Web page or local HTML file |
| `track-fetch-elem` | JSON from the [browser extension](tools/fetch/browser-element-clip/) |
| `track-fetch-rss` | RSS or Atom feed |
| `track-fetch-kindle` | Kindle clippings file |
| `track-fetch-jquants` | J-Quants daily quotes |

Build the commands from this checkout with Go 1.26 or later. This example uses
temporary binaries and a local file, without a vault or network request at runtime.

```sh
bin="$(mktemp -d)"
go -C tools/fetch build -o "$bin/" ./cmd/...
export PATH="$bin:$PATH"
track-fetch-web --note tools/fetch/internal/web/testdata/minimal.html
```

For a persistent install, use `go -C tools/fetch install ./cmd/track-fetch-web`
and put the Go installation directory on `PATH`. With Nix, choose one command
by name or build all five with `nix build .#fetch-tools`.

```sh
nix run .#track-fetch-web -- --note tools/fetch/internal/web/testdata/minimal.html
```

## Copy a selection from Neovim

The optional [TrackQuote plugin](tools/nvim-quote/) copies a Visual selection,
its byte range, the note ID and the saved body's hash as JSON. Load it from a
checkout to try it without changing your Neovim configuration.

## PDF extraction

Only local PDF intake needs this helper. The Python standard-library wrapper uses
`track-pdf-engine` with Xberg 1.2.6 to retain the original bytes and extract UTF-8 text.
Each physical page ends with a form feed, including empty pages. OCR is disabled.

From this checkout, use Python 3 and an existing `track-pdf-engine` on `PATH`, or build
the engine first with Rust 1.92+ and Cargo. The first two lines build and select it.

```sh
cargo build --release --locked --manifest-path tools/pdf-engine/Cargo.toml
export PATH="$PWD/tools/pdf-engine/target/release:$PATH"
out="$(mktemp -d)"
python3 plugins/note/skills/track-clip/scripts/extract_pdf.py input.pdf \
  --text-out "$out/text.txt" --original-out "$out/original.pdf"
```

The wrapper expects new output paths. Its JSON result includes the paths, page count,
empty pages and SHA-256 hashes. Extraction alone leaves the vault untouched.

Nix can supply the engine and Python together. `nix develop` adds `track-extract-pdf` to
`PATH`. The app is also available directly from a reviewed checkout.

```sh
out="$(mktemp -d)"
nix run .#extract-pdf -- input.pdf --text-out "$out/text.txt" --original-out "$out/original.pdf"
```

See the [intake checks](plugins/note/README.md#knowledge-intake-checks) for PDF and Web
integration tests against an explicitly selected v1 CLI.

## Development checks

`plugins/task/references/runtime.md` is the canonical task runtime. Keep the copies in each
task skill identical and use regular files so that a copied installation survives removal of
the checkout. Run the offline layout check to verify these copies and relative Markdown links.

```sh
python3 scripts/test-openskills-layout.py
```

To exercise the real CLI, populate npm's cache with `openskills@1.5.0`, then run
`scripts/test-openskills-cli.sh`. It uses a temporary home and project with npm offline.

### Optional code checks

Run `./scripts/deslop` to check Python, JavaScript, the Go fetcher and
the Rust PDF engine with a Nix-pinned
[deslop-please](https://github.com/deterministic-machines/deslop-please).
The check reports every finding and returns exit code 1 if any are present.
`./scripts/deslop --all` gives the same result. No findings are suppressed.

### Lint

The flake pins [textlint-rule-preset-ai-writing](https://github.com/textlint-ja/textlint-rule-preset-ai-writing)
in `nix/textlint/`. Run it against every skill or one Markdown file.

```sh
nix run .#lint
nix run .#lint -- path/to/note.md
```

When updating textlint or its preset, change the exact versions in
`nix/textlint/package.json` and regenerate the adjacent lockfile. Nix uses the
integrity hash of each locked tarball. The existing `nix run .#update-textlint-deps`
command now checks the pins and required lockfile fields without writing files.
Run `nix build .#textlint --no-link` to verify the fetched packages.

The preset runs through textlint, which currently requests `glob` 13. The npm
override selects `glob` 14.0.9 for that dependency to pick up the file matching
fixes in `glob` and `minimatch`. When textlint moves off 13, remove the override,
regenerate the lockfile and check file selection and `.textlintignore` again.

Review wording findings with [track-japanese-tech-writing](plugins/note/skills/track-japanese-tech-writing/SKILL.md)
and the [Track Markdown prose style guide](plugins/note/skills/track-markdown/references/PROSE_STYLE.md).
Preserve necessary qualifications and source records when editing.
