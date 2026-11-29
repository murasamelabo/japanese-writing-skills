# OpenID Connect の概要と Tobira の設定

OpenID Connect（OIDC）は、アプリが自分でパスワードを預からずに、ID プロバイダー（IdP）にユーザーの認証を任せるための仕様です。Tobira 1.4 は、この IdP の側を担うオープンソース ソフトウェアで、設定は YAML ファイルと CLI の `tobira` で行います。

手順の例では、会社をサンプル株式会社、ドメインを example.com とします。

## 1. OIDC の仕組み

OIDC は、認可の仕様である OAuth 2.0（RFC 6749）の上に、ユーザーが誰かを伝える ID トークンを加えた仕様です。OAuth 2.0 だけでは「このアプリに API を使わせてよいか」しか表せませんが、OIDC を使うと、アプリは「いま誰がログインしたか」を署名付きのデータで受け取れます。

### 1.1 登場する役割

| 役割 | OIDC での呼び名 | Tobira の構成での実体 |
|---|---|---|
| ユーザー | エンド ユーザー | ログインする人 |
| 認証を担う側 | OpenID Provider（OP） | Tobira（`https://id.example.com`） |
| ログインを任せる側 | Relying Party（RP） | サンプル株式会社の Web アプリ（`https://app.example.com`） |

OIDC の文書では、RP を「クライアント」とも呼びます。この文書でも、Tobira に登録する RP を「クライアント」と書きます。

### 1.2 認可コード フローの流れ

Web アプリがユーザーをログインさせるときは、認可コード フローを使います。ユーザーの認証は OP の画面で行い、RP はユーザーのパスワードを見ません。ID トークンは、ブラウザーを経由せず、RP のサーバーが OP のトークン エンドポイントから直接受け取ります。

```mermaid
sequenceDiagram
    participant U as ユーザーのブラウザー
    participant R as RP（app.example.com）
    participant O as OP（Tobira）
    U->>R: 1. ログインを開始
    R->>U: 2. OP の認可エンドポイントへリダイレクト
    U->>O: 3. 認可リクエスト
    O->>U: 4. ユーザーを認証
    O->>U: 5. redirect_uri へリダイレクト（code と state）
    U->>R: 6. コールバック
    R->>O: 7. トークン リクエスト（code など）
    O->>R: 8. ID トークン、アクセス トークンなど
    R->>R: 9. ID トークンを検証し、セッションを作成
```

図の各手順は、次のとおりです。

1. ユーザーが、RP でログインを開始します。
2. RP が、`state`、`nonce`、PKCE（Proof Key for Code Exchange、RFC 7636）の `code_verifier` を乱数で作ってセッションに保存し、OP の認可エンドポイントへのリダイレクトでユーザーを送り出します。
3. ブラウザーが、認可リクエストを OP に送ります。
4. OP が、ユーザーを認証します。
5. OP が、認可コード（`code`）と `state` を付けて、登録済みの `redirect_uri` へユーザーを戻します。
6. ブラウザーが、RP のコールバックを開きます。RP は、`state` が手順 2 で保存した値と一致することを確かめます。
7. RP のサーバーが、`code` と `code_verifier` を OP のトークン エンドポイントへ送り、クライアントとして認証を受けます。
8. OP が、ID トークンとアクセス トークンを返します。`offline_access` が要求されていれば、リフレッシュ トークンも返します。
9. RP が、ID トークンを検証し（1.4 節）、通ればログイン済みのセッションを作ります。

認可リクエストの主なパラメーターは次のとおりです。

| パラメーター | 値 | 役割 |
|---|---|---|
| `response_type` | `code` | 認可コード フローを指定する |
| `client_id` | 登録した ID | どのクライアントかを示す |
| `redirect_uri` | 登録済みの URI | 結果の戻し先 |
| `scope` | `openid profile email` など | 要求する情報の範囲（1.5 節） |
| `state` | 乱数 | リクエストとコールバックを結びつけ、CSRF（クロスサイト リクエスト フォージェリ）を防ぐ |
| `nonce` | 乱数 | ID トークンとセッションを結びつけ、トークンの再利用を防ぐ |
| `code_challenge`、`code_challenge_method` | `code_verifier` から作った値、`S256` | PKCE。盗まれた `code` を使えなくする |

