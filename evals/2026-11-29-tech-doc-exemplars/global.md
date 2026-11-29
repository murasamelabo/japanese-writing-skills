# 評判の良い調査・分析レポートの書き方の分析（障害の事後報告と性能改善の事例）

- 日付: 2026-11-29
- 目的: 日本語の技術文書スキルに「調査・分析レポート」（ボトルネックの調査、障害の事後報告、原因と対策の提案）の指針を足すための材料
- 想定する読み手: 判断する人（経営層・事業の責任者）と、実装する人（技術者）
- 取得した HTML と抜き出した本文: `/tmp/claude-0/-home-user-japanese-writing-skills/1385a711-3866-5342-9794-c1fbd1eec0df/scratchpad/exemplars/`（raw/ と text/。リポジトリには入れていない）
- 引用は 1 文以内で、英語は原文のまま。数は本文から数えた

## 0. 読んだ文書

| 文書 | 種類 | 本文を読めたか |
|---|---|---|
| Google SRE 本 15 章「Postmortem Culture: Learning from Failure」 | 書き方の決まり | 読めた（全文） |
| Google SRE 本 付録 D「Example Postmortem」（Shakespeare Sonnet++、incident #465） | テンプレートの実例 | 読めた（全文） |
| AWS「Summary of the AWS Service Event in the Northern Virginia (US-EAST-1) Region」（2021-12-07 の障害、12-10 公開） | 障害の事後報告（社外） | 読めた（全文、約 1,900 語） |
| Cloudflare「Cloudflare outage on November 18, 2025」（Matthew Prince） | 障害の事後報告（社外） | 読めた（全文。図と画像は見ていない） |
| Cloudflare「Details of the Cloudflare outage on July 2, 2019」（John Graham-Cumming） | 障害の事後報告（社外、過去の有名なもの） | 読めた（全文。図と画像は見ていない） |
| GitLab「Postmortem of database outage of January 31」（2017-02-10 公開） | 障害の事後報告（社外） | 読めた（全文） |
| web.dev「INP optimizations helped redBus increase sales by about 7%」 | 性能改善の事例 | 読めた（全文。図と動画は見ていない） |
| web.dev「Optimizing Core Web Vitals on The Economic Times website…」（economic-times-cwv） | 性能改善の事例 | 読めた（全文。図は見ていない） |
| web.dev「Trendyol」の INP の事例（trendyol-inp） | 性能改善の事例 | 読めた（全文。図は見ていない） |
| Amazon の 6 ページの文書（2017 年の株主への手紙の「Six-Page Narratives」） | 判断のための文書 | **読めていない**。aboutamazon.com はこのセッションのネットワークで許可されていない。WebSearch の要約だけ |
| ピラミッド原則（Barbara Minto、SCQ/SCQA） | 結論から書く原則 | **読めていない**。WebSearch の要約だけ（Monash 大学の解説などの検索結果） |

web.dev の一覧（/case-studies）は JavaScript で描かれていて、HTML から事例の一覧は取れなかった。事例の URL は推測して取った（redbus-inp、economic-times-cwv、trendyol-inp）。

---

## 1. 文書ごとの観察

### 1.1 Google SRE「Postmortem Culture」（書き方の決まり）

**定義と目的**
- 事後報告に入れるものを 1 文で定めている: "A postmortem is a written record of an incident, its impact, the actions taken to mitigate or resolve it, the root cause(s), and the follow-up actions to prevent the incident from recurring." → 事象、影響、軽くした対応、根本の原因、再発を防ぐ対策の 5 つ。
- 書く条件（トリガー）を 5 つ先に決めておく。利用者に見える停止・劣化が閾値を超えた、データの消失、当番の介入（ロールバック等）、解決までの時間が閾値を超えた、監視の失敗（人が見つけた）。「事前に決めておく」ことを強調している。

**責任追及をしない（blameless）**
- "A blamelessly written postmortem assumes that everyone involved in an incident had good intentions and did the right thing with the information they had."
- "You can’t "fix" people, but you can fix systems and processes" → 主語を人から仕組みに移す。
- 問いを「だれが間違えたか」から「なぜその人は不完全な、誤った情報を持っていたか」に移す、と書いている。
- 例として、怒りをぶつける書き方と、同じ提案を建設的に書いた書き方を並べている。中身（バックエンドの書き直し）は同じで、言い方だけを変えている。

**レビューの観点**（このまま点検表に使える）
- "Was key incident data collected for posterity?"
- "Are the impact assessments complete?"
- "Was the root cause sufficiently deep?"
- "Is the action plan appropriate and are resulting bug fixes at appropriate priority?"
- "Did we share the outcome with relevant stakeholders?"
- "An unreviewed postmortem might as well never have existed." → レビューを経て初めて完成とする。

**その他**
- 利用者を特定できる情報は社内の事後報告にも入れない。
- 根本原因分析の手法は特定しない（チームが選ぶ）。

### 1.2 Google SRE「Example Postmortem」（テンプレートの実例）

**冒頭（メタデータと要約）**: 見出しの前に、日付、著者 3 名、状態（"Status: Complete, action items in progress"）。続いて 1 行ずつの欄が並ぶ。
- Summary: "Shakespeare Search down for 66 minutes during period of very high interest in Shakespeare due to discovery of a new sonnet." → 何が、どれだけの時間、なぜ、を 1 文で。
- Impact: "Estimated 1.21B queries lost, no revenue impact." → 推定であることを要約の段で明記し、「影響がなかったもの」（売上）も書く。脚注 163 で Impact を "the effect on users, revenue, etc." と定義。
- Root Causes と Trigger を別の欄にする: "Trigger: Latent bug triggered by sudden increase in traffic." 根本の原因（負荷と資源のリークの組み合わせ）と、きっかけ（急な流入）を分ける。
- Resolution（どう収めたか）、Detection（どう見つけたか: 監視が HTTP 500 で当番を呼んだ）。
- 脚注 164: "It’s often helpful to use a technique such as the 5 Whys [Ohn88] to understand the contributing factors." → 5 whys は大野耐一（トヨタ）の出典。

