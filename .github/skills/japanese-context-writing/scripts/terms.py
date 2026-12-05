#!/usr/bin/env python3
"""定着しているか迷う語を、辞書とコーパスで扱う。

決めた語は辞書に、調べた件数はキャッシュに貯める。モデルが読むのは、このスクリプトの出力だけにする。

使い方（<store> の既定はカレントの .japanese-writing。--store か環境変数 JAPANESE_WRITING_STORE で変える）:
  辞書の語を探す:      python -I terms.py check 文書.md
  迷う語の候補を拾う:  python -I terms.py extract 文書.md [--min 2]
  件数を調べる:        python -I terms.py count --genre tech 語1 語2 ...
  参照元を見る・決める: python -I terms.py sources [--genre tech] [--confirm tech] [--set tech=qiita,mslearn] [--reset tech]
  決めた語を足す:      python -I terms.py add 作業窓 --decision replace --prefer 作業時間 --genre tech --evidence "Qiita 9 対 3,479" --by 依頼者
  prh の辞書に書き出す: python -I terms.py export-prh prh.yml

ジャンルごとの参照元は、初めて使うときに利用者に確かめる（count は確かめていないジャンルでは止まる）。
件数は、語を含む記事・資料の数の目安で、判定ではない。
"""
import argparse
import collections
import datetime
import io
import json
import os
import re
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
import zipfile

sys.dont_write_bytecode = True

UA = "ja-wording-frequency-check/0.1 (phrase frequency lookup; low volume)"
TODAY = datetime.date.today().isoformat()

# ジャンルごとの既定の参照元。初めて使うときに利用者に確かめ、sources --set で変えられる。
GENRES = {
    "tech": ("技術文書・技術ブログ", ["qiita", "mslearn"]),
    "business": ("ビジネス文書・社内文書", ["bccwj:PB", "bccwj:PN", "bccwj:OW"]),
    "official": ("報告書・公的文書・規程", ["bccwj:OW", "bccwj:PN"]),
    "casual": ("ブログ・SNS・くだけた文章", ["bccwj:OY", "bccwj:OC"]),
    "literary": ("随筆・小説", ["bccwj:PB", "bccwj:LB"]),
    "general": ("ジャンルを決めない文章", ["bccwj", "wikipedia"]),
}
BCCWJ_REGISTERS = {
    "PB": "出版・書籍", "PM": "出版・雑誌", "PN": "出版・新聞", "LB": "図書館・書籍", "OW": "白書",
    "OT": "教科書", "OP": "広報紙", "OB": "ベストセラー", "OC": "Yahoo!知恵袋", "OY": "Yahoo!ブログ",
    "OV": "韻文", "OL": "法律", "OM": "国会会議録",
}
SOURCE_NOTES = {
    "wikipedia": "日本語版ウィキペディア（オンライン）。一般の語に向く。IT の運用の語は少ない",
    "qiita": "Qiita の記事（オンライン）。技術の語に向く。認証なしでは 1 時間に 60 回まで",
    "mslearn": "Microsoft Learn の日本語版（オンライン）。Microsoft 製品の語に向く。機械翻訳の資料も含む",
    "bccwj": "国語研の BCCWJ 長単位語彙表（初回だけダウンロードし、手元で引く）。一般の書き言葉に向く。IT の語は少ない",
}
BCCWJ_LICENSE = ("BCCWJ の語彙表は CC BY-NC-ND 3.0。配布元は「研究、教育目的であれば無償で自由に使える」としている。"
                 "商用の用途に使えるかは利用者が確かめる。データと索引はリポジトリに入れない（store の .gitignore で除く）。")
BCCWJ_URL = "https://repository.ninjal.ac.jp/record/3231/files/BCCWJ_frequencylist_luw2_ver1_1.zip"
DECISIONS = {"replace": "置き換える", "keep": "残す", "ask": "要確認"}