### 1.3 3 種類のトークン

| トークン | 受け取る側 | 用途 | 形式（Tobira） | 既定の有効期間 |
|---|---|---|---|---|
| ID トークン | RP | ユーザーが誰か、いつ認証されたかを伝える | JWT（署名は RS256 か ES256） | 1 時間 |
| アクセス トークン | RP が API や UserInfo へ送る | API を呼ぶための資格 | JWT（RFC 9068 形式、`typ: at+jwt`） | 15 分 |
| リフレッシュ トークン | RP | 新しいアクセス トークンを得る | 不透明な文字列 | 30 日 |

認可コードの有効期間は 60 秒で、1 回しか使えません。

ID トークンは RP が読むためのものです。API に渡すのはアクセス トークンで、Tobira が出すアクセス トークンの `aud` は、既定で issuer の URL です。ID トークンを API の認可に使わないでください。

リフレッシュ トークンは、使うたびに新しいものが返り、古いものはその場で失効します（ローテーション）。失効したはずの古いトークンが再び使われると、Tobira はその系列のトークンをすべて失効させます。盗まれたトークンの使い回しを見つけるための動作です。リフレッシュ トークンを使う RP は、返された新しいトークンを必ず保存し直してください。

### 1.4 RP が行う検証

ID トークンは、RP が次の点をすべて確かめてから信頼します。

| 確かめること | 失敗したときに防げなくなること |
|---|---|
| 署名が、OP の JWKS（JSON Web Key Set）の公開鍵で正しい | 偽造されたトークンの受け入れ |
| `iss` が、期待する issuer と完全に一致する | 別の OP が発行したトークンの受け入れ |
| `aud` に、自分の `client_id` が含まれる | 別のクライアント向けのトークンの受け入れ |
| `exp` を過ぎていない | 期限切れトークンの受け入れ |
| `nonce` が、認可リクエストで送った値と一致する | トークンの再利用 |

署名の確認には、OP の Discovery 文書から JWKS の場所を調べ、`kid` が一致する鍵を使います。JWKS はキャッシュしてかまいませんが、知らない `kid` が来たときは JWKS を取り直してください。OP が鍵を回転した直後に、この場面が起きます。

ID トークンの検証は、各言語の実績のある OIDC ライブラリーに任せるのが安全です。自前で書く場合も、上の 5 点を省かないでください。

### 1.5 スコープとクレーム

スコープは、RP が OP に求める情報の範囲です。OP は、スコープに応じたクレーム（ユーザーに関する項目）を返します。

| スコープ | 返るクレーム（Tobira） |
|---|---|
| `openid` | `sub`（必須のスコープ） |
| `profile` | `name`、`preferred_username`、`updated_at` |
| `email` | `email`、`email_verified` |
| `offline_access` | クレームはなく、リフレッシュ トークンを出す条件になる |

`sub` は、OP がユーザーに割り当てる一意の識別子です。Tobira では内部のユーザー ID（UUID）で、ユーザー名を変えても変わりません。RP は、`iss` と `sub` の組でユーザーを識別してください。メールアドレスは変わりうるので、識別子に使わないでください。

Tobira の既定では、ID トークンに入るクレームは `sub`、`iss`、`aud`、`exp`、`iat`、`auth_time`、`at_hash`、`nonce`（認可リクエストで送ったとき）に限られます。`profile` と `email` のクレームは、アクセス トークンで UserInfo エンドポイントを呼んで取得します。クライアントの設定に `claims_in_id_token: true` を加えると、これらのクレームを ID トークンにも入れられます。

### 1.6 ログアウト

