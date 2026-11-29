# OpenID Connect の概要と Tobira での設定方法

対象バージョン：Tobira 1.4

このドキュメントは、自社の Web アプリにログインを付けたい開発者・運用者向けです。前半で OpenID Connect（OIDC）の仕組みを説明し、後半で Tobira を立ち上げて、サーバー側の Web アプリを最初のクライアントとして登録するところまで進めます。

本書では、会社名を「サンプル株式会社」、ドメインを example.com として説明します。

## 1. 先に全体像

- OIDC は、アプリが自分でパスワードを預からずに、別のサーバー（IdP）にログインを任せるための仕組みです。
- アプリは、IdP が署名した「ID トークン」を受け取ります。ID トークンには、誰がいつログインしたかが書かれています。
- Tobira は、この IdP の役を担うオープンソースのソフトウェアです。設定は YAML ファイルと CLI（`tobira`）で行います。1.x には管理画面がありません。

## 2. OIDC の仕組み

### 2.1 登場する役割

| 役割 | 呼び方 | 本書の例 |
| --- | --- | --- |
| ログインする人 | エンド ユーザー | サンプル株式会社の社員 |
| ログインを任せる先 | OpenID Provider（OP）。一般に IdP とも呼ぶ | Tobira（`https://id.example.com`） |
| ログインを任せるアプリ | Relying Party（RP）。OAuth 2.0 では「クライアント」 | 社内 Web アプリ（`https://app.example.com`） |

本書では、Tobira 側から見た RP を「クライアント」と呼びます。

### 2.2 OAuth 2.0 との関係

OAuth 2.0 は「アプリが、ユーザーの代わりに API を呼ぶ許可（認可）を得る」ための仕組みです。OIDC は、その上に「ユーザーが誰か（認証）」を伝える層を足したものです。足されたものは次の 3 つです。

- ID トークン：ログイン結果を表す署名つきの JWT
- `openid` スコープ：OIDC を使うという宣言
- UserInfo エンドポイントと Discovery：ユーザー情報の取得口と、設定の自動取得口

### 2.3 Authorization Code フロー

Tobira が対応するのは、認可コードを使うフロー（Authorization Code フロー）だけです。Implicit フローと Hybrid フローには対応していません。流れは次のとおりです。

1. ユーザーがアプリでログインを押す。
2. アプリは、ユーザーのブラウザーを Tobira の認可エンドポイントへ移動させる（認可リクエスト）。
3. ユーザーが Tobira でログインする。
4. Tobira は、ブラウザーをアプリの `redirect_uri` へ戻す。このとき URL に短命の「認可コード」が付く。
5. アプリのサーバーが、認可コードをトークン エンドポイントへ直接送る。
6. Tobira が、ID トークンとアクセス トークンを返す。
7. アプリは ID トークンを検証し、ログイン済みとして扱う。

ポイントは、トークンがブラウザーを経由しない点です。ブラウザーを通るのは認可コードだけで、その有効期間は 60 秒、使える回数は 1 回です。

認可リクエストの主なパラメーターは次のとおりです。

| パラメーター | 意味 |
| --- | --- |
| `response_type` | `code` を指定する |
| `client_id` | クライアントの ID |
| `redirect_uri` | 認可コードの戻り先。登録した値と完全に一致させる |
| `scope` | 要求するスコープ。`openid` は必須 |
| `state` | CSRF 対策の乱数。戻ってきたときに、送った値と一致するか確かめる |
| `nonce` | リプレイ対策の乱数。ID トークンの `nonce` クレームと一致するか確かめる |
| `code_challenge`、`code_challenge_method` | PKCE 用。次の節を参照 |

### 2.4 PKCE

PKCE（RFC 7636）は、盗まれた認可コードを悪用されないための仕組みです。

1. アプリが、毎回ランダムな文字列 `code_verifier` を作る。
2. そのハッシュ値を `code_challenge` として認可リクエストに付ける。
3. トークン リクエストで元の `code_verifier` を送る。Tobira は、ハッシュ値が最初の `code_challenge` と合うか確かめる。

Tobira では `code_challenge_method` に `S256` だけを使えます。`plain` を指定すると、400 `invalid_request` になります。

- public クライアントでは PKCE が常に必須です。
- confidential クライアントでも PKCE を推奨します。クライアントの設定に `require_pkce: true` を書くと、必須にできます。

### 2.5 トークン

