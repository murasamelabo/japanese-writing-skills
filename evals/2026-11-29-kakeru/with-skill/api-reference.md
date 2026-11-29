# Kakeru 予約 API v2 リファレンス

<!-- 要確認（仕様メモにない点。例では次のように仮置きした）:
  ・一覧レスポンスの配列のキー名（data とした）。スロット一覧の包み方
  ・POST /webhooks と GET /webhooks のレスポンスのフィールド（id, url, events, 登録時のみ secret）
  ・PATCH と cancel のレスポンスが更新後・取消後の予約であること
  ・DELETE /webhooks/{webhook_id} の成功時のステータスコードと本文
  ・space.updated の data.object が Space であること -->

Kakeru 予約 API（Application Programming Interface）は、コワーキングスペースや貸し会議室を運営する事業者（以下「オペレーター」）が、自社のサイト・アプリ・社内システムから、スペースの空き確認、予約、取消を行うための API です。HTTP と JSON で呼び出します。v1 は 2026-03-31 に提供を終了しました。v1 を使っていた場合は、このリファレンスのエンドポイントへ切り替えてください。

## 目次

- [1. 接続先と認証](#1-接続先と認証)
- [2. 共通仕様](#2-共通仕様)
- [3. エラー](#3-エラー)
- [4. スペース（Space）](#4-スペースspace)
- [5. 枠（Slot）](#5-枠slot)
- [6. 予約（Reservation）](#6-予約reservation)
- [7. Webhook](#7-webhook)
- [8. SDK とツール](#8-sdk-とツール)

## 1. 接続先と認証

### 1.1 ベース URL

| 環境 | ベース URL | 備考 |
|---|---|---|
| 本番 | `https://api.kakeru.example/v2` | |
| サンドボックス | `https://sandbox.api.kakeru.example/v2` | データは毎日 04:00（日本標準時、JST）にリセットされる。決済は発生しない |

API キーの発行と Webhook の登録は、管理画面（`https://console.kakeru.example`）で行います。

### 1.2 API キー

API キーは、管理画面の［設定］→［API キー］で発行します。リクエストには `Authorization` ヘッダーでキーを付けます。

```http
Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx
```

- キーの先頭が環境を表します。`kk_live_` は本番用、`kk_test_` はサンドボックス用です。本番 URL にサンドボックス用のキーを送ると 401 になり、逆の組み合わせも 401 になります。
- キーの値は発行時に 1 回だけ表示され、あとから再表示できません。
- キーは 1 アカウントに最大 10 個まで作れます。ローテーションのために、新しいキーを発行したあとも、旧キーは管理画面で失効の操作をするまで使えます。

### 1.3 スコープ

キーごとにスコープを付けます。スコープが足りないリクエストは、403（`insufficient_scope`）で拒否されます。

| スコープ | 許可される操作 |
|---|---|
| `spaces:read` | スペースと枠の取得 |
| `reservations:read` | 予約の取得 |
| `reservations:write` | 予約の作成、更新、取消 |
| `webhooks:manage` | Webhook の登録、一覧、削除 |

## 2. 共通仕様

### 2.1 リクエストとレスポンスの形式

- リクエストとレスポンスの本文は JSON（UTF-8）です。POST と PATCH では `Content-Type: application/json` が必須です。
- 日時は、タイムゾーンを付けた RFC 3339 形式です。リクエストには任意のオフセットを使え、内部で JST に変換されます。レスポンスの日時は常に `+09:00` です。
- 金額は、税込みの整数（円）です。フィールド名は `amount` です。
- ID は接頭辞付きの文字列です。

| 接頭辞 | リソース |
|---|---|
| `spc_` | スペース |
| `slt_` | 枠 |
| `rsv_` | 予約 |
| `whk_` | Webhook |
| `evt_` | イベント |

### 2.2 ページネーション

一覧のエンドポイント（枠の一覧を除く）は、カーソル方式でページを分けます。

| パラメーター | 型 | 既定 | 説明 |
|---|---|---|---|
| `limit` | integer | 20 | 1 ページの件数。1〜100 |
| `starting_after` | string | なし | 前のページの最後の ID。この ID の次から返す |

レスポンスには `has_more`（次のページがあるか）と `next_cursor` が入ります。

### 2.3 バージョンの指定

バージョンは URL の `/v2` で指定します。加えて、`Kakeru-Version` ヘッダーに日付版（例：`2026-10-01`）を付けると、挙動をその日付版に固定できます。ヘッダーを省略すると、アカウントを作成した時点の日付版になります。

### 2.4 冪等性

POST リクエストには `Idempotency-Key` ヘッダーを付けられます。通信の失敗で再送するときに、同じ処理が二重に実行されるのを防ぐ仕組みです。予約の作成（`POST /reservations`）では、付けることを強く推奨します。

- 同じキーは 24 時間有効です。
- 同じキーで、中身の違うリクエストを送ると、422（`idempotency_key_reused`）になります。

### 2.5 レート制限

キーごとに、毎秒 10 リクエスト、バースト 20 リクエストまで受け付けます。サンドボックスは毎秒 2 リクエストです。超えると 429 になります。

| ヘッダー | 内容 |
|---|---|
| `X-RateLimit-Limit` | 制限値 |
| `X-RateLimit-Remaining` | 残りのリクエスト数 |
| `X-RateLimit-Reset` | 制限がリセットされる時刻（UNIX 秒） |
| `Retry-After` | 429 のときだけ付く。再試行までの待ち時間（秒） |

## 3. エラー

エラーのレスポンスは、次の形式の JSON です。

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

| フィールド | 説明 |
|---|---|
| `type` | エラーの大分類 |
| `code` | エラーの種類。処理の分岐にはこの値を使う |
| `message` | 英語の説明文。日本語化の予定はない |
| `param` | 原因になったパラメーター |
| `request_id` | リクエストの識別子 |

画面にエラーを表示するときは、`message` をそのまま出さず、`code` で分岐して、アプリ側で用意した文言を表示してください。

### 3.1 エラーコード

| HTTP | `type` | `code` | 意味 |
|---|---|---|---|
| 400 | `invalid_request` | `parameter_missing` | 必須のパラメーターがない |
| 400 | `invalid_request` | `parameter_invalid` | パラメーターの値が不正 |
| 401 | `authentication_error` | `invalid_api_key` | API キーが不正。本番とサンドボックスのキーの取り違えも含む |
| 403 | `permission_error` | `insufficient_scope` | キーのスコープが足りない |
| 404 | `invalid_request` | `resource_not_found` | 指定したリソースがない |
| 409 | `invalid_request` | `slot_unavailable` | 枠が埋まっている |
| 409 | `invalid_request` | `reservation_not_cancellable` | 開始 1 時間前を過ぎている、または取消済み |
| 422 | `invalid_request` | `idempotency_key_reused` | 同じ `Idempotency-Key` で中身の違うリクエストを送った |
| 429 | `rate_limit` | `rate_limited` | レート制限を超えた |
| 500 | `api_error` | `internal_error` | サーバー側の障害 |
| 503 | `api_error` | `maintenance` | メンテナンス中。予告は `status.kakeru.example` に掲載される |

### 3.2 リトライの方針

- 429、500、503 は再試行できます。待ち時間を指数的に延ばしながら（指数バックオフ）、最大 5 回程度までにしてください。429 では `Retry-After` の秒数だけ待ちます。
- 409 は、同じリクエストを再試行しても結果が変わりません。枠を選び直すか、予約の状態を確かめてください。
- 予約の作成を再試行するときは、最初のリクエストと同じ `Idempotency-Key` を使います。

以降のエンドポイントの「エラー」欄には、そのエンドポイント固有のエラーだけを書きます。認証（401）、スコープ不足（403）、レート制限（429）、サーバー側の障害（500、503）は、すべてのエンドポイントで起こります。

## 4. スペース（Space）

スペースは、会議室、ブース、フリー席など、予約できる単位です。オペレーターが管理画面で登録します。API からは読み取りだけができ、作成や変更はできません。

| フィールド | 型 | 説明 |
|---|---|---|
| `id` | string | スペースの ID（`spc_`） |
| `name` | string | スペースの名前 |
| `type` | string | `meeting_room`（会議室）、`booth`（ブース）、`hot_desk`（フリー席）のいずれか |
| `capacity` | integer | 定員 |
| `location` | object | 所在地。`name`（場所の名前）と `address`（住所） |
| `amenities` | string[] | 設備。`monitor`、`whiteboard`、`wifi`、`phone_booth` など |
| `hourly_rate` | integer | 1 時間あたりの料金（円） |
| `status` | string | `active` または `inactive` |
| `created_at` | string | 作成日時 |

### 4.1 スペースの一覧

`GET /spaces`

スペースを一覧で返します。必要なスコープは `spaces:read` です。

**クエリパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `type` | string | いいえ | スペースの種類で絞り込む |
| `min_capacity` | integer | いいえ | 定員がこの値以上のスペースだけを返す |
| `status` | string | いいえ | 状態で絞り込む。既定は `active` |
| `limit` | integer | いいえ | 1 ページの件数（1〜100、既定 20） |
| `starting_after` | string | いいえ | 前のページの最後の ID |

**リクエスト例**

```bash
curl "https://api.kakeru.example/v2/spaces?type=meeting_room&min_capacity=6" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx"
```

**レスポンス例**

```json
{
  "data": [
    {
      "id": "spc_3Fa01",
      "name": "渋谷 3F 会議室 A",
      "type": "meeting_room",
      "capacity": 8,
      "location": {
        "name": "サンプル株式会社 渋谷オフィス",
        "address": "東京都渋谷区サンプル町 1-2-3"
      },
      "amenities": ["monitor", "whiteboard", "wifi"],
      "hourly_rate": 3000,
      "status": "active",
      "created_at": "2026-04-01T10:00:00+09:00"
    }
  ],
  "has_more": false,
  "next_cursor": null
}
```

**エラー**

| code | 発生する条件 |
|---|---|
| `parameter_invalid` | `type` や `limit` などの値が不正 |

### 4.2 スペースの取得

`GET /spaces/{space_id}`

スペースを 1 件返します。必要なスコープは `spaces:read` です。

**パスパラメーター**

| 名前 | 型 | 説明 |
|---|---|---|
| `space_id` | string | スペースの ID |

**リクエスト例**

```bash
curl "https://api.kakeru.example/v2/spaces/spc_3Fa01" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx"
```

**レスポンス例**

```json
{
  "id": "spc_3Fa01",
  "name": "渋谷 3F 会議室 A",
  "type": "meeting_room",
  "capacity": 8,
  "location": {
    "name": "サンプル株式会社 渋谷オフィス",
    "address": "東京都渋谷区サンプル町 1-2-3"
  },
  "amenities": ["monitor", "whiteboard", "wifi"],
  "hourly_rate": 3000,
  "status": "active",
  "created_at": "2026-04-01T10:00:00+09:00"
}
```

**エラー**

| code | 発生する条件 |
|---|---|
| `resource_not_found` | 指定した ID のスペースがない |

## 5. 枠（Slot）

枠は、スペースの予約できる時間の単位で、30 分刻みです。オペレーターの営業時間の設定から自動で作られます。

| フィールド | 型 | 説明 |
|---|---|---|
| `id` | string | 枠の ID（`slt_`） |
| `space_id` | string | 枠が属するスペースの ID |
| `start_at` | string | 開始日時 |
| `end_at` | string | 終了日時 |
| `available` | boolean | 予約できるか |

### 5.1 枠の一覧

`GET /spaces/{space_id}/slots`

指定した期間の枠を返します。必要なスコープは `spaces:read` です。ページネーションはありません。期間の上限が 14 日で、枠は 30 分刻みなので、最大 672 件を一度に返します。

**パスパラメーターとクエリパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `space_id`（パス） | string | はい | スペースの ID |
| `from` | string | はい | 期間の開始日時（RFC 3339） |
| `to` | string | はい | 期間の終了日時（RFC 3339）。`from` から最大 14 日 |
| `available_only` | boolean | いいえ | `true` なら予約できる枠だけを返す。既定は `true` |

**リクエスト例**

```bash
curl -G "https://api.kakeru.example/v2/spaces/spc_3Fa01/slots" \
  --data-urlencode "from=2026-12-10T09:00:00+09:00" \
  --data-urlencode "to=2026-12-10T12:00:00+09:00" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx"
```

**レスポンス例**

```json
{
  "data": [
    {
      "id": "slt_a1b2c3",
      "space_id": "spc_3Fa01",
      "start_at": "2026-12-10T10:00:00+09:00",
      "end_at": "2026-12-10T10:30:00+09:00",
      "available": true
    },
    {
      "id": "slt_a1b2c4",
      "space_id": "spc_3Fa01",
      "start_at": "2026-12-10T10:30:00+09:00",
      "end_at": "2026-12-10T11:00:00+09:00",
      "available": true
    }
  ]
}
```

**エラー**

| code | 発生する条件 |
|---|---|
| `parameter_missing` | `from` または `to` がない |
| `parameter_invalid` | `from` から `to` までが 14 日を超える |
| `resource_not_found` | 指定した ID のスペースがない |

## 6. 予約（Reservation）

予約は、スペースの連続した枠を押さえた記録です。

| フィールド | 型 | 説明 |
|---|---|---|
| `id` | string | 予約の ID（`rsv_`） |
| `space_id` | string | スペースの ID |
| `slot_ids` | string[] | 予約した枠の ID。連続した枠であること |
| `start_at` | string | 開始日時 |
| `end_at` | string | 終了日時 |
| `status` | string | `confirmed`（確定）、`cancelled`（取消済み）、`completed`（利用済み）、`no_show`（無断欠席）のいずれか |
| `customer` | object | 予約者。`name`、`email`、`phone`（任意） |
| `attendees` | integer | 参加人数 |
| `amount` | integer | 金額（円、税込み）。表示と記録のための値 |
| `note` | string | メモ。最大 500 文字 |
| `metadata` | object | オペレーターが自由に使える欄。キーは最大 20 個、値は 500 文字までの文字列 |
| `created_at` | string | 作成日時 |
| `cancelled_at` | string または null | 取消日時。取り消されていなければ `null` |

`completed` と `no_show` は、終了時刻のあとに Kakeru が、チェックイン端末の記録をもとに自動で設定します。API から変更することはできません。

Kakeru は決済を扱いません。決済はオペレーターの契約で決まり、`amount` は表示と記録のための値です。

### 6.1 予約の作成

`POST /reservations`

予約を作成します。必要なスコープは `reservations:write` です。成功すると 201 を返し、予約の `status` は `confirmed` になります。`Idempotency-Key` ヘッダーを付けることを強く推奨します（[2.4 冪等性](#24-冪等性)）。

**リクエストボディ**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `space_id` | string | はい | スペースの ID |
| `slot_ids` | string[] | はい | 枠の ID。1〜16 個（最大 8 時間）で、連続した枠にする |
| `customer.name` | string | はい | 予約者の名前 |
| `customer.email` | string | はい | 予約者のメールアドレス |
| `customer.phone` | string | いいえ | 予約者の電話番号 |
| `attendees` | integer | はい | 参加人数。スペースの `capacity` 以下にする |
| `note` | string | いいえ | メモ。最大 500 文字 |
| `metadata` | object | いいえ | 自由欄。キーは最大 20 個、値は 500 文字までの文字列 |

**リクエスト例**

```bash
curl -X POST "https://api.kakeru.example/v2/reservations" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: 6f1c2d0e-example-0001" \
  -d '{
    "space_id": "spc_3Fa01",
    "slot_ids": ["slt_a1b2c3", "slt_a1b2c4"],
    "customer": {
      "name": "山田 花子",
      "email": "hanako.yamada@example.com"
    },
    "attendees": 4,
    "note": "プロジェクターを使います"
  }'
```

**レスポンス例**

```json
{
  "id": "rsv_9d8e7f",
  "space_id": "spc_3Fa01",
  "slot_ids": ["slt_a1b2c3", "slt_a1b2c4"],
  "start_at": "2026-12-10T10:00:00+09:00",
  "end_at": "2026-12-10T11:00:00+09:00",
  "status": "confirmed",
  "customer": {
    "name": "山田 花子",
    "email": "hanako.yamada@example.com"
  },
  "attendees": 4,
  "amount": 3000,
  "note": "プロジェクターを使います",
  "metadata": {},
  "created_at": "2026-11-29T15:20:00+09:00",
  "cancelled_at": null
}
```

**エラー**

| HTTP | code | 発生する条件 |
|---|---|---|
| 400 | `parameter_missing` | 必須のパラメーターがない |
| 400 | `parameter_invalid` | `slot_ids` が連続していない、または 1〜16 個の範囲を外れている。`attendees` が `capacity` を超えている |
| 404 | `resource_not_found` | スペースまたは枠がない |
| 409 | `slot_unavailable` | 枠がほかの予約で埋まっている |
| 422 | `idempotency_key_reused` | 同じ `Idempotency-Key` で中身の違うリクエストを送った |

### 6.2 予約の一覧

`GET /reservations`

予約を一覧で返します。必要なスコープは `reservations:read` です。

**クエリパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `space_id` | string | いいえ | スペースの ID で絞り込む |
| `status` | string | いいえ | 状態で絞り込む |
| `from` | string | いいえ | `start_at` がこの日時以降の予約に絞り込む |
| `to` | string | いいえ | `start_at` がこの日時以前の予約に絞り込む |
| `limit` | integer | いいえ | 1 ページの件数（1〜100、既定 20） |
| `starting_after` | string | いいえ | 前のページの最後の ID |

**リクエスト例**

```bash
curl -G "https://api.kakeru.example/v2/reservations" \
  --data-urlencode "space_id=spc_3Fa01" \
  --data-urlencode "status=confirmed" \
  --data-urlencode "from=2026-12-01T00:00:00+09:00" \
  --data-urlencode "to=2026-12-31T23:59:59+09:00" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx"
```

**レスポンス例**

```json
{
  "data": [
    {
      "id": "rsv_9d8e7f",
      "space_id": "spc_3Fa01",
      "slot_ids": ["slt_a1b2c3", "slt_a1b2c4"],
      "start_at": "2026-12-10T10:00:00+09:00",
      "end_at": "2026-12-10T11:00:00+09:00",
      "status": "confirmed",
      "customer": {
        "name": "山田 花子",
        "email": "hanako.yamada@example.com"
      },
      "attendees": 4,
      "amount": 3000,
      "note": "プロジェクターを使います",
      "metadata": {},
      "created_at": "2026-11-29T15:20:00+09:00",
      "cancelled_at": null
    }
  ],
  "has_more": false,
  "next_cursor": null
}
```

**エラー**

| code | 発生する条件 |
|---|---|
| `parameter_invalid` | `status`、日時、`limit` などの値が不正 |

### 6.3 予約の取得

`GET /reservations/{reservation_id}`

予約を 1 件返します。必要なスコープは `reservations:read` です。

**パスパラメーター**

| 名前 | 型 | 説明 |
|---|---|---|
| `reservation_id` | string | 予約の ID |

**リクエスト例**

```bash
curl "https://api.kakeru.example/v2/reservations/rsv_9d8e7f" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx"
```

**レスポンス例**

[6.1 予約の作成](#61-予約の作成)のレスポンス例と同じ形です。

**エラー**

| code | 発生する条件 |
|---|---|
| `resource_not_found` | 指定した ID の予約がない |

### 6.4 予約の更新

`PATCH /reservations/{reservation_id}`

予約の一部を更新します。必要なスコープは `reservations:write` です。更新できるのは、`attendees`、`note`、`metadata`、`customer.phone` の 4 つだけです。時間やスペースは変更できないため、変えたいときは予約を取り消し、取り直してください。

**リクエストボディ**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `attendees` | integer | いいえ | 参加人数。スペースの `capacity` 以下にする |
| `note` | string | いいえ | メモ。最大 500 文字 |
| `metadata` | object | いいえ | 自由欄。キーは最大 20 個、値は 500 文字までの文字列 |
| `customer.phone` | string | いいえ | 予約者の電話番号 |

**リクエスト例**

```bash
curl -X PATCH "https://api.kakeru.example/v2/reservations/rsv_9d8e7f" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx" \
  -H "Content-Type: application/json" \
  -d '{
    "attendees": 6,
    "customer": { "phone": "03-0000-0000" }
  }'
```

**レスポンス例**

```json
{
  "id": "rsv_9d8e7f",
  "space_id": "spc_3Fa01",
  "slot_ids": ["slt_a1b2c3", "slt_a1b2c4"],
  "start_at": "2026-12-10T10:00:00+09:00",
  "end_at": "2026-12-10T11:00:00+09:00",
  "status": "confirmed",
  "customer": {
    "name": "山田 花子",
    "email": "hanako.yamada@example.com",
    "phone": "03-0000-0000"
  },
  "attendees": 6,
  "amount": 3000,
  "note": "プロジェクターを使います",
  "metadata": {},
  "created_at": "2026-11-29T15:20:00+09:00",
  "cancelled_at": null
}
```

**エラー**

| code | 発生する条件 |
|---|---|
| `parameter_invalid` | 値が不正。`attendees` が `capacity` を超えた場合を含む |
| `resource_not_found` | 指定した ID の予約がない |

### 6.5 予約の取消

`POST /reservations/{reservation_id}/cancel`

予約を取り消します。必要なスコープは `reservations:write` です。取消は、予約の開始 1 時間前までです。

履歴を残すため、取消には `DELETE` ではなく、この POST を使います。取り消すと `status` が `cancelled` になり、`cancelled_at` に取消日時が入ります。枠はすぐに空きます。

**パスパラメーターとリクエストボディ**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `reservation_id`（パス） | string | はい | 予約の ID |
| `reason` | string | いいえ | 取消の理由。最大 200 文字 |

**リクエスト例**

```bash
curl -X POST "https://api.kakeru.example/v2/reservations/rsv_9d8e7f/cancel" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx" \
  -H "Content-Type: application/json" \
  -d '{ "reason": "日程の変更のため" }'
```

**レスポンス例**

```json
{
  "id": "rsv_9d8e7f",
  "space_id": "spc_3Fa01",
  "slot_ids": ["slt_a1b2c3", "slt_a1b2c4"],
  "start_at": "2026-12-10T10:00:00+09:00",
  "end_at": "2026-12-10T11:00:00+09:00",
  "status": "cancelled",
  "customer": {
    "name": "山田 花子",
    "email": "hanako.yamada@example.com",
    "phone": "03-0000-0000"
  },
  "attendees": 6,
  "amount": 3000,
  "note": "プロジェクターを使います",
  "metadata": {},
  "created_at": "2026-11-29T15:20:00+09:00",
  "cancelled_at": "2026-12-01T09:30:00+09:00"
}
```

**エラー**

| code | 発生する条件 |
|---|---|
| `parameter_invalid` | `reason` が 200 文字を超えている |
| `resource_not_found` | 指定した ID の予約がない |
| `reservation_not_cancellable` | 開始 1 時間前を過ぎている、または取消済み。再試行しても結果は変わらない |

## 7. Webhook

Webhook は、予約やスペースに変化があったときに、Kakeru から指定した URL へ HTTP リクエストを送る仕組みです。登録は、管理画面か、次の API で行います。必要なスコープは、いずれも `webhooks:manage` です。

- 送り先の URL は https のみです。
- 登録できるのは最大 5 個です。

### 7.1 Webhook の登録

`POST /webhooks`

**リクエストボディ**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `url` | string | はい | 送り先の URL。https のみ |
| `events` | string[] | はい | 受け取るイベントの種類（[7.4 イベント](#74-イベント)） |

**リクエスト例**

```bash
curl -X POST "https://api.kakeru.example/v2/webhooks" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com/webhooks/kakeru",
    "events": ["reservation.created", "reservation.cancelled"]
  }'
```

**レスポンス例**

署名シークレット（`whsec_` で始まる値）は、登録のレスポンスにだけ含まれます。再表示はできないので、受け取ったらすぐに安全な場所へ保存してください。

```json
{
  "id": "whk_5c4b3a",
  "url": "https://example.com/webhooks/kakeru",
  "events": ["reservation.created", "reservation.cancelled"],
  "secret": "whsec_xxxxxxxxxxxxxxxx"
}
```

**エラー**

| code | 発生する条件 |
|---|---|
| `parameter_missing` | `url` または `events` がない |
| `parameter_invalid` | `url` が https でない、または `events` に未定義のイベントがある |

### 7.2 Webhook の一覧

`GET /webhooks`

登録済みの Webhook を返します。

**リクエスト例**

```bash
curl "https://api.kakeru.example/v2/webhooks" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx"
```

**レスポンス例**

```json
{
  "data": [
    {
      "id": "whk_5c4b3a",
      "url": "https://example.com/webhooks/kakeru",
      "events": ["reservation.created", "reservation.cancelled"]
    }
  ]
}
```

### 7.3 Webhook の削除

`DELETE /webhooks/{webhook_id}`

Webhook を削除します。

**パスパラメーター**

| 名前 | 型 | 説明 |
|---|---|---|
| `webhook_id` | string | Webhook の ID |

**リクエスト例**

```bash
curl -X DELETE "https://api.kakeru.example/v2/webhooks/whk_5c4b3a" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx"
```

**エラー**

| code | 発生する条件 |
|---|---|
| `resource_not_found` | 指定した ID の Webhook がない |

### 7.4 イベント

| イベント | 発生するタイミング |
|---|---|
| `reservation.created` | 予約が作成された |
| `reservation.updated` | 予約が更新された |
| `reservation.cancelled` | 予約が取り消された |
| `reservation.completed` | 予約が利用済みになった |
| `reservation.no_show` | 予約が無断欠席になった |
| `space.updated` | スペースが更新された |

### 7.5 ペイロード

送られる本文は、次の形の JSON です。予約のイベントでは、`data.object` に予約（[6. 予約](#6-予約reservation)）が入ります。

```json
{
  "id": "evt_1a2b3c",
  "type": "reservation.created",
  "created_at": "2026-11-29T15:20:01+09:00",
  "data": {
    "object": {
      "id": "rsv_9d8e7f",
      "space_id": "spc_3Fa01",
      "slot_ids": ["slt_a1b2c3", "slt_a1b2c4"],
      "start_at": "2026-12-10T10:00:00+09:00",
      "end_at": "2026-12-10T11:00:00+09:00",
      "status": "confirmed",
      "customer": {
        "name": "山田 花子",
        "email": "hanako.yamada@example.com"
      },
      "attendees": 4,
      "amount": 3000,
      "note": "プロジェクターを使います",
      "metadata": {},
      "created_at": "2026-11-29T15:20:00+09:00",
      "cancelled_at": null
    }
  }
}
```

### 7.6 署名の検証

送信元が Kakeru であることを確かめるため、すべてのリクエストに `Kakeru-Signature` ヘッダーが付きます。

```text
Kakeru-Signature: t=1764397201,v1=5257a869e7ecebeda32affa62cdca3fa51cad7e77a0e56ff536d0ce8e108d8bd
```

- `t` は、署名を作った時刻（UNIX 秒）です。
- `v1` は、`<t>.<生のリクエストボディ>` という文字列に、HMAC-SHA256（鍵を使ってハッシュ値を作る署名方式）をかけた結果を、16 進数で表した値です。鍵には、Webhook ごとの署名シークレット（`whsec_` で始まる値）を使います。

検証の手順は次のとおりです。

1. ヘッダーから `t` と `v1` を取り出す。
2. パースする前の、生のリクエストボディを使って、`<t>.<生のリクエストボディ>` の HMAC-SHA256 を計算する。
3. 計算した値と `v1` が一致することを確かめる。
4. `t` が現在時刻から 5 分以上ずれているリクエストは、拒否する。古いリクエストの再送による攻撃（リプレイ攻撃）を防ぐためです。

Node.js での検証の例です。

```js
import { createHmac, timingSafeEqual } from "node:crypto";

function verify(rawBody, header, secret) {
  const parts = Object.fromEntries(header.split(",").map((p) => p.split("=")));
  const t = parts.t;
  const expected = createHmac("sha256", secret)
    .update(`${t}.${rawBody}`)
    .digest("hex");
  const a = Buffer.from(expected);
  const b = Buffer.from(parts.v1 ?? "");
  const matched = a.length === b.length && timingSafeEqual(a, b);
  const fresh = Math.abs(Date.now() / 1000 - Number(t)) < 5 * 60;
  return matched && fresh;
}
```

### 7.7 受信側の実装

- 10 秒以内に 2xx を返してください。
- 2xx が返らないと、1 分後、5 分後、30 分後、2 時間後、6 時間後、12 時間後、24 時間後の計 7 回、再送します。7 回とも失敗すると、その Webhook は自動で無効になり、管理者にメールが届きます。
- 配信の順序は保証されず、同じイベントが重複して届くことがあります。イベントの `id` で重複を取り除いてください。
- 受け取った `data.object` が最新とは限りません。最新の状態が必要なときは、`GET` で取り直すのが確実です。

## 8. SDK とツール

公式の SDK は、次の 2 つです。ほかの言語では、REST API を直接呼び出します。

| 言語 | パッケージ | 対応する版 |
|---|---|---|
| Node.js | `@kakeru/node` | Node.js 18 以上 |
| Python | `kakeru` | Python 3.9 以上 |

コマンドラインツール（CLI）の `kakeru` は、`npm i -g @kakeru/cli` でインストールします。次のコマンドで、サンドボックスの Webhook をローカルの開発環境へ転送できます。

```bash
kakeru listen --forward-to localhost:3000/webhooks
```
