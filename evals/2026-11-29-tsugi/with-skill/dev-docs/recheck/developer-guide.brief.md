# 依頼：Tsugi の開発者ドキュメント（developer-guide.md）の修正後の確認（1回目、担当 A）

## 先に読むもの

1. `/home/user/japanese-writing-skills/.github/skills/tech-writing-ja/review-kit/reviewer-rules.md`（共通ルール。必ず守る。特に 4「修正後の確認の判定」）
2. 同じフォルダーの `output-format.md`、`examples.md`（特に悪い例 5・6）
3. 文書のプロファイル：`なし（開発者ドキュメント。依頼は /home/user/japanese-writing-skills/evals/2026-11-29-tsugi/request.md、一次資料は /home/user/japanese-writing-skills/evals/2026-11-29-tsugi/spec.md、設計メモは /home/user/japanese-writing-skills/evals/2026-11-29-tsugi/with-skill/dev-docs/work/design-memo.md。/home/user/japanese-writing-skills/.github/skills/tech-writing-ja/references/genres/dev-docs.md を基準に加える）`
4. `/home/user/japanese-writing-skills/.github/skills/tech-writing-ja/references/principles/revision-and-review.md` の第 3 節（修正の種類ごとに壊れやすいもの）と、`failure-patterns-and-checklist.md`

## 対象

- 今の文書：`/home/user/japanese-writing-skills/evals/2026-11-29-tsugi/with-skill/dev-docs/developer-guide.md`（514 行、2026-11-29）。写し：`/home/user/japanese-writing-skills/evals/2026-11-29-tsugi/with-skill/dev-docs/recheck/developer-guide.after-fix.md`
- 前回の確認の版の写し：`/home/user/japanese-writing-skills/evals/2026-11-29-tsugi/with-skill/dev-docs/review/developer-guide.before-review.md`。差分は改行コードの違いを無視して取る（`diff --strip-trailing-cr`）。改行コードが変わった版を普通に比べると、全部の行が変わったように見える。
- 前回の結果：`/home/user/japanese-writing-skills/evals/2026-11-29-tsugi/with-skill/dev-docs/review/developer-guide.worklist.md`。行番号と節番号は前回の版のもの。原文の引用で探す。
- 著者の対応の記録：`/home/user/japanese-writing-skills/evals/2026-11-29-tsugi/with-skill/dev-docs/fix/response.md`（申告。鵜呑みにせず本文で確かめる）。見送りの一覧にある番号は「見送り」でよい。
- あなたが確かめる指摘：G-P1-01〜G-P6-02 の 16 件すべて（対応の記録の G- の番号。前回の結果の番号は頭の G- を外したもの）
- 結果のファイル：`/home/user/japanese-writing-skills/evals/2026-11-29-tsugi/with-skill/dev-docs/recheck/developer-guide.recheck-findings.md`。新しい問題の番号は `N-A-01` から。

## 手順

1. 指摘ごとに、原文の引用を今の本文で探し、判定する。見つからないときは、差分でその段落がどうなったか（直した、移した、消した）を見る。消えたときは、内容が失われていないかも見る。
2. 判定は、指摘の問題が解けたかで決める。書き換え案どおりでなくてよい。次も確かめる。
   - そろえた先・直した先が正しいか（一次資料で）。食い違いが解けただけで「直った」にしない。
   - 著者の記録の「すべて」「0 件」を、本文・図の題・画像の中の文字・図の元・ほかの章まで数えて確かめる。
   - 指摘された言い方と同じ言い方が、ほかの節に残っていないか（文書全体を検索する）。
   - 撮り直しや描き直しを見送って本文の注記で済ませたものは、画像を開いて問題が残っているかを見る。残っていれば、見送りの一覧に番号と理由があるときだけ「見送り」、ないときは「一部」。
3. 今回の修正で入った問題を探す。差分の各かたまりについて、修正の種類を見分け、revision-and-review.md の第 3 節の「直した直後に確かめること」を行う。
   - 事実の訂正・説明の追加：足した文を一次資料と照らす。
   - 用語・表記の統一：本文・図の元・ほかの章を検索し、関係する図の画像を開く。
   - 図の描き直し・画面の撮り直し・コードの変更：画像を開き、本文とコードと照らす。
   - 段落の移動・節の分割・並べ替え：移した段落の頭の 3 文と、段落の中の節番号つきの案内を、移動先で読む。番号を付け替えた一覧の中身を読む。
   - 後片付けの追加・手順の変更：`code_objects.py` で前後関係を確かめる。
4. 構成を変えた修正のときは、`python -I /home/user/japanese-writing-skills/.github/skills/tech-writing-ja/scripts/inventory_diff.py /home/user/japanese-writing-skills/evals/2026-11-29-tsugi/with-skill/dev-docs/review/developer-guide.before-review.md /home/user/japanese-writing-skills/evals/2026-11-29-tsugi/with-skill/dev-docs/recheck/developer-guide.after-fix.md` を流し、なくなったものがないかを確かめて、出力を付録に貼る。
5. `doc_links.py` と `doc_stats.py` を流し、前回からの変化（リンク切れ、番号、改行コード、参考資料の未使用）を見る。

## 出力と報告

`output-format.md` の形（修正後の確認の判定の表を含む）で書く。「一部」と「直っていない」には残っている部分を、「直った」には短いメモを書く。最後の報告は、ファイルのパス、判定ごとの件数（重さ別）、新しい問題の件数（重さ別）、特に重要な点 3 つの題だけ。
