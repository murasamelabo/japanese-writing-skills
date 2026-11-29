# OpenID Connect の基本と、Tobira でログインを付けるには

サンプル株式会社 開発部 社内勉強会
発表者：認証基盤チーム 〔発表者名〕
開催日：〔開催日〕

Note: 認証基盤チームの〔発表者名〕です。今日は 25 分で、OpenID Connect の仕組みと、Tobira でログインを付けるときに何を設定し、どこを確かめるかを話します。来月から、社内の 3 つの Web アプリが Tobira に切り替わります。その作業の前提になる話です。スライドは後日 Wiki にも載せるので、聞き逃した所や、あとで見返したい所は、そちらで読めます。

---

## この 25 分で、ログインを付ける全体像をつかむ

- 持ち帰ること
  - だれが何をするか：ユーザー、アプリ、Tobira の 3 者の役割
  - どの値を設定するか：issuer、client_id、redirect_uri、scope
  - どこを検証するか：state と ID トークン
- 〔移行を始める月〕から、社内の 3 つの Web アプリを、各チームが Tobira に切り替える
- 切り替えの手順は Wiki の「Tobira 移行手順」にある。今日は、手順を読む前に知っておく仕組みを扱う

Note: 目的は、来月の作業で迷わないことです。そのために、前半で仕組み、中ほどで Tobira の設定、後半でよく間違える 4 つの点を順に話します。時間は、この導入に 1 分半、仕組みに 8 分、Tobira の設定に 5 分、よく間違える 4 つの点に 6 分、確認の一覧とまとめに 4 分半で、合わせて 25 分です。手順そのものは、Wiki の「Tobira 移行手順」にあるので、今日は読みません。手順を読んだときに「なぜこの値なのか」が分かる状態にするのが狙いです。ログアウトと鍵の回転、Tobira の配布と起動は、時間の都合で付録に回しました。質問は最後の 5 分で受けます。

---

## OpenID Connect は、OAuth 2.0 に「だれがログインしたか」を足した仕組み

- OAuth 2.0：アプリが、ユーザーの代わりに API を呼ぶ許可（認可）を受ける仕組み
- OpenID Connect（OIDC）：OAuth 2.0 の上で、ログインしたユーザーの身元をアプリに伝える仕組み
- 身元は ID トークンで渡る。ID トークンは署名つきの JWT（JSON Web Token）
- パスワードの確認は ID プロバイダー（IdP）が行い、アプリはパスワードを受け取らない

Note: 名前だけ聞いたことがある人が多いと思うので、2 つの関係から入ります。OAuth 2.0 が決めているのは、「このアプリに、私の代わりに API を呼ばせてよい」という許可の取り方です。ただ、それだけだと「いま画面の前にいるのはだれか」は分かりません。そこを足したのが OpenID Connect です。以降は OIDC と呼びます。ログインの確認は IdP に任せるので、アプリ側にパスワードの保存や照合の処理は要りません。Tobira は、この IdP にあたります。

---

## 登場人物は 3 者。アプリは RP、Tobira は OP と呼ぶ

| 役割 | 呼び方 | 今回の例 |
|---|---|---|
| ログインする人 | ユーザー | 社内のアプリを使う人 |
| ログインを付けたいアプリ | RP（Relying Party） | 社内の Web アプリ（3 つ） |
| ログインを受け持つサーバー | OP（OpenID Provider） | Tobira |

- OP を提供するサービスを、IdP とも呼ぶ。Tobira は OP として動くオープンソースの IdP（ライセンスは Apache-2.0）
- OAuth 2.0 の用語では、RP を「クライアント」と呼ぶ。以降の「クライアント」は、Tobira に登録する RP のこと

