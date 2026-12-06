#!/usr/bin/env python3
"""定着しているか迷う語を、辞書とコーパスで扱う。

決めた語は辞書に、調べた件数はキャッシュに貯める。モデルが読むのは、このスクリプトの出力だけにする。

置き場所は 2 層ある。
  プロジェクト: カレントの .japanese-writing（--store か環境変数 JAPANESE_WRITING_STORE で変える）。
                そのプロジェクトだけの語を置き、文書と一緒にリポジトリに入れる。
  共通:         利用者が決めたフォルダー（--shared か環境変数 JAPANESE_WRITING_SHARED）。どの文書にも当てる語、
                件数のキャッシュ、参照元の設定、BCCWJ を置く。指定しなければ使わず、すべてをプロジェクトに置く。
  同じ語が両方にあれば、プロジェクトの判断を使う。

使い方:
  辞書の語を探す:      python -I terms.py check 文書.md
  迷う語の候補を拾う:  python -I terms.py extract 文書.md [--min 2]
  件数を調べる:        python -I terms.py count --genre tech 語1 語2 ...
  元の語と候補を比べる: python -I terms.py compare --genre tech 符号化 エンコード [--record]、まとめて比べるなら compare --pairs 組.tsv（差がはっきりしていれば直してよい。
                        --record で、直す語は「コーパス」が決めた語として、決まらない語は「要確認」として辞書に書く）
  参照元を見る・決める: python -I terms.py sources [--genre tech] [--confirm tech] [--set tech=qiita,mslearn] [--reset tech]
  決めた語を足す:      python -I terms.py add 作業窓 --decision replace --prefer 作業時間 --genre tech --evidence "Qiita 9 対 3,479" --by 依頼者 [--scope shared]
  登録済みの語を変える: python -I terms.py update 作業窓 --prefer メンテナンス期間 --by 依頼者 --reason "…"（変えたい項目だけ）
  語を消す:            python -I terms.py remove 作業窓 --by 依頼者 --reason "…"
  共通の辞書へ移す:    python -I terms.py promote 作業窓 ...
  ほかの辞書を取り込む: python -I terms.py import 見本の terms.tsv [--scope shared]（登録済みの語は飛ばす。counts.tsv も取り込める）
  一覧と履歴:          python -I terms.py list [--genre tech] [--decision replace] [--scope shared] ／ list --history 作業窓
  次に聞く語:          python -I terms.py pending 文書.md ...（要確認の語を出現の多い順に 1 語。--limit で増やす）
  コーパスで直した語:  python -I terms.py pending --unconfirmed 文書.md ...（依頼者がまだ確かめていない語をすべて出す）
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
BY_CORPUS = "コーパス"  # 件数だけで決めた語の「決めた人」。依頼者が確かめるまでは未確認として扱う
CLEAR_RATIO = 5  # 差がはっきりしている：すべての参照元で、候補がほかの語のこの倍数以上
CLEAR_MIN = 50   # かつ、すべての参照元で、候補の件数がこの数以上

KANJI_KATA = r"[一-鿿ァ-ヺー々]"  # 漢字、カタカナ、長音、々。「・」は含めない
COMPOUND = re.compile(rf"{KANJI_KATA}{{3,10}}")
KANJI = re.compile(r"[\u4e00-\u9fff]")  # 候補は漢字を含む語だけ（カタカナだけの語は外来語の一語が多い）
NO_PHRASE = re.compile(rf"{KANJI_KATA}{{2,8}}の{KANJI_KATA}{{2,8}}")
PROTECT = re.compile(r"```.*?```|`[^`\n]*`|\]\([^)]*\)|<[^>\n]+>|https?://\S+", re.S)


class Stop(Exception):
    """利用者の確認が要るので止まる（終了コード 3）。"""


# ---- store --------------------------------------------------------------
class Store:
    def __init__(self, path, label="プロジェクト"):
        self.path = path
        self.label = label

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
BCCWJ_DB = os.path.join("bccwj", "luw2_v1_1.sqlite")


class Layers:
    """プロジェクトの store と、利用者ごとの共通の store を重ねて扱う。同じ語はプロジェクトが優先。"""

    def __init__(self, project, shared=None):
        self.project = project
        self.shared = shared
        self.home = shared or project  # 件数のキャッシュ、BCCWJ、参照元の設定の書き先

    def layers(self):
        return [s for s in (self.shared, self.project) if s]  # 後ろほど優先

    def layer(self, scope):
        if scope == "shared":
            if not self.shared:
                raise SystemExit("共通の辞書の場所が決まっていない。--shared か環境変数 JAPANESE_WRITING_SHARED で指定する。")
            return self.shared
        return self.project

    def other(self, s):
        return self.shared if s is self.project else self.project

    def where(self, s):
        """共通の辞書を使っているときだけ、どちらの層かを添える。"""
        return f"（{s.label}）" if self.shared else ""

    def terms(self):
        merged = {}
        for s in self.layers():
            for t in s.read_tsv("terms.tsv", TERM_HEADER):
                t["出所"] = s.label
                merged[t["語"]] = t
        return merged

    def config(self):
        cfg = {"genres": {}}
        for s in self.layers():
            c = s.config()
            cfg["genres"].update(c.get("genres", {}))
            if c.get("bccwj_license_acknowledged"):
                cfg["bccwj_license_acknowledged"] = c["bccwj_license_acknowledged"]
        return cfg

    def counts(self):
        cached = {}
        for s in self.layers():
            for c in s.read_tsv("counts.tsv", COUNT_HEADER):
                k = (c["語"], c["参照元"])
                if k not in cached or c["日付"] >= cached[k]["日付"]:
                    cached[k] = c
        return cached

    def save_counts(self, cached):
        self.home.write_tsv("counts.tsv", COUNT_HEADER, cached.values())

    def bccwj_store(self):
        for s in (self.shared, self.project):
            if s and os.path.exists(s.file(BCCWJ_DB)):
                return s
        return self.home


# ---- 本文の走査 -----------------------------------------------------------
def body_lines(text):
    """コードやリンク先を空白にした本文を、行番号を保って返す。"""
    masked = PROTECT.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
    return masked.split("\n")


def cmd_check(st, a):
    terms = [t for t in st.terms().values() if t["判断"] in ("replace", "ask")]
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
    known = set(st.terms())
    body = "\n".join(body_lines(open(a.file, encoding="utf-8-sig").read()))
    counts = collections.Counter(m.group(0) for rx in (COMPOUND, NO_PHRASE) for m in rx.finditer(body))
    # 手元に BCCWJ の索引があれば、一般の書き言葉でよく使われる語を候補から外す
    db = st.bccwj_store().file(BCCWJ_DB)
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
    target = st.layer(a.scope) if a.scope else st.home  # 参照元は利用者の好みなので、既定は共通に書く
    cfg = target.config()
    cfg.setdefault("genres", {})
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
        srcs, _ = genre_state(st.config(), g)
        cfg.setdefault("genres", {})[g] = {"sources": srcs, "confirmed": TODAY, "by": "既定を利用者が確かめた"}
        if any(s.startswith("bccwj") for s in srcs):
            cfg["bccwj_license_acknowledged"] = TODAY
        changed = True
    for g in a.reset or []:
        cfg.get("genres", {}).pop(g, None)
        changed = True
    if changed:
        target.save_config(cfg)
    merged = st.config()
    for g in ([a.genre] if a.genre else GENRES):
        srcs, conf = genre_state(merged, g)
        state = f"確かめ済み（{conf}）" if conf else "未確認（既定）"
        if conf and st.shared:
            state += "、" + ("プロジェクト" if g in st.project.config().get("genres", {}) else "共通") + "の設定"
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


def bccwj_db(layers):
    st = layers.bccwj_store()
    d = st.file("bccwj")
    db = st.file(BCCWJ_DB)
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


def resolve_sources(st, a):
    """--sources か --genre から参照元を決める。確かめていないジャンルと BCCWJ の利用条件では止まる。"""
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
    return srcs


def fetch_counts(st, words, srcs, refresh=False, wait=2.0, show=None):
    """語と参照元ごとの件数（取れなければ「取得できず（…）」の文字列）。キャッシュを先に見る。"""
    cached = st.counts()
    out = {}
    for w in words:
        for s in srcs:
            hit = cached.get((w, s))
            if hit and not refresh:
                out[(w, s)] = int(hit["件数"])
                continue
            base, _, reg = s.partition(":")
            for attempt in range(2):
                try:
                    value = q_bccwj(w, st, reg or None) if base == "bccwj" else ONLINE[base](w, st)
                    out[(w, s)] = int(value)
                    cached[(w, s)] = {"語": w, "参照元": s, "件数": value, "日付": TODAY}
                    if base != "bccwj":
                        time.sleep(wait)
                    break
                except Exception as e:  # ネットワークの拒否、上限、形式の変化
                    if attempt == 1:
                        out[(w, s)] = f"取得できず（{type(e).__name__}）"
                    else:
                        time.sleep(wait * 3)
        if show:
            show(w, [out[(w, s)] for s in srcs])
    st.save_counts(cached)
    return out


def count_note(st):
    print("件数は、語を含む記事・資料の数の目安。別の意味の用例や機械翻訳も含む。"
          f"キャッシュは {st.home.file('counts.tsv')}（--refresh で取り直す）。", file=sys.stderr)


def cmd_count(st, a):
    srcs = resolve_sources(st, a)
    print("語\t" + "\t".join(srcs))
    fetch_counts(st, a.words, srcs, a.refresh, a.wait,
                 show=lambda w, cells: print(w + "\t" + "\t".join(str(c) for c in cells), flush=True))
    count_note(st)
    return 0


SOURCE_LABELS = {"qiita": "Qiita", "mslearn": "Microsoft Learn", "wikipedia": "ウィキペディア", "bccwj": "BCCWJ"}


def evidence_text(word, cand, srcs, res):
    """「Qiita 2,177 対 15,652、Microsoft Learn 140 対 24,534（エンコード）」の形。"""
    def f(v):
        return f"{v:,}" if isinstance(v, int) else "取得できず"
    parts = []
    for s in srcs:
        base, _, reg = s.partition(":")
        label = SOURCE_LABELS.get(base, base) + (f"（{BCCWJ_REGISTERS.get(reg, reg)}）" if reg else "")
        parts.append(f"{label} {f(res[(word, s)])} 対 {f(res[(cand, s)])}")
    return "、".join(parts) + f"（{cand}）"


def judge(word, candidates, srcs, res):
    """件数だけで直してよい候補（なければ None）と、決まらない理由、いちばん多い候補、根拠の文を返す。"""
    words = [word] + candidates
    winner, reasons = None, []
    for c in candidates:
        others = [w for w in words if w != c]
        why = []
        for s in srcs:
            v = res[(c, s)]
            if not isinstance(v, int) or any(not isinstance(res[(o, s)], int) for o in others):
                why.append(f"{s} の件数を取れなかった")
            elif v < CLEAR_MIN:
                why.append(f"{s} で {c} が {CLEAR_MIN} 件未満")
            elif any(v < CLEAR_RATIO * max(res[(o, s)], 1) for o in others):
                why.append(f"{s} で {c} がほかの語の {CLEAR_RATIO} 倍未満")
        if why:
            reasons.append("、".join(why))
        else:
            winner = c
    best = winner or max(candidates, key=lambda c: sum(res[(c, s)] for s in srcs if isinstance(res[(c, s)], int)))
    return winner, reasons, best, evidence_text(word, best, srcs, res)


def record_judgment(st, a, word, winner, best, evidence):
    s = st.layer(a.scope or "project")
    terms = load_terms(s)
    if word in terms:
        print(f"辞書に登録済みのため書かなかった{st.where(s)}：{show(terms[word])}。変えるなら update を使う。", file=sys.stderr)
        return
    terms[word] = {"語": word, "判断": "replace" if winner else "ask", "推奨": best,
                   "ジャンル": a.genre or "", "根拠": evidence,
                   "決めた人": BY_CORPUS if winner else "", "日付": TODAY}
    save_terms(s, terms)
    log_change(s, "add", word, show(terms[word]), BY_CORPUS if winner else "", evidence)
    print(f"辞書に書いた{st.where(s)}：{show(terms[word])}")


def read_pairs(path):
    """1 行に「元の語<TAB>候補<TAB>候補…」。空の行と # で始まる行は飛ばす。"""
    pairs = []
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            cols = [c.strip() for c in line.rstrip("\n").split("\t") if c.strip()]
            if cols and not cols[0].startswith("#"):
                if len(cols) < 2:
                    raise SystemExit(f"候補のない行：{line.strip()}（元の語<TAB>候補 の形で書く）")
                pairs.append((cols[0], cols[1:]))
    return pairs


