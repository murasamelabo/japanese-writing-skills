# 開いた資料の記録：developer-guide.md

| 資料 | 開いた手段 | 日付 | 確かめた主張 |
|---|---|---|---|
| `evals/2026-11-29-tsugi/spec.md`（Tsugi API v1 仕様メモ、2026 年 11 月時点） | 原文を全文読んだ | 2026-11-29 | 概念と ID の接頭辞（第 1 節）、環境・ベース URL・レート制限・サンドボックスの初期化・ヘッダー（第 2 節）、API キーの接頭辞とスコープ（第 3 節）、エンドポイントの作成・更新・無効化・シークレットの更新（第 4.1〜4.6 節）、イベントの送信と Idempotency-Key（第 4.7 節）、配信の一覧・取得・再送（第 4.8〜4.10 節）、配信ヘッダー・成功と失敗の条件・3xx と 410（第 5.1 節）、署名の計算と検証・5 分の許容・定数時間比較（第 5.2 節）、再試行の回数と間隔・5 日で無効（第 5.3 節）、at-least-once と順序の非保証（第 5.4 節）、エラー code と再試行の可否（第 6 節）、SDK の版・動作環境・検証関数（第 7 節）、保持期間 30 日（第 8 節） |
| `evals/2026-11-29-tsugi/request.md`（依頼の第 1 節） | 原文を読んだ | 2026-11-29 | 名義、読者、目的、成果物の構成、コードの言語 |
| `.github/skills/tech-writing-ja/SKILL.md`、`references/genres/dev-docs.md`、`references/principles/`（accuracy-and-sources 第 9 節、plain-ja-and-terminology、hands-on-and-verification、document-structure）、`review-kit/self-review.md` | 原文を読んだ | 2026-11-29 | 書き方の基準と自己点検の手順 |
| `.github/skills/japanese-context-writing/references/design/document-design.md` | 原文を読んだ | 2026-11-29 | 設計メモの形 |

Web の資料は開いていない。Node.js の標準機能（`node:http`、`node:crypto`、`fetch`）は、書き手の知識で書いた。実行は確かめていない。

## 修正の段階で開いた資料（2026-11-29）

| 資料 | 開いた手段 | 確かめた主張 |
|---|---|---|
| `review/developer-guide.worklist.md`、`review/api-reference.worklist.md` | 原文を読んだ | 指摘 16 件・6 件と範囲の外で気づいたこと |
| `spec.md` | 直した文を照らした | 5.1（410、3xx）、5.3（5 日間）、4.3・4.8・4.10（スコープ）、4.7（有効なエンドポイントへ配信）、第 6 節、第 7 節 |
| `references/principles/revision-and-review.md`、`accuracy-and-sources.md` 第 9 節 | 原文を読んだ | 直し方、仕様の欠けの扱い |

Web の資料は開いていない。SDK のドキュメントは見られないため、`verifyWebhook` の振る舞いは確かめていない。