Note: 仕様の文書では、アプリを RP、ログインを受け持つ側を OP と呼びます。この呼び方は今日の後半でも何度か出てくるので、「RP は自分たちのアプリ、OP は Tobira」と置き換えて聞いてください。Tobira の設定では「クライアント」という呼び方も出てきますが、RP と同じものです。ユーザーは、ブラウザを操作する人です。このあと出てくる設定は、RP 側でやることと OP 側でやることに分かれます。どちらの話かを意識して聞くと整理しやすいです。

---

## ログインは、ブラウザ経由の往復とサーバー間の通信の 6 手順で進む

| 手順 | だれが | 何をするか |
|---|---|---|
| 1 | ユーザー → アプリ | ログインを開始する |
| 2 | アプリ → Tobira（ブラウザ経由） | 認可リクエストへリダイレクトする |
| 3 | ユーザー ↔ Tobira | Tobira の画面でログインする |
| 4 | Tobira → アプリ（ブラウザ経由） | redirect_uri に、認可コードと state を付けて戻す |
| 5 | アプリ → Tobira（サーバー間） | 認可コードと code_verifier を、アプリの認証つきで送り、ID トークンとアクセストークンに交換する |
| 6 | アプリ | ID トークンを検証し、sub でユーザーを特定して、自分のセッションを作る |

- この流れを認可コードフローと呼ぶ。Tobira でユーザーのログインに使えるのは、このフローだけ（Implicit、Hybrid などは非対応）
- 認可コードの有効期限は、既定で 60 秒。1 回しか使えない

Note: 一番大事な図の代わりの表です。2 から 4 までは、ブラウザがリダイレクトで往復するだけの部分です。ここで運ばれるのは認可コードという短命の引換券で、ID トークンそのものではありません。5 で、アプリのサーバーが直接 Tobira に行き、認可コードを ID トークンに交換します。このとき、認可コードのほかに、アプリ自身の認証（秘密を持つアプリは client_secret）と、あとで説明する code_verifier も送ります。この交換が、ブラウザを通らないサーバー間の通信なのがポイントです。6 で初めて、アプリは ID トークンの中身を見てログインを成立させます。認可コードは、既定では 60 秒で切れて、1 回しか使えません。コールバックの処理が長く止まると、ここで失敗することがあります。

---

## 認可リクエストは、アプリが組み立てる URL ひとつ

```
https://id.example.com/oauth2/authorize
  ?response_type=code
  &client_id=sample-web
  &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
  &scope=openid%20profile%20email
  &state=（アプリが作るランダムな値）
  &nonce=（アプリが作るランダムな値）
  &code_challenge=（code_verifier の SHA-256 をエンコードした値）
  &code_challenge_method=S256
```

- 実際は 1 行の URL。見やすいように改行している
- scope に openid がないと、Tobira は 400 invalid_scope を返す
- state：行きと戻りを結びつける値。戻りで一致を確かめる
- nonce：ID トークンに入って戻る値。リクエストとの一致を確かめる
- code_challenge と code_challenge_method：PKCE（Proof Key for Code Exchange）の値。仕組みは、つまずき 3 で説明する

Note: 手順 2 でユーザーを飛ばす先の URL です。ホストの id.example.com は例として置いた Tobira の issuer で、パスの /oauth2/authorize が Tobira の認可エンドポイントになります。scope の openid は必須で、これがないと Tobira は 400 の invalid_scope を返します。state と nonce は、どちらもアプリが作るランダムな値です。アプリは送った値を自分のセッションに覚えておき、戻りの state と ID トークンの nonce が、それぞれ一致するかを確かめます。code_challenge は PKCE の値で、あとで 1 枚使って説明します。多くのライブラリは、この URL を自動で組み立ててくれます。ただ、何が入っているかを知っておくと、エラーのときに原因を追えます。

---

## トークンは 3 種類。ログインの確認に使うのは ID トークン

| 種類 | 渡す先 | 形式 | 既定の有効期限 |
|---|---|---|---|
| ID トークン | アプリ自身（ログインの結果） | JWT | 1 時間 |
| アクセストークン | API を呼ぶとき | JWT（RFC 9068 形式） | 15 分 |
| リフレッシュトークン | Tobira（新しいトークンの取得） | 不透明な文字列 | 30 日 |

