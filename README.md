# 日本語の文章のためのスキル集

AI のエージェント（Claude Code、GitHub Copilot など）で、日本語の文章を書く・直す・レビューするためのスキルを置くリポジトリです。スキルの本体は、このリポジトリが正本です。各ハーネスのスキルのフォルダーにあるものは写しです。

## スキル

| スキル | 担当 |
|---|---|
| [japanese-context-writing](.github/skills/japanese-context-writing/SKILL.md) | 日本語全般。目的、読み手、語り手、媒体に合わせて、語・助詞・敬語・文末・構成を選ぶ。AI 自身の返答、利用者の名義の下書き、メール、案内、解説、要約、随筆、スライドの言い回し、指摘の返し方、上位者や依頼者に宛てる報告書と提案書（書き手と受け手の関係から段と依頼の形を決める）、書き手・読み手・目的・形式・読み方から文体と整理と情報量を決める文書の設計（報告書、提案書、議事録、勉強会のスライド、商品説明、プレスリリースなどの型）を扱う |
| [tech-writing-ja](.github/skills/tech-writing-ja/SKILL.md) | 日本語の技術文書（技術書の章、技術ブログ、設計書、手順書、開発者ドキュメント、API リファレンス）。筆者の視点、技術文書の日本語の 7 原則、図・画面と本文の一致、一次資料での事実確認、実機手順の前後関係、章の構成、観点を分けたレビュー、書き手の読み直しの手順（機械で拾えないもの）、点検スクリプト |

2 つは併せて使う前提です。技術文書では、構成・事実・図・手順・レビューを tech-writing-ja が、言い回しの細かな判断を japanese-context-writing が受け持ちます。点検スクリプトは、日本語全般の候補を `check_ja.py`、技術文書に固有の候補を `check-tech-writing.mjs` が見ます。

ほかのリポジトリにある関連のスキル（このリポジトリには入れていません）：

- `japanese-editing`、`tech-deck-ja` ほか：スライドの構成と推敲（[murasamelabo/AISlide](https://github.com/murasamelabo/AISlide) の `.github/skills/`）
- `yomiyasu`：AI が書いた日本語の推敲（[nanaism/yomiyasu](https://github.com/nanaism/yomiyasu)、MIT）

## 構成

```text
.github/skills/
  japanese-context-writing/   SKILL.md、references/、scripts/check_ja.py
  tech-writing-ja/            SKILL.md、references/、review-kit/、templates/、scripts/
tests/
  test_check_ja.py             check_ja.py のテスト
  test_tech_writing_scripts.py tech-writing-ja のスクリプトの動作確認
```

## 置き方

スキルのフォルダーを、名前を変えずに、使うハーネスのスキルのフォルダーへ写します。

| ハーネス | 個人で使う | プロジェクトで使う |
|---|---|---|
| Claude Code | `~/.claude/skills/<スキル名>/` | `<project>/.claude/skills/<スキル名>/` |
| GitHub Copilot（VS Code、CLI） | `~/.copilot/skills/<スキル名>/` | `<project>/.github/skills/<スキル名>/` |
| スキルの仕組みがないハーネス | `AGENTS.md` やカスタム指示に「日本語の文章を書く・直すときは `<パス>/SKILL.md` を読んで従う」と書く | 同左 |

- 写しはリンクではないので、このリポジトリで直したら写し直します。
- 同じ名前のスキルが複数の場所にあるときは、どれが読まれるかに頼らず、1 か所にそろえます。
- スクリプトは Node.js 18 以降と Python 3.8 以降で動き、外部のパッケージは要りません。

## 頼み方の例

だれの立場で、だれに向けて書くかを添えると、だれの判断や行為を述べるかがはっきりします。

```text
/japanese-context-writing
私の名義で、取引先宛ての依頼メールを書いてください。勉強会資料を11月26日までに確認してほしいです。
対応は任意で、難しい場合は返信不要です。相手に判断を委ねる言い方にしてください。
```

```text
/tech-writing-ja
docs/chapter-03.md をレビューしてください。技術の正しさと日本語を分けて見て、
指摘は原文の引用・根拠・書き換え案の形で返してください。本文は直さないでください。
```

- 推敲では、変えたいところと残したいところを伝えます（「見たことと感想は区別し、語り手の一人称と間は残してください」）。
- 言い方を比べるときは、読み手と内容をそろえて 2 案を求めます。理由も知りたいときは、判断の理由を求めます。
- 提案を告知文に整えるときは、案の段階であることや、だれが提案し、だれが決めるかを伝えます。

## 開発

```text
python -m unittest discover -s tests
```

- テキストの改行は `.gitattributes` で管理しています（リポジトリの中は LF）。スキルのファイルを直すときは、文字コードと BOM の有無を元のままにします。
- 点検スクリプトを変えたら、実際の文書に流して候補の数と中身を確かめます（誤検出が増えていないか）。候補は判定ではありません。
- スキルの `description` は 1,024 字以内にします。
- 読み手の実験、評価の仕組み、調査の全文は、非公開の YuruGengoJapanese に残してあります。スキルには、その結果と要点だけを入れています。

### 改善の候補

- `check_ja.py` と `check-tech-writing.mjs` の重なり（同じ文末の連続、否定の重なり、予告の前置きを両方が見ている）を整理する。
- japanese-context-writing の `description` は 384 字（1,110 バイト）。バイト数で数えるハーネスに備えて短くするか確かめる。
- tech-writing-ja の参照資料とレビューの手引きの例は、Active Directory の技術書から取ったものが多い。ほかの分野の例を足し、ほかの分野の技術文書で使って確かめる（略語の自動検出 `--acronyms auto`、プロファイルのひな形）。
- 読み手の実験は、書き手本人 1 人の結果である。ほかの読み手で確かめる。
- AISlide の `japanese-editing` の参照資料 `document-editing.md` と、このリポジトリの 2 つのスキルの内容をそろえ続ける方法を決める。
- 名前を出したときだけ使う `japanese-writing` と、同じ名前で日本語なら常に使う版がハーネスに同時に出ていて、japanese-context-writing と役割が重なる。どれを使うかを決める。