| トークン | 形式 | 用途 | 既定の有効期間 |
| --- | --- | --- | --- |
| ID トークン | JWT（RS256 か ES256 で署名） | ログインした人と時刻を、アプリに伝える | 1 時間 |
| アクセス トークン | JWT（RFC 9068 形式、`typ: at+jwt`） | API を呼ぶときに提示する | 15 分 |
| リフレッシュ トークン | 不透明な文字列 | 新しいトークンをもらい直す | 30 日 |

- ID トークンは暗号化しません（JWE には非対応）。署名だけです。
- アクセス トークンの `aud`（宛先）は、既定では issuer です。
- リフレッシュ トークンは、使うたびに新しいものが返り、古いものはすぐに失効します（ローテーション）。失効済みのものが再び使われると、Tobira は盗用とみなし、その系列のトークンをすべて失効させます。

### 2.6 ID トークンの中身

Tobira の ID トークンに、既定で入るクレームは次のものだけです。

| クレーム | 意味 |
| --- | --- |
| `iss` | 発行者。Tobira の issuer |
| `sub` | ユーザーの識別子 |
| `aud` | 宛先。クライアントの `client_id` |
| `exp`、`iat` | 有効期限と発行時刻 |
| `auth_time` | ユーザーが認証された時刻 |
| `nonce` | 認可リクエストで要求した場合だけ入る |
| `at_hash` | アクセス トークンのハッシュ値 |

名前やメールアドレスなどのクレームは、既定では ID トークンに入りません。UserInfo エンドポイント（`/oauth2/userinfo`）で取得します。クライアントごとに `claims_in_id_token: true` を設定すると、ID トークンにも入ります。

要求できるスコープと、対応するクレームは次のとおりです。

| スコープ | クレーム |
| --- | --- |
| `openid` | `sub` など（必須。ないと 400 `invalid_scope`） |
| `profile` | `name`、`preferred_username`、`updated_at` |
| `email` | `email`、`email_verified` |
| `offline_access` | クレームはない。リフレッシュ トークンを要求する |

リフレッシュ トークンが返るのは、`offline_access` を要求し、かつクライアントの `grant_types` に `refresh_token` があるときだけです。

**ユーザーの識別には `sub` を使ってください。** Tobira の `sub` は内部のユーザー ID（UUID）で、ユーザー名を変えても変わりません。メールアドレスは変わりうるので、識別子には使わないでください。

### 2.7 アプリ側が行う ID トークンの検証

ID トークンを受け取ったアプリは、少なくとも次を確認します。

1. 署名が、Tobira の JWKS（公開鍵の一覧）の鍵で正しい。
2. `iss` が、アプリに設定した issuer と完全に一致する。
3. `aud` に、自分の `client_id` が含まれる。
4. `exp` を過ぎていない。
5. `nonce` が、認可リクエストで送った値と一致する。

通常は OIDC 対応のライブラリーが行いますが、何を確かめているかは知っておいてください。

JWKS はキャッシュしてかまいません。ただし、知らない `kid`（鍵の ID）の署名が来たら、JWKS を取り直してください。Tobira が鍵を回転した直後に起きる、正常な動きです。

### 2.8 Discovery

OIDC の IdP は、自分のエンドポイントの一覧を `/.well-known/openid-configuration` で公開します。対応するライブラリーは、issuer の URL を 1 つ渡すだけで、残りをここから読みます。

## 3. Tobira のエンドポイント

issuer が `https://id.example.com` の場合です。

| 用途 | パス |
| --- | --- |
| Discovery | `/.well-known/openid-configuration` |
| 認可 | `/oauth2/authorize` |
| トークン | `/oauth2/token` |
| UserInfo | `/oauth2/userinfo` |
| JWKS | `/oauth2/jwks` |
| 失効（RFC 7009） | `/oauth2/revoke` |
| イントロスペクション（RFC 7662） | `/oauth2/introspect` |
| ログアウト（`end_session_endpoint`） | `/oauth2/logout` |

### 対応しないもの

次のものは、Tobira 1.4 では使えません。

- フロー：Implicit、Hybrid、Resource Owner Password Credentials、デバイス フロー
- 登録：Dynamic Client Registration（2.0 で検討中）
- ログアウト：Front-Channel Logout

対応するグラントは `authorization_code`、`refresh_token`、`client_credentials` です。

## 4. Tobira を立ち上げる

### 4.1 入手

- 単体のバイナリ（Linux / macOS、amd64 / arm64）
- コンテナー イメージ `ghcr.io/example/tobira:1.4`

### 4.2 設定ファイルの基本

- 設定ファイルは、既定では `/etc/tobira/tobira.yaml` です。`--config` で変えられます。
- 環境変数で上書きできます。名前は `TOBIRA_` に、設定のパスを大文字にしてつなげたものです。たとえば `server.port` は `TOBIRA_SERVER_PORT` です。
- 秘密の値（DB のパスワード、`client_secret`）は、環境変数か `file:///run/secrets/...` 形式のファイル参照で渡すことを推奨します。YAML に直接書かないでください。