OIDC のログアウトの仕様のうち、Tobira が対応するのは次の 2 種類です。

| 方式 | 起点 | 動作 |
|---|---|---|
| RP-Initiated Logout | RP | RP がユーザーを OP のログアウト エンドポイントへ送り、OP のセッションを終わらせる |
| Back-Channel Logout | OP | OP が、登録された RP の URI へ `logout_token`（JWT）を直接 POST し、RP が該当するセッションを消す |

Front-Channel Logout には対応していません。Back-Channel Logout で `logout_token` を受け取った RP は、署名、`iss`、`aud`、`events` を検証してから、該当するセッションを削除します。Tobira 1.4 は、POST に失敗しても再送しません。ログアウトの取りこぼしを避けたい RP は、セッションの有効期間を短くするなど、別の備えを置いてください。

## 2. Tobira が対応する範囲

Tobira は、Linux と macOS（amd64 と arm64）向けの単体のバイナリと、コンテナ イメージ `ghcr.io/example/tobira:1.4` で配布されています。ライセンスは Apache-2.0 です。1.x には管理画面がありません。

### 2.1 対応する仕様とグラント

| 区分 | 対応するもの | 対応しないもの |
|---|---|---|
| OIDC | Core 1.0、Discovery 1.0、RP-Initiated Logout 1.0、Back-Channel Logout 1.0 | Implicit フロー、Hybrid フロー、Front-Channel Logout、Dynamic Client Registration（2.0 で検討中） |
| OAuth 2.0 の周辺 | RFC 6749、PKCE（RFC 7636）、Token Revocation（RFC 7009）、Token Introspection（RFC 7662）、JWT アクセス トークン（RFC 9068） | Resource Owner Password Credentials、デバイス フロー |
| グラント | `authorization_code`、`refresh_token`、`client_credentials` | 上記以外 |

Web アプリのログインには `authorization_code` を使い、リフレッシュ トークンが要るときは `refresh_token` を加えます。`client_credentials` は、ユーザーを介さないサーバー間の呼び出し用です。

### 2.2 エンドポイント

issuer が `https://id.example.com` の場合のエンドポイントは、次のとおりです。

| 用途 | パス |
|---|---|
| Discovery | `/.well-known/openid-configuration` |
| 認可 | `/oauth2/authorize` |
| トークン | `/oauth2/token` |
| UserInfo | `/oauth2/userinfo` |
| JWKS | `/oauth2/jwks` |
| 失効 | `/oauth2/revoke` |
| イントロスペクション | `/oauth2/introspect` |
| ログアウト（`end_session_endpoint`） | `/oauth2/logout` |

RP は、これらの URL を設定に直接書かず、Discovery 文書から読み込めます。多くの OIDC ライブラリーは、issuer の URL を渡すだけで、Discovery 文書から各エンドポイントを取得します。

## 3. 設定ファイルの構成

Tobira の設定は、YAML の設定ファイルに書きます。既定の場所は `/etc/tobira/tobira.yaml` で、`--config` で変更できます。

次の例は、最初のクライアントを 1 件登録した設定で、各項目は 3.1 節以降で説明します。

```yaml
issuer: https://id.example.com
server:
  port: 8080
storage:
  driver: postgres        # postgres | sqlite（sqlite は開発用。本番非推奨）
  dsn: ${TOBIRA_STORAGE_DSN}
keys:
  algorithm: RS256        # RS256（既定） | ES256
  rotation_grace: 168h    # 回転後、古い公開鍵を JWKS に残す期間。既定 7 日
tokens:
  id_token_ttl: 1h
  access_token_ttl: 15m
  refresh_token_ttl: 720h # 30 日
  authorization_code_ttl: 60s
users:
  source: builtin         # builtin | ldap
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

### 3.1 issuer

`issuer` は必須で、https の URL を、末尾のスラッシュなしで書きます。リバース プロキシの外側から見える URL と、1 文字も違わないようにしてください。ずれると、RP が ID トークンの `iss` を検証するときに失敗します。開発用に限り、`http://localhost:*` の形が許されます。

