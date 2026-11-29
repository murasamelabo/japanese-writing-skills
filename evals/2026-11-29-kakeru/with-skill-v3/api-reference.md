# Kakeru 予約 API v2 リファレンス

Kakeru 予約 API は、コワーキングスペースや貸し会議室を運営するオペレーターが、自社のサイト、アプリ、社内システムからスペースの空きを確かめ、予約と取消を行うための REST API です。現行のバージョンは v2 です。v1 は 2026-03-31 に提供を終了しているので、v1 を使っていた場合は、このリファレンスの v2 のエンドポイントに置き換えてください。

## 1. 環境とベース URL

| 環境 | ベース URL | 備考 |
|---|---|---|
| 本番 | `https://api.kakeru.example/v2` | |
| サンドボックス | `https://sandbox.api.kakeru.example/v2` | データは毎日 04:00（日本標準時）にリセットされる。決済は発生しない。レート制限は毎秒 2 リクエスト |

API キーの発行と Webhook の登録は、管理画面（`https://console.kakeru.example`）で行います。メンテナンスの予告は `status.kakeru.example` に掲載されます。

## 2. 共通仕様

### 2.1 認証

API キーを `Authorization` ヘッダーに載せて送ります。

```http
Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx
```

- API キーは、管理画面の［設定］→［API キー］で発行します。値が表示されるのは発行時の 1 回だけで、再表示はできないので、その場で保存してください。
- `kk_live_` で始まるキーは本番用、`kk_test_` で始まるキーはサンドボックス用です。本番の URL にサンドボックス用のキーを送ると、逆の組み合わせも含めて 401 になります。
- 1 アカウントで発行できるキーは最大 10 個です。新しいキーを発行しても、古いキーは管理画面で「失効」の操作をするまで有効なので、新しいキーに切り替えてから古いキーを失効させると、止めずに入れ替えられます。
- キーにはスコープを付けます。スコープが足りないリクエストは 403（`insufficient_scope`）になります。

| スコープ | 許可すること |
|---|---|
| `spaces:read` | スペースと枠の読み取り |
| `reservations:read` | 予約の読み取り |
| `reservations:write` | 予約の作成、更新、取消 |
| `webhooks:manage` | Webhook の登録、一覧、削除 |

### 2.2 リクエストとレスポンスの形式

- リクエストとレスポンスの本文は JSON（UTF-8）です。POST と PATCH では `Content-Type: application/json` が必須です。
- 日時は RFC 3339 の形式で、タイムゾーンを含めます。リクエストには任意のオフセットを使え、Kakeru が日本標準時に変換します。レスポンスの日時は常に `+09:00` です。
- 金額は円単位の整数で、税込みです。フィールド名は `amount` です。
- ID は、種類を示す接頭辞の付いた文字列です。

| 接頭辞 | 対象 |
|---|---|
| `spc_` | スペース |
| `slt_` | 枠 |
| `rsv_` | 予約 |
| `whk_` | Webhook |
| `evt_` | イベント |

### 2.3 一覧のレスポンスとページネーション

一覧を返すエンドポイントは、要素を `data` の配列に入れて返します。ページネーションのある一覧には、続きの有無を示す `has_more` と、次のページの取得に使う `next_cursor` が付きます。

```json
{
  "data": [ { "id": "spc_4Kf9a2" } ],
  "has_more": true,
  "next_cursor": "spc_4Kf9a2"
}
```

ページネーションはカーソル方式です。ページを指定するには、次のクエリパラメーターを使ってください。

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `limit` | integer | いいえ | 1 ページの件数。1 から 100 まで。既定は 20 |
| `starting_after` | string | いいえ | 前のページの最後の要素の ID。この ID の次の要素から返す |

次のページを取るには、前のレスポンスの `next_cursor` を `starting_after` に指定してください。`has_more` が `false` になったら、最後のページです。ページネーションがあるのは、`GET /spaces` と `GET /reservations` です。

### 2.4 バージョンの指定

バージョンは URL の `/v2` で指定します。加えて、リクエストヘッダー `Kakeru-Version` に日付版（例：`2026-10-01`）を指定すると、動作を日付版に固定できます。ヘッダーを省略すると、アカウントを作成した時点の日付版になります。

### 2.5 冪等性