**対策の表**: 9 件。列は Action Item、Type、Owner、Bug（追跡番号と DONE/TODO）。
- 種類の内訳: prevent 6、mitigate 1、process 1、other 1。「見つける（detect）」の種類はこの例にはない。
- 状態: DONE 3、TODO 6。
- **優先度と期限の列はない**。期限が出るのは「2015-11-20 まで本番を凍結する」（エラーバジェットを使い切ったため）の 1 件だけで、これは判断事項に近い（担当 docbrown、または例外を求める、という選択肢つき）。
- 脚注 165: "\"Knee-jerk\" AIs often turn out to be too extreme or costly to implement" → 反射的な対策は過剰になりやすいので、広い文脈で範囲を決め直す。監視を足すより単体試験で早く捕まえる方がよい場合がある、とも。

**学んだこと**: 3 つの見出し。What went well（2 件）、What went wrong（2 件）、Where we got lucky（3 件）。脚注 166 で "This section is really for near misses" と、運がよかったことはニアミス（ヒヤリハット）の記録だと位置づける。

**時系列**: "2015-10-21 (all times UTC)" と時間帯を最初に宣言。34 行。OUTAGE BEGINS / INCIDENT BEGINS / OUTAGE MITIGATED / OUTAGE ENDS / INCIDENT ENDS を大文字で区切り、「停止」と「インシデント対応」の始まりと終わりを分けている（停止の開始 14:54、宣言 15:01）。終わりの基準も書く（"reached exit criterion of 30 minutes’ nominal performance"）。
- 対応中の誤りもそのまま書く: "15:34 found order-of-magnitude error in whiteboard calculations for instance count increase"。人を責める語はなく、事実だけ。
- 人はユーザー名（docbrown、jennifer など）で書く。社内文書なので名前は出すが、評価の語は付けない。

**口調**: 軽い冗談がある（DeLorean、"grotesque, unbelievable, bizarre, and unprecedented circumstances"）。これは教材としての遊びで、実務の手本にはしない。

### 1.3 AWS「Summary of the AWS Service Event in the Northern Virginia (US-EAST-1) Region」

**冒頭**: 最初の 1 文は「追加の情報を提供したい」。結論の先出しはない。2 文目が "To explain this event, we need to share a little about the internals of the AWS network." で、仕組みの説明から入る。障害の期間（7:30 AM〜2:22 PM PST）は 1 段落目と 2 段落目に散らばり、1 か所にまとまっていない。

**構成**: 見出しは 4 つ（Issue Summary / AWS Service Impact / Event Communication / In closing）。表、時系列の表、図はない。すべて段落の文章。時刻は 12 時間制で、"PST" が 44 回出る（1 つの時間帯に統一している）。

**事実と推測**
- 対応中の見立てを、当時の見立てとして書く: "this traffic was believed to be contributing to the congestion"。その対応が部分的にしか効かなかったことも書く（DNS は直ったが混雑は解けなかった）。
- 対応が遅れた理由を数えて挙げる: "This progressed slowly for several reasons." → 監視が見えない、デプロイの仕組みも内部網にある、正常に動く利用者を壊さないよう慎重にした、の 3 つ。
- 不確かな影響は「〜した可能性がある」と書く: "A small amount of CloudWatch monitoring data was not captured during this event and may be missing from some metrics for parts of the event."、API Gateway は "may have continued to experience low levels of errors and throttling for several hours"。

**影響の範囲**: サービスごとに 1 段落。「影響を受けたもの」と「受けなかったもの」を対にして書くのが一貫している。例: "while running EC2 instances were unaffected by this event"（その上で、起動の API は 7:33 からエラーが増えた）、S3 と DynamoDB は影響なし、ただし VPC エンドポイント経由は影響あり。各サービスに回復の時刻がある。

**原因**: 直接の原因（自動の拡張の作業が、内部網のクライアントの想定外のふるまいを引き起こした）と、潜在していた原因（バックオフが効かない潜在の不具合: "a latent issue prevented these clients from adequately backing off"）を分けている。"This code path has been in production for many years" と、長く問題が出なかった理由も書く。

**対策**: 段落の中に置く。表や担当はない（社外向け）。期限は相対で書く: "We are developing a fix for this issue and expect to deploy this change over the next two weeks."、ダッシュボードの新版は "early next year"。止めたもの（拡張の作業）は「すべての対策を入れるまで再開しない」と条件で書く。

**伝え方の失敗を別の章にする**: "Event Communication"。状態のダッシュボードが待機のリージョンに切り替わらなかったこと、全体のバナーにしたことが "which we have since learned makes it difficult for some customers to find information about this issue" と、後で知った反省として書く。

**口調**: 謝罪は最後の "In closing" に 1 回だけ（"Finally, we want to apologize for the impact this event caused for our customers."）。再発については強く言い切る: "These remediations give us confidence that we will not see a recurrence of this issue."

**結び**: 学んだこと、うまくいったことの章はない。

### 1.4 Cloudflare「Cloudflare outage on November 18, 2025」

**冒頭**（最初の 5 段落で全体が読める）
- 1 文目に日時、時間帯の宣言、症状: "On 18 November 2025 at 11:20 UTC (all times in this blog are UTC), Cloudflare's network began experiencing significant failures to deliver core network traffic."
- 2 段落目の 1 文目で、読み手が一番気にする問い（攻撃か）に先に答える: "The issue was not caused, directly or indirectly, by a cyber attack or malicious activity of any kind." 続けて因果の連鎖（権限の変更 → 重複行 → ファイルが 2 倍 → 上限を超えて落ちる）。
- 3 段落目で対応中の誤った見立てを認める: "After we initially wrongly suspected the symptoms we were seeing were caused by a hyper-scale DDoS attack, we correctly identified the core issue..."
- 回復の時刻を 2 段階で（14:30 に主な影響が解消、17:06 にすべて正常）。
- お詫び（"We know we let you down today."）と、この文書の位置づけ（"It is also the beginning, though not the end, of what we plan to do..."）。

