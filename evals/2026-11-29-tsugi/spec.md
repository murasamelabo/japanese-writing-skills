# Tsugi API v1 仕様メモ（2026 年 11 月時点）

> 評価用の架空の製品です。Tsugi は、アプリが送ったイベントを、登録された受け取り先（エンドポイント）に HTTP で届ける Webhook 配信サービスです。実在の製品・会社とは関係ありません。

## 1. 概要

- 提供元：Tsugi Labs（架空）
- 使う人：イベントを送る側の開発者（アプリから Tsugi にイベントを送る）と、受け取る側の開発者（Tsugi からの配信を受けるエンドポイントを実装する）
- 主な概念
  - **エンドポイント**：配信先の URL。購読するイベントの種類と、署名用のシークレットを持つ。ID は `ep_` で始まる。
  - **イベント**：送る側が Tsugi に送るデータ。種類（type）と中身（data）を持つ。ID は `evt_` で始まる。
  - **配信**：1 つのイベントを 1 つのエンドポイントに届ける単位。試行（attempt）の記録を持つ。ID は `dlv_` で始まる。

## 2. 環境

| 環境 | ベース URL | レート制限 | 備考 |
|---|---|---|---|
| 本番 | `https://api.tsugi.example/v1` | API キーごとに 100 リクエスト／秒 | |
| サンドボックス | `https://sandbox.api.tsugi.example/v1` | API キーごとに 10 リクエスト／秒 | データは毎日 0:00（UTC）にすべて消える |

- レート制限のヘッダー：`X-RateLimit-Limit`、`X-RateLimit-Remaining`
- 日時は ISO 8601（UTC、例：`2026-11-29T03:00:00Z`）

## 3. 認証

- `Authorization: Bearer <API キー>`
- API キーは管理画面で作る。本番用は `tsk_live_`、サンドボックス用は `tsk_test_` で始まる。
- API キーにはスコープを付ける。

| スコープ | 使える操作 |
|---|---|
| `endpoints:read` | エンドポイントの取得・一覧 |
| `endpoints:write` | エンドポイントの作成・更新・削除・シークレットの更新 |
| `events:write` | イベントの送信 |
| `deliveries:read` | 配信の取得・一覧 |
| `deliveries:write` | 配信の再送 |

## 4. API

### 4.1 POST /endpoints（エンドポイントの作成）

- スコープ：`endpoints:write`
- リクエスト本文（JSON）
  - `url`（文字列、必須）：`https` のみ。`localhost` や私的な IP アドレスは不可
  - `event_types`（文字列の配列、必須）：購読するイベントの種類。最大 50 個。`"*"` ですべて
  - `description`（文字列、任意）：最大 200 文字
- レスポンス：201。エンドポイントのオブジェクト。`secret`（`whsec_` で始まる）は、作成時のレスポンスにだけ含まれる。

エンドポイントのオブジェクト：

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

### 4.2 GET /endpoints（エンドポイントの一覧）

- スコープ：`endpoints:read`
- クエリ：`limit`（1〜100、既定 20）、`starting_after`（前のページの最後の ID）
- レスポンス：200。`{"data": [エンドポイント...], "has_more": true}`。`secret` は含まない。

### 4.3 GET /endpoints/{id}

- スコープ：`endpoints:read`
- レスポンス：200。エンドポイントのオブジェクト（`secret` は含まない）

### 4.4 PATCH /endpoints/{id}

- スコープ：`endpoints:write`
- 変えられる項目：`url`、`event_types`、`description`、`disabled`（真偽値）
- レスポンス：200。エンドポイントのオブジェクト

### 4.5 DELETE /endpoints/{id}

- スコープ：`endpoints:write`
- レスポンス：204

### 4.6 POST /endpoints/{id}/rotate-secret（シークレットの更新）

- スコープ：`endpoints:write`
- レスポンス：200。`{"secret": "whsec_..."}`（新しいシークレット）
- 古いシークレットは、更新から 24 時間は有効。その間の配信には、新旧両方のシークレットで作った署名が付く（第 5.2 節）。

### 4.7 POST /events（イベントの送信）

- スコープ：`events:write`
- リクエスト本文（JSON）
  - `type`（文字列、必須）：英小文字・数字・ドットで、最大 64 文字（例：`reservation.confirmed`）
  - `data`（オブジェクト、必須）：最大 256 KB
- ヘッダー `Idempotency-Key`（任意）：同じキーは 24 時間保持する。同じキーで同じ本文を送ると、最初のイベントを返す（200）。同じキーで違う本文を送ると、409 `idempotency_conflict`。
- レスポンス：202（新しく受け付けた）。イベントのオブジェクト