POST のリクエストには、`Idempotency-Key` ヘッダーを付けられます。ネットワークの障害で応答を受け取れなかったときに、同じリクエストを再送しても処理が重複しません。二重の予約を防ぐため、予約の作成（`POST /reservations`）には特に付けてください。

- 同じキーは 24 時間有効です。
- 同じキーで中身の異なるリクエストを送ると、422（`idempotency_key_reused`）になります。
- キーには、リクエストごとに一意な値（UUID など）を使ってください。

### 2.6 レート制限

API キーごとに、毎秒 10 リクエストまで、バーストは 20 リクエストまでです。サンドボックスは毎秒 2 リクエストです。超えると 429（`rate_limited`）が返ります。

| ヘッダー | 内容 |
|---|---|
| `X-RateLimit-Limit` | 制限値 |
| `X-RateLimit-Remaining` | 残りのリクエスト数 |
| `X-RateLimit-Reset` | 制限がリセットされる時刻（UNIX 秒） |
| `Retry-After` | 429 のときだけ付く。再試行までの待ち時間（秒） |

### 2.7 エラー

エラーのときは、HTTP ステータスコードに加えて、次の形の JSON が返ります。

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
| `type` | エラーの分類 |
| `code` | エラーの種類を示す文字列。アプリの分岐にはこの値を使う |
| `message` | 説明文。英語固定で、日本語化の予定はない |
| `param` | 原因となったパラメーター名 |
| `request_id` | リクエストの識別子。問い合わせの際に伝える |

`message` は英語のまま変わらないので、画面に表示する文言はアプリ側で持ち、`code` で分岐してください。

`type` と HTTP ステータスコードの対応は次のとおりです。

| `type` | HTTP ステータスコード |
|---|---|
| `invalid_request` | 400、404、409、422 |
| `authentication_error` | 401 |
| `permission_error` | 403 |
| `rate_limit` | 429 |
| `api_error` | 500、503 |

`code` の一覧です。

| `code` | HTTP | 意味 | 再試行 |
|---|---|---|---|
| `parameter_missing` | 400 | 必須のパラメーターがない | しない。リクエストを直す |
| `parameter_invalid` | 400 | パラメーターの値が不正 | しない。リクエストを直す |
| `invalid_api_key` | 401 | API キーが不正。本番とサンドボックスのキーの取り違えを含む | しない。キーを確かめる |
| `insufficient_scope` | 403 | キーのスコープが足りない | しない。必要なスコープのキーを使う |
| `resource_not_found` | 404 | 指定した ID のリソースがない | しない |
| `slot_unavailable` | 409 | 枠が他の予約で埋まった | しない。別の枠を選ぶ |
| `reservation_not_cancellable` | 409 | 開始 1 時間前を過ぎた、または取消済み | しない |
| `idempotency_key_reused` | 422 | 同じ `Idempotency-Key` で、中身の違うリクエストを送った | しない。新しいキーで送る |
| `rate_limited` | 429 | レート制限を超えた | する。`Retry-After` の秒数だけ待つ |
| `internal_error` | 500 | Kakeru 側の障害 | する |
| `maintenance` | 503 | メンテナンス中 | する |

500、503、429 は再試行できます。待ち時間を指数的に延ばし（指数バックオフ）、最大 5 回程度までにしてください。409 は、同じリクエストを再送しても結果が変わりません。

各エンドポイントの「エラー」の欄には、そのエンドポイントに固有のエラーだけを載せています。認証（401）、権限（403）、レート制限（429）、サーバー側の障害（500、503）は、すべてのエンドポイントで起こりえます。

## 3. オブジェクト

### 3.1 Space（スペース）

会議室、ブース、フリー席のように、予約できる単位です。オペレーターが管理画面で登録します。API からの作成や変更はできず、読み取りだけです。

| フィールド | 型 | 説明 |
|---|---|---|
| `id` | string | スペースの ID（`spc_`） |
| `name` | string | スペースの名前 |
| `type` | string | 種類。`meeting_room`（会議室）、`booth`（ブース）、`hot_desk`（フリー席） |
| `capacity` | integer | 収容人数 |
| `location` | object | 所在地。`name`（施設名）と `address`（住所） |
| `amenities` | string[] | 設備。`monitor`、`whiteboard`、`wifi`、`phone_booth` など |
| `hourly_rate` | integer | 1 時間あたりの料金（円、税込み） |
| `status` | string | `active` または `inactive`。一覧の絞り込みの既定は `active` |
| `created_at` | string | 登録日時 |