**構成**: 見出しは The outage / How Cloudflare processes requests… / The query behaviour change / Memory preallocation / Other impact during the incident / Remediation and follow-up steps。最後に時系列の表（9 行、列は Time (UTC) / Status / Description）。影響を受けたサービスの表（6 行、列は Service / Product と Impact description）。

**事実と推測**
- 偶然の一致を、そう判定したと書く: 状態ページの停止は "While it turned out to be a coincidence, it led some of the team diagnosing the issue to believe that an attacker may be targeting both our systems as well as our status page." → 原因に見えて原因でなかったもの、を明示する。
- 揺れる症状（5 分ごとに良いファイルと悪いファイルが出る）を、なぜそうなったかと併せて説明する。読み手が図を見て抱く疑問に答えている。

**数値**: 上限と実際の使用量を並べる: "Currently that limit is set to 200, well above our current use of ~60 features." → 「余裕があった」の根拠が数で見える。重さの位置づけを過去と比べて示す: "Today was Cloudflare's worst outage since 2019."

**影響の範囲**: 旧（FL）と新（FL2）で影響の出方が違うことを分けて書く。"Customers who were not using our bot score in their rules did not see any impact." → 影響がない条件を書く。

**技術者向けの深さ**: SQL の文、Rust のコード（図）、パニックのメッセージをそのまま載せる。仕組みの説明の章がある（リクエストの通り道 → Bot Management → 特徴量のファイル）。

**対策**: 4 項目の箇条書き。担当、期限、状態、優先度はない。種類は暗に分かれている（取り込みの強化 = 防ぐ、全体の停止スイッチ = 軽くする、コアダンプが資源を食わないようにする = 軽くする、全モジュールの失敗の仕方の見直し = 防ぐ）。

**食い違い**: 冒頭は開始を 11:20、時系列の表は "11:28 | Impact starts." で、8 分ずれている（説明はない）。

**口調**: 社長の一人称。"deeply painful"、"unacceptable" と感情の語が強い。お詫びは冒頭と末尾の 2 回。

### 1.5 Cloudflare「Details of the Cloudflare outage on July 2, 2019」

**冒頭**: 9 年前の思い出話（顧客だった筆者がメールで問い合わせた話）から始まる。結論の先出しではない。障害の中身は 2 つ目の見出し "The events of July 2" から。その後に「何が」「どれだけ」が来る: "the real story of how the Cloudflare service went down for 27 minutes is much more complex than “a regular expression went bad”."、トラフィックの 80% を失った。技術の細部（正規表現のバックトラック）は付録に回すと冒頭で告げる。

**構成**: The events of July 2 / What happened（時刻順の語り）/ How Cloudflare operates / WAF Threats / Quicksilver / What went wrong / What’s happened since last Tuesday / Conclusion / Appendix。

**原因の書き方**（このレポートの一番の手本）
- 単一の根本原因にまとめることを、はっきり退ける: "Getting to a single root cause, while satisfying, may obscure the reality."
- "What went wrong" に 11 項目。正規表現を書いた、保護がリファクタリングで消えていた、エンジンに計算量の保証がない、試験が CPU の使いすぎを測らない、手順書が段階的な展開なしに全体へ出すのを許した、ロールバックに時間がかかった、最初の警報が遅かった、状態ページの更新が遅かった、自社の仕組みに入れなかった、資格情報が失効していた、顧客がダッシュボードに入れなかった。→ 起きた原因（防ぐ）、見つけるのが遅れた原因（見つける）、収めるのが遅れた原因（軽くする）が混ざって並ぶ。優先度や寄与の大きさの順ではない。
- 手順どおりだったことを先に認める: "Everything that occurred up to the point the rules were deployed was done “correctly”" → 個人ではなく手順と仕組みに原因を置く（blameless）。1 項目目は "An engineer wrote a regular expression…" で人が主語だが、名前はない。
- 原因を確かめた方法を書く。否定の試験と肯定の試験を、一部の都市の一部の流量で行った: "was it really that particular change that caused the problem?"
- 対応中の推測も記録する: "In the initial moments of the outage there was speculation it was an attack of some type we’d never seen before."

**数値**: 背景の規模を数で示す: "In the last 60 days, 476 change requests have been handled for the WAF Managed Rules (averaging one every 3 hours)."、Quicksilver の配信の p99 が 2.29 秒、ルールの総数 3,868。

**対策**: 7 項目。状態か期限を括弧で付ける: "(Done)"、"(Inspection complete)"、"(ETA: July 19)"、"(ETA: July 31)"。残る 3 項目は期限なし。担当の列はない。さらに「WAF の公開作業をすべて止めた」と、まず止めたことを書く。

**読み手への配慮**: 一般の読み手向けの本文と、技術者向けの付録（正規表現の段数: x=x で 23 段、20 文字で 555 段、失敗時 4,067 段）を分ける。

**口調**: "We’re ashamed it happened."、顧客の気持ちを推し量る文（"It must have been incredibly stressful, frustrating and frightening…"）。再発は "We believe the changes we’ve made mean such an outage will never recur." と言い切る。

### 1.6 GitLab「Postmortem of database outage of January 31」

**冒頭**（4 段落）: 日付と事象（主データベースからのデータの誤削除）、消えた期間、規模の推定、影響がなかった利用者、お詫び（CEO として個人で）。
- 推定を要約の段で推定と書く: "Our best estimate is that it affected roughly 5,000 projects, 5,000 comments and 700 new user accounts."
- 影響がなかった範囲: "GitLab Enterprise customers, GitHost customers, and self-managed GitLab CE users were not affected by the outage, or the data loss." Git のリポジトリと Wiki は使えなかったが消えていない、と「使えなかった」と「失われた」を分ける。