### 3.2 サーバーと TLS

Tobira は、既定でポート 8080 で HTTP を受け付けます。TLS は、前段のリバース プロキシで終端する構成を想定しています。Tobira 自体にも TLS の設定（`server.tls.cert_file` と `server.tls.key_file`）があります。

### 3.3 ストレージ

`storage.driver` には `postgres` か `sqlite` を指定します。`sqlite` は開発用で、本番には勧められません。署名鍵と、CLI で登録したクライアントは、このストレージに保存されます。

### 3.4 署名鍵

署名鍵は、初回の起動時に自動で生成され、ストレージに保存されます。`keys.algorithm` で、署名のアルゴリズムを `RS256`（既定）か `ES256` から選びます。ES256 は 1.4 で加わりました。使うかどうかは、RP のライブラリーが ES256 に対応しているかで決めてください。

### 3.5 トークンの有効期間

`tokens` の項目で、有効期間を変えられます。既定の値は 1.3 節の表のとおりです。期間を長くするほど、盗まれたトークンが使える時間も長くなります。アクセス トークンは短く、リフレッシュ トークンで更新する形が基本です。

### 3.6 ユーザーの供給元

`users.source` には、Tobira 自身がユーザーを持つ `builtin` か、LDAP を使う `ldap` を指定します。`ldap` のときは、`users.ldap.attributes` で LDAP の属性とクレームを対応づけます（例：`email: mail`）。

### 3.7 クライアント

クライアントは、設定ファイルの `clients:` に書く方法と、CLI で登録する方法があります。CLI で登録したクライアントは、ストレージに保存されます。

```text
tobira clients create --name <名前> --type public|confidential --redirect-uri <URI>
```

設定ファイルにある `client_id` と同じものを、CLI では作れません。CLI で `confidential` のクライアントを作ると、`client_secret` が作成時に 1 回だけ表示され、ストレージにはハッシュで保存されます。表示された値は、その場で保管してください。

クライアントの主な項目は次のとおりです。

| 項目 | 値 | 説明 |
|---|---|---|
| `client_type` | `confidential` | サーバー側で秘密を持てるアプリ（Web アプリなど） |
| | `public` | シングルページ アプリ（SPA）、モバイル アプリ、デスクトップ アプリ。秘密を持てない |
| `token_endpoint_auth_method` | `client_secret_basic`（既定）、`client_secret_post`、`private_key_jwt` | `confidential` の認証方式。`private_key_jwt` には `jwks_uri` か `jwks` が要る |
| | `none` | `public` はこれを指定する |
| `redirect_uris` | URI のリスト | 認可コードの戻し先。完全一致で比較される |
| `post_logout_redirect_uris` | URI のリスト | ログアウト後の戻し先。完全一致で比較される |
| `grant_types` | `authorization_code`、`refresh_token`、`client_credentials` | クライアントが使えるグラント |
| `scopes` | スコープのリスト | クライアントが要求できるスコープ |
| `backchannel_logout_uri` | URI | 設定すると、ログアウト時に `logout_token` が POST される |
| `claims_in_id_token` | `true` | `profile` と `email` のクレームを ID トークンにも入れる |

`redirect_uri` の比較は完全一致です。ワイルドカードは使えず、クエリ文字列も含めて比べられます。http の URI は、`http://localhost` と `http://127.0.0.1`（ポートは任意）に限って使えます。それ以外の http の URI を登録すると、起動時に設定エラーになります。

PKCE では、`code_challenge_method` に `S256` だけを使えます。`plain` を送ると、400 の `invalid_request` が返ります。`public` のクライアントでは PKCE が常に必須です。`confidential` のクライアントでも、`require_pkce: true` で必須にできます。Web アプリでも PKCE を使うことを勧めます。

### 3.8 環境変数と秘密値