### 3.2 Slot（枠）

スペースの予約できる時間の単位で、30 分刻みです。オペレーターの営業時間の設定から自動で作られます。

| フィールド | 型 | 説明 |
|---|---|---|
| `id` | string | 枠の ID（`slt_`） |
| `space_id` | string | 枠が属するスペースの ID |
| `start_at` | string | 開始日時 |
| `end_at` | string | 終了日時 |
| `available` | boolean | 予約できるか |

### 3.3 Reservation（予約）

| フィールド | 型 | 説明 |
|---|---|---|
| `id` | string | 予約の ID（`rsv_`） |
| `space_id` | string | 予約したスペースの ID |
| `slot_ids` | string[] | 予約した枠の ID。連続した枠 |
| `start_at` | string | 開始日時 |
| `end_at` | string | 終了日時 |
| `status` | string | 状態。下の表を参照 |
| `customer` | object | 予約者。`name`、`email`、`phone`（任意） |
| `attendees` | integer | 参加人数 |
| `amount` | integer | 金額（円、税込み）。表示と記録のための値で、決済は Kakeru では扱わない |
| `note` | string | 備考。500 文字まで |
| `metadata` | object | オペレーターが自由に使える欄。キーは 20 個まで、値は 500 文字までの文字列 |
| `created_at` | string | 作成日時 |
| `cancelled_at` | string または null | 取消日時。取り消されていなければ `null` |

`status` の値は次のとおりです。

| 値 | 意味 | 設定されるタイミング |
|---|---|---|
| `confirmed` | 予約が確定している | 作成時 |
| `cancelled` | 取り消された | 取消時 |
| `completed` | 利用が終わった | 終了時刻のあと、Kakeru が自動で設定 |
| `no_show` | 利用されなかった | 終了時刻のあと、Kakeru が自動で設定 |

`completed` と `no_show` は、チェックイン端末の記録をもとに Kakeru が設定します。API から変更することはできません。

## 4. スペース

### 4.1 スペースの一覧

`GET /spaces`

スペースの一覧を返します。種類、収容人数、状態で絞り込めます。

- 必要なスコープ：`spaces:read`

**クエリパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `type` | string | いいえ | 種類で絞る。`meeting_room`、`booth`、`hot_desk` |
| `min_capacity` | integer | いいえ | 収容人数がこの値以上のスペースだけを返す |
| `status` | string | いいえ | 状態で絞る。`active` または `inactive`。既定は `active` |
| `limit` | integer | いいえ | 1 ページの件数（2.3 を参照） |
| `starting_after` | string | いいえ | 前のページの最後の ID（2.3 を参照） |

**リクエストの例**