**構成**: Database setup / Timeline / Broken recovery procedures（バックアップの手段ごとに 1 節: pg_dump、Azure のスナップショット、LVM のスナップショット）/ Recovering GitLab.com / Publication of the outage / Data loss impact / Impact on GitLab itself / Root cause analysis / Improving recovery procedures / Troubleshooting FAQ。

**時刻**: "± 17:20 UTC" と、時刻のおおよそを記号で示す。

**事実と推測**: "due to what we suspect was spam"、"We would later find out that part of the load was caused by a background job…"（「一部は」と寄与を限定）、手順の説明で "(we weren't entirely sure)"、"It's hard to estimate how much data has been lost exactly"。当時の判断と、後でわかったことを分けて書く（pg_basebackup が黙って待つのは正常だった、と後で別の技術者が明かした）。

**原因**: 5 whys を、問題を 2 つに分けて使う。「Problem 1: GitLab.com was down for about 18 hours.」（5 段）と「Problem 2: restoring GitLab.com took over 18 hours.」（8 段）。→ 「起きたこと」と「戻るのが遅かったこと」を別の問いにする。最後の段は持ち主の不在に行き着く: "Why was the backup procedure not tested on a regular basis? - Because there was no ownership, as a result nobody was responsible for testing this procedure."
- ボトルネックを、どこでないかと併せて言う: "There was no network or processor bottleneck, the bottleneck was in the drives."（コピーに約 18 時間、約 60Mbps に絞られていた）

**責任追及をしない**: 削除した人は "an engineer"、"they" で書き、"errantly thinking they were doing so on the secondary" と、本人が持っていた情報を書く。名前の扱いを方針として書く: "we will redact names in future cases as other engineers may not be comfortable with their name being published." 対策の方針も人を縛る方向ではない: "Our main focus is to improve disaster recovery, and making it more obvious as to what host you're using; instead of preventing production engineers from running certain commands." 理想を 1 文で: "An ideal environment is one in which you can make mistakes but easily and quickly recover from them with minimal to no impact."

**対策**: 15 項目の箇条書き＋負荷分散の 2 項目。ほぼすべてにイシュー番号（#1094 など）を付け、全体の状況のイシュー（#1684）を最初に置く。追跡の場所がはっきりしている。種類は混ざる（PS1 でホストを見分けやすくする = 防ぐ、バックアップの監視 = 見つける、復元の自動試験 = 見つける、1 時間ごとのスナップショット = 軽くする）。最後に "Assign an owner for data durability" と、持ち主を決めること自体を対策にする。期限、優先度はない。現状の弱さも隠さない（pg_dump のバックアップが今は 3 日前のもの、と理由つきで）。

**透明性**: 対応のメモを公開の Google ドキュメントに置き、復旧を YouTube で配信（最大約 5,000 人）。

**食い違い**: 冒頭は失われた期間を "between 17:20 and 00:00 UTC"、後の章は "17:20 UTC and 23:30 UTC"。規模も冒頭は "roughly 5,000 projects"、後は "at least 5000 projects"。冒頭の "unavailable for many hours" は、後で "about 18 hours" と数になる。要約と本文の数が合っていない。

**結び**: 読者に追加の対策を求める 1 文と、利用者向けの FAQ（症状ごとの直し方）。

### 1.7 web.dev「redBus」（INP の改善）

**冒頭**: INP の一般的な説明が 3 段落続き、4 段落目でやっと結論（売上 7% 増）。題は "about 7%"、本文は "7%" で、言い方が揺れる。

**構成**: Top goals（3 つ）/ The journey（遅さを 2 種類に分ける: クライアントの JavaScript と API の通信）/ How redBus measured INP / Use cases / How redBus optimized INP for the search page / Business impact。

**良い点**: 思い込みを計測で覆したことを書く: "redBus was initially quite confident that the INP for their website would be good, but the Real User Monitoring (RUM) data for this metric at the 95th percentile told a different story." → 分位点（p95）を書く。対策ごとの効果を数で: "By reducing fetches from 30 to 10 results, a reduction in INP ranges at 870 to 900 down to 350 to 370 were observed."

**弱い点**: 売上 7% 増と INP の改善の因果を、どう確かめたかが書かれていない（"The result was a 7% overall increase in sales."）。比較群、期間、他の変更の有無がない。"the page's INP improved by 72%" も、何から何への 72% か、現場の値か試験の値かがない。350〜370 ms の値が現場か試験かもはっきりしない。

### 1.8 web.dev「The Economic Times」（Core Web Vitals の改善）

**冒頭**: 題がそのまま結論（直帰率が大きく下がった）。"Measuring the Impact" が最初の見出しで、結果を先に出す。

**数値**: 前後の値を並べる（LCP 4.5 秒 → 2.5 秒、CLS 0.25 → 0.09、FID 200 ms → 50 ms 未満）。測り方を書く: "for the 75th percentile of their users, based on CrUX report field data"。期間（2020 年 10 月〜2021 年 7 月）。対策ごとの効果は Brotli だけ数がある（JS 15%、HTML 18%、CSS とフォント 17% 小さい）。

**弱い点**
- 割合の計算が合わない。"Overall, CLS improved by 250% from 0.25 to 0.09." と、後の "We were able to reduce it significantly by 90% to 0.09." が同じ値の変化を別の割合で言う。0.25 → 0.09 は 64% の減少。LCP の "improved by 80% from 4.5 seconds to 2.5 seconds" も、減少率なら 44%。
- 直帰率 43% 減は、どの対策の効果か、他の要因はないかが書かれていない。しかも LCP の対策の段で "In addition to switching to a faster DNS provider and optimizing images, …" と、詳しく書かない変更が同時に入っている。
- 対策の一覧は、手法の一般論（preconnect と dns-prefetch の使い分けなど）が多く、どれがどれだけ効いたかの順位はない。

