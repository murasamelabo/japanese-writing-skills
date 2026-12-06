---
name: tech-writing-ja
description: '日本語の技術文書（技術書の章、技術ブログ（Qiita、Zenn、テックブログ）、設計書、運用手順書、ハンズオン記事、開発者ドキュメント、API リファレンス、調査・分析レポート、障害の事後報告）を書く・直す・レビューするときに使う。筆者から第三者の読者への視点（AI の作業報告や制作の事情を本文に入れない）、技術文書の日本語の 7 原則、略語と用語、図・画面・表の語り方と本文との一致、一次資料での事実確認、実機手順の前後関係と ON/OFF 比較、章の構成と組み替えの継ぎ目、修正で入る誤りの防ぎ方、観点を分けたレビュー（担当への依頼文と出力形式つき）、機械の点検スクリプトを扱う。敬語や一般の言い回し、スライド、英文は扱わない。'
---

# 日本語の技術文書を書く・直す・レビューする

第三者の読者が、技術の仕組みと動き方を、筆者の言葉で順に理解できる文書にするためのスキルです。全 62 章の技術書で、先行の 1 章を十数回のレビューと修正で磨き（指摘は延べ約 700 件）、その基準で残りの章を直してレビューした経験から、どの分野の技術文書にも当てはまる基準と、レビューの進め方、点検の道具をまとめています。

## 使い方

| やること | 読むもの |
|---|---|
| 新しく書く | 下の「原則」と「手順 A」。構成は [document-structure.md](references/principles/document-structure.md)、日本語は [plain-ja-and-terminology.md](references/principles/plain-ja-and-terminology.md) |
| 既存の文書を直す | 「手順 B」と [revision-and-review.md](references/principles/revision-and-review.md) |
| レビューする | 「手順 C」と [review-kit/README.md](review-kit/README.md) |
| レビューの指摘に対応する | [revision-and-review.md](references/principles/revision-and-review.md) の第 3 節（修正の種類ごとに壊れやすいもの） |
| 文書の型に合わせて書く・直す | 型の資料（[references/genres/](references/genres/README.md)）。どの資料も同じ 8 節の章立てで、第 7 節に一般の規則との違い、第 8 節にレビューで見ることがある |
| 開発者ドキュメント、API リファレンス、クイックスタートを書く・直す | [references/genres/dev-docs.md](references/genres/dev-docs.md)。ガイドとリファレンスの分担、リファレンスの並び、クイックスタートの一巡 |
| 技術ブログの記事を書く・直す | [references/genres/blog.md](references/genres/blog.md)。第 7 節で、ブログで緩める規則（筆者の経験と動機、「〜しましょう」、冒頭の予告、「あなた」）と緩めない規則（事実の確認、版・時点・環境）を先に読む |
| 調査・分析レポート、障害の事後報告を書く・直す | [references/genres/investigation-report.md](references/genres/investigation-report.md)。要約の型、確かさの段階、原因の書き方、優先度の付け方、対策の表、判断事項の型。役員や上位者に宛てるなら、段と依頼の形は japanese-context-writing の「書き手と読み手の関係」の第 2 節で決める |
| 書き上げた直後のレビュー（書き手が行う） | 「手順 D」と [review-kit/self-review.md](review-kit/self-review.md)。担当を立てるなら [review-kit/briefs/timing/post-write.md](review-kit/briefs/timing/post-write.md) |
| 仕上げの確認 | [failure-patterns-and-checklist.md](references/principles/failure-patterns-and-checklist.md) のチェックリスト |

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
12. **エージェントに文書を書かせる側は、書く担当とレビューする担当を必ず分けて呼び出す。** 書き手の自己レビュー（手順 D）は、別の担当によるレビューの代わりにならない。書いた本人は自分の推測と前提の抜けを見落とし、判断を一括で埋めることもある。→ 下の「書く担当とレビューする担当を分ける」

## 手順

### A. 新しく書く

1. 書き手、読み手、目的、形式・媒体、読み方を決め、文体・整理の方法・情報量を決める設計メモを作業用のフォルダーに作る（japanese-context-writing の[文書の設計](../japanese-context-writing/references/design/document-design.md)。使えない環境では、この SKILL.md の使い方の表の型から選ぶ）。文書のプロファイルがあれば、読者、媒体、文体、構成の型、例示名をそこで確かめる。プロファイルがなく、続けて何本も書く文書なら、ひな形から作ることを利用者に提案する。
2. 構成を決める（部の役割、節の順、概念図を置く所、実践の部の節の順）。
3. 一次資料で事実を集める。出典の URL を開き、主張の書かれた箇所を控える。
4. 書く。導入は主題の事実から、主張は肯定の形で先に、略語は初出で展開する。
5. 図・画面・手順を作り、本文と一致させる。
6. 書き上げたら、渡す前に手順 D のレビューを行う。省かない。

