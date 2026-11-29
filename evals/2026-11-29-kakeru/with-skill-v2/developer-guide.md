# Kakeru 予約 API v2 開発者ドキュメント

Kakeru 予約 API（以下、Kakeru API）は、コワーキングスペースや貸し会議室を運営する事業者（以下、オペレーター）が、自社のサイト、アプリ、社内システムから、スペースの空き確認、予約、取消を行うための REST API です。想定する読者は、オペレーター側の Web・アプリ開発者です。この文書は 2026-11-29 時点の v2 を対象にしています。v1 は 2026-03-31 に提供を終了したため、v1 のクライアントは v2 に書き換える必要があります。

エンドポイントごとのパラメーターとレスポンスの詳細は、API リファレンスにあります。

## 目次

- [1. はじめに](#1-はじめに)
- [2. クイックスタート](#2-クイックスタート)
- [3. 認証](#3-認証)
- [4. 予約の流れ](#4-予約の流れ)
- [5. エラー処理とリトライ](#5-エラー処理とリトライ)
- [6. Webhook の受け方](#6-webhook-の受け方)

## 1. はじめに

Kakeru API では、スペースの検索、空き枠の取得、予約の作成・更新・取消、予約の変化を知らせる Webhook の登録ができます。決済は Kakeru 側では扱いません。決済の扱いはオペレーターの契約によって決まり、予約の `amount` は表示と記録のための値です。

### 1.1 リソース

| リソース | ID の接頭辞 | 内容 | API でできること |
|---|---|---|---|
| Space（スペース） | `spc_` | 会議室、ブース、フリー席など、予約できる単位 | 一覧と取得（読み取りのみ） |
| Slot（枠） | `slt_` | スペースの予約できる時間の単位。30 分刻みで、オペレーターの営業時間の設定から自動で作られる | スペースごとの一覧 |
| Reservation（予約） | `rsv_` | 1 つ以上の連続した枠に対する予約 | 作成、一覧、取得、更新、取消 |
| Webhook | `whk_` | 予約などの変化を受け取る URL の登録 | 登録、一覧、削除 |
| Event（イベント） | `evt_` | Webhook で届く 1 件の通知 | Webhook のペイロードで受け取る |

スペースは API から作れません。オペレーターが管理画面（https://console.kakeru.example）で登録します。

### 1.2 環境とベース URL

| 環境 | ベース URL | 特徴 |
|---|---|---|
| 本番 | `https://api.kakeru.example/v2` | 実際の予約が作られる。キーは `kk_live_` で始まる |
| サンドボックス | `https://sandbox.api.kakeru.example/v2` | 決済は発生しない。データは毎日 04:00（日本標準時、JST）にリセットされる。キーは `kk_test_` で始まる。レート制限は毎秒 2 リクエスト |

管理画面では、API キーの発行と Webhook の登録を行います。メンテナンスの予告は https://status.kakeru.example で確認できます。

### 1.3 共通の決まり

| 項目 | 決まり |
|---|---|
| 形式 | リクエストとレスポンスは JSON（UTF-8）。POST と PATCH には `Content-Type: application/json` が必須 |
| 日時 | RFC 3339 の形式で、タイムゾーンを付ける。レスポンスは常に `+09:00`。リクエストは任意のオフセットで送ってよく、Kakeru が JST に変換する |
| 金額 | 整数、単位は円、税込み。フィールド名は `amount` |
| ページの分け方 | カーソル方式。`limit`（1〜100、既定 20）と `starting_after`（前のページの最後の ID）を指定する。レスポンスの `has_more` が `true` の間は、`next_cursor` を使って次のページを取れる |
| バージョン | URL の `/v2` で指定する。さらに `Kakeru-Version: 2026-10-01` のようにヘッダーで日付版を固定できる。ヘッダーを省略すると、アカウントを作成した時点の日付版になる |
| 冪等性 | POST には `Idempotency-Key` ヘッダーを付けられる（5.4 節）。予約の作成では付けるよう強く勧める |
| レート制限 | キーごとに毎秒 10 リクエスト、バーストは 20 リクエストまで（5.3 節） |

### 1.4 SDK とツール

公式の SDK は、Node.js 用の `@kakeru/node`（Node.js 18 以上）と、Python 用の `kakeru`（Python 3.9 以上）です。ほかの言語からは、REST API を直接呼び出します。この文書のコード例は、言語を選ばないよう curl と、依存の少ない Node.js で書いています。

コマンドライン ツール（CLI）の `kakeru` は、`npm i -g @kakeru/cli` でインストールします。Webhook の動作確認での使い方は 6.7 節にあります。

## 2. クイックスタート

サンドボックスで、スペースの検索、枠の取得、予約の作成、確認、取消までを 1 回通して試す手順です。必要なのは curl と、サンドボックスの API キーです。サンドボックスのレート制限は毎秒 2 リクエストなので、コマンドは 1 つずつ実行してください。429 が返ったときは、数秒待ってから同じコマンドを実行し直します。

### 2.1 API キーを作る

1. 管理画面（https://console.kakeru.example）で、［設定］→［API キー］を開きます。
2. サンドボックス用のキー（`kk_test_` で始まる）を発行します。スコープは `spaces:read`、`reservations:read`、`reservations:write` の 3 つを付けます。
3. 表示されたキーの値を保存します。キーの値は発行時に 1 回だけ表示され、あとから確認できません。
4. 端末で、キーとベース URL を環境変数に入れます。

```bash
export KAKERU_API_KEY="kk_test_..."   # 手順 3 で保存したキーの値
export BASE="https://sandbox.api.kakeru.example/v2"
```

### 2.2 スペースを探す

収容人数 4 人以上の会議室を検索します。

```bash
curl -s "$BASE/spaces?type=meeting_room&min_capacity=4" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

レスポンスの例です。

```json
{
  "data": [
    {
      "id": "spc_example01",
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

一覧が空のときは、管理画面でスペースを登録してから、同じコマンドを実行し直してください。以降の手順では、1 件目の `id`（例では `spc_example01`）を使います。

```bash
export SPACE_ID="spc_example01"   # 2.2 節のレスポンスの id
```

### 2.3 空いている枠を取る

予約したい日を決め、その日の空き枠を取得します。開始まで 1 時間以上ある日にしてください。2.6 節の取消は、開始の 1 時間前までしか受け付けられません。

```bash
export DAY="2026-12-01"   # 今日より後の日付に変える

curl -s -G "$BASE/spaces/$SPACE_ID/slots" \
  --data-urlencode "from=${DAY}T00:00:00+09:00" \
  --data-urlencode "to=${DAY}T23:59:59+09:00" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

日時の `+09:00` に含まれる `+` は、URL の中で空白と解釈されます。`--data-urlencode` を付けると、curl が `%2B` に変換します。

レスポンスの一部です。`available_only` の既定値は `true` なので、空いている枠だけが返ります。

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

時間が連続する 2 つの枠（例では 10:00 から 11:00 までの 1 時間）を選び、`id` を環境変数に入れます。

```bash
export SLOT_1="slt_example01"
export SLOT_2="slt_example02"
```

### 2.4 予約を作る

```bash
curl -s -X POST "$BASE/reservations" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: quickstart-$(date +%s)" \
  -d "{
    \"space_id\": \"$SPACE_ID\",
    \"slot_ids\": [\"$SLOT_1\", \"$SLOT_2\"],
    \"customer\": {
      \"name\": \"サンプル株式会社 予約担当\",
      \"email\": \"reserve@example.com\"
    },
    \"attendees\": 4
  }"
```

予約が作られると、HTTP ステータス 201 で、次のようなレスポンスが返ります。`status` は作成した時点で `confirmed` です。

```json
{
  "id": "rsv_example01",
  "space_id": "spc_example01",
  "slot_ids": ["slt_example01", "slt_example02"],
  "start_at": "2026-12-01T10:00:00+09:00",
  "end_at": "2026-12-01T11:00:00+09:00",
  "status": "confirmed",
  "customer": {
    "name": "サンプル株式会社 予約担当",
    "email": "reserve@example.com"
  },
  "attendees": 4,
  "amount": 3000,
  "note": null,
  "metadata": {},
  "created_at": "2026-11-29T14:05:00+09:00",
  "cancelled_at": null
}
```

レスポンスの `id`（例では `rsv_example01`）を環境変数に入れます。

```bash
export RESERVATION_ID="rsv_example01"
```

### 2.5 予約を確かめる

```bash
curl -s "$BASE/reservations/$RESERVATION_ID" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

レスポンスは 2.4 節と同じ予約で、`status` が `confirmed` になっています。

### 2.6 予約を取り消す

取消は DELETE ではなく、`POST /reservations/{reservation_id}/cancel` で行います。履歴を残すためです。

```bash
curl -s -X POST "$BASE/reservations/$RESERVATION_ID/cancel" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"reason": "クイックスタートの確認"}'
```

### 2.7 取消を確かめる

もう一度予約を取得します。

```bash
curl -s "$BASE/reservations/$RESERVATION_ID" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

`status` が `cancelled` に変わり、`cancelled_at` に取消の日時が入っています。取り消した枠はすぐに空きます。サンドボックスのデータは翌日 04:00 にリセットされるので、ほかに片付ける作業はありません。

### 2.8 うまくいかないとき

| 症状 | 原因と対処 |
|---|---|
| 401（`invalid_api_key`） | キーの値の誤りか、環境の取り違えです。`kk_test_` のキーはサンドボックスの URL でだけ使えます。`$BASE` に本番の URL を入れていないか確かめてください |
| 403（`insufficient_scope`） | キーのスコープが足りません。2.1 節の 3 つのスコープを付けたキーを発行し直してください |
| 400（`parameter_invalid`） | 枠の ID が連続していないか、`from` と `to` の範囲が 14 日を超えています |
| 409（`slot_unavailable`） | 選んだ枠がすでに埋まっています。2.3 節に戻って別の枠を選んでください |
| 409（`reservation_not_cancellable`） | 開始まで 1 時間を切っているか、すでに取り消されています。`DAY` を先の日付にして 2.3 節からやり直してください |
| 429（`rate_limited`） | サンドボックスのレート制限（毎秒 2 リクエスト）を超えました。数秒待って再実行してください |

## 3. 認証

Kakeru API は、API キーを `Authorization` ヘッダーに載せて認証します。

```text
Authorization: Bearer kk_live_...
```

### 3.1 キーの種類

キーの先頭の文字列で、使える環境が決まります。

| 接頭辞 | 用途 | 使える URL |
|---|---|---|
| `kk_live_` | 本番 | `https://api.kakeru.example/v2` |
| `kk_test_` | サンドボックス | `https://sandbox.api.kakeru.example/v2` |

本番の URL にテスト用のキーを送ると、401 が返ります。サンドボックスの URL に本番のキーを送ったときも同じです。環境を切り替えるときは、URL とキーを必ず組で切り替えてください。

### 3.2 スコープ

キーには、使える操作を決めるスコープを付けます。発行のときに、アプリケーションが必要とするスコープだけを選ぶと、キーが漏れたときの影響を小さくできます。

| スコープ | 許可する操作 |
|---|---|
| `spaces:read` | スペースと枠の取得 |
| `reservations:read` | 予約の一覧と取得 |
| `reservations:write` | 予約の作成、更新、取消 |
| `webhooks:manage` | Webhook の登録、一覧、削除 |

スコープが足りない操作を呼ぶと、403（`insufficient_scope`）が返ります。

### 3.3 キーの発行と保管

キーは、管理画面の［設定］→［API キー］で発行します。1 つのアカウントで発行できるキーは最大 10 個です。

キーの値は発行時に 1 回だけ表示され、再表示できません。発行の画面で、シークレット管理サービスや環境変数に保存してください。保存し損ねたときは、新しいキーを発行します。

ブラウザやモバイルアプリに埋め込んだキーは、利用者が取り出せます。API の呼び出しは、オペレーターのサーバーから行ってください。

### 3.4 キーを止めずに入れ替える

新しいキーを発行しても、古いキーは「失効」の操作をするまで有効なままです。この性質を使うと、サービスを止めずにキーを入れ替えられます。

1. 管理画面で新しいキーを発行します。古いキーと同じスコープを付けてください。
2. アプリケーションの設定を新しいキーに切り替えて、デプロイします。
3. 新しいキーで API の呼び出しが成功していることを確かめます。
4. 管理画面で古いキーを失効させます。

キーが漏れた疑いがあるときは、手順 1 から 4 を急いで進め、漏れたキーを失効させてください。

## 4. 予約の流れ

予約は、スペースを選び、空き枠を確かめ、枠を指定して作成する、という順で進みます。作成した予約は `confirmed` になり、利用が終わると Kakeru が `completed` か `no_show` に変えます。

### 4.1 スペースを選ぶ

`GET /spaces`（スコープ `spaces:read`）で、予約できるスペースを一覧します。

| クエリ | 内容 |
|---|---|
| `type` | `meeting_room`（会議室）、`booth`（ブース）、`hot_desk`（フリー席）のいずれか |
| `min_capacity` | この人数以上を収容できるスペースに絞る |
| `status` | `active` か `inactive`。既定は `active` |
| `limit`、`starting_after` | ページの分け方（1.3 節） |

スペースの `capacity` は、予約の `attendees` の上限になります。`hourly_rate` は 1 時間あたりの料金（円）です。

### 4.2 空き枠を取得する

`GET /spaces/{space_id}/slots`（スコープ `spaces:read`）は、指定した期間の枠を返します。

| クエリ | 必須 | 内容 |
|---|---|---|
| `from` | はい | 期間の始まり（RFC 3339） |
| `to` | はい | 期間の終わり（RFC 3339）。`from` から最大 14 日。超えると 400（`parameter_invalid`） |
| `available_only` | いいえ | `true` なら空いている枠だけを返す。既定は `true` |

14 日分でも最大 672 件（14 日 × 24 時間 × 2 枠）なので、レスポンスは 1 回で全件が返り、ページの分け方はありません。枠は 30 分刻みで、各枠の `available` が空きを示します。`available_only=false` を付けると、埋まっている枠も含めて返ります。

### 4.3 予約を作る

`POST /reservations`（スコープ `reservations:write`）で、枠を指定して予約を作ります。

| フィールド | 必須 | 内容 |
|---|---|---|
| `space_id` | はい | 予約するスペースの ID |
| `slot_ids` | はい | 枠の ID の配列。1〜16 個（最大 8 時間分）で、時間が連続していること |
| `customer.name` | はい | 利用者の名前 |
| `customer.email` | はい | 利用者のメールアドレス |
| `customer.phone` | いいえ | 利用者の電話番号 |
| `attendees` | はい | 利用人数。スペースの `capacity` 以下 |
| `note` | いいえ | メモ。最大 500 文字 |
| `metadata` | いいえ | オペレーターが自由に使う欄。キーは最大 20 個、値は文字列で 500 文字まで |

成功すると 201 が返り、`status` は `confirmed` です。次の場合はエラーになります。

- `slot_ids` が連続していない、または `attendees` が `capacity` を超えている：400（`parameter_invalid`）
- 枠がほかの予約ですでに埋まっている：409（`slot_unavailable`）

空きの確認と作成のあいだに、ほかの予約が枠を取ることがあります。409 が返ったら、4.2 節の取得からやり直して別の枠を選んでください。同じ枠でリクエストを繰り返しても、結果は変わりません。

予約の作成には `Idempotency-Key` を付けてください。通信が途切れて結果が分からないときも、同じキーで再送すれば、予約が二重に作られるのを防げます（5.4 節）。

自社の予約番号や会員 ID などを Kakeru の予約に結び付けたいときは、`metadata` に入れます。

### 4.4 予約を確かめる、探す

- `GET /reservations/{reservation_id}`（スコープ `reservations:read`）は、1 件の予約を返します。
- `GET /reservations`（スコープ `reservations:read`）は、予約の一覧を返します。`space_id`、`status`、`from`、`to` で絞り込めます。`from` と `to` は、予約の `start_at` に対する条件です。ページの分け方は 1.3 節のとおりです。

### 4.5 予約を更新する

`PATCH /reservations/{reservation_id}` で変えられるのは、`attendees`、`note`、`metadata`、`customer.phone` の 4 つだけです。

予約の時間やスペースは変更できません。変えたいときは、予約を取り消して取り直します。取消の直後に枠が空くので、ほかの予約が先に取る可能性があります。取り直しに失敗しても困らないよう、利用者への確定の連絡は、新しい予約が作れたあとに出してください。

### 4.6 予約を取り消す

`POST /reservations/{reservation_id}/cancel` で予約を取り消します。DELETE ではありません。履歴を残すためです。

| フィールド | 必須 | 内容 |
|---|---|---|
| `reason` | いいえ | 取消の理由。最大 200 文字 |

- 取り消せるのは、予約の開始の 1 時間前までです。
- 取消が済むと `status` が `cancelled` になり、`cancelled_at` に日時が入ります。枠はすぐに空きます。
- 開始の 1 時間前を過ぎた予約や、取消済みの予約を取り消そうとすると、409（`reservation_not_cancellable`）が返ります。

### 4.7 予約の状態

| `status` | 意味 | 変わるきっかけ |
|---|---|---|
| `confirmed` | 予約が確定している | 予約の作成 |
| `cancelled` | 取り消された | 取消の API |
| `completed` | 利用が終わった | 終了時刻のあと、Kakeru が自動で設定 |
| `no_show` | 利用されなかった | 終了時刻のあと、Kakeru が自動で設定 |

`completed` と `no_show` は、チェックイン端末の記録をもとに Kakeru が付けます。API から変更できません。予約の状態の変化は、Webhook で受け取れます（6 章）。

## 5. エラー処理とリトライ

エラーは、HTTP ステータスと JSON の本文で返ります。429、500、503 はリトライでき、400 番台のほかのエラーはリトライしても結果が変わりません。この見分け方とリトライの実装を、本文の読み方とあわせて示します。

### 5.1 エラーの形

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
| `type` | エラーの大きな分類 |
| `code` | エラーの種類。アプリケーションの分岐には、この値を使う |
| `message` | 説明文。英語で固定されており、日本語になる予定はない |
| `param` | 原因になったパラメーター名（含まれるとき） |
| `request_id` | リクエストごとの ID |

利用者の画面にエラーを出すときは、`message` をそのまま表示せず、`code` に応じてアプリケーション側で用意した日本語の文言を出してください。`request_id` はログに残します。障害の調査で、該当のリクエストを特定する手がかりになります。

### 5.2 エラーの一覧と対処

| HTTP | `type` | `code` | 原因 | リトライ | 対処 |
|---|---|---|---|---|---|
| 400 | `invalid_request` | `parameter_missing` | 必須のパラメーターがない | しない | リクエストを直す |
| 400 | `invalid_request` | `parameter_invalid` | 値が不正。`slot_ids` が連続していない、`attendees` が `capacity` を超えている、期間が 14 日を超えている、など | しない | リクエストを直す |
| 401 | `authentication_error` | `invalid_api_key` | キーが不正か、環境が違う（3.1 節） | しない | キーと URL を確かめる |
| 403 | `permission_error` | `insufficient_scope` | キーのスコープが足りない | しない | スコープを付けたキーを使う（3.2 節） |
| 404 | `invalid_request` | `resource_not_found` | 指定した ID のリソースがない | しない | ID を確かめる |
| 409 | `invalid_request` | `slot_unavailable` | 枠が埋まっている | しない | 別の枠を選ぶ（4.3 節） |
| 409 | `invalid_request` | `reservation_not_cancellable` | 開始の 1 時間前を過ぎた、または取消済み | しない | 利用者に取消できないことを伝える（4.6 節） |
| 422 | `invalid_request` | `idempotency_key_reused` | 同じ `Idempotency-Key` で、中身の違うリクエストを送った | しない | 別のキーを使う（5.4 節） |
| 429 | `rate_limit` | `rate_limited` | レート制限を超えた | する | `Retry-After` の秒数だけ待つ（5.3 節） |
| 500 | `api_error` | `internal_error` | Kakeru 側の障害 | する | 指数バックオフで再試行する |
| 503 | `api_error` | `maintenance` | メンテナンス中 | する | 指数バックオフで再試行する。予告は https://status.kakeru.example で確認する |

400、401、403、404、409、422 は、リクエストの中身か状態に原因があります。同じリクエストを送り直しても結果は変わらないので、リトライしないでください。とくに 409 は、リトライしても成功しません。

### 5.3 レート制限と 429

レート制限は、キーごとに毎秒 10 リクエストで、20 リクエストまでのバーストを許します。サンドボックスは毎秒 2 リクエストです。すべてのレスポンスに、次のヘッダーが付きます。

| ヘッダー | 内容 |
|---|---|
| `X-RateLimit-Limit` | 制限の値 |
| `X-RateLimit-Remaining` | 残りのリクエスト数 |
| `X-RateLimit-Reset` | 制限が戻る時刻（UNIX 秒） |

制限を超えると 429 が返り、`Retry-After`（秒）が付きます。`Retry-After` の秒数が過ぎるまで、そのキーでリクエストを送らないでください。

### 5.4 冪等性キーで安全に再送する

冪等性とは、同じリクエストを何回送っても、結果が 1 回分になる性質です。`Idempotency-Key` を付けた POST は、再送しても予約が二重に作られません。

- キーには、リクエストごとに一意な文字列（UUID など）を使います。
- キーは 24 時間有効です。
- 同じキーで中身が違うリクエストを送ると、422（`idempotency_key_reused`）が返ります。
- 再送のときは、最初のリクエストと同じキー、同じ本文を使ってください。

通信がタイムアウトして、サーバーが予約を作ったかどうか分からないときは、同じキーでそのまま再送します。キーを付けずに再送すると、予約が 2 件できるおそれがあります。

### 5.5 リトライの実装

リトライするのは、429、500、503 と、通信の失敗です。待つ時間は指数バックオフ（1 秒、2 秒、4 秒のように倍に伸ばす）にして、回数は最大 5 回程度に収めてください。429 のときは、`Retry-After` の秒数を優先します。

```js
// Node.js 18 以上。fetch は標準で使える。
const BASE = "https://sandbox.api.kakeru.example/v2";
const RETRYABLE = new Set([429, 500, 503]);
const MAX_RETRIES = 5;

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export async function kakeruRequest(method, path, { body, idempotencyKey } = {}) {
  const headers = { Authorization: `Bearer ${process.env.KAKERU_API_KEY}` };
  if (body) headers["Content-Type"] = "application/json";
  if (idempotencyKey) headers["Idempotency-Key"] = idempotencyKey;

  for (let attempt = 0; ; attempt++) {
    let res;
    try {
      res = await fetch(`${BASE}${path}`, {
        method,
        headers,
        body: body ? JSON.stringify(body) : undefined,
      });
    } catch (networkError) {
      if (attempt >= MAX_RETRIES) throw networkError;
      await sleep(backoffMs(attempt));
      continue;
    }

    if (res.ok) return res.json();

    const payload = await res.json().catch(() => ({}));
    const error = payload.error ?? {};

    if (!RETRYABLE.has(res.status) || attempt >= MAX_RETRIES) {
      const err = new Error(`${res.status} ${error.code ?? "unknown"}`);
      err.status = res.status;
      err.code = error.code;
      err.requestId = error.request_id;
      throw err;
    }

    const retryAfter = Number(res.headers.get("Retry-After"));
    await sleep(retryAfter > 0 ? retryAfter * 1000 : backoffMs(attempt));
  }
}

// 1 秒、2 秒、4 秒…に、最大 1 秒のばらつきを足す。
function backoffMs(attempt) {
  return 1000 * 2 ** attempt + Math.random() * 1000;
}
```

予約を作る呼び出しの例です。

```js
import { randomUUID } from "node:crypto";

// 再送のたびに新しいキーを作らないよう、リクエストの前に 1 回だけ作る。
const idempotencyKey = randomUUID();

const reservation = await kakeruRequest("POST", "/reservations", {
  idempotencyKey,
  body: {
    space_id: "spc_example01",
    slot_ids: ["slt_example01", "slt_example02"],
    customer: { name: "サンプル株式会社 予約担当", email: "reserve@example.com" },
    attendees: 4,
  },
});
```

一定の回数を超えても 500 や 503 が続くときは、Kakeru 側の障害かメンテナンスの可能性があります。https://status.kakeru.example を確認してください。予約の画面には、あとで再実行してもらうよう案内する文言を出してください。

## 6. Webhook の受け方

Webhook を登録すると、予約の作成や取消などの変化が、オペレーターのサーバーに HTTP の POST で届きます。予約の状態を定期的に問い合わせる必要がなくなり、`completed` や `no_show` のように Kakeru が自動で付ける状態も受け取れます。

### 6.1 登録する

管理画面か API で登録します。API では `POST /webhooks`（スコープ `webhooks:manage`）に、受け取る URL と、受け取るイベントの種類を渡します。

```bash
curl -s -X POST "$BASE/webhooks" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com/webhooks/kakeru",
    "events": ["reservation.created", "reservation.cancelled"]
  }'
```

- 受け取る URL は https に限ります。
- 登録できる Webhook は、最大 5 個です。
- 登録した Webhook は、`GET /webhooks` で一覧し、`DELETE /webhooks/{webhook_id}` で削除します。
- 登録のレスポンスには、署名の検証に使うシークレット（`whsec_` で始まる）が入ります。シークレットが返るのは登録時の 1 回だけなので、その場で保存してください。

### 6.2 イベントの種類

| イベント | 届くとき |
|---|---|
| `reservation.created` | 予約が作られた |
| `reservation.updated` | 予約が更新された |
| `reservation.cancelled` | 予約が取り消された |
| `reservation.completed` | 予約の利用が終わった |
| `reservation.no_show` | 予約が利用されなかった |
| `space.updated` | スペースの情報が更新された |

### 6.3 ペイロード

通知の本文は JSON で、`data.object` に対象のリソースが入ります。

```json
{
  "id": "evt_example01",
  "type": "reservation.created",
  "created_at": "2026-11-29T14:05:01+09:00",
  "data": {
    "object": {
      "id": "rsv_example01",
      "space_id": "spc_example01",
      "slot_ids": ["slt_example01", "slt_example02"],
      "start_at": "2026-12-01T10:00:00+09:00",
      "end_at": "2026-12-01T11:00:00+09:00",
      "status": "confirmed",
      "customer": {
        "name": "サンプル株式会社 予約担当",
        "email": "reserve@example.com"
      },
      "attendees": 4,
      "amount": 3000,
      "note": null,
      "metadata": {},
      "created_at": "2026-11-29T14:05:00+09:00",
      "cancelled_at": null
    }
  }
}
```

### 6.4 署名を検証する

Webhook の URL は外部に公開されているので、届いた通知が Kakeru から送られたものか、署名で確かめてください。署名は `Kakeru-Signature` ヘッダーに入っています。

```text
Kakeru-Signature: t=1795000000,v1=5257a869e7ecebeda32affa62cdca3fa51cad7e77a0e56ff536d0ce8e108d8bd
```

| 部分 | 内容 |
|---|---|
| `t` | 署名した時刻（UNIX 秒） |
| `v1` | 署名の値（16 進数）。`<t>.<生のリクエストボディ>` という文字列を、Webhook のシークレットを鍵にした HMAC-SHA256（鍵付きのハッシュ）で計算した値 |

検証の手順です。

1. ヘッダーから `t` と `v1` を取り出します。
2. `t` が現在の時刻から 5 分以上ずれていたら、通知を拒否します。古い通知の再送による攻撃（リプレイ攻撃）を防ぐためです。
3. `<t>.<生のリクエストボディ>` を、シークレットを鍵に HMAC-SHA256 で計算し、16 進数にします。
4. 計算した値と `v1` を比べます。一致しなければ拒否します。

「生のリクエストボディ」は、JSON として解析する前の、届いたままのバイト列です。解析してから文字列に戻すと、空白やキーの順序が変わり、署名が一致しません。

Node.js（Express）の例です。ルートごとに `express.raw()` を使い、本文を解析せずに受け取っています。

```js
import express from "express";
import crypto from "node:crypto";

const app = express();
const SECRET = process.env.KAKERU_WEBHOOK_SECRET; // whsec_ で始まる値
const TOLERANCE_SECONDS = 5 * 60;

export function verifySignature(rawBody, header, secret, nowSeconds) {
  const parts = Object.fromEntries(
    String(header ?? "").split(",").map((part) => part.trim().split("=")),
  );
  const t = Number(parts.t);
  if (!Number.isFinite(t) || !parts.v1) return false;
  if (Math.abs(nowSeconds - t) > TOLERANCE_SECONDS) return false;

  const expected = crypto
    .createHmac("sha256", secret)
    .update(`${t}.`)
    .update(rawBody)
    .digest("hex");

  const a = Buffer.from(expected);
  const b = Buffer.from(parts.v1);
  return a.length === b.length && crypto.timingSafeEqual(a, b);
}

app.post("/webhooks/kakeru", express.raw({ type: "application/json" }), (req, res) => {
  const ok = verifySignature(
    req.body, // Buffer（生のリクエストボディ）
    req.get("Kakeru-Signature"),
    SECRET,
    Math.floor(Date.now() / 1000),
  );
  if (!ok) return res.sendStatus(400);

  const event = JSON.parse(req.body.toString("utf8"));
  // 処理は後ろのキューに任せ、先に 2xx を返す（6.5 節）
  enqueue(event);
  res.sendStatus(200);
});
```

`enqueue` は、イベントを非同期に処理するための関数です。実装はアプリケーションごとに用意してください。

### 6.5 応答の返し方と再送

受け取り側は、10 秒以内に 2xx を返してください。10 秒以内に返らなかった通知と、2xx 以外を返した通知は、Kakeru が再送します。

| 回 | 再送までの間隔 |
|---|---|
| 1 回目 | 1 分 |
| 2 回目 | 5 分 |
| 3 回目 | 30 分 |
| 4 回目 | 2 時間 |
| 5 回目 | 6 時間 |
| 6 回目 | 12 時間 |
| 7 回目 | 24 時間 |

7 回の再送がすべて失敗すると、その Webhook は自動で無効になり、管理者にメールが届きます。無効になると通知が届かなくなるので、受け取り側の処理に時間がかかる場合は、検証と保存だけを済ませて 2xx を返し、本処理は後から行ってください。

### 6.6 重複と順序に備える

Webhook は、次の 2 つを前提に作ってください。

- 同じ通知が重複して届くことがあります。イベントの `id`（`evt_`）を保存しておき、処理済みの `id` は捨てます。
- 通知の順序は保証されません。`reservation.cancelled` が `reservation.updated` より先に届くこともあります。

通知の `data.object` は、その時点の予約の内容です。順序が入れ替わっても最新の状態を扱えるよう、通知を受けたら `GET /reservations/{reservation_id}` で予約を取り直し、その結果をもとに処理するのが確実です。

### 6.7 ローカルで試す

CLI の `kakeru listen` を使うと、サンドボックスの Webhook を手元の開発サーバーに転送できます。公開の URL を用意しなくても、受け取り側の処理を試せます。

```bash
npm i -g @kakeru/cli
kakeru listen --forward-to localhost:3000/webhooks
```

`--forward-to` には、手元で動かしている受け取り側のパスを指定します。