- リフレッシュトークンが出るのは、scope に offline_access があり、クライアントの grant_types に refresh_token があるときだけ
- リフレッシュトークンは、使うたびに新しいものに替わり、古いものは失効する。古いものを再び使うと、その系列がすべて失効する
- ID トークンの暗号化（JWE）は非対応

Note: 3 つの名前が似ているので、渡す先で区別します。ID トークンは「だれがログインしたか」をアプリに伝えるもので、アプリが自分で検証します。アクセストークンは API を呼ぶためのものです。リフレッシュトークンは、期限が切れたアクセストークンなどを取り直すための鍵で、Tobira にだけ送ります。使うたびに替わる点が、実装で効いてきます。たとえば、複数のリクエストが同時に更新を始めると、あとから届いた側が古いトークンの再利用に見えて、系列ごと失効することがあります。保存と更新は、1 か所で順に行う作りにしてください。

---

## アプリは、state と ID トークンを受け取るたびに検証する

| 確かめるもの | 比べる相手 |
|---|---|
| state | 認可リクエストで送った値（セッションに保存したもの） |
| ID トークンの署名 | JWKS の公開鍵（ID トークンに書かれた kid、つまり鍵の ID で選ぶ）。署名の方式は RS256（既定）か ES256 |
| iss | 設定した issuer と完全一致 |
| aud | 自分の client_id を含む |
| exp | 現在時刻より後 |
| nonce | 認可リクエストで送った値 |

- 1 つでも合わなければ、ログインを失敗にする
- ライブラリが検証する場合も、比べる先の値（issuer、client_id）は、アプリの設定で決まる
- JWKS（JSON Web Key Set）は、署名の公開鍵の一覧。キャッシュしてよいが、知らない kid が来たら取り直す

Note: 手順 4 で戻ってきたときと、手順 6 で ID トークンを受け取ったときの確認です。ID トークンは、受け取っただけでは信用できません。署名が Tobira の鍵で付いているか、iss が Tobira の issuer か、aud が自分のアプリ宛てか、期限が切れていないか、nonce が送った値かを確かめます。検証用の公開鍵は、JWKS から取ります。鍵が回転すると kid の違う鍵が現れるので、知らない kid が来たら JWKS を取り直す作りにしておいてください。ライブラリがこの検証をしてくれる場合でも、比べる先は私たちが設定した issuer と client_id です。つまり、設定が間違っていれば、検証は失敗します。このあと、Tobira の設定と、アプリ側に合わせる値を見ます。

---

## Tobira 1.4 は、対応するフローを絞った OP

- 対応するグラント（認可を得る方式）：authorization_code、refresh_token、client_credentials
- 対応しないもの：Implicit フロー、Hybrid フロー、パスワードを直接渡すフロー（Resource Owner Password Credentials）、デバイスフロー、Dynamic Client Registration、Front-Channel Logout
- 管理画面はない（1.x）。設定は YAML ファイルと CLI の `tobira` で行い、設定の検査は `tobira config check`
- 各エンドポイントの URL は、Discovery（`/.well-known/openid-configuration`）から取れる

Note: Tobira は、できることを絞った作りです。Tobira でユーザーのログインに使えるのは、認可コードフローだけです。「グラント」は、トークンを得る方式の呼び名で、ログインに使うのはその中の authorization_code です。古い SPA の例によくある Implicit フローは使えません。もうひとつ、管理画面がありません。クライアントの登録も設定も、YAML ファイルか `tobira` コマンドで行います。設定を書いたら、`tobira config check` で検査できます。アプリ側は、Discovery の URL を設定すれば、認可やトークンの URL を自分で書かなくても、ライブラリが取ってきます。URL の一覧と、配布と起動の方法は、付録に付けてあります。