### B. 既存の文書を直す

1. 直す前の写しを作業用のフォルダーに残す（構成を変えるなら、後で `inventory_diff.py` で比べる）。
2. 点検スクリプトで候補を洗い出す。
3. 直す順序は手順 A と同じ（構成 → 事実 → 図・画面・コード → 日本語）。
4. 直した後に、同じ言い方・同じ形を文書全体で探す。文字コード・BOM・改行コードを元のままに保つ。
5. 点検スクリプトを流し直し、数値・条件・例外・リンク・目次・コード ブロックが壊れていないことを確かめる。

### C. レビューする

[review-kit/README.md](review-kit/README.md) に従います。観点（技術、構成、日本語、実践の部の手順、図とリンク）ごとに担当を分け、担当には観点ごとの依頼文（[review-kit/briefs/](review-kit/briefs/)）を渡します。サブエージェントを使えない環境では、観点ごとに読み直しの回を分けて、1 人で同じ手順を行います。大きな文書は、機械の点検を全体に流し、本文は抜き取りから始めます。

### 書く担当とレビューする担当を分ける

ほかのエージェント（サブエージェント、別のセッション）に文書を書かせる側（呼び出し側、取りまとめ役）は、次を必ず守ります。

1. **書く担当とレビューする担当を、別々に呼び出す。** 書き手が書き上げて手順 D を終えても、それで受け取らない。続けて、新しい担当に [review-kit/briefs/timing/post-write.md](review-kit/briefs/timing/post-write.md) でレビューさせる。
2. **レビューの担当は、新しく立てる。** 書き手と同じエージェントに続けて頼まない。書き手のやり取りを引き継いだ担当（会話の分岐、書き手の要約を持たせた担当）にもしない。
3. **レビューの担当に渡すのは、文書、一次資料、依頼文、機械の点検の結果、書き手の「開いた資料の記録」と「設計メモ」だけにする。** 書き手の報告、意図の説明、書き手の作業表は渡さない。書き手の判断に引きずられ、同じ所を見落とす。開いた資料の記録は事実の記録、設計メモは文書の仕様なので渡す。担当は、文書が設計メモに合っているかと、設計メモそのものが読み手と目的に合っているかを見る。渡さないと、担当は書き手が開いた資料を知らず、「開いていない資料を根拠にしている」と誤って指摘する。
4. **レビューの担当は文書を直さない。** 指摘を書き手（または新しい書き手）に渡して直させる。直しを頼む依頼には、読ませるファイル（文書、一次資料、指摘のファイル）を名指しし、読んでよいと書く。書き手に最初に渡した作業の範囲（「ほかのフォルダーは開かない」など）が指摘のファイルを外していると、書き手は指摘を読めず、権限の判定に止められることもある。範囲が合わないときは、範囲を広げて頼み直すより、指摘を読める依頼で新しい書き手を立てる。
5. **直した後の確認も、書き手ではない担当が行う。** 指摘の数が多いとき、内容に関わる指摘（「中」以上）があったときは、新しい担当に [review-kit/briefs/timing/recheck.md](review-kit/briefs/timing/recheck.md) で確かめさせる。
6. **迷う語は、呼び出し側が依頼者に確かめてから受け取る。** 書き手とレビューの担当には、同じ語の辞書（japanese-context-writing の `terms.py` の `--store`）を使わせる。担当は依頼者に聞けないので、迷った語を要確認として辞書に書いて返す。呼び出し側は、文書を受け取る前に、`terms.py pending 文書` で要確認の語を 1 語ずつ依頼者に聞き、`terms.py pending --unconfirmed 文書` で件数だけで直した語を「このままでよいか」確かめ、答えを本文に当てる（japanese-context-writing の `references/language/term-checking.md`）。
7. **依頼者への報告に、だれが書き、だれがレビューしたかを書く。** 別の担当によるレビューを行えなかったときは、行えなかったことと理由を書く。

呼び出す相手がいない（1 人で書き、サブエージェントも別のセッションも使えない）ときだけ、書き手が手順 D の自己レビューで代え、報告にそう書きます。

### D. 書き上げた直後にレビューする

文書を書いたエージェントは、渡す前に、自分の文書をレビューして問題を検出し、直します。これは書き手の自己点検で、呼び出し側が別の担当に行わせるレビュー（上の節）の前段です。手順は [review-kit/self-review.md](review-kit/self-review.md) です。