**結び**: "Preventing regressions"（Lighthouse-CI を検討する）。予定で、期限や担当はない。

### 1.9 web.dev「Trendyol」（INP の改善）

**冒頭**: 1 段落目で、この事例が何を書くか（手順）。4 段落目で結論: INP 50% 減、検索結果の事業の指標 1% 増。

**調査の手順が見える**: 現場の値 → 試験の値 → 原因の箇所、の順に絞る。
- 現場: "Based on a PSI report, the real user experience of the PLP had an INP of 963 milliseconds on mobile"（日付 2023-09-05、目安の 200 ms と比べて「不良」）
- 試験: Lighthouse の監査で search-result-v2 のスクリプトが主スレッドを長く使うと示し、DevTools で再現: "Emulating mobile performance with a 4X CPU slowdown in Chrome DevTools revealed a 700-900 millisecond long task on the main thread." → 試験の条件（4 倍の CPU 減速）を書く。
- 原因の箇所: Intersection Observer のコールバックの中の setState。
- 対策: setTimeout では優先度を制御できないので scheduler.yield を使った、と選んだ理由を書く。コードを載せる。

**効果の確かめ方**: "we ran an A/B test to see how business metrics were affected." → 事業の指標の変化を A/B 試験で確かめた、3 本のうち唯一の事例。指標の定義も書く（一覧から詳細へのクリック率、セッションごと）。

**制約を書く**: React 16.9.0 のままで、"for a number of reasons, Trendyol is unable to upgrade at this time." → 取れない選択肢と、その理由の有無を明示する（理由の中身は書かない）。

**弱い点**: INP の 50% 減の前後の絶対値は本文になく、図だけ（p75 の推移）。

### 1.10 Amazon の 6 ページの文書とピラミッド原則（本文は読めていない）

WebSearch の要約から言えることだけを書く。一次資料では確かめていない。

- Amazon: 2017 年分の株主への手紙（2018 年 4 月公開）に "Six-Page Narratives" の節があり、PowerPoint の代わりに文章の 6 ページの文書を使い、会議の初めに黙って読む、と書かれているとされる。良い文書は 1 日では書けず、1 週間かかることもある、という趣旨の記述があるとされる。内部の構成（模擬のプレスリリース、本文、FAQ、付録）は二次資料の説明で、Amazon の公式の型としては確かめられていない。
- ピラミッド原則: 答えを先に言い、根拠を後に並べる。導入は SCQ（状況、複雑化、問い）で、答え（A）を足して SCQA とする説明が多い。出版年は資料によってばらつく。

---

## 2. 共通する要素と、文書の種類で変わる要素

### 2.1 共通する要素（障害の事後報告と性能改善の事例の両方）

| 要素 | 見られた文書 | 内容 |
|---|---|---|
| 結果を数で先に | SRE 例、CF 2025、GitLab、ET、Trendyol | 期間（66 分、27 分、約 18 時間）、規模（12.1 億件、5,000 件）、前後の値 |
| 影響が「あった」と「なかった」の対 | SRE 例、AWS、CF 2025、GitLab | 売上は影響なし、稼働中の EC2 は影響なし、ボットのスコアを使わない顧客は影響なし、自前で運用する利用者は影響なし |
| 推定の印 | SRE 例、GitLab、AWS | "Estimated"、"best estimate"、"may be missing" |
| 当時の見立てと、後でわかったことを分ける | AWS、CF 2025、CF 2019、GitLab、redBus | "was believed"、"wrongly suspected"、"speculation"、"We would later find out"、思い込みを RUM が覆した |
| 原因に見えて違ったもの | CF 2025、CF 2019、GitLab | 攻撃ではない、状態ページは偶然、ネットワークと CPU は詰まっていない |
| 仕組みの説明を、原因の前に置く | AWS、CF 2025、CF 2019、GitLab | 内部網、リクエストの通り道、リリースの手順、DB の構成 |
| 対策の一覧 | 全部 | ただし担当と期限まで揃うのは SRE 例だけ（期限は 1 件）。優先度の列はどれにもない |
| 時間帯の宣言 | SRE 例、CF 2025、CF 2019、GitLab、AWS | "all times UTC"、"PST" に統一 |

### 2.2 文書の種類で変わる要素

| 観点 | 障害の事後報告 | 性能改善の事例 |
|---|---|---|
| 冒頭の問い | 何が起きたか、いつからいつまで、だれに、攻撃か、もう大丈夫か | どれだけ速くなったか、事業にどう効いたか |
| 時系列 | 必須（表か箇条書き。SRE 例は 34 行） | なし。代わりに「調査の手順」（現場 → 試験 → 箇所） |
| 原因 | きっかけ、根本の原因、寄与した要因、見つけるのと戻すのが遅れた要因 | ボトルネックの箇所（関数、処理、資源）と、それを示した計測 |
| 数値の種類 | 期間、件数、割合（トラフィックの 80%）、時刻 | 指標の分位点（p75、p95）、前後の値、現場と試験の区別 |
| 効果の確かめ方 | 否定の試験と肯定の試験（CF 2019）、回復の時刻 | A/B 試験（Trendyol）。書かない例も多い（redBus、ET） |
| 対策 | 防ぐ、見つける、軽くする、手順。追跡番号と状態 | 実施済みの手法の説明が中心。今後は回帰を防ぐ仕組み（ET の Lighthouse-CI） |
| 口調 | お詫び、透明性、強い再発防止の言い切り | 成果の宣伝の色がある（web.dev は Google の推進の場） |
| 結び | 学んだこと（うまくいった、まずかった、運がよかった）、FAQ | 一般化した教訓（Trendyol の結論の手順） |

