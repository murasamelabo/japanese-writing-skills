# 点検スクリプト

Node.js 18 以降と Python 3.8 以降で動き、外部のパッケージは要りません。`<skill>` は、スキルのフォルダー（SKILL.md のあるフォルダー）です。どれも対象のファイルを書き換えません。出てくるのは候補で、判定ではありません。

```text
node <skill>/scripts/check-tech-writing.mjs <ファイルかフォルダー> [--max-details 40] [--config 設定.json] [--strict]
python -I <skill>/scripts/doc_stats.py <ファイル> [--term 語] [--config 設定.json]
python -I <skill>/scripts/doc_links.py <ファイル> [--root フォルダー]
python -I <skill>/scripts/split_ranges.py <ファイル> [--max 500]
python -I <skill>/scripts/inventory_diff.py <旧版> <新版>
python -I <skill>/scripts/code_objects.py <ファイル> [--from 見出しの先頭]
python -I <skill>/scripts/fill_brief.py <ブリーフ> <出力> KEY=値 ...
python -I <skill>/scripts/review_worklist.py <文書> --source <一次資料> [--genre blog|report] --out <作業表>   # --check <作業表> で空の行を確かめる
```

| スクリプト | 何を見るか |
|---|---|
| `check-tech-writing.mjs` | 書き手の視点の混入、図のメタな説明、予告の書き出し、案内だけの文（「〜は X.Y 節で扱います」「後述します」）、図の断り書き、否定の重なり、同じ文末の連続、メモ書きの表、略語の未展開、文体の混在、敬語と教材の口調、出してはいけない名前。`--strict` は候補があれば終了コード 1（CI 向け）。`--genre blog`（または設定の `"genre": "blog"`）で、教材の口調を候補から外し、題と最初の節の予告を見ない。`--genre report` で、上位者に宛てる報告書の謙譲語（いたします）を候補から外す |
| `doc_stats.py` | BOM と改行コード、節の数、図と画面の番号、参考資料の未使用と未定義、案内の行、長い文、日本語の原則の候補、出してはいけない名前 |
| `doc_links.py` | アンカーの重複、リンク切れ、リンクの文言の節番号と見出しの食い違い、目次と見出し、ほかのファイルとのリンク |
| `split_ranges.py` | レビューの範囲の分割 |
| `inventory_diff.py` | 組み替えの前後で、なくなったもの |
| `code_objects.py` | 手順のコードの、作る・使う・消すの前後関係 |
| `fill_brief.py` | レビューの依頼文の欄を埋める |
| `review_worklist.py` | 書き上げ直後のレビュー（手順 D）の作業表。一次資料に見つからない値、コード ブロックの並び、主語のない「〜ます。」の文、見出しの直後の 2 文と前置きで始まる段落、略語を、判断の欄つきで並べる。`--check` は判断の欄が空の行があれば終了コード 1。`--genre blog` で、ブログの観点（題、冒頭、強い評価の文、参考資料のリンク、宣伝、口調）の 7 回目を足す。`--genre report` で、調査・分析レポートの観点（要約の数、原因を言い切る文、人に頼る対策、判断事項の項、対策の表の空欄）の 7 回目を足す。`--genre devdocs` で、開発者ドキュメントの観点（エンドポイントごとの並び、エラーの欄、クイックスタートの一巡と権限、ガイドとリファレンスの一致）の 7 回目を足す |

文書のリポジトリの根に `.tech-writing-ja.json` を置くと、`check-tech-writing.mjs` と `doc_stats.py` が自動で読みます（略語の一覧、展開しない略語、出してはいけない名前、図と画面の接頭辞など）。例は [templates/tech-writing-ja.json](../templates/tech-writing-ja.json) です。

## japanese-context-writing の点検スクリプトとの分担

点検スクリプトの分担：日本語全般の候補（同じ文末の連続、否定の重なり、予告の前置き、機能動詞、長い文）は `japanese-context-writing` の `check_ja.py`、技術文書に固有の候補（書き手の視点の混入、図のメタな説明と断り書き、略語の未展開、メモ書きの表、出してはいけない名前）は `check-tech-writing.mjs` が見ます。`check-tech-writing.mjs` にも文末と否定の項目がありますが、使える環境では `check_ja.py` の結果を優先します。
