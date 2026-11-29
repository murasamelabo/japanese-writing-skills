# OpenID Connect の基本と、Tobira でログインを付けるには

サンプル株式会社 開発部 社内勉強会
2026 年 11 月

発表：認証基盤チーム

Note: 約 1 分。今日は 30 分で、前半に OpenID Connect の仕組み、後半に Tobira での設定と、間違えやすい所を話します。来月から 3 つの Web アプリを Tobira に切り替えるので、そのときに迷わないことが目的です。スライドは後日 Wiki に載せます。質問は最後の 5 分で受けますが、途中でも手を挙げてください。

---

## 今日のゴール：ログインを付けるときの全体像をつかむ

次の 3 つを、自分の言葉で説明できる状態にする。

1. だれが何をするか（アプリ、Tobira、ユーザーの役割）
2. どの値を設定するか（issuer、client_id、redirect_uri など）
3. どこを検証するか（ID トークンの確認項目）

あわせて、よく間違える 4 点を押さえる。

- issuer の不一致
- redirect_uri の完全一致
- PKCE
- sub を識別子に使う

手順を全部追う回ではない。手順書は別にある（最後のスライドを参照）。

Note: 約 1 分。今日は手順の説明ではなく、全体像の説明です。細かい手順は Wiki の「Tobira 移行手順」にあるので、ここでは覚えなくて構いません。代わりに、間違えると原因が分かりにくい 4 点を、後半で 1 枚ずつ取り上げます。

---

## OpenID Connect は、ログインを別のサーバーに任せる約束事

- 自分のアプリでパスワードを受け取らない。ログイン画面とパスワードの確認は、専用のサーバーが担当する。
- アプリは「この人は確かにログインした」という証明（ID トークン）を受け取る。
- OpenID Connect（OIDC）は、そのやり取りの決まり。OAuth 2.0 の上に作られている。

| 役割 | 今回だと | 何をするか |
| --- | --- | --- |
| OP（OpenID Provider） | Tobira | ユーザーを認証し、トークンを発行する |
| RP（Relying Party） | 自分たちの Web アプリ | OP に認証を任せ、結果を検証して使う |
| ユーザー | 社員 | ブラウザーで操作する |

Note: 約 2 分。OAuth は「アプリに権限を渡す」ための決まりで、OIDC はそこに「だれがログインしたか」を足したものです。覚える言葉は OP と RP の 2 つだけで、Tobira が OP、自分たちのアプリが RP です。OP という呼び方は Tobira のドキュメントでも出てきます。パスワードを自前で持たなくてよくなる点が、移行の一番のうれしさです。

---

## Tobira は OP として動く、設定ファイルと CLI で操作する IdP

- オープンソース（Apache-2.0）。現行は 1.4。
- 単体のバイナリか、コンテナーイメージ（`ghcr.io/example/tobira:1.4`）で動く。
- 管理画面はない。設定は YAML ファイルと CLI（`tobira`）で行う。
- 対応するフローは Authorization Code フロー（PKCE 付き）。Implicit、Hybrid、Password は非対応。
- ユーザーは内蔵、または LDAP から引く。

Note: 約 1 分。Tobira は OIDC の OP として動く IdP です。管理画面がないので、クライアントの登録は YAML か CLI で行います。非対応のフローが多いのは意図的で、迷う選択肢が少ないと考えてください。ログインのフローは 1 種類、Authorization Code フローだけ覚えれば足ります。

---

## ログインの流れ：コードを受け取り、サーバー側でトークンに交換する

1. ユーザーが、アプリのログインボタンを押す。
2. アプリが、ユーザーのブラウザーを Tobira の認可エンドポイントへ移動させる。
3. Tobira がユーザーを認証する（ログイン画面）。
4. Tobira が、ブラウザーを redirect_uri に戻す。URL に、1 回限りの認可コードが付く。
5. アプリのサーバーが、認可コードを Tobira のトークンエンドポイントに送る。
6. Tobira が、ID トークンとアクセストークンを返す。
7. アプリが ID トークンを検証し、ユーザーを自分のセッションに結びつける。

ポイント：トークンは、ブラウザーを経由せず、サーバー同士のやり取りで渡る。ブラウザーを通るのは認可コードだけ。