---

## Tobira 側では、issuer とクライアントを YAML に書く

```yaml
issuer: https://id.example.com
clients:
  - client_id: sample-web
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

- 設定ファイルの抜粋。ほかの項目（storage、keys、tokens など）は省いている
- issuer は必須。https の URL で、末尾のスラッシュなし。プロキシの外から見える URL と完全一致させる
- clients は、Tobira に登録する RP（クライアント）の一覧
- クライアントの種類
  - confidential：サーバー側で秘密を持てるアプリ（この例）
  - public：SPA、モバイル、デスクトップ。`token_endpoint_auth_method: none` を指定する。Tobira は、PKCE を常に求める
- client_secret は、YAML に直接書かず、環境変数かファイル参照で渡すことを勧める
- クライアントを登録する人：〔各チームか、認証基盤チームか。発表前に決めて書く〕

Note: Tobira の設定の抜粋です。上の issuer は、Tobira が名乗る URL です。下の clients に、RP を 1 件ずつ書きます。ここでは、サーバー側で秘密を持てる confidential クライアントの例にしています。client_secret は、Tobira の仕様で環境変数かファイル参照が勧められているので、YAML には直接書かず、環境変数を指す形にしています。redirect_uris は、リダイレクトで戻ってよい URL の一覧です。これは、つまずきの 2 つ目で詳しく話します。クライアントは、設定ファイルのほかに、`tobira clients create` コマンドでも登録できます。ただし、設定ファイルに書いた client_id と同じものは、コマンドでは作れません。だれが登録するかは、画面の最後の行のとおりです。

---

## アプリ側に設定する値は、Tobira 側の値と対応する

| アプリ（RP）の設定 | 値の例 | 対応する Tobira 側の値 |
|---|---|---|
| issuer | `https://id.example.com` | `issuer` |
| client_id | `sample-web` | `clients[].client_id` |
| client_secret | アプリ側で、秘密の値として保管する | `clients[].client_secret` |
| redirect_uri | `https://app.example.com/callback` | `clients[].redirect_uris` のどれかと完全一致 |
| scope | `openid profile email` | `clients[].scopes` に書いた scope |
| トークンエンドポイントの認証方式 | `client_secret_basic` | `clients[].token_endpoint_auth_method` |

- 値の例は、このスライドの YAML と同じ。自分のアプリの値は、#auth-help で確かめる
- client_secret は、confidential クライアントだけが使う

Note: アプリ側と Tobira 側で、同じ値を 2 か所に書く場面が多いです。この表は、その対応です。issuer、client_id、redirect_uri は、片方だけ直して済ませると、ずれが出ます。特に redirect_uri は、アプリが認可リクエストに付ける値と、Tobira に登録した値が、完全に同じでなければなりません。ここに出てくる値は、さっきの YAML の例と同じにしてあります。自分のアプリの実際の値は、最後に案内する #auth-help で確かめてください。

---

## profile と email の項目は、既定では ID トークンでなく UserInfo で受け取る

| scope | 得られる項目 |
|---|---|
| openid | 必須。ないと 400 invalid_scope |
| profile | name、preferred_username、updated_at |
| email | email、email_verified |
| offline_access | リフレッシュトークン（grant_types に refresh_token があるときだけ） |

- 既定で ID トークンに入るのは、sub、iss、aud、exp、iat、auth_time、nonce（要求時）、at_hash だけ
- name や email は、UserInfo（アクセストークンでユーザーの項目を返す窓口。`/oauth2/userinfo`）で取る
- クライアントごとに `claims_in_id_token: true` を設定すると、profile や email の項目を ID トークンにも入れられる

