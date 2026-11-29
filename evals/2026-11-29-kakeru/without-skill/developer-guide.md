# Kakeru 予約 API v2 開発者ガイド

## はじめに

Kakeru は、コワーキングスペースや貸し会議室を運営する事業者（以下「オペレーター」）向けの予約管理 SaaS です。Kakeru API を使うと、オペレーターの自社サイト、アプリ、社内システムから、スペースの空き確認、予約、取消を行えます。

このガイドは、オペレーター側で Web サイトやアプリを開発する方に向けて書いています。次の内容を順に説明します。

1. クイックスタート：サンドボックスで予約を 1 件作るまで
2. 認証
3. 予約の流れ
4. エラー処理とリトライ
5. Webhook の受け方

エンドポイントごとのパラメーターやレスポンスの詳細は、API リファレンスを参照してください。

なお、現行のバージョンは v2 です。v1 は 2026-03-31 に提供を終了しています。v1 を使っていた方は、このガイドの内容に沿って v2 へ切り替えてください。

### ベース URL

| 環境 | ベース URL | 備考 |
| --- | --- | --- |
| 本番 | `https://api.kakeru.example/v2` | |
| サンドボックス | `https://sandbox.api.kakeru.example/v2` | データは毎日 04:00 JST にリセットされます。決済は発生しません。 |

API キーの発行と Webhook の登録は、管理画面（`https://console.kakeru.example`）で行います。

### 共通のルール

どのエンドポイントにも共通するルールです。

- リクエストとレスポンスは JSON（UTF-8）です。POST と PATCH では `Content-Type: application/json` が必須です。
- 日時は RFC 3339 形式で、タイムゾーンを付けます。リクエストでは任意のオフセットを使えます（内部で JST に変換されます）。レスポンスは常に `+09:00` です。
- 金額は整数で、単位は円、税込みです（`amount` フィールド）。
- ID には種類を表す接頭辞が付きます。

  | 接頭辞 | 対象 |
  | --- | --- |
  | `spc_` | スペース |
  | `slt_` | 枠 |
  | `rsv_` | 予約 |
  | `whk_` | Webhook |
  | `evt_` | イベント |

- 一覧 API はカーソル方式でページを分けます。`limit`（1〜100、既定は 20）と `starting_after`（前のページの最後の ID）を指定します。レスポンスの `has_more` が `true` なら続きがあり、`next_cursor` が次のページの目印になります。
- URL の `/v2` に加えて、`Kakeru-Version: 2026-10-01` のようにヘッダーで日付版を固定できます（任意）。省略すると、アカウントを作成した時点の日付版になります。

### SDK とツール

公式 SDK は 2 種類あります。

- Node.js：`@kakeru/node`（Node 18 以上）
- Python：`kakeru`（3.9 以上）

ほかの言語では、REST API を直接呼び出してください。このガイドのコード例は、言語に依存しない `curl` で書いています。

CLI の `kakeru` コマンドも用意しています（`npm i -g @kakeru/cli`）。Webhook の開発で使う機能は、後述の「Webhook の受け方」で紹介します。

---

## クイックスタート

サンドボックスで、スペースの確認から予約の作成までを試します。

### 1. API キーを発行する

1. 管理画面（`https://console.kakeru.example`）にログインします。
2. ［設定］→［API キー］を開きます。
3. サンドボックス用のキー（`kk_test_` で始まるもの）を発行します。スコープは `spaces:read` と `reservations:write` を付けてください。

キーの値が表示されるのは発行時の 1 回だけです。あとから見直せないため、その場で安全な場所に保存してください。

以降の例では、キーを環境変数に入れておきます。

```bash
export KAKERU_API_KEY="kk_test_xxxxxxxx"
```

### 2. スペースの一覧を取得する

```bash
curl "https://sandbox.api.kakeru.example/v2/spaces?type=meeting_room" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

レスポンスの `data` から、予約したいスペースの `id`（例：`spc_...`）を控えます。ここでは「渋谷 3F 会議室 A」を選んだものとします。

### 3. 空いている枠を探す

`from` と `to` は必須で、最大 14 日の範囲を指定できます。

```bash
curl "https://sandbox.api.kakeru.example/v2/spaces/spc_xxxx/slots?from=2026-12-01T09:00:00%2B09:00&to=2026-12-01T18:00:00%2B09:00" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

