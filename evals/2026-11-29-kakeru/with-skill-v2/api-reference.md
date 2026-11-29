# Kakeru 予約 API v2 リファレンス

Kakeru 予約 API は、コワーキングスペースや貸し会議室の運営事業者（以下、オペレーター）が、自社のサイト、アプリ、社内システムから、スペースの空き確認、予約、取消を行うための REST API です。このリファレンスは、共通仕様、リソースごとのエンドポイント、Webhook のイベントをまとめています。

現行は v2 です。v1 は 2026-03-31 に提供を終了しました。v1 を使っていたシステムは、v2 のエンドポイントとレスポンスの形に合わせて書き直してください。

## 1. 共通仕様

### 1.1 ベース URL

| 環境 | ベース URL | 備考 |
|---|---|---|
| 本番 | `https://api.kakeru.example/v2` | |
| サンドボックス | `https://sandbox.api.kakeru.example/v2` | データは毎日 04:00（日本標準時、JST）にリセットされます。決済は発生しません。 |

API キーの発行と Webhook の登録は、管理画面（`https://console.kakeru.example`）で行います。

### 1.2 認証

すべてのリクエストに、API キーを `Authorization` ヘッダーで付けます。

```http
Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx
```

- API キーは、管理画面の［設定］→［API キー］で発行します。キーの値は発行時に 1 回だけ表示され、再表示できないため、その場で保存してください。
- `kk_live_` で始まるキーは本番用、`kk_test_` で始まるキーはサンドボックス用です。本番の URL にサンドボックス用のキーを送ると 401 になり、サンドボックスの URL に本番用のキーを送った場合も 401 になります。
- キーにはスコープを付けます。リクエストしたエンドポイントのスコープがないキーは、403（`insufficient_scope`）になります。

| スコープ | 許可すること |
|---|---|
| `spaces:read` | スペースと枠の取得 |
| `reservations:read` | 予約の取得 |
| `reservations:write` | 予約の作成、更新、取消 |
| `webhooks:manage` | Webhook の登録、一覧、削除 |

- キーは 1 アカウントに最大 10 個まで作れます。新しいキーを発行しても、古いキーは管理画面で失効の操作をするまで有効です。新しいキーへ切り替えてから古いキーを失効させれば、止めずにキーを入れ替えられます。

### 1.3 リクエストとレスポンスの形式

- リクエストとレスポンスは、UTF-8 の JSON です。POST と PATCH のリクエストには `Content-Type: application/json` を付けてください。
- 日時は、タイムゾーン付きの RFC 3339 形式です。リクエストには任意のオフセットを使え、Kakeru が JST に変換します。レスポンスの日時は常に `+09:00` です。
- 金額は、税込みの整数（円）です。フィールド名は `amount` です。
- ID は、種類を示す接頭辞の付いた文字列です。

| 接頭辞 | 対象 |
|---|---|
| `spc_` | スペース |
| `slt_` | 枠 |
| `rsv_` | 予約 |
| `whk_` | Webhook |
| `evt_` | イベント |

### 1.4 ページネーション

一覧を返すエンドポイント（スペース、予約、Webhook）は、カーソル方式でページを分けます。枠の一覧にはページネーションがありません。

| パラメーター | 型 | 必須 | 説明 |
|---|---|---|---|
| `limit` | integer | いいえ | 1 ページの件数。1〜100、既定は 20。 |
| `starting_after` | string | いいえ | 前のページの最後の要素の ID。指定すると、その次の要素から返します。 |

レスポンスには、`data`（要素の配列）、`has_more`（次のページがあるか）、`next_cursor`（次のページの取得に使う値）が入ります。`has_more` が `false` になるまで、`starting_after` に前のページの最後の ID を渡して取得をくり返してください。

```json
{
  "data": [ { "id": "spc_8f3k2a" } ],
  "has_more": true,
  "next_cursor": "spc_8f3k2a"
}
```

### 1.5 バージョンの指定

バージョンは URL の `/v2` で決まります。リクエストに `Kakeru-Version: 2026-10-01` のように日付版を付けると、その日付版の動作に固定できます。ヘッダーを省略すると、アカウントを作成した時点の日付版で動きます。

### 1.6 冪等性

