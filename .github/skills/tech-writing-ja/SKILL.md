---
name: tech-writing-ja
description: '日本語の技術文書（技術書の章、技術ブログ（Qiita、Zenn、テックブログ）、設計書、運用手順書、ハンズオン記事、開発者ドキュメント、API リファレンス、調査・分析レポート、障害の事後報告）を書く・直す・レビューするときに使う。筆者から第三者の読者への視点（AI の作業報告や制作の事情を本文に入れない）、技術文書の日本語の 7 原則、略語と用語、図・画面・表の語り方と本文との一致、一次資料での事実確認、実機手順の前後関係と ON/OFF 比較、章の構成と組み替えの継ぎ目、修正で入る誤りの防ぎ方、観点を分けたレビュー（担当への依頼文と出力形式つき）、機械の点検スクリプトを扱う。敬語や一般の言い回し、スライド、英文は扱わない。'
---

# 日本語の技術文書を書く・直す・レビューする

第三者の読者が、技術の仕組みと動き方を、筆者の言葉で順に理解できる文書にするためのスキルです。この SKILL.md は入口で、作業に合う資料だけを読みます。

## 使い方

| やること | 読むもの |
|---|---|
| 新しく書く | 下の「原則」と、[procedures.md](references/procedures.md) の手順 A。構成は [document-structure.md](references/principles/document-structure.md)、日本語は [plain-ja-and-terminology.md](references/principles/plain-ja-and-terminology.md) |
| 既存の文書を直す、指摘に対応する | [procedures.md](references/procedures.md) の手順 B と、[revision-and-review.md](references/principles/revision-and-review.md)（第 3 節に修正の種類ごとに壊れやすいもの） |
| レビューする | [review-kit/README.md](review-kit/README.md) |
| 書き上げた直後に自分でレビューする | [procedures.md](references/procedures.md) の手順 D と [review-kit/self-review.md](review-kit/self-review.md) |
| ほかのエージェントに書かせる | 呼び出す前に、[procedures.md](references/procedures.md) の「書く担当とレビューする担当を分ける」を読む |
| 文書の型に合わせる | [references/genres/](references/genres/README.md)（開発者ドキュメント [dev-docs.md](references/genres/dev-docs.md)、技術ブログ [blog.md](references/genres/blog.md)、調査・分析レポートと障害の事後報告 [investigation-report.md](references/genres/investigation-report.md)）。第 7 節に一般の規則との違い、第 8 節にレビューで見ること |
| 事実の確かめ方、手順の検証、図と画面 | [accuracy-and-sources.md](references/principles/accuracy-and-sources.md)、[hands-on-and-verification.md](references/principles/hands-on-and-verification.md)、[author-voice-and-figures.md](references/principles/author-voice-and-figures.md) |
| 仕上げの確認 | [failure-patterns-and-checklist.md](references/principles/failure-patterns-and-checklist.md) のチェックリスト |
| 点検スクリプトを使う | [scripts/README.md](scripts/README.md) |

文書に固有の決まり（文体、構成の型、例示名、出してはいけない名前、用語、一次資料、文書に固有の検査）は、文書の **プロファイル** に書きます。ひな形は [templates/project-profile.md](templates/project-profile.md) です。文書のリポジトリにプロファイルがあれば最初に読み、このスキルの一般の基準と食い違うときはプロファイルに従います。

## 原則

