# Task Plugin

`task` は track vault 上のタスクのライフサイクルを担う。入ってきた作業をサイズで振り分け、プロジェクトノートのチェックリストに記録し、そのチェックリストを消化して日付つき worklog へ移す。CLI 操作の真実の情報源は `track` であり、このプラグインはその手順だけを定める。

Track 本体の `track-create-note` の使い分けに従い、新規のプロジェクトノート、計画、決定事項は `page`、日付つき worklog は `record` にする。ユーザーが指定した種別を優先する。移行前からある worklog が `page` でも、その日の同じプロジェクトの記録ならそのまま使う。タスクの状態と日付は引き続きチェックボックスに残す。

## Skills

| Skill | Purpose |
| ----- | ------- |
| [clean-room-implement](skills/clean-room-implement/SKILL.md) | 既存実装を参考にした機能移植・再実装で原則利用する。参照元固有の名称や内部構造を仕様から除き、別の担当が実装・検証する。互換性に必要な名称は保持する。 |
| [track-task-triage](skills/track-task-triage/SKILL.md) | 依頼や既存チェックリストを S/M/L に振り分け、曖昧なものは書く前に明確化し、サイズ別の経路（直接・プランノート付き・分割）へ回す。 |
| [track-project-intake](skills/track-project-intake/SKILL.md) | 入ってきたバグ/TODO をプロジェクトノートの `## Bug` / `## TODO` に記録し、合意が必要な場合だけリンクするプランノートを下書きする。 |
| [track-task-runner](skills/track-task-runner/SKILL.md) | プロジェクトノートのチェックリストを自律的に消化し、完了項目をコミットとともに日付つき worklog ノートへ移す。 |
| [track-task-review](skills/track-task-review/SKILL.md) | 対応完了後を整理する。取り残された完了項目を worklog へ移し、期限切れと WAITING を見直し、終わった議論を archive へ畳み、優先度を付け直す。 |

## The loop

```mermaid
flowchart LR
  ask[Developer asks] --> triage[track-task-triage]
  triage -->|small| intake[track-project-intake]
  triage -->|mid| plan["plan page<br/>#plan"]
  triage -->|large| split["split into phased items"]
  intake --> checklist["project page<br/>## TODO / ## Bug"]
  plan --> checklist
  split --> checklist
  checklist --> runner[track-task-runner]
  runner -->|feature port or clean-room requested| cleanroom[clean-room-implement]
  cleanroom -->|implementation verified| runner
  runner --> worklog["worklog record<br/>#worklog"]
  runner --> review[track-task-review]
  review --> checklist
```

## Conventions

A flat TODO note holds task lines in one list. Use `track task set`, `track task cycle`
and `track task date` for states and dates. Use `track append` to add tasks and
`track refile --line` to move them. Mark the note
with an HTML comment to that effect so the policy travels with the body without rendering.
Project backlogs otherwise use `## TODO` and `## Bug`. The [shared task conventions](references/runtime.md#task-conventions)
define state changes, permitted body edits, and phased work for the track task lifecycle skills.
A note may carry a stricter policy in an HTML comment; preserve and follow it.

実装は[共通方針](references/runtime.md#worktrees-and-parallel-execution)に従い、専用ブランチと worktree を既定とする。同じ作業を現在のブランチで対応中なら継続し、独立した項目は可能なら別エージェントで並列実行する。ノート更新は調整役が直列に行う。記録・振り分け・棚卸しだけなら worktree は不要。

## Requirements

- Track v1 の `track` CLI が `PATH` 上にあり、ユーザーの通常のボールトに対して解決できること。

## Layout

```text
plugins/task/
├── .claude-plugin/plugin.json
├── .codex-plugin/plugin.json
├── references/runtime.md
└── skills/
    ├── track-task-triage/SKILL.md
    ├── track-project-intake/SKILL.md
    ├── track-task-runner/SKILL.md
    ├── clean-room-implement/SKILL.md
    └── track-task-review/SKILL.md
```

各 task skill は同梱された `references/runtime.md` を読む。正本は `plugins/task/references/runtime.md` で、変更時は各コピーを更新して layout test で一致を確認する。

## Install

Install the task plugin alongside the [official Track skills](https://github.com/ttak0422/track/tree/v1/plugins/track). The optional `note` plugin adds research and reporting workflows.

### Claude Code

```sh
claude plugin marketplace add ttak0422/track-lab
claude plugin install task@track-lab
```

For local plugin development instead: `claude --plugin-dir ./plugins/task`.

### Codex

```sh
codex plugin marketplace add ttak0422/track-lab
codex plugin add task@track-lab
```

For OpenCode and other `AGENTS.md`-aware agents, use the complete OpenSkills installation in
[the repository README](../../README.md#openskills). The task skills link to siblings, so install
the whole set.