`available_only` の既定値は `true` なので、空いている枠だけが返ります。枠は 30 分刻みで、それぞれに `id`（`slt_...`）があります。連続した枠の ID を控えてください。

### 4. 予約を作成する

```bash
curl -X POST "https://sandbox.api.kakeru.example/v2/reservations" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: 6f0c1e52-quickstart-0001" \
  -d '{
    "space_id": "spc_xxxx",
    "slot_ids": ["slt_aaaa", "slt_bbbb"],
    "customer": {
      "name": "サンプル 太郎",
      "email": "taro@example.com"
    },
    "attendees": 4
  }'
```

成功すると `201` が返り、予約の `status` は `confirmed` になります。これで予約は完了です。

> サンドボックスのレート制限は、本番より厳しく、毎秒 2 リクエストです。続けて呼ぶときは間隔を空けてください。

次のステップとして、予約の流れを詳しく見ていきましょう。

---

## 認証

### API キー

Kakeru API は API キーで認証します。管理画面の［設定］→［API キー］で発行してください。

キーは環境ごとに分かれています。

| 接頭辞 | 用途 | 送る先 |
| --- | --- | --- |
| `kk_live_` | 本番用 | 本番 URL |
| `kk_test_` | サンドボックス用 | サンドボックス URL |

本番のキーをサンドボックスに送った場合も、サンドボックスのキーを本番に送った場合も、`401` になります。

### リクエストへの付け方

`Authorization` ヘッダーに、`Bearer` に続けてキーを入れます。

```http
Authorization: Bearer kk_live_xxxxxxxx
```

### スコープ

キーにはスコープを付けられます。必要な操作に合わせて、最小限のスコープだけを付けてください。

| スコープ | できること |
| --- | --- |
| `spaces:read` | スペースと枠の取得 |
| `reservations:read` | 予約の取得（一覧を含む） |
| `reservations:write` | 予約の作成、更新、取消 |
| `webhooks:manage` | Webhook の登録、一覧、削除 |

スコープが足りない操作を呼ぶと、`403`（`insufficient_scope`）が返ります。

### キーの管理とローテーション

- 1 アカウントで発行できるキーは最大 10 個です。
- キーの値は発行時に 1 回しか表示されません。再表示はできません。
- 新しいキーを発行しても、古いキーは自動では無効になりません。管理画面で「失効」の操作をするまで使えます。この仕組みを使うと、サービスを止めずにキーを入れ替えられます。

ローテーションの手順の例です。

1. 新しいキーを発行する。
2. アプリの設定を新しいキーに切り替えて、デプロイする。
3. 新しいキーで正常に動いていることを確認する。
4. 古いキーを失効させる。

キーはソースコードにコミットせず、環境変数やシークレット管理の仕組みで渡してください。

---

## 予約の流れ

予約は、次の 4 つの操作で進みます。

1. スペースを探す
2. 空いている枠を確認する
3. 予約を作る
4. 必要に応じて更新・取消する

### 1. スペースを探す

スペースは、会議室、ブース、フリー席など、予約できる単位です。オペレーターが管理画面で登録します。API からは作成できず、読み取りだけができます。必要なスコープは `spaces:read` です。

```bash
curl "https://api.kakeru.example/v2/spaces?type=meeting_room&min_capacity=6" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

絞り込みに使えるクエリは次のとおりです。

| クエリ | 内容 |
| --- | --- |
| `type` | `meeting_room`、`booth`、`hot_desk` のいずれか |
| `min_capacity` | 収容人数の下限 |
| `status` | `active` または `inactive`（既定は `active`） |
| `limit`、`starting_after` | ページネーション |

1 件だけ取得するときは `GET /spaces/{space_id}` を使います。

スペースには、名称（`name`）、収容人数（`capacity`）、場所（`location`）、設備（`amenities`）、1 時間あたりの料金（`hourly_rate`、円）などの情報が入っています。

### 2. 空いている枠を確認する

枠は、スペースの予約できる時間の単位です。30 分刻みで、オペレーターの営業時間の設定から自動で作られます。

```bash
curl "https://api.kakeru.example/v2/spaces/spc_xxxx/slots?from=2026-12-01T09:00:00%2B09:00&to=2026-12-02T09:00:00%2B09:00" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