```bash
curl "https://api.kakeru.example/v2/spaces?type=meeting_room&min_capacity=6&limit=20" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

**レスポンスの例**

```json
{
  "data": [
    {
      "id": "spc_4Kf9a2",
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

なし

### 4.2 スペースの取得

`GET /spaces/{space_id}`

指定したスペースを 1 件返します。

- 必要なスコープ：`spaces:read`

**パスパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `space_id` | string | はい | スペースの ID |

**リクエストの例**

```bash
curl "https://api.kakeru.example/v2/spaces/spc_4Kf9a2" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

**レスポンスの例**

```json
{
  "id": "spc_4Kf9a2",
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

| `code` | HTTP | 条件 |
|---|---|---|
| `resource_not_found` | 404 | 指定した ID のスペースがない |

## 5. 枠

### 5.1 枠の一覧

`GET /spaces/{space_id}/slots`

指定したスペースの枠を、期間を決めて返します。既定では、予約できる枠だけを返します。ページネーションはなく、期間内の枠を一度に返します（14 日 × 30 分刻みなので、最大 672 件です）。

- 必要なスコープ：`spaces:read`

**パスパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `space_id` | string | はい | スペースの ID |

**クエリパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `from` | string | はい | 期間の開始日時（RFC 3339） |
| `to` | string | はい | 期間の終了日時（RFC 3339）。`from` から 14 日以内 |
| `available_only` | boolean | いいえ | `true` なら予約できる枠だけを返す。既定は `true`。`false` にすると埋まっている枠も返す |

**リクエストの例**

```bash
curl "https://api.kakeru.example/v2/spaces/spc_4Kf9a2/slots?from=2026-12-10T09:00:00%2B09:00&to=2026-12-10T18:00:00%2B09:00" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

`+` は URL の中では空白として解釈されるので、オフセットの `+09:00` は `%2B09:00` と符号化してください。

**レスポンスの例**

```json
{
  "data": [
    {
      "id": "slt_9Zp3c1",
      "space_id": "spc_4Kf9a2",
      "start_at": "2026-12-10T10:00:00+09:00",
      "end_at": "2026-12-10T10:30:00+09:00",
      "available": true
    },
    {
      "id": "slt_9Zp3c2",
      "space_id": "spc_4Kf9a2",
      "start_at": "2026-12-10T10:30:00+09:00",
      "end_at": "2026-12-10T11:00:00+09:00",
      "available": true
    }
  ]
}
```

**エラー**

| `code` | HTTP | 条件 |
|---|---|---|
| `parameter_missing` | 400 | `from` または `to` がない |
| `parameter_invalid` | 400 | `from` から `to` までが 14 日を超える |
| `resource_not_found` | 404 | 指定した ID のスペースがない |

## 6. 予約

### 6.1 予約の作成

`POST /reservations`

連続した枠を指定して、予約を作成します。成功すると 201 を返し、予約の `status` は `confirmed` になります。

- 必要なスコープ：`reservations:write`
- 付けるヘッダー：`Content-Type: application/json`、`Idempotency-Key`（付けることを強く推奨）

**リクエストボディ**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `space_id` | string | はい | 予約するスペースの ID |
| `slot_ids` | string[] | はい | 予約する枠の ID。1 個から 16 個まで（最大 8 時間）。連続した枠にする |
| `customer.name` | string | はい | 予約者の名前 |
| `customer.email` | string | はい | 予約者のメールアドレス |
| `customer.phone` | string | いいえ | 予約者の電話番号 |
| `attendees` | integer | はい | 参加人数。スペースの `capacity` 以下 |
| `note` | string | いいえ | 備考。500 文字まで |
| `metadata` | object | いいえ | 自由欄。キーは 20 個まで、値は 500 文字までの文字列 |

**リクエストの例**

```bash
curl -X POST "https://api.kakeru.example/v2/reservations" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: 6f1c2d3e-8a47-4b9e-a0d5-1c2b3a4d5e6f" \
  -d '{
    "space_id": "spc_4Kf9a2",
    "slot_ids": ["slt_9Zp3c1", "slt_9Zp3c2"],
    "customer": {
      "name": "サンプル株式会社 総務部",
      "email": "somu@example.com"
    },
    "attendees": 6,
    "note": "プロジェクターを使います。",
    "metadata": { "internal_order_no": "A-1024" }
  }'
```

**レスポンスの例**（201）

```json
{
  "id": "rsv_2Wd8m5",
  "space_id": "spc_4Kf9a2",
  "slot_ids": ["slt_9Zp3c1", "slt_9Zp3c2"],
  "start_at": "2026-12-10T10:00:00+09:00",
  "end_at": "2026-12-10T11:00:00+09:00",
  "status": "confirmed",
  "customer": {
    "name": "サンプル株式会社 総務部",
    "email": "somu@example.com",
    "phone": null
  },
  "attendees": 6,
  "amount": 3000,
  "note": "プロジェクターを使います。",
  "metadata": { "internal_order_no": "A-1024" },
  "created_at": "2026-11-29T14:05:12+09:00",
  "cancelled_at": null
}
```

**エラー**

| `code` | HTTP | 条件 |
|---|---|---|
| `parameter_missing` | 400 | 必須のパラメーターがない |
| `parameter_invalid` | 400 | `slot_ids` が連続していない。`attendees` がスペースの `capacity` を超える |
| `slot_unavailable` | 409 | 指定した枠が、他の予約で埋まっている |
| `idempotency_key_reused` | 422 | 同じ `Idempotency-Key` で、中身の違うリクエストを送った |

`slot_unavailable` が返ったら、同じ枠での再試行は無駄です。枠の一覧（5.1）を取り直して、別の枠を選んでください。

### 6.2 予約の一覧

`GET /reservations`

予約の一覧を返します。スペース、状態、開始日時で絞り込めます。

- 必要なスコープ：`reservations:read`

**クエリパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `space_id` | string | いいえ | スペースの ID で絞る |
| `status` | string | いいえ | 状態で絞る。`confirmed`、`cancelled`、`completed`、`no_show` |
| `from` | string | いいえ | 予約の `start_at` がこの日時以降のものに絞る（RFC 3339） |
| `to` | string | いいえ | 予約の `start_at` がこの日時以前のものに絞る（RFC 3339） |
| `limit` | integer | いいえ | 1 ページの件数（2.3 を参照） |
| `starting_after` | string | いいえ | 前のページの最後の ID（2.3 を参照） |

**リクエストの例**

```bash
curl "https://api.kakeru.example/v2/reservations?space_id=spc_4Kf9a2&status=confirmed&from=2026-12-01T00:00:00%2B09:00" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

**レスポンスの例**

```json
{
  "data": [
    {
      "id": "rsv_2Wd8m5",
      "space_id": "spc_4Kf9a2",
      "slot_ids": ["slt_9Zp3c1", "slt_9Zp3c2"],
      "start_at": "2026-12-10T10:00:00+09:00",
      "end_at": "2026-12-10T11:00:00+09:00",
      "status": "confirmed",
      "customer": {
        "name": "サンプル株式会社 総務部",
        "email": "somu@example.com",
        "phone": null
      },
      "attendees": 6,
      "amount": 3000,
      "note": "プロジェクターを使います。",
      "metadata": { "internal_order_no": "A-1024" },
      "created_at": "2026-11-29T14:05:12+09:00",
      "cancelled_at": null
    }
  ],
  "has_more": false,
  "next_cursor": null
}
```

**エラー**

なし

### 6.3 予約の取得

`GET /reservations/{reservation_id}`

指定した予約を 1 件返します。

- 必要なスコープ：`reservations:read`

**パスパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `reservation_id` | string | はい | 予約の ID |

**リクエストの例**

```bash
curl "https://api.kakeru.example/v2/reservations/rsv_2Wd8m5" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

**レスポンスの例**

6.1 のレスポンスと同じ形の Reservation オブジェクトが返ります。

**エラー**

| `code` | HTTP | 条件 |
|---|---|---|
| `resource_not_found` | 404 | 指定した ID の予約がない |

### 6.4 予約の更新

`PATCH /reservations/{reservation_id}`

予約の一部のフィールドを更新します。更新できるのは、`attendees`、`note`、`metadata`、`customer.phone` だけです。時間やスペースは変更できないので、変えたいときは予約を取り消して、取り直してください。

- 必要なスコープ：`reservations:write`
- 付けるヘッダー：`Content-Type: application/json`

**パスパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `reservation_id` | string | はい | 予約の ID |

**リクエストボディ**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `attendees` | integer | いいえ | 参加人数 |
| `note` | string | いいえ | 備考。500 文字まで |
| `metadata` | object | いいえ | 自由欄。キーは 20 個まで、値は 500 文字までの文字列 |
| `customer.phone` | string | いいえ | 予約者の電話番号 |

**リクエストの例**

```bash
curl -X PATCH "https://api.kakeru.example/v2/reservations/rsv_2Wd8m5" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "attendees": 8,
    "customer": { "phone": "03-0000-0000" }
  }'
```

**レスポンスの例**

更新後の Reservation オブジェクトが返ります。

```json
{
  "id": "rsv_2Wd8m5",
  "space_id": "spc_4Kf9a2",
  "slot_ids": ["slt_9Zp3c1", "slt_9Zp3c2"],
  "start_at": "2026-12-10T10:00:00+09:00",
  "end_at": "2026-12-10T11:00:00+09:00",
  "status": "confirmed",
  "customer": {
    "name": "サンプル株式会社 総務部",
    "email": "somu@example.com",
    "phone": "03-0000-0000"
  },
  "attendees": 8,
  "amount": 3000,
  "note": "プロジェクターを使います。",
  "metadata": { "internal_order_no": "A-1024" },
  "created_at": "2026-11-29T14:05:12+09:00",
  "cancelled_at": null
}
```

**エラー**

| `code` | HTTP | 条件 |
|---|---|---|
| `resource_not_found` | 404 | 指定した ID の予約がない |

### 6.5 予約の取消

`POST /reservations/{reservation_id}/cancel`

予約を取り消します。取消は、開始の 1 時間前までです。取り消すと `status` が `cancelled` になり、`cancelled_at` に取消日時が入り、枠はすぐに空きます。

履歴を残すため、取消には `DELETE` ではなく `POST` を使います。

- 必要なスコープ：`reservations:write`
- 付けるヘッダー：`Content-Type: application/json`

**パスパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `reservation_id` | string | はい | 予約の ID |

**リクエストボディ**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `reason` | string | いいえ | 取消の理由。200 文字まで |

**リクエストの例**

```bash
curl -X POST "https://api.kakeru.example/v2/reservations/rsv_2Wd8m5/cancel" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{ "reason": "会議の中止" }'
```

**レスポンスの例**

取消後の Reservation オブジェクトが返ります。

```json
{
  "id": "rsv_2Wd8m5",
  "space_id": "spc_4Kf9a2",
  "slot_ids": ["slt_9Zp3c1", "slt_9Zp3c2"],
  "start_at": "2026-12-10T10:00:00+09:00",
  "end_at": "2026-12-10T11:00:00+09:00",
  "status": "cancelled",
  "customer": {
    "name": "サンプル株式会社 総務部",
    "email": "somu@example.com",
    "phone": "03-0000-0000"
  },
  "attendees": 8,
  "amount": 3000,
  "note": "プロジェクターを使います。",
  "metadata": { "internal_order_no": "A-1024" },
  "created_at": "2026-11-29T14:05:12+09:00",
  "cancelled_at": "2026-12-08T09:30:00+09:00"
}
```

**エラー**

| `code` | HTTP | 条件 |
|---|---|---|
| `reservation_not_cancellable` | 409 | 開始の 1 時間前を過ぎている、または取消済み |
| `resource_not_found` | 404 | 指定した ID の予約がない |

## 7. Webhook

Webhook を登録すると、予約やスペースに変化があったときに、Kakeru が指定の URL へイベントを送ります。登録は管理画面でも、次の API でもできます。

- URL には `https` を使います。
- 登録できる Webhook は最大 5 個です。

### 7.1 Webhook の登録

`POST /webhooks`

Webhook を登録します。

- 必要なスコープ：`webhooks:manage`
- 付けるヘッダー：`Content-Type: application/json`

**リクエストボディ**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `url` | string | はい | イベントの送信先。`https` の URL |
| `events` | string[] | はい | 受け取るイベントの種類（8.1 を参照） |

**リクエストの例**

```bash
curl -X POST "https://api.kakeru.example/v2/webhooks" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://app.example.com/kakeru/webhooks",
    "events": ["reservation.created", "reservation.cancelled"]
  }'
```

**レスポンスの例**

```json
{
  "id": "whk_5Rt7n0",
  "url": "https://app.example.com/kakeru/webhooks",
  "events": ["reservation.created", "reservation.cancelled"],
  "secret": "whsec_xxxxxxxxxxxxxxxx"
}
```

`secret` は、イベントの署名を検証するための署名シークレット（`whsec_` で始まる値）です。返るのは登録時の 1 回だけなので、その場で保存してください。検証の方法は 8.3 にあります。

**エラー**

なし

### 7.2 Webhook の一覧

`GET /webhooks`

登録済みの Webhook を返します。

- 必要なスコープ：`webhooks:manage`

**パラメーター**

なし

**リクエストの例**

```bash
curl "https://api.kakeru.example/v2/webhooks" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

**レスポンスの例**

```json
{
  "data": [
    {
      "id": "whk_5Rt7n0",
      "url": "https://app.example.com/kakeru/webhooks",
      "events": ["reservation.created", "reservation.cancelled"]
    }
  ]
}
```

**エラー**

なし

### 7.3 Webhook の削除

`DELETE /webhooks/{webhook_id}`

Webhook を削除します。削除すると、イベントの送信が止まります。

- 必要なスコープ：`webhooks:manage`

**パスパラメーター**

| 名前 | 型 | 必須 | 説明 |
|---|---|---|---|
| `webhook_id` | string | はい | Webhook の ID |

**リクエストの例**

```bash
curl -X DELETE "https://api.kakeru.example/v2/webhooks/whk_5Rt7n0" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

**レスポンスの例**

成功すると、本文のない 204 を返します。

**エラー**

| `code` | HTTP | 条件 |
|---|---|---|
| `resource_not_found` | 404 | 指定した ID の Webhook がない |

## 8. Webhook イベント

### 8.1 イベントの種類

| `type` | 送られるタイミング | `data.object` |
|---|---|---|
| `reservation.created` | 予約が作成された | Reservation |
| `reservation.updated` | 予約が更新された | Reservation |
| `reservation.cancelled` | 予約が取り消された | Reservation |
| `reservation.completed` | 予約が `completed` になった | Reservation |
| `reservation.no_show` | 予約が `no_show` になった | Reservation |
| `space.updated` | スペースが更新された | Space |

### 8.2 ペイロード

イベントは、次の形の JSON で POST されます。

```json
{
  "id": "evt_3Hb6v2",
  "type": "reservation.created",
  "created_at": "2026-11-29T14:05:12+09:00",
  "data": {
    "object": {
      "id": "rsv_2Wd8m5",
      "space_id": "spc_4Kf9a2",
      "slot_ids": ["slt_9Zp3c1", "slt_9Zp3c2"],
      "start_at": "2026-12-10T10:00:00+09:00",
      "end_at": "2026-12-10T11:00:00+09:00",
      "status": "confirmed",
      "customer": {
        "name": "サンプル株式会社 総務部",
        "email": "somu@example.com",
        "phone": null
      },
      "attendees": 6,
      "amount": 3000,
      "note": "プロジェクターを使います。",
      "metadata": { "internal_order_no": "A-1024" },
      "created_at": "2026-11-29T14:05:12+09:00",
      "cancelled_at": null
    }
  }
}
```

| フィールド | 説明 |
|---|---|
| `id` | イベントの ID（`evt_`） |
| `type` | イベントの種類 |
| `created_at` | イベントの発生日時 |
| `data.object` | イベントの対象のオブジェクト |

### 8.3 署名の検証

すべてのイベントには、`Kakeru-Signature` ヘッダーが付いています。

```text
Kakeru-Signature: t=1764392712,v1=5257a869e7ecebeda32affa62cdca3fa51cad7e77a0e56ff536d0ce8e108d8bd
```

`t` は送信時刻（UNIX 秒）、`v1` は署名です。署名は、`<t>.<生のリクエストボディ>` の文字列を、Webhook ごとの署名シークレット（`whsec_`）を鍵にして HMAC-SHA256（ハッシュ関数 SHA-256 を使う、鍵付きの署名方式）で計算し、16 進数で表した値です。受け側では、次の手順で検証してください。

1. ヘッダーから `t` と `v1` を取り出す。
2. 受け取った生のリクエストボディ（JSON に解析する前の文字列）を使い、`<t>.<ボディ>` から同じ方法で署名を計算する。
3. 計算した署名と `v1` を比べる。一致しなければ、そのイベントを拒否する。
4. `t` が現在時刻から 5 分以上ずれているときも、リプレイ攻撃を防ぐため、拒否する。

Python での例です。

```python
import hashlib
import hmac
import time

def verify(raw_body: bytes, header: str, secret: str) -> bool:
    parts = dict(item.split("=", 1) for item in header.split(","))
    t, v1 = parts["t"], parts["v1"]
    if abs(time.time() - int(t)) > 300:
        return False
    signed = t.encode() + b"." + raw_body
    expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, v1)