Note: ここは、実際に手を動かすとよく引っかかる所です。scope に profile や email を付けても、既定では ID トークンの中には入りません。名前やメールアドレスは、アクセストークンを付けて UserInfo を呼んで取ります。ID トークンにも入れたい場合は、Tobira 側でクライアントごとに `claims_in_id_token: true` を設定します。必要なら、早めに #auth-help で相談してください。LDAP（ディレクトリサービス）を使う場合は、LDAP の属性と、ID トークンや UserInfo の項目との対応を `users.ldap.attributes` で決めます。

---

## つまずき 1　issuer が合わず、ID トークンの iss 検証に失敗する

- 起きること：ID トークンの iss の検証に失敗し、ログインが完了しない
  - 原因の例：Tobira の issuer が、プロキシの外から見える URL と違う
  - 原因の例：アプリ側の issuer の、綴りやホスト名が違う。末尾のスラッシュを付けている、または付け忘れている
- 決まり：Tobira の issuer は、https の URL で、末尾のスラッシュなし。プロキシの外から見える URL と完全一致させる（開発用に `http://localhost:*` だけは使える）
- 対策：アプリの issuer を、Tobira の issuer と同じ文字列にする。Discovery の応答の issuer と見比べる

Note: 1 つ目は issuer です。Tobira は、TLS（通信の暗号化）を前段のリバースプロキシで終端する想定です。そのため、Tobira が自分の issuer として設定している値が、外から見える URL とずれていることがあります。ずれると、アプリは ID トークンの iss を、設定した issuer と比べて、一致しないと判断します。アプリ側で、末尾のスラッシュの有無が違うのも、よくある原因です。迷ったら、Discovery の応答を開いて、そこに書かれている issuer と、アプリの設定を 1 文字ずつ見比べてください。

---

## つまずき 2　redirect_uri は、登録した値と完全一致させる

- 起きること：登録した値と一致しない redirect_uri は、受け付けられない（Tobira が返すエラーの表示は未確認）
  - 原因の例：登録は `https://app.example.com/callback`、リクエストは `https://app.example.com/callback/`（末尾のスラッシュ）
  - 原因の例：リクエストの redirect_uri に、`?next=/home` のようなクエリを付けている
  - 原因の例：開発・検証・本番で URL が違うのに、本番の分しか登録していない
- 決まり：登録した redirect_uris のどれかと完全一致。ワイルドカードは使えず、クエリも含めて比べる
  - http が使えるのは、`http://localhost` と `http://127.0.0.1` だけ（ポートは任意）。ほかの http の登録は、起動時に設定エラーになる
  - post_logout_redirect_uris も、登録した値と完全一致が必要
- 対策：使う URL を、すべて redirect_uris に登録する。ログイン後に戻るページは、アプリのセッションに覚えておく

Note: 2 つ目は redirect_uri です。戻り先を完全一致で比べるのは、認可コードを、登録していない場所へ送らないためです。ワイルドカードを使えないのも、同じ理由からです。ここで忘れやすいのは、環境ごとの URL なので、開発、検証、本番の分を先に一覧にして、まとめて登録してください。ログイン後に戻りたいページを、redirect_uri のクエリに付けたくなりますが、クエリも比べる対象になるので、アプリ側のセッションに覚えておく形にします。開発用には、localhost だけ http で登録できます。

---

## つまずき 3　PKCE の方式は S256 だけ。confidential でも付けることを勧める

- 起きること：code_challenge_method に plain を指定すると、Tobira は 400 invalid_request を返す
- 決まり：Tobira が受け付ける code_challenge_method は S256 だけ
  - public クライアント（SPA、モバイル、デスクトップ）は、PKCE が必須
  - confidential クライアントは、PKCE を推奨。クライアントごとの `require_pkce: true` で必須にできる
- 対策：ライブラリの PKCE の設定を見て、S256 を明示する。confidential でも付ける
- 仕組み：アプリが code_verifier を作り、その SHA-256 を code_challenge（方式の名前が S256）として認可リクエストに付ける。コードの交換時に code_verifier を送り、Tobira が code_challenge と合うかを確かめる

