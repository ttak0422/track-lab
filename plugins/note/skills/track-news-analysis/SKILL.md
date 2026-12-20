---
name: track-news-analysis
description: 一つの時事事象を複数の視点で調査し、出典付きの分析ノートとして track に保存するときに使う。継続観測は track-watch が担う。
---

# Track News Analysis

Track v1 の公式スキル `track` に従い、CLI と対象 vault を確認する。
資料・生成物・実行記録は[出典と時点の契約](../track-clip/references/knowledge-intake.md)に従う。

一つのニュース事象を、vault に二つの成果物として落とす。**多レンズの分析 note**（chart、タイムライン、
因果グラフ、出典付き）と、それがどう作られたかを記録する短い**作業メモ**である。調査はレンズごとに Web 検索し、重要な主張を照合する。note は track のリッチな構文で書き、図は埋め込む前に検証する。

種類は `track-create-note` に従い、ユーザーの指定を優先する。指定がなければ事象についての結論を `page`、調査の作業メモを `record` に分ける。

## 前提条件

- 利用可能な Web 検索・ページ取得ツール。Codex ではその環境の検索とページ閲覧を使う。
- `track template list` で vault の `analysis` テンプレートの有無を調べる。
- 相場系の事象では、`track-fetch-jquants`（J-Quants; `TRACK_JQUANTS_REFRESH_TOKEN`）が `data.source` の
  ローソク足に実 OHLCV を供給できる。認証情報が無ければ、調査した値をそのまま chart に埋め込む。

## Workflow

### 1. 事象とレンズを定める

事象を一文で書き出す。**ユーザーの前提をそのまま含める**こと。前提は検証すべき主張であって、
引き継ぐ事実ではない。事象の説明に必要なレンズを選ぶ。次の組み合わせを出発点に、関係のない観点は省く。

1. 事実関係・定量データ (数字: 何がどの規模で起きたか、何と比べてどうか)
2. 国内要因 (国内の文脈と伏線)
3. 海外要因 (国際的な文脈)
4. キーパーソンの発言・政策 (正確な引用・タイムライン・言及されなかったことを伴う発言)
5. 前後の推移とその後 (前後の日々、数値があれば日次系列、専門家の見方)

### 2. 調査ワークフローを走らせる

次の順で進める。Workflow ツールやサブエージェントは必須ではない。

1. Sweep: 各レンズを対象に合う言語で調べ、主張、日付、出典 URL、確信度を記録する。引用には話者・発言日時・媒体を、数値系列には日付・値・単位を添える。
2. Verify: 収集済みの重要な主張を元の出典とは独立したソースで照合する。判定は confirmed / corrected / unverified / refuted とし、訂正内容と根拠 URL を残す。調査者同士の一致だけで検証済みとはしない。
3. Gaps: レンズ全体の矛盾、時系列の穴、主因の説明不足を点検し、重要な欠落を最大3件補う。

並列化が利用可能かつ許可されていれば、独立したレンズの調査や照合をサブエージェントへ分担してよい。
そうでなければメインエージェントが順に行う。vault への書き込みはメインエージェントがまとめて行う。
途中で上限に達したら、収集済みの結果を保持し、未検証の主張と未調査のレンズを明示する。
対象期間とタイムゾーン、レンズ、調査上限を開始時に記録する。各段階の結果と失敗を作業メモへ残し、再開時は成功済み結果を使って失敗・未確認部分だけ進める。

既存の Workflow ツールが提供される環境では、同梱の `workflow.js` に `event`、`today`（YYYY-MM-DD）、
任意の `lenses: [{key, focus}]` を渡して実行できる。このスクリプトは Workflow ランタイム専用であり、
Node.js や Codex の JavaScript 実行ツールでは直接実行しない。
返り値の `execution` と完了ごとのログには成功・失敗・未着手が含まれる。これらは調査の全件成功や vault への保存完了を表さない。スクリプト自体に自動再開はないため、部分失敗からは個別の段階を再実行する。

### 3. 分析 note を書く

対象事象・期間・入力版・設定が同じ既存の分析 note と作業メモを検索し、本文を確認する。再開ならその note の未完了部分を更新する。
初回は `track new --kind page --title "<YYYYMMDD> <event question>" --template analysis --tag analysis` で作成する。テンプレートがなければ `--template analysis` を除き、以下の構成で本文を標準入力から渡す。
分析 note はその時点での判断をまとめるため、日付付きタイトルと履歴が本体である。`report` タグは付けない。report の契約（無日期タイトル、時系列を積まない）はこの note 種には適用されない。
調査した素材で埋める。出典と検証結果を保ち、図表や書式は事象とユーザー指定に合わせる。

- 前提の検証が先: ユーザーの前提が誤りまたは不正確と判明したら、結論部の `[!IMPORTANT]` alert で
  一次ソースとともにそう述べる。判定の段落（`^premise`）を transclusion 用にアンカーする。
- 因果、時系列、システムの構成を混同せず、[ダイアグラムの選び方](../track-markdown/references/DRAWING.md#ダイアグラムの選び方)に従う。構成を扱う場合は[構成図の例](../track-markdown/references/ARCHITECTURE.md)を参照する。埋め込む前に[図の検証](../track-markdown/references/DRAWING.md#図の検証)と [`viewspec` の検証](../track-markdown/references/DRAWING.md#チャート)を行い、実行できなかった確認は記録する。
- 出典を添えた chart: `display: "box"` のイベントマーカーのオーバーレイは事象ごとに `url` を持ち、chart が
  そのまま証拠の索引を兼ねる。期間は帯で、過去の基準値は閾値線で示す。
- 調査した日次系列（sweep の `daily_closes`）は、jq 一行で inline record になる。生成プログラムは不要:

  ```sh
  jq -c '.[] | {name: "<series>", time: .date, value: .close, change: .change}' closes.json
  ```

  その行を `metric` 種の viewspec に貼り付ける。`y[0]` を値の線として、`change` を `axis: "y2"` 上の
  棒として置く。`track-fetch-jquants` による実 OHLCV はこれを省略し、`data.source` で扱う。
- GFM 脚注で引用し、「primary-verified」（一次検証済み）と「agent-collected」（agent 収集）に分ける。
  未検証のものは `[!WARNING]` alert で示し、未解決の問い の下に checkbox として列挙する。
- sidecar メタデータを設定する: `track meta --id <analysis-id> --description ... --set subject-date=... --set verify-status=...`
  （property のキーは ASCII のみ）。

### 4. 作業メモを記録しグラフを配線する

- メモがなければ `track new --kind record --title "<YYYYMMDD> <event question> 作業メモ" --tag memo < memo.md` で作る。本文には `from [[<project>]]`、実行内容、失敗した処理、分かったことを記し、機械化の候補を優先度付きのタスクにする。
- 分析 note の `^premise` ブロックを、書き直さずにメモへ transclusion する。
- 両方をプロジェクト/task note からリンクし、整形対象は変更した note のみに絞る。

## Verify

- `track export --title "<analysis note>"` で保存された Markdown を確認する。図の描画結果は別途確認し、未検証のフェンスを明示する。
- `track backlinks --id <analysis-id>` で、メモと project note から分析 note へリンクされていることを確認する。
- note のタイトル、前提の判定、未検証のまま残ったものをユーザーに伝える。note の再貼り付けではなく、
  短い一段落で。
- 保存・リンク解決・必須情報と、主張の照合・図の検証を別々に記録する。未実行の検証は未実行とし、途中失敗を全件成功と報告しない。