設定ファイルの項目は、環境変数で上書きできます。変数名は、`TOBIRA_` に、大文字にした項目のパスをつないだものです。たとえば `server.port` は `TOBIRA_SERVER_PORT` です。

データベースのパスワードや `client_secret` のような秘密値は、設定ファイルに直接書かず、環境変数か、`file:///run/secrets/...` の形のファイル参照で渡してください。上の例の `${TOBIRA_STORAGE_DSN}` と `${SAMPLE_WEB_SECRET}` は、環境変数から値を取る書き方です。

## 4. Tobira を起動して確かめる

バイナリでの起動は、設定の検査、起動、動作の確認の順に行います。始める前に、次の前提を整えてください。

- PostgreSQL のデータベースを 1 つ用意してある。
- `https://id.example.com` が、リバース プロキシ経由で Tobira のポート 8080 に届くようになっている。
- Tobira の `builtin` のユーザーが 1 人いて、パスワードが分かっている。

1. 秘密値を作り、環境変数に設定します。`client_secret` は、16 進数の文字列にしておくと、HTTP Basic 認証に使うときに特別な符号化が要りません。

   ```bash
   export SAMPLE_WEB_SECRET=$(openssl rand -hex 32)
   export TOBIRA_STORAGE_DSN='postgres://tobira:<パスワード>@db.example.com:5432/tobira?sslmode=require'
   ```

2. 3 章の設定ファイルを `/etc/tobira/tobira.yaml` に保存します。
3. 設定の検査だけを行います。エラーが出たら、メッセージに従って設定を直してください。

   ```bash
   tobira config check
   ```

4. Tobira を起動します。

   ```bash
   tobira serve
   ```

5. 別の端末から、Discovery 文書を取得して `issuer` を確かめます。値が設定の `issuer` と一致していれば、プロキシの外側の URL と設定が合っています。

   ```bash
   curl -s https://id.example.com/.well-known/openid-configuration | jq -r .issuer
   ```

6. 生存と、データベースへの接続を確かめます。`/healthz` は生存を、`/readyz` はデータベースへの接続を含めた受け入れ可能かどうかを示します。

   ```bash
   curl -i https://id.example.com/healthz
   curl -i https://id.example.com/readyz
   ```

7. 署名鍵が JWKS に出ていることを確かめます。

   ```bash
   curl -s https://id.example.com/oauth2/jwks | jq '.keys[] | {kid, alg}'
   ```

ログは、JSON 形式で標準出力に出ます。

## 5. 最初のクライアントを登録してログインする

3 章の設定ファイルの `clients:` には、サンプル株式会社の Web アプリ `sample-web` が登録されています。このクライアントを使い、RP の動きを curl とブラウザーで 1 手ずつなぞって、認可コード フローを一巡させます。実際の Web アプリは、ここで手作業で行うことを自動で行います。

このクライアントは `confidential` で、`client_secret_basic` で認証し、リフレッシュ トークンも使います。`redirect_uris` の `https://app.example.com/callback` は、この手順では実際のアプリがなくてもかまいません。ブラウザーはコールバックの表示に失敗しますが、アドレス欄に `code` が残ります。

次の手順は、4 章と同じ端末のシェルで続けて実行します。

1. PKCE の `code_verifier` と `code_challenge`、`state`、`nonce` を作ります。

   ```bash
   CODE_VERIFIER=$(openssl rand -base64 48 | tr -d '=+/\n' | cut -c1-64)
   CODE_CHALLENGE=$(printf '%s' "$CODE_VERIFIER" | openssl dgst -sha256 -binary | openssl base64 -A | tr '+/' '-_' | tr -d '=')
   STATE=$(openssl rand -hex 16)
   NONCE=$(openssl rand -hex 16)
   ```