```

### 8.4 受信と再送

受け側のサーバーは、10 秒以内に 2xx を返してください。2xx が返らないと、Kakeru は次の間隔で再送します。再送は最大 7 回です。

| 回 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| 間隔 | 1 分 | 5 分 | 30 分 | 2 時間 | 6 時間 | 12 時間 | 24 時間 |

7 回の再送がすべて失敗すると、その Webhook は自動で無効になり、管理者にメールが届きます。

- イベントの順序は保証されません。
- 同じイベントが重複して届くことがあります。イベントの `id` で重複を取り除いてください。
- 順序が前後しても最新の状態を扱えるように、`data.object` をそのまま使わず、`GET` で対象を取り直すと確実です。

## 9. SDK とツール

| 種類 | 名前 | 要件 |
|---|---|---|
| 公式 SDK（Node.js） | `@kakeru/node` | Node.js 18 以上 |
| 公式 SDK（Python） | `kakeru` | Python 3.9 以上 |
| CLI | `@kakeru/cli`（`npm i -g @kakeru/cli` で導入） | |

上記以外の言語では、この API を REST で直接呼び出します。CLI の `kakeru listen` を使うと、サンドボックスの Webhook をローカルのサーバーに転送できます。

```bash
kakeru listen --forward-to localhost:3000/webhooks
```
