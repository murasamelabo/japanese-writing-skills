# Tsugi 開発者ガイド

Tsugi Labs

このガイドは、Tsugi でイベントを送る開発者と、Tsugi からの配信を受けるエンドポイントを実装する開発者のためのものです。サンドボックスで最初のイベントを届けるところまでを、クイックスタートで進めます。そのあとのガイドで、本番に向けて実装しておくこと（署名の検証、再試行と重複、エラーの扱い、シークレットの更新）を説明します。

各エンドポイントの仕様は [API リファレンス](api-reference.md) にあります。

## 目次

1. [はじめに](#1-はじめに)
2. [クイックスタート](#2-クイックスタート)
3. [ガイド：署名を検証する](#3-ガイド署名を検証する)
4. [ガイド：再試行、重複、順序](#4-ガイド再試行重複順序)
5. [ガイド：エラーを扱う](#5-ガイドエラーを扱う)
6. [ガイド：シークレットを更新する](#6-ガイドシークレットを更新する)
7. [本番に出す前の確認](#7-本番に出す前の確認)

## 1. はじめに

Tsugi は、アプリが送ったイベントを、登録された受け取り先に HTTP で届ける Webhook 配信サービスです。Webhook の送信、失敗したときの再試行、配信の記録を Tsugi が引き受けます。

### 概念

| 概念 | 説明 | ID |
|---|---|---|
| エンドポイント | 配信先の URL。購読するイベントの種類と、署名用のシークレットを持ちます。 | `ep_` で始まる |
| イベント | 送る側が Tsugi に送るデータ。種類（`type`）と中身（`data`）を持ちます。 | `evt_` で始まる |
| 配信 | 1 つのイベントを 1 つのエンドポイントに届ける単位。試行（attempt）の記録を持ちます。 | `dlv_` で始まる |

イベントを送ると、`type` が購読する種類に一致するすべての有効なエンドポイントに、配信が 1 件ずつできます。

### 環境

| 環境 | ベース URL | レート制限 | 備考 |
|---|---|---|---|
| 本番 | `https://api.tsugi.example/v1` | API キーごとに 100 リクエスト／秒 | |
| サンドボックス | `https://sandbox.api.tsugi.example/v1` | API キーごとに 10 リクエスト／秒 | データは毎日 0:00（UTC）にすべて消える |

サンドボックスのデータは毎日消えるので、エンドポイントやイベントを作り直す前提で使ってください。

### 認証

API リクエストには、管理画面で作った API キーを `Authorization: Bearer <API キー>` で付けます。キーの先頭は、本番用が `tsk_live_`、サンドボックス用が `tsk_test_` です。

キーにはスコープを付けます。このガイドの手順に必要なスコープは次のとおりです。

| スコープ | 使える操作 |
|---|---|
| `endpoints:read` | エンドポイントの取得・一覧 |
| `endpoints:write` | エンドポイントの作成・更新・削除、シークレットの更新 |
| `events:write` | イベントの送信 |
| `deliveries:read` | 配信の取得・一覧 |
| `deliveries:write` | 配信の再送 |

スコープが足りない操作は、403 `forbidden` で失敗します。

### SDK

| 言語 | パッケージ | 動作環境 |
|---|---|---|
| Node.js | `@tsugi/node` 2.3 | Node.js 18 以降 |
| Python | `tsugi` 2.3 | Python 3.9 以降 |

このガイドの Node.js の例は、`@tsugi/node` と、Node.js 18 以降に標準で入っている `fetch` を使います。どちらの SDK にも、署名を検証する関数があります（[第 3 章](#3-ガイド署名を検証する)）。

## 2. クイックスタート

サンドボックスで、エンドポイントを作り、イベントを送り、届いたことを確かめるまでを進めます。所要時間の目安は 15 分です。

用意するもの：

- 管理画面で作った、サンドボックス用の API キー（`tsk_test_` で始まる）。スコープは `endpoints:write`、`events:write`、`deliveries:read`
- Node.js 18 以降

```bash
export TSUGI_API_KEY="tsk_test_..."
export TSUGI_BASE="https://sandbox.api.tsugi.example/v1"
```

### 手順 1：受け取る側を用意する

エンドポイントの URL は `https` に限ります。`localhost` と私的な IP アドレスは使えません。手元で動かすときは、手元のポートを `https` の公開 URL につなぐトンネルのツールを使ってください。

まず、受け取る側の最小の実装を作ります。この段階では署名を検証せず、届いたことだけを確かめます。

```bash
npm install express
```

```js
// receiver.js
const express = require("express");
const app = express();

// 署名の検証には本文のバイト列そのままが要るので、JSON として解釈せず Buffer で受け取る
app.post("/webhooks/tsugi", express.raw({ type: "application/json" }), (req, res) => {
  console.log("Tsugi-Id:", req.header("Tsugi-Id"));
  console.log(req.body.toString("utf8"));
  res.sendStatus(200);
});

app.listen(3000, () => console.log("listening on :3000"));
```

```bash
node receiver.js
```

トンネルのツールで、`http://localhost:3000` を公開 URL につなぎます。以降、その URL が `https://abc123.example.net` だとして進めます。

### 手順 2：エンドポイントを作る

`POST /endpoints` で、手順 1 の URL を登録します。

```bash
curl -X POST "$TSUGI_BASE/endpoints" \
  -H "Authorization: Bearer $TSUGI_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://abc123.example.net/webhooks/tsugi",
    "event_types": ["reservation.confirmed"],
    "description": "クイックスタート"
  }'
```

Node.js の場合：

```js
const base = process.env.TSUGI_BASE;
const headers = {
  Authorization: `Bearer ${process.env.TSUGI_API_KEY}`,
  "Content-Type": "application/json",
};

const res = await fetch(`${base}/endpoints`, {
  method: "POST",
  headers,
  body: JSON.stringify({
    url: "https://abc123.example.net/webhooks/tsugi",
    event_types: ["reservation.confirmed"],
    description: "クイックスタート",
  }),
});
const endpoint = await res.json();
console.log(endpoint.id, endpoint.secret);
```

レスポンスは 201 で、次のようなオブジェクトです。

```json
{
  "id": "ep_01HZX3K9",
  "url": "https://abc123.example.net/webhooks/tsugi",
  "event_types": ["reservation.confirmed"],
  "description": "クイックスタート",
  "disabled": false,
  "created_at": "2026-11-29T03:00:00Z",
  "secret": "whsec_9f2c..."
}
```

**`secret` が返るのは、この作成時のレスポンスだけです。** あとから取得しても含まれません。`whsec_` で始まるこの値は、すぐに安全な場所（シークレット管理の仕組みや環境変数）に保存してください。第 3 章で署名を検証するときに使います。失くしたときは、[シークレットの更新](#6-ガイドシークレットを更新する)で新しいものを作ります。

### 手順 3：イベントを送る

`POST /events` で、`reservation.confirmed` のイベントを送ります。

```bash
curl -X POST "$TSUGI_BASE/events" \
  -H "Authorization: Bearer $TSUGI_API_KEY" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: quickstart-0001" \
  -d '{
    "type": "reservation.confirmed",
    "data": { "reservation_id": "R-20261129-0001", "version": 1 }
  }'
```

Node.js の場合：

```js
const res = await fetch(`${base}/events`, {
  method: "POST",
  headers: { ...headers, "Idempotency-Key": "quickstart-0001" },
  body: JSON.stringify({
    type: "reservation.confirmed",
    data: { reservation_id: "R-20261129-0001", version: 1 },
  }),
});
const event = await res.json();
console.log(res.status, event.id);
```

新しく受け付けたときは 202 が返り、次のようなイベントのオブジェクトが入っています。

```json
{
  "id": "evt_01HZX4AB",
  "type": "reservation.confirmed",
  "data": { "reservation_id": "R-20261129-0001", "version": 1 },
  "created_at": "2026-11-29T03:01:00Z"
}
```

`Idempotency-Key` は任意ですが、付けておくと、通信の途中で失敗したときに同じ要求をやり直しても、イベントが二重にできません（[第 5 章](#5-ガイドエラーを扱う)）。

### 手順 4：届いたことを確かめる

受け取る側のログに、`Tsugi-Id: evt_01HZX4AB` と、イベントの JSON が出れば成功です。

Tsugi 側の記録は、`GET /deliveries` で見られます。

```bash
curl "$TSUGI_BASE/deliveries?event_id=evt_01HZX4AB" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

```js
const res = await fetch(`${base}/deliveries?event_id=${event.id}`, { headers });
const { data } = await res.json();
console.log(data.map((d) => `${d.id} ${d.status}`));
```

`status` が `succeeded` なら、受け取る側が 10 秒以内に 2xx を返したということです。届かないときの見方は次のとおりです。

| 状態 | 確認すること |
|---|---|
| `retrying` | 配信の `attempts` を見ます。`response_status` が 2xx 以外なら、受け取る側のログを確認します。`error` が `timeout`、`connection_error`、`tls_error` のときは、公開 URL と証明書を確認します。 |
| 一覧が空 | エンドポイントの `event_types` に、送ったイベントの `type` が含まれているか確認します。`disabled` が `true` でないことも確認します。 |
| 401、403 | API キーが `tsk_test_` で始まるサンドボックス用か、必要なスコープがあるか確認します。 |

ここまでで、最初のイベントが届きました。次の章からは、本番に向けて実装しておくことを説明します。

## 3. ガイド：署名を検証する

受け取る側のエンドポイントは、インターネットから誰でも `POST` できる URL です。Tsugi からの配信かどうかを、署名で確かめてください。署名を検証しないと、偽のイベントを送られても見分けられません。

### 署名の仕組み

Tsugi は、配信のたびに次の 3 つのヘッダーを付けます。

| ヘッダー | 内容 |
|---|---|
| `Tsugi-Id` | イベントの ID |
| `Tsugi-Timestamp` | 送った時刻（UNIX 時間、秒） |
| `Tsugi-Signature` | 署名。`v1=<署名>` の形式 |

署名の作り方は次のとおりです。

1. `<Tsugi-Timestamp の値>.<受け取った本文のバイト列そのまま>` という文字列を作る。
2. エンドポイントのシークレットを鍵にして、HMAC-SHA256 を計算する。
3. 結果を、16 進数の小文字にする。

受け取る側は、同じ計算をして、`Tsugi-Signature` の値と一致するかを確かめます。

### 守ること

- **本文は、受け取ったバイト列のままで計算します。** JSON に解釈してから文字列に戻すと、空白やキーの順序が変わり、署名が合わなくなります。フレームワークが本文を自動で解釈する設定になっているときは、このエンドポイントだけ、生の本文を受け取るようにしてください（前の例の `express.raw` がその設定です）。
- **比べるときは、時間が一定の比較（定数時間比較）を使います。** 普通の文字列の `===` は、一致しない位置が早いほど速く終わるので、署名を少しずつ推測される恐れがあります。
- **`Tsugi-Timestamp` が現在時刻から 5 分以内かを確かめることを勧めます。** 古い配信を、あとから送り直されることを防げます。SDK の既定も 5 分です。
- **署名が一致しなかったら、処理せずに 4xx を返します。** 本文の中身を信用してはいけません。

### SDK で検証する（勧める方法）

Node.js では `verifyWebhook(rawBody, headers, secret, { toleranceSec })` を使います。署名が一致しない、または時刻が許容範囲を超えているときは、例外を投げます。

```js
// receiver.js
const express = require("express");
const { verifyWebhook } = require("@tsugi/node");

const app = express();

app.post("/webhooks/tsugi", express.raw({ type: "application/json" }), (req, res) => {
  try {
    verifyWebhook(req.body, req.headers, process.env.TSUGI_WEBHOOK_SECRET, {
      toleranceSec: 300, // 5 分
    });
  } catch (err) {
    console.warn("署名の検証に失敗:", err.message);
    return res.sendStatus(400);
  }

  const event = JSON.parse(req.body.toString("utf8"));
  // ここで event を処理する（重複の除去は第 4 章）
  res.sendStatus(200);
});

app.listen(3000);
```

Python の SDK には `verify_webhook(raw_body, headers, secret, tolerance_sec=300)` があります。使い方は同じです。

### 自分で検証する

SDK を使わないときは、次のように実装します。シークレットは、`whsec_` で始まる文字列をそのまま鍵に使います。

```js
const crypto = require("crypto");

function verifySignature(rawBody, headers, secret, toleranceSec = 300) {
  const timestamp = headers["tsugi-timestamp"];
  const header = headers["tsugi-signature"] || "";

  // 時刻の確認
  const age = Math.abs(Date.now() / 1000 - Number(timestamp));
  if (!Number.isFinite(age) || age > toleranceSec) return false;

  // 署名の計算
  const expected = crypto
    .createHmac("sha256", secret)
    .update(`${timestamp}.`)
    .update(rawBody) // Buffer のまま
    .digest("hex");

  // ヘッダーには v1=<署名> が 1 つか 2 つ付く。どれか 1 つが一致すればよい
  const candidates = header
    .split(",")
    .map((part) => part.trim())
    .filter((part) => part.startsWith("v1="))
    .map((part) => part.slice(3));

  return candidates.some((sig) => {
    const a = Buffer.from(sig);
    const b = Buffer.from(expected);
    return a.length === b.length && crypto.timingSafeEqual(a, b);
  });
}
```

`Tsugi-Signature` には、シークレットの更新から 24 時間のあいだ、`v1=<新しい署名>,v1=<古い署名>` のように署名が 2 つ付きます。1 つしかないと決めつけず、カンマで分けて、どれか 1 つが一致すればよい実装にしてください（[第 6 章](#6-ガイドシークレットを更新する)）。

### 署名が合わないとき

| 原因 | 見分け方 |
|---|---|
| 本文を JSON に解釈してから計算している | 生の本文を取るように直します。いちばん多い原因です。 |
| シークレットが違う | エンドポイントごとにシークレットは別です。作成時にエンドポイントと対応づけて保存したか確認します。 |
| 時刻のずれ | 受け取る側のサーバーの時計が合っているか確認します。 |
| ヘッダー名の大文字小文字 | HTTP のヘッダー名は大文字と小文字を区別しません。フレームワークによって小文字で渡されることがあります。 |

手元で署名を計算して確かめるときは、次のようにします。

```bash
# $TS：Tsugi-Timestamp の値、$SECRET：シークレット、body.json：受け取った本文そのまま
printf '%s.%s' "$TS" "$(cat body.json)" | openssl dgst -sha256 -hmac "$SECRET"
```

本文の末尾の改行まで含めて一致させる必要があるので、本文はファイルに保存したバイト列をそのまま使ってください。

## 4. ガイド：再試行、重複、順序

### 成功と失敗の条件

Tsugi は、エンドポイントの URL に、イベントのオブジェクトを JSON で `POST` します。

- **10 秒以内に 2xx を返すと、成功です。**
- タイムアウト、接続の失敗、2xx 以外のレスポンスは、すべて失敗です。
- 3xx を返しても、Tsugi はリダイレクトを追わず、失敗として扱います。URL を移したときは、エンドポイントの `url` を更新してください。
- 410 を返すと、再試行せずに、そのエンドポイントを無効（`disabled: true`）にします。もう受け取らないと決めたときだけ返してください。一時的な障害で 410 を返さないようにしてください。

重い処理は、10 秒の中で終わらせようとせず、イベントを保存して 2xx を返し、処理はあとで進めてください。

### 再試行

失敗した配信は、最大 8 回再試行します。間隔は次のとおりです。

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

初回から最後の再試行までは、約 22 時間 42 分です。8 回とも失敗すると、配信の状態は `failed` になり、それ以上は自動では再試行しません。

配信の状態は、`GET /deliveries/{id}` で見られます。

| 状態（`status`） | 意味 |
|---|---|
| `pending` | まだ試行していない |
| `retrying` | 失敗して、次の再試行を待っている（`next_attempt_at` に時刻が入る） |
| `succeeded` | 成功した |
| `failed` | 8 回の再試行がすべて失敗した |

**エンドポイントが自動で無効になる場合があります。** 同じエンドポイントへの配信が 5 日間続けてすべて失敗すると、Tsugi はそのエンドポイントを無効にし、アカウントの管理者にメールで知らせます。直したあとは、`PATCH /endpoints/{id}` で `{"disabled": false}` を送ると、また有効にできます。

### 再送

`failed` や `succeeded` の配信は、`POST /deliveries/{id}/replay` で再送できます。障害から復旧したあと、届かなかったイベントを送り直すときに使います。

```bash
curl -X POST "$TSUGI_BASE/deliveries/dlv_01HZX4CD/replay" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

再送は、新しい配信を作ります。**再送でも、`Tsugi-Id` は元のイベントの ID のままです。** 次に説明する重複の除去で、`Tsugi-Id` を処理済みとして覚えている場合、再送された配信は重複として捨てられます。再送で処理をやり直したいときは、そうなることを前提に実装してください（たとえば、処理に失敗したときは `Tsugi-Id` を処理済みにしない）。

### 重複を除く

Tsugi は、イベントを**少なくとも 1 回**届けます（at-least-once）。同じイベントが 2 回以上届くことがあります。たとえば、受け取る側が処理を終えたのに、2xx を返す前にタイムアウトしたときは、成功と見なされず再試行されます。

そのため、受け取る側は、`Tsugi-Id` で重複を除いてください。

```js
// 例：データベースの一意制約を使う
// CREATE TABLE processed_events (event_id TEXT PRIMARY KEY, processed_at TIMESTAMP);

async function handle(event, eventId) {
  try {
    await db.transaction(async (tx) => {
      // 先に記録する。すでにあれば一意制約で失敗する
      await tx.insert("processed_events", { event_id: eventId });
      await applyEvent(tx, event); // 業務の処理も同じトランザクションの中で行う
    });
  } catch (err) {
    if (isUniqueViolation(err)) return; // 処理済み。2xx を返してよい
    throw err; // 本当の失敗。5xx を返して、再試行させる
  }
}
```

実装の要点は次のとおりです。

- 「記録する」と「処理する」を、同じトランザクションにします。別々にすると、記録だけが残って処理されない、または処理だけがされて記録が残らない、という状態になります。
- 同じイベントが同時に 2 つ届くことがあります。「先に調べて、なければ処理する」ではなく、一意制約を使って、片方だけが通るようにします。
- 処理済みだった重複には、エラーではなく 2xx を返します。エラーを返すと、再試行が続きます。
- 記録は、再試行と再送が続く期間より長く残します。再試行は約 22 時間 42 分で終わりますが、再送はいつでもできます。Tsugi が配信の記録を持つのは 30 日間です。

### 順序

**届く順序は保証されません。** 先に送ったイベントが、あとに送ったイベントより後に届くことがあります（再試行で遅れる場合など）。

順序に依存する処理は、次のように作ってください。

- イベントの `data` に、更新のたびに増える値（バージョン番号や更新時刻）を入れて送り、受け取る側は、すでに処理した値より古いイベントを捨てる。
- または、イベントを「変わったという通知」として使い、状態そのものは、受け取る側が自分で送る側の API から取り直す。

たとえば、`reservation.confirmed` のイベントに `version` を入れて送る場合、受け取る側は、保存している予約の `version` より小さいか同じイベントを無視します。`version` は、Tsugi の項目ではなく、送る側が `data` に決めて入れるものです。

## 5. ガイド：エラーを扱う

### エラーのレスポンス

API のエラーは、HTTP のステータスコードと、次の形式の JSON で返ります。

```json
{
  "error": {
    "code": "invalid_request",
    "message": "event_types is required",
    "param": "event_types"
  }
}
```

`param` は、特定の項目が原因のときだけ入ります。プログラムでは、`message` ではなく `code` を見て分岐してください。`message` の文言は変わることがあります。

### 再試行してよいエラー

| HTTP | code | 再試行 | 対応 |
|---|---|---|---|
| 400 | `invalid_request` | しない | `param` と `message` を見て、リクエストを直す |
| 401 | `unauthorized` | しない | API キーを確認する。本番とサンドボックスのキーを取り違えていないか |
| 403 | `forbidden` | しない | API キーのスコープを確認する |
| 404 | `not_found` | しない | ID と、環境（本番かサンドボックスか）を確認する |
| 409 | `idempotency_conflict` | しない | 同じ `Idempotency-Key` で、違う本文を送っている。キーか本文を確認する |
| 413 | `payload_too_large` | しない | `data` が 256 KB を超えている。小さくする |
| 429 | `rate_limited` | する | `Retry-After`（秒）のあとに送り直す |
| 500 | `internal_error` | する | 間隔を空けて送り直す |

再試行しないエラーは、同じリクエストを送り直しても、同じ結果になります。直してから送ってください。

### 429 と 500 を再試行する実装

429 のときは、`Retry-After` の秒数だけ待ちます。500 のときは、間隔を倍々に空けながら、回数を決めて送り直します。

```js
async function sendEvent(body, idempotencyKey, maxAttempts = 5) {
  for (let attempt = 1; ; attempt++) {
    const res = await fetch(`${base}/events`, {
      method: "POST",
      headers: { ...headers, "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(body),
    });

    if (res.ok) return res.json(); // 202（新規）か 200（同じキーの再送）

    const retryable = res.status === 429 || res.status === 500;
    if (!retryable || attempt >= maxAttempts) {
      const { error } = await res.json();
      throw new Error(`${res.status} ${error.code}: ${error.message}`);
    }

    const retryAfter = Number(res.headers.get("Retry-After"));
    const waitSec = res.status === 429 && retryAfter > 0 ? retryAfter : 2 ** attempt;
    await new Promise((r) => setTimeout(r, waitSec * 1000));
  }
}
```

### Idempotency-Key で、送り直しを安全にする

イベントの送信で、タイムアウトや接続の切断が起きると、Tsugi がイベントを受け付けたかどうか分からなくなります。同じイベントをもう一度送ると、二重にできる恐れがあります。

`Idempotency-Key` を付けておけば、送り直しても安全です。同じキーは 24 時間保持され、次のように扱われます。

| 送ったもの | 結果 |
|---|---|
| 新しいキー | 202。イベントを新しく受け付ける |
| 同じキーで、同じ本文 | 200。最初のイベントを返す。新しいイベントは作らない |
| 同じキーで、違う本文 | 409 `idempotency_conflict` |

キーは、イベントの元になった出来事から決めると扱いやすくなります（例：予約の ID と更新の番号を組み合わせる）。リクエストのたびに乱数で作ると、送り直したときに別のキーになり、効果がありません。

### レート制限

レスポンスのヘッダー `X-RateLimit-Limit` と `X-RateLimit-Remaining` で、上限と残りが分かります。`X-RateLimit-Remaining` が 0 に近づいたら、送る間隔を空けてください。上限は、本番が 100 リクエスト／秒、サンドボックスが 10 リクエスト／秒で、どちらも API キーごとです。

### 受け取る側が返すステータス

エンドポイントが返すステータスは、Tsugi の次の動きを決めます。

| 返すもの | Tsugi の動き |
|---|---|
| 2xx（10 秒以内） | 成功。再試行しない |
| 2xx 以外、タイムアウト、接続の失敗 | 失敗。再試行する |
| 3xx | リダイレクトは追わず、失敗。再試行する |
| 410 | 再試行せず、エンドポイントを無効にする |

署名の検証に失敗したときに 4xx を返すと、再試行されます。偽のリクエストなら問題ありませんが、本物の配信で起きているときは、シークレットの設定を直すまで失敗が続きます。5 日間続けてすべて失敗すると、エンドポイントが無効になるので、署名の検証の失敗が増えたときは、早めに調べてください。

## 6. ガイド：シークレットを更新する

シークレットが外に漏れた疑いがあるときや、定期的に入れ替えるときは、`POST /endpoints/{id}/rotate-secret` で新しいシークレットを作ります。

```bash
curl -X POST "$TSUGI_BASE/endpoints/ep_01HZX3K9/rotate-secret" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

```js
const res = await fetch(`${base}/endpoints/ep_01HZX3K9/rotate-secret`, {
  method: "POST",
  headers,
});
const { secret } = await res.json(); // 新しい whsec_...
```

レスポンスには、新しいシークレットが入っています。作成時と同じく、すぐに保存してください。

### 24 時間の移行期間

**古いシークレットは、更新から 24 時間は有効です。** そのあいだの配信には、新しいシークレットで作った署名と、古いシークレットで作った署名が、両方付きます。

```
Tsugi-Signature: v1=<新しい署名>,v1=<古い署名>
```

受け取る側は、どちらか 1 つが一致すればよいので、受け取る側のシークレットを入れ替える作業は、配信を止めずに済みます。

### 手順

1. `rotate-secret` を呼び、新しいシークレットを受け取って保存する。
2. 受け取る側のシークレットを、新しいものに入れ替えて、デプロイする。
3. 入れ替えたあとの配信が `succeeded` になっていることを、`GET /deliveries` で確かめる。
4. 24 時間が過ぎたら、古いシークレットは使えなくなる。古い値は、保存先から消す。

### 気をつけること

- 手順 2 は、24 時間以内に終わらせてください。過ぎると、署名は新しいシークレットのものだけになるので、古いシークレットのままの受け取る側は、検証に失敗します。
- 受け取る側が、`Tsugi-Signature` の署名が 2 つ付く場合に対応していることを、更新の前に確かめてください。SDK の `verifyWebhook` は対応しています。自分で実装しているときは、[第 3 章](#自分で検証する)のように、カンマで分けて、どれか 1 つが一致すればよい実装にします。
- 更新の前後で、再試行中の配信がある場合も、受け取る側が新しいシークレットで検証できれば、問題なく受け取れます。

## 7. 本番に出す前の確認

- [ ] 本番用の API キー（`tsk_live_`）を、必要なスコープだけ付けて作った。キーはシークレット管理の仕組みに保存し、ソースコードには書いていない。
- [ ] エンドポイントのシークレットを、作成時に保存した。
- [ ] 署名を、生の本文のバイト列で、定数時間比較で検証している。`Tsugi-Timestamp` が 5 分以内かも確かめている。
- [ ] 署名が 2 つ付く場合に対応している（シークレットの更新に備える）。
- [ ] 2xx は 10 秒以内に返し、重い処理はあとで進める。
- [ ] `Tsugi-Id` で重複を除いている。同時に届いても、一意制約で 1 回だけ処理される。
- [ ] 順序が入れ替わっても、状態が古いものに戻らない。
- [ ] イベントの送信で、`Idempotency-Key` を付け、429 と 500 だけを再試行している。
- [ ] エンドポイントが無効になったとき（410 を返した、5 日間続けて失敗した）の気づき方と、復旧の手順を決めてある。管理者のメールが届く宛先を確認した。
- [ ] 復旧のあとで、`failed` の配信を再送する手順を決めてある。

## 関連

- [API リファレンス](api-reference.md)
- イベントと配信の記録は、30 日間保持されます。
