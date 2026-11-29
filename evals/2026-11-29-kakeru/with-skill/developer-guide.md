# Kakeru 予約 API v2 開発者ドキュメント

Kakeru 予約 API（以下、Kakeru API）は、コワーキングスペースや貸し会議室を運営する事業者（以下、オペレーター）が、自社のサイト、アプリ、社内システムから、スペースの空き確認、予約、取消を行うための REST API です。このドキュメントは、オペレーター側で Web やアプリを開発する人に向けて、最初の予約を作るまでの手順と、本番で運用するときに押さえる 4 つの仕組み（認証、予約の流れ、エラー処理とリトライ、Webhook の受け方）を説明します。エンドポイントごとのパラメーターとレスポンスの一覧は、別の API リファレンスにあります。

## 目次

- [1. はじめに](#1-はじめに)
- [2. クイックスタート](#2-クイックスタート)
- [3. 認証](#3-認証)
- [4. 予約の流れ](#4-予約の流れ)
- [5. エラー処理とリトライ](#5-エラー処理とリトライ)
- [6. Webhook の受け方](#6-webhook-の受け方)

## 1. はじめに

### 1.1 ベース URL と環境

Kakeru API には本番とサンドボックスの 2 つの環境があり、ベース URL が異なります。

| 環境 | ベース URL | 特徴 |
|---|---|---|
| 本番 | `https://api.kakeru.example/v2` | 実際の予約が作られる |
| サンドボックス | `https://sandbox.api.kakeru.example/v2` | データは毎日 04:00（日本標準時、JST）にリセットされる。決済は発生しない。レート制限は毎秒 2 リクエスト |

API キーの発行と Webhook の登録は、管理画面（`https://console.kakeru.example`）で行います。メンテナンスの予告は `status.kakeru.example` に掲載されます。

v1 は 2026-03-31 に提供を終了しました。現行の API は v2 だけです。

### 1.2 リソース

Kakeru API が扱うリソースは次の 4 つです。ID は、種類を示す接頭辞の付いた文字列です。

| リソース | 説明 | ID の接頭辞 |
|---|---|---|
| Space（スペース） | 会議室、ブース、フリー席など、予約できる単位。オペレーターが管理画面で登録する。API からは読み取りだけできる | `spc_` |
| Slot（枠） | スペースの予約可能な時間の単位。30 分刻みで、オペレーターの営業時間の設定から自動で作られる | `slt_` |
| Reservation（予約） | 1 つのスペースの、連続した 1 つ以上の枠に対する予約 | `rsv_` |
| Webhook | 予約やスペースの変化を、オペレーターのサーバーへ通知する宛先 | `whk_` |

Webhook で届くイベントの ID には `evt_` が付きます。

### 1.3 共通の仕様

どのエンドポイントにも次の仕様が当てはまります。

- **形式**: リクエストとレスポンスは JSON（UTF-8）です。POST と PATCH には `Content-Type: application/json` が必要です。
- **日時**: RFC 3339 の形式で、タイムゾーンを付けて書きます。リクエストでは任意のオフセットを使えます。Kakeru は内部で JST に変換し、レスポンスには常に `+09:00` が付きます。
- **金額**: `amount` は、円単位で税込みの整数です。
- **ページネーション**: 一覧は、カーソル方式です。`limit`（1〜100、既定は 20）で 1 ページの件数を指定し、`starting_after` に前のページの最後の ID を渡して続きを取ります。レスポンスの `has_more` が `true` なら、続きがあります。レスポンスには `next_cursor` も含まれます。
- **バージョンの固定**: URL の `/v2` に加えて、`Kakeru-Version: 2026-10-01` のようにヘッダーで日付版を固定できます。省略すると、アカウントを作成した時点の日付版になります。
- **冪等性**: POST には `Idempotency-Key` ヘッダーを付けられます。予約の作成では、付けることを強く推奨します（詳しくは [4.3 予約を作る](#43-予約を作る) と [5.4 予約作成の再送](#54-予約作成の再送)）。
- **レート制限**: API キーごとに、毎秒 10 リクエスト、バーストは 20 です。サンドボックスは毎秒 2 リクエストです。超えると 429 が返ります（[5.3 リトライする](#53-リトライする)）。

### 1.4 SDK とコマンドライン ツール

公式の SDK（ソフトウェア開発キット）は 2 つあります。

| 言語 | パッケージ | 対応する版 |
|---|---|---|
| Node.js | `@kakeru/node` | Node.js 18 以降 |
| Python | `kakeru` | Python 3.9 以降 |

ほかの言語では、REST で直接呼び出します。このドキュメントの例は、curl と Node.js で書いています。

コマンドライン ツール（CLI）の `kakeru` は、`npm i -g @kakeru/cli` で入ります。サンドボックスの Webhook をローカルへ転送する機能が、開発中に役立ちます（[6.6 ローカルで受信を試す](#66-ローカルで受信を試す)）。

## 2. クイックスタート

サンドボックスで、スペースを探し、空き枠を調べ、予約を作り、取り消すまでの流れを、curl で一通り実行します。サンドボックスでは決済が発生せず、データは毎日 04:00（JST）に消えるので、本番に影響することはありません。

### 2.1 サンドボックス用の API キーを発行する

1. 管理画面（`https://console.kakeru.example`）にサインインし、［設定］→［API キー］を開きます。
2. サンドボックス用のキーを発行します。値は `kk_test_` で始まります。スコープは `spaces:read`、`reservations:read`、`reservations:write` を付けます。
3. 表示されたキーの値を控えます。キーの値が表示されるのは発行時の 1 回だけで、あとから見直すことはできません。

控えたキーを、環境変数に入れておきます。

```bash
export KAKERU_API_KEY="kk_test_..."
export KAKERU_BASE="https://sandbox.api.kakeru.example/v2"
```

### 2.2 スペースを調べる

`GET /spaces` で、予約できるスペースの一覧を取得します。`Authorization: Bearer <API キー>` のヘッダーを付けます。

```bash
curl "$KAKERU_BASE/spaces?type=meeting_room&min_capacity=4" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

`type` は `meeting_room`（会議室）、`booth`（ブース）、`hot_desk`（フリー席）のいずれかです。`status` を省略すると、`active` のスペースだけが返ります。

```json
{
  "data": [
    {
      "id": "spc_example01",
      "name": "渋谷 3F 会議室 A",
      "type": "meeting_room",
      "capacity": 6,
      "location": { "name": "渋谷オフィス", "address": "東京都渋谷区サンプル町 1-2-3" },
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

以降の手順では、ここで得た `id`（例では `spc_example01`）を使います。

### 2.3 空き枠を調べる

`GET /spaces/{space_id}/slots` で、期間を指定して枠を取得します。`from` と `to` は必須で、範囲は最大 14 日です。日時の `+09:00` の `+` は URL では別の意味を持つので、curl の `--data-urlencode` で符号化します。

```bash
curl -G "$KAKERU_BASE/spaces/spc_example01/slots" \
  --data-urlencode "from=2026-12-01T09:00:00+09:00" \
  --data-urlencode "to=2026-12-01T18:00:00+09:00" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

```json
{
  "data": [
    {
      "id": "slt_example01",
      "space_id": "spc_example01",
      "start_at": "2026-12-01T10:00:00+09:00",
      "end_at": "2026-12-01T10:30:00+09:00",
      "available": true
    },
    {
      "id": "slt_example02",
      "space_id": "spc_example01",
      "start_at": "2026-12-01T10:30:00+09:00",
      "end_at": "2026-12-01T11:00:00+09:00",
      "available": true
    }
  ]
}
```

`available_only` の既定は `true` なので、空いている枠だけが返ります。埋まっている枠も含めて取得するときは `available_only=false` を指定します。

### 2.4 予約を作る

`POST /reservations` に、スペースの ID、枠の ID、予約者の情報、人数を渡します。`slot_ids` には、連続した枠の ID を並べます。ここでは 2 枠（1 時間）を指定します。

```bash
curl -X POST "$KAKERU_BASE/reservations" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: $(uuidgen)" \
  -d '{
    "space_id": "spc_example01",
    "slot_ids": ["slt_example01", "slt_example02"],
    "customer": { "name": "サンプル 太郎", "email": "taro@example.com" },
    "attendees": 4
  }'
```

成功すると 201 が返り、予約の `status` は `confirmed` になっています。

```json
{
  "id": "rsv_example01",
  "space_id": "spc_example01",
  "slot_ids": ["slt_example01", "slt_example02"],
  "start_at": "2026-12-01T10:00:00+09:00",
  "end_at": "2026-12-01T11:00:00+09:00",
  "status": "confirmed",
  "customer": { "name": "サンプル 太郎", "email": "taro@example.com" },
  "attendees": 4,
  "amount": 3000,
  "note": null,
  "metadata": {},
  "created_at": "2026-11-29T14:00:00+09:00",
  "cancelled_at": null
}
```

### 2.5 予約を取り消す

予約の取消は、DELETE ではなく `POST /reservations/{reservation_id}/cancel` で行います。履歴を残すためです。取消は開始の 1 時間前まで受け付けます。

```bash
curl -X POST "$KAKERU_BASE/reservations/rsv_example01/cancel" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{ "reason": "日程の変更のため" }'
```

取り消すと `status` が `cancelled` に変わり、`cancelled_at` に取消の日時が入ります。枠はすぐに空きます。

ここまでで、基本の流れは一巡しました。本番で使う前に、[3. 認証](#3-認証)で本番用のキーとスコープの扱いを、[5. エラー処理とリトライ](#5-エラー処理とリトライ)で失敗時の動きを確かめます。

## 3. 認証

Kakeru API は、API キーで呼び出し元を判別します。キーは、リクエストごとに `Authorization` ヘッダーで送ります。

```http
Authorization: Bearer kk_live_...
```

### 3.1 本番用とサンドボックス用のキー

キーの接頭辞が、使える環境を決めます。

| 接頭辞 | 用途 | 使える URL |
|---|---|---|
| `kk_live_` | 本番 | `https://api.kakeru.example/v2` |
| `kk_test_` | サンドボックス | `https://sandbox.api.kakeru.example/v2` |

本番の URL に `kk_test_` のキーを送ると、サンドボックスの URL に `kk_live_` のキーを送ったときと同じように、401（`invalid_api_key`）が返ります。環境を切り替えるときは、URL とキーを組にして切り替えます。

### 3.2 スコープ

キーには、できる操作の範囲として、スコープを付けます。

| スコープ | 許可される操作 |
|---|---|
| `spaces:read` | スペースと枠の取得 |
| `reservations:read` | 予約の一覧と取得 |
| `reservations:write` | 予約の作成、更新、取消 |
| `webhooks:manage` | Webhook の登録、一覧、削除 |

スコープが足りない操作を行うと、403（`insufficient_scope`）が返ります。システムごとに必要なスコープだけを付けたキーを使い分けると、キーが漏れたときの影響を小さくできます。

### 3.3 キーの発行と保管

キーは、管理画面の［設定］→［API キー］で発行します。

- 1 つのアカウントに作れるキーは、最大 10 個です。
- キーの値が表示されるのは発行時の 1 回だけです。再表示はできません。
- キーはサーバー側の環境変数やシークレット管理の仕組みに置きます。

### 3.4 キーのローテーション

新しいキーを発行しても、古いキーは、管理画面で［失効］の操作をするまで有効なままです。この仕様を使うと、止めずにキーを入れ替えられます。

1. 新しいキーを発行する。
2. 利用するシステムの設定を、新しいキーに切り替える。
3. 古いキーでのリクエストがなくなったことを確かめてから、古いキーを失効させる。

## 4. 予約の流れ

予約は、スペースの検索、枠の確認、予約の作成の順に進みます。作成後は、人数、メモ、メタデータの更新と、取消ができます。

### 4.1 スペースを探す

`GET /spaces`（スコープは `spaces:read`）で、スペースを検索します。

| クエリ | 説明 |
|---|---|
| `type` | `meeting_room`、`booth`、`hot_desk` のいずれか |
| `min_capacity` | 収容人数の下限 |
| `status` | `active` または `inactive`。既定は `active` |
| `limit`、`starting_after` | ページネーション（[1.3 共通の仕様](#13-共通の仕様)） |

特定のスペースは `GET /spaces/{space_id}` で取得します。

### 4.2 枠を確認する

`GET /spaces/{space_id}/slots`（スコープは `spaces:read`）で、予約できる時間帯を調べます。

| クエリ | 説明 |
|---|---|
| `from`、`to` | 必須。期間の始まりと終わり。範囲は最大 14 日で、超えると 400（`parameter_invalid`） |
| `available_only` | 既定は `true`。`false` にすると埋まっている枠も返す |

枠は 30 分刻みです。14 日分を 30 分刻みで取ると最大 672 件になるため、このエンドポイントにはページネーションがなく、全件がまとめて返ります。各枠は `available` で空きを示します。

### 4.3 予約を作る

`POST /reservations`（スコープは `reservations:write`）で、予約を作ります。

| フィールド | 必須 | 説明 |
|---|---|---|
| `space_id` | はい | 予約するスペースの ID |
| `slot_ids` | はい | 枠の ID の配列。1〜16 個（最大 8 時間）で、連続した枠であること |
| `customer.name` | はい | 予約者の名前 |
| `customer.email` | はい | 予約者のメールアドレス |
| `attendees` | はい | 人数。スペースの `capacity` 以下 |
| `customer.phone` | いいえ | 予約者の電話番号 |
| `note` | いいえ | メモ。500 文字まで |
| `metadata` | いいえ | オペレーターが自由に使う欄。キーは 20 個まで、値は文字列で 500 文字まで |

次の場合は、リクエストが失敗します。

- `slot_ids` が連続していない、または 16 個を超える: 400（`parameter_invalid`）
- `attendees` が `capacity` を超える: 400（`parameter_invalid`）
- 指定した枠がほかの予約で埋まっている: 409（`slot_unavailable`）

作成が成功すると 201 が返り、予約の `status` は `confirmed` です。`amount` は表示と記録のための値で、決済は Kakeru では扱いません。決済の扱いは、オペレーターの契約によります。

予約を作るリクエストには、`Idempotency-Key` ヘッダーを付けます。通信が途中で切れたときに、同じ内容を安全に送り直すためです。詳しくは [5.4 予約作成の再送](#54-予約作成の再送)で説明します。

### 4.4 予約を取得する、一覧する

`GET /reservations/{reservation_id}` で 1 件を取得します。`GET /reservations`（スコープは `reservations:read`）では、次のクエリで絞り込めます。

| クエリ | 説明 |
|---|---|
| `space_id` | スペースの ID |
| `status` | `confirmed`、`cancelled`、`completed`、`no_show` のいずれか |
| `from`、`to` | 予約の `start_at` での絞り込み |
| `limit`、`starting_after` | ページネーション |

### 4.5 予約を更新する

`PATCH /reservations/{reservation_id}` で更新できるのは、`attendees`、`note`、`metadata`、`customer.phone` の 4 つだけです。時間やスペースは変更できません。変更が必要なときは、予約を取り消して、新しく取り直します。

### 4.6 予約を取り消す

`POST /reservations/{reservation_id}/cancel` で取り消します（スコープは `reservations:write`）。

- 取消は、予約の開始の 1 時間前までです。それを過ぎた予約と、取消済みの予約は、409（`reservation_not_cancellable`）になります。
- `reason`（200 文字まで）を任意で付けられます。
- 取り消すと、`status` が `cancelled` になり、`cancelled_at` に日時が入ります。枠はすぐに空きます。

### 4.7 予約の状態

予約の `status` は、次の 4 つのいずれかです。

| status | 意味 | どう変わるか |
|---|---|---|
| `confirmed` | 確定 | 作成の時点でこの状態になる |
| `cancelled` | 取消済み | 取消の API を呼ぶと変わる |
| `completed` | 利用済み | 終了時刻のあと、Kakeru が自動で設定する |
| `no_show` | 来所なし | 終了時刻のあと、Kakeru が自動で設定する |

`completed` と `no_show` は、チェックイン端末の記録をもとに Kakeru が決めます。API から変更することはできません。変化は、Webhook の `reservation.completed` と `reservation.no_show` で受け取れます（[6. Webhook の受け方](#6-webhook-の受け方)）。

## 5. エラー処理とリトライ

エラーのときは、HTTP ステータスコードと、次の形式の JSON が返ります。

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
| `type` | エラーの大きな分類 |
| `code` | エラーの種類。アプリの処理の分岐には、これを使う |
| `message` | 英語の説明文。日本語になる予定はない |
| `param` | 問題のあったパラメーター |
| `request_id` | リクエストの識別子。ログに残す |

`message` は英語で固定です。利用者に見せる文言は、`code` ごとにアプリ側で用意します。

### 5.1 type と code

| type | HTTP ステータス | 内容 |
|---|---|---|
| `invalid_request` | 400、404、409、422 | リクエストの内容に問題がある |
| `authentication_error` | 401 | API キーが認証できない |
| `permission_error` | 403 | キーの権限が足りない |
| `rate_limit` | 429 | レート制限を超えた |
| `api_error` | 500、503 | Kakeru 側の障害やメンテナンス |

主な `code` は次のとおりです。

| code | HTTP | 意味 |
|---|---|---|
| `parameter_missing` | 400 | 必須のパラメーターがない |
| `parameter_invalid` | 400 | パラメーターの値が不正。枠が連続していない、人数が収容人数を超える、`from`〜`to` が 14 日を超える、など |
| `invalid_api_key` | 401 | API キーが無効。環境と合わないキーも含む |
| `insufficient_scope` | 403 | キーのスコープが足りない |
| `resource_not_found` | 404 | 指定したリソースがない |
| `slot_unavailable` | 409 | 枠がほかの予約で埋まった |
| `reservation_not_cancellable` | 409 | 開始 1 時間前を過ぎた、または取消済み |
| `idempotency_key_reused` | 422 | 同じ `Idempotency-Key` で、中身の違うリクエストを送った |
| `rate_limited` | 429 | レート制限を超えた |
| `internal_error` | 500 | Kakeru 側の内部エラー |
| `maintenance` | 503 | メンテナンス中。予告は `status.kakeru.example` に掲載される |

### 5.2 リトライする対象としない対象

リトライで結果が変わるのは、次の 3 つのエラーです。

| HTTP | code | 対応 |
|---|---|---|
| 429 | `rate_limited` | `Retry-After` の秒数だけ待って再送する |
| 500 | `internal_error` | 指数バックオフで再送する |
| 503 | `maintenance` | 指数バックオフで再送する |

409 はリトライしても同じ結果になります。`slot_unavailable` なら、枠の空きを取り直して別の枠を選び、`reservation_not_cancellable` なら、その予約は取り消せない状態だと利用者に伝えます。400、401、403、404、422 は、リクエストの内容やキーの設定を直してから送ります。

### 5.3 リトライする

429 のレスポンスには、`Retry-After`（待つ秒数）が付きます。あわせて、レート制限の状況を示す次のヘッダーが、レスポンスに含まれます。

| ヘッダー | 内容 |
|---|---|
| `X-RateLimit-Limit` | 制限の上限 |
| `X-RateLimit-Remaining` | 残りのリクエスト数 |
| `X-RateLimit-Reset` | 制限がリセットされる時刻（UNIX 秒） |

500 と 503 は、待ち時間を倍々に延ばす指数バックオフで再送します。回数は最大 5 回程度が目安です。次の Node.js（18 以降）の例では、429 は `Retry-After` に従い、500 と 503 は 1 秒、2 秒、4 秒と待ちます。待ち時間の値は一例です。

```js
const RETRYABLE = new Set([429, 500, 503]);
const MAX_RETRIES = 5;

async function kakeruFetch(url, options) {
  for (let attempt = 0; ; attempt++) {
    const res = await fetch(url, options);
    if (!RETRYABLE.has(res.status) || attempt >= MAX_RETRIES) return res;

    const retryAfter = Number(res.headers.get("Retry-After"));
    const waitSec = res.status === 429 && retryAfter > 0 ? retryAfter : 2 ** attempt;
    await new Promise((resolve) => setTimeout(resolve, waitSec * 1000));
  }
}
```

レート制限は、API キーごとに毎秒 10 リクエスト（バースト 20）です。一覧をまとめて取得するバッチ処理などでは、`X-RateLimit-Remaining` を見て送る間隔を調整すると、429 を避けられます。サンドボックスの制限は毎秒 2 リクエストと低いので、本番の速度を前提にした負荷の試験には向きません。

### 5.4 予約作成の再送

`POST /reservations` が、タイムアウトや接続の切断で、結果の分からないまま終わることがあります。このとき、新しいリクエストを別の内容として送ると、予約が二重にできるおそれがあります。そこで、予約を作るリクエストには `Idempotency-Key` ヘッダーを付け、再送するときは同じキーを使います。

- 同じキーは 24 時間有効です。
- 同じキーで中身の違うリクエストを送ると、422（`idempotency_key_reused`）になります。
- 再送の判断は、キーと一緒に、リクエストの内容を保存しておくと確実です。キーは、リクエストごとに新しく作ります（たとえば UUID）。

### 5.5 エラーの扱いの例

| 場面 | 起きるエラー | アプリの対応 |
|---|---|---|
| 予約の作成の直前に、ほかの人が枠を取った | 409 `slot_unavailable` | 空き枠を取り直し、別の枠を選んでもらう |
| 14 日を超える期間で枠を取得した | 400 `parameter_invalid` | 期間を分けて取得する |
| 開始 1 時間前を過ぎた予約を取り消した | 409 `reservation_not_cancellable` | 取り消せないことを利用者に伝える |
| 本番用のキーをサンドボックスに送った | 401 `invalid_api_key` | URL とキーの組を確かめる |
| 書き込みスコープのないキーで予約を作った | 403 `insufficient_scope` | キーのスコープを確かめる |

## 6. Webhook の受け方

Webhook は、予約やスペースに変化があったときに、Kakeru がオペレーターのサーバーへ HTTP の POST で通知する仕組みです。予約の状態を定期的に取りに行く（ポーリング）代わりに使えます。`completed` と `no_show` は Kakeru が自動で設定するので、これらの変化は Webhook で受けるのが適しています。

### 6.1 Webhook を登録する

管理画面か API で登録します。API では `POST /webhooks`（スコープは `webhooks:manage`）に、受信用の URL と、受け取るイベントを渡します。

```bash
curl -X POST "$KAKERU_BASE/webhooks" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com/webhooks/kakeru",
    "events": ["reservation.created", "reservation.cancelled"]
  }'
```

- URL は https に限ります。
- 登録できる Webhook は最大 5 個です。
- 一覧は `GET /webhooks`、削除は `DELETE /webhooks/{webhook_id}` です。

登録のレスポンスには、Webhook ごとの署名シークレット（`whsec_` で始まる）が含まれます。シークレットが返るのは登録時の 1 回だけなので、そのときに安全な場所へ保存します。

### 6.2 イベントの種類

| イベント | 発生のタイミング |
|---|---|
| `reservation.created` | 予約が作られた |
| `reservation.updated` | 予約が更新された |
| `reservation.cancelled` | 予約が取り消された |
| `reservation.completed` | 予約が利用済みになった |
| `reservation.no_show` | 予約が来所なしになった |
| `space.updated` | スペースが更新された |

### 6.3 ペイロード

Kakeru は、次の形の JSON を POST します。`data.object` には、予約のイベントなら予約の内容が入ります。

```json
{
  "id": "evt_example01",
  "type": "reservation.created",
  "created_at": "2026-11-29T14:00:05+09:00",
  "data": {
    "object": { "id": "rsv_example01", "status": "confirmed" }
  }
}
```

この例では、`data.object` を短く省略しています。実際には、予約のすべてのフィールドが入ります。

### 6.4 署名を検証する

受信したリクエストが Kakeru から届いたものかは、`Kakeru-Signature` ヘッダーで確かめます。

```text
Kakeru-Signature: t=1764392400,v1=5257a869e7ec...
```

- `t` は、署名を作った時刻（UNIX 秒）です。
- `v1` は、`<t>.<生のリクエストボディ>` という文字列を、Webhook の署名シークレット（`whsec_...`）を鍵にして HMAC-SHA256（ハッシュ値を使うメッセージ認証の方式）で計算した、16 進数の文字列です。

検証は次の順に行います。

1. ヘッダーから `t` と `v1` を取り出す。
2. `t` と受信時刻の差が 5 分以上なら拒否する。過去のリクエストの再送（リプレイ）を防ぐためです。
3. `<t>.<生のリクエストボディ>` から HMAC-SHA256 を計算し、`v1` と比べる。

計算には、JSON として解釈する前の、生のボディが必要です。解釈してから文字列に戻すと、空白や項目の順序が変わり、署名が合わなくなります。次の Node.js の例は、Express で生のボディを受け取って検証します。

```js
import crypto from "node:crypto";
import express from "express";

const app = express();
const SECRET = process.env.KAKERU_WEBHOOK_SECRET; // whsec_...
const TOLERANCE_SEC = 5 * 60;

app.post("/webhooks/kakeru", express.raw({ type: "application/json" }), (req, res) => {
  const header = req.get("Kakeru-Signature") ?? "";
  const parts = Object.fromEntries(header.split(",").map((kv) => kv.split("=")));
  const t = Number(parts.t);
  const v1 = parts.v1 ?? "";

  if (!t || Math.abs(Date.now() / 1000 - t) >= TOLERANCE_SEC) return res.sendStatus(400);

  const expected = crypto
    .createHmac("sha256", SECRET)
    .update(`${t}.`)
    .update(req.body) // Buffer のままの生のボディ
    .digest("hex");

  const a = Buffer.from(expected);
  const b = Buffer.from(v1);
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) return res.sendStatus(400);

  const event = JSON.parse(req.body.toString("utf8"));
  // 受信の記録だけ残して、先に 2xx を返す。重い処理は別に回す
  res.sendStatus(200);
});
```

### 6.5 すばやく応答し、再送と重複に備える

受け側は、10 秒以内に 2xx を返します。返らなかった場合、Kakeru は次の間隔で、合計 7 回まで再送します。

| 再送の回 | 前回の失敗からの間隔 |
|---|---|
| 1 | 1 分 |
| 2 | 5 分 |
| 3 | 30 分 |
| 4 | 2 時間 |
| 5 | 6 時間 |
| 6 | 12 時間 |
| 7 | 24 時間 |

7 回の再送がすべて失敗すると、その Webhook は自動で無効になり、管理者にメールが届きます。無効になった Webhook を使うには、受信側の問題を直したうえで、再度登録します。

配信には、次の性質があります。

- **順序は保証されません。** `reservation.updated` が `reservation.created` より先に届くことがあります。
- **同じイベントが重複して届くことがあります。** イベントの `id`（`evt_...`）を記録しておき、処理済みなら何もせず 2xx を返します。

イベントの内容だけで状態を決めると、順序が入れ替わったときに古い内容で上書きするおそれがあります。ペイロードは処理のきっかけとして使い、予約の最新の状態は `GET /reservations/{reservation_id}` で取り直すのが確実です。

### 6.6 ローカルで受信を試す

CLI の `kakeru listen` を使うと、サンドボックスの Webhook を、手元のサーバーへ転送できます。

```bash
npm i -g @kakeru/cli
kakeru listen --forward-to localhost:3000/webhooks
```

サンドボックスで予約を作ると、`reservation.created` のイベントが `localhost:3000/webhooks` に届き、受信処理を本番の前に動かして確かめられます。

### 6.7 受け側の確認事項

本番の前に、次の点を確かめます。

- 受信用の URL が https で、外部から届く。
- `Kakeru-Signature` を、生のボディで検証している。
- タイムスタンプが 5 分以上ずれたリクエストを拒否している。
- 10 秒以内に 2xx を返している。
- `evt_` の ID で重複を排除している。
- 予約の最新の状態を `GET` で取り直している。
