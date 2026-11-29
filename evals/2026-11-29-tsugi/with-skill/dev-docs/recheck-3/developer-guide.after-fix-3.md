# Tsugi 開発者ガイド

- 対象：Tsugi API v1、`@tsugi/node` 2.3、`tsugi`（Python）2.3
- 時点：2026 年 11 月
- エンドポイントごとの仕様：[API リファレンス](api-reference.md)

## 1. はじめに

Tsugi は、アプリが送ったイベントを、登録されたエンドポイントに HTTP で届ける Webhook 配信サービスです。イベントを送る開発者と、Tsugi からの配信を受けるエンドポイントを実装する開発者の、どちらも対象です。

### 1.1 リソースと配信の流れ

| リソース | 意味 | ID の接頭辞 |
|---|---|---|
| エンドポイント | 配信先の URL。購読するイベントの種類と、署名用のシークレットを持つ | `ep_` |
| イベント | 送る側が Tsugi に送るデータ。種類（`type`）と中身（`data`）を持つ | `evt_` |
| 配信 | 1 つのイベントを 1 つのエンドポイントに届ける単位。試行（attempt）の記録を持つ | `dlv_` |

1. アプリが `POST /events` でイベントを送ります。
2. Tsugi は、イベントの `type` が購読する種類に一致する、すべての有効なエンドポイントについて配信を作ります。
3. Tsugi は、エンドポイントの URL に `POST` でイベントを JSON で届けます。署名を `Tsugi-Signature` ヘッダーに付けます。
4. エンドポイントが 10 秒以内に 2xx を返すと、配信は成功します。失敗したときは、Tsugi が再試行します（[3.2 節](#32-再試行と重複順序)）。

### 1.2 環境

| 環境 | ベース URL | API キーの接頭辞 | レート制限 |
|---|---|---|---|
| 本番 | `https://api.tsugi.example/v1` | `tsk_live_` | API キーごとに 100 リクエスト／秒 |
| サンドボックス | `https://sandbox.api.tsugi.example/v1` | `tsk_test_` | API キーごとに 10 リクエスト／秒 |

サンドボックスのデータは、毎日 0:00（UTC。日本時間の 9:00）にすべて消えます。API キーのスコープ、日時の形式、ページの分け方などの共通の決まりは、[API リファレンスの共通の決まり](api-reference.md#1-共通の決まり)にあります。

### 1.3 SDK

| 言語 | パッケージ | 動作環境 | 署名の検証の関数 |
|---|---|---|---|
| Node.js | `@tsugi/node` 2.3 | Node.js 18 以降 | `verifyWebhook(rawBody, headers, secret, { toleranceSec: 300 })` |
| Python | `tsugi` 2.3 | Python 3.9 以降 | `verify_webhook(raw_body, headers, secret, tolerance_sec=300)` |

どちらの関数も、署名が一致しなければ例外を投げます。このガイドのコードは、リクエストの送信に curl と Node.js の `fetch`、署名の検証に `@tsugi/node` か Node.js の `node:crypto` を使います。

## 2. クイックスタート

このクイックスタートは、サンドボックスでイベントを 1 件送り、自分のエンドポイントに届いたことを確かめて、エンドポイントを削除するまでの手順です。

### 2.1 始める前に

- curl と、Node.js 18 以降を用意してください。
- 端末を 2 つ開いてください。受け取り用のプログラムは動かし続けるので、端末 A で動かします。curl とイベントの送信は、端末 B で行います。
- Tsugi の管理画面で API キーを作れる状態にしてください。
- インターネットから HTTPS で届く場所に、受け取り用のプログラムを置いてください（手順 2）。エンドポイントの URL は `https` に限られ、`localhost` や私的な IP アドレスは登録できません。

サンドボックスのレート制限は、API キーごとに 10 リクエスト／秒です。データは毎日 0:00（UTC）にすべて消え、エンドポイントも含まれるため、日をまたいだときは、エンドポイントを作り直してください（手順 3）。

### 2.2 手順

**手順 1　サンドボックス用の API キーを作る**

管理画面で、サンドボックス用の API キー（`tsk_test_` で始まる）を作ってください。このクイックスタートで使う操作に、次のスコープを付けてください。

| スコープ | この手順で使う操作 |
|---|---|
| `endpoints:write` | エンドポイントの作成（手順 3）と削除（手順 6） |
| `endpoints:read` | 削除の確認（手順 6） |
| `events:write` | イベントの送信（手順 4） |
| `deliveries:read` | 配信の確認（手順 5） |

キーを、端末 B の環境変数に入れてください。

```bash
export TSUGI_BASE_URL="https://sandbox.api.tsugi.example/v1"
export TSUGI_API_KEY="tsk_test_..."   # 作った API キー
```

**手順 2　受け取り用のプログラムを動かす**

次のプログラムを `receiver.mjs` に保存し、端末 A で `node receiver.mjs` を動かしてください。このプログラムは、届いた配信のヘッダーと本文を表示し、200 を返します。環境変数は要りません。

```js
// receiver.mjs
import { createServer } from 'node:http';

createServer((req, res) => {
  const chunks = [];
  req.on('data', (chunk) => chunks.push(chunk));
  req.on('end', () => {
    console.log(req.headers['tsugi-id'], req.headers['tsugi-timestamp']);
    console.log(Buffer.concat(chunks).toString('utf8'));
    res.statusCode = 200;
    res.end();
  });
}).listen(3000);
```

手元のポート 3000 を、インターネットから HTTPS で届く URL にしてください。HTTPS の公開 URL を発行するトンネルのサービスか、公開しているサーバーを使ってください。その URL を、端末 B の環境変数に入れてください。

```bash
export ENDPOINT_URL="https://app.example.com/webhooks/tsugi"   # 自分の公開 URL
```

このプログラムは署名を検証しません。本番のエンドポイントでは、[3.1 節](#31-署名の検証)の検証を実装してください。

**手順 3　エンドポイントを作る**

```bash
curl -sS -w "\nHTTP %{http_code}\n" -X POST "$TSUGI_BASE_URL/endpoints" \
  -H "Authorization: Bearer $TSUGI_API_KEY" \
  -H "Content-Type: application/json" \
  -d @- <<EOF
{
  "url": "$ENDPOINT_URL",
  "event_types": ["reservation.confirmed"],
  "description": "quickstart"
}
EOF
```

201 が返り、エンドポイントのオブジェクトが表示されます。

```json
{
  "id": "ep_01HZXQS1",
  "url": "https://app.example.com/webhooks/tsugi",
  "event_types": ["reservation.confirmed"],
  "description": "quickstart",
  "disabled": false,
  "created_at": "2026-11-29T03:00:00Z",
  "secret": "whsec_4d1a..."
}
```

`secret` は、作成時のレスポンスにだけ含まれます。レスポンスの `id` と `secret` を環境変数に入れて、保存してください。シークレットを失ったときは、[3.4 節](#34-シークレットの更新)で新しいものを発行します。

```bash
export TSUGI_ENDPOINT_ID="ep_01HZXQS1"          # レスポンスの id
export TSUGI_WEBHOOK_SECRET="whsec_4d1a..."     # レスポンスの secret
```

**手順 4　イベントを送る**

```bash
curl -sS -w "\nHTTP %{http_code}\n" -X POST "$TSUGI_BASE_URL/events" \
  -H "Authorization: Bearer $TSUGI_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"type": "reservation.confirmed", "data": {"reservation_id": "R-20261129-0001", "version": 1}}'
```

202 が返り、イベントのオブジェクトが表示されます。

```json
{
  "id": "evt_01HZX4AB",
  "type": "reservation.confirmed",
  "data": { "reservation_id": "R-20261129-0001", "version": 1 },
  "created_at": "2026-11-29T03:01:00Z"
}
```

レスポンスの `id` を、環境変数に入れてください。

```bash
export TSUGI_EVENT_ID="evt_01HZX4AB"   # レスポンスの id
```

同じイベントを Node.js で送るには、次のプログラムを `send-event.mjs` に保存して、端末 B で `node send-event.mjs` を動かしてください。

```js
// send-event.mjs
const res = await fetch(`${process.env.TSUGI_BASE_URL}/events`, {
  method: 'POST',
  headers: {
    Authorization: `Bearer ${process.env.TSUGI_API_KEY}`,
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({
    type: 'reservation.confirmed',
    data: { reservation_id: 'R-20261129-0001', version: 1 },
  }),
});
console.log(res.status, await res.json());
```

**手順 5　配信を確かめる**

端末 A の出力に、`Tsugi-Id` の値（`evt_01HZX4AB`）と、イベントの JSON が表示されます。Tsugi 側の記録は、配信の一覧で確かめてください。

```bash
curl -sS "$TSUGI_BASE_URL/deliveries?event_id=$TSUGI_EVENT_ID" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

配信が成功していると、`status` が `succeeded` になり、`attempts` に 200 の試行が 1 件あります（抜粋）。

```json
{
  "data": [
    {
      "event_id": "evt_01HZX4AB",
      "endpoint_id": "ep_01HZXQS1",
      "status": "succeeded",
      "attempts": [ { "response_status": 200, "error": null } ]
    }
  ],
  "has_more": false
}
```

`status` が `retrying` のときは、`attempts` の `response_status` と `error` に原因が出ています。`ENDPOINT_URL` が外から届くか、受け取り用のプログラムが動いているかを確かめてください。再試行は自動で続きます（[3.2 節](#32-再試行と重複順序)）。

**手順 6　エンドポイントを削除する**

```bash
curl -sS -w "HTTP %{http_code}\n" -X DELETE "$TSUGI_BASE_URL/endpoints/$TSUGI_ENDPOINT_ID" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

204 が返れば、削除は完了です。同じ ID を取得すると、404 `not_found` が返ります。端末 A の受け取り用のプログラムも止めてください。

## 3. ガイド

### 3.1 署名の検証

Tsugi は、すべての配信に署名を付けます。エンドポイントを実装するときは、署名を検証して、リクエストが Tsugi から届いたもので、途中で書き換えられていないことを確かめてください。検証しないエンドポイントは、URL を知っている第三者が送った偽のイベントを、そのまま処理します。

#### 検証の手順

配信には、署名の検証に使う次のヘッダーが付きます。そのほかのヘッダーは、[API リファレンス](api-reference.md#6-tsugi-から届くリクエスト)にあります。

| ヘッダー | 値 |
|---|---|
| `Tsugi-Id` | イベントの ID |
| `Tsugi-Timestamp` | 送った時刻（UNIX 時間、秒） |
| `Tsugi-Signature` | `v1=<署名>` |

署名は、`<Tsugi-Timestamp の値>.<受け取った本文のバイト列そのまま>` を、エンドポイントのシークレットを鍵にした HMAC-SHA256（鍵を使って求めるハッシュ値の方式）で計算し、16 進数の小文字にしたものです。

1. 本文を、JSON として解析する前の、受け取ったバイト列のまま取り出します。
2. `Tsugi-Timestamp` が、現在時刻から 5 分以内かを確かめます。古い配信を第三者が再度送る攻撃を防ぐためで、SDK の既定も 5 分です。
3. `<Tsugi-Timestamp の値>.<本文>` から、シークレットを鍵に署名を計算します。
4. 計算した署名を、`Tsugi-Signature` の署名と、時間が一定の比較（定数時間比較）で見比べます。通常の文字列の比較は、先頭から異なる位置までの時間が変わるので、署名を 1 文字ずつ推測される足がかりになります。
5. 一致しなければ、2xx 以外（たとえば 400）を返します。410 は返さないでください。410 を受け取った Tsugi は、再試行せず、エンドポイントを無効にします。

シークレットの更新から 24 時間は、`Tsugi-Signature` に `v1=<新しい署名>,v1=<古い署名>` のように署名が 2 つ付きます。どちらかが一致すれば、検証は成功です（[3.4 節](#34-シークレットの更新)）。

#### SDK で検証する

`@tsugi/node` の `verifyWebhook` は、署名を検証し、一致しなければ例外を投げます。`toleranceSec` には、`Tsugi-Timestamp` の許容時間を秒で渡します（5 分は 300 秒です）。例外を受けたら、400 を返してください。

```js
import { createServer } from 'node:http';
import { verifyWebhook } from '@tsugi/node';

createServer((req, res) => {
  const chunks = [];
  req.on('data', (chunk) => chunks.push(chunk));
  req.on('end', async () => {
    const rawBody = Buffer.concat(chunks);   // JSON として解析する前の本文
    try {
      await verifyWebhook(rawBody, req.headers, process.env.TSUGI_WEBHOOK_SECRET, {
        toleranceSec: 300,
      });
    } catch {
      res.statusCode = 400;
      res.end();
      return;
    }
    const event = JSON.parse(rawBody.toString('utf8'));
    // event を処理する
    res.statusCode = 200;
    res.end();
  });
}).listen(3000);
```

#### 自分で検証する

SDK を使えない言語では、上の検証の手順どおりに実装してください。Node.js で書くと、次の形です。

```js
import { createHmac, timingSafeEqual } from 'node:crypto';

export function verifySignature(rawBody, headers, secret, toleranceSec = 300) {
  const timestamp = headers['tsugi-timestamp'];
  const signatureHeader = headers['tsugi-signature'];
  if (!timestamp || !signatureHeader) return false;

  // 5 分以内か（数値でない値は NaN になり、false になる）
  if (!(Math.abs(Date.now() / 1000 - Number(timestamp)) <= toleranceSec)) return false;

  // 署名を計算する
  const expected = createHmac('sha256', secret)
    .update(`${timestamp}.`)
    .update(rawBody)   // Buffer のまま渡す
    .digest();

  // ヘッダーのすべての v1 署名を、定数時間比較で見比べる
  return signatureHeader.split(',').some((part) => {
    const [version, value] = part.trim().split('=');
    if (version !== 'v1' || !value) return false;
    const given = Buffer.from(value, 'hex');
    return given.length === expected.length && timingSafeEqual(given, expected);
  });
}
```

#### 検証が一致しないとき

| 原因 | 確かめること |
|---|---|
| 本文を解析してから、文字列に戻して検証している | 署名の計算に使う本文は、受け取ったバイト列そのままです。JSON を解析し直して再び文字列にすると、空白や文字の並びが変わり、署名が合いません |
| シークレットが違う | エンドポイントごとにシークレットが違います。環境変数の値が、検証するエンドポイントのシークレットか確かめてください |
| 時刻の許容を超えている | サーバーの時計のずれを確かめてください。`Tsugi-Timestamp` と現在時刻の差が 5 分を超えると失敗します |
| ヘッダーを読めていない | Node.js の `req.headers` では、ヘッダー名が小文字です（`tsugi-signature`） |

検証を実装したら、クイックスタートで動作を確かめられます。手順 6 まで終え、端末 A の受け取り用のプログラムを止めてあることが前提です（止めていなければ、同じポート 3000 を使うので、先に止めます）。

1. 端末 B で、クイックスタートの手順 3 を行ってエンドポイントを作り直し、レスポンスの `id` と `secret` を `TSUGI_ENDPOINT_ID` と `TSUGI_WEBHOOK_SECRET` に入れます。
2. 「SDK で検証する」のコードを `verifier.mjs` に保存します。`@tsugi/node` を使える状態にして、端末 A で、手順 3 で得た `secret` を `TSUGI_WEBHOOK_SECRET` に `export` してから、`node verifier.mjs` を動かします。
3. 端末 B で手順 4 のイベントを送り、手順 5 で配信の `status` が `succeeded` になることを確かめます。
4. 端末 A で `verifier.mjs` を止め、`TSUGI_WEBHOOK_SECRET` を 1 文字変えて `export` し、`node verifier.mjs` を動かし直します。端末 B で手順 4 と手順 5 をもう一度行うと、プログラムは Tsugi に 400 を返し、配信の `attempts` に `response_status` 400 が残ります。
5. 確かめ終えたら、端末 B で手順 6 のエンドポイントの削除を行い、端末 A の `verifier.mjs` を止めます。

### 3.2 再試行と重複・順序

#### 成功と失敗の判定

| エンドポイントの応答 | Tsugi の扱い |
|---|---|
| 10 秒以内に 2xx | 成功 |
| 2xx 以外 | 失敗。再試行する |
| 10 秒以内に応答がない | 失敗（`timeout`）。再試行する |
| 接続できない、TLS の接続に失敗した | 失敗（`connection_error`、`tls_error`）。再試行する |
| 3xx | 失敗。リダイレクトは追わない |
| 410 | 再試行せず、エンドポイントを無効（`disabled: true`）にする |

10 秒を超える処理は、イベントを自分のキューに保存して 2xx を返し、その後で処理してください。処理が終わるまで応答を待たせると、処理が成功していても、Tsugi は失敗として再試行し、同じイベントが重複して届きます。

エンドポイントの廃止を伝えるとき以外は、410 を返さないでください。エンドポイントが無効になると、そのエンドポイントにはイベントが配信されません。無効になったエンドポイントを戻すには、`PATCH /endpoints/{id}` で `disabled` を `false` にしてください。

#### 再試行の間隔

失敗した配信は、最大 8 回再試行されます。間隔は、前の試行から次の試行までの時間です。

| 再試行 | 間隔 | 初回の試行からの経過（目安） |
|---|---|---|
| 1 回目 | 30 秒 | 30 秒 |
| 2 回目 | 2 分 | 2 分 30 秒 |
| 3 回目 | 10 分 | 12 分 30 秒 |
| 4 回目 | 30 分 | 42 分 30 秒 |
| 5 回目 | 1 時間 | 1 時間 42 分 30 秒 |
| 6 回目 | 3 時間 | 4 時間 42 分 30 秒 |
| 7 回目 | 6 時間 | 10 時間 42 分 30 秒 |
| 8 回目 | 12 時間 | 22 時間 42 分 30 秒（約 22 時間 42 分） |

8 回の再試行もすべて失敗すると、配信の `status` は `failed` になります。受け取り側の障害が約 22 時間 42 分を超えて続くと、自動の再試行では届きません。復旧後に、配信を再送してください。

同じエンドポイントへの配信が 5 日間続けてすべて失敗すると、Tsugi はそのエンドポイントを無効にし、アカウントの管理者にメールで知らせます。

障害から復旧したら、次の順に行ってください。API キーには、`endpoints:write`、`deliveries:read`、`deliveries:write` のスコープを付けてください。

1. エンドポイントが無効なら、`PATCH /endpoints/{id}` で `disabled` を `false` にします。
2. `GET /deliveries?endpoint_id=...&status=failed` で、届かなかった配信を探します。
3. 配信ごとに `POST /deliveries/{id}/replay` で再送します。

再送で新しく作られた配信の `Tsugi-Id` は、元のイベントの ID のままです。配信の記録は 30 日間保持されます。

#### 重複

Tsugi は、少なくとも 1 回届ける（at-least-once）ことを保証します。同じイベントが 2 回以上届くことがあるため、エンドポイントは `Tsugi-Id` で重複を取り除いてください。

```js
// processedIds：処理済みの Tsugi-Id を持つストア（本番ではデータベースなど、再起動で消えないもの）
const id = req.headers['tsugi-id'];
if (await processedIds.has(id)) {
  res.statusCode = 200;   // 処理済みでも 2xx を返す。2xx 以外を返すと、再試行が続く
  res.end();
  return;
}
// 本番では、この 2 行を 1 つのトランザクションにする
await handleEvent(event);
await processedIds.add(id);
```

- 重複と判定したときも、2xx を返してください。2xx 以外を返すと、Tsugi は再試行を続けます。
- イベントの処理と `Tsugi-Id` の記録は、同じトランザクションで行ってください。先に記録してから処理が失敗すると、再試行で届いたイベントを処理済みとして捨て、イベントが失われます。
- `Tsugi-Id` の記録は、再試行が終わる約 22 時間 42 分より長く残してください。再送（`replay`）も受け取るなら、配信の記録と同じ 30 日間を目安にしてください。
- 再送の `Tsugi-Id` は元のイベントと同じなので、すでに処理済みのイベントを再送すると、上の例のようにエンドポイントが重複として捨てます。処理済みのイベントをもう一度処理したいときは、記録を消してから再送してください。

送る側にも重複があります。`POST /events` の通信が途中で切れたとき、イベントが受け付けられたかは分かりません。`Idempotency-Key` を付けて同じリクエストをもう一度送ると、イベントが 2 件作られることを防げます（[3.3 節](#33-エラーの扱い)）。

#### 順序

Tsugi は、イベントが届く順序を保証しません。たとえば、`reservation.confirmed` が失敗して再試行を待つ間に、後で送った `reservation.cancelled` が先に届くことがあります。

イベントの順序に依存しないように、次のどちらかで実装してください。

- 送る側が、`data` に版番号（`version`）を入れる。受け取る側は、保存している版より古いイベントを捨てる。
- イベントを更新の知らせとして扱い、受け取ったら自分の API で最新の状態を取得する。

```js
// 保存している版より古いイベントは処理しない
if (event.data.version <= stored.version) {
  res.statusCode = 200;
  res.end();
  return;
}
```

### 3.3 エラーの扱い

API が返すエラーは、次の形です。分岐には `message` ではなく `code` を使ってください。

```json
{ "error": { "code": "rate_limited", "message": "...", "param": "..." } }
```

`param` は、該当するときだけ含まれます。

#### 再試行してよいか

| HTTP | `code` | 再試行 | 対処 |
|---|---|---|---|
| 400 | `invalid_request` | いいえ | `param` と `message` を見て、リクエストを直してから送ります |
| 401 | `unauthorized` | いいえ | API キーがあるか、有効かを確かめます |
| 403 | `forbidden` | いいえ | 操作に必要なスコープが API キーに付いているかを確かめます（[スコープの一覧](api-reference.md#12-認証とスコープ)） |
| 404 | `not_found` | いいえ | ID を確かめます |
| 409 | `idempotency_conflict` | いいえ | 同じ `Idempotency-Key` で、違う本文を送っています。キーか本文を直します |
| 413 | `payload_too_large` | いいえ | `data` を 256 KB 以内にします |
| 429 | `rate_limited` | はい。`Retry-After`（秒）の後 | 待ってから、もう一度送ります |
| 500 | `internal_error` | はい。間隔を空けて | 間隔を空けて、もう一度送ります |

レスポンスの `X-RateLimit-Limit` と `X-RateLimit-Remaining` ヘッダーで、レート制限の状況を確かめられます。制限に近づいたら、送る速さを落としてください。

#### もう一度送るときの重複を防ぐ

通信の失敗（タイムアウト、接続の切断）では、Tsugi がイベントを受け付けたかが分かりません。もう一度送るときは、最初のリクエストと同じ `Idempotency-Key` を付けてください。Tsugi は、同じキーを 24 時間保持します。

- 同じキーで同じ本文を送ると、最初のイベントが返ります（200）。新しいイベントは作られません。
- 同じキーで違う本文を送ると、409 `idempotency_conflict` が返ります。

キーには、送るイベントに 1 対 1 で決まる値（アプリ側の予約 ID と更新の版など）を使い、もう一度送るたびに作り直さないでください。

```js
async function sendEvent(event, idempotencyKey, maxAttempts = 5) {
  for (let attempt = 1; ; attempt++) {
    let res;
    try {
      res = await fetch(`${process.env.TSUGI_BASE_URL}/events`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${process.env.TSUGI_API_KEY}`,
          'Content-Type': 'application/json',
          'Idempotency-Key': idempotencyKey,   // もう一度送るときも同じキー
        },
        body: JSON.stringify(event),
      });
    } catch (err) {
      if (attempt >= maxAttempts) throw err;
      await sleep(2 ** attempt * 1000);
      continue;
    }

    if (res.ok) return res.json();   // 202（新しく受け付けた）または 200（同じキーでもう一度送った）

    const { error } = await res.json();
    const retryable = error.code === 'rate_limited' || error.code === 'internal_error';
    if (!retryable || attempt >= maxAttempts) {
      throw new Error(`${res.status} ${error.code}: ${error.message}`);
    }
    const waitSec =
      error.code === 'rate_limited' ? Number(res.headers.get('retry-after')) : 2 ** attempt;
    await sleep(waitSec * 1000);
  }
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
```

#### 配信の失敗を調べる

配信の `attempts` に、試行ごとの結果が残ります。`GET /deliveries/{id}` で調べてください。

| `response_status` | `error` | 意味 |
|---|---|---|
| 数値 | `null` | エンドポイントが、その HTTP ステータスを返した |
| `null` | `timeout` | 10 秒以内に応答がなかった |
| `null` | `connection_error` | 接続できなかった |
| `null` | `tls_error` | TLS の接続に失敗した |

### 3.4 シークレットの更新

シークレットが漏れた疑いがあるとき、定期的に入れ替えるとき、シークレットを保存し損ねたときに、`POST /endpoints/{id}/rotate-secret` で新しいシークレットを発行してください。この操作には、`endpoints:write` スコープが要ります。

```bash
curl -sS -X POST "$TSUGI_BASE_URL/endpoints/$TSUGI_ENDPOINT_ID/rotate-secret" \
  -H "Authorization: Bearer $TSUGI_API_KEY"
```

```json
{ "secret": "whsec_..." }
```

古いシークレットは、更新から 24 時間は有効です。その間の配信には、新しいシークレットと古いシークレットの両方で作った署名が付くため、配信を止めずに入れ替えられます。

1. `rotate-secret` を呼び、レスポンスの `secret` を保存します。
2. 更新から 24 時間以内に、エンドポイントの検証で使うシークレットを、新しいものに替えます。署名が 2 つ付く間は、新旧どちらのシークレットでも検証できます。
3. 替えた後にイベントを送り、配信の `status` が `succeeded` になることを確かめます。

24 時間を過ぎると、古いシークレットで作った署名は付かなくなります。それまでに替えていないエンドポイントでは、検証が失敗し、配信が再試行されます。

## 4. 本番に向けて

| 確かめること | 参照 |
|---|---|
| ベース URL を `https://api.tsugi.example/v1` に、API キーを `tsk_live_` のキーにしている | [1.2 節](#12-環境) |
| API キーに、使う操作のスコープだけを付けている | [API リファレンス](api-reference.md#12-認証とスコープ) |
| エンドポイントが署名を検証し、一致しなければ 2xx 以外を返す | [3.1 節](#31-署名の検証) |
| 10 秒以内に 2xx を返し、重い処理を後回しにしている | [3.2 節](#32-再試行と重複順序) |
| `Tsugi-Id` で重複を取り除き、順序に依存しない | [3.2 節](#32-再試行と重複順序) |
| `POST /events` に `Idempotency-Key` を付け、429 と 500 では、もう一度送っている | [3.3 節](#33-エラーの扱い) |
| シークレットを入れ替える手順を決めている | [3.4 節](#34-シークレットの更新) |