def cmd_compare(st, a):
    """元の語と候補の件数を比べ、件数だけで直してよいかを判定する。--pairs なら、組をまとめて 1 回で判定する。"""
    if a.pairs:
        if a.word:
            raise SystemExit("--pairs を使うときは、語を引数に書かない")
        pairs = read_pairs(a.pairs)
    elif a.word and a.candidates:
        pairs = [(a.word, a.candidates)]
    else:
        raise SystemExit("元の語と候補を書くか、--pairs で組のファイルを渡す")
    srcs = resolve_sources(st, a)
    words = list(dict.fromkeys(w for word, cands in pairs for w in [word] + cands))
    single = not a.pairs
    if single:
        print("語\t" + "\t".join(srcs))
    res = fetch_counts(st, words, srcs, a.refresh, a.wait,
                       show=(lambda w, cells: print(w + "\t" + "\t".join(str(c) for c in cells), flush=True)) if single else None)
    count_note(st)
    undecided = 0
    if not single:
        print("元の語\t判定\t候補\t根拠")
    for word, cands in pairs:
        winner, reasons, best, evidence = judge(word, cands, srcs, res)
        undecided += winner is None
        if single:
            if winner:
                print(f"判定：差がはっきりしている → {winner}（すべての参照元で、ほかの語の {CLEAR_RATIO} 倍以上、{CLEAR_MIN} 件以上）。"
                      "書き手が直してよい。直した語は、依頼者があとで確かめる（`pending --unconfirmed`）。")
            else:
                print(f"判定：決まらない（{'／'.join(reasons)}）。直さずに、要確認として依頼者に確かめる"
                      "（書き手がサブエージェントなら、呼び出し側に返す）。")
            print(f"根拠：{evidence}")
        else:
            print(f"{word}\t{'直してよい' if winner else '決まらない'}\t{best}\t{evidence}")
        if a.record:
            record_judgment(st, a, word, winner, best, evidence)
    if not single:
        print(f"直してよい {len(pairs) - undecided} 組、決まらない {undecided} 組。直してよい語だけを直し、"
              "決まらない語は直さずに依頼者に確かめる（書き手がサブエージェントなら、呼び出し側に返す）。", file=sys.stderr)
    return 1 if undecided else 0