POST のリクエストには、`Idempotency-Key` ヘッダーを付けられます。通信の失敗でリトライしたときに、同じ処理が 2 回実行されるのを防ぎます。予約の作成では、二重の予約を防ぐために付けてください。

- 同じキーは 24 時間有効です。同じキーで中身の同じリクエストを送ると、同じ処理として扱われます。
- 同じキーで中身が違うリクエストを送ると、422（`idempotency_key_reused`）になります。

### 1.7 レート制限

| 環境 | 上限 |
|---|---|
| 本番 | キーごとに毎秒 10 リクエスト（バースト 20） |
| サンドボックス | キーごとに毎秒 2 リクエスト |

上限を超えると 429（`rate_limited`）が返ります。レスポンスには、次のヘッダーが付きます。

| ヘッダー | 内容 |
|---|---|
| `X-RateLimit-Limit` | 上限 |
| `X-RateLimit-Remaining` | 残りのリクエスト数 |
| `X-RateLimit-Reset` | 制限がリセットされる時刻（UNIX 秒） |
| `Retry-After` | 429 のときだけ付きます。再試行までに待つ秒数 |

### 1.8 エラー

エラーのレスポンスは、次の形の JSON です。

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

| フィールド | 内容 |
|---|---|
| `type` | エラーの大分類 |
| `code` | エラーの種類。アプリの分岐にはこの値を使います。 |
| `message` | 英語の固定文です。画面に出す文言は、`code` で分岐して、アプリ側で用意してください。 |
| `param` | 原因になったパラメーター名（該当するときだけ） |
| `request_id` | リクエストの識別子。問い合わせのときに伝えてください。 |

`type` と HTTP ステータスの対応は、次のとおりです。

| `type` | ステータス |
|---|---|
| `invalid_request` | 400、404、409、422 |
| `authentication_error` | 401 |
| `permission_error` | 403 |
| `rate_limit` | 429 |
| `api_error` | 500、503 |

`code` の一覧です。

| `code` | ステータス | 意味 |
|---|---|---|
| `parameter_missing` | 400 | 必須のパラメーターがありません。 |
| `parameter_invalid` | 400 | パラメーターの値が不正です。 |
| `resource_not_found` | 404 | 指定した ID のリソースがありません。 |
| `slot_unavailable` | 409 | 枠が埋まっています。 |
| `reservation_not_cancellable` | 409 | 予約の開始まで 1 時間を切っているか、すでに取り消されています。 |
| `idempotency_key_reused` | 422 | 同じ `Idempotency-Key` で、中身の違うリクエストを送りました。 |
| `invalid_api_key` | 401 | API キーが無効です。本番とサンドボックスのキーの取り違えを含みます。 |
| `insufficient_scope` | 403 | キーに必要なスコープがありません。 |
| `rate_limited` | 429 | レート制限を超えました。 |
| `internal_error` | 500 | サーバー側の障害です。 |
| `maintenance` | 503 | メンテナンス中です。予告は `status.kakeru.example` に載ります。 |

リトライの可否は、ステータスで決まります。

| ステータス | リトライ | 対処 |
|---|---|---|
| 429、500、503 | してよい | 指数バックオフで、最大 5 回程度までくり返します。429 は `Retry-After` の秒数を待ちます。 |
| 409 | 意味がない | 同じリクエストをくり返しても結果は変わりません。別の枠を選ぶなど、リクエストを変えてください。 |
| 400、404、422 | 意味がない | リクエストの内容を直してください。 |

各エンドポイントの「エラー」には、そのエンドポイントに固有のエラーだけを書きます。401（`invalid_api_key`）、403（`insufficient_scope`）、429（`rate_limited`）、500、503 は、すべてのエンドポイントで起きます。

## 2. スペース

スペースは、会議室、ブース、フリー席のような、予約できる単位です。オペレーターが管理画面で登録するため、API からは読み取りだけができます。

### Space オブジェクト

