# Kakeru 予約 API v2 開発者ドキュメント

Kakeru 予約 API（以下、Kakeru API）は、コワーキングスペースや貸し会議室を運営する事業者（以下、オペレーター）が、自社のサイト、アプリ、社内システムからスペースの空き確認、予約、取消を行うための REST API です。このドキュメントは 2026 年 11 月 29 日時点の v2 の仕様に基づきます。v1 は 2026 年 3 月 31 日に提供を終了したため、v1 を使っていた場合は、このドキュメントに沿って v2 で実装し直してください。

エンドポイントごとのパラメーターとレスポンスの詳細は、API リファレンスにあります。

## 目次

1. [はじめに](#intro)
2. [クイックスタート](#quickstart)
3. [認証](#auth)
4. [予約の流れ](#reservation-flow)
5. [エラー処理とリトライ](#errors)
6. [Webhook の受け方](#webhook)

<a id="intro"></a>

## 1. はじめに

### 1.1 環境

Kakeru API には、本番とサンドボックスの 2 つの環境があります。API キーの発行と Webhook の登録は、どちらの環境でも管理画面で行います。

| 環境 | ベース URL | API キーの接頭辞 | 特徴 |
|---|---|---|---|
| 本番 | `https://api.kakeru.example/v2` | `kk_live_` | 実際の予約が作られる |
| サンドボックス | `https://sandbox.api.kakeru.example/v2` | `kk_test_` | 決済は発生しない。データは毎日 04:00（日本時間）にリセットされる。リクエストは毎秒 2 リクエストまで |

管理画面は `https://console.kakeru.example` です。

### 1.2 リソース

Kakeru API が扱うリソースは次の 4 つです。ID には、リソースの種類を示す接頭辞が付きます。

| リソース | ID の接頭辞 | 内容 | API からの操作 |
|---|---|---|---|
| Space（スペース） | `spc_` | 会議室、ブース、フリー席など、予約できる単位 | 読み取りのみ。登録はオペレーターが管理画面で行う |
| Slot（枠） | `slt_` | スペースの予約できる時間の単位（30 分刻み）。オペレーターの営業時間の設定から自動で作られる | 読み取りのみ |
| Reservation（予約） | `rsv_` | 1 つのスペースの、連続した枠に対する予約 | 作成、取得、一覧、更新、取消 |
| Webhook | `whk_` | 予約などの変化を、オペレーターのサーバーへ送る設定 | 登録、一覧、削除 |

Webhook で送られるイベントの ID には `evt_` が付きます。

### 1.3 共通の決まり

| 項目 | 決まり |
|---|---|
| 形式 | リクエストとレスポンスは JSON（UTF-8）です。POST と PATCH には `Content-Type: application/json` が必要です |
| 日時 | RFC 3339 の形式で、タイムゾーンを付けます。レスポンスの日時は常に `+09:00` です。リクエストでは任意のオフセットを使え、Kakeru が日本時間に変換します |
| 金額 | 税込みの整数で、単位は円です。フィールド名は `amount` です |
| 一覧のページ分け | カーソル方式です。`limit`（1〜100、既定 20）で件数を指定し、次のページは、前のページの最後の ID を `starting_after` に渡して取得します。レスポンスの `has_more` が `true` の間、次のページがあります |
| バージョン | URL の `/v2` で指定します。`Kakeru-Version: 2026-10-01` のようにヘッダーで日付版を固定することもできます。ヘッダーを省略すると、アカウントを作成した時点の日付版になります |

一覧のレスポンスは、要素の配列を `data` に入れ、`has_more` と `next_cursor` を添えます。

### 1.4 SDK と CLI

公式の SDK は、Node.js 用（`@kakeru/node`、Node 18 以上）と Python 用（`kakeru`、Python 3.9 以上）があります。ほかの言語では、REST API を直接呼んでください。このドキュメントのコードは、どの言語でも読み替えやすいよう、curl と Node.js の標準機能で書いています。

CLI の `kakeru` コマンドは、`npm i -g @kakeru/cli` でインストールします。Webhook の受信を手元で試す使い方は、[6.6 手元の開発環境で受け取る](#webhook-local)にあります。

<a id="quickstart"></a>

## 2. クイックスタート

この章の手順で、サンドボックスにおけるスペースの確認、枠の確認、予約の作成、予約の確認、取消までを一巡できます。コマンドは bash と curl で書いてあります。

サンドボックスは毎秒 2 リクエストまでなので、コマンドは 1 つずつ実行してください。データは毎日 04:00（日本時間）にリセットされるため、試した予約が残ることはありません。

### 2.1 API キーを発行する

1. 管理画面（`https://console.kakeru.example`）の［設定］→［API キー］を開きます。
2. サンドボックス用のキーを発行します。スコープは `spaces:read`、`reservations:read`、`reservations:write` の 3 つを付けます。後の手順で使う操作は、この 3 つでそろいます。
3. 表示された `kk_test_` で始まるキーを、その場でコピーします。値が表示されるのは発行時の 1 回だけで、あとから見直すことはできません。
4. ターミナルで、キーとベース URL を環境変数に入れます。

```bash
export KAKERU_API_KEY='kk_test_ここに発行したキーを貼る'
export KAKERU_BASE='https://sandbox.api.kakeru.example/v2'
```

### 2.2 スペースを確認する

会議室のスペースを一覧するには、次のコマンドを実行してください。

```bash
curl -s "$KAKERU_BASE/spaces?type=meeting_room" \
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
      "hourly_rate": 4000,
      "status": "active",
      "created_at": "2026-04-01T10:00:00+09:00"
    }
  ],
  "has_more": false,
  "next_cursor": null
}
```

サンドボックスのデータは、例とは異なる場合があります。実際のレスポンスから使いたいスペースの `id` を選び、環境変数に入れてください。以降の例は、`spc_example01` として書いています。

```bash
export SPACE_ID='spc_example01'
```

### 2.3 空いている枠を確認する

2026 年 12 月 1 日の 10:00 から 11:00 までの枠を取得するには、次のコマンドを実行してください。日時の `+09:00` に含まれる `+` は URL では別の意味を持つため、curl の `--data-urlencode` で符号化しています。

```bash
curl -s -G "$KAKERU_BASE/spaces/$SPACE_ID/slots" \
  --data-urlencode "from=2026-12-01T10:00:00+09:00" \
  --data-urlencode "to=2026-12-01T11:00:00+09:00" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

レスポンスの例です。枠は 30 分刻みで、`available_only` の既定が `true` なので、空いている枠だけが返ります。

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

予約するのは、連続した枠です。ここでは `slt_example01` と `slt_example02` の 2 枠（1 時間）を使います。実際のレスポンスから、連続した 2 枠の `id` を選び、環境変数に入れてください。

```bash
export SLOT_1='slt_example01'
export SLOT_2='slt_example02'
```

取消は開始の 1 時間前までしかできません。開始まで 1 時間以上ある枠を選び、例の日付がすでに過ぎているときは、`from` と `to` を先の日付に変えてください。そうしないと、[2.6](#quickstart-cancel) の取消が通りません。

### 2.4 予約を作る

`Idempotency-Key` ヘッダーに、リクエストごとに決めた一意の文字列を入れてください。通信が途中で切れて結果が分からないときに、同じキーで送り直しても、予約が二重に作られません。仕組みは [5.4 Idempotency-Key で二重の作成を防ぐ](#idempotency)にあります。クイックスタートをやり直すときは、値を変えてください。

```bash
curl -s -X POST "$KAKERU_BASE/reservations" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: quickstart-0001" \
  -d @- <<EOF
{
  "space_id": "$SPACE_ID",
  "slot_ids": ["$SLOT_1", "$SLOT_2"],
  "customer": {
    "name": "サンプル 太郎",
    "email": "taro@example.com"
  },
  "attendees": 4,
  "note": "サンプル株式会社 定例会議"
}
EOF
```

作成に成功すると、ステータス コード 201 で予約が返ります。`status` は `confirmed` です。

```json
{
  "id": "rsv_example01",
  "space_id": "spc_example01",
  "slot_ids": ["slt_example01", "slt_example02"],
  "start_at": "2026-12-01T10:00:00+09:00",
  "end_at": "2026-12-01T11:00:00+09:00",
  "status": "confirmed",
  "customer": {
    "name": "サンプル 太郎",
    "email": "taro@example.com"
  },
  "attendees": 4,
  "amount": 4000,
  "note": "サンプル株式会社 定例会議",
  "metadata": {},
  "created_at": "2026-11-29T15:20:00+09:00",
  "cancelled_at": null
}
```

返ってきた予約の `id` を環境変数に入れてください。

```bash
export RESERVATION_ID='rsv_example01'
```

### 2.5 予約を確認する

```bash
curl -s "$KAKERU_BASE/reservations/$RESERVATION_ID" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

2.4 と同じ内容の予約が返れば、予約は作られています。

<a id="quickstart-cancel"></a>

### 2.6 予約を取り消す

取消は `DELETE` ではなく、`POST` の `cancel` で行います。履歴を残すためです。`reason` は任意で、200 文字までです。

```bash
curl -s -X POST "$KAKERU_BASE/reservations/$RESERVATION_ID/cancel" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"reason": "クイックスタートの確認"}'
```

もう一度 2.5 のコマンドで取得すると、`status` が `cancelled` に変わり、`cancelled_at` に取消の時刻が入っています。枠はすぐに空き、2.3 のコマンドで再び返るようになります。

### 2.7 片付けと次の手順

サンドボックスの予約は取消済みで、データも翌朝にリセットされるため、ほかに片付けるものはありません。キーが不要になったときは、管理画面で失効させてください。

本番で使うときは、本番用のキー（`kk_live_` で始まる）を発行し、ベース URL を `https://api.kakeru.example/v2` に変えてください。サンドボックス用のキーを本番の URL に送ると 401 が返ります。逆の組み合わせも同じです。次は、[3 章 認証](#auth)でキーの管理を確かめ、[5 章 エラー処理とリトライ](#errors)で、失敗したときの扱いを決めてください。

<a id="auth"></a>

## 3. 認証

Kakeru API は API キーで認証します。リクエストごとに、キーを `Authorization` ヘッダーに入れて送ってください。

```http
Authorization: Bearer kk_live_xxxxxxxxxxxxxxxx
```

### 3.1 キーの種類

キーの接頭辞が、使える環境を決めます。

| 接頭辞 | 用途 | 送る先 |
|---|---|---|
| `kk_live_` | 本番 | `https://api.kakeru.example/v2` |
| `kk_test_` | サンドボックス | `https://sandbox.api.kakeru.example/v2` |

本番のキーをサンドボックスへ送ると 401 になります。サンドボックスのキーを本番へ送った場合も 401 です。レスポンスの `code` は `invalid_api_key` になります。

### 3.2 スコープ

キーを発行するときに、そのキーで許可する操作をスコープで選んでください。リクエストの操作がキーのスコープに含まれないと、403 と `insufficient_scope` が返ります。

| スコープ | 許可される操作 |
|---|---|
| `spaces:read` | スペースの取得と一覧、枠の取得 |
| `reservations:read` | 予約の取得と一覧 |
| `reservations:write` | 予約の作成 |
| `webhooks:manage` | Webhook の登録、一覧、削除 |

サーバーごとに、必要な操作だけを付けたキーを分けてください。キーが漏えいしたときの影響を絞れます。たとえば、空き状況の表示だけを行うサーバーのキーには `spaces:read` だけを付けます。

### 3.3 キーの発行と保管

キーは管理画面の［設定］→［API キー］で発行します。

- 発行できるキーは、1 アカウントにつき最大 10 個です。
- キーの値が表示されるのは、発行時の 1 回だけです。再表示できないため、その場で、シークレットを保管する仕組み（環境変数、シークレット管理のサービスなど）へ保存してください。
- キーは、自社のサーバーで保管してください。ブラウザーやアプリのコードに入れると、利用者がキーを取り出せます。自社サイトの画面から使うときは、画面から自社のサーバーを呼び、そのサーバーが Kakeru API を呼ぶ構成にします。

### 3.4 キーを入れ替える

新しいキーを発行しても、古いキーは失効の操作をするまで使えます。この性質を使うと、止めずに入れ替えられます。

1. 新しいキーを発行します。
2. 新しいキーを、利用するサーバーへ配ります。
3. すべてのサーバーが新しいキーに切り替わったことを確かめます。
4. 管理画面で、古いキーを失効させます。

キーが漏えいした疑いがあるときは、手順 1〜3 を終えるのを待たず、先にそのキーを失効させてください。

<a id="reservation-flow"></a>

## 4. 予約の流れ

予約は、スペースの選択、枠の確認、予約の作成の順に進み、必要に応じて更新や取消が加わります。予約の作成までの最短の手順は、[2 章 クイックスタート](#quickstart)にあります。

### 4.1 状態の移り変わり

予約の `status` は、次の 4 つのどれかです。

| status | 意味 | 変わり方 |
|---|---|---|
| `confirmed` | 確定済み | 作成した時点でこの状態になります |
| `cancelled` | 取消済み | 取消のエンドポイントを呼ぶと、`confirmed` から変わります |
| `completed` | 利用済み | 終了時刻のあとに、Kakeru が自動で付けます |
| `no_show` | 利用なし | 終了時刻のあとに、Kakeru が自動で付けます |

`completed` と `no_show` は、チェックイン端末の記録をもとに Kakeru が決めるので、API から変更できません。状態の変化は、[6 章 Webhook の受け方](#webhook)のイベントで受け取れます。

予約の作成で決済は行われません。決済の扱いはオペレーターの契約によって決まり、Kakeru は扱いません。`amount` は、表示と記録のための値です。

### 4.2 空きを確認する

スペースの一覧（`GET /spaces`、スコープ `spaces:read`）で、予約できるスペースを絞り込んでください。

| クエリ | 内容 |
|---|---|
| `type` | `meeting_room`、`booth`、`hot_desk` のどれか |
| `min_capacity` | この人数以上を収容できるスペース |
| `status` | `active` または `inactive`。既定は `active` |

スペースが決まったら、枠の一覧（`GET /spaces/{space_id}/slots`、スコープ `spaces:read`）を取得してください。

- `from` と `to` は必須で、範囲は最大 14 日です。超えると 400 の `parameter_invalid` が返ります。
- `available_only` の既定は `true` で、空いている枠だけを返します。埋まった枠も含めて表示したいときは `false` を指定すると、`available` で見分けられます。
- ページ分けはありません。14 日分でも最大 672 件なので、1 回で全件が返ります。

### 4.3 予約を作る

`POST /reservations`（スコープ `reservations:write`）を呼び、次の値を送ってください。

| フィールド | 必須 | 説明 |
|---|---|---|
| `space_id` | 必須 | 予約するスペースの ID |
| `slot_ids` | 必須 | 予約する枠の ID の配列。連続した枠を 1〜16 個（最大 8 時間）指定します |
| `customer.name` | 必須 | 利用者の名前 |
| `customer.email` | 必須 | 利用者のメールアドレス |
| `attendees` | 必須 | 利用人数。スペースの `capacity` 以下にします |
| `customer.phone` | 任意 | 利用者の電話番号 |
| `note` | 任意 | 備考。500 文字まで |
| `metadata` | 任意 | オペレーターが自由に使える欄。キーは 20 個まで、値は 500 文字までの文字列です |

送った値が条件を満たさないと、400 の `parameter_invalid` か `parameter_missing` が返り、`param` に問題のあるフィールドの名前が入ります。たとえば、`slot_ids` が連続していないとき、`attendees` が `capacity` を超えるときが当てはまります。

作成のリクエストには、`Idempotency-Key` を付けてください。通信の失敗で結果が分からないときに、同じキーで送り直せば、予約が二重にならないためです（[5.4 Idempotency-Key で二重の作成を防ぐ](#idempotency)）。

#### 枠が先に埋まったとき

枠の確認から予約の作成までの間に、ほかの予約で枠が埋まることがあります。そのときは 409 の `slot_unavailable` が返ります。同じリクエストを送り直しても結果は変わらないので、枠の一覧を取り直し、利用者に別の枠を選んでもらってください。

### 4.4 予約を確認する

- 1 件の取得は `GET /reservations/{reservation_id}` です。
- 一覧は `GET /reservations` です。`space_id`、`status`、`from`、`to` で絞り込めます。`from` と `to` は、予約の `start_at` に対して適用されます。

どちらも、スコープは `reservations:read` です。たとえば、あるスペースの 12 月の確定済みの予約は、次のとおり取得します。

```bash
curl -s -G "$KAKERU_BASE/reservations" \
  --data-urlencode "space_id=spc_example01" \
  --data-urlencode "status=confirmed" \
  --data-urlencode "from=2026-12-01T00:00:00+09:00" \
  --data-urlencode "to=2026-12-31T23:59:59+09:00" \
  -H "Authorization: Bearer $KAKERU_API_KEY"
```

### 4.5 予約を更新する

`PATCH /reservations/{reservation_id}` で変えられるのは、`attendees`、`note`、`metadata`、`customer.phone` の 4 つだけです。

```bash
curl -s -X PATCH "$KAKERU_BASE/reservations/$RESERVATION_ID" \
  -H "Authorization: Bearer $KAKERU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"attendees": 6, "note": "参加者が増えたため変更"}'
```

時間やスペースは更新できません。変えるときは、予約を取り消してから、新しく作り直してください。

- 別の枠への変更は、新しい予約を先に作り、成功を確かめてから元の予約を取り消してください。先に取り消すと、新しい枠を取れなかったときに、元の枠も失います。
- 元の予約と重なる枠への変更は、先に取り消さないと新しい予約が 409 の `slot_unavailable` になります。取り消した枠はすぐに空くので、ほかの予約に取られる前に、続けて作成してください。

### 4.6 予約を取り消す

予約の取消には、`POST /reservations/{reservation_id}/cancel` を使ってください。`DELETE` ではありません。取消後も、予約は `status` が `cancelled` の履歴として残ります。

- 取消ができるのは、予約の開始時刻の 1 時間前までです。
- 開始 1 時間前を切った予約と、すでに取消済みの予約は、409 の `reservation_not_cancellable` になります。
- `reason` に、取消の理由を 200 文字まで入れられます。任意です。
- 取消に成功すると、`status` が `cancelled` になり、`cancelled_at` に時刻が入ります。枠はすぐに空きます。

開始 1 時間前を切った予約の取消は、API からはできません。その場合の扱いは、オペレーターの運用で決めてください。

<a id="errors"></a>

## 5. エラー処理とリトライ

Kakeru API は、失敗したリクエストに 4xx か 5xx のステータス コードと、JSON のエラーを返します。429、500、503 は、待ってから送り直すと成功することがあります。そのほかの 4xx は、リクエストか設定を直さない限り、同じ結果になります。画面に出す文言は、`code` で決めてください。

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
| `type` | エラーの大分類 |
| `code` | エラーの種類。プログラムの分岐には、この値を使います |
| `message` | 英語の説明文。日本語にする予定はありません |
| `param` | 原因になったパラメーター名 |
| `request_id` | リクエストの識別子 |

`message` は英語で固定されているため、利用者に見せる文言は、`code` ごとに自社のアプリで持ってください。`request_id` はログに残すと、失敗したリクエストを後から特定できます。

### 5.2 エラーの種類と対処

| type | ステータス コード | code | 意味 | リトライ | 対処 |
|---|---|---|---|---|---|
| `invalid_request` | 400 | `parameter_missing` | 必須のパラメーターがない | しない | リクエストを直す |
| `invalid_request` | 400 | `parameter_invalid` | パラメーターの値が不正 | しない | リクエストを直す。`param` に原因の名前が入る |
| `invalid_request` | 404 | `resource_not_found` | 指定したリソースがない | しない | ID を確かめる |
| `invalid_request` | 409 | `slot_unavailable` | 枠が埋まった | しない | 枠を取り直し、別の枠を選んでもらう |
| `invalid_request` | 409 | `reservation_not_cancellable` | 開始 1 時間前を切った、または取消済み | しない | 利用者に取消できないことを伝える |
| `invalid_request` | 422 | `idempotency_key_reused` | 同じ `Idempotency-Key` で、内容の違うリクエストを送った | しない | 内容を変えるなら、新しいキーを使う |
| `authentication_error` | 401 | `invalid_api_key` | API キーが正しくない、または環境が違う | しない | キーと送り先の環境を確かめる |
| `permission_error` | 403 | `insufficient_scope` | キーのスコープが足りない | しない | 必要なスコープを付けたキーに替える |
| `rate_limit` | 429 | `rate_limited` | リクエストが多すぎる | する | `Retry-After` の秒数を待つ |
| `api_error` | 500 | `internal_error` | Kakeru 側の障害 | する | 待ってから送り直す |
| `api_error` | 503 | `maintenance` | メンテナンス中 | する | 待ってから送り直す。予告は `status.kakeru.example` に載る |

400、401、403、404、409、422 は、同じリクエストを送り直しても同じ結果になります。リクエストか設定を直してください。

### 5.3 リトライの方針

リトライするのは、429、500、503 だけです。待ち時間は指数バックオフで伸ばし、回数は最大 5 回ほどにします。

1. 429 では、レスポンスの `Retry-After`（秒）が分かるので、その秒数を待ちます。
2. 500 と 503 では、待ち時間を 1 秒、2 秒、4 秒、8 秒、16 秒のように倍々にします。複数のクライアントが同じ瞬間に再送して重ならないよう、待ち時間にランダムな揺らぎを加えます。
3. 5 回リトライしても成功しないときは、失敗として扱い、`request_id` をログに残します。

通信が途中で切れたり、タイムアウトしたりして、結果が分からない場合もリトライの対象です。POST では、元のリクエストと同じ `Idempotency-Key` を付けて送り直してください。

Node.js 18 以上の標準の `fetch` で書いた例です。待ち時間の基準（1 秒）と上限は、このコードの設定であり、Kakeru の指定ではありません。

```js
const RETRYABLE = new Set([429, 500, 503]);
const MAX_RETRIES = 5;

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export async function kakeruFetch(path, options = {}) {
  const url = `${process.env.KAKERU_BASE}${path}`;
  const init = {
    ...options,
    headers: {
      Authorization: `Bearer ${process.env.KAKERU_API_KEY}`,
      "Content-Type": "application/json",
      ...options.headers,
    },
  };

  for (let attempt = 0; ; attempt++) {
    let res;
    try {
      res = await fetch(url, init);
    } catch (networkError) {
      // 通信の失敗。POST では、同じ Idempotency-Key のまま送り直す
      if (attempt >= MAX_RETRIES) throw networkError;
      await sleep(backoff(attempt));
      continue;
    }

    if (res.ok) return res.json();

    const body = await res.json().catch(() => ({}));
    if (!RETRYABLE.has(res.status) || attempt >= MAX_RETRIES) {
      const err = new Error(body.error?.code ?? `HTTP ${res.status}`);
      err.status = res.status;
      err.requestId = body.error?.request_id;
      throw err;
    }

    const retryAfter = Number(res.headers.get("Retry-After"));
    await sleep(retryAfter > 0 ? retryAfter * 1000 : backoff(attempt));
  }
}

// 1 秒、2 秒、4 秒… に、半分から全体の範囲のランダムな揺らぎを掛ける。上限は 30 秒
function backoff(attempt) {
  const base = Math.min(1000 * 2 ** attempt, 30000);
  return base * (0.5 + Math.random() * 0.5);
}
```

予約の作成は、リクエストごとに `Idempotency-Key` を決めて呼びます。

```js
import { randomUUID } from "node:crypto";

const reservation = await kakeruFetch("/reservations", {
  method: "POST",
  headers: { "Idempotency-Key": randomUUID() },
  body: JSON.stringify({
    space_id: "spc_example01",
    slot_ids: ["slt_example01", "slt_example02"],
    customer: { name: "サンプル 太郎", email: "taro@example.com" },
    attendees: 4,
  }),
});
```

`Idempotency-Key` は、リトライのたびに作り直さず、1 回の予約操作につき 1 つ決め、リトライでも使い回してください。

<a id="idempotency"></a>

### 5.4 Idempotency-Key で二重の作成を防ぐ

POST に `Idempotency-Key` ヘッダーを付けると、同じ操作を重ねて実行する危険を避けられます。予約の作成では、通信の失敗で予約が二重になるのを防ぐため、付けてください。

- 同じキーは 24 時間有効です。
- 同じキーで、リクエストの中身が違うものを送ると、422 の `idempotency_key_reused` が返ります。
- キーには、予約操作ごとに一意になる値（UUID など）を使ってください。画面の「予約する」を 1 回押すたびに 1 つ作り、ボタンの連打や通信のリトライでは同じ値を使います。

### 5.5 レート制限

レート制限は、API キーごとに、毎秒 10 リクエストで、短い間に集中するバーストは 20 リクエストまでです。サンドボックスは毎秒 2 リクエストです。超えると 429 の `rate_limited` が返ります。

すべてのレスポンスに、次のヘッダーが付きます。

| ヘッダー | 内容 |
|---|---|
| `X-RateLimit-Limit` | 制限の値 |
| `X-RateLimit-Remaining` | 残りのリクエスト数 |
| `X-RateLimit-Reset` | 制限が戻る時刻（UNIX 秒） |

429 には、待つべき秒数を示す `Retry-After` も付きます。

一覧や枠の取得を繰り返す処理は、`X-RateLimit-Remaining` が 0 に近づいたら、`X-RateLimit-Reset` まで間隔を空けてください。

<a id="webhook"></a>

## 6. Webhook の受け方

Webhook は、予約の作成や取消などの変化を、Kakeru が HTTPS でオペレーターのサーバーへ送る仕組みです。予約の `completed` と `no_show` は Kakeru が終了時刻のあとに付けるため、API を繰り返し呼んで変化を探すより、Webhook で受け取るほうが手間が少なく済みます。

### 6.1 Webhook を登録する

管理画面か API で登録できます。API では、`POST /webhooks` に `url` と `events` を送ります（スコープ `webhooks:manage`）。一覧は `GET /webhooks`、削除は `DELETE /webhooks/{webhook_id}` です。

- `url` は、`https` で始まるものだけです。
- 登録できる Webhook は、5 個までです。
- 登録すると、署名のシークレット（`whsec_` で始まる）が返ります。シークレットが返るのは登録時の 1 回だけです。その場で保管してください。

受け取れるイベントは次のとおりです。

| イベント | 配信されるとき |
|---|---|
| `reservation.created` | 予約が作られたとき |
| `reservation.updated` | 予約が更新されたとき |
| `reservation.cancelled` | 予約が取り消されたとき |
| `reservation.completed` | 予約が利用済みになったとき |
| `reservation.no_show` | 予約が利用なしになったとき |
| `space.updated` | スペースが更新されたとき |

### 6.2 イベントの形

配信される本文は、次の形の JSON です。`data.object` に、対象のリソースが入ります。

```json
{
  "id": "evt_example01",
  "type": "reservation.created",
  "created_at": "2026-11-29T15:20:01+09:00",
  "data": {
    "object": {
      "id": "rsv_example01",
      "space_id": "spc_example01",
      "slot_ids": ["slt_example01", "slt_example02"],
      "start_at": "2026-12-01T10:00:00+09:00",
      "end_at": "2026-12-01T11:00:00+09:00",
      "status": "confirmed",
      "customer": {
        "name": "サンプル 太郎",
        "email": "taro@example.com"
      },
      "attendees": 4,
      "amount": 4000,
      "note": "サンプル株式会社 定例会議",
      "metadata": {},
      "created_at": "2026-11-29T15:20:00+09:00",
      "cancelled_at": null
    }
  }
}
```

### 6.3 署名を検証する

受け取ったリクエストが Kakeru から届いたものかは、`Kakeru-Signature` ヘッダーで確かめます。署名の検証に成功するまで、本文を信用して処理しないでください。

```text
Kakeru-Signature: t=1764397201,v1=5257a869e7ecebeda32affa62cdca3fa51cad7e77a0e56ff536d0ce8e108d8bd
```

`t` はタイムスタンプ（UNIX 秒）、`v1` は署名（16 進数の文字列）です。検証の手順は次のとおりです。

1. ヘッダーから `t` と `v1` を取り出します。
2. `<t>.<生のリクエストボディ>` という文字列を作ります。ボディは、JSON に変換する前の、届いたままのバイト列を使います。
3. Webhook のシークレット（`whsec_`）を鍵にして、2 の文字列の HMAC-SHA256（鍵つきのハッシュ関数）を計算し、16 進数の文字列にします。
4. 3 の結果と `v1` を見比べます。比較には、時間を一定にする比較の関数を使います。
5. `t` が現在の時刻から 5 分以上ずれていたら、拒否します。古いリクエストをそのまま送り直す攻撃（リプレイ）を防ぐためです。

ボディを JSON に変換して再び文字列にすると、空白や並び順が変わり、署名が合わなくなります。ウェブのフレームワークの標準のボディ解析を使うときは、解析する前の生のボディを取り出せるよう設定してください。

### 6.4 受け取りの実装

Node.js 18 以上の標準機能で書いた例です。署名を検証し、イベントを保存して、すぐに 200 を返すサーバーの例です。

```js
import { createServer } from "node:http";
import { createHmac, timingSafeEqual } from "node:crypto";

const SECRET = process.env.KAKERU_WEBHOOK_SECRET; // whsec_ で始まる値
const TOLERANCE_SEC = 5 * 60;

function verify(rawBody, header) {
  const parts = Object.fromEntries(
    (header ?? "").split(",").map((p) => p.split("=")),
  );
  const t = parts.t;
  const v1 = parts.v1;
  if (!t || !v1) return false;
  if (Math.abs(Date.now() / 1000 - Number(t)) >= TOLERANCE_SEC) return false;

  const expected = createHmac("sha256", SECRET)
    .update(Buffer.concat([Buffer.from(`${t}.`), rawBody]))
    .digest();
  const given = Buffer.from(v1, "hex");
  return given.length === expected.length && timingSafeEqual(given, expected);
}

createServer((req, res) => {
  if (req.method !== "POST" || req.url !== "/webhooks") {
    res.writeHead(404).end();
    return;
  }
  const chunks = [];
  req.on("data", (c) => chunks.push(c));
  req.on("end", async () => {
    const rawBody = Buffer.concat(chunks);
    if (!verify(rawBody, req.headers["kakeru-signature"])) {
      res.writeHead(400).end();
      return;
    }
    const event = JSON.parse(rawBody.toString("utf8"));

    // 1. イベントの ID ごとに 1 回だけ保存する（重複した配信は、ここで捨てる）
    // 2. 保存できたら、すぐに 2xx を返す。重い処理は、返したあとに行う
    const saved = await saveEventOnce(event);
    res.writeHead(200).end();
    if (saved) queueMicrotask(() => processEvent(event));
  });
}).listen(3000);
```

`saveEventOnce` は、`event.id` を一意のキーにしてデータベースなどへ保存し、新しいイベントなら `true`、保存済みなら `false` を返す関数です。`processEvent` は、イベントに応じた自社の処理です。どちらも自社のシステムに合わせて実装してください。

### 6.5 配信の保証と再送

Kakeru が送るイベントは、次の性質を持ちます。受け側は、この性質を前提に作ってください。

- **応答の期限**：受け側は、10 秒以内に 2xx を返してください。返らなかった場合、Kakeru は配信に失敗したとみなします。重い処理は、2xx を返したあとに行ってください。
- **再送**：配信に失敗すると、Kakeru は再送します。再送は 7 回までで、待ち時間は 1 分、5 分、30 分、2 時間、6 時間、12 時間、24 時間の順です。
- **自動の無効化**：7 回の再送がすべて失敗すると、Kakeru はその Webhook を自動で無効にし、管理者にメールで知らせます。無効になった Webhook には、イベントが配信されなくなります。受け側の障害が長引いたときは、管理者宛てのメールを見逃さないようにしてください。
- **重複**：同じイベントが複数回届くことがあります。イベントの `id` を保存し、処理済みのものは捨ててください。
- **順序**：届く順序は、イベントが起きた順序と一致するとは限りません。たとえば、`reservation.cancelled` が `reservation.updated` より先に届くことがあります。

重複と順序の入れ替わりに強い実装にするには、イベントの `data.object` をそのまま信用せず、予約の `id` で `GET /reservations/{reservation_id}` を呼び、最新の状態を取り直して反映してください。古い状態で上書きする事故を防げます。

<a id="webhook-local"></a>

### 6.6 手元の開発環境で受け取る

`kakeru` コマンド（CLI）の `listen` を使うと、サンドボックスで起きたイベントを、手元で動かしているサーバーへ転送できます。

```bash
npm i -g @kakeru/cli
kakeru listen --forward-to localhost:3000/webhooks
```

サンドボックスのイベントが `localhost:3000/webhooks` へ転送されるので、6.4 のサーバーを起動したまま、署名の検証と重複の除外を試せます。
