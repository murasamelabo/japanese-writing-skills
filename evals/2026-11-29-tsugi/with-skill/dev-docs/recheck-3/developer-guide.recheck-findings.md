# Tsugi 開発者ガイド 修正後の確認（3 回目）：担当 D（N2-C-01〜N2-C-03 の 3 件と、今回の修正で入った問題）

確認した版：/home/user/japanese-writing-skills/evals/2026-11-29-tsugi/with-skill/dev-docs/developer-guide.md（522 行、2026-11-29。写し recheck-3/developer-guide.after-fix-3.md と `cmp` で同一。LF、BOM なし）。前回の版：recheck-2/developer-guide.after-fix-2.md（`diff --strip-trailing-cr` で比較）。範囲：差分の全部（:49、:68、:77、:95、:165、:185、:217、:315–321）と、その前後のクイックスタート §2.1〜§2.2 と §3.1、§3.4、§4。関連の文書：api-reference.md（「端末」「シェル」「検証つきのプログラム」の言い方は 0 件で、食い違いはない。例の値 `whsec_9f2c...`、`ep_01HZX3K9` も前回のまま別の値）。一次資料：spec.md（4.1 の `secret` は作成時のレスポンスにだけ含まれる、第 7 節の SDK）。画像・図はなく、図の元もない。
所見：3 件とも直っている。クイックスタートに「端末 A（受け取り用のプログラム）、端末 B（curl とイベントの送信）」が入り、§3.1 の動作確認は、番号つきの 5 手順になった。頭から追うと、端末 B の環境変数（`TSUGI_BASE_URL`、`TSUGI_API_KEY`、`ENDPOINT_URL`、`TSUGI_ENDPOINT_ID`、`TSUGI_EVENT_ID`）は B のまま使い、端末 A は `TSUGI_WEBHOOK_SECRET` だけが要る。前回の中 1 件（同じシェルで塞がる問題）は解けた。今回の修正で入った問題は、低が 2 件で、どちらも手順 1 と手順 4 の細部である。`@tsugi/node` の入れ方は仕様になく、著者が依頼者への確認事項に上げている。リンク切れは 0 件、改行は LF のまま、図の画像はない。

## 前回の指摘の判定

| 番号 | 重さ | 判定 | 今の箇所 | メモ |
|---|---|---|---|---|
| N2-C-01 | 中 | 直った | :49、:68、:77、:95、:165、:185、:217、:315–321（§2.1、§2.2、§3.1） | 「同じシェルで」は全文で 0 件（「シェル」自体が 0 件）。§2.1 に端末 A と B の役割が入り、手順 1・2・4・5・6 に端末が付いた。§3.1 は、B で作り直して `id` と `secret` を入れる → A で `secret` を `export` して `node verifier.mjs` → B で手順 4・5 → A で止めて 1 文字変えて動かし直し、B で手順 4・5 → B で削除、A で止める、の順で、書いたとおりに通る。A で `TSUGI_WEBHOOK_SECRET` を `export` してから起動するので、起動時に読む `process.env.TSUGI_WEBHOOK_SECRET`（:259）に届く。B には、curl と `send-event.mjs` が使う環境変数が残っている。手順 3 と手順 6 の curl に端末の指定はないが、§2.1 の「curl とイベントの送信は、端末 B で行います」で決まる。残る細部は N3-D-01、N3-D-02 |
| N2-C-02 | 低 | 直った | :318（§3.1） | 「SDK で検証する」のコードを `verifier.mjs` に保存する、と指す先が決まった（自分で検証する関数 :280〜 は、サーバーではないので指さない）。`@tsugi/node` の入れ方は、仕様にない（spec 第 7 節）ので「使える状態にして」にとどめ、著者の記録の見送りの一覧と「依頼者への確認事項」に番号と理由がある。前回の私の案も「案内は足さない。仕様の欠けとして返す」だったので、残りは見送りでよい（判定は 1 つにするため、この指摘は「直った」とした） |
| N2-C-03 | 低 | 直った | :315、:321（§3.1） | 前提を「手順 6 まで終え、端末 A の受け取り用のプログラムを止めてある」にして、エンドポイントの二重と、ポート 3000 の取り合いを避けている。最後の 5 に、端末 B で手順 6（`TSUGI_ENDPOINT_ID` は 1 で入れ直したもの）、端末 A で `verifier.mjs` を止める手順がある。順序も合う（削除の 204 のあと、プログラムを止める）。api-reference.md の削除の説明（204）と食い違わない |

## 1. 件数

今回の修正で入った新しい問題（N3-D-01、N3-D-02）の件数。

| 重さ | 件数 |
|---|---|
| 高 | 0 |
| 中 | 0 |
| 低 | 2 |
| 要確認 | 0 |

前回の指摘の判定（3 件、前回の重さ別）：

| 判定 | 中 | 低 | 計 |
|---|---|---|---|
| 直った | 1（N2-C-01） | 2（N2-C-02、N2-C-03） | 3 |
| 一部 | 0 | 0 | 0 |
| 直っていない | 0 | 0 | 0 |
| 見送り | 0 | 0 | 0 |

## 2. 指摘（今回の修正で入った問題）