Note: 約 3 分。ここが全体の背骨です。手順 2 と 4 でブラウザーが行き来し、手順 5 と 6 はサーバーから Tobira へ直接つなぎます。認可コードは寿命が 60 秒で 1 回しか使えません。盗まれにくいように、わざと短くしています。この 7 手順のうち、アプリ側が自分で書くのは 2、5、7 です。多くはライブラリが行いますが、どの値を渡すかは自分で決めることになります。

---

## 認可リクエスト：アプリが組み立てる URL

ブラウザーを移動させる先の URL。ここで値が 1 つ違うだけで、ログイン画面にすら進めない。

```
https://id.example.com/oauth2/authorize
  ?response_type=code
  &client_id=sample-web
  &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
  &scope=openid%20profile%20email
  &state=（リクエストごとのランダム値）
  &nonce=（リクエストごとのランダム値）
  &code_challenge=（code_verifier の SHA-256）
  &code_challenge_method=S256
```

| パラメーター | 役割 |
| --- | --- |
| scope | `openid` は必須。ないと 400 `invalid_scope` |
| state | 戻ってきたときに、自分が出したリクエストか確かめる |
| nonce | ID トークンに入って戻る。リプレイ攻撃を防ぐ |
| code_challenge | PKCE。後で詳しく説明する |

Note: 約 2 分。実際の URL は 1 行ですが、読みやすいように改行しています。覚えてほしいのは、これを組み立てるのがアプリだということです。ライブラリを使えば自動で組み立てますが、client_id と redirect_uri と scope は設定として自分で渡します。state と nonce はリクエストごとにランダムに作り、戻ってきたときに照合します。ライブラリがやってくれるか、設定で有効にする必要があるかは、使うライブラリの説明で確認してください。

---

## 3 種類のトークン：役割も寿命も違う

| トークン | 何のためか | Tobira の既定の寿命 |
| --- | --- | --- |
| ID トークン | 「だれがログインしたか」の証明。アプリが検証して読む | 1 時間 |
| アクセストークン | API を呼ぶための通行証 | 15 分 |
| リフレッシュトークン | アクセストークンを取り直すための鍵 | 30 日 |

- ID トークンとアクセストークンは JWT。リフレッシュトークンは不透明な文字列。
- リフレッシュトークンは、`offline_access` を要求し、クライアントの `grant_types` に `refresh_token` があるときだけ発行される。
- 使うたびに新しいものに替わる。古いものを再利用すると、その系列がすべて失効する。

Note: 約 2 分。ログインの確認に使うのは ID トークンだけです。アクセストークンは、API を呼ぶときのものなので、ログインの判定には使いません。ここは混ざりやすいので強調します。リフレッシュトークンは、使うたびに新しいものを返す作りです。つまり、保存し直さないと次回から失敗します。古いものを再利用すると盗用とみなされ、系列ごと失効します。

---

## ID トークンの検証：5 つの項目を必ず確かめる

| 確認すること | 何と比べるか |
| --- | --- |
| 署名 | Tobira の JWKS にある公開鍵（`kid` で選ぶ） |
| iss | 設定した issuer と完全に同じか |
| aud | 自分の client_id を含むか |
| exp | 期限が切れていないか |
| nonce | 認可リクエストで送った値と同じか |

- 検証に通るまで、ID トークンの中身を信用しない。
- JWKS はキャッシュしてよい。ただし、知らない `kid` が来たら JWKS を取り直す。鍵を回転した直後に起きる。
- ID トークンを自分で解読するコードは書かない。実績のある OIDC ライブラリを使う。

Note: 約 2 分。今日の 3 つ目のゴールの「どこを検証するか」がこのスライドです。ライブラリは標準でこの 5 つを確かめますが、iss と aud は、自分が渡した設定と比べて確かめます。つまり設定が違うと、検証が失敗します。次のスライドから、その代表例を見ます。鍵の回転については、Tobira は古い公開鍵を既定で 7 日間 JWKS に残します。それでも、知らない kid が来たら取り直す作りにしておいてください。

---

## Tobira 側の設定：issuer を決め、クライアントを登録する

設定ファイル（既定は `/etc/tobira/tobira.yaml`）の抜粋。

