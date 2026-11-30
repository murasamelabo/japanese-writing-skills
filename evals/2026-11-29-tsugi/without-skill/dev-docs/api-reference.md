# Tsugi API リファレンス（v1）

Tsugi Labs

Tsugi API v1 の全エンドポイントのリファレンスです。使い方は [開発者ガイド](developer-guide.md) にあります。

## 目次

- [共通事項](#共通事項)
- エンドポイント
  - [POST /endpoints](#post-endpoints)
  - [GET /endpoints](#get-endpoints)
  - [GET /endpoints/{id}](#get-endpointsid)
  - [PATCH /endpoints/{id}](#patch-endpointsid)
  - [DELETE /endpoints/{id}](#delete-endpointsid)
  - [POST /endpoints/{id}/rotate-secret](#post-endpointsidrotate-secret)
- イベント
  - [POST /events](#post-events)
- 配信
  - [GET /deliveries](#get-deliveries)
  - [GET /deliveries/{id}](#get-deliveriesid)
  - [POST /deliveries/{id}/replay](#post-deliveriesidreplay)
- [Tsugi が送る Webhook](#tsugi-が送る-webhook)
- [エラー](#エラー)

## 共通事項

### ベース URL

| 環境 | ベース URL |
|---|---|
| 本番 | `https://api.tsugi.example/v1` |
| サンドボックス | `https://sandbox.api.tsugi.example/v1` |

以降のパスは、ベース URL からの相対です。サンドボックスのデータは、毎日 0:00（UTC）にすべて消えます。

### 認証

```
Authorization: Bearer <API キー>
```

API キーは管理画面で作ります。本番用は `tsk_live_`、サンドボックス用は `tsk_test_` で始まります。

| スコープ | 使える操作 |
|---|---|
| `endpoints:read` | エンドポイントの取得・一覧 |
| `endpoints:write` | エンドポイントの作成・更新・削除、シークレットの更新 |
| `events:write` | イベントの送信 |
| `deliveries:read` | 配信の取得・一覧 |
| `deliveries:write` | 配信の再送 |

### レート制限

| 環境 | 上限 |
|---|---|
| 本番 | API キーごとに 100 リクエスト／秒 |
| サンドボックス | API キーごとに 10 リクエスト／秒 |

レスポンスのヘッダー：

| ヘッダー | 内容 |
|---|---|
| `X-RateLimit-Limit` | 上限 |
| `X-RateLimit-Remaining` | 残り |

上限を超えると、429 `rate_limited` が返り、`Retry-After`（秒）が付きます。

### 日時

日時は ISO 8601 で、UTC です（例：`2026-11-29T03:00:00Z`）。

### ページ送り

一覧のエンドポイントは、次のクエリでページを送ります。

| クエリ | 型 | 説明 |
|---|---|---|
| `limit` | 整数 | 1 ページの件数。1〜100、既定 20 |
| `starting_after` | 文字列 | 前のページの最後の ID。これより後ろの項目を返す |

レスポンスは `{"data": [...], "has_more": true}` の形式です。`has_more` が `true` のあいだ、`data` の最後の項目の ID を `starting_after` に指定して、次のページを取ります。

### ID

| 接頭辞 | リソース |
|---|---|
| `ep_` | エンドポイント |
| `evt_` | イベント |
| `dlv_` | 配信 |

### 保持期間

イベントと配信の記録は、30 日間保持されます。

### エラー

エラーの形式と一覧は、[エラー](#エラー)にあります。

---

## エンドポイント

### エンドポイントのオブジェクト

| 項目 | 型 | 説明 |
|---|---|---|
| `id` | 文字列 | エンドポイントの ID（`ep_`） |
| `url` | 文字列 | 配信先の URL |
| `event_types` | 文字列の配列 | 購読するイベントの種類。`"*"` はすべて |
| `description` | 文字列 | 説明 |
| `disabled` | 真偽値 | `true` のとき、配信の対象にならない |
| `created_at` | 文字列 | 作成日時 |
| `secret` | 文字列 | 署名用のシークレット（`whsec_`）。**作成時のレスポンスにだけ含まれる** |

```json
{
  "id": "ep_01HZX3K9",
  "url": "https://partner.example.com/webhooks/tsugi",
  "event_types": ["reservation.confirmed", "reservation.cancelled"],
  "description": "提携先 A",
  "disabled": false,
  "created_at": "2026-11-29T03:00:00Z",
  "secret": "whsec_9f2c..."
}
```

### POST /endpoints

エンドポイントを作ります。

- スコープ：`endpoints:write`

**リクエスト本文（JSON）**

| 項目 | 型 | 必須 | 説明 |
|---|---|---|---|
| `url` | 文字列 | 必須 | 配信先の URL。`https` のみ。`localhost` と私的な IP アドレスは使えない |
| `event_types` | 文字列の配列 | 必須 | 購読するイベントの種類。最大 50 個。`"*"` ですべて |
| `description` | 文字列 | 任意 | 説明。最大 200 文字 |

**レスポンス**：201。エンドポイントのオブジェクト。`secret` が含まれるのは、このレスポンスだけです。

**例**

```bash
curl -X POST "https://sandbox.api.tsugi.example/v1/endpoints" \
  -H "Authorization: Bearer $TSUGI_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://partner.example.com/webhooks/tsugi",
    "event_types": ["reservation.confirmed", "reservation.cancelled"],
    "description": "提携先 A"
  }'
```

```js
const res = await fetch("https://sandbox.api.tsugi.example/v1/endpoints", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${process.env.TSUGI_API_KEY}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    url: "https://partner.example.com/webhooks/tsugi",
    event_types: ["reservation.confirmed", "reservation.cancelled"],
    description: "提携先 A",
  }),
});
const endpoint = await res.json();
```

**エラー**：400 `invalid_request`（`url` や `event_types` の誤り）、401、403、429、500

### GET /endpoints

エンドポイントの一覧を返します。

- スコープ：`endpoints:read`

**クエリ**

| クエリ | 型 | 説明 |
|---|---|---|
| `limit` | 整数 | 1〜100、既定 20 |
| `starting_after` | 文字列 | 前のページの最後の ID |

**レスポンス**：200。`secret` は含まれません。

```json
{
  "data": [
    {
      "id": "ep_01HZX3K9",
      "url": "https://partner.example.com/webhooks/tsugi",
      "event_types": ["reservation.confirmed", "reservation.cancelled"],
      "description": "提携先 A",
      "disabled": false,
      "created_at": "2026-11-29T03:00:00Z"
    }
  ],
  "has_more": false
}
```

**例**

```bash
curl "https://sandbox.api.tsugi.example/v1/endpoints?limit=20" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

```js
const res = await fetch("https://sandbox.api.tsugi.example/v1/endpoints?limit=20", {
  headers: { Authorization: `Bearer ${process.env.TSUGI_API_KEY}` },
});
const { data, has_more } = await res.json();
```

**エラー**：400 `invalid_request`、401、403、429、500

### GET /endpoints/{id}

エンドポイントを 1 件返します。

- スコープ：`endpoints:read`

**レスポンス**：200。エンドポイントのオブジェクト。`secret` は含まれません。

**例**

```bash
curl "https://sandbox.api.tsugi.example/v1/endpoints/ep_01HZX3K9" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

**エラー**：401、403、404 `not_found`、429、500

### PATCH /endpoints/{id}

エンドポイントを更新します。送った項目だけが変わります。

- スコープ：`endpoints:write`

**リクエスト本文（JSON）**

| 項目 | 型 | 説明 |
|---|---|---|
| `url` | 文字列 | 配信先の URL。条件は作成時と同じ |
| `event_types` | 文字列の配列 | 購読するイベントの種類 |
| `description` | 文字列 | 説明 |
| `disabled` | 真偽値 | `true` で無効、`false` で有効にする |

**レスポンス**：200。エンドポイントのオブジェクト（`secret` は含まれません）

無効になったエンドポイント（410 を返した場合や、5 日間続けて失敗した場合）を戻すときは、`disabled` に `false` を指定します。

**例**

```bash
curl -X PATCH "https://sandbox.api.tsugi.example/v1/endpoints/ep_01HZX3K9" \
  -H "Authorization: Bearer $TSUGI_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{ "disabled": false }'
```

```js
await fetch("https://sandbox.api.tsugi.example/v1/endpoints/ep_01HZX3K9", {
  method: "PATCH",
  headers: {
    Authorization: `Bearer ${process.env.TSUGI_API_KEY}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify({ disabled: false }),
});
```

**エラー**：400 `invalid_request`、401、403、404 `not_found`、429、500

### DELETE /endpoints/{id}

エンドポイントを削除します。

- スコープ：`endpoints:write`

**レスポンス**：204（本文なし）

**例**

```bash
curl -X DELETE "https://sandbox.api.tsugi.example/v1/endpoints/ep_01HZX3K9" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

**エラー**：401、403、404 `not_found`、429、500

### POST /endpoints/{id}/rotate-secret

エンドポイントのシークレットを更新します。

- スコープ：`endpoints:write`

**レスポンス**：200

```json
{ "secret": "whsec_..." }
```

`secret` は、新しいシークレットです。このレスポンスのほかに、取得する方法はありません。

古いシークレットは、更新から 24 時間は有効です。そのあいだの配信には、新旧両方のシークレットで作った署名が付きます（[Tsugi が送る Webhook](#署名)）。手順は、[開発者ガイド](developer-guide.md#6-ガイドシークレットを更新する)にあります。

**例**

```bash
curl -X POST "https://sandbox.api.tsugi.example/v1/endpoints/ep_01HZX3K9/rotate-secret" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

```js
const res = await fetch(
  "https://sandbox.api.tsugi.example/v1/endpoints/ep_01HZX3K9/rotate-secret",
  { method: "POST", headers: { Authorization: `Bearer ${process.env.TSUGI_API_KEY}` } }
);
const { secret } = await res.json();
```

**エラー**：401、403、404 `not_found`、429、500

---

## イベント

### イベントのオブジェクト

| 項目 | 型 | 説明 |
|---|---|---|
| `id` | 文字列 | イベントの ID（`evt_`） |
| `type` | 文字列 | イベントの種類 |
| `data` | オブジェクト | イベントの中身 |
| `created_at` | 文字列 | 受け付けた日時 |

```json
{
  "id": "evt_01HZX4AB",
  "type": "reservation.confirmed",
  "data": { "reservation_id": "R-20261129-0001", "version": 1 },
  "created_at": "2026-11-29T03:01:00Z"
}
```

### POST /events

イベントを送ります。受け付けたイベントは、`event_types` が一致するすべての有効なエンドポイントに配信されます。

- スコープ：`events:write`

**ヘッダー**

| ヘッダー | 必須 | 説明 |
|---|---|---|
| `Idempotency-Key` | 任意 | 同じキーは 24 時間保持される。同じキーで同じ本文を送ると、最初のイベントを返す（200）。同じキーで違う本文を送ると、409 `idempotency_conflict` |

**リクエスト本文（JSON）**

| 項目 | 型 | 必須 | 説明 |
|---|---|---|---|
| `type` | 文字列 | 必須 | イベントの種類。英小文字・数字・ドットで、最大 64 文字（例：`reservation.confirmed`） |
| `data` | オブジェクト | 必須 | イベントの中身。最大 256 KB |

**レスポンス**

| ステータス | 意味 |
|---|---|
| 202 | 新しく受け付けた。イベントのオブジェクトを返す |
| 200 | 同じ `Idempotency-Key` で同じ本文を送った。最初のイベントを返す |

**例**

```bash
curl -X POST "https://sandbox.api.tsugi.example/v1/events" \
  -H "Authorization: Bearer $TSUGI_API_KEY" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: reservation-R-20261129-0001-v1" \
  -d '{
    "type": "reservation.confirmed",
    "data": { "reservation_id": "R-20261129-0001", "version": 1 }
  }'
```

```js
const res = await fetch("https://sandbox.api.tsugi.example/v1/events", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${process.env.TSUGI_API_KEY}`,
    "Content-Type": "application/json",
    "Idempotency-Key": "reservation-R-20261129-0001-v1",
  },
  body: JSON.stringify({
    type: "reservation.confirmed",
    data: { reservation_id: "R-20261129-0001", version: 1 },
  }),
});
const event = await res.json();
```

**エラー**：400 `invalid_request`、401、403、409 `idempotency_conflict`、413 `payload_too_large`、429、500

---

## 配信

### 配信のオブジェクト

| 項目 | 型 | 説明 |
|---|---|---|
| `id` | 文字列 | 配信の ID（`dlv_`） |
| `event_id` | 文字列 | イベントの ID |
| `endpoint_id` | 文字列 | エンドポイントの ID |
| `status` | 文字列 | 配信の状態 |
| `attempts` | オブジェクトの配列 | 試行の記録 |
| `next_attempt_at` | 文字列 | 次の試行の予定日時（`retrying` のとき） |

`status` の値：

| 値 | 意味 |
|---|---|
| `pending` | まだ試行していない |
| `retrying` | 失敗して、再試行を待っている |
| `succeeded` | 成功した |
| `failed` | 最大 8 回の再試行がすべて失敗した |

`attempts` の各項目：

| 項目 | 型 | 説明 |
|---|---|---|
| `attempted_at` | 文字列 | 試行した日時 |
| `response_status` | 整数または `null` | エンドポイントが返した HTTP のステータス。レスポンスがなければ `null` |
| `duration_ms` | 整数 | かかった時間（ミリ秒） |
| `error` | 文字列または `null` | `timeout`、`connection_error`、`tls_error`、`null` |

```json
{
  "id": "dlv_01HZX4CD",
  "event_id": "evt_01HZX4AB",
  "endpoint_id": "ep_01HZX3K9",
  "status": "retrying",
  "attempts": [
    { "attempted_at": "2026-11-29T03:01:01Z", "response_status": 503, "duration_ms": 212, "error": null },
    { "attempted_at": "2026-11-29T03:01:31Z", "response_status": null, "duration_ms": 10000, "error": "timeout" }
  ],
  "next_attempt_at": "2026-11-29T03:03:31Z"
}
```

### GET /deliveries

配信の一覧を返します。

- スコープ：`deliveries:read`

**クエリ**

| クエリ | 型 | 説明 |
|---|---|---|
| `event_id` | 文字列 | このイベントの配信に絞る |
| `endpoint_id` | 文字列 | このエンドポイントへの配信に絞る |
| `status` | 文字列 | `pending`、`retrying`、`succeeded`、`failed` のどれか |
| `limit` | 整数 | 1〜100、既定 20 |
| `starting_after` | 文字列 | 前のページの最後の ID |

**レスポンス**：200

```json
{
  "data": [ { "id": "dlv_01HZX4CD", "...": "..." } ],
  "has_more": false
}
```

`data` の各項目は、配信のオブジェクトです。

**例**

```bash
curl "https://sandbox.api.tsugi.example/v1/deliveries?endpoint_id=ep_01HZX3K9&status=failed" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

```js
const url = new URL("https://sandbox.api.tsugi.example/v1/deliveries");
url.searchParams.set("endpoint_id", "ep_01HZX3K9");
url.searchParams.set("status", "failed");
const res = await fetch(url, {
  headers: { Authorization: `Bearer ${process.env.TSUGI_API_KEY}` },
});
const { data, has_more } = await res.json();
```

**エラー**：400 `invalid_request`、401、403、429、500

### GET /deliveries/{id}

配信を 1 件返します。

- スコープ：`deliveries:read`

**レスポンス**：200。配信のオブジェクト

**例**

```bash
curl "https://sandbox.api.tsugi.example/v1/deliveries/dlv_01HZX4CD" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

**エラー**：401、403、404 `not_found`、429、500

### POST /deliveries/{id}/replay

配信を再送します。`succeeded` と `failed` の配信を再送できます。

- スコープ：`deliveries:write`

新しい配信を作り、202 で、そのオブジェクトを返します。**再送でも、Webhook の `Tsugi-Id` は、元のイベントの ID のままです。** 受け取る側が `Tsugi-Id` で重複を除いている場合は、その影響を受けます（[開発者ガイド](developer-guide.md#再送)）。

**例**

```bash
curl -X POST "https://sandbox.api.tsugi.example/v1/deliveries/dlv_01HZX4CD/replay" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

```js
const res = await fetch(
  "https://sandbox.api.tsugi.example/v1/deliveries/dlv_01HZX4CD/replay",
  { method: "POST", headers: { Authorization: `Bearer ${process.env.TSUGI_API_KEY}` } }
);
const delivery = await res.json();
```

**エラー**：401、403、404 `not_found`、429、500

---

## Tsugi が送る Webhook

ここは、Tsugi が、登録されたエンドポイントに送るリクエストの仕様です。受け取る側の実装に使います。

### リクエスト

エンドポイントの URL に、`POST` で、イベントのオブジェクトを JSON で送ります。

| ヘッダー | 内容 |
|---|---|
| `Tsugi-Id` | イベントの ID |
| `Tsugi-Timestamp` | 送った時刻（UNIX 時間、秒） |
| `Tsugi-Signature` | 署名。`v1=<署名>` の形式 |
| `Content-Type` | `application/json` |

### 受け取る側の応答と、Tsugi の動き

| 受け取る側の応答 | Tsugi の動き |
|---|---|
| 10 秒以内に 2xx | 成功 |
| タイムアウト、接続の失敗、2xx 以外 | 失敗。再試行する |
| 3xx | リダイレクトは追わず、失敗 |
| 410 | 再試行せず、エンドポイントを無効（`disabled: true`）にする |

### 署名

`Tsugi-Signature` は、次のように作られます。

1. `<Tsugi-Timestamp の値>.<受け取った本文のバイト列そのまま>` を作る。
2. エンドポイントのシークレットを鍵に、HMAC-SHA256 を計算する。
3. 16 進数の小文字にして、`v1=` を前に付ける。

シークレットの更新から 24 時間は、`v1=<新しい署名>,v1=<古い署名>` のように、署名が 2 つ付きます。どちらかが一致すれば、正しい配信です。

検証では、次のことを勧めます。

- 比較には、時間が一定の比較（定数時間比較）を使う。
- `Tsugi-Timestamp` が、現在時刻から 5 分以内かを確かめる（SDK の既定も 5 分）。

### 再試行

失敗したら、最大 8 回再試行します。

| 再試行 | 前の試行からの間隔 |
|---|---|
| 1 回目 | 30 秒 |
| 2 回目 | 2 分 |
| 3 回目 | 10 分 |
| 4 回目 | 30 分 |
| 5 回目 | 1 時間 |
| 6 回目 | 3 時間 |
| 7 回目 | 6 時間 |
| 8 回目 | 12 時間 |

初回から最後の再試行まで、約 22 時間 42 分です。8 回とも失敗すると、配信は `failed` になります。

同じエンドポイントへの配信が、5 日間続けてすべて失敗すると、そのエンドポイントを無効にし、アカウントの管理者にメールで知らせます。

### 届く回数と順序

- 少なくとも 1 回届けます（at-least-once）。同じイベントが 2 回以上届くことがあるので、受け取る側は `Tsugi-Id` で重複を除きます。
- 届く順序は保証しません。

### SDK の署名検証

| 言語 | 関数 |
|---|---|
| Node.js（`@tsugi/node` 2.3、Node.js 18 以降） | `verifyWebhook(rawBody, headers, secret, { toleranceSec: 300 })` |
| Python（`tsugi` 2.3、Python 3.9 以降） | `verify_webhook(raw_body, headers, secret, tolerance_sec=300)` |

どちらも、一致しないときは例外を投げます。

---

## エラー

エラーのレスポンスの形式：

```json
{
  "error": {
    "code": "invalid_request",
    "message": "...",
    "param": "event_types"
  }
}
```

| 項目 | 説明 |
|---|---|
| `code` | エラーの種類。プログラムでは、この値で分岐する |
| `message` | 説明 |
| `param` | 原因の項目。該当するときだけ入る |

| HTTP | code | 意味 | 再試行してよいか |
|---|---|---|---|
| 400 | `invalid_request` | パラメーターの誤り | いいえ（直してから送る） |
| 401 | `unauthorized` | API キーがない、または無効 | いいえ |
| 403 | `forbidden` | スコープが足りない | いいえ |
| 404 | `not_found` | ID のリソースがない | いいえ |
| 409 | `idempotency_conflict` | 同じ `Idempotency-Key` で違う本文 | いいえ |
| 413 | `payload_too_large` | `data` が 256 KB を超える | いいえ |
| 429 | `rate_limited` | レート制限を超えた。`Retry-After`（秒）が付く | はい（`Retry-After` の後） |
| 500 | `internal_error` | Tsugi 側の問題 | はい（間隔を空けて） |

各エンドポイントの「エラー」の欄は、そのエンドポイントで起こりうるものを挙げています。