# ---- 辞書 -----------------------------------------------------------------
HISTORY_HEADER = ["日時", "操作", "語", "変更", "変えた人", "理由"]
FIELD_OPTS = {"decision": "判断", "prefer": "推奨", "genre": "ジャンル", "evidence": "根拠"}


def show(t):
    return f"{t['語']}（{DECISIONS.get(t['判断'], t['判断'])}{'：' + t['推奨'] if t['推奨'] else ''}）"


def log_changes(s, entries):
    """entries は (操作, 語, 変更, 変えた人, 理由) の並び。"""
    rows = s.read_tsv("terms-history.tsv", HISTORY_HEADER)
    now = datetime.datetime.now().isoformat(timespec="seconds")
    for op, word, change, by, reason in entries:
        rows.append({"日時": now, "操作": op, "語": word, "変更": change, "変えた人": by or "", "理由": reason or ""})
    s.write_tsv("terms-history.tsv", HISTORY_HEADER, rows)


def log_change(s, op, word, change, by, reason):
    log_changes(s, [(op, word, change, by, reason)])


def load_terms(s):
    return {t["語"]: t for t in s.read_tsv("terms.tsv", TERM_HEADER)}


def save_terms(s, terms):
    s.write_tsv("terms.tsv", TERM_HEADER, sorted(terms.values(), key=lambda t: t["語"]))


