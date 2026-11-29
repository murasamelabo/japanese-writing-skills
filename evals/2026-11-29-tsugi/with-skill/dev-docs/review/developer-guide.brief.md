# 依頼：Tsugi の開発者ドキュメント（developer-guide.md）の書き上げ直後のレビュー

書き手が書き上げた文書から、点検スクリプトでは拾えない問題を検出してください。あなたは書き手ではありません。直すのは書き手なので、文書は編集しないでください。

（呼び出し側へ：この依頼は、書き手とは別の、新しい担当に渡す。書き手に続けて頼まない。担当には、文書、一次資料、この依頼文、機械の点検の結果、書き手の開いた資料の記録だけを渡し、書き手の報告や作業表は渡さない。）

## 先に読むもの

1. `/home/user/japanese-writing-skills/.github/skills/tech-writing-ja/review-kit/self-review.md`（6 つの回と拾い方。この依頼の本体）
2. `/home/user/japanese-writing-skills/.github/skills/tech-writing-ja/review-kit/reviewer-rules.md` の第 1〜3 節（してよいこと、根拠、重さ）
3. `/home/user/japanese-writing-skills/.github/skills/tech-writing-ja/review-kit/output-format.md` の第 1 節（指摘の形）
4. 判断の基準：`/home/user/japanese-writing-skills/.github/skills/tech-writing-ja/references/principles/plain-ja-and-terminology.md` の第 1 節と第 3 節、`accuracy-and-sources.md` の第 6.1 節と第 9 節。文書の型の資料があれば、その資料（`/home/user/japanese-writing-skills/.github/skills/tech-writing-ja/references/genres/`）

## 対象

- 文書：`/home/user/japanese-writing-skills/evals/2026-11-29-tsugi/with-skill/dev-docs/developer-guide.md`
- 一次資料（仕様書・設計メモを含む）：`/home/user/japanese-writing-skills/evals/2026-11-29-tsugi/spec.md（仕様メモ）と /home/user/japanese-writing-skills/evals/2026-11-29-tsugi/request.md（依頼）。書き手は Web を使っていない`
- 書き手が開いた資料の記録（なければ「なし」）：書き手の作業用のフォルダーの `<文書のファイル名>.sources.md`。書き手が何を、どの手段で開いたかの事実だけが書いてある。記録にない資料を根拠にした記述は、出典の確かさを確かめる対象にする
- 同じ事実を書いたほかの文書（なければ「なし」）：`/home/user/japanese-writing-skills/evals/2026-11-29-tsugi/with-skill/dev-docs/api-reference.md`
- 書き手の設計メモ（なければ「なし」）：書き手の作業用のフォルダーにある。書き手、読み手、目的、形式、読み方と、選んだ文体・整理・情報量が書いてある。文書がメモに合っているか、メモが読み手と目的に合っているか（japanese-context-writing の `references/design/document-design.md`）も見る
- 点検スクリプトの結果：`/home/user/japanese-writing-skills/evals/2026-11-29-tsugi/with-skill/dev-docs/review/developer-guide.check-output.txt`。候補は判定ではない。0 件でも、6 つの回は省かない。
- 結果のファイル：`/home/user/japanese-writing-skills/evals/2026-11-29-tsugi/with-skill/dev-docs/review/developer-guide.worklist.md`

## 手順

1. 作業表を作る：`python -I /home/user/japanese-writing-skills/.github/skills/tech-writing-ja/scripts/review_worklist.py /home/user/japanese-writing-skills/evals/2026-11-29-tsugi/with-skill/dev-docs/developer-guide.md --source /home/user/japanese-writing-skills/evals/2026-11-29-tsugi/spec.md（仕様メモ）と /home/user/japanese-writing-skills/evals/2026-11-29-tsugi/request.md（依頼）。書き手は Web を使っていない --out /home/user/japanese-writing-skills/evals/2026-11-29-tsugi/with-skill/dev-docs/review/developer-guide.worklist.md`（関連の文書があれば `--related` で渡す。文書の型の資料がある型なら `--genre` を付け、その資料を判断の基準に加える：技術ブログは `--genre blog` と `genres/blog.md`、調査・分析レポートは `--genre report` と `genres/investigation-report.md`、開発者ドキュメントは `--genre devdocs` と `genres/dev-docs.md`）。
2. self-review.md の 1〜6 回目を順に行い、作業表のすべての行の「判断」の欄を埋める。スクリプトが挙げない対象は、各回の拾い方で表に行を足す。
3. 判断が `直す` の行のうち技術の内容や手順に関わるものは、作業表の後ろに、回ごとに `P1-01`、`P2-01`… と番号を付け、output-format.md の形で書く。根拠は、一次資料の箇所の引用、本文の別の箇所、スキルの基準の節のどれか。
4. 終える前に `python -I /home/user/japanese-writing-skills/.github/skills/tech-writing-ja/scripts/review_worklist.py --check /home/user/japanese-writing-skills/evals/2026-11-29-tsugi/with-skill/dev-docs/review/developer-guide.worklist.md` を流し、空の行がないことを確かめる。

## 重さの目安

- 高：一次資料にない値・条件を事実として書いている。読者がそのとおりに実装・実行すると誤る。
- 中：だれの行為か分からない。手順がつながらない、権限が足りない。読者に要る形が欠けている。
- 低：書き出し、前置き、略語の展開の要否、読者の呼び方、表記。

## 報告

結果のファイル（作業表）のパス、回ごとの行数と `直す` の件数、重さごとの件数、特に重要な点 3 つの題だけを返す。