1. 点検スクリプト（`check-tech-writing.mjs`、使える環境なら `check_ja.py`、`doc_links.py`）を流す。候補を直す。定着しているか迷う語は、使える環境なら japanese-context-writing の `terms.py extract` で文書全体から拾い、候補ごとに `terms.py compare --record` で判定する。差がはっきりした語だけを直し、決まらない語は直さずに要確認にする。
2. 作業表を作る（型の資料がある型なら `--genre` を付ける。技術ブログは `blog`、調査・分析レポートは `report`、開発者ドキュメントは `devdocs`）：`python -I <skill>/scripts/review_worklist.py <文書> --source <一次資料> --out <作業用のフォルダー>/<文書のファイル名>.worklist.md`。6 つの回で判断する対象が 1 行ずつ並ぶ。
3. 機械で拾えないものを検出する。self-review.md の 6 つの回（一次資料との突き合わせ、手順をなぞる、だれの行為か、書き出しと前置き、読者に合った語、文書どうしの一致）と、型の資料があれば 7 回目（型の資料の第 8 節）を、回を分けて行い、作業表のすべての行の「判断」の欄を、行ごとに固有の理由で埋める。
4. 判断を書き終えてから直す。直した文を一次資料で確かめ、点検スクリプトを流し直す。`review_worklist.py --check <作業表>` が「すべて埋まっています」と返すまで、手順 D を終えない。
5. チェックリスト（[failure-patterns-and-checklist.md](references/principles/failure-patterns-and-checklist.md)）で確かめ、頭から通読する。
6. 開いた資料の記録を、作業用のフォルダーに `<文書のファイル名>.sources.md` として残す。資料ごとに、名前と URL、開いた手段（原文、要約で取得、検索結果だけ、開けなかった）、日付、その資料で確かめた主張を 1 行ずつ書く。判断や意図は書かない。
7. 依頼者への報告に、作業表のパス、回ごとの指摘と直した件数、残したものとその理由、要確認と仮置きの一覧、件数だけで直した語の一覧（依頼者の確認待ち）を書く。ほかのエージェントに呼ばれた書き手は、「書き手以外の担当によるレビューは呼び出し側が行う」と添える。

## 点検スクリプト

Node.js 18 以降と Python 3.8 以降で動き、外部のパッケージは要りません。`<skill>` は、この SKILL.md のあるフォルダーです。どれも対象のファイルを書き換えません。出てくるのは候補で、判定ではありません。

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

文書のリポジトリの根に `.tech-writing-ja.json` を置くと、`check-tech-writing.mjs` と `doc_stats.py` が自動で読みます（略語の一覧、展開しない略語、出してはいけない名前、図と画面の接頭辞など）。例は [templates/tech-writing-ja.json](templates/tech-writing-ja.json) です。

## どのハーネスでも使うために

- 置き場所：スキルの仕組みがあるハーネスでは、このフォルダーをそのハーネスのスキルのフォルダーに置きます（例：Claude Code は `~/.claude/skills/tech-writing-ja/`、GitHub Copilot は `~/.copilot/skills/tech-writing-ja/`）。スキルの仕組みがないハーネスでは、`AGENTS.md` やカスタム指示に「日本語の技術文書を書く・直す・レビューするときは `<skill>/SKILL.md` を読んで従う」と書きます。
- このスキルは、ファイルを読む・検索する・書く、コマンドを実行する、の基本の機能だけを前提にしています。パスはすべて、この SKILL.md からの相対パスです。
- **画像を開く機能** があれば、図と画面は必ず開いて確かめます。なければ、図の元（ソース）の文字列で確かめ、それもできなければ「要確認」として残します。
- **一次資料を読む機能**（ドキュメントの検索、Web の取得）がないか、一次資料につながらないときは、[accuracy-and-sources.md](references/principles/accuracy-and-sources.md) の第 6.1 節に従います（本文には書いてよいが、確かめていない主張を報告で一覧にし、開いていない資料を参考資料に載せない）。
- **ほかのエージェントに文書を書かせる** ときは、書く担当とレビューする担当を必ず分けて呼び出します（上の「書く担当とレビューする担当を分ける」）。書き手のサブエージェントは、さらに担当を立てられないことが多く、自分の推測を見落とします。
- **サブエージェント** を立てられるなら、review-kit の観点ごとに担当を分けます。立てられなければ、観点ごとに回を分けて 1 人で読みます。
- コマンドの実行の許可が要る環境では、点検スクリプトは読み取りだけで、対象を書き換えないことを伝えて許可を得ます。
- 文書のファイルを直すときは、文字コード・BOM・改行コードを保つ方法を使います（Windows の Git Bash の `sed -i` は、CRLF のファイルを LF に変えることがあります）。

## ほかのスキルとの関係