def find_layer(st, word, scope):
    """語のある層。--scope がなければ、プロジェクト、共通の順に探す。どちらにもなければプロジェクト。"""
    if scope:
        return st.layer(scope)
    for s in (st.project, st.shared):
        if s and word in load_terms(s):
            return s
    return st.project


def not_in_layer(st, s, word):
    """指定した層にない語について、もう一方の層にあれば、その扱い方を添えて止める。"""
    o = st.other(s)
    if o and word in load_terms(o):
        hint = ("このプロジェクトだけ変えるなら `add --scope project` で上書きする。共通を変えるなら `--scope shared` を付ける。"
                if o is st.shared else "プロジェクトの語を変えるなら `--scope project` を付ける。")
        print(f"{s.label}の辞書にない語：{word}（{o.label}の辞書にある：{show(load_terms(o)[word])}）。{hint}", file=sys.stderr)
    else:
        print(f"辞書にない語：{word}。新しく足すなら add を使う。", file=sys.stderr)
    return 2


def cmd_add(st, a):
    s = st.layer(a.scope or "project")
    terms = load_terms(s)
    if a.word in terms:
        print(f"すでに登録済み{st.where(s)}：{show(terms[a.word])}。変えるなら update、消すなら remove を使う。", file=sys.stderr)
        return 2
    terms[a.word] = {"語": a.word, "判断": a.decision, "推奨": a.prefer or "", "ジャンル": a.genre or "",
                     "根拠": a.evidence or "", "決めた人": a.by or "", "日付": TODAY}
    save_terms(s, terms)
    log_change(s, "add", a.word, show(terms[a.word]), a.by, a.evidence)
    print(f"辞書に書いた{st.where(s)}：{show(terms[a.word])}")
    o = st.other(s)
    if o and a.word in load_terms(o):
        first = "こちら" if s is st.project else "そちら"
        print(f"{o.label}の辞書にもある：{show(load_terms(o)[a.word])}。このプロジェクトでは{first}の判断を使う。", file=sys.stderr)
    return 0