| クエリ | 必須 | 内容 |
| --- | --- | --- |
| `from` | はい | 検索の開始日時 |
| `to` | はい | 検索の終了日時。`from` から最大 14 日まで |
| `available_only` | いいえ | 空き枠だけを返すか（既定は `true`） |

範囲が 14 日を超えると、`400`（`parameter_invalid`）になります。

このエンドポイントにはページネーションがありません。14 日 × 30 分で最大 672 件なので、まとめて返ります。

### 3. 予約を作る

`POST /reservations` で作成します。スコープは `reservations:write` です。

```bash
curl -X POST "https://api.kakeru.example/v2/reservations" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: 0b7e4d1a-5c3f-4a21-9d58-example0001" \
  -d '{
    "space_id": "spc_xxxx",
    "slot_ids": ["slt_aaaa", "slt_bbbb", "slt_cccc"],
    "customer": {
      "name": "サンプル 花子",
      "email": "hanako@example.com",
      "phone": "03-0000-0000"
    },
    "attendees": 5,
    "note": "プロジェクターを使います",
    "metadata": { "order_ref": "SAMPLE-1024" }
  }'
```

必須のパラメーターは次の 5 つです。

- `space_id`
- `slot_ids`
- `customer.name`
- `customer.email`
- `attendees`

そのほか、`customer.phone`（任意）、`note`（最大 500 文字）、`metadata` を指定できます。`metadata` はオペレーターが自由に使える欄で、キーは最大 20 個、値は 1 つにつき 500 文字までの文字列です。

入力には次の制約があります。

- `slot_ids` は 1〜16 個です（最大 8 時間分）。連続した枠でなければなりません。連続していない場合は `400`（`parameter_invalid`）になります。
- `attendees` がスペースの `capacity` を超えると、`400`（`parameter_invalid`）になります。
- 指定した枠がほかの予約で埋まっていると、`409`（`slot_unavailable`）になります。

成功すると `201` が返ります。予約の `status` は作成時点で `confirmed` です。

```json
{
  "id": "rsv_xxxx",
  "space_id": "spc_xxxx",
  "slot_ids": ["slt_aaaa", "slt_bbbb", "slt_cccc"],
  "start_at": "2026-12-01T10:00:00+09:00",
  "end_at": "2026-12-01T11:30:00+09:00",
  "status": "confirmed",
  "customer": {
    "name": "サンプル 花子",
    "email": "hanako@example.com",
    "phone": "03-0000-0000"
  },
  "attendees": 5,
  "amount": 4500,
  "note": "プロジェクターを使います",
  "metadata": { "order_ref": "SAMPLE-1024" },
  "created_at": "2026-11-29T12:00:00+09:00",
  "cancelled_at": null
}
```

`amount` は表示と記録のための金額です。決済は、オペレーターの契約によります。Kakeru 側では決済を扱いません。

#### 予約作成には `Idempotency-Key` を付ける

通信が途切れたとき、予約が作られたのかどうか、クライアント側では分かりません。そのまま再送すると、二重に予約してしまうおそれがあります。

POST には `Idempotency-Key` ヘッダーを付けられます。予約の作成では、付けることを強くおすすめします。

- 同じキーで同じ内容のリクエストを送り直すと、二重に作られることを防げます。
- キーは 24 時間有効です。
- 同じキーで中身の違うリクエストを送ると、`422`（`idempotency_key_reused`）になります。

キーには、予約のたびに新しく作る UUID などを使ってください。再送のときは、同じキーをそのまま使い回します。

### 4. 予約を確認する

