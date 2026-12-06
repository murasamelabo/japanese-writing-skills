# 語の辞書の見本

[scripts/terms.py](../scripts/terms.py) の辞書の見本です。既定値ではありません。スクリプトは見本を読まないので、使うときは利用者が取り込みます。

| ファイル | 中身 |
|---|---|
| [terms-how-ad-works.tsv](./terms-how-ad-works.tsv) | Active Directory の技術書（[murasamelabo/how-ad-works](https://github.com/murasamelabo/how-ad-works)）で、著者が 1 語ずつ決めた 65 語（2026-12-06 時点） |

この見本の判断は、Windows Server の画面と Microsoft Learn の日本語版の語に合わせたものが多く、ほかの分野の文書にはそのまま合わない語があります。例えば `外向き` を `送信` にしたのは Windows ファイアウォールの画面の語に合わせるためで、ネットワーク機器の文書には合いません。`SearchBase` や `MachineAccountQuota` のように、PowerShell の引数や属性の名前をそのまま使うと決めた語もあります。

## 取り込み方

1. 見本を読み、使う語を決める。列は、語、判断（`replace` 置き換える、`keep` 残す、`ask` 要確認）、推奨、ジャンル、根拠、決めた人、日付です。
2. 取り込む。登録済みの語は変えません。取り込んだ語は、履歴に「…から取り込み」と残ります。

   その文書だけに使う：

   ```text
   python -I <skill>/scripts/terms.py import <skill>/samples/terms-how-ad-works.tsv
   ```

   どの文書にも使う（共通の辞書に入れる）：

   ```text
   python -I <skill>/scripts/terms.py --shared <共通のフォルダー> import <skill>/samples/terms-how-ad-works.tsv --scope shared
   ```

3. 合わない語は `remove` で消すか、`update` で変える。共通の辞書の語を 1 つの文書でだけ変えるなら、その文書のリポジトリで `add` を使って上書きします。

## 共通の辞書の置き場所

共通の辞書（どの文書にも当てる語、件数のキャッシュ、参照元の設定、BCCWJ のデータ）の置き場所は、利用者が決めます。`--shared` か環境変数 `JAPANESE_WRITING_SHARED` で指定し、指定しなければ、すべてを文書のリポジトリの `.japanese-writing/` に置きます。

- 手元の PC で書くなら、ホームの下のフォルダー（例：`~/.japanese-writing`）で足ります。
- セッションが終わると消える環境（クラウドのコンテナーなど）で書くなら、非公開のリポジトリを作ってクローンし、そのフォルダーを指定します。BCCWJ のデータは、フォルダーの `.gitignore` でリポジトリから除かれます（ライセンスが CC BY-NC-ND のため）。
