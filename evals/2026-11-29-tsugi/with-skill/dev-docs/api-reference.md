# Tsugi API リファレンス

- 対象：Tsugi API v1
- 時点：2026 年 11 月
- 組み立て方と判断の基準：[開発者ガイド](developer-guide.md)

## 1. 共通の決まり

### 1.1 環境とベース URL

| 環境 | ベース URL | レート制限 | 備考 |
|---|---|---|---|
| 本番 | `https://api.tsugi.example/v1` | API キーごとに 100 リクエスト／秒 | なし |
| サンドボックス | `https://sandbox.api.tsugi.example/v1` | API キーごとに 10 リクエスト／秒 | データは毎日 0:00（UTC）にすべて消える |

レスポンスの `X-RateLimit-Limit` と `X-RateLimit-Remaining` ヘッダーに、レート制限の値が入ります。制限を超えると、429 `rate_limited` が返ります。

### 1.2 認証とスコープ

すべてのリクエストに、`Authorization: Bearer <API キー>` ヘッダーを付けてください。API キーは管理画面で作ります。本番用は `tsk_live_`、サンドボックス用は `tsk_test_` で始まります。

このリファレンスの curl の例は、本番のベース URL を使います。`$TSUGI_API_KEY` には、使う環境（本番、サンドボックス）のベース URL と接頭辞が合う API キーを入れてください。

API キーにはスコープを付けます。スコープが足りない操作は、403 `forbidden` になります。

| スコープ | 使える操作 |
|---|---|
| `endpoints:read` | エンドポイントの取得・一覧 |
| `endpoints:write` | エンドポイントの作成・更新・削除、シークレットの更新 |
| `events:write` | イベントの送信 |
| `deliveries:read` | 配信の取得・一覧 |
| `deliveries:write` | 配信の再送 |

### 1.3 リクエストとレスポンスの形式

- リクエスト本文は JSON です。
- 日時は ISO 8601 の UTC です（例：`2026-11-29T03:00:00Z`）。
- ID は、リソースごとの接頭辞で始まります。

| リソース | ID の接頭辞 | 例 |
|---|---|---|
| エンドポイント | `ep_` | `ep_01HZX3K9` |
| イベント | `evt_` | `evt_01HZX4AB` |
| 配信 | `dlv_` | `dlv_01HZX4CD` |

### 1.4 ページの分け方

一覧の API（`GET /endpoints`、`GET /deliveries`）は、`limit` と `starting_after` で分けて返します。`starting_after` には、前のページの最後の ID を渡してください。

```json
{ "data": [ ... ], "has_more": true }
```

`has_more` が `true` の間、次のページがあります。

### 1.5 エラー

エラーは、次の形で返ります。`param` は、該当するときだけ含まれます。

```json
{ "error": { "code": "invalid_request", "message": "...", "param": "url" } }
```

| HTTP | `code` | 意味 | 再試行してよいか |
|---|---|---|---|
| 400 | `invalid_request` | パラメーターの誤り | いいえ（直してから送る） |
| 401 | `unauthorized` | API キーがない、または無効 | いいえ |
| 403 | `forbidden` | スコープが足りない | いいえ |
| 404 | `not_found` | ID のリソースがない | いいえ |
| 409 | `idempotency_conflict` | 同じ `Idempotency-Key` で違う本文 | いいえ |
| 413 | `payload_too_large` | `data` が 256 KB を超える | いいえ |
| 429 | `rate_limited` | レート制限を超えた。`Retry-After`（秒）が付く | はい（`Retry-After` の後） |
| 500 | `internal_error` | Tsugi 側の問題 | はい（間隔を空けて） |