KANJI_KATA = r"[一-鿿ァ-ヺー々]"  # 漢字、カタカナ、長音、々。「・」は含めない
COMPOUND = re.compile(rf"{KANJI_KATA}{{3,10}}")
KANJI = re.compile(r"[\u4e00-\u9fff]")  # 候補は漢字を含む語だけ（カタカナだけの語は外来語の一語が多い）
NO_PHRASE = re.compile(rf"{KANJI_KATA}{{2,8}}の{KANJI_KATA}{{2,8}}")
PROTECT = re.compile(r"```.*?```|`[^`\n]*`|\]\([^)]*\)|<[^>\n]+>|https?://\S+", re.S)


class Stop(Exception):
    """利用者の確認が要るので止まる（終了コード 3）。"""


# ---- store --------------------------------------------------------------
class Store:
    def __init__(self, path):
        self.path = path

    def file(self, name):
        return os.path.join(self.path, name)

    def ensure(self):
        os.makedirs(self.path, exist_ok=True)
        gi = self.file(".gitignore")
        if not os.path.exists(gi):
            with open(gi, "w", encoding="utf-8") as f:
                f.write("# BCCWJ のデータと索引は、ライセンス（CC BY-NC-ND）のためリポジトリに入れない\nbccwj/\n")

    def read_tsv(self, name, header):
        p = self.file(name)
        if not os.path.exists(p):
            return []
        with open(p, encoding="utf-8") as f:
            lines = f.read().splitlines()
        return [dict(zip(header, l.split("\t"))) for l in lines[1:] if l.strip()]

    def write_tsv(self, name, header, rows):
        self.ensure()
        with open(self.file(name), "w", encoding="utf-8") as f:
            f.write("\t".join(header) + "\n")
            for r in rows:
                f.write("\t".join(str(r.get(h, "")).replace("\t", " ") for h in header) + "\n")

    def config(self):
        p = self.file("sources.json")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        return {"genres": {}}

    def save_config(self, cfg):
        self.ensure()
        with open(self.file("sources.json"), "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
            f.write("\n")


TERM_HEADER = ["語", "判断", "推奨", "ジャンル", "根拠", "決めた人", "日付"]
COUNT_HEADER = ["語", "参照元", "件数", "日付"]


# ---- 本文の走査 -----------------------------------------------------------
def body_lines(text):
    """コードやリンク先を空白にした本文を、行番号を保って返す。"""
    masked = PROTECT.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
    return masked.split("\n")


def cmd_check(st, a):
    terms = [t for t in st.read_tsv("terms.tsv", TERM_HEADER) if t["判断"] in ("replace", "ask")]
    if a.genre:
        terms = [t for t in terms if t["ジャンル"] in ("", a.genre)]
    text = open(a.file, encoding="utf-8-sig").read()
    hits = 0
    for n, line in enumerate(body_lines(text), 1):
        for t in terms:
            if t["語"] and t["語"] in line:
                hits += t["判断"] == "replace"
                print(f"{n}\t{t['語']}\t{DECISIONS[t['判断']]}\t{t['推奨']}\t{t['根拠']}")
    return 1 if hits else 0


def cmd_extract(st, a):
    known = {t["語"] for t in st.read_tsv("terms.tsv", TERM_HEADER)}
    body = "\n".join(body_lines(open(a.file, encoding="utf-8-sig").read()))
    counts = collections.Counter(m.group(0) for rx in (COMPOUND, NO_PHRASE) for m in rx.finditer(body))
    # 手元に BCCWJ の索引があれば、一般の書き言葉でよく使われる語を候補から外す
    db = st.file(os.path.join("bccwj", "luw2_v1_1.sqlite"))
    con = sqlite3.connect(db) if a.common and os.path.exists(db) and st.config().get("bccwj_license_acknowledged") else None
    shown = 0
    for w, n in counts.most_common():
        if n < a.min or not KANJI.search(w) or w in known or any(k and k in w for k in known):
            continue
        freq = con.execute("select coalesce(sum(total), 0) from w where lemma = ?", (w,)).fetchone()[0] if con else None
        if freq is not None and freq >= a.common:
            continue
        print(f"{n}\t{w}" + (f"\tBCCWJ {freq}" if freq is not None else ""))
        shown += 1
        if a.top and shown >= a.top:
            print(f"（先頭の {a.top} 語。続きは --top 0）", file=sys.stderr)
            break
    return 0


# ---- 参照元 ---------------------------------------------------------------
def genre_state(cfg, g):
    if g not in GENRES:
        raise SystemExit(f"知らないジャンル：{g}（使えるのは {', '.join(GENRES)}）")
    cur = cfg.get("genres", {}).get(g, {})
    return cur.get("sources", GENRES[g][1]), cur.get("confirmed")


def describe_sources(srcs):
    out = []
    for s in srcs:
        base, _, reg = s.partition(":")
        note = SOURCE_NOTES.get(base, "?")
        if reg:
            note += f"。レジスター：{BCCWJ_REGISTERS.get(reg, reg)}"
        out.append(f"  - {s}：{note}")
    return "\n".join(out)


def cmd_sources(st, a):
    cfg = st.config()
    changed = False
    for spec in a.set or []:
        g, _, srcs = spec.partition("=")
        genre_state(cfg, g)
        lst = [s.strip() for s in srcs.split(",") if s.strip()]
        check_source_names(lst)
        cfg.setdefault("genres", {})[g] = {"sources": lst, "confirmed": TODAY, "by": "利用者が選んだ"}
        if any(s.startswith("bccwj") for s in lst):
            cfg["bccwj_license_acknowledged"] = TODAY
        changed = True
    for g in a.confirm or []:
        srcs, _ = genre_state(cfg, g)
        cfg.setdefault("genres", {})[g] = {"sources": srcs, "confirmed": TODAY, "by": "既定を利用者が確かめた"}
        if any(s.startswith("bccwj") for s in srcs):
            cfg["bccwj_license_acknowledged"] = TODAY
        changed = True
    for g in a.reset or []:
        cfg.get("genres", {}).pop(g, None)
        changed = True
    if changed:
        st.save_config(cfg)
    for g in ([a.genre] if a.genre else GENRES):
        srcs, conf = genre_state(cfg, g)
        state = f"確かめ済み（{conf}）" if conf else "未確認（既定）"
        print(f"{g}：{GENRES[g][0]}　{state}\n{describe_sources(srcs)}")
    return 0


def check_source_names(srcs):
    for s in srcs:
        base, _, reg = s.partition(":")
        if base not in SOURCE_NOTES or (reg and (base != "bccwj" or reg not in BCCWJ_REGISTERS)):
            raise SystemExit(f"知らない参照元：{s}（使えるのは wikipedia、qiita、mslearn、bccwj、bccwj:<{'|'.join(BCCWJ_REGISTERS)}>）")


# ---- 件数 -----------------------------------------------------------------
def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.headers, r.read()


def q_wikipedia(w, st):
    q = urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": f'"{w}"',
                                "srinfo": "totalhits", "srlimit": "1", "format": "json"})
    return json.loads(_get("https://ja.wikipedia.org/w/api.php?" + q)[1])["query"]["searchinfo"]["totalhits"]


