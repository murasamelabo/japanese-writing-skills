#!/usr/bin/env python3
"""定着しているか迷う語を拾い、公開のコーパスでの件数を調べる。

使い方:
  候補を拾う:   python -I corpus_hits.py --extract 文書.md [--min 2]
  件数を調べる: python -I corpus_hits.py 語1 語2 ... [--source wikipedia,qiita,mslearn]

--extract は、コードのブロック、インラインのコード、リンク先を除いた本文から、
2 回以上出る漢字・カタカナの複合語と「〇〇の〇〇」を、多い順に挙げる。
形態素解析はしないので、候補は粗い。見慣れない語を人が選ぶための一覧として使う。

件数は、語を完全一致で含む記事・資料の数（各サービスの検索の結果）。
- wikipedia: 日本語版ウィキペディア。一般の語の比較に向く。IT の運用の語は少ない
- qiita:     Qiita の記事。技術の語に向く。認証なしでは 1 時間に 60 回まで
- mslearn:   Microsoft Learn の日本語版。Microsoft 製品の語に向く。機械翻訳の資料も含む
件数は目安で、判定ではない。別の意味の用例も数え、検索が語の隣接を保証しないこともある。
ネットワークに出られない環境では、件数の取得は失敗する（--extract は動く）。
"""
import argparse
import collections
import json
import re
import sys
import time
import urllib.parse
import urllib.request

sys.dont_write_bytecode = True

UA = "ja-wording-frequency-check/0.1 (phrase frequency lookup; low volume)"
KANJI_KATA = r"[\u4e00-\u9fff\u30a1-\u30fa\u30fc\u3005]"  # 漢字、カタカナ、長音、々。「・」は含めない
COMPOUND = re.compile(rf"{KANJI_KATA}{{3,10}}")
NO_PHRASE = re.compile(rf"{KANJI_KATA}{{2,8}}の{KANJI_KATA}{{2,8}}")
PROTECT = re.compile(r"```.*?```|`[^`\n]*`|\]\([^)]*\)|<[^>\n]+>|https?://\S+", re.S)


def extract(text, min_count):
    body = PROTECT.sub(" ", text)
    counts = collections.Counter()
    for m in COMPOUND.finditer(body):
        counts[m.group(0)] += 1
    for m in NO_PHRASE.finditer(body):
        counts[m.group(0)] += 1
    return [(w, n) for w, n in counts.most_common() if n >= min_count]


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.headers, json.load(r)


def wikipedia(phrase):
    q = urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": f'"{phrase}"',
                                "srinfo": "totalhits", "srlimit": "1", "format": "json"})
    _, j = _get("https://ja.wikipedia.org/w/api.php?" + q)
    return j["query"]["searchinfo"]["totalhits"]


def qiita(phrase):
    h, _ = _get("https://qiita.com/api/v2/items?per_page=1&query=" + urllib.parse.quote(f'"{phrase}"'))
    return int(h.get("Total-Count"))


def mslearn(phrase):
    q = urllib.parse.urlencode({"search": f'"{phrase}"', "locale": "ja-jp", "$top": "1"})
    _, j = _get("https://learn.microsoft.com/api/search?" + q)
    return j.get("count")


SOURCES = {"wikipedia": wikipedia, "qiita": qiita, "mslearn": mslearn}


def main(argv=None):
    ap = argparse.ArgumentParser(description="定着しているか迷う語を拾い、公開のコーパスでの件数を調べる")
    ap.add_argument("words", nargs="*", help="件数を調べる語")
    ap.add_argument("--extract", metavar="FILE", help="本文から、くり返し出る複合語と「〇〇の〇〇」を拾う")
    ap.add_argument("--min", type=int, default=2, help="--extract で挙げる最小の出現回数（既定 2）")
    ap.add_argument("--source", default="wikipedia,qiita,mslearn", help="件数を調べる先（カンマ区切り）")
    ap.add_argument("--wait", type=float, default=2.0, help="問い合わせの間隔（秒。既定 2）")
    a = ap.parse_args(argv)

    if a.extract:
        text = open(a.extract, encoding="utf-8-sig").read()
        for w, n in extract(text, a.min):
            print(f"{n}\t{w}")
        return 0
    if not a.words:
        ap.error("語を 1 つ以上渡すか、--extract を使う")
    sources = [s.strip() for s in a.source.split(",") if s.strip()]
    unknown = [s for s in sources if s not in SOURCES]
    if unknown:
        ap.error(f"知らない調べ先：{', '.join(unknown)}（使えるのは {', '.join(SOURCES)}）")
    print("語\t" + "\t".join(sources))
    for w in a.words:
        cells = []
        for s in sources:
            for attempt in range(2):
                try:
                    cells.append(str(SOURCES[s](w)))
                    break
                except Exception as e:  # ネットワークの拒否、上限、形式の変化
                    if attempt == 1:
                        cells.append(f"取得できず（{type(e).__name__}）")
                    else:
                        time.sleep(a.wait * 3)
            time.sleep(a.wait)
        print(w + "\t" + "\t".join(cells), flush=True)
    print("件数は、語を完全一致で含む記事・資料の数の目安。別の意味の用例や機械翻訳も含む。", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