### N3-D-01 §3.1 の手順 1 が、端末 B に `TSUGI_WEBHOOK_SECRET` を入れる、と読める（重さ：低）
- 箇所：developer-guide.md:317（§3.1 の手順 1）。同じ読みは :136（クイックスタート手順 3 の `export TSUGI_WEBHOOK_SECRET`）にもある
- 原文：「端末 B で、クイックスタートの手順 3 を行ってエンドポイントを作り直し、レスポンスの `id` と `secret` を `TSUGI_ENDPOINT_ID` と `TSUGI_WEBHOOK_SECRET` に入れます。」
- 内容：端末 B で `TSUGI_WEBHOOK_SECRET` を入れても、B のどの手順（curl、`send-event.mjs`）もこの値を使わない。使うのは端末 A の `verifier.mjs` だけで、手順 2 が A でもう一度 `export` させる。読者は、B に入れて A に入れ忘れる、または同じ値を 2 回入れる。手順 2 の「手順 3 で得た `secret`」が、B の環境変数のことか、レスポンスの値のことかも、一瞬迷う。動かなくはない（A の `export` が書いてある）ので低にする。
- 根拠：本文の別の箇所：:318（A で `export`）、:259（`process.env.TSUGI_WEBHOOK_SECRET` を読むのは verifier）、:49（A には受け取り用、B には curl とイベントの送信）。著者の記録の「各端末に要る環境変数」は、端末 B に `TSUGI_WEBHOOK_SECRET` を挙げておらず、本文のほうが 1 つ多い。
- 書き換え案（そのまま差し替えられる文）：「端末 B で、クイックスタートの手順 3 を行ってエンドポイントを作り直し、レスポンスの `id` を `TSUGI_ENDPOINT_ID` に入れます。レスポンスの `secret` は、次の手順で使うので控えておきます。」。手順 2 は「端末 A で、控えた `secret` を `TSUGI_WEBHOOK_SECRET` に `export` してから、`node verifier.mjs` を動かします。」にする
- 著者の確認：要らない（クイックスタートの :136 の 2 行目を端末 A 用と注記するかは、著者が決める）

### N3-D-02 §3.1 の手順 4 で、2 件目のイベントの ID を `TSUGI_EVENT_ID` に入れ直す指示がない（重さ：低）
- 箇所：developer-guide.md:320（§3.1 の手順 4）
- 原文：「端末 B で手順 4 と手順 5 をもう一度行うと、プログラムは Tsugi に 400 を返し、配信の `attempts` に `response_status` 400 が残ります。」
- 内容：手順 5 の curl は `event_id=$TSUGI_EVENT_ID` で引く（:188）。2 件目のイベントを送っても、`TSUGI_EVENT_ID` を新しい `id` に入れ直さないと、1 件目（`succeeded`、200）の配信が返り、「400 が残る」記述と合わない。クイックスタートの手順 4 には `export TSUGI_EVENT_ID=...`（:162）があるので、「手順 4 をもう一度」はそれを含むと読めるが、curl だけを打ち直す読者は引っかかる。
- 根拠：本文の別の箇所：:159–163（手順 4 の `export TSUGI_EVENT_ID`）、:188（手順 5 の curl）。
- 書き換え案（そのまま差し替えられる文）：「端末 B で手順 4 のイベントをもう一度送り、レスポンスの `id` を `TSUGI_EVENT_ID` に入れ直して、手順 5 を行うと、プログラムは Tsugi に 400 を返し、配信の `attempts` に `response_status` 400 が残ります。」
- 著者の確認：要らない

## 3. 範囲の外で気づいたこと（番号を付けない）

- :315 以降の動作確認は、見出し「検証が一致しないとき」の下にあり、内容は一致しないときの対処ではない。著者は依頼者への確認事項に上げている（前回から同じ）。
- 手順 6 の「端末 A の受け取り用のプログラムも止めてください」（:217）と、§3.1 の前提（:315）は、同じことを 2 度言う。矛盾はしない。
- `@tsugi/node` の入れ方がガイド全体にない（仕様の欠け。依頼者への確認事項に上がっている）。
- 著者の記録（fix/response-3.md）のうち、「端末 A は `TSUGI_WEBHOOK_SECRET`（検証つきのみ）、端末 B は `TSUGI_BASE_URL`、`TSUGI_API_KEY`、`ENDPOINT_URL`、`TSUGI_ENDPOINT_ID`、`TSUGI_EVENT_ID`」は本文と合う（B の `TSUGI_WEBHOOK_SECRET` は N3-D-01）。「点検：リンク切れ 0 件」「見送りの一覧は N2-C-02（一部）だけ」も合う。

## 付録　点検の出力

### inventory_diff.py（recheck-2/developer-guide.after-fix-2.md → recheck-3/developer-guide.after-fix-3.md）

```text
anchors: old 0  new 0  only in old 0  only in new 0
images: old 0  new 0  only in old 0  only in new 0
captions: old 0  new 0  only in old 0  only in new 0
tables: old 11  new 11  only in old 0  only in new 0
code: old 21  new 21  only in old 0  only in new 0
refs: old 0  new 0  only in old 0  only in new 0
headings: old 13  new 13  only in old 0  only in new 0
total only in old: 0
Note: headings and captions are compared without their numbers.
```

読み取り：なくなったものはない。差分は本文の文だけで、コード ブロックは変わっていない。

### doc_links.py と doc_stats.py と code_objects.py（今の版）

```text
doc_links.py: lines 522  explicit anchors: 0  duplicate: []
in-document links: 12  broken: []   outgoing relative links: 5  broken: []   images: 0 missing: []
numbering issues: なし   incoming links: 7  broken: []
doc_stats.py: BOM: False  CRLF lines: 0  LF-only lines: 521  headings: 25（前回と同じ）
図・画面の題 0。参考資料なし（未使用・未定義なし）。long sentences (>150): 0。preview/advice openings: 0。figure disclaimers: 0
code_objects.py: lines 1-522, 0 names（curl と export は対象外のため、実行の順は手作業で追った）
```

前回からの変化：リンク切れなし、番号の問題なし、改行は LF のまま、BOM なし、参考資料の未使用なし。行数は 515 から 522 になった。