def q_qiita(w, st):
    h, _ = _get("https://qiita.com/api/v2/items?per_page=1&query=" + urllib.parse.quote(f'"{w}"'))
    return int(h.get("Total-Count"))


def q_mslearn(w, st):
    q = urllib.parse.urlencode({"search": f'"{w}"', "locale": "ja-jp", "$top": "1"})
    return json.loads(_get("https://learn.microsoft.com/api/search?" + q)[1]).get("count")


def bccwj_db(st):
    d = st.file("bccwj")
    db = os.path.join(d, "luw2_v1_1.sqlite")
    if os.path.exists(db):
        return sqlite3.connect(db)
    st.ensure()
    os.makedirs(d, exist_ok=True)
    zp = os.path.join(d, "luw2_v1_1.zip")
    if not os.path.exists(zp):
        print("BCCWJ の長単位語彙表（約 29 MB）を取得しています…", file=sys.stderr)
        _, data = _get(BCCWJ_URL)
        with open(zp, "wb") as f:
            f.write(data)
    print("手元の索引を作っています…", file=sys.stderr)
    con = sqlite3.connect(db + ".tmp")
    regs = list(BCCWJ_REGISTERS)
    con.execute("create table w(lemma text, total int, " + ", ".join(f"{r} int" for r in regs) + ")")
    z = zipfile.ZipFile(zp)
    name = next(i.filename for i in z.infolist() if i.filename.endswith(".tsv"))
    with z.open(name) as f:
        r = io.TextIOWrapper(f, encoding="utf-8")
        head = next(r).rstrip("\n").split("\t")
        ix = {h: i for i, h in enumerate(head)}
        def rows():
            for line in r:
                c = line.rstrip("\n").split("\t")
                yield [c[ix["lemma"]], int(c[ix["frequency"]] or 0)] + [int(c[ix[f"{g}_frequency"]] or 0) for g in regs]
        con.executemany(f"insert into w values({','.join('?' * (len(regs) + 2))})", rows())
    con.execute("create index i on w(lemma)")
    con.commit()
    con.close()
    os.replace(db + ".tmp", db)
    return sqlite3.connect(db)