```bash
# 1 件取得（スコープ: reservations:read）
curl "https://api.kakeru.example/v2/reservations/rsv_xxxx" \
  -H "Authorization: Bearer $KAKERU_API_KEY"

# 一覧
curl "https://api.kakeru.example/v2/reservations?space_id=spc_xxxx&status=confirmed&from=2026-12-01T00:00:00%2B09:00&to=2026-12-08T00:00:00%2B09:00" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

一覧のクエリは、`space_id`、`status`、`from`、`to`、そしてページネーションです。`from` と `to` は、予約の `start_at` で絞り込みます。

### 5. 予約を更新する

`PATCH /reservations/{reservation_id}` で更新します。スコープは `reservations:write` です。変更できる項目は次の 4 つだけです。

- `attendees`
- `note`
- `metadata`
- `customer.phone`

日時やスペースは変更できません。変えたいときは、いったん取り消して、取り直してください。

```bash
curl -X PATCH "https://api.kakeru.example/v2/reservations/rsv_xxxx" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{ "attendees": 6 }'
```

### 6. 予約を取り消す

取消には `POST /reservations/{reservation_id}/cancel` を使います。**`DELETE` ではありません。** 履歴を残すため、予約のデータ自体は消えません。

```bash
curl -X POST "https://api.kakeru.example/v2/reservations/rsv_xxxx/cancel" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{ "reason": "お客様都合のため" }'
```

`reason` は任意で、200 文字までです。

- 取消できるのは、予約の開始 1 時間前までです。それを過ぎている場合と、すでに取り消している場合は、`409`（`reservation_not_cancellable`）になります。
- 取消が済むと、`status` が `cancelled` になり、`cancelled_at` に日時が入ります。
- 取り消した枠は、すぐに空き枠に戻ります。

### 予約のステータス

| `status` | 意味 |
| --- | --- |
| `confirmed` | 予約が確定している |
| `cancelled` | 取り消された |
| `completed` | 利用が終わった |
| `no_show` | 来なかった |

`completed` と `no_show` は、予約の終了時刻を過ぎたあとに、Kakeru が自動で付けます。チェックイン端末の記録をもとにしています。API から変更することはできません。

---

## エラー処理とリトライ

### エラーレスポンスの形式

リクエストが失敗すると、次の形式で JSON が返ります。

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
| --- | --- |
| `type` | エラーの大分類 |
| `code` | エラーの種類。プログラムでの分岐にはこれを使う |
| `message` | 説明文 |
| `param` | 原因になったパラメーター（ある場合） |
| `request_id` | リクエストの識別子 |

`message` は英語で固定です。日本語にする予定もありません。エンドユーザーの画面に出すときは、`code` で分岐して、アプリ側で用意した日本語の文言を表示してください。

問い合わせるときは、`request_id` を添えてください。

### `type` の一覧

| `type` | HTTP ステータス |
| --- | --- |
| `invalid_request` | 400、404、409、422 |
| `authentication_error` | 401 |
| `permission_error` | 403 |
| `rate_limit` | 429 |
| `api_error` | 500、503 |

### 主な `code`

| `code` | ステータス | 意味と対処 |
| --- | --- | --- |
| `parameter_missing` | 400 | 必須のパラメーターがない。リクエストを直す |
| `parameter_invalid` | 400 | パラメーターの値が不正。リクエストを直す |
| `resource_not_found` | 404 | 指定した ID のリソースがない。ID を確認する |
| `slot_unavailable` | 409 | 枠が埋まった。空き枠を取り直して、別の枠を選んでもらう |
| `reservation_not_cancellable` | 409 | 開始 1 時間前を過ぎた、またはすでに取消済み |
| `idempotency_key_reused` | 422 | 同じ `Idempotency-Key` で、中身の違うリクエストを送った |
| `invalid_api_key` | 401 | API キーが不正。キーの種類（本番とサンドボックス）と送り先を確認する |
| `insufficient_scope` | 403 | キーにスコープが足りない。管理画面でスコープを確認する |
| `rate_limited` | 429 | レート制限を超えた。待ってから再試行する |
| `internal_error` | 500 | Kakeru 側の一時的な問題。再試行する |
| `maintenance` | 503 | メンテナンス中。再試行する |

メンテナンスの予告は、`status.kakeru.example` で案内します。

### リトライしてよいエラー、してはいけないエラー

| 状況 | リトライ | 理由 |
| --- | --- | --- |
| 429、500、503 | する | 時間をおけば成功する可能性がある |
| 409（`slot_unavailable` など） | しない | 同じリクエストを何度送っても結果は変わらない |
| そのほかの 4xx | しない | リクエストの内容を直す必要がある |

### リトライの方法

429、500、503 のリトライでは、指数バックオフ（待ち時間を 1 秒、2 秒、4 秒のように倍々に延ばす方法）をおすすめします。回数は最大 5 回程度にしてください。

429 には `Retry-After` ヘッダー（秒）が付いています。この値が分かるときは、その秒数だけ待ってから再送します。

予約の作成を再送するときは、**同じ `Idempotency-Key` を使います。** 二重に予約が作られることを防げます。

```javascript
// 例：指数バックオフでリトライする（Node.js 18 以上）
async function requestWithRetry(url, options, maxRetries = 5) {
  for (let attempt = 0; ; attempt++) {
    const res = await fetch(url, options);

    const retryable = res.status === 429 || res.status === 500 || res.status === 503;
    if (!retryable || attempt >= maxRetries) {
      return res;
    }

    // Retry-After があればそれに従い、なければ 1, 2, 4, ... 秒待つ
    const retryAfter = Number(res.headers.get("Retry-After"));
    const waitSeconds = retryAfter > 0 ? retryAfter : 2 ** attempt;
    await new Promise((resolve) => setTimeout(resolve, waitSeconds * 1000));
  }
}
```

### レート制限

レート制限はキーごとにかかります。

| 環境 | 上限 |
| --- | --- |
| 本番 | 毎秒 10 リクエスト（バーストは 20） |
| サンドボックス | 毎秒 2 リクエスト |

超えると `429` が返ります。レスポンスには、次のヘッダーが付いています。

| ヘッダー | 内容 |
| --- | --- |
| `X-RateLimit-Limit` | 上限 |
| `X-RateLimit-Remaining` | 残りのリクエスト数 |
| `X-RateLimit-Reset` | 制限がリセットされる時刻（UNIX 秒） |
| `Retry-After` | 429 のときのみ。待つべき秒数 |

`X-RateLimit-Remaining` が 0 に近づいたら、リクエストの間隔を空けると、429 を避けられます。

---

## Webhook の受け方

Webhook を使うと、予約の作成や取消などのイベントが起きたときに、Kakeru からあなたのサーバーへ通知が届きます。定期的に API を呼んで変化を探す必要がなくなります。

### 登録する

管理画面か API で登録します。API では、スコープ `webhooks:manage` が必要です。

```bash
curl -X POST "https://api.kakeru.example/v2/webhooks" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com/kakeru/webhooks",
    "events": ["reservation.created", "reservation.cancelled"]
  }'