2. 認可リクエストの URL を作って表示します。

   ```bash
   echo "https://id.example.com/oauth2/authorize?response_type=code&client_id=sample-web&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&scope=openid%20profile%20email%20offline_access&state=$STATE&nonce=$NONCE&code_challenge=$CODE_CHALLENGE&code_challenge_method=S256"
   ```

3. 表示された URL をブラウザーで開き、`builtin` のユーザーとして認証します。
4. ブラウザーは `https://app.example.com/callback?code=...&state=...` へ移ります。ページが開かなくてもかまいません。アドレス欄の `state` が手順 1 の値と一致することを確かめ、`code` の値をシェルに保存してください。認可コードは 60 秒で失効し、1 回しか使えないので、手順 5 を急いで実行します。

   ```bash
   CODE='<アドレス欄の code の値>'
   ```

5. トークン エンドポイントに `code` を送り、トークンを受け取ります。

   ```bash
   RESPONSE=$(curl -s -u "sample-web:$SAMPLE_WEB_SECRET" https://id.example.com/oauth2/token \
     -d grant_type=authorization_code \
     -d code="$CODE" \
     -d redirect_uri=https://app.example.com/callback \
     -d code_verifier="$CODE_VERIFIER")
   ID_TOKEN=$(echo "$RESPONSE" | jq -r .id_token)
   ACCESS_TOKEN=$(echo "$RESPONSE" | jq -r .access_token)
   REFRESH_TOKEN=$(echo "$RESPONSE" | jq -r .refresh_token)
   ```

6. ID トークンの中身を見ます。この操作は、中身の確認だけです。署名の検証は含まないので、実際の RP は 1.4 節の検証を行ってください。

   ```bash
   echo "$ID_TOKEN" | cut -d. -f2 | tr '_-' '/+' | base64 -d 2>/dev/null | jq .
   ```

   表示されるクレームは、次の点を確かめます。

   | クレーム | 確かめること |
   |---|---|
   | `iss` | `https://id.example.com` と一致する |
   | `aud` | `sample-web` を含む |
   | `nonce` | 手順 1 の `NONCE` と一致する |
   | `sub` | UUID の形のユーザー ID |
   | `auth_time`、`at_hash` | 含まれる |
   | `name`、`email` | 含まれない（既定では UserInfo で返るため） |

7. アクセス トークンで UserInfo を呼び、`profile` と `email` のクレームを取得します。

   ```bash
   curl -s -H "Authorization: Bearer $ACCESS_TOKEN" https://id.example.com/oauth2/userinfo | jq .
   ```

   返ってくる `sub` が、手順 6 の ID トークンの `sub` と同じであることを確かめてください。

8. リフレッシュ トークンで、新しいトークンを受け取ります。返された新しい `refresh_token` を保存し直します。古いものは、この時点で失効しています。

   ```bash
   RESPONSE=$(curl -s -u "sample-web:$SAMPLE_WEB_SECRET" https://id.example.com/oauth2/token \
     -d grant_type=refresh_token \
     -d refresh_token="$REFRESH_TOKEN")
   REFRESH_TOKEN=$(echo "$RESPONSE" | jq -r .refresh_token)
   ```

9. 後片付けとして、リフレッシュ トークンを失効させ、シェルの変数を消します。

   ```bash
   curl -s -u "sample-web:$SAMPLE_WEB_SECRET" https://id.example.com/oauth2/revoke \
     -d token="$REFRESH_TOKEN" -d token_type_hint=refresh_token
   unset CODE_VERIFIER CODE_CHALLENGE STATE NONCE CODE RESPONSE ID_TOKEN ACCESS_TOKEN REFRESH_TOKEN
   ```

ログアウトも試すときは、手順 9 の前に、次の形の URL をブラウザーで開きます。`id_token_hint` に手順 5 の ID トークン、`post_logout_redirect_uri` に登録済みの `https://app.example.com/` を、完全一致の形で入れます。

```text
https://id.example.com/oauth2/logout?id_token_hint=<ID トークン>&post_logout_redirect_uri=https%3A%2F%2Fapp.example.com%2F&state=<乱数>
```