def q_bccwj(w, st, reg=None):
    col = reg or "total"
    return bccwj_db(st).execute(f"select coalesce(sum({col}), 0) from w where lemma = ?", (w,)).fetchone()[0]


ONLINE = {"wikipedia": q_wikipedia, "qiita": q_qiita, "mslearn": q_mslearn}


def cmd_count(st, a):
    cfg = st.config()
    if a.sources:
        srcs = [s.strip() for s in a.sources.split(",") if s.strip()]
        check_source_names(srcs)
    else:
        if not a.genre:
            raise SystemExit("--genre か --sources を指定する")
        srcs, conf = genre_state(cfg, a.genre)
        if not conf:
            raise Stop(f"ジャンル「{a.genre}」（{GENRES[a.genre][0]}）の参照元を、まだ利用者に確かめていない。\n"
                       f"既定の参照元：\n{describe_sources(srcs)}\n"
                       + (BCCWJ_LICENSE + "\n" if any(s.startswith('bccwj') for s in srcs) else "")
                       + f"利用者に確かめてから、既定のままなら `sources --confirm {a.genre}`、"
                       f"変えるなら `sources --set {a.genre}=参照元,参照元` を実行する。")
    if any(s.startswith("bccwj") for s in srcs) and not cfg.get("bccwj_license_acknowledged"):
        raise Stop("BCCWJ を使う前に、利用条件を利用者に確かめる。\n" + BCCWJ_LICENSE
                   + "\n確かめたら、BCCWJ を含むジャンルを `sources --confirm` か `sources --set` で記録する。")
    cache = st.read_tsv("counts.tsv", COUNT_HEADER)
    cached = {(c["語"], c["参照元"]): c for c in cache}
    print("語\t" + "\t".join(srcs))
    for w in a.words:
        cells = []
        for s in srcs:
            hit = cached.get((w, s))
            if hit and not a.refresh:
                cells.append(f"{hit['件数']}")
                continue
            base, _, reg = s.partition(":")
            value = None
            for attempt in range(2):
                try:
                    value = q_bccwj(w, st, reg or None) if base == "bccwj" else ONLINE[base](w, st)
                    break
                except Exception as e:  # ネットワークの拒否、上限、形式の変化
                    if attempt == 1:
                        cells.append(f"取得できず（{type(e).__name__}）")
                    else:
                        time.sleep(a.wait * 3)
            if value is not None:
                cells.append(str(value))
                rec = {"語": w, "参照元": s, "件数": value, "日付": TODAY}
                cached[(w, s)] = rec
                if base != "bccwj":
                    time.sleep(a.wait)
        print(w + "\t" + "\t".join(cells), flush=True)
    st.write_tsv("counts.tsv", COUNT_HEADER, cached.values())
    print("件数は、語を含む記事・資料の数の目安。別の意味の用例や機械翻訳も含む。キャッシュは counts.tsv（--refresh で取り直す）。", file=sys.stderr)
    return 0


