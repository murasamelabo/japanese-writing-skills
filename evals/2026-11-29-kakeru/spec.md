# 架空サービス仕様メモ：Kakeru（カケル）予約 API v2

> このメモは評価用の架空サービスの仕様です。実在のサービスとは関係ありません。
> 書き手（開発者ドキュメント・API リファレンスの作成者）に渡す「社内の生メモ」を想定しており、
> 表記・粒度はわざとそろえていません。

## 1. サービス概要

- Kakeru は、コワーキングスペースや貸し会議室の運営事業者（以下「オペレーター」）向けの予約管理 SaaS。
- Kakeru API は、オペレーターが自社サイト・アプリ・社内システムから、スペースの空き確認・予約・取消を行うための REST API。
- 想定読者：オペレーター側の Web/アプリ開発者。日本の中小事業者が多く、英語のドキュメントは読みにくいという声がある。
- 現行は v2。v1 は 2026-03-31 に提供終了済み（v1 からの移行の話はドキュメントでは 1〜2 文でよい）。
- ベース URL
  - 本番: https://api.kakeru.example/v2
  - サンドボックス: https://sandbox.api.kakeru.example/v2 （データは毎日 04:00 JST にリセット。決済は発生しない）
- 管理画面: https://console.kakeru.example （API キーの発行、Webhook の登録はここ）

## 2. 認証

- API キー方式。管理画面の［設定］→［API キー］で発行。
- キーの種類
  - `kk_live_` で始まる：本番用
  - `kk_test_` で始まる：サンドボックス用。本番 URL に送ると 401。逆も 401。
- 送り方：`Authorization: Bearer <API キー>`
- キーごとにスコープを付ける：`spaces:read`, `reservations:read`, `reservations:write`, `webhooks:manage`
  - スコープ不足は 403 `insufficient_scope`
- キーは 1 アカウント最大 10 個。ローテーション用に、新キー発行後も旧キーは「失効」操作をするまで有効。
- キーの値は発行時に 1 回だけ表示。再表示不可。

## 3. 共通仕様

- リクエスト／レスポンスは JSON（UTF-8）。`Content-Type: application/json` 必須（POST/PATCH）。
- 日時は RFC 3339、タイムゾーン付き。レスポンスは常に `+09:00`。リクエストは任意のオフセット可、内部で JST に変換。
- 金額は整数・円・税込み（`amount` フィールド）。
- ID は接頭辞付き文字列：`spc_`（スペース）、`slt_`（枠）、`rsv_`（予約）、`whk_`（Webhook）、`evt_`（イベント）。
- ページネーション：カーソル方式。`limit`（1〜100、既定 20）と `starting_after`（前ページ最後の ID）。レスポンスに `has_more` と `next_cursor`。
- バージョン指定：URL の `/v2`。加えて任意で `Kakeru-Version: 2026-10-01` ヘッダーで日付版を固定できる。省略時はアカウント作成時点の日付版。
- 冪等性：POST には `Idempotency-Key` ヘッダーを付けられる（推奨、予約作成では強く推奨）。同じキーは 24 時間有効。同じキーで中身が違うリクエストは 422 `idempotency_key_reused`。
- レート制限：キーごとに 毎秒 10 リクエスト、バースト 20。超過で 429。レスポンスヘッダー `X-RateLimit-Limit` `X-RateLimit-Remaining` `X-RateLimit-Reset`（UNIX 秒）。429 には `Retry-After`（秒）。
  - サンドボックスは 毎秒 2 リクエスト。

### エラー形式

```json
{
  "error": {
    "type": "invalid_request",
    "code": "slot_unavailable",
    "message": "The requested slot is no longer available.",
    "param": "slot_id",
    "request_id": "req_8f2a91c0"
  }
}
```

- `message` は英語固定（日本語化の予定なし）。画面に出すなら `code` で分岐してアプリ側で文言を持つこと。
- type 一覧：`invalid_request`(400/404/409/422), `authentication_error`(401), `permission_error`(403), `rate_limit`(429), `api_error`(500/503)
- 主な code：
  - `parameter_missing`, `parameter_invalid` (400)
  - `resource_not_found` (404)
  - `slot_unavailable` (409) 枠が埋まった
  - `reservation_not_cancellable` (409) 開始 1 時間前を切った、または既に取消済み
  - `idempotency_key_reused` (422)
  - `invalid_api_key` (401), `insufficient_scope` (403)
  - `rate_limited` (429)
  - `internal_error` (500), `maintenance` (503) ※メンテ予告は status.kakeru.example
- 500/503 と 429 はリトライ可（指数バックオフ推奨、最大 5 回くらい）。409 はリトライしても無駄。

## 4. リソースとエンドポイント