- 敬語、類義語、助詞と係り先など一般の日本語の判断は、使える環境なら日本語の文章全般を扱うスキル（例：`japanese-context-writing`）を併用します。なくても、このスキルの 7 原則で技術文書の地の文は整えられます。
- 技術説明のスライドの構成は `tech-deck-ja`、スライドの文言の推敲は `japanese-editing` か `japanese-context-writing`、英文の推敲は `english-editing` があればそちらを使います。スライドは報告調、文書は文書の文体という違いがあります。図の点検（分岐の向き、図の中の文字）と言い切りの確認は、スライドでもこのスキルと同じ基準です。
- 点検スクリプトの分担：日本語全般の候補（同じ文末の連続、否定の重なり、予告の前置き、機能動詞、長い文）は `japanese-context-writing` の `check_ja.py`、技術文書に固有の候補（書き手の視点の混入、図のメタな説明と断り書き、略語の未展開、メモ書きの表、出してはいけない名前）は `check-tech-writing.mjs` が見ます。`check-tech-writing.mjs` にも文末と否定の項目がありますが、使える環境では `check_ja.py` の結果を優先します。

## 参照資料

| ファイル | 内容 |
|---|---|
| **どの技術文書にも当てはまる観点（principles/）** | |
| [references/principles/author-voice-and-figures.md](references/principles/author-voice-and-figures.md) | 読者は第三者、いまの記事として書く、前付けと保守の記録、図の語り方、図の断り書き、図と本文の一致（分岐の向き、図の中の文字）、画面の切り取りと要点の表、画面を置く場所、表の使い方 |
| [references/principles/plain-ja-and-terminology.md](references/principles/plain-ja-and-terminology.md) | 文体、読者への指示と呼び方、段落の頭の前置き、技術文書の日本語の 7 原則と例、略語の初出展開、用語と表記の統一、硬い語の言い換え、否定の連続、文末のくり返し、メモ書きの表 |
| [references/principles/document-structure.md](references/principles/document-structure.md) | 章の流れ（何か → なぜその形か → 仕組み → 内部 → 実践）、章の型と部の役割、図と表の使い分け、基本と詳細の切り分け、標準と実装の区別、概念図の置き方、見出しと節の大きさ、案内の行とリンク、まとめ、構成を変えるときの継ぎ目 |
| [references/principles/accuracy-and-sources.md](references/principles/accuracy-and-sources.md) | 事実を述べる文ごとに確かめること、言い切りすぎ、一般の記述の当てはめ、版の違いとセキュリティ更新、出典の付け方、一次資料、根拠の台帳、仕様の欠けと要確認の置き場所 |
| [references/principles/hands-on-and-verification.md](references/principles/hands-on-and-verification.md) | 実践の部の組み立て、ON/OFF の比較、試験用のオブジェクトと手順の前後関係、実行する場所と通信の経路、コードの正しさ、コードと画面の一致、例示名 |
| [references/principles/revision-and-review.md](references/principles/revision-and-review.md) | 作業の順序、修正の種類ごとに壊れやすいもの、同じ形の検索、ファイルの形式の保ち方、対応の記録、レビューの進め方、抜き取り、終わりの目安 |
| [references/principles/failure-patterns-and-checklist.md](references/principles/failure-patterns-and-checklist.md) | 避ける失敗の 9 類型と、段階ごとのチェックリスト |
| **文書の型（genres/）** | |
| [references/genres/README.md](references/genres/README.md) | 文書の型の資料の一覧、共通の 8 節の章立て、資料を足すときの決まり |
| [references/genres/dev-docs.md](references/genres/dev-docs.md) | 開発者ドキュメントと API リファレンス：はじめに・クイックスタート・ガイド・リファレンスの分担、リファレンスの並び、クイックスタートの一巡、ガイドの判断の表 |
| [references/genres/blog.md](references/genres/blog.md) | 技術ブログ：題・冒頭・本題・おわりにの組み立て、事実と意見の分け方、根拠とリンク、記事の種類ごとの要点、口調、緩める規則と緩めない規則、書き上げ後に見ること（Qiita と Zenn の人気記事 17 本の分析から） |
| [references/genres/investigation-report.md](references/genres/investigation-report.md) | 調査・分析レポートと障害の事後報告：構成、1 ページの要約の型、確かさの段階、原因の層と確かめ方、原因に見えて違ったもの、優先度の付け方、対策の表、判断事項の型、数の示し方、未確定の事項の区分、経緯の表、結び、口調、書き上げ後に見ること（評判の報告書の分析から） |
| [review-kit/](review-kit/README.md) | 観点ごとのレビューの手引き、担当の共通ルール、出力の形、良い指摘と悪い指摘の例、依頼文、書き手の読み直し（[self-review.md](review-kit/self-review.md)）、機械の点検とレビューの分担 |
| [templates/](templates/project-profile.md) | 文書のプロファイルのひな形と、点検スクリプトの設定の例 |
| [scripts/](scripts/) | 点検スクリプト |