def cmd_update(st, a):
    s = find_layer(st, a.word, a.scope)
    terms = load_terms(s)
    t = terms.get(a.word)
    if not t:
        return not_in_layer(st, s, a.word)
    changes = []
    for opt, col in FIELD_OPTS.items():
        v = getattr(a, opt)
        if v is not None and v != t[col]:
            changes.append(f"{col}：{DECISIONS.get(t[col], t[col]) or '（なし）'} → {DECISIONS.get(v, v) or '（なし）'}")
            t[col] = v
    if a.by is not None and a.by != t["決めた人"]:  # 件数で直した語を依頼者が確かめた、など
        changes.append(f"決めた人：{t['決めた人'] or '（なし）'} → {a.by or '（なし）'}")
    if a.rename and a.rename != a.word:
        if a.rename in terms:
            print(f"変えた先の語がすでに登録済み{st.where(s)}：{show(terms[a.rename])}", file=sys.stderr)
            return 2
        changes.append(f"語：{a.word} → {a.rename}")
        del terms[a.word]
        t["語"] = a.rename
        terms[a.rename] = t
    if not changes:
        print(f"変える項目がない：{show(t)}")
        return 0
    if t["判断"] == "replace" and not t["推奨"]:
        print("「置き換える」には推奨の語が要る（--prefer）。", file=sys.stderr)
        return 2
    if a.by is not None:
        t["決めた人"] = a.by
    t["日付"] = TODAY
    save_terms(s, terms)
    log_change(s, "update", a.word, "、".join(changes), a.by, a.reason)
    print(f"変えた{st.where(s)}：{show(t)}（{'、'.join(changes)}）")
    return 0


def cmd_remove(st, a):
    s = find_layer(st, a.word, a.scope)
    terms = load_terms(s)
    t = terms.pop(a.word, None)
    if not t:
        return not_in_layer(st, s, a.word)
    save_terms(s, terms)
    log_change(s, "remove", a.word, show(t), a.by, a.reason)
    print(f"消した{st.where(s)}：{show(t)}（履歴は terms-history.tsv に残る）")
    o = st.other(s)
    if o and a.word in load_terms(o):
        print(f"{o.label}の辞書には残っている：{show(load_terms(o)[a.word])}", file=sys.stderr)
    return 0