```

一覧は `GET /webhooks`、削除は `DELETE /webhooks/{webhook_id}` です。

- URL は `https` が必須です。
- 登録できるのは最大 5 個です。
- 登録したときのレスポンスに、署名シークレット（`whsec_` で始まる文字列）が入っています。**返ってくるのはこの 1 回だけです。** 必ず保存してください。

### 受け取れるイベント

| イベント | 発生するとき |
| --- | --- |
| `reservation.created` | 予約が作成された |
| `reservation.updated` | 予約が更新された |
| `reservation.cancelled` | 予約が取り消された |
| `reservation.completed` | 予約が `completed` になった |
| `reservation.no_show` | 予約が `no_show` になった |
| `space.updated` | スペースが更新された |

### ペイロード

```json
{
  "id": "evt_xxxx",
  "type": "reservation.created",
  "created_at": "2026-11-29T12:00:00+09:00",
  "data": {
    "object": { "id": "rsv_xxxx", "status": "confirmed" }
  }
}
```

`data.object` には、対象のリソース（予約イベントなら予約の全体）が入ります。上の例では、紙面の都合で一部のフィールドだけを示しています。

### 署名を検証する

受け取ったリクエストが Kakeru から送られたものか、必ず検証してください。署名は `Kakeru-Signature` ヘッダーに入っています。

```http
Kakeru-Signature: t=1764385200,v1=5257a869e7ecebeda32affa62cdca3fa51cad7e77a0e56ff536d0ce8e108d8bd
```

- `t` は、署名を作った時刻（UNIX 秒）です。
- `v1` は、署名の値（16 進数）です。

検証の手順は次のとおりです。

1. ヘッダーから `t` と `v1` を取り出す。
2. `<t>.<生のリクエストボディ>` という文字列を作る。
3. 署名シークレット（`whsec_...`）を鍵にして、2 の文字列の HMAC-SHA256 を計算する。
4. 計算結果と `v1` を比べる。一致しなければ拒否する。
5. `t` が現在時刻から 5 分以上ずれていたら、拒否する（リプレイ攻撃への対策）。

注意が必要なのは、ボディを「生のまま」使うことです。JSON をいったん解析して、また文字列にしたものでは、署名が一致しなくなります。

```javascript
// 例：Express での検証（Node.js）
const crypto = require("crypto");
const express = require("express");

