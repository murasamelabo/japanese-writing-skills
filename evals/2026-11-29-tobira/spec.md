# 架空プロダクト仕様メモ：Tobira（トビラ）1.4

> 評価用の架空のオープンソース ID プロバイダー（IdP）です。実在のプロダクトとは関係ありません。
> 開発チームの社内メモという想定で、表記と粒度はわざとそろえていません。

## 概要
- Tobira は OpenID Connect（OIDC）の OpenID Provider（OP）として動くオープンソースの IdP。ライセンスは Apache-2.0。
- 現行は 1.4（2026-10 リリース）。1.3 からの変更点：ES256 の署名鍵、バックチャネル ログアウト。
- 単体のバイナリ（Linux / macOS、amd64 / arm64）とコンテナ イメージ `ghcr.io/example/tobira:1.4` で配布。
- 管理画面はない（1.x）。設定は YAML ファイルと CLI `tobira` で行う。
- 想定読者：自社の Web アプリやモバイル アプリにログインを付けたい開発者・運用者。OIDC は名前は知っているが、細部は自信がない人が多い。

## 対応する仕様
- OpenID Connect Core 1.0、Discovery 1.0、RP-Initiated Logout 1.0、Back-Channel Logout 1.0
- OAuth 2.0（RFC 6749）、PKCE（RFC 7636）、Token Revocation（RFC 7009）、Token Introspection（RFC 7662）、JWT アクセス トークン（RFC 9068）
- 対応しないもの：Implicit フロー、Hybrid フロー、Resource Owner Password Credentials、Dynamic Client Registration（2.0 で検討中）、Front-Channel Logout、デバイス フロー
- 対応するグラント：authorization_code、refresh_token、client_credentials

## エンドポイント（issuer が https://id.example.com の場合）
- Discovery: `/.well-known/openid-configuration`
- 認可: `/oauth2/authorize`
- トークン: `/oauth2/token`
- UserInfo: `/oauth2/userinfo`
- JWKS: `/oauth2/jwks`
- 失効: `/oauth2/revoke`、イントロスペクション: `/oauth2/introspect`
- ログアウト（end_session_endpoint）: `/oauth2/logout`

## 起動と設定ファイル
- 設定ファイル：既定は `/etc/tobira/tobira.yaml`。`--config` で変更可。
- 環境変数で上書き可：`TOBIRA_` + 大文字のパス（例 `server.port` → `TOBIRA_SERVER_PORT`）。秘密値（DB パスワード、client_secret）は環境変数かファイル参照 `file:///run/secrets/...` を推奨。
- 起動：`tobira serve`。設定の検査だけ：`tobira config check`。
- 既定ポート 8080（HTTP）。TLS は前段のリバース プロキシで終端する想定。Tobira 自体に TLS 設定もある（`server.tls.cert_file` / `key_file`）。
- `issuer` は必須。https の URL で、末尾のスラッシュなし。プロキシの外から見える URL と完全一致させる（ずれると RP 側で ID トークンの iss 検証に失敗する）。開発用に `http://localhost:*` だけは許可。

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

## クライアント（RP）
- 登録方法：設定ファイルの `clients:`、または CLI `tobira clients create --name ... --type public|confidential --redirect-uri ...`（DB に保存。設定ファイルの定義と同じ client_id は作れない）。
- client_type
  - confidential：サーバー側で秘密を持てるアプリ。`token_endpoint_auth_method` は `client_secret_basic`（既定）、`client_secret_post`、`private_key_jwt`（`jwks_uri` か `jwks` が必要）。
  - public：SPA、モバイル、デスクトップ。`token_endpoint_auth_method: none`。PKCE が必須。
- PKCE：`code_challenge_method` は `S256` のみ。`plain` は 400 `invalid_request`。confidential でも PKCE を推奨（設定 `require_pkce: true` で必須にできる。public は常に必須）。
- redirect_uri は完全一致（ワイルドカード不可、クエリも含めて比較）。http は `http://localhost` と `http://127.0.0.1` のみ許可（ポートは任意）。それ以外の http は起動時に設定エラー。
- client_secret は CLI で作った場合、作成時に 1 回だけ表示。ハッシュで保存。

## スコープとクレーム
- `openid` は必須。ないと 400 `invalid_scope`。
- `profile` → name, preferred_username, updated_at／`email` → email, email_verified
- `offline_access` を要求し、クライアントの grant_types に refresh_token があるときだけリフレッシュ トークンを出す。
- `sub` は内部ユーザー ID（UUID）。ユーザー名を変えても変わらない。メールアドレスをユーザーの識別子に使わないこと。
- クレームは ID トークンにも入れるか、UserInfo だけか：既定では ID トークンに sub、iss、aud、exp、iat、auth_time、nonce（要求時）、at_hash だけ。profile/email のクレームは UserInfo で返す。`claims_in_id_token: true`（クライアントごと）で ID トークンにも入れられる。
- LDAP 利用時は `users.ldap.attributes` で LDAP 属性とクレームを対応付け（例 `email: mail`）。

## トークン
- ID トークン：JWT。署名は RS256（既定）か ES256。暗号化（JWE）は非対応。
- アクセス トークン：JWT（RFC 9068 形式、`typ: at+jwt`）。aud は既定で issuer。
- リフレッシュ トークン：不透明な文字列。使うたびに新しいものを返し（ローテーション）、古いものは即失効。古いものが再利用されたら、その系列のトークンをすべて失効（盗用検知）。
- 期限の既定：ID 1 時間、アクセス 15 分、リフレッシュ 30 日、認可コード 60 秒（1 回限り）。

## 鍵
- 初回起動時に署名鍵を自動生成して storage に保存。
- `tobira keys rotate` で新しい鍵を作り、以後の署名に使う。古い公開鍵は `rotation_grace` の間 JWKS に残る。
- RP は JWKS をキャッシュしてよいが、未知の `kid` が来たら JWKS を取り直すこと。

## ログアウト
- RP-Initiated Logout：`/oauth2/logout?id_token_hint=...&post_logout_redirect_uri=...&state=...`。post_logout_redirect_uri は登録済みと完全一致。
- Back-Channel Logout：クライアントに `backchannel_logout_uri` を設定すると、ログアウト時に logout_token（JWT）を POST。RP は署名・iss・aud・events を検証し、該当セッションを消す。失敗時の再送はなし（1.4）。
- Front-Channel は非対応。

## 運用
- ヘルスチェック：`/healthz`（生存）、`/readyz`（DB 接続を含む）。
- メトリクス：`/metrics`（Prometheus 形式）。既定で無効、`observability.metrics: true`。
- ログは JSON で標準出力。

## ドキュメントでほしいもの
- 「OpenID Connect の概要と、Tobira での設定方法」をまとめた 1 本のドキュメント。
- OIDC を細部まで知らない開発者が、仕組み（役割、フロー、トークン、検証）を理解したうえで、Tobira を立ち上げ、最初の RP（サーバー側の Web アプリ）を登録してログインできるところまで。
- 例示名：会社は「サンプル株式会社」、ドメインは example.com。実在の個人名・企業名は使わない。