def cmd_promote(st, a):
    """プロジェクトの語を、共通の辞書へ移す（どの文書にも当てると利用者が決めたとき）。"""
    shared = st.layer("shared")
    proj, common = load_terms(st.project), load_terms(shared)
    moved, rc = [], 0
    for w in a.words:
        if w not in proj:
            print(f"プロジェクトの辞書にない語：{w}", file=sys.stderr)
            rc = 2
        elif w in common:
            print(f"共通の辞書にもある：{show(common[w])}。共通を変えるなら `update {w} --scope shared` を使う。", file=sys.stderr)
            rc = 2
        else:
            common[w] = proj.pop(w)
            moved.append(w)
    if moved:
        save_terms(shared, common)
        save_terms(st.project, proj)
        log_changes(shared, [("promote", w, show(common[w]) + "（プロジェクトから）", a.by, a.reason) for w in moved])
        log_changes(st.project, [("promote", w, show(common[w]) + "（共通へ）", a.by, a.reason) for w in moved])
        print("共通の辞書へ移した：" + "、".join(show(common[w]) for w in moved))
    return rc


def cmd_import(st, a):
    """ほかの辞書（見本、別のプロジェクト）や件数のキャッシュを取り込む。登録済みの語は変えない。"""
    with open(a.file, encoding="utf-8-sig") as f:
        lines = [l for l in f.read().splitlines() if l.strip()]
    head = lines[0].split("\t") if lines else []
    rows = [dict(zip(head, l.split("\t"))) for l in lines[1:]]
    name = os.path.basename(a.file)
    if head == COUNT_HEADER:
        cached, n = st.counts(), 0
        for c in rows:
            k = (c["語"], c["参照元"])
            if k not in cached or c["日付"] > cached[k]["日付"]:
                cached[k] = c
                n += 1
        st.save_counts(cached)
        print(f"件数を {n} 件取り込んだ：{st.home.file('counts.tsv')}（同じ語と参照元は、日付の新しいほうを残す）")
        return 0
    if head != TERM_HEADER:
        raise SystemExit("辞書（terms.tsv）か件数（counts.tsv）の形のファイルを渡す（1 行目が見出し）。")
    s = st.layer(a.scope or "project")
    terms = load_terms(s)
    added, skipped = [], []
    for t in rows:
        t = {h: t.get(h, "") for h in TERM_HEADER}
        if t["判断"] not in DECISIONS or (t["判断"] == "replace" and not t["推奨"]):
            skipped.append(t["語"] + "（判断が読めない）")
        elif t["語"] in terms:
            skipped.append(t["語"])
        else:
            terms[t["語"]] = t
            added.append(t["語"])
    if added:
        save_terms(s, terms)
        log_changes(s, [("import", w, show(terms[w]), a.by, f"{name} から取り込み") for w in added])
    print(f"取り込んだ{st.where(s)}：{len(added)} 語（{name} から）")
    if skipped:
        print(f"飛ばした：{len(skipped)} 語（{'、'.join(skipped[:10])}{'…' if len(skipped) > 10 else ''}）。"
              "登録済みの語は変えていない。変えるなら update を使う。")
    return 0


def cmd_pending(st, a):
    """「要確認」の語を、文書での出現の多い順に、1 語ずつ聞ける形で出す。"""
    if a.unconfirmed:
        return pending_unconfirmed(st, a)
    if a.limit is None:
        a.limit = 1
    asks = [t for t in st.terms().values() if t["判断"] == "ask"]
    if a.genre:
        asks = [t for t in asks if t["ジャンル"] in ("", a.genre)]
    docs = [(f, body_lines(open(f, encoding="utf-8-sig").read())) for f in a.files]
    found = []
    for t in asks:
        n, where, example = 0, [], ""
        for f, lines in docs:
            c = sum(l.count(t["語"]) for l in lines)
            if c:
                n += c
                where.append(os.path.basename(f))
                if not example:
                    l = next(l for l in lines if t["語"] in l)
                    i = l.find(t["語"])
                    example = "…" + l[max(0, i - 30): i + len(t["語"]) + 30].strip() + "…"
        if n or not docs:
            found.append((n, t, where, example))
    found.sort(key=lambda x: -x[0])
    rest = len(found) - (a.limit or len(found))
    for n, t, where, example in found[: a.limit or None]:
        print(f"語：{t['語']}")
        if docs:
            shown = "、".join(where[:8]) + ("…" if len(where) > 8 else "")
            print(f"出現：{n} 回、{len(where)} 文書（{shown}）")
            print(f"例：{example}")
        print(f"候補：{t['推奨'] or '（なし）'}")
        print(f"根拠：{t['根拠'] or '（なし）'}")
        if st.shared:
            print(f"辞書：{t['出所']}")
        print("")
    if rest > 0:
        print(f"（ほかに {rest} 語。続きは --limit を増やすか、答えを update で記録してから、もう一度実行する）")
    if not found:
        print("「要確認」の語はない。")
    return 0