# ---- 辞書 -----------------------------------------------------------------
def cmd_add(st, a):
    rows = [t for t in st.read_tsv("terms.tsv", TERM_HEADER) if t["語"] != a.word]
    rows.append({"語": a.word, "判断": a.decision, "推奨": a.prefer or "", "ジャンル": a.genre or "",
                 "根拠": a.evidence or "", "決めた人": a.by or "", "日付": TODAY})
    rows.sort(key=lambda t: t["語"])
    st.write_tsv("terms.tsv", TERM_HEADER, rows)
    print(f"辞書に書いた：{a.word}（{DECISIONS[a.decision]}{'：' + a.prefer if a.prefer else ''}）")
    return 0


def cmd_export_prh(st, a):
    rows = [t for t in st.read_tsv("terms.tsv", TERM_HEADER) if t["判断"] == "replace" and t["推奨"]]
    def q(s):
        return json.dumps(s, ensure_ascii=False)
    out = ["version: 1", "rules:"]
    for t in rows:
        out += [f"  - expected: {q(t['推奨'])}", f"    pattern: {q(t['語'])}"]
        note = "、".join(x for x in (t["根拠"], t["決めた人"], t["日付"]) if x)
        if note:
            out.append(f"    prh: {q(note)}")
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    print(f"{len(rows)} 語を書き出した：{a.out}")
    return 0


def main(argv=None):
    if hasattr(__import__("signal"), "SIGPIPE"):
        import signal
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # head などにつないでも止まらない
    ap = argparse.ArgumentParser(description="定着しているか迷う語を、辞書とコーパスで扱う")
    ap.add_argument("--store", default=os.environ.get("JAPANESE_WRITING_STORE", ".japanese-writing"),
                    help="辞書、件数のキャッシュ、参照元の設定を置くフォルダー（既定 .japanese-writing）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check", help="辞書で「置き換える」「要確認」とした語を本文から探す")
    p.add_argument("file"); p.add_argument("--genre")
    p = sub.add_parser("extract", help="辞書にない、くり返し出る複合語と「〇〇の〇〇」を拾う")
    p.add_argument("file"); p.add_argument("--min", type=int, default=2)
    p.add_argument("--common", type=int, default=30, help="手元の BCCWJ でこの頻度以上の語を外す（0 で外さない）")
    p.add_argument("--top", type=int, default=50, help="挙げる語の数（既定 50。0 ですべて）")
    p = sub.add_parser("count", help="参照元で件数を調べる（キャッシュを先に見る）")
    p.add_argument("words", nargs="+"); p.add_argument("--genre"); p.add_argument("--sources")
    p.add_argument("--refresh", action="store_true"); p.add_argument("--wait", type=float, default=2.0)
    p = sub.add_parser("sources", help="ジャンルごとの参照元を見る・確かめる・変える")
    p.add_argument("--genre"); p.add_argument("--confirm", action="append")
    p.add_argument("--set", action="append", metavar="GENRE=SRC,SRC"); p.add_argument("--reset", action="append")
    p = sub.add_parser("add", help="決めた語を辞書に足す（同じ語は上書き）")
    p.add_argument("word"); p.add_argument("--decision", choices=list(DECISIONS), required=True)
    p.add_argument("--prefer"); p.add_argument("--genre"); p.add_argument("--evidence"); p.add_argument("--by")
    p = sub.add_parser("export-prh", help="「置き換える」語を prh（textlint）の辞書に書き出す")
    p.add_argument("out")
    a = ap.parse_args(argv)
    st = Store(a.store)
    fn = {"check": cmd_check, "extract": cmd_extract, "count": cmd_count, "sources": cmd_sources,
          "add": cmd_add, "export-prh": cmd_export_prh}[a.cmd]
    try:
        return fn(st, a)
    except Stop as e:
        print(str(e), file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
