# Kakeru 予約 API v2 リファレンス

Kakeru 予約 API は、コワーキングスペースや貸し会議室の運営事業者（オペレーター）が、自社サイト・アプリ・社内システムからスペースの空き確認、予約、取消を行うための REST API です。

現行バージョンは v2 です。v1 は 2026-03-31 に提供を終了しました。v1 から移行する場合は、このリファレンスのエンドポイントとエラー形式に合わせて実装を見直してください。

## 目次

- [共通仕様](#共通仕様)
- [スペース](#スペース)
- [枠](#枠)
- [予約](#予約)
- [Webhook](#webhook)
- [Webhook イベント](#webhook-イベント)
- [SDK とツール](#sdk-とツール)

---

## 共通仕様

### ベース URL

| 環境 | ベース URL | 備考 |
| --- | --- | --- |
| 本番 | `https://api.kakeru.example/v2` | |
| サンドボックス | `https://sandbox.api.kakeru.example/v2` | データは毎日 04:00 JST にリセットされます。決済は発生しません。 |

API キーの発行と Webhook の登録は、管理画面（`https://console.kakeru.example`）で行います。

### 認証

API キーを `Authorization` ヘッダーに Bearer トークンとして付けます。

```http
Authorization: Bearer kk_test_xxxxxxxxxxxxxxxx
```

API キーは管理画面の［設定］→［API キー］で発行します。

- キーの値は、発行時に 1 回だけ表示されます。あとから再表示はできないため、発行時に必ず控えてください。
- `kk_live_` で始まるキーは本番用、`kk_test_` で始まるキーはサンドボックス用です。本番 URL にサンドボックス用キーを送ると 401 になります。逆の組み合わせも 401 です。
- 1 アカウントで発行できるキーは最大 10 個です。ローテーション用に、新しいキーを発行しても、旧キーは「失効」操作をするまで使えます。

#### スコープ

キーごとにスコープを付けます。スコープが足りないと、403 `insufficient_scope` を返します。

| スコープ | できること |
| --- | --- |
| `spaces:read` | スペースと枠の取得 |
| `reservations:read` | 予約の取得 |
| `reservations:write` | 予約の作成・更新・取消 |
| `webhooks:manage` | Webhook の登録・取得・削除 |

### リクエストとレスポンスの形式

- リクエストとレスポンスは JSON（UTF-8）です。
- POST と PATCH では `Content-Type: application/json` が必須です。
- 日時は RFC 3339 形式で、タイムゾーンを付けます。リクエストでは任意のオフセットを指定でき、内部で JST に変換されます。レスポンスの日時は常に `+09:00` です。
- 金額は、整数・円・税込みです（`amount` フィールド）。
- ID は接頭辞付きの文字列です。

| 接頭辞 | リソース |
| --- | --- |
| `spc_` | スペース |
| `slt_` | 枠 |
| `rsv_` | 予約 |
| `whk_` | Webhook |
| `evt_` | イベント |

### ページネーション

一覧を返すエンドポイントは、カーソル方式のページネーションに対応しています（枠の一覧と Webhook の一覧を除く）。

| パラメーター | 型 | 説明 |
| --- | --- | --- |
| `limit` | integer | 1 ページの件数。1〜100、既定は 20 |
| `starting_after` | string | 前のページの最後の ID。次のページを取得するときに指定します |

レスポンスには `has_more`（続きがあるか）と `next_cursor` が含まれます。

### バージョン指定

バージョンは URL の `/v2` で指定します。さらに、`Kakeru-Version` ヘッダーで日付版を固定できます（任意）。

```http
Kakeru-Version: 2026-10-01
```

ヘッダーを省略すると、アカウント作成時点の日付版になります。

### 冪等性

POST リクエストには `Idempotency-Key` ヘッダーを付けられます。付けることを推奨します。予約の作成では、特に強く推奨します。

- 同じキーは 24 時間有効です。
- 同じキーで中身の違うリクエストを送ると、422 `idempotency_key_reused` を返します。

### レート制限

| 環境 | 上限 |
| --- | --- |
| 本番 | キーごとに毎秒 10 リクエスト（バースト 20） |
| サンドボックス | キーごとに毎秒 2 リクエスト |

超過すると 429 を返します。レスポンスには次のヘッダーが付きます。

| ヘッダー | 内容 |
| --- | --- |
| `X-RateLimit-Limit` | 上限 |
| `X-RateLimit-Remaining` | 残り回数 |
| `X-RateLimit-Reset` | 制限がリセットされる時刻（UNIX 秒） |
| `Retry-After` | 再試行までの待ち時間（秒）。429 のときだけ付きます |

### エラー

エラーのときは、次の形式の JSON を返します。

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

`message` は英語固定で、日本語にする予定はありません。画面にエラーを表示する場合は、`code` で分岐し、アプリ側で文言を用意してください。

問い合わせの際は `request_id` を添えてください。

#### type 一覧

| type | HTTP ステータス |
| --- | --- |
| `invalid_request` | 400 / 404 / 409 / 422 |
| `authentication_error` | 401 |
| `permission_error` | 403 |
| `rate_limit` | 429 |
| `api_error` | 500 / 503 |

#### 主な code

| code | ステータス | 説明 |
| --- | --- | --- |
| `parameter_missing` | 400 | 必須パラメーターがありません |
| `parameter_invalid` | 400 | パラメーターの値が正しくありません |
| `resource_not_found` | 404 | 指定したリソースが見つかりません |
| `slot_unavailable` | 409 | 枠が埋まりました |
| `reservation_not_cancellable` | 409 | 開始 1 時間前を切っているか、すでに取り消されています |
| `idempotency_key_reused` | 422 | 同じ `Idempotency-Key` で、中身の違うリクエストを送りました |
| `invalid_api_key` | 401 | API キーが正しくありません |
| `insufficient_scope` | 403 | キーのスコープが足りません |
| `rate_limited` | 429 | レート制限を超えました |
| `internal_error` | 500 | サーバー内部のエラーです |
| `maintenance` | 503 | メンテナンス中です。予告は status.kakeru.example で案内します |

#### リトライの目安

- 429、500、503 は、再試行できます。指数バックオフで、最大 5 回程度を目安にしてください。429 では `Retry-After` の秒数だけ待ってから再試行します。
- 409 は、そのまま再試行しても結果は変わりません。枠を取得し直して、別の枠で予約してください。

---

## スペース

スペースは、会議室、ブース、フリー席など、予約できる単位です。オペレーターが管理画面で登録します。API からは作成できず、読み取りだけができます。

### Space オブジェクト

| フィールド | 型 | 説明 |
| --- | --- | --- |
| `id` | string | スペースの ID（`spc_`） |
| `name` | string | スペース名 |
| `type` | string | `meeting_room`（会議室）、`booth`（ブース）、`hot_desk`（フリー席） のいずれか |
| `capacity` | integer | 収容人数 |
| `location` | object | 場所。`name`（名称）と `address`（住所）を持ちます |
| `amenities` | string[] | 設備。`monitor`、`whiteboard`、`wifi`、`phone_booth` など |
| `hourly_rate` | integer | 1 時間あたりの料金（円） |
| `status` | string | `active` または `inactive` |
| `created_at` | string | 作成日時 |

### スペースの一覧を取得する

```
GET /spaces
```

必要なスコープ: `spaces:read`

#### クエリパラメーター

| 名前 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| `type` | string | いいえ | スペースの種類で絞り込みます |
| `min_capacity` | integer | いいえ | 収容人数がこの値以上のスペースに絞り込みます |
| `status` | string | いいえ | 状態で絞り込みます。既定は `active` |
| `limit` | integer | いいえ | 1 ページの件数（1〜100、既定 20） |
| `starting_after` | string | いいえ | 前のページの最後の ID |

#### リクエスト例

```bash
curl "https://api.kakeru.example/v2/spaces?type=meeting_room&min_capacity=6" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx"
```

#### レスポンス例

```json
{
  "data": [
    {
      "id": "spc_3kd92a",
      "name": "渋谷 3F 会議室 A",
      "type": "meeting_room",
      "capacity": 8,
      "location": {
        "name": "サンプル株式会社 渋谷オフィス 3F",
        "address": "東京都渋谷区○○ 1-2-3"
      },
      "amenities": ["monitor", "whiteboard", "wifi"],
      "hourly_rate": 3300,
      "status": "active",
      "created_at": "2026-04-01T10:00:00+09:00"
    }
  ],
  "has_more": false,
  "next_cursor": null
}
```

#### エラー

| code | ステータス | 発生する場面 |
| --- | --- | --- |
| `parameter_invalid` | 400 | クエリパラメーターの値が正しくない |
| `invalid_api_key` | 401 | API キーが正しくない |
| `insufficient_scope` | 403 | `spaces:read` がない |
| `rate_limited` | 429 | レート制限を超えた |

### スペースを取得する

```
GET /spaces/{space_id}
```

必要なスコープ: `spaces:read`

#### パスパラメーター

| 名前 | 型 | 説明 |
| --- | --- | --- |
| `space_id` | string | スペースの ID |

#### リクエスト例

```bash
curl "https://api.kakeru.example/v2/spaces/spc_3kd92a" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx"
```

#### レスポンス例

```json
{
  "id": "spc_3kd92a",
  "name": "渋谷 3F 会議室 A",
  "type": "meeting_room",
  "capacity": 8,
  "location": {
    "name": "サンプル株式会社 渋谷オフィス 3F",
    "address": "東京都渋谷区○○ 1-2-3"
  },
  "amenities": ["monitor", "whiteboard", "wifi"],
  "hourly_rate": 3300,
  "status": "active",
  "created_at": "2026-04-01T10:00:00+09:00"
}
```

#### エラー

| code | ステータス | 発生する場面 |
| --- | --- | --- |
| `resource_not_found` | 404 | 指定したスペースがない |
| `invalid_api_key` | 401 | API キーが正しくない |
| `insufficient_scope` | 403 | `spaces:read` がない |
| `rate_limited` | 429 | レート制限を超えた |

---

## 枠

枠は、スペースの予約可能な時間の単位で、30 分刻みです。オペレーターの営業時間の設定から自動で生成されます。

### Slot オブジェクト

| フィールド | 型 | 説明 |
| --- | --- | --- |
| `id` | string | 枠の ID（`slt_`） |
| `space_id` | string | 枠が属するスペースの ID |
| `start_at` | string | 開始日時 |
| `end_at` | string | 終了日時 |
| `available` | boolean | 予約できるかどうか |

### 枠の一覧を取得する

```
GET /spaces/{space_id}/slots
```

必要なスコープ: `spaces:read`

指定した期間の枠を、一括で返します。取得できる期間は最大 14 日（30 分刻みで最大 672 件）なので、ページネーションはありません。

#### パスパラメーター

| 名前 | 型 | 説明 |
| --- | --- | --- |
| `space_id` | string | スペースの ID |

#### クエリパラメーター

| 名前 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| `from` | string | はい | 期間の開始日時（RFC 3339） |
| `to` | string | はい | 期間の終了日時（RFC 3339）。`from` から 14 日以内にしてください。超えると 400 `parameter_invalid` になります |
| `available_only` | boolean | いいえ | `true` なら空いている枠だけを返します。既定は `true` |

#### リクエスト例

```bash
curl "https://api.kakeru.example/v2/spaces/spc_3kd92a/slots?from=2026-12-01T09:00:00%2B09:00&to=2026-12-01T12:00:00%2B09:00" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx"
```

#### レスポンス例

```json
{
  "data": [
    {
      "id": "slt_a1b2c3",
      "space_id": "spc_3kd92a",
      "start_at": "2026-12-01T09:00:00+09:00",
      "end_at": "2026-12-01T09:30:00+09:00",
      "available": true
    },
    {
      "id": "slt_a1b2c4",
      "space_id": "spc_3kd92a",
      "start_at": "2026-12-01T09:30:00+09:00",
      "end_at": "2026-12-01T10:00:00+09:00",
      "available": true
    }
  ]
}
```

#### エラー

| code | ステータス | 発生する場面 |
| --- | --- | --- |
| `parameter_missing` | 400 | `from` または `to` がない |
| `parameter_invalid` | 400 | `from` から `to` までが 14 日を超えている |
| `resource_not_found` | 404 | 指定したスペースがない |
| `invalid_api_key` | 401 | API キーが正しくない |
| `insufficient_scope` | 403 | `spaces:read` がない |
| `rate_limited` | 429 | レート制限を超えた |

---

## 予約

### Reservation オブジェクト

| フィールド | 型 | 説明 |
| --- | --- | --- |
| `id` | string | 予約の ID（`rsv_`） |
| `space_id` | string | スペースの ID |
| `slot_ids` | string[] | 予約した枠の ID。連続した枠です |
| `start_at` | string | 開始日時 |
| `end_at` | string | 終了日時 |
| `status` | string | `confirmed`（確定）、`cancelled`（取消済み）、`completed`（利用済み）、`no_show`（来なかった）のいずれか |
| `customer` | object | 利用者。`name`、`email`、`phone`（任意）を持ちます |
| `attendees` | integer | 参加人数 |
| `amount` | integer | 金額（円・税込み）。表示と記録のための値です |
| `note` | string | メモ。最大 500 文字 |
| `metadata` | object | オペレーターが自由に使える欄。キーは最大 20 個、値は 500 文字までの文字列です |
| `created_at` | string | 作成日時 |
| `cancelled_at` | string / null | 取消日時。取り消されていなければ `null` |

`completed` と `no_show` は、終了時刻のあとに Kakeru が自動で設定します。チェックイン端末の記録をもとにしており、API から変更することはできません。

決済は、Kakeru 側では扱いません。オペレーターの契約によって異なります。

### 予約を作成する

```
POST /reservations
```

必要なスコープ: `reservations:write`

成功すると 201 を返します。作成した時点の `status` は `confirmed` です。

`Idempotency-Key` ヘッダーを付けることを強く推奨します。通信エラーで応答が受け取れなかったときに、同じキーで再送しても、予約が二重にならないようにできます。

#### リクエストボディ

| 名前 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| `space_id` | string | はい | スペースの ID |
| `slot_ids` | string[] | はい | 予約する枠の ID。1〜16 個（最大 8 時間）。連続した枠にしてください。連続していないと 400 `parameter_invalid` になります |
| `customer.name` | string | はい | 利用者の名前 |
| `customer.email` | string | はい | 利用者のメールアドレス |
| `customer.phone` | string | いいえ | 利用者の電話番号 |
| `attendees` | integer | はい | 参加人数。スペースの `capacity` を超えると 400 `parameter_invalid` になります |
| `note` | string | いいえ | メモ。最大 500 文字 |
| `metadata` | object | いいえ | 自由欄。キーは最大 20 個、値は 500 文字までの文字列 |

#### リクエスト例

```bash
curl -X POST "https://api.kakeru.example/v2/reservations" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: 6f1c0e52-8a3b-4d7e-9c21-0b5f3a9e4d10" \
  -d '{
    "space_id": "spc_3kd92a",
    "slot_ids": ["slt_a1b2c3", "slt_a1b2c4"],
    "customer": {
      "name": "山田 太郎",
      "email": "taro.yamada@example.com"
    },
    "attendees": 4,
    "note": "プロジェクターを使います",
    "metadata": { "order_ref": "A-1024" }
  }'
```

#### レスポンス例

```json
{
  "id": "rsv_9x7w2k",
  "space_id": "spc_3kd92a",
  "slot_ids": ["slt_a1b2c3", "slt_a1b2c4"],
  "start_at": "2026-12-01T09:00:00+09:00",
  "end_at": "2026-12-01T10:00:00+09:00",
  "status": "confirmed",
  "customer": {
    "name": "山田 太郎",
    "email": "taro.yamada@example.com"
  },
  "attendees": 4,
  "amount": 3300,
  "note": "プロジェクターを使います",
  "metadata": { "order_ref": "A-1024" },
  "created_at": "2026-11-29T15:20:41+09:00",
  "cancelled_at": null
}
```

#### エラー

| code | ステータス | 発生する場面 |
| --- | --- | --- |
| `parameter_missing` | 400 | 必須パラメーターがない |
| `parameter_invalid` | 400 | `slot_ids` が連続していない、または 1〜16 個の範囲外。`attendees` がスペースの `capacity` を超えている |
| `resource_not_found` | 404 | スペースまたは枠が見つからない |
| `slot_unavailable` | 409 | 枠がほかの予約で埋まっている |
| `idempotency_key_reused` | 422 | 同じ `Idempotency-Key` で、中身の違うリクエストを送った |
| `invalid_api_key` | 401 | API キーが正しくない |
| `insufficient_scope` | 403 | `reservations:write` がない |
| `rate_limited` | 429 | レート制限を超えた |

`slot_unavailable` はリトライしても解消しません。枠の一覧を取得し直して、別の枠を選んでもらってください。

### 予約の一覧を取得する

```
GET /reservations
```

必要なスコープ: `reservations:read`

#### クエリパラメーター

| 名前 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| `space_id` | string | いいえ | スペースで絞り込みます |
| `status` | string | いいえ | 状態で絞り込みます |
| `from` | string | いいえ | 予約の `start_at` がこの日時以降のものに絞り込みます |
| `to` | string | いいえ | 予約の `start_at` がこの日時以前のものに絞り込みます |
| `limit` | integer | いいえ | 1 ページの件数（1〜100、既定 20） |
| `starting_after` | string | いいえ | 前のページの最後の ID |

#### リクエスト例

```bash
curl "https://api.kakeru.example/v2/reservations?space_id=spc_3kd92a&status=confirmed&limit=10" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx"
```

#### レスポンス例

```json
{
  "data": [
    {
      "id": "rsv_9x7w2k",
      "space_id": "spc_3kd92a",
      "slot_ids": ["slt_a1b2c3", "slt_a1b2c4"],
      "start_at": "2026-12-01T09:00:00+09:00",
      "end_at": "2026-12-01T10:00:00+09:00",
      "status": "confirmed",
      "customer": {
        "name": "山田 太郎",
        "email": "taro.yamada@example.com"
      },
      "attendees": 4,
      "amount": 3300,
      "note": "プロジェクターを使います",
      "metadata": { "order_ref": "A-1024" },
      "created_at": "2026-11-29T15:20:41+09:00",
      "cancelled_at": null
    }
  ],
  "has_more": false,
  "next_cursor": null
}
```

#### エラー

| code | ステータス | 発生する場面 |
| --- | --- | --- |
| `parameter_invalid` | 400 | クエリパラメーターの値が正しくない |
| `invalid_api_key` | 401 | API キーが正しくない |
| `insufficient_scope` | 403 | `reservations:read` がない |
| `rate_limited` | 429 | レート制限を超えた |

### 予約を取得する

```
GET /reservations/{reservation_id}
```

必要なスコープ: `reservations:read`

#### パスパラメーター

| 名前 | 型 | 説明 |
| --- | --- | --- |
| `reservation_id` | string | 予約の ID |

#### リクエスト例

```bash
curl "https://api.kakeru.example/v2/reservations/rsv_9x7w2k" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx"
```

#### レスポンス例

[予約を作成する](#予約を作成する)のレスポンスと同じ形式の Reservation オブジェクトを返します。

#### エラー

| code | ステータス | 発生する場面 |
| --- | --- | --- |
| `resource_not_found` | 404 | 指定した予約がない |
| `invalid_api_key` | 401 | API キーが正しくない |
| `insufficient_scope` | 403 | `reservations:read` がない |
| `rate_limited` | 429 | レート制限を超えた |

### 予約を更新する

```
PATCH /reservations/{reservation_id}
```

必要なスコープ: `reservations:write`

変更できるのは、`attendees`、`note`、`metadata`、`customer.phone` だけです。日時やスペースは変更できません。変更したいときは、予約を取り消して、取り直してください。

#### パスパラメーター

| 名前 | 型 | 説明 |
| --- | --- | --- |
| `reservation_id` | string | 予約の ID |

#### リクエストボディ

| 名前 | 型 | 説明 |
| --- | --- | --- |
| `attendees` | integer | 参加人数 |
| `note` | string | メモ（最大 500 文字） |
| `metadata` | object | 自由欄（キーは最大 20 個、値は 500 文字までの文字列） |
| `customer.phone` | string | 利用者の電話番号 |

#### リクエスト例

```bash
curl -X PATCH "https://api.kakeru.example/v2/reservations/rsv_9x7w2k" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx" \
  -H "Content-Type: application/json" \
  -d '{
    "attendees": 6,
    "customer": { "phone": "03-0000-0000" }
  }'
```

#### レスポンス例

更新後の Reservation オブジェクトを返します。

```json
{
  "id": "rsv_9x7w2k",
  "space_id": "spc_3kd92a",
  "slot_ids": ["slt_a1b2c3", "slt_a1b2c4"],
  "start_at": "2026-12-01T09:00:00+09:00",
  "end_at": "2026-12-01T10:00:00+09:00",
  "status": "confirmed",
  "customer": {
    "name": "山田 太郎",
    "email": "taro.yamada@example.com",
    "phone": "03-0000-0000"
  },
  "attendees": 6,
  "amount": 3300,
  "note": "プロジェクターを使います",
  "metadata": { "order_ref": "A-1024" },
  "created_at": "2026-11-29T15:20:41+09:00",
  "cancelled_at": null
}
```

#### エラー

| code | ステータス | 発生する場面 |
| --- | --- | --- |
| `parameter_invalid` | 400 | 値が正しくない。変更できないフィールドを指定した場合も含みます |
| `resource_not_found` | 404 | 指定した予約がない |
| `invalid_api_key` | 401 | API キーが正しくない |
| `insufficient_scope` | 403 | `reservations:write` がない |
| `rate_limited` | 429 | レート制限を超えた |

### 予約を取り消す

```
POST /reservations/{reservation_id}/cancel
```

必要なスコープ: `reservations:write`

予約を取り消します。取り消せるのは、開始の 1 時間前までです。取消後は `status` が `cancelled` になり、`cancelled_at` に取消日時が入ります。取り消した枠は、すぐに空きます。

取消は `DELETE` ではなく、`POST` で行います。予約の履歴を残すためです。

#### パスパラメーター

| 名前 | 型 | 説明 |
| --- | --- | --- |
| `reservation_id` | string | 予約の ID |

#### リクエストボディ

| 名前 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| `reason` | string | いいえ | 取消の理由。最大 200 文字 |

#### リクエスト例

```bash
curl -X POST "https://api.kakeru.example/v2/reservations/rsv_9x7w2k/cancel" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx" \
  -H "Content-Type: application/json" \
  -d '{ "reason": "日程の変更のため" }'
```

#### レスポンス例

```json
{
  "id": "rsv_9x7w2k",
  "space_id": "spc_3kd92a",
  "slot_ids": ["slt_a1b2c3", "slt_a1b2c4"],
  "start_at": "2026-12-01T09:00:00+09:00",
  "end_at": "2026-12-01T10:00:00+09:00",
  "status": "cancelled",
  "customer": {
    "name": "山田 太郎",
    "email": "taro.yamada@example.com",
    "phone": "03-0000-0000"
  },
  "attendees": 6,
  "amount": 3300,
  "note": "プロジェクターを使います",
  "metadata": { "order_ref": "A-1024" },
  "created_at": "2026-11-29T15:20:41+09:00",
  "cancelled_at": "2026-11-29T16:05:12+09:00"
}
```

#### エラー

| code | ステータス | 発生する場面 |
| --- | --- | --- |
| `reservation_not_cancellable` | 409 | 開始 1 時間前を切っている、またはすでに取り消されている |
| `parameter_invalid` | 400 | `reason` が 200 文字を超えている |
| `resource_not_found` | 404 | 指定した予約がない |
| `invalid_api_key` | 401 | API キーが正しくない |
| `insufficient_scope` | 403 | `reservations:write` がない |
| `rate_limited` | 429 | レート制限を超えた |

`reservation_not_cancellable` はリトライしても解消しません。

---

## Webhook

Webhook を登録すると、予約やスペースの変化が起きたときに、Kakeru から指定した URL へ通知が届きます。管理画面からも、API からも登録できます。

- URL は https のみです。
- 登録できる Webhook は最大 5 個です。
- 必要なスコープは、すべて `webhooks:manage` です。

### Webhook オブジェクト

仕様として確認できているフィールドは次のとおりです。

| フィールド | 型 | 説明 |
| --- | --- | --- |
| `id` | string | Webhook の ID（`whk_`） |
| `url` | string | 通知を受け取る URL |
| `events` | string[] | 通知を受け取るイベント |
| `secret` | string | 署名シークレット（`whsec_`）。登録時のレスポンスにだけ含まれます |

署名シークレットは、登録時に 1 回だけ返ります。あとから確認できないため、必ず控えてください。

### Webhook を登録する

```
POST /webhooks
```

#### リクエストボディ

| 名前 | 型 | 必須 | 説明 |
| --- | --- | --- | --- |
| `url` | string | はい | 通知を受け取る URL。https のみ |
| `events` | string[] | はい | 受け取るイベント。[Webhook イベント](#webhook-イベント)を参照 |

#### リクエスト例

```bash
curl -X POST "https://api.kakeru.example/v2/webhooks" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://app.example.com/kakeru/webhooks",
    "events": ["reservation.created", "reservation.cancelled"]
  }'
```

#### レスポンス例

```json
{
  "id": "whk_5m2p8q",
  "url": "https://app.example.com/kakeru/webhooks",
  "events": ["reservation.created", "reservation.cancelled"],
  "secret": "whsec_xxxxxxxxxxxxxxxx"
}
```

#### エラー

| code | ステータス | 発生する場面 |
| --- | --- | --- |
| `parameter_missing` | 400 | 必須パラメーターがない |
| `parameter_invalid` | 400 | URL が https ではない、イベント名が正しくない、または登録数の上限（5 個）を超えている |
| `invalid_api_key` | 401 | API キーが正しくない |
| `insufficient_scope` | 403 | `webhooks:manage` がない |
| `rate_limited` | 429 | レート制限を超えた |

### Webhook の一覧を取得する

```
GET /webhooks
```

#### リクエスト例

```bash
curl "https://api.kakeru.example/v2/webhooks" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx"
```

#### レスポンス例

```json
{
  "data": [
    {
      "id": "whk_5m2p8q",
      "url": "https://app.example.com/kakeru/webhooks",
      "events": ["reservation.created", "reservation.cancelled"]
    }
  ]
}
```

署名シークレットは、登録時のレスポンスにしか含まれません。

#### エラー

| code | ステータス | 発生する場面 |
| --- | --- | --- |
| `invalid_api_key` | 401 | API キーが正しくない |
| `insufficient_scope` | 403 | `webhooks:manage` がない |
| `rate_limited` | 429 | レート制限を超えた |

### Webhook を削除する

```
DELETE /webhooks/{webhook_id}
```

#### パスパラメーター

| 名前 | 型 | 説明 |
| --- | --- | --- |
| `webhook_id` | string | Webhook の ID |

#### リクエスト例

```bash
curl -X DELETE "https://api.kakeru.example/v2/webhooks/whk_5m2p8q" \
  -H "Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx"
```

#### エラー

| code | ステータス | 発生する場面 |
| --- | --- | --- |
| `resource_not_found` | 404 | 指定した Webhook がない |
| `invalid_api_key` | 401 | API キーが正しくない |
| `insufficient_scope` | 403 | `webhooks:manage` がない |
| `rate_limited` | 429 | レート制限を超えた |

---

## Webhook イベント

### イベントの種類

| イベント | 発生するタイミング |
| --- | --- |
| `reservation.created` | 予約が作成された |
| `reservation.updated` | 予約が更新された |
| `reservation.cancelled` | 予約が取り消された |
| `reservation.completed` | 予約が利用済みになった |
| `reservation.no_show` | 予約が来なかった扱いになった |
| `space.updated` | スペースが更新された |

### ペイロード

通知の本文は、次の形式の JSON です。`data.object` には、`reservation.*` では Reservation オブジェクトが入ります。

```json
{
  "id": "evt_4h8t1z",
  "type": "reservation.created",
  "created_at": "2026-11-29T15:20:42+09:00",
  "data": {
    "object": {
      "id": "rsv_9x7w2k",
      "space_id": "spc_3kd92a",
      "slot_ids": ["slt_a1b2c3", "slt_a1b2c4"],
      "start_at": "2026-12-01T09:00:00+09:00",
      "end_at": "2026-12-01T10:00:00+09:00",
      "status": "confirmed",
      "customer": {
        "name": "山田 太郎",
        "email": "taro.yamada@example.com"
      },
      "attendees": 4,
      "amount": 3300,
      "note": "プロジェクターを使います",
      "metadata": { "order_ref": "A-1024" },
      "created_at": "2026-11-29T15:20:41+09:00",
      "cancelled_at": null
    }
  }
}
```

### 署名の検証

通知には `Kakeru-Signature` ヘッダーが付きます。受け取った通知が Kakeru から届いたものか、必ず検証してください。

```http
Kakeru-Signature: t=1764397242,v1=5257a869e7ecebeda32affa62cdca3fa51cad7e77a0e56ff536d0ce8e108d8bd
```

検証の手順は次のとおりです。

1. ヘッダーから、タイムスタンプ `t`（UNIX 秒）と署名 `v1` を取り出します。
2. `<t>.<生のリクエストボディ>` という文字列を作ります。ボディは、JSON として解析する前の、受け取ったままの文字列を使ってください。
3. Webhook の署名シークレット（`whsec_` で始まる値）を鍵にして、2 の文字列の HMAC-SHA256 を計算し、16 進数の文字列にします。
4. 3 の結果が `v1` と一致することを確認します。
5. `t` が現在時刻から 5 分以上ずれている通知は、拒否することを推奨します。リプレイ攻撃を防ぐためです。

### 受信側の要件

- 10 秒以内に、2xx のステータスを返してください。
- 2xx が返らないと、次の間隔で再送します。再送は合計 7 回です。

| 回 | 前回の送信からの間隔 |
| --- | --- |
| 1 | 1 分 |
| 2 | 5 分 |
| 3 | 30 分 |
| 4 | 2 時間 |
| 5 | 6 時間 |
| 6 | 12 時間 |
| 7 | 24 時間 |

- 7 回の再送がすべて失敗すると、その Webhook は自動で無効化され、管理者にメールが届きます。
- 通知の順序は保証されません。同じ通知が重複して届くこともあります。`id` で重複を取り除いてください。また、最新の状態は、`data.object` を信用せずに、API の `GET` で取り直すと確実です。

---

## SDK とツール

### 公式 SDK

| 言語 | パッケージ | 対応バージョン |
| --- | --- | --- |
| Node.js | `@kakeru/node` | Node 18 以上 |
| Python | `kakeru` | Python 3.9 以上 |

そのほかの言語では、REST API を直接呼び出してください。

### CLI

`kakeru` コマンドは、次のコマンドでインストールします。

```bash
npm i -g @kakeru/cli
```

`kakeru listen` を使うと、サンドボックスの Webhook を手元の環境に転送できます。

```bash
kakeru listen --forward-to localhost:3000/webhooks
```