def pending_unconfirmed(st, a):
    """コーパスの件数だけで直した語のうち、依頼者がまだ確かめていない語を出す（あとで「このままでよいか」を聞くため）。"""
    rows = [t for t in st.terms().values() if t["判断"] == "replace" and t["決めた人"] == BY_CORPUS]
    docs = [body_lines(open(f, encoding="utf-8-sig").read()) for f in a.files]
    def uses(t):  # 直した後の語の出現。直し残し（元の語）も数える
        return (sum(l.count(t["推奨"]) for d in docs for l in d) if t["推奨"] else 0,
                sum(l.count(t["語"]) for d in docs for l in d))
    rows.sort(key=lambda t: (-uses(t)[0], t["語"]))
    for t in rows[: a.limit or None]:
        new, old = uses(t)
        print(f"語：{t['語']} → {t['推奨']}（件数で直した。依頼者は未確認）")
        if docs:
            print(f"出現：直した後の語 {new} 回" + (f"、直していない元の語 {old} 回" if old else ""))
        print(f"根拠：{t['根拠'] or '（なし）'}")
        if st.shared:
            print(f"辞書：{t['出所']}")
        print("")
    if rows:
        print("このままでよい語は `update 語 --by 依頼者 --reason \"件数で直した語を確かめた\"`、"
              "戻す語は `update 語 --decision keep --by 依頼者`（別の語にするなら --prefer）で記録し、本文も直す。")
    else:
        print("件数で直した未確認の語はない。")
    return 0


def cmd_list(st, a):
    if a.history:
        for s in st.layers():
            for h in s.read_tsv("terms-history.tsv", HISTORY_HEADER):
                if h["語"] == a.history or h["変更"].find(f"→ {a.history}") >= 0:
                    print("\t".join([h[c] for c in HISTORY_HEADER] + ([s.label] if st.shared else [])))
        return 0
    rows = list(st.terms().values()) if not a.scope else [dict(t, 出所=st.layer(a.scope).label) for t in load_terms(st.layer(a.scope)).values()]
    if a.genre:
        rows = [t for t in rows if t["ジャンル"] in ("", a.genre)]
    if a.decision:
        rows = [t for t in rows if t["判断"] == a.decision]
    for t in sorted(rows, key=lambda t: t["語"]):
        cols = [t["語"], DECISIONS.get(t["判断"], t["判断"]), t["推奨"], t["ジャンル"], t["根拠"], t["決めた人"], t["日付"]]
        print("\t".join(cols + ([t["出所"]] if st.shared else [])))
    return 0