性能改善の事例は「成功の報告」なので、効かなかった対策、試して捨てた案、残った課題がほとんど書かれていない。社内の調査レポートとしては、この点は手本にしない方がよい。

---

## 3. 前回のテストで足りなかった点に対して、これらの文書がどう書いているか

### 3.1 要約に本文の限界を持ち越さない

- **持ち越している例**: SRE 例の Impact は "Estimated 1.21B queries lost" と、要約の欄で推定と書く。GitLab は冒頭の 2 段落目で "Our best estimate is that…" と、規模が推定であることを要約に入れる。Status 欄の "Complete, action items in progress" は、文書は完成したが対策は途中、という限界を 1 行目に出している。
- **持ち越していない例**: AWS は本文で "may be missing"、"may have continued" と書くが、冒頭の要約には限界がなく、むしろ "These remediations give us confidence that we will not see a recurrence of this issue." と言い切る。CF 2019 も "never recur"。redBus は売上 7% の因果の確かめ方を、要約にも本文にも書かない。
- **わかったこと**: 良い文書は「推定」「概算」の 1 語を要約の数に付ける。限界を長く書くのではなく、数の前の 1 語で示す。また GitLab のように要約と本文で数が食い違う例があるので（00:00 と 23:30、roughly と at least）、要約を書いた後に本文と数を突き合わせる手順が要る。CF 2025 の開始時刻（11:20 と 11:28）も同じ。

### 3.2 判断事項に期限と決める人がない

- 社外向けの 5 本には、経営層に判断を求める節はない（社外向けなので当然）。判断に近いのは次の 3 つ。
  - SRE 例: 「2015-11-20 まで本番を凍結する、または例外を求める」の 1 行。担当（docbrown）、期限、選択肢（凍結か例外か）、理由（エラーバジェットを使い切った）が 1 行に揃う。
  - AWS: 拡張の作業を「すべての対策を入れるまで再開しない」。期限ではなく条件で区切る。"Our systems are scaled adequately so that we do not need to resume these activities in the near-term." と、止めておく費用（困らない理由）も書く。
  - CF 2019: WAF の公開作業をすべて止めた。
- **わかったこと**: 模範の文書にも判断事項の書き方の型はほぼない。社内の調査レポートでは、スキル側で「決める人、期限、選択肢、それぞれの費用とリスク、決めない場合にどうなるか」を足す必要がある。SRE 例の凍結の行と、AWS の「条件で区切る」書き方は、その型の手本になる。

### 3.3 原因の優先度の付け方を書かない

- どの文書も、原因や対策に優先度の列を付けていない。SRE のレビューの観点に "are resulting bug fixes at appropriate priority?" とあるだけで、付け方は書かれていない。
- 代わりに見られる工夫:
  - 原因を「問い」で分ける。GitLab は「止まった理由」と「戻るのが遅かった理由」の 2 つの 5 whys にする。SRE 例は Root Causes と Trigger を分ける。
  - 単一の根本原因を退け、重なった弱さを並べる（CF 2019 の 11 項目）。ただし並びは寄与の順ではない。
  - 性能の事例は、対策ごとの効果を数で示す（redBus の 30 件 → 10 件で INP 870〜900 → 350〜370、ET の Brotli の 15〜18%）。これが事実上の優先度の根拠になる。
  - CF 2019 は、まず WAF の公開作業を止めたと書き、対策を状態と期限（Done、ETA）の順に並べる。消えた保護を戻す（済）→ 全ルールの点検（済）→ 試験に性能の計測を足す（7 月 19 日）→ 正規表現のエンジンの交換（7 月 31 日）→ 期限のない手順の変更など、と「すぐ効くものから」の順に読める。ただし、この順で並べた理由は書かれていない。
- **わかったこと**: 優先度の付け方は模範からは借りられない。スキル側で「寄与の大きさ（測ったか、推定か）」「確からしさ」「対策の費用と期間」「すぐ止められるか」を別々の列にし、順位の理由を 1 文で書く型を作るのがよい。寄与を測っていないなら、優先度は「確かめる順」として書く。

### 3.4 影響を測っていない原因を断定する

- **断定を避けている例**
  - GitLab: "due to what we suspect was spam"、"part of the load was caused by a background job"（「一部は」）。
  - CF 2019: 原因を確かめる否定の試験 "was it really that particular change that caused the problem?" を、一部の流量で行ってから全体に戻す。
  - CF 2025: 状態ページの停止を「偶然だった」と判定し、原因から外す。最初の攻撃の見立てが誤りだったと書く。
  - AWS: DNS の通信が混雑に寄与していると「考えられていた」（"was believed"）と当時の見立てとして書き、それを動かしても混雑が解けなかったと結果を書く。
  - Trendyol: 事業の指標を A/B 試験で確かめる。現場の値（PSI）と試験の値（DevTools、4 倍の減速）を分ける。
- **断定している例**
  - redBus: 売上 7% 増を INP の改善の結果とする根拠がない。
  - ET: 直帰率 43% 減を Core Web Vitals の改善の結果とする。DNS の業者の変更や画像の最適化が同時にあり、切り分けがない。割合の計算もずれる。
- **わかったこと**: 「原因らしいもの」を原因と書く前に、(1) 動かしたら症状が変わったか（否定の試験）、(2) 時期が合うか、(3) 他に同時の変更がないか、を確かめた結果を書く。確かめていなければ「疑い」「一部」「見立て」と書き、確かめる方法を対策に入れる。事業の指標と技術の指標の因果は、A/B 試験か、それに代わる比較がない限り「同じ時期に〜が変わった」までにとどめる。

---

## 4. 日本語の技術レポートのスキルに取り入れる指針の案

読み手（判断する人と実装する人）の役に立つ点に絞る。各項目に、根拠にした文書を付ける。