Note: 3 つ目は PKCE です。認可コードが途中で盗まれても、code_verifier を持っていないと、トークンに交換できなくする仕組みです。Tobira が受け付ける方式は S256 だけで、plain を指定すると 400 の invalid_request になります。public クライアントでは必須です。私たちの 3 つのアプリも、種類にかかわらず PKCE を付ける実装にしておくことを勧めます。confidential でも推奨されていて、設定で必須にもできるからです。ライブラリによっては、方式の既定が plain のものがあるかもしれません。S256 を明示して、動作を確かめてください。

---

## つまずき 4　ユーザーの識別子は sub を使い、メールアドレスは使わない

- 起きること：メールアドレスやユーザー名で人を識別していると、変更されたときに、別の人として扱われたり、データが引き継がれなくなったりする
- 決まり：sub は、Tobira の内部ユーザー ID（UUID）。ユーザー名を変えても変わらない
- 対策
  - アプリのユーザーと Tobira のユーザーは、sub（と iss の組）で紐づける
  - email は、変わりうる属性として扱う。ID トークンには、既定では入らない
  - 切り替え前に、各チームで決めておく：既存のユーザーと sub を、どうやって対応づけるか

Note: 4 つ目は、ユーザーの識別子です。メールアドレスは、手元にあって使いやすいので、ユーザーの主キーにしたくなります。ただ、メールアドレスもユーザー名も、変わることがあります。Tobira の sub は内部のユーザー ID で、UUID です。ユーザー名を変えても変わりません。そこで、アプリ側は sub をキーにして、ユーザーを紐づけてください。この点は、移行の設計に響きます。いまのアプリは、メールアドレスやユーザー名で人を見分けているかもしれません。そのデータと sub をどう対応づけるかは、切り替えの前に、各チームで決めておく必要があります。

---

## 切り替え前に、各チームが自分のアプリで確かめること

- [ ] issuer：アプリの設定が、Tobira の issuer と同じ文字列になっている
- [ ] redirect_uri：認可リクエストの値が、登録した値と完全一致している
- [ ] PKCE：code_challenge_method に S256 を指定している
- [ ] state と nonce：作って保存し、戻りで比べている
- [ ] ID トークン：署名、iss、aud、exp を検証している。知らない kid が来たら、JWKS を取り直している
- [ ] ユーザーの識別：sub（と iss）で紐づけている
- [ ] scope：openid を含んでいる。name や email が必要なら、UserInfo から取っている
- [ ] client_secret：アプリ側で、秘密の値として保管している（confidential のみ）
- [ ] ログアウト：post_logout_redirect_uri が、Tobira に登録した値と完全一致している（詳細は付録）

Note: 今日の内容を、切り替え前の確認の一覧にまとめました。手順書と合わせて、自分のアプリで 1 つずつ確かめてください。数が多く見えますが、ほとんどは、さっきの 4 つのつまずきと、検証の表に出てきたものです。PKCE と sub は、設計に響くので、早めに確認してください。client_secret の行は、サーバー側で秘密を持つアプリだけが対象です。保管の方法に社内の決まりがあれば、それに従ってください。

---

## 迷ったら #auth-help へ。手順は Wiki の「Tobira 移行手順」にある

- 仕組み：ユーザー、アプリ（RP）、Tobira（OP）の 3 者が、認可コードフローで進める
- 設定：issuer、client_id、redirect_uri、scope を、アプリと Tobira で合わせる
- 検証：state と ID トークン（署名、iss、aud、exp、nonce）を、アプリが確かめる
- つまずき 4 点：issuer の一致、redirect_uri の完全一致、PKCE の S256、識別子は sub
- 質問の窓口：社内チャットの `#auth-help`
- 手順書の場所：Wiki の「Tobira 移行手順」