def cmd_export_prh(st, a):
    rows = [t for t in sorted(st.terms().values(), key=lambda t: t["語"]) if t["判断"] == "replace" and t["推奨"]]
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
                    help="プロジェクトの辞書を置くフォルダー（既定 .japanese-writing）")
    ap.add_argument("--shared", default=os.environ.get("JAPANESE_WRITING_SHARED") or None,
                    help="共通の辞書、件数のキャッシュ、参照元の設定、BCCWJ を置くフォルダー（環境変数 JAPANESE_WRITING_SHARED）。"
                         "指定しなければ、すべてをプロジェクトに置く")
    scope = dict(choices=["project", "shared"], help="project（プロジェクトの辞書）か shared（共通の辞書）")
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
    p = sub.add_parser("compare", help="元の語と候補の件数を比べ、件数だけで直してよいかを判定する（決まらなければ終了コード 1）")
    p.add_argument("word", nargs="?", help="文書の元の語"); p.add_argument("candidates", nargs="*", help="置き換える候補")
    p.add_argument("--pairs", metavar="FILE", help="1 行に「元の語<TAB>候補<TAB>候補…」を並べたファイル。組をまとめて 1 回で判定する")
    p.add_argument("--genre"); p.add_argument("--sources")
    p.add_argument("--refresh", action="store_true"); p.add_argument("--wait", type=float, default=2.0)
    p.add_argument("--record", action="store_true",
                   help="判定を辞書に書く（直す語は決めた人「コーパス」、決まらない語は「要確認」）。登録済みの語は変えない")
    p.add_argument("--scope", **dict(scope, help="--record で書く層（既定 project）"))
    p = sub.add_parser("sources", help="ジャンルごとの参照元を見る・確かめる・変える")
    p.add_argument("--genre"); p.add_argument("--confirm", action="append")
    p.add_argument("--set", action="append", metavar="GENRE=SRC,SRC"); p.add_argument("--reset", action="append")
    p.add_argument("--scope", **dict(scope, help="記録する層（既定は、共通の辞書があれば共通）"))
    p = sub.add_parser("add", help="決めた語を辞書に足す（登録済みの語は update で変える）")
    p.add_argument("word"); p.add_argument("--decision", choices=list(DECISIONS), required=True)
    p.add_argument("--prefer"); p.add_argument("--genre"); p.add_argument("--evidence"); p.add_argument("--by")
    p.add_argument("--scope", **dict(scope, help="足す層（既定 project）"))
    p = sub.add_parser("update", help="登録済みの語の、指定した項目だけを変える（変更は履歴に残る）")
    p.add_argument("word"); p.add_argument("--decision", choices=list(DECISIONS)); p.add_argument("--prefer")
    p.add_argument("--genre"); p.add_argument("--evidence"); p.add_argument("--rename", help="語そのものを変える")
    p.add_argument("--by", help="変えた人"); p.add_argument("--reason", help="変えた理由")
    p.add_argument("--scope", **dict(scope, help="変える層（既定は、語のある層。両方にあればプロジェクト）"))
    p = sub.add_parser("remove", help="登録済みの語を辞書から消す（履歴は残る）")
    p.add_argument("word"); p.add_argument("--by"); p.add_argument("--reason")
    p.add_argument("--scope", **dict(scope, help="消す層（既定は、語のある層。両方にあればプロジェクト）"))
    p = sub.add_parser("promote", help="プロジェクトの語を共通の辞書へ移す（どの文書にも当てるとき）")
    p.add_argument("words", nargs="+"); p.add_argument("--by"); p.add_argument("--reason")
    p = sub.add_parser("import", help="ほかの辞書（見本など）や件数のキャッシュを取り込む。登録済みの語は変えない")
    p.add_argument("file"); p.add_argument("--by")
    p.add_argument("--scope", **dict(scope, help="語を取り込む層（既定 project。件数は共通があれば共通）"))
    p = sub.add_parser("pending", help="「要確認」の語を、文書での出現の多い順に 1 語ずつ出す（利用者に聞くため）")
    p.add_argument("files", nargs="*"); p.add_argument("--genre")
    p.add_argument("--limit", type=int, default=None, help="出す語の数（既定：要確認は 1、--unconfirmed はすべて）")
    p.add_argument("--unconfirmed", action="store_true",
                   help="件数だけで直した語（決めた人「コーパス」）のうち、依頼者がまだ確かめていない語を出す")
    p = sub.add_parser("list", help="辞書の語を一覧にする。--history 語 で、その語の変更の履歴を出す")
    p.add_argument("--genre"); p.add_argument("--decision", choices=list(DECISIONS)); p.add_argument("--history", metavar="語")
    p.add_argument("--scope", **dict(scope, help="その層の語だけを出す（既定は 2 層を重ねた結果）"))
    p = sub.add_parser("export-prh", help="「置き換える」語を prh（textlint）の辞書に書き出す")
    p.add_argument("out")
    a = ap.parse_args(argv)
    shared = None
    if a.shared and os.path.realpath(a.shared) != os.path.realpath(a.store):
        shared = Store(a.shared, "共通")
    st = Layers(Store(a.store), shared)
    fn = {"check": cmd_check, "extract": cmd_extract, "count": cmd_count, "compare": cmd_compare, "sources": cmd_sources,
          "add": cmd_add, "update": cmd_update, "pending": cmd_pending, "remove": cmd_remove, "list": cmd_list,
          "promote": cmd_promote, "import": cmd_import, "export-prh": cmd_export_prh}[a.cmd]
    try:
        return fn(st, a)
    except Stop as e:
        print(str(e), file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