### 指針 1. 冒頭の数行で、読み手の最初の問いに答える
- 1 段落目に「何が、いつから、いつまで（期間）、だれに、どれだけ」を置く。障害なら、読み手が真っ先に気にする問い（攻撃か、データは失われたか、もう収まったか）に 1 文で答える。性能の調査なら、今の値、目標の値、主なボトルネック、見込みの改善幅。
- 根拠: SRE 例の Summary、CF 2025 の 1〜2 段落目。逆の例: AWS と CF 2019 は仕組みや思い出話から入り、期間が冒頭にまとまっていない。
- 日本語での注意: 「〜について報告いたします」で始めて結論を後に回す型は避け、件名と 1 段落目で結論を言う。

### 指針 2. 要約の数に「推定」「概算」「未測定」の印を付け、限界を持ち越す
- 要約の数のうち、推定のものには「推定」、測っていないものには「未測定」と書く。対策が途中なら、文書の状態として「対策は途中」と冒頭に書く（SRE 例の Status 欄）。
- 根拠: SRE 例の "Estimated"、GitLab の "best estimate"。逆の例: AWS の要約の言い切り。

### 指針 3. 要約と本文と時系列の表で、時刻と数を突き合わせる
- 書き終えたら、要約、本文、表に出る時刻、期間、件数を 1 か所に集めて照らす。ずれる場合は、どちらが正しいか、なぜ 2 つの値があるか（例: 「誤りが出始めた時刻」と「利用者に影響が出た時刻」）を書く。
- 時間帯は冒頭で一度宣言し（「時刻はすべて日本時間」）、24 時間制で統一する。おおよその時刻は「17:20 ごろ」と書く。
- 根拠: GitLab（00:00 と 23:30、roughly と at least）、CF 2025（11:20 と 11:28）の食い違い。SRE 例と CF の時間帯の宣言。

### 指針 4. 影響は「受けたもの」と「受けなかったもの」を対にして書く
- サービスごと、利用者の種類ごとに、影響の有無、期間、回復の時刻を表にする。「使えなかった」と「失われた」を分ける。影響がない条件（〜を使っていない利用者は影響なし）も書く。
- 根拠: AWS のサービスごとの段落、CF 2025 の影響の表、GitLab の「使えなかったが消えていない」、SRE 例の "no revenue impact"。

### 指針 5. きっかけ、根本の原因、寄与した要因を分け、原因を 1 つにまとめない
- 「きっかけ（その日に何が引き金になったか）」「根本の原因（潜んでいた弱さ）」「寄与した要因（重なった条件）」を分けて書く。障害では、さらに「見つけるのが遅れた要因」「戻すのが遅れた要因」を別の問いにする。
- なぜなぜ分析（5 whys）は 1 本の鎖にせず、問いごとに分けて行う。
- 根拠: SRE 例の Root Causes と Trigger、GitLab の 2 つの 5 whys、CF 2019 の "Getting to a single root cause, while satisfying, may obscure the reality."、AWS の「潜在の不具合」。
- 日本語での注意: なぜなぜ分析は日本（トヨタ）由来で、読み手になじみがある。その分「最後は担当者の不注意」に行き着きやすいので、指針 8 と組にする。

### 指針 6. 原因ごとに「確からしさ」と「寄与の大きさ」と「確かめ方」を書く
- 原因の候補ごとに、(1) 確かめたか（否定の試験、再現、時期の一致、同時の変更の有無）、(2) 寄与を測ったか、推定か、(3) 確かめていないなら確かめる方法、を書く。測っていない寄与を「主な原因」と断定しない。
- 事業の指標（売上、直帰率）と技術の指標の因果は、A/B 試験などの比較がない限り「同じ時期に〜が変わった」と書く。
- 根拠: CF 2019 の否定の試験、Trendyol の A/B 試験、GitLab の "part of"。逆の例: redBus の売上 7%、ET の直帰率 43%。

### 指針 7. 調べたが原因でなかったものと、最初の見立ての誤りを書く
- 「原因に見えたが違ったもの」の節を置き、なぜ違うと判断したか（数、偶然の一致）を書く。対応中の見立てが誤っていたら、当時の見立てとして書き、後でわかったことと分ける。
- 読み手の役に立つ点: 判断する人は「その案（DB の増強など）はなぜ選ばないのか」を、実装する人は「どこをもう調べなくてよいか」を知りたい。
- 根拠: CF 2025 の "wrongly suspected" と "coincidence"、GitLab の "There was no network or processor bottleneck"、AWS の "was believed"、redBus の RUM が思い込みを覆した話。

### 指針 8. 人ではなく仕組みと手順を主語にする（責任追及をしない書き方）
- 誤った操作は、その人が持っていた情報と、そう判断した理由と一緒に書く（「副系だと思って主系で実行した」）。個人名は出さず、役割（当番、作業の担当）で書く。手順どおりだった部分は、そうだったと書く。
- 対策は「人に気をつけさせる」ではなく「間違えても気づける、すぐ戻せる」仕組みにする。
- 根拠: SRE の "You can’t "fix" people, but you can fix systems and processes"、GitLab の名前の扱いと "instead of preventing production engineers from running certain commands"、CF 2019 の "was done “correctly”"。
- 日本語での注意: 日本の組織では、障害報告が始末書や個人の反省文と結びつきやすい。「〜の確認不足により」「担当者の不注意」という定型句を原因に書かない。SRE 例のように社内で名前を出す慣習は、日本語の社内文書では避け、役割で書く方が安全。