## 6. 実際の Web アプリに組み込むときの要点

Web アプリを Tobira につなぐときの要点は、次のとおりです。

- **OIDC ライブラリーを使う。** issuer の URL、`client_id`、`client_secret`、`redirect_uri`、スコープを渡すと、Discovery、`state`、`nonce`、PKCE、ID トークンの検証までを行うライブラリーが各言語にあります。
- **`redirect_uri` を完全一致で合わせる。** アプリが送る `redirect_uri` と、`redirect_uris` の登録は、末尾のスラッシュやクエリを含めて 1 文字も違わないようにします。
- **スコープに `openid` を必ず含める。** ないと、400 の `invalid_scope` が返ります。
- **リフレッシュ トークンを使う場合は、`offline_access` を要求し、クライアントの `grant_types` に `refresh_token` を入れる。** 両方がそろったときだけ、Tobira はリフレッシュ トークンを出します。
- **ユーザーの識別には `iss` と `sub` を使う。** メールアドレスは使いません。
- **`client_secret` はサーバー側だけに置く。** ブラウザーやモバイル アプリに埋め込んではいけません。ブラウザーやモバイルで動くアプリは `public` のクライアントとして登録し、PKCE を使ってください。
- **Back-Channel Logout を使うなら、クライアントに `backchannel_logout_uri` を設定し、RP にその URI を受ける処理を作る。** `logout_token` の検証は 1.6 節のとおりです。

## 7. 運用

### 7.1 署名鍵の回転

`tobira keys rotate` を実行すると、新しい署名鍵が作られ、以後のトークンは新しい鍵で署名されます。古い公開鍵は、`keys.rotation_grace`（既定 168 時間、つまり 7 日）のあいだ JWKS に残ります。この期間は、回転の前に発行されたトークンを、古い鍵で検証できます。

`rotation_grace` は、発行済みの ID トークンとアクセス トークンの有効期間（既定では ID トークンが 1 時間）より長くしてください。RP が JWKS をキャッシュしている場合も、未知の `kid` で取り直す実装なら、回転で止まりません。

### 7.2 ヘルス チェックとメトリクス

`/healthz` と `/readyz` は、監視に使えます。`/readyz` はデータベースへの接続を含めて確かめるので、準備ができたかどうかの判定には `/readyz` を使ってください。

`/metrics` は Prometheus 形式のメトリクスを返します。既定では無効で、設定に `observability.metrics: true` を加えると有効になります。

## 8. つまずきやすい点

| 症状 | 原因と対処 |
|---|---|
| RP が ID トークンの `iss` の検証に失敗する | `issuer` の設定が、プロキシの外側から見える URL と一致していない。末尾のスラッシュの有無も含めて見直す |
| 起動時に設定エラーになる | `redirect_uris` に、`localhost` と `127.0.0.1` 以外の http の URI がある。https に直す |
| 400 `invalid_request` | `code_challenge_method` が `S256` ではない。`plain` は使えない |
| 400 `invalid_scope` | `scope` に `openid` がない |
| `refresh_token` が返らない | `offline_access` を要求していない、またはクライアントの `grant_types` に `refresh_token` がない |
| ID トークンに `email` や `name` がない | 既定では UserInfo で返す。UserInfo を呼ぶか、`claims_in_id_token: true` を設定する |
| 使っていたリフレッシュ トークンが急に使えなくなった | 同じ系列の古いトークンが再び使われ、盗用の検知で系列全体が失効した。新しいトークンを保存し直しているか、同じトークンを複数のプロセスで使っていないかを見直す |
| RP が署名を検証できない | OP が鍵を回転した直後に、RP が古い JWKS のキャッシュを使っている。知らない `kid` が来たら JWKS を取り直す |
| CLI で作ったクライアントの `client_secret` が分からない | ハッシュで保存されており、作成時の 1 回しか表示されない。保管した値を確かめる |