### 4.3 issuer

`issuer` は必須です。次の条件を守ってください。

- `https` の URL で、末尾にスラッシュを付けない。
- リバース プロキシの外から見える URL と、完全に一致させる。

一致していないと、アプリ側の ID トークンの `iss` の検証が失敗します。開発用に限り、`http://localhost:*` を使えます。

### 4.4 最小の設定ファイル

```yaml
issuer: https://id.example.com
server:
  port: 8080
storage:
  driver: postgres        # postgres | sqlite（sqlite は開発用。本番非推奨）
  dsn: ${TOBIRA_STORAGE_DSN}
keys:
  algorithm: RS256        # RS256（既定） | ES256
  rotation_grace: 168h    # 回転後、古い公開鍵を JWKS に残す期間（既定 7 日）
tokens:
  id_token_ttl: 1h
  access_token_ttl: 15m
  refresh_token_ttl: 720h # 30 日
  authorization_code_ttl: 60s
users:
  source: builtin         # builtin | ldap
```

| 項目 | 説明 |
| --- | --- |
| `server.port` | 待ち受けるポート。既定は 8080（HTTP） |
| `storage.driver` | `postgres` か `sqlite`。本番では `postgres` を使う |
| `keys.algorithm` | 署名の方式。`RS256`（既定）か `ES256` |
| `tokens.*` | 各トークンの有効期間。上の値は既定と同じ |
| `users.source` | ユーザーの置き場。`builtin` か `ldap` |

LDAP を使う場合は、`users.ldap.attributes` で LDAP の属性とクレームを対応付けます。たとえば `email: mail` と書きます。

署名鍵は、初回の起動時に自動で作られ、storage に保存されます。

**TLS について。** 既定のポートは HTTP です。TLS は、前段のリバース プロキシで終端する想定です。Tobira 自身で終端するときは、`server.tls.cert_file` と `server.tls.key_file` を設定します。

### 4.5 検査と起動

```sh
tobira config check            # 設定の検査だけを行う
tobira serve                   # 起動する
tobira serve --config ./tobira.yaml   # 設定ファイルを指定する場合
```

必ず、起動の前に `tobira config check` を実行してください。

### 4.6 動作の確認

起動したら、Discovery の応答を確かめます。

```sh
curl https://id.example.com/.well-known/openid-configuration
```

次の点を見てください。

- `issuer` の値が、設定ファイルの `issuer` と同じ。
- 各エンドポイントの URL が、外から見える `https://id.example.com/...` になっている。

ヘルスチェックには、`/healthz`（プロセスが生きているか）と `/readyz`（DB への接続を含む）を使えます。

## 5. 最初のクライアントを登録する

ここでは、サンプル株式会社の社内 Web アプリ（`https://app.example.com`）を登録します。サーバー側で秘密を持てるので、`confidential` クライアントです。

### 5.1 クライアントの種類

| 種類 | 対象 | トークン エンドポイントの認証 | PKCE |
| --- | --- | --- | --- |
| `confidential` | サーバー側で秘密を持てるアプリ | `client_secret_basic`（既定）、`client_secret_post`、`private_key_jwt` | 推奨 |
| `public` | SPA、モバイル、デスクトップ | `none` | 必須 |

`private_key_jwt` を使うときは、`jwks_uri` か `jwks` も設定します。

### 5.2 設定ファイルで登録する

設定ファイルの `clients:` に追加します。

```yaml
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

`client_secret` は、環境変数 `SAMPLE_WEB_SECRET` から渡します。YAML に直接書かないでください。

### 5.3 CLI で登録する

DB に保存する方法もあります。

```sh
tobira clients create --name "サンプル Web" --type confidential \
  --redirect-uri https://app.example.com/callback
```

- この方法で `client_secret` を作ると、表示されるのは作成時の 1 回だけです。保存されるのはハッシュなので、後から見ることはできません。必ず控えてください。
- 設定ファイルに定義した `client_id` と同じものは作れません。

### 5.4 redirect_uri の決まり

- 登録した値と**完全一致**で比較します。クエリ文字列も含みます。ワイルドカードは使えません。
- `http` を使えるのは、`http://localhost` と `http://127.0.0.1` だけです（ポートは自由）。ほかの `http` の URL を登録すると、起動時に設定エラーになります。
- 本番では `https` を使ってください。

## 6. アプリ側の設定

OIDC 対応のライブラリーに、次の値を渡します。