Note: 今日ひとつだけ持ち帰るなら、「アプリと Tobira で同じ値を持ち、戻ってきた値は自分で確かめる」ことです。4 つのつまずきのうち、PKCE と sub は設計に響くので、各チームで切り替えの前に確かめてください。作業で分からなくなったら、社内チャットの #auth-help に書いてください。手順は、Wiki の「Tobira 移行手順」で読めます。ここからは質疑です。

---

## 付録　エンドポイント一覧（issuer が `https://id.example.com` の場合）

| 用途 | パス |
|---|---|
| Discovery | `/.well-known/openid-configuration` |
| 認可 | `/oauth2/authorize` |
| トークン | `/oauth2/token` |
| UserInfo | `/oauth2/userinfo` |
| JWKS | `/oauth2/jwks` |
| 失効 | `/oauth2/revoke` |
| イントロスペクション | `/oauth2/introspect` |
| ログアウト（end_session_endpoint） | `/oauth2/logout` |

- 自分のアプリの issuer が違う場合は、issuer の後ろに同じパスが付く
- ヘルスチェックは `/healthz`（生存）と `/readyz`（DB 接続を含む）

Note: 発表では使わない付録です。ライブラリに Discovery の URL を設定すれば、ほかの URL は取れるので、手で書くことはあまりありません。トラブルのときに、どの URL を見ているかを確かめる用途で使ってください。

---

## 付録　Tobira の配布と起動

- 配布：単体のバイナリ（Linux / macOS）とコンテナイメージ（ghcr.io/example/tobira:1.4）
- 起動は `tobira serve`、設定の検査は `tobira config check`

Note: 発表では使わない付録です。時間の都合で、本編から移しました。Tobira を自分の環境で動かすときに見てください。

---

## 付録　ログアウトと鍵の回転は、アプリの作りに関わる

- RP-Initiated Logout：アプリが、ユーザーを `/oauth2/logout?id_token_hint=...&post_logout_redirect_uri=...&state=...` に送る
  - post_logout_redirect_uri は、登録済みの値と完全一致
- Back-Channel Logout：クライアントに `backchannel_logout_uri` を設定すると、Tobira が logout_token（JWT）を POST する
  - アプリは、署名、iss、aud、events を検証し、該当するセッションを消す
  - 失敗しても、Tobira は再送しない（1.4）
- Front-Channel Logout は非対応
- 鍵の回転：`tobira keys rotate` で新しい鍵に替わる。古い公開鍵は、`rotation_grace`（既定 7 日）の間、JWKS に残る

Note: 発表では使わない付録です。ログアウトは 2 通りあります。アプリがユーザーを Tobira のログアウトの URL に送るやり方と、Tobira がアプリに logout_token を POST で知らせるやり方です。後者は、失敗しても Tobira は再送しません。そのため、受け取るエンドポイントが落ちていたら、セッションが残ることがあります。鍵の回転は `tobira keys rotate` で行います。そのときアプリ側に求められるのは、検証の表の枚で話したとおり、知らない kid が来たら JWKS を取り直すことです。

---

## 付録　このスライドの根拠と、確かめていないこと

- Tobira についての内容は、Tobira 1.4（2026 年 10 月リリース）の仕様メモ（〔社内の置き場〕）に基づく
- OIDC と OAuth 2.0 の一般的な説明は、発表者の知識に基づく。標準の文書（OpenID Connect Core 1.0、RFC 6749、RFC 7636）とは、今回は突き合わせていない
- 仕様メモに書かれておらず、確かめていないこと
  - redirect_uri や issuer が合わないときに、Tobira が返すエラーや画面の表示
  - 要求した scope が、クライアントの scopes にないときの Tobira の動作
  - code_challenge_method を省略したときの Tobira の動作
  - 社内の 3 つのアプリの client_type と、Tobira への client 登録の進め方

Note: Wiki で読む人向けの付録です。Tobira 固有の値と動きは、仕様メモにあるものだけを書きました。OIDC の一般論は、標準の文書で照合していません。エラーの表示のように、仕様メモにないことは、実際に試して確かめてください。