401、403、429、500 は、認証、スコープ、レート制限、Tsugi 側の問題に当たるので、どの操作でも起こりえます。各操作の「エラー」には、それ以外の、その操作で起こるエラーだけを載せています。再試行の判断と対処は、[開発者ガイドのエラーの扱い](developer-guide.md#33-エラーの扱い)にあります。

### 1.6 保持期間

イベントと配信の記録は、30 日間保持されます。

## 2. オブジェクト

### 2.1 エンドポイント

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

| フィールド | 型 | 説明 |
|---|---|---|
| `id` | 文字列 | `ep_` で始まる ID |
| `url` | 文字列 | 配信先の URL |
| `event_types` | 文字列の配列 | 購読するイベントの種類。`"*"` ですべて |
| `description` | 文字列 | 説明 |
| `disabled` | 真偽値 | `true` のとき、無効。無効のエンドポイントには配信されない。受け取り側が 410 を返したときと、5 日間続けて配信に失敗したときに、Tsugi が自動で無効にする（[開発者ガイドの再試行と重複・順序](developer-guide.md#32-再試行と重複順序)）。`PATCH` で `false` にすると有効に戻る |
| `created_at` | 文字列 | 作成日時 |
| `secret` | 文字列 | 署名用のシークレット（`whsec_` で始まる）。作成時のレスポンスにだけ含まれる |

### 2.2 イベント

```json
{
  "id": "evt_01HZX4AB",
  "type": "reservation.confirmed",
  "data": { "reservation_id": "R-20261129-0001", "version": 1 },
  "created_at": "2026-11-29T03:01:00Z"
}
```

| フィールド | 型 | 説明 |
|---|---|---|
| `id` | 文字列 | `evt_` で始まる ID |
| `type` | 文字列 | イベントの種類 |
| `data` | オブジェクト | イベントの中身 |
| `created_at` | 文字列 | 作成日時 |

### 2.3 配信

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

| フィールド | 型 | 説明 |
|---|---|---|
| `id` | 文字列 | `dlv_` で始まる ID |
| `event_id` | 文字列 | 届けるイベントの ID |
| `endpoint_id` | 文字列 | 届け先のエンドポイントの ID |
| `status` | 文字列 | `pending`、`retrying`、`succeeded`、`failed` のいずれか |
| `attempts` | 配列 | 試行（attempt）の記録 |
| `next_attempt_at` | 文字列 | 次の試行の日時 |

`status` が `succeeded` になるのは、エンドポイントが 10 秒以内に 2xx を返したときです。8 回の再試行がすべて失敗すると、`failed` になります。`retrying` の配信は、次の試行を待っています。

試行（`attempts` の要素）のフィールドは、次のとおりです。

| フィールド | 型 | 説明 |
|---|---|---|
| `attempted_at` | 文字列 | 試行の日時 |
| `response_status` | 整数または `null` | エンドポイントが返した HTTP ステータス。応答がないとき `null` |
| `duration_ms` | 整数 | 試行にかかった時間（ミリ秒） |
| `error` | 文字列または `null` | `timeout`、`connection_error`、`tls_error`、`null` のいずれか |

## 3. エンドポイント

### 3.1 POST /endpoints

エンドポイントを作ります。

- スコープ：`endpoints:write`

| パラメーター | 型 | 必須 | 説明 |
|---|---|---|---|
| `url` | 文字列 | はい | 配信先の URL。`https` に限る。`localhost` と私的な IP アドレスは使えない |
| `event_types` | 文字列の配列 | はい | 購読するイベントの種類。最大 50 個。`"*"` ですべて |
| `description` | 文字列 | いいえ | 説明。最大 200 文字 |

リクエストの例：

```bash
curl -X POST "https://api.tsugi.example/v1/endpoints" \
  -H "Authorization: Bearer $TSUGI_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://partner.example.com/webhooks/tsugi", "event_types": ["reservation.confirmed", "reservation.cancelled"], "description": "提携先 A"}'
```

レスポンス：201。[エンドポイントのオブジェクト](#21-エンドポイント)。オブジェクトの `secret` は、このレスポンスにだけ含まれます。保存し損ねたときは、[`rotate-secret`](#36-post-endpointsidrotate-secret) で新しいものを得られます。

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

エラー：400 `invalid_request`（パラメーターの誤り）。

### 3.2 GET /endpoints

エンドポイントの一覧を返します。

- スコープ：`endpoints:read`

| パラメーター | 型 | 必須 | 説明 |
|---|---|---|---|
| `limit` | 整数 | いいえ | 1 ページの件数。1〜100、既定は 20 |
| `starting_after` | 文字列 | いいえ | 前のページの最後の ID |

リクエストの例：

```bash
curl "https://api.tsugi.example/v1/endpoints?limit=20" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

レスポンス：200。`secret` は含まれません。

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

エラー：400 `invalid_request`（パラメーターの誤り）。

### 3.3 GET /endpoints/{id}

エンドポイントを 1 件返します。

- スコープ：`endpoints:read`

| パラメーター | 型 | 必須 | 説明 |
|---|---|---|---|
| `id`（パス） | 文字列 | はい | エンドポイントの ID |

リクエストの例：

```bash
curl "https://api.tsugi.example/v1/endpoints/ep_01HZX3K9" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

レスポンス：200。[エンドポイントのオブジェクト](#21-エンドポイント)。`secret` は含まれません。

```json
{
  "id": "ep_01HZX3K9",
  "url": "https://partner.example.com/webhooks/tsugi",
  "event_types": ["reservation.confirmed", "reservation.cancelled"],
  "description": "提携先 A",
  "disabled": false,
  "created_at": "2026-11-29T03:00:00Z"
}
```

エラー：404 `not_found`（ID のエンドポイントがない）。

### 3.4 PATCH /endpoints/{id}

エンドポイントを更新します。

- スコープ：`endpoints:write`

| パラメーター | 型 | 必須 | 説明 |
|---|---|---|---|
| `id`（パス） | 文字列 | はい | エンドポイントの ID |
| `url` | 文字列 | いいえ | 配信先の URL |
| `event_types` | 文字列の配列 | いいえ | 購読するイベントの種類 |
| `description` | 文字列 | いいえ | 説明 |
| `disabled` | 真偽値 | いいえ | `true` で無効、`false` で有効 |

リクエストの例（無効になったエンドポイントを有効に戻す）：

```bash
curl -X PATCH "https://api.tsugi.example/v1/endpoints/ep_01HZX3K9" \
  -H "Authorization: Bearer $TSUGI_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"disabled": false}'
```

レスポンス：200。更新後の[エンドポイントのオブジェクト](#21-エンドポイント)。オブジェクトの `secret` は、作成時のレスポンスにだけ含まれます。

```json
{
  "id": "ep_01HZX3K9",
  "url": "https://partner.example.com/webhooks/tsugi",
  "event_types": ["reservation.confirmed", "reservation.cancelled"],
  "description": "提携先 A",
  "disabled": false,
  "created_at": "2026-11-29T03:00:00Z"
}
```

エラー：400 `invalid_request`（パラメーターの誤り）、404 `not_found`（ID のエンドポイントがない）。

### 3.5 DELETE /endpoints/{id}

エンドポイントを削除します。

- スコープ：`endpoints:write`

| パラメーター | 型 | 必須 | 説明 |
|---|---|---|---|
| `id`（パス） | 文字列 | はい | エンドポイントの ID |

リクエストの例：

```bash
curl -X DELETE "https://api.tsugi.example/v1/endpoints/ep_01HZX3K9" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

レスポンス：204。本文はありません。

エラー：404 `not_found`（ID のエンドポイントがない）。

### 3.6 POST /endpoints/{id}/rotate-secret

エンドポイントのシークレットを更新し、新しいシークレットを返します。古いシークレットは、更新から 24 時間は有効です。その間の配信には、新旧両方のシークレットで作った署名が付きます（[署名の検証](developer-guide.md#31-署名の検証)）。入れ替えの手順は、[開発者ガイドのシークレットの更新](developer-guide.md#34-シークレットの更新)にあります。

- スコープ：`endpoints:write`

| パラメーター | 型 | 必須 | 説明 |
|---|---|---|---|
| `id`（パス） | 文字列 | はい | エンドポイントの ID |

リクエストの例：

```bash
curl -X POST "https://api.tsugi.example/v1/endpoints/ep_01HZX3K9/rotate-secret" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

レスポンス：200。新しいシークレットです。

```json
{ "secret": "whsec_..." }
```

エラー：404 `not_found`（ID のエンドポイントがない）。

## 4. イベント

### 4.1 POST /events

イベントを送ります。Tsugi は、受け付けたイベントを、`event_types` が一致するすべての有効なエンドポイントに配信します。

- スコープ：`events:write`

| パラメーター | 型 | 必須 | 説明 |
|---|---|---|---|
| `type` | 文字列 | はい | イベントの種類。英小文字、数字、ドットで、最大 64 文字（例：`reservation.confirmed`） |
| `data` | オブジェクト | はい | イベントの中身。最大 256 KB |
| `Idempotency-Key`（ヘッダー） | 文字列 | いいえ | 同じキーを 24 時間保持する |

`Idempotency-Key` を付けたときの動きは、次のとおりです。

| リクエスト | レスポンス |
|---|---|
| 新しいキー | 202。イベントを新しく受け付ける |
| 同じキーで、同じ本文 | 200。最初のイベントを返す |
| 同じキーで、違う本文 | 409 `idempotency_conflict` |

リクエストの例：

```bash
curl -X POST "https://api.tsugi.example/v1/events" \
  -H "Authorization: Bearer $TSUGI_API_KEY" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: reservation-R-20261129-0001-v1" \
  -d '{"type": "reservation.confirmed", "data": {"reservation_id": "R-20261129-0001", "version": 1}}'
```

レスポンス：202。[イベントのオブジェクト](#22-イベント)。

```json
{
  "id": "evt_01HZX4AB",
  "type": "reservation.confirmed",
  "data": { "reservation_id": "R-20261129-0001", "version": 1 },
  "created_at": "2026-11-29T03:01:00Z"
}
```

エラー：400 `invalid_request`（パラメーターの誤り）、409 `idempotency_conflict`（同じ `Idempotency-Key` で違う本文）、413 `payload_too_large`（`data` が 256 KB を超える）。

## 5. 配信

### 5.1 GET /deliveries

配信の一覧を返します。

- スコープ：`deliveries:read`

| パラメーター | 型 | 必須 | 説明 |
|---|---|---|---|
| `event_id` | 文字列 | いいえ | このイベントの配信に絞る |
| `endpoint_id` | 文字列 | いいえ | このエンドポイントへの配信に絞る |
| `status` | 文字列 | いいえ | `pending`、`retrying`、`succeeded`、`failed` のいずれか |
| `limit` | 整数 | いいえ | 1 ページの件数 |
| `starting_after` | 文字列 | いいえ | 前のページの最後の ID |

リクエストの例：

```bash
curl "https://api.tsugi.example/v1/deliveries?event_id=evt_01HZX4AB&status=retrying" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

レスポンス：200。

```json
{
  "data": [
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
  ],
  "has_more": false
}
```

エラー：400 `invalid_request`（パラメーターの誤り）。

### 5.2 GET /deliveries/{id}

配信を 1 件返します。

- スコープ：`deliveries:read`

| パラメーター | 型 | 必須 | 説明 |
|---|---|---|---|
| `id`（パス） | 文字列 | はい | 配信の ID |

リクエストの例：

```bash
curl "https://api.tsugi.example/v1/deliveries/dlv_01HZX4CD" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

レスポンス：200。[配信のオブジェクト](#23-配信)。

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

エラー：404 `not_found`（ID の配信がない）。

### 5.3 POST /deliveries/{id}/replay

配信を再送します。`succeeded` と `failed` の配信を再送できます。Tsugi は、新しい配信を作り、202 でそのオブジェクトを返します。再送でも、`Tsugi-Id` は元のイベントの ID のままです。

- スコープ：`deliveries:write`

| パラメーター | 型 | 必須 | 説明 |
|---|---|---|---|
| `id`（パス） | 文字列 | はい | 再送する配信の ID |

リクエストの例（`failed` の配信 `dlv_01HZX4GH` を再送する）：

```bash
curl -X POST "https://api.tsugi.example/v1/deliveries/dlv_01HZX4GH/replay" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

レスポンス：202。新しく作られた[配信のオブジェクト](#23-配信)（抜粋）。`id` は、再送した配信とは別の ID です。

```json
{
  "id": "dlv_01HZX5EF",
  "event_id": "evt_01HZX4AB"
}
```

エラー：404 `not_found`（ID の配信がない）。

## 6. Tsugi から届くリクエスト

Tsugi は、イベントを、エンドポイントの URL に `POST` で送ります。本文は、[イベントのオブジェクト](#22-イベント)の JSON です。

| ヘッダー | 値 |
|---|---|
| `Tsugi-Id` | イベントの ID |
| `Tsugi-Timestamp` | 送った時刻（UNIX 時間、秒） |
| `Tsugi-Signature` | 署名。`v1=<署名>` の形。シークレットの更新から 24 時間は、`v1=<新しい署名>,v1=<古い署名>` のように 2 つ付く |
| `Content-Type` | `application/json` |

署名の検証の手順は、[開発者ガイドの署名の検証](developer-guide.md#31-署名の検証)にあります。成功と失敗の判定、再試行の間隔、重複と順序は、[開発者ガイドの再試行と重複・順序](developer-guide.md#32-再試行と重複順序)にあります。