### 指針 9. 対策は表にし、種類、状態、担当、期限、追跡先の列を揃える
- 列の案: 対策 / 種類（防ぐ・見つける・軽くする・手順）/ 対応する原因 / 担当 / 期限 / 状態（済・途中・未着手）/ 追跡先（チケット番号）。
- 日本の障害報告書の「暫定対応」「恒久対策」の 2 分けは、「見つける」（監視、警報、試験）が抜けやすい。種類の列で「見つける」を独立させる。
- すでに止めたもの（作業の停止、機能の無効化）は、対策の表の先頭か別の行に書く。再開の条件も書く。
- 反射的な対策（その障害だけに効く監視の追加など）を並べすぎない。
- 根拠: SRE 例の Type と Owner と Bug の列、CF 2019 の (Done) と (ETA)、GitLab のイシュー番号と全体の状況のイシュー、AWS の「すべての対策を入れるまで再開しない」、SRE 例の脚注 165。

### 指針 10. 対策の優先度は、付け方を 1 文で書く
- 模範の文書には優先度の付け方の例がないので、スキルで補う。優先度は「寄与の大きさ」「確からしさ」「費用と期間」「すぐ効くか」から決め、どれを重く見たかを 1 文で書く。寄与を測っていない対策は「効果を確かめる順」として並べる。
- 性能の調査では、対策ごとに前後の値を測り、その数で順位を示す。
- 根拠: SRE のレビューの観点 "at appropriate priority?"、redBus の対策ごとの効果、CF 2019 の「すぐ効くものから」の並び。

### 指針 11. 判断事項は、決める人、期限、選択肢、決めない場合を揃える
- 判断を求める項目ごとに、決める人（役職）、期限（日付と、その日である理由）、選択肢とそれぞれの費用とリスク、決めない場合に何が起きるか、を書く。期限の代わりに条件で区切る場合（「〜が終わるまで再開しない」）は、その条件を書く。
- 根拠: SRE 例の凍結の行（担当、期限、選択肢、理由が揃う）、AWS の条件での区切り。社外向けの文書には型がないので、スキルで補う。

### 指針 12. 判断する人向けの要約と、実装する人向けの本文・付録を分ける
- 冒頭の要約は専門用語を減らし、事業への影響と判断事項に絞る。仕組みの説明は、原因の節の前に短く置く（読み手が原因を理解するのに要る分だけ）。コード、SQL、ログ、計算の過程は付録に回し、冒頭で「詳しくは付録」と告げる。
- 専門用語は初出で一言の説明を付ける（例: 「特徴量のファイル（機械学習のモデルに渡す設定）」）。
- 根拠: CF 2019 の付録、CF 2025 の仕組みの章とコード、AWS の冒頭の内部網の説明、SRE 例の Supporting information。

### 指針 13. 性能の数は、前後の絶対値と測った条件で示し、割合の計算を揃える
- 「〜% 改善」だけで書かず、「4.5 秒 → 2.5 秒（44% 減）」と前後の値を必ず並べる。割合を使うなら、減少率か倍率かを決めて文書の中で揃える。
- 指標ごとに、分位点（p75、p95）、現場の値か試験の値か、試験の条件（端末、CPU の減速、回線）、期間を書く。
- 根拠: Trendyol（現場 963 ms、試験は 4 倍の減速）、ET の p75 と CrUX、redBus の p95。逆の例: ET の「250%」と「90%」。

### 指針 14. 結びに「うまくいったこと」「まずかったこと」「運がよかったこと」を書く
- 「運がよかったこと」は、日本語の「ヒヤリハット」にあたる。次は助からないかもしれない点として、対策の候補に戻す。
- 根拠: SRE 例の Lessons Learned と脚注 166。

### 指針 15. 口調: 謝罪の置き場所と、再発防止の言い切り
- 社外向けの報告では、お詫びは冒頭か末尾に 1 回、短く。社内の調査レポートでは、お詫びは書かなくてよい（責任追及をしない書き方とも合う）。
- 「二度と起きません」と言い切らない。「同じ経路では起きないようにした対策」と「まだ残る弱さ」を分けて書く。
- 根拠: AWS は末尾に 1 回。CF 2025 は冒頭と末尾の 2 回。AWS の "we will not see a recurrence"、CF 2019 の "never recur" は、検証できない約束。

### 英語圏の慣習で、日本語の技術レポートに合わないもの

| 慣習 | 見られた文書 | 日本語での扱い |
|---|---|---|
| 経営者の一人称の、感情の強い謝罪（"We’re ashamed"、"deeply painful"、"We know we let you down"） | CF 2019、CF 2025、GitLab | 社外向けのお詫びは定型の 1〜2 文で足りる。「恥じている」「心が痛む」は日本語では大げさに響く。社内の調査レポートには入れない |
| 思い出話や物語から入る | CF 2019 | 合わない。結論から入る |
| 冗談（DeLorean、大げさな形容） | SRE 例 | 合わない。教材の遊びとして読む |
| 時系列の表に個人のユーザー名 | SRE 例 | 日本語の社内文書では役割で書く（指針 8） |
| 段落だけの長い文章（表も見出しも少ない） | AWS | 日本語の報告書の読み手は、見出し、表、箇条書きを期待することが多い。影響と対策は表にする |
| 「we」で始まる能動の文の連続 | 全部 | 日本語では主語を毎回書かない。ただし対策と判断事項では「だれが」を省かない（担当の列） |
| 12 時間制と米国の時間帯（7:30 AM PST） | AWS | 24 時間制と日本時間。海外の拠点が関わるなら UTC を併記 |
| 「再発しない」と言い切る結び | AWS、CF 2019 | 日本語の「再発防止に努めます」も中身がない。具体的な対策と残る弱さを書く（指針 15） |

一方、日本語に合うもの: なぜなぜ分析（トヨタ由来）、「運がよかったこと」（ヒヤリハット）、冒頭の要約に影響の範囲を表で示す書き方は、日本語の障害報告書の慣習（発生日時、復旧日時、影響範囲、原因、対応）とも重なる。足すべきなのは、「見つける」の種類、確からしさと寄与の区別、原因でなかったものの節、判断事項の型の 4 つ。