```yaml
issuer: https://id.example.com
clients:
  - client_id: sample-web
    client_name: サンプル Web
    client_type: confidential
    client_secret: ${SAMPLE_WEB_SECRET}
    token_endpoint_auth_method: client_secret_basic
    redirect_uris:
      - https://app.example.com/callback
    post_logout_redirect_uris:
      - https://app.example.com/
    grant_types: [authorization_code, refresh_token]
    scopes: [openid, profile, email, offline_access]
```

- 設定の検査だけしたいときは `tobira config check`。
- client_secret は環境変数かファイル参照で渡す。YAML に直接書かない。

Note: 約 2 分。Tobira の設定のうち、アプリの担当者が関わるのは clients の部分です。issuer は Tobira 側で 1 つ決まっていて、私たちのチームが管理します。皆さんは、自分のアプリ用のクライアントを 1 つ登録することになります。サーバー側で秘密を持てる Web アプリは confidential にします。登録は YAML のほか、CLI の `tobira clients create` でもできます。CLI で作った場合、client_secret は作成時に 1 回しか表示されないので、その場で保管してください。

---

## アプリ側の設定：必要な値は 4 つだけ

| 値 | 例 | どこから来るか |
| --- | --- | --- |
| issuer | `https://id.example.com` | Tobira の設定と同じ値 |
| client_id | `sample-web` | Tobira に登録した値 |
| client_secret | （秘密値） | Tobira への登録時に発行。環境変数かシークレットで渡す |
| redirect_uri | `https://app.example.com/callback` | Tobira に登録した値と同じ |

- エンドポイントの URL を 1 つずつ書く必要はない。issuer に `/.well-known/openid-configuration` を付けた URL（Discovery）に、認可、トークン、JWKS などの URL が載っている。多くのライブラリは、issuer を渡すだけで Discovery を読む。
- Tobira 側とアプリ側で、同じ値を 2 か所に持つ。ずれると動かない。

Note: 約 1 分。アプリ側で用意する値は、実質この 4 つです。エンドポイントの URL は、ライブラリが Discovery から読むので、手で書かないでください。手で書くと、移行後に URL が変わったときに直し忘れます。client_secret は、コードや Git に入れないでください。

---

## つまずき 1：issuer は、1 文字も違えてはいけない

- アプリに設定する issuer と、ID トークンの `iss` が完全に同じでないと、検証に失敗する。
- Tobira の issuer は、https の URL で、末尾のスラッシュなし。リバースプロキシの外から見える URL と完全一致させる。
- よくあるずれ
  - 末尾のスラッシュの有無（`https://id.example.com` と `https://id.example.com/`）
  - プロキシの内側の URL（`http://tobira:8080` など）を設定してしまう
  - http と https の違い
- 症状：ログイン自体は成功するのに、アプリに戻った後で「iss の検証に失敗」と出る。
- 開発用に `http://localhost:*` だけは許可されている。

Note: 約 2 分。実際によく起きる間違いです。Tobira の画面でログインは通るので、Tobira の不具合に見えますが、原因はアプリ側に設定した issuer が違うことです。切り分けのコツは、Discovery の URL を開いて、中の `issuer` の値をそのままコピーしてアプリに設定することです。

---

## つまずき 2：redirect_uri は、完全一致で比べられる

- 認可リクエストの redirect_uri は、Tobira に登録した値と完全に同じでないと拒否される。
- ワイルドカードは使えない。クエリ文字列も含めて比べる。
- http は `http://localhost` と `http://127.0.0.1` だけ許可（ポートは任意）。それ以外の http は、Tobira の起動時に設定エラーになる。
- 環境ごとに URL が違うなら、すべて登録する。

| 登録した値 | アプリが送った値 | 結果 |
| --- | --- | --- |
| `https://app.example.com/callback` | `https://app.example.com/callback` | 通る |
| `https://app.example.com/callback` | `https://app.example.com/callback/` | 拒否 |
| `https://app.example.com/callback` | `https://app.example.com/callback?from=top` | 拒否 |

Note: 約 1 分 30 秒。パスの末尾のスラッシュ 1 文字でも拒否されます。ステージング用と本番用で URL が違う場合は、両方を redirect_uris に並べて登録してください。ログアウト後の戻り先である post_logout_redirect_uri も同じく完全一致です。

---

## つまずき 3：PKCE は付ける。方式は S256 だけ

- PKCE は、盗まれた認可コードを使わせないための仕組み。
  1. アプリが、ランダムな code_verifier を作って保持する。
  2. その SHA-256 を code_challenge として、認可リクエストに付ける。
  3. トークンの交換時に code_verifier を送る。一致しなければ Tobira は拒否する。