```json
{
  "id": "evt_01HZX4AB",
  "type": "reservation.confirmed",
  "data": { "reservation_id": "R-20261129-0001", "version": 1 },
  "created_at": "2026-11-29T03:01:00Z"
}
```

- 受け付けたイベントは、`event_types` が一致するすべての有効なエンドポイントに配信する。

### 4.8 GET /deliveries（配信の一覧）

- スコープ：`deliveries:read`
- クエリ：`event_id`、`endpoint_id`、`status`（`pending`、`retrying`、`succeeded`、`failed`）、`limit`、`starting_after`
- レスポンス：200。`{"data": [配信...], "has_more": false}`

### 4.9 GET /deliveries/{id}

- スコープ：`deliveries:read`
- レスポンス：200。配信のオブジェクト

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

- `error`：`timeout`、`connection_error`、`tls_error`、`null`

### 4.10 POST /deliveries/{id}/replay（再送）

- スコープ：`deliveries:write`
- `succeeded` と `failed` の配信を再送できる。新しい配信を作り、202 でそのオブジェクトを返す。
- 再送でも、`Tsugi-Id` は元のイベントの ID のまま。

## 5. 配信

### 5.1 届け方

- エンドポイントの URL に `POST` で、イベントのオブジェクトを JSON で送る。
- ヘッダー
  - `Tsugi-Id`：イベントの ID
  - `Tsugi-Timestamp`：送った時刻（UNIX 時間、秒）
  - `Tsugi-Signature`：署名（第 5.2 節）
  - `Content-Type: application/json`
- 10 秒以内に 2xx を返すと成功。それ以外（タイムアウト、接続の失敗、2xx 以外）は失敗。
- 3xx を返しても、リダイレクトは追わず、失敗とする。
- 410 を返すと、再試行せず、そのエンドポイントを無効（`disabled: true`）にする。

### 5.2 署名

- `Tsugi-Signature: v1=<署名>`
- 署名は、`<Tsugi-Timestamp の値>.<受け取った本文のバイト列そのまま>` を、エンドポイントのシークレットを鍵にした HMAC-SHA256 で計算し、16 進数の小文字にしたもの。
- シークレットの更新から 24 時間は、`v1=<新しい署名>,v1=<古い署名>` のように 2 つ付く。どちらかが一致すればよい。
- 受け取る側は、`Tsugi-Timestamp` が現在時刻から 5 分以内かを確かめることを勧める（SDK の既定も 5 分）。
- 比べるときは、時間が一定の比較（定数時間比較）を使う。

### 5.3 再試行

- 失敗したら、最大 8 回再試行する。間隔は、30 秒、2 分、10 分、30 分、1 時間、3 時間、6 時間、12 時間（初回から最後の再試行まで約 22 時間 42 分）。
- 8 回とも失敗したら `failed`。
- 同じエンドポイントへの配信が、5 日間続けてすべて失敗すると、そのエンドポイントを無効にし、アカウントの管理者にメールで知らせる。

### 5.4 届く回数と順序

- 少なくとも 1 回届ける（at-least-once）。同じイベントが 2 回以上届くことがある。受け取る側は `Tsugi-Id` で重複を除く。
- 届く順序は保証しない。

## 6. エラー

- 形式：`{"error": {"code": "...", "message": "...", "param": "..."}}`（`param` は該当するときだけ）

| HTTP | code | 意味 | 再試行してよいか |
|---|---|---|---|
| 400 | `invalid_request` | パラメーターの誤り | いいえ（直してから送る） |
| 401 | `unauthorized` | API キーがない、または無効 | いいえ |
| 403 | `forbidden` | スコープが足りない | いいえ |
| 404 | `not_found` | ID のリソースがない | いいえ |
| 409 | `idempotency_conflict` | 同じ Idempotency-Key で違う本文 | いいえ |
| 413 | `payload_too_large` | `data` が 256 KB を超える | いいえ |
| 429 | `rate_limited` | レート制限を超えた。`Retry-After`（秒）が付く | はい（`Retry-After` の後） |
| 500 | `internal_error` | Tsugi 側の問題 | はい（間隔を空けて） |

## 7. SDK

- Node.js：`@tsugi/node` 2.3（Node.js 18 以降）
- Python：`tsugi` 2.3（Python 3.9 以降）
- どちらも署名の検証の関数がある：Node.js は `verifyWebhook(rawBody, headers, secret, { toleranceSec: 300 })`、Python は `verify_webhook(raw_body, headers, secret, tolerance_sec=300)`。一致しなければ例外を投げる。

## 8. 保持期間

- イベントと配信の記録は 30 日間保持する。