| 設定項目 | 値 |
| --- | --- |
| issuer（または Discovery の URL） | `https://id.example.com` |
| client_id | `sample-web` |
| client_secret | 5.2 または 5.3 で用意した値 |
| redirect_uri | `https://app.example.com/callback`（登録した値と同じ） |
| scope | `openid profile email` |

多くのライブラリーは、issuer を渡すと Discovery を自動で読み、`state`、`nonce`、PKCE も自動で付けます。

### ログインの確認手順

1. アプリのログイン ボタンを押し、`https://id.example.com/oauth2/authorize` に移ることを確かめる。
2. Tobira でログインする。
3. `https://app.example.com/callback` に戻り、アプリがログイン済みになることを確かめる。
4. アプリが受け取った ID トークンの `sub` を、ユーザーの識別子として保存しているか確かめる。

> ユーザーの登録方法（`users.source: builtin` の場合）は、本書では扱いません。ログインを試す前に、Tobira にユーザーを用意しておいてください。

### 起きやすい失敗

| 症状 | 確かめること |
| --- | --- |
| アプリで ID トークンの `iss` の検証に失敗する | Tobira の `issuer` が、外から見える URL と完全に一致しているか。末尾のスラッシュはないか |
| 認可リクエストがエラーになる | `redirect_uri` が登録した値と完全一致か。`scope` に `openid` があるか |
| 400 `invalid_request` | `code_challenge_method` が `S256` か（`plain` は使えない） |
| 400 `invalid_scope` | `scope` に `openid` が入っているか |
| リフレッシュ トークンが返らない | `offline_access` を要求したか。クライアントの `grant_types` に `refresh_token` があるか |
| 署名の検証に失敗する | 鍵の回転後なら、未知の `kid` で JWKS を取り直しているか |

## 7. ログアウト

ログアウトの方法は 2 つあります。

### 7.1 RP-Initiated Logout

アプリが、ユーザーのブラウザーを次の URL へ移動させます。

```
https://id.example.com/oauth2/logout?id_token_hint=<ID トークン>&post_logout_redirect_uri=https://app.example.com/&state=<乱数>
```

- `post_logout_redirect_uri` は、クライアントに登録した値と完全一致させます（5.2 の例では `https://app.example.com/`）。
- ログアウトが済むと、ブラウザーは `post_logout_redirect_uri` に戻ります。

### 7.2 Back-Channel Logout

クライアントに `backchannel_logout_uri` を設定すると、Tobira でログアウトが起きたときに、Tobira がそのアプリのサーバーへ `logout_token`（JWT）を POST します。アプリは次を検証し、該当するセッションを消します。

- 署名
- `iss`
- `aud`
- `events`

1.4 では、送信に失敗しても再送しません。アプリ側のセッションには、有効期限も設ける設計にしてください。

Front-Channel Logout には対応していません。

## 8. 運用のポイント

### 8.1 鍵の回転

```sh
tobira keys rotate
```

新しい鍵を作り、以後の署名に使います。古い公開鍵は、`keys.rotation_grace`（既定 7 日）の間、JWKS に残ります。この間に発行済みのトークンは、古い鍵でも検証できます。アプリが未知の `kid` で JWKS を取り直す実装になっていれば、回転しても止まりません。

署名方式を ES256 にしたいときは `keys.algorithm: ES256` を設定します。ES256 は 1.4 から使えます。

### 8.2 メトリクスとログ

- `/metrics` に、Prometheus 形式でメトリクスが出ます。既定では無効です。`observability.metrics: true` で有効にします。
- ログは JSON で、標準出力に出ます。

### 8.3 本番に出す前の確認

- [ ] `issuer` が、外から見える `https` の URL と完全に一致している
- [ ] `storage.driver` が `postgres` である（`sqlite` は開発用）
- [ ] DB のパスワードと `client_secret` を、環境変数かファイル参照で渡している
- [ ] `redirect_uris` と `post_logout_redirect_uris` が `https` である
- [ ] `tobira config check` が通る
- [ ] `/readyz` が成功する
- [ ] アプリで、ログインとログアウトの両方を確かめた

## 付録：1.3 からの変更点

- 署名鍵に ES256 を選べるようになりました。
- Back-Channel Logout に対応しました。

## 付録：参考にした標準

- OpenID Connect Core 1.0、Discovery 1.0、RP-Initiated Logout 1.0、Back-Channel Logout 1.0
- OAuth 2.0（RFC 6749）、PKCE（RFC 7636）、Token Revocation（RFC 7009）、Token Introspection（RFC 7662）、JWT アクセス トークン（RFC 9068）