- Tobira では、`code_challenge_method` は `S256` のみ。`plain` は 400 `invalid_request`。
- public クライアント（SPA、モバイル、デスクトップ）は PKCE が必須。
- confidential クライアントでも付けることを推奨。設定 `require_pkce: true` で必須にできる。

Note: 約 2 分。サーバー側のアプリは client_secret を持っているので、PKCE は要らないと思いがちです。しかし、認可コードが盗まれる経路は secret では守れないので、付けるのが今の標準的な考え方です。ライブラリには PKCE の有効化の設定があるはずなので、移行のときに有効にしてください。method に plain を指定するライブラリの設定は、Tobira ではエラーになります。

---

## つまずき 4：ユーザーの識別子は sub を使う

- ID トークンの `sub` は、Tobira の内部ユーザー ID（UUID）。ユーザー名を変えても変わらない。
- アプリのユーザーテーブルは、`iss` と `sub` の組み合わせで結びつける。
- メールアドレスを識別子にしない。変わることがあり、別人に付け替わるおそれもある。
- 既定では、ID トークンに入るのは `sub`、`iss`、`aud`、`exp`、`iat`、`auth_time`、`nonce`、`at_hash` だけ。名前やメールは入らない。
  - `profile` と `email` のクレームは、UserInfo エンドポイントで取る。
  - クライアントごとに `claims_in_id_token: true` を設定すると、ID トークンにも入れられる。

Note: 約 2 分。今のアプリはメールアドレスでユーザーを引いている所が多いはずです。移行の作業で一番手間が増えるのはここです。既存ユーザーの対応表を、メールアドレスから sub に切り替える段取りが要ります。その段取りはチームで相談してください。また、ID トークンにメールが入っていなくて驚く人が多いので、UserInfo を呼ぶか、claims_in_id_token を設定する、と覚えてください。

---

## ログアウト：アプリのセッションと Tobira のセッションは別

- アプリのログアウトだけでは、Tobira のセッションが残る。
- RP-Initiated Logout：アプリが、ユーザーを `/oauth2/logout?id_token_hint=...&post_logout_redirect_uri=...&state=...` に移動させる。post_logout_redirect_uri は登録済みの値と完全一致。
- Back-Channel Logout：クライアントに `backchannel_logout_uri` を設定すると、Tobira が logout_token（JWT）を POST してくる。アプリは、署名、iss、aud、events を検証し、該当のセッションを消す。
  - 1.4 では、失敗しても再送されない。
- Front-Channel Logout は非対応。

Note: 約 1 分。最初の移行ではログインを優先し、ログアウトは、まず RP-Initiated で足りるかを各チームで判断してください。Back-Channel を使う場合は、再送がない点に注意が要ります。受け取りに失敗すると、アプリ側のセッションが残る可能性があります。

---

## 移行の前に、自分のアプリで確かめること

- [ ] issuer を、Discovery の値のまま設定した（末尾のスラッシュなし）
- [ ] redirect_uri を、環境ごとに全部登録した。アプリが送る値と完全に同じ
- [ ] PKCE（S256）を有効にした
- [ ] ユーザーを `iss` と `sub` で結びつける。メールアドレスは使わない
- [ ] ID トークンの検証（署名、iss、aud、exp、nonce）をライブラリに任せている
- [ ] client_secret を、コードや Git に入れていない
- [ ] 知らない `kid` が来たら JWKS を取り直す

Note: 約 1 分。今日の内容のまとめです。移行の作業を始める前に、この 7 項目を 1 つずつ確認してください。出席できなかった方は、ここだけ読んでも要点が分かります。

---

## 困ったときは、ここへ

- 質問：社内チャットの `#auth-help`
- 手順書：Wiki の「Tobira 移行手順」
- 来月から、3 つの Web アプリを、各チームが Tobira に切り替える。

質問は、ここから 5 分間受け付けます。

Note: 約 1 分。まとめると、全体像は、アプリが Tobira にログインを任せ、戻ってきた ID トークンを検証して使う、という流れです。移行で迷ったら、まず Wiki の手順書、次に #auth-help で聞いてください。#auth-help には認証基盤チームがいます。ここから質疑の時間です。