### Space（スペース）
- 会議室・ブース・フリー席など予約できる単位。オペレーターが管理画面で登録（API からは作成不可、読み取りのみ）。
- フィールド：`id`, `name`, `type`(`meeting_room` | `booth` | `hot_desk`), `capacity`(int), `location`{`name`, `address`}, `amenities`(string[]: `monitor`, `whiteboard`, `wifi`, `phone_booth` など), `hourly_rate`(int 円), `status`(`active` | `inactive`), `created_at`
- `GET /spaces` 一覧。クエリ：`type`, `min_capacity`, `status`（既定 active）, ページネーション。スコープ `spaces:read`
- `GET /spaces/{space_id}` 取得

### Slot（枠）
- スペースの予約可能な時間の単位。30 分刻み。オペレーターの営業時間設定から自動生成。
- `GET /spaces/{space_id}/slots`
  - クエリ：`from`, `to`（必須、最大 14 日の範囲。超えると 400 parameter_invalid）, `available_only`(bool, 既定 true)
  - 返す：`id`, `space_id`, `start_at`, `end_at`, `available`(bool)
  - スコープ `spaces:read`
  - ページネーションなし（14 日 × 30 分で最大 672 件なので一括）

### Reservation（予約）
- フィールド：`id`, `space_id`, `slot_ids`(string[]、連続した枠であること), `start_at`, `end_at`, `status`(`confirmed` | `cancelled` | `completed` | `no_show`), `customer`{`name`, `email`, `phone`(任意)}, `attendees`(int), `amount`(int), `note`(string, 最大 500 文字), `metadata`(object, キー最大 20 個、値は文字列 500 文字まで、オペレーター側の自由欄), `created_at`, `cancelled_at`(nullable)
- `POST /reservations` 作成。スコープ `reservations:write`
  - 必須：`space_id`, `slot_ids`, `customer.name`, `customer.email`, `attendees`
  - `slot_ids` は 1〜16 個（最大 8 時間）、連続していないと 400 parameter_invalid
  - `attendees` が `capacity` を超えると 400 parameter_invalid
  - 枠が他の予約で埋まっていたら 409 slot_unavailable
  - 作成時点で status は `confirmed`。決済はオペレーターの契約次第で Kakeru 側では扱わない（amount は表示・記録用）。
  - 成功は 201。
- `GET /reservations` 一覧。クエリ：`space_id`, `status`, `from`, `to`（start_at で絞り込み）, ページネーション。スコープ `reservations:read`
- `GET /reservations/{reservation_id}` 取得
- `PATCH /reservations/{reservation_id}` 更新。変えられるのは `attendees`, `note`, `metadata`, `customer.phone` だけ。時間やスペースの変更は不可 → 取消して取り直す。
- `POST /reservations/{reservation_id}/cancel` 取消。開始 1 時間前までのみ。理由 `reason`(任意, 最大 200 文字)。取消後 status=cancelled、`cancelled_at` が入る。枠はすぐ空く。
  - 取消は DELETE ではないので注意（履歴を残すため）。
- `completed` / `no_show` は終了時刻後に Kakeru が自動で付ける（チェックイン端末の記録による）。API からは変えられない。

### Webhook
- 管理画面または API で登録。API：`POST /webhooks`（`url`, `events`[]）、`GET /webhooks`、`DELETE /webhooks/{webhook_id}`。スコープ `webhooks:manage`
- URL は https 必須。最大 5 個。
- イベント：`reservation.created`, `reservation.updated`, `reservation.cancelled`, `reservation.completed`, `reservation.no_show`, `space.updated`
- ペイロード：`{ "id": "evt_...", "type": "reservation.created", "created_at": "...", "data": { "object": { ...Reservation... } } }`
- 署名：ヘッダー `Kakeru-Signature: t=<UNIX秒>,v1=<hex>`。`v1` は `<t>.<生のリクエストボディ>` を Webhook ごとの署名シークレット（`whsec_` で始まる、登録時に 1 回だけ返る）で HMAC-SHA256。タイムスタンプが 5 分以上ずれていたら拒否推奨（リプレイ対策）。
- 受け側は 10 秒以内に 2xx を返す。返らなければ再送：1 分, 5 分, 30 分, 2 時間, 6 時間, 12 時間, 24 時間 の計 7 回。全部失敗すると Webhook が自動で無効化され、管理者にメール。
- 順序保証なし、重複配信ありうる → `id` で重複排除、`data.object` の最新を `GET` で取り直すのが確実。

## 5. SDK・ツール
- 公式 SDK：Node.js（`@kakeru/node`, Node 18+）、Python（`kakeru`, 3.9+）。他言語は REST 直叩き。
- CLI：`kakeru` コマンド（`npm i -g @kakeru/cli`）。`kakeru listen --forward-to localhost:3000/webhooks` でサンドボックスの Webhook をローカルに転送できる。

## 6. ドキュメントでほしいもの
- 開発者ドキュメント（はじめに〜クイックスタート〜主要なガイド：認証、予約の流れ、エラー処理とリトライ、Webhook の受け方）
- API リファレンス（エンドポイントごとに、説明・パラメーター表・リクエスト例・レスポンス例・エラー）
- 例示の名前：会社は「サンプル株式会社」、スペースは「渋谷 3F 会議室 A」など。実在の個人名・企業名は使わない。メールは example.com。
