# Note plugin

The `note` plugin helps turn source material into reports, explainers and recurring reviews
in a Track v1 vault. It also includes Japanese editing guidance that works without a vault.

[Track's official plugin](https://github.com/ttak0422/track/tree/main/plugins/track)
maintains the CLI and document workflows. This plugin provides
[Track Markdown](skills/track-markdown/SKILL.md) for writing note bodies. The
[task plugin](../task/) handles project checklists, implementation and worklogs.
Install each skill name from one source.

## Install

Use the [installation guide](../../README.md#installation) for plain skill folders, Nix or
[OpenSkills](../../README.md#openskills). For native plugin installations, install the
[official Track skills](https://github.com/ttak0422/track/blob/main/docs/spec/agent-workflows.md#installing-skills)
first, then add `note` using your agent's marketplace.

### Claude Code

```sh
claude plugin marketplace add ttak0422/track-lab
claude plugin install note@track-lab
```

For local development, run `claude --plugin-dir ./plugins/note` from the Lab checkout.

### Codex

```sh
codex plugin marketplace add ttak0422/track-lab
codex plugin add note@track-lab
```

When using a checkout with unreleased changes, select the reviewed local marketplace
instead of the remote default branch. Keep each skill's references and scripts with it.
The official skills are called by name, so their installation can live outside this plugin.

## Skills

| Skill | Purpose |
| --- | --- |
| [track-markdown](skills/track-markdown/SKILL.md) | Write Track links, heading and block anchors, embeds, diagrams, Markdown checklists and inline properties. Keep document metadata in sidecars. |
| [track-note-index-review](skills/track-note-index-review/SKILL.md) | Separate direct Pages and Records from other backlinks and verify a list of citations before updating an index. |
| [track-clip](skills/track-clip/SKILL.md) | Read Web pages or local PDFs and retain source versions when asked to save them. |
| [track-report](skills/track-report/SKILL.md) | Answer a research question with a report and citations. Revise the same report as the answer changes. |
| [track-explainer](skills/track-explainer/SKILL.md) | Connect a topic's reports in a single explanation with a diagram and links to evidence. |
| [track-news-analysis](skills/track-news-analysis/SKILL.md) | Check an event from several perspectives, verify claims and document gaps in a work memo. |
| [track-watch](skills/track-watch/SKILL.md) | Run a daily brief (`light`), weekly synthesis (`mid`) or deeper review (`high`) of a topic. |
| [track-batch-maintenance](skills/track-batch-maintenance/SKILL.md) | Propose scoped consolidation and TODO changes in bounded batches. Recheck approvals before applying changes. |
| [track-tool](skills/track-tool/SKILL.md) | Build a single-file HTML tool for a sandboxed iframe in a note. |
| [track-japanese-report-readability](skills/track-japanese-report-readability/SKILL.md) | Organize a Japanese report around its conclusions and supporting evidence. |
| [track-japanese-tech-writing](skills/track-japanese-tech-writing/SKILL.md) | Edit Japanese sentences and paragraphs while preserving meaning, terminology and uncertainty. |
| [track-cognitive-rhythm-writing](skills/track-cognitive-rhythm-writing/SKILL.md) | Refine the pace of a long explanation and remove passages that stray from the topic. |
| [track-service-integration](skills/track-service-integration/SKILL.md) | Handle untrusted external data, CLI selection and idempotent retries when integrating services. |

## How the documents fit together

Follow the official `track-create-note` skill. A **Record** preserves what happened or what
was collected. A **Page** explains what the evidence means, what to do or what was decided.
A **Journal** is the entry point for a day. Respect an explicit kind and keep the ID and kind
of an existing document when updating it.

```mermaid
flowchart LR
  source["Source clip · Record"] --> report["Research report · Page"]
  report --> explainer["Topic explainer · Page"]
  brief["Daily brief · Record"] --> review["Weekly review · Page"]
  review --> watch["Standing watch · Page"]
  source --> analysis["Event analysis · Page"]
  memo["Research log · Record"] --> analysis
```

For example, a weekly review brings together several daily observations and updates the
standing assessment. A date in the title does not determine the kind. Tags such as `daily`,
`weekly` and `report` help find related documents across kinds.

Pages and Records share title and ID namespaces. Use `track resolve --term "Project"` to
look up the project without creating a document. Pass the returned `note_id` to
`track backlinks --id 503`, replacing the example ID, to check which documents link to it.
For embedded files, use the `ref` returned by `track asset import` in the body and
`vault_ref` for a cover image.

## Note index review

Before editing a parent page, ask `$track-note-index-review` for either check or both.

- “For 端末移行, list direct Pages and Records separately. Which other notes link here?”
- “Check the level 2 heading 準備 in 移行手順 and block `ok` in 実機試験. Give me the lines.”

The reply reflects the selected vault's current index and the requested citations.
This experimental skill leaves notes unchanged. After a manual edit to a parent link,
the index can be stale until rebuilt. A link written before its target existed can also
be missing. Supply the source ID to check the saved text directly. Line ranges in
the current body can change with edits.

To run the offline CLI check from this checkout, select a reviewed Track v1 binary.

```sh
python3 scripts/check-note-index-review.py "$(command -v track)"
```

The test creates five notes in a temporary vault with its own home, registry and cache.
It checks child and backlink groups, links written before their targets, unique and
ambiguous citations, missing targets, read failures and unchanged documents after
two passes. It does not run an agent.
To review the wording separately, try the prompts above with equivalent test notes.

## Requirements

- For vault operations, put the Track v1 CLI on `PATH` and confirm the target with
  `track vault current`. For a named vault, keep the same `--vault NAME` on every operation.
  Follow the official [runtime guidance](https://github.com/ttak0422/track/blob/main/plugins/track/skills/track/references/runtime.md)
  for CLI selection, permissions and error handling.
- For Web clips, install [Lab's `track-fetch-web`](../../README.md#fetch-tools). A fixed Web citation
  requires `--snapshot-dir` and the original and text files described by its v1 manifest.
- For local PDFs, use Python 3 with `track-pdf-engine` on `PATH`, or the Nix
  `track-extract-pdf` wrapper. See [PDF extraction](../../README.md#pdf-extraction) for Cargo
  and Nix instructions.

### Source intake

The [shared intake contract](skills/track-clip/references/knowledge-intake.md) covers
Web and PDF inputs, evidence and partial failures. A request to read or extract alone
leaves the vault unchanged.

1. Retain the original bytes and extracted text together. For PDFs preserve physical page
   boundaries. For Web snapshots check both hashes and use the manifest's `retrieved_at`.
2. Look for an existing source before creating a Record. To save a version use the official
   `track-source` skill and `track source save` with the actual retrieval time in `--at`
   (RFC 3339 with a time zone). If that time is unknown, report that the version could
   not be fixed. Publication time and the report date cannot supply it.
3. Keep the returned `record.note_id` and `record.version` together. Check `track source list`
   and verify the exact passage with `track cite`, including the position, hash and `pinned`
   status. New versions preserve earlier citations.

### Agent execution

News analysis and deep watch reviews can run sequentially with the host's Web tools.
When delegation is available, workers collect evidence and the coordinating agent writes
to the vault. The bundled JavaScript files require the optional Workflow runtime.
The Node.js test below mocks that runtime. One watch invocation performs one observation.
Recurring schedules require a user request and a host that supports scheduling.

A vault outside the workspace needs write access for mutations. When intended, grant
Codex CLI access with `codex --add-dir "/absolute/path/to/vault"` or use a scoped approval.
Keep the selected vault unchanged if the agent lacks permission.

## Knowledge intake checks

From the Lab repository root, point `TRACK_BIN` at a reviewed Track v1 build with
`new --kind`, `source save/list` and fixed-version `cite`. The CLI checks clear inherited
`TRACK_*` settings and use a temporary home, vault, configuration and cache.

```sh
TRACK_BIN="$(command -v track)"
node scripts/check-research-workflows.mjs
python3 scripts/check-knowledge-intake.py "$TRACK_BIN"
python3 scripts/check-web-intake.py --self-test
python3 scripts/check-web-intake.py --track "$TRACK_BIN"
python3 scripts/check-pdf-intake.py "$TRACK_BIN"
```

- The Workflow test covers retained results, failures, limits and handoff of new sources.
- The knowledge check covers metadata repair, links between Pages and Records, asset paths
  and time boundaries. Its search comparison deliberately misses one of six capacity notes
  when capped at five. It measures these fixtures only.
- The Web self-test checks manifest shape, timestamps, permissions, paths and hashes with
  local files. The integration test uses a loopback HTTP fixture by default. It tests
  version reuse, corrections and citations with the real CLI. The fixture supplies the
  snapshot directly, so this test does not run `track-fetch-web`.
- The PDF test needs `track-pdf-engine` on `PATH`. It checks original retention,
  physical pages, changed versions and rejection of a missing retrieval time.

To validate an existing snapshot without a vault, use the first command below. The second
also runs the integration test using that snapshot. Point `TRACK_WEB_MANIFEST` at the
manifest and keep its referenced files in place.

```sh
python3 scripts/check-web-intake.py --verify-only --manifest "$TRACK_WEB_MANIFEST"
python3 scripts/check-web-intake.py --track "$TRACK_BIN" --manifest "$TRACK_WEB_MANIFEST"
```

Nix supplies Python and the PDF engine. The combined app still takes an explicit core
binary. CI can pass a pinned build and optionally add `--manifest "$TRACK_WEB_MANIFEST"`.

```sh
nix run .#intake-check -- --track "$TRACK_BIN"
```

For PDF alone, use `nix run .#check-pdf-intake -- "$TRACK_BIN"` or
`scripts/ci-check-pdf-intake.sh "$TRACK_BIN"`. `nix flake check` includes skill layout,
Web manifest and PDF extraction checks. Run the integration app separately to exercise
the core CLI.

## Writing guidance and credits

The Japanese writing skills divide responsibilities between report structure, sentence
editing and pacing. `track-report` handles saving and revision. The
[Track Markdown prose style guide](skills/track-markdown/references/PROSE_STYLE.md)
covers footnotes, punctuation, list labels and line breaks. Watch and project notes keep
their own structure.

### Obsidian references

Lab adapted two skills from Steph Ango's [obsidian-skills](https://github.com/obsidianmd/obsidian-skills)
(MIT). `obsidian-markdown` became [track-markdown](skills/track-markdown/SKILL.md) and
`defuddle` became [track-clip](skills/track-clip/SKILL.md), which uses `track-fetch-web` for Web pages.
The upstream skills are optional references. Neither Obsidian nor its skills are required.
Where the formats differ, follow Track's rules for sidecar metadata, inline properties,
alerts, heading anchors and asset paths.

### Referenced skills

The following skills draw on gists by [k16shikano](https://gist.github.com/k16shikano)
(Unlicense). Both revisions were reviewed on 2026-09-22.

| Skill | Source and reviewed revision | Local adaptation |
| --- | --- | --- |
| `track-japanese-tech-writing` | [Japanese technical writing](https://gist.github.com/k16shikano/fd287c3133457c4fd8f5601d34aa817d), [`8f2d576`](https://gist.github.com/k16shikano/fd287c3133457c4fd8f5601d34aa817d/8f2d57610a73efc97d743c9b0b0ecb1002e09fa4) (2026-09-09) | Meaning, concept order, comparisons, translation and necessary repetition. |
| `track-cognitive-rhythm-writing` | [Cognitive rhythm](https://gist.github.com/k16shikano/eb2929f13ed19c97188393d297be8432), [`a3b1e26`](https://gist.github.com/k16shikano/eb2929f13ed19c97188393d297be8432/a3b1e26beced71d582e13314fb6f5b179b023c76) (2026-07-09) | Applies the topic test, tension ledger and leak test to explainers, figures and wikilinks. |

The heading, paragraph lead and syntax checks also draw on
[natural-japanese](https://github.com/coji/natural-japanese/tree/9a78a42964096da509b8f3e011f0085a5f080151).
Its scripts and scoring loop are not bundled. Revisions preserve necessary explanations,
conditions, source links and the author's uncertainty.