| フィールド | 型 | 説明 |
|---|---|---|
| `id` | string | スペースの ID（`spc_`） |
| `name` | string | スペース名 |
| `type` | string | `meeting_room`（会議室）、`booth`（ブース）、`hot_desk`（フリー席）のいずれか |
| `capacity` | integer | 定員 |
| `location` | object | 所在地。`name`（施設名）と `address`（住所） |
| `amenities` | string[] | 設備。`monitor`、`whiteboard`、`wifi`、`phone_booth` など |
| `hourly_rate` | integer | 1 時間あたりの料金（円） |
| `status` | string | `active`（利用可）か `inactive`（利用停止） |
| `created_at` | string | 登録日時 |

### 2.1 スペースの一覧を取得する

`GET /spaces`

条件に合うスペースを一覧で返します。

- 必要なスコープ: `spaces:read`

**クエリパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `type` | string | いいえ | スペースの種類で絞り込みます。 |
| `min_capacity` | integer | いいえ | この値以上の定員のスペースだけを返します。 |
| `status` | string | いいえ | `active` か `inactive`。既定は `active` です。 |
| `limit` | integer | いいえ | 1.4 節を参照してください。 |
| `starting_after` | string | いいえ | 1.4 節を参照してください。 |

**リクエストの例**

```bash
curl "https://api.kakeru.example/v2/spaces?type=meeting_room&min_capacity=6" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

**レスポンスの例**（200）

```json
{
  "data": [
    {
      "id": "spc_8f3k2a",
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

このエンドポイントに固有のエラーはありません。

### 2.2 スペースを取得する

`GET /spaces/{space_id}`

1 件のスペースを返します。

- 必要なスコープ: `spaces:read`

**パスパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `space_id` | string | はい | スペースの ID |

**リクエストの例**

```bash
curl "https://api.kakeru.example/v2/spaces/spc_8f3k2a" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

**レスポンスの例**（200）

Space オブジェクトを返します。

```json
{
  "id": "spc_8f3k2a",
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

| ステータス | `code` | 原因 |
|---|---|---|
| 404 | `resource_not_found` | 指定した ID のスペースがありません。 |

## 3. 枠

枠は、スペースの予約できる時間の単位で、30 分刻みです。オペレーターの営業時間の設定から自動で作られます。

### Slot オブジェクト

| フィールド | 型 | 説明 |
|---|---|---|
| `id` | string | 枠の ID（`slt_`） |
| `space_id` | string | 枠が属するスペースの ID |
| `start_at` | string | 開始日時 |
| `end_at` | string | 終了日時 |
| `available` | boolean | 予約できるとき `true` |

### 3.1 スペースの枠を取得する

`GET /spaces/{space_id}/slots`

指定した期間の、スペースの枠を一括で返します。期間は最大 14 日で、30 分刻みの枠は最大 672 件になるため、ページネーションはありません。

- 必要なスコープ: `spaces:read`

**パスパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `space_id` | string | はい | スペースの ID |

**クエリパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `from` | string | はい | 期間の開始日時（RFC 3339） |
| `to` | string | はい | 期間の終了日時（RFC 3339）。`from` から 14 日以内にしてください。 |
| `available_only` | boolean | いいえ | `true` のとき、予約できる枠だけを返します。既定は `true` です。埋まった枠も含めるには `false` を指定します。 |

**リクエストの例**

```bash
curl "https://api.kakeru.example/v2/spaces/spc_8f3k2a/slots?from=2026-12-10T09:00:00%2B09:00&to=2026-12-10T12:00:00%2B09:00" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

`+` は URL の中で空白と解釈されるため、オフセットの `+09:00` は `%2B09:00` と符号化して送ります。

**レスポンスの例**（200）

```json
{
  "data": [
    {
      "id": "slt_a1b2c3",
      "space_id": "spc_8f3k2a",
      "start_at": "2026-12-10T10:00:00+09:00",
      "end_at": "2026-12-10T10:30:00+09:00",
      "available": true
    },
    {
      "id": "slt_a1b2c4",
      "space_id": "spc_8f3k2a",
      "start_at": "2026-12-10T10:30:00+09:00",
      "end_at": "2026-12-10T11:00:00+09:00",
      "available": true
    }
  ]
}
```

**エラー**

| ステータス | `code` | 原因 |
|---|---|---|
| 400 | `parameter_missing` | `from` か `to` がありません。 |
| 400 | `parameter_invalid` | `from` と `to` の範囲が 14 日を超えています。 |
| 404 | `resource_not_found` | 指定した ID のスペースがありません。 |

## 4. 予約

### Reservation オブジェクト

| フィールド | 型 | 説明 |
|---|---|---|
| `id` | string | 予約の ID（`rsv_`） |
| `space_id` | string | 予約したスペースの ID |
| `slot_ids` | string[] | 予約した枠の ID。連続した枠です。 |
| `start_at` | string | 開始日時 |
| `end_at` | string | 終了日時 |
| `status` | string | 予約の状態。次の表を参照してください。 |
| `customer` | object | 予約した人。`name`、`email`、`phone`（任意） |
| `attendees` | integer | 参加人数 |
| `amount` | integer | 金額（円、税込み）。表示と記録のための値です。 |
| `note` | string | メモ。最大 500 文字 |
| `metadata` | object | オペレーターが自由に使える欄。キーは最大 20 個、値は 500 文字までの文字列 |
| `created_at` | string | 作成日時 |
| `cancelled_at` | string または null | 取消日時。取り消されていなければ `null` |

| `status` | 意味 |
|---|---|
| `confirmed` | 予約が確定しています。作成した時点でこの状態です。 |
| `cancelled` | 取り消されました。 |
| `completed` | 利用が終わりました。 |
| `no_show` | 利用されませんでした。 |

`completed` と `no_show` は、終了時刻のあとに、チェックイン端末の記録をもとに Kakeru が自動で設定します。API からは変更できません。

決済は、オペレーターの契約によって扱いが違い、Kakeru は扱いません。

### 4.1 予約を作成する

`POST /reservations`

予約を作成します。作成した時点の `status` は `confirmed` です。

- 必要なスコープ: `reservations:write`
- 通信の失敗でリトライしても予約が二重にならないよう、`Idempotency-Key` ヘッダーを付けてください（1.6 節）。

**ボディのパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `space_id` | string | はい | 予約するスペースの ID |
| `slot_ids` | string[] | はい | 予約する枠の ID。1〜16 個（最大 8 時間）で、連続した枠にしてください。 |
| `customer.name` | string | はい | 予約した人の名前 |
| `customer.email` | string | はい | 予約した人のメールアドレス |
| `customer.phone` | string | いいえ | 予約した人の電話番号 |
| `attendees` | integer | はい | 参加人数。スペースの `capacity` 以下にしてください。 |
| `note` | string | いいえ | メモ。最大 500 文字 |
| `metadata` | object | いいえ | 自由欄。キーは最大 20 個、値は 500 文字までの文字列 |

**リクエストの例**

```bash
curl -X POST "https://api.kakeru.example/v2/reservations" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: 6f1d0c9e-3b7a-4c52-9e0d-2a8b5f4c7d11" \
  -d '{
    "space_id": "spc_8f3k2a",
    "slot_ids": ["slt_a1b2c3", "slt_a1b2c4"],
    "customer": {
      "name": "山田 太郎",
      "email": "taro.yamada@example.com"
    },
    "attendees": 4,
    "note": "プロジェクターを使います。"
  }'
```

**レスポンスの例**（201）

```json
{
  "id": "rsv_5d9e7f",
  "space_id": "spc_8f3k2a",
  "slot_ids": ["slt_a1b2c3", "slt_a1b2c4"],
  "start_at": "2026-12-10T10:00:00+09:00",
  "end_at": "2026-12-10T11:00:00+09:00",
  "status": "confirmed",
  "customer": {
    "name": "山田 太郎",
    "email": "taro.yamada@example.com"
  },
  "attendees": 4,
  "amount": 3000,
  "note": "プロジェクターを使います。",
  "metadata": {},
  "created_at": "2026-11-29T15:20:00+09:00",
  "cancelled_at": null
}
```

**エラー**

| ステータス | `code` | 原因 |
|---|---|---|
| 400 | `parameter_missing` | 必須のパラメーターがありません。 |
| 400 | `parameter_invalid` | `slot_ids` が連続していないか、1〜16 個の範囲を外れています。または `attendees` がスペースの `capacity` を超えています。 |
| 404 | `resource_not_found` | 指定したスペースか枠がありません。 |
| 409 | `slot_unavailable` | 枠がほかの予約で埋まっています。別の枠を選んでください。 |
| 422 | `idempotency_key_reused` | 同じ `Idempotency-Key` で、中身の違うリクエストを送りました。 |

### 4.2 予約の一覧を取得する

`GET /reservations`

条件に合う予約を一覧で返します。

- 必要なスコープ: `reservations:read`

**クエリパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `space_id` | string | いいえ | スペースの ID で絞り込みます。 |
| `status` | string | いいえ | 予約の状態で絞り込みます。 |
| `from` | string | いいえ | この日時以降に始まる予約だけを返します（`start_at` で絞り込み）。 |
| `to` | string | いいえ | この日時以前に始まる予約だけを返します（`start_at` で絞り込み）。 |
| `limit` | integer | いいえ | 1.4 節を参照してください。 |
| `starting_after` | string | いいえ | 1.4 節を参照してください。 |

**リクエストの例**

```bash
curl "https://api.kakeru.example/v2/reservations?space_id=spc_8f3k2a&status=confirmed&limit=10" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

**レスポンスの例**（200）

```json
{
  "data": [
    {
      "id": "rsv_5d9e7f",
      "space_id": "spc_8f3k2a",
      "slot_ids": ["slt_a1b2c3", "slt_a1b2c4"],
      "start_at": "2026-12-10T10:00:00+09:00",
      "end_at": "2026-12-10T11:00:00+09:00",
      "status": "confirmed",
      "customer": {
        "name": "山田 太郎",
        "email": "taro.yamada@example.com"
      },
      "attendees": 4,
      "amount": 3000,
      "note": "プロジェクターを使います。",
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

このエンドポイントに固有のエラーはありません。

### 4.3 予約を取得する

`GET /reservations/{reservation_id}`

1 件の予約を返します。

- 必要なスコープ: `reservations:read`

**パスパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `reservation_id` | string | はい | 予約の ID |

**リクエストの例**

```bash
curl "https://api.kakeru.example/v2/reservations/rsv_5d9e7f" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

**レスポンスの例**（200）

Reservation オブジェクトを返します。形は 4.1 節のレスポンスと同じです。

**エラー**

| ステータス | `code` | 原因 |
|---|---|---|
| 404 | `resource_not_found` | 指定した ID の予約がありません。 |

### 4.4 予約を更新する

`PATCH /reservations/{reservation_id}`

予約の一部のフィールドを更新します。更新できるのは、`attendees`、`note`、`metadata`、`customer.phone` だけです。時間やスペースは変えられないため、変えたいときは予約を取り消して、取り直してください。

- 必要なスコープ: `reservations:write`

**パスパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `reservation_id` | string | はい | 予約の ID |

**ボディのパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `attendees` | integer | いいえ | 参加人数 |
| `note` | string | いいえ | メモ。最大 500 文字 |
| `metadata` | object | いいえ | 自由欄。キーは最大 20 個、値は 500 文字までの文字列 |
| `customer.phone` | string | いいえ | 予約した人の電話番号 |

**リクエストの例**

```bash
curl -X PATCH "https://api.kakeru.example/v2/reservations/rsv_5d9e7f" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "attendees": 5,
    "customer": { "phone": "03-0000-0000" }
  }'
```

**レスポンスの例**（200）

更新後の Reservation オブジェクトを返します。形は 4.1 節のレスポンスと同じです。

**エラー**

| ステータス | `code` | 原因 |
|---|---|---|
| 404 | `resource_not_found` | 指定した ID の予約がありません。 |

### 4.5 予約を取り消す

`POST /reservations/{reservation_id}/cancel`

予約を取り消します。履歴を残すため、DELETE ではなく POST で取り消します。取消後の `status` は `cancelled` になり、`cancelled_at` に取消日時が入ります。取り消した枠は、すぐに予約できる状態に戻ります。

取り消せるのは、予約の開始の 1 時間前までです。

- 必要なスコープ: `reservations:write`

**パスパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `reservation_id` | string | はい | 予約の ID |

**ボディのパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `reason` | string | いいえ | 取消の理由。最大 200 文字 |

**リクエストの例**

```bash
curl -X POST "https://api.kakeru.example/v2/reservations/rsv_5d9e7f/cancel" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{ "reason": "日程の変更のため" }'
```

**レスポンスの例**（200）

取消後の Reservation オブジェクトを返します。

```json
{
  "id": "rsv_5d9e7f",
  "space_id": "spc_8f3k2a",
  "slot_ids": ["slt_a1b2c3", "slt_a1b2c4"],
  "start_at": "2026-12-10T10:00:00+09:00",
  "end_at": "2026-12-10T11:00:00+09:00",
  "status": "cancelled",
  "customer": {
    "name": "山田 太郎",
    "email": "taro.yamada@example.com"
  },
  "attendees": 5,
  "amount": 3000,
  "note": "プロジェクターを使います。",
  "metadata": {},
  "created_at": "2026-11-29T15:20:00+09:00",
  "cancelled_at": "2026-11-30T09:00:00+09:00"
}
```

**エラー**

| ステータス | `code` | 原因 |
|---|---|---|
| 404 | `resource_not_found` | 指定した ID の予約がありません。 |
| 409 | `reservation_not_cancellable` | 開始まで 1 時間を切っているか、すでに取り消されています。 |

## 5. Webhook

Webhook は、予約やスペースの変化を、登録した URL へ Kakeru が通知する仕組みです。管理画面か、この節の API で登録します。

- 通知先の URL は https のみです。登録できるのは最大 5 個です。
- どのエンドポイントにも、スコープ `webhooks:manage` が必要です。

### Webhook オブジェクト

| フィールド | 型 | 説明 |
|---|---|---|
| `id` | string | Webhook の ID（`whk_`） |
| `url` | string | 通知先の URL |
| `events` | string[] | 通知するイベントの種類（6 節を参照） |
| `secret` | string | 署名シークレット。`whsec_` で始まります。登録のレスポンスにだけ入り、再表示できません。 |

### 5.1 Webhook を登録する

`POST /webhooks`

通知先の URL とイベントを登録します。レスポンスに入る署名シークレットは 1 回しか返らないため、その場で保存してください。署名の検証に使います（6.2 節）。

- 必要なスコープ: `webhooks:manage`

**ボディのパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `url` | string | はい | 通知先の URL。https のみです。 |
| `events` | string[] | はい | 通知するイベントの種類 |

**リクエストの例**

```bash
curl -X POST "https://api.kakeru.example/v2/webhooks" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com/kakeru/webhooks",
    "events": ["reservation.created", "reservation.cancelled"]
  }'
```

**レスポンスの例**（201）

```json
{
  "id": "whk_3c4d5e",
  "url": "https://example.com/kakeru/webhooks",
  "events": ["reservation.created", "reservation.cancelled"],
  "secret": "whsec_xxxxxxxxxxxxxxxx"
}
```

**エラー**

| ステータス | `code` | 原因 |
|---|---|---|
| 400 | `parameter_missing` | 必須のパラメーターがありません。 |
| 400 | `parameter_invalid` | パラメーターの値が不正です。 |

### 5.2 Webhook の一覧を取得する

`GET /webhooks`

登録済みの Webhook を一覧で返します。署名シークレットは含まれません。

- 必要なスコープ: `webhooks:manage`

**クエリパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `limit` | integer | いいえ | 1.4 節を参照してください。 |
| `starting_after` | string | いいえ | 1.4 節を参照してください。 |

**リクエストの例**

```bash
curl "https://api.kakeru.example/v2/webhooks" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

**レスポンスの例**（200）

```json
{
  "data": [
    {
      "id": "whk_3c4d5e",
      "url": "https://example.com/kakeru/webhooks",
      "events": ["reservation.created", "reservation.cancelled"]
    }
  ],
  "has_more": false,
  "next_cursor": null
}
```

**エラー**

このエンドポイントに固有のエラーはありません。

### 5.3 Webhook を削除する

`DELETE /webhooks/{webhook_id}`

Webhook を削除します。削除すると、通知は送られなくなります。

- 必要なスコープ: `webhooks:manage`

**パスパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `webhook_id` | string | はい | Webhook の ID |

**リクエストの例**

```bash
curl -X DELETE "https://api.kakeru.example/v2/webhooks/whk_3c4d5e" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

**レスポンスの例**（204）

204 を返します。本文はありません。

**エラー**

| ステータス | `code` | 原因 |
|---|---|---|
| 404 | `resource_not_found` | 指定した ID の Webhook がありません。 |

## 6. Webhook のイベント

### 6.1 イベントの種類とペイロード

| イベント | 発生するとき |
|---|---|
| `reservation.created` | 予約が作成されたとき |
| `reservation.updated` | 予約が更新されたとき |
| `reservation.cancelled` | 予約が取り消されたとき |
| `reservation.completed` | 予約の利用が終わったとき |
| `reservation.no_show` | 予約が利用されなかったとき |
| `space.updated` | スペースが更新されたとき |

通知のボディは、次の形の JSON です。`data.object` には、`reservation.*` では Reservation オブジェクト、`space.updated` では Space オブジェクトが入ります。

```json
{
  "id": "evt_7a8b9c",
  "type": "reservation.created",
  "created_at": "2026-11-29T15:20:01+09:00",
  "data": {
    "object": {
      "id": "rsv_5d9e7f",
      "status": "confirmed"
    }
  }
}
```

例の `data.object` は、Reservation オブジェクトから `id` と `status` だけを抜き出した形です。実際の通知には、4 節のすべてのフィールドが入ります。

### 6.2 署名の検証

通知には、`Kakeru-Signature` ヘッダーが付きます。

```http
Kakeru-Signature: t=1795000000,v1=5257a869e7ecebeda32affa62cdca3fa51cad7e77a0e56ff536d0ce8e108d8bd
```

- `t` は、通知を送った時刻（UNIX 秒）です。
- `v1` は、`<t>.<生のリクエストボディ>` という文字列を、Webhook ごとの署名シークレット（`whsec_`）を鍵にして、ハッシュベースのメッセージ認証コード（HMAC）の SHA-256 で計算した値（16 進数）です。

通知を受けたら、次の手順で確かめてください。

1. リクエストボディを、JSON に解析する前の生の文字列のまま取り出します。
2. `t` と生のボディから `v1` を計算し、ヘッダーの `v1` と見比べます。一致しない通知は拒否してください。
3. `t` が現在時刻から 5 分以上ずれている通知は、拒否してください。送信済みの通知の再利用（リプレイ）を防ぎます。

```javascript
import crypto from "node:crypto";

function verify(rawBody, header, secret) {
  const parts = Object.fromEntries(header.split(",").map((p) => p.split("=")));
  const expected = crypto
    .createHmac("sha256", secret)
    .update(`${parts.t}.${rawBody}`)
    .digest("hex");
  const fresh = Math.abs(Date.now() / 1000 - Number(parts.t)) < 300;
  const a = Buffer.from(expected);
  const b = Buffer.from(parts.v1);
  return fresh && a.length === b.length && crypto.timingSafeEqual(a, b);
}
```

### 6.3 再送と無効化

受信側は、通知を受けてから 10 秒以内に 2xx を返してください。2xx が返らないと、Kakeru は次の間隔で通知を再送します。

| 回 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| 間隔 | 1 分 | 5 分 | 30 分 | 2 時間 | 6 時間 | 12 時間 | 24 時間 |

7 回の再送がすべて失敗すると、Kakeru はその Webhook を自動で無効にして、管理者にメールで知らせます。

### 6.4 順序と重複

通知は、発生した順に届くとは限りません。同じ通知が重複して届くこともあります。

- 通知の `id` を保存し、すでに処理した `id` の通知は処理せずに 2xx を返してください。
- 通知の `data.object` は、受信した時点で最新とは限りません。状態を反映するときは、`GET` で最新のオブジェクトを取り直すと確実です。

### 6.5 ローカルでの受信の確認

CLI（`kakeru` コマンド）の `kakeru listen` で、サンドボックスの Webhook をローカルのサーバーへ転送できます。

```bash
npm i -g @kakeru/cli
kakeru listen --forward-to localhost:3000/webhooks
```

## 7. SDK

公式の SDK は、Node.js 版（`@kakeru/node`、Node 18 以降）と Python 版（`kakeru`、Python 3.9 以降）です。ほかの言語からは、REST で直接呼び出してください。