1. **読者は第三者である。筆者から読者へ書く。**（技術ブログでは、筆者の経験と動機を入れる。→ [blog.md](references/genres/blog.md)） AI から依頼者への作業報告や弁解（「読み取りだけで、状態は変えません」）、第三者の調査報告の調子（「公式資料は〜を挙げています」の連発）、編集の言い訳、検証環境・撮影・レビューの事情を本文に書かない。検証環境の説明は前付けに一度だけ書く。→ [author-voice-and-figures.md](references/principles/author-voice-and-figures.md)
2. **いまの記事として書く。** 元の資料との比較や「引き継いだ」のような制作の説明をしない。削除された機能は 1〜2 文にとどめる。版で違う既定値や動作は、今サポートされている版を列にした表にする。
3. **技術文書の日本語の 7 原則を守る。** ①節・段落は主題の事実か要点から始める（予告や読み方の助言で始めない）。②主語と前提を先に出す。③言いたいことを肯定の形で先に書く（部分否定と全部否定を取り違えない）。④図に描いていないことを本文で断らない。⑤方針を宣言するだけの文にしない。⑥1 文に 1 つの話題。⑦用語を一義に使い、本文・図・ほかの章までそろえる。→ [plain-ja-and-terminology.md](references/principles/plain-ja-and-terminology.md)
4. **読者が知らない略語は、冒頭のリード文・キーポイント・見出しを含めた初出で、正式名称を先に書く。** 読者が知っている略語（開発者向けの文書の API、SDK など）は展開しない。展開の形は文書の中でそろえる。
5. **読者にしてほしいことは、読者の行為として書く。** 教材の語り口（「〜しましょう」）は使わないが、手順書やガイドで読者に求める行為は「〜してください」か番号付きの手順で書く。読者の行為とシステムの動作を、主語のない同じ「〜します」で並べない。読者を「あなた」「〜する方」で呼ばない。→ [plain-ja-and-terminology.md](references/principles/plain-ja-and-terminology.md) の第 1 節
6. **図・画面は、自分で描いた・撮ったものとして、仕組みから語る。** 配置・色・たどる方向の説明から書き始めない。図の中の文字・分岐の向き・図の元・本文を一致させ、描き直した図は画像を開いて確かめる。画面は必要な情報の最小単位で切り取り、直後に要点の表を置く。→ [author-voice-and-figures.md](references/principles/author-voice-and-figures.md)
7. **事実は一次資料で確かめる。** 主体・条件・既定か明示か・段階・言い切りの範囲・数値と日付を 1 つずつ確かめる。出典番号は、そのページにその主張があるものだけに付ける。確かめられないことは書かないか、「要確認」として残す。一次資料が仕様書・設計メモのときも同じで、仕様の欠けをもっともらしい値で埋めない。読者に要る情報が欠けていたら、仮に置いて書き進め、要確認の一覧を成果物の外で依頼者に返す（文書のソースに HTML のコメントで残さない）。→ [accuracy-and-sources.md](references/principles/accuracy-and-sources.md) の第 9 節
8. **手順は、読者が書いたとおりに実行して動くようにする。** 実行する端末・権限・通信の経路を書く。作る前に使わない、消した後に使わない。状態を変える設定は変える前の値に戻す。設定は ON/OFF の前後の差を見せる。クイックスタートは、前の手順の出力を次の手順で使い、作る・確かめる・片付けるまで一巡させる。→ [hands-on-and-verification.md](references/principles/hands-on-and-verification.md)
9. **構成 → 事実 → 図・画面・コード → 日本語 → 機械の点検と通読、の順に進める。** 構成の変更は 1 回にまとめ、直後に継ぎ目（移した段落の指示語、付け替えた番号の中身、手順の前後関係）を確かめる。→ [document-structure.md](references/principles/document-structure.md)
10. **修正で足した文ほど誤りやすい。** 直した文は一次資料で確かめ、前後の段落と同じ対象を扱う節を読み、同じ言い方・同じ形を文書全体（図の中、ほかの章を含む）で探す。→ [revision-and-review.md](references/principles/revision-and-review.md)
11. **機械で数えられるものはスクリプトで数え、中身は人が読む。** スクリプトが拾うのは決まった語の形だけで、仕様にない値、だれの行為か分からない文、つながらない手順は拾えない。機械の点検が 0 件でも、本文を読むレビューは省けない。書き上げたら、手順 D で機械で拾えないものを検出してから渡す。「すべて」「0 件」は、範囲を決めて数えてから書く。
12. **エージェントに文書を書かせる側は、書く担当とレビューする担当を必ず分けて呼び出す。** 書き手の自己レビュー（手順 D）は、別の担当によるレビューの代わりにならない。書いた本人は自分の推測と前提の抜けを見落とし、判断を一括で埋めることもある。→ [procedures.md](references/procedures.md) の「書く担当とレビューする担当を分ける」

## 手順の要点

詳しい手順は [procedures.md](references/procedures.md) にあります。

- **A. 新しく書く**：設計メモ（書き手、読み手、目的、形式・媒体、読み方）→ 構成 → 一次資料で事実を集める → 書く → 図・画面・手順を本文と一致させる → 手順 D。
- **B. 既存の文書を直す**：直す前の写しを残す → 点検スクリプト → 構成 → 事実 → 図・画面・コード → 日本語の順に直す → 同じ形を文書全体で探す → 点検し直す。
- **C. レビューする**：観点ごとに担当を分ける（[review-kit/README.md](review-kit/README.md)）。
- **D. 書き上げた直後にレビューする**：点検スクリプト、作業表（`review_worklist.py`）、[self-review.md](review-kit/self-review.md) の回、開いた資料の記録、報告。省かない。
- **ほかのエージェントに書かせる**：書く担当とレビューする担当を別々に呼び出す。迷う語は、呼び出し側が依頼者に確かめてから受け取る。

## 点検スクリプト

`scripts/` にあり、Node.js 18 以降と Python 3.8 以降で動きます。対象のファイルは書き換えず、出るのは候補です。主に使うのは、`check-tech-writing.mjs`（技術文書に固有の候補）、`doc_links.py`（リンクと目次）、`review_worklist.py`（手順 D の作業表）です。一覧と使い方は [scripts/README.md](scripts/README.md) にあります。

## ほかのスキルとの関係

- 敬語、類義語、助詞と係り先など一般の日本語の判断は、使える環境なら `japanese-context-writing` を併用します。なくても、このスキルの 7 原則で技術文書の地の文は整えられます。
- 技術説明のスライドの構成は `tech-deck-ja`、スライドの文言の推敲は `japanese-editing` か `japanese-context-writing`、英文の推敲は `english-editing` があればそちらを使います。図の点検と言い切りの確認は、スライドでもこのスキルと同じ基準です。