const app = express();
const WEBHOOK_SECRET = process.env.KAKERU_WEBHOOK_SECRET; // whsec_...

// 署名の検証には生のボディが必要なので、express.raw を使う
app.post("/kakeru/webhooks", express.raw({ type: "application/json" }), (req, res) => {
  const header = req.get("Kakeru-Signature") || "";
  const parts = Object.fromEntries(header.split(",").map((p) => p.split("=")));
  const t = parts.t;
  const v1 = parts.v1;
  if (!t || !v1) return res.sendStatus(400);

  // 5 分以上ずれていたら拒否する
  if (Math.abs(Date.now() / 1000 - Number(t)) > 5 * 60) {
    return res.sendStatus(400);
  }

  const expected = crypto
    .createHmac("sha256", WEBHOOK_SECRET)
    .update(`${t}.${req.body.toString("utf8")}`)
    .digest("hex");

  const a = Buffer.from(expected);
  const b = Buffer.from(v1);
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) {
    return res.sendStatus(400);
  }

  const event = JSON.parse(req.body.toString("utf8"));
  // ここでは受け取ったことだけを記録して、すぐに 2xx を返す
  // 時間のかかる処理は、あとで別に実行する
  enqueue(event);
  res.sendStatus(200);
});
```

`enqueue` は、イベントをキューやデータベースに保存する、あなたのアプリ側の関数です。

### すぐに 2xx を返す

受け側は、10 秒以内に 2xx を返してください。返せなかった場合、Kakeru は配信に失敗したものとして扱い、再送します。重い処理は、イベントを保存してから別に実行する作りにすると安全です。

### 再送と自動無効化

2xx が返らないと、次の間隔で再送します。再送は全部で 7 回です。

1 分後、5 分後、30 分後、2 時間後、6 時間後、12 時間後、24 時間後

7 回とも失敗すると、その Webhook は自動で無効になり、管理者にメールが届きます。サーバーの障害を直したら、管理画面から状態を確認してください。

### 重複と順序への備え

Webhook の配信には、次の性質があります。

- 順序は保証されません。
- 同じイベントが重複して届くことがあります。

そのため、受け側では次の 2 点を守ってください。

- **イベントの `id`（`evt_...`）で重複を除く。** 処理済みの `id` を保存しておき、同じ `id` が届いたら何もせず 2xx を返します。
- **最新の状態は API で取り直す。** `data.object` の内容を信じるのではなく、`GET /reservations/{reservation_id}` で予約の最新の状態を取得してから処理すると確実です。

### ローカルで試す

CLI を使うと、サンドボックスの Webhook を手元の開発サーバーに転送できます。

```bash
npm i -g @kakeru/cli
kakeru listen --forward-to localhost:3000/webhooks
```

公開できる URL を用意しなくても、手元の環境で受信の処理を確かめられます。

---

## 本番に出す前のチェックリスト

- [ ] 本番用のキー（`kk_live_`）を発行し、本番 URL に向けた。
- [ ] キーには、必要なスコープだけを付けた。
- [ ] キーをソースコードに書かず、環境変数などで渡している。
- [ ] 予約の作成に `Idempotency-Key` を付けている。
- [ ] 429、500、503 を、指数バックオフで最大 5 回程度リトライしている。
- [ ] 409 をリトライしていない。
- [ ] エラーの `code` で分岐し、日本語の文言をアプリ側で持っている。
- [ ] Webhook の署名とタイムスタンプを検証している。
- [ ] Webhook を 10 秒以内に 2xx で返している。
- [ ] イベントの `id` で重複を除き、状態は API で取り直している。
