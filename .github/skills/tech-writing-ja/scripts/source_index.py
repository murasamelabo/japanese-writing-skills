#!/usr/bin/env python3
"""一次資料を手元で索引にし、節、文、定義、要件の語（MUST、SHOULD、MAY）を指定して引く。

長い仕様（RFC、OpenID の仕様、製品のドキュメント）を何百行も表示して読む代わりに、
必要な節と文だけを引く。書く前に、節ごとに根拠の文を集めるのに使う。
資料の本文は索引のファイルに入るので、索引はリポジトリに入れない（ライセンスを確かめていないものが多い）。

使い方:
  索引を作る:   python -I source_index.py build 資料.txt ... --index 索引.json
                （RFC のテキスト、Markdown、HTML から変換したテキスト。ファイル名の拡張子を除いた名前が資料の名前になる）
  資料の一覧:   python -I source_index.py list --index 索引.json
  節を引く:     python -I source_index.py section rfc9700 4.4.2 --index 索引.json [--max-lines 120]
  文を探す:     python -I source_index.py search "refresh token" rotation --index 索引.json [--doc rfc9700] [--req]
  定義を引く:   python -I source_index.py define at_hash --index 索引.json

要件の語は、すべて大文字の BCP 14 の語だけを数える（RFC 2119、RFC 8174）。小文字の must、should、need to は要件ではない。
要件の強さを文書と自動で照合する機能は入れていない（日本語の文と英語の仕様の文は語が重ならず、誤りがあっても「合っている」と出てしまう）。
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys

sys.dont_write_bytecode = True

NBSP = " "
# 節の見出し：行頭の番号。RFC は「4.4.2.  題」、HTML から変換した OIDC は「3.1.3.7.」の次の行が題
HEAD_SAME_LINE = re.compile(r"^((?:Appendix [A-Z])|(?:[A-Z](?:\.\d+)+)|(?:\d+(?:\.\d+)*))\.[  ]{1,}(\S.*?)\s*$")
HEAD_NUM_ONLY = re.compile(r"^((?:Appendix [A-Z])|(?:[A-Z](?:\.\d+)+)|(?:\d+(?:\.\d+)*))\.[  ]*$")
MD_HEAD = re.compile(r"^(#{1,6})\s+(.*)$")
PAGE_LINE = re.compile(r"(\[Page \d+\]\s*$)|(^RFC \d{4}\s{2,}.*\s{2,}\S+ \d{4}\s*$)")
BCP14 = re.compile(r"\b(MUST NOT|SHALL NOT|SHOULD NOT|NOT RECOMMENDED|MUST|REQUIRED|SHALL|SHOULD|RECOMMENDED|MAY|OPTIONAL)\b")
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"(\[])")


def clean_lines(text):
    out = []
    for line in text.replace("\r\n", "\n").split("\n"):
        line = line.replace("\f", "").replace(NBSP, " ").rstrip()
        if PAGE_LINE.search(line):
            continue
        out.append(line)
    return out


def parse_sections(lines, is_md):
    """[(番号, 題, 開始行, 終了行)]。番号のない Markdown の見出しは、見出しの文字を番号の代わりにする。"""
    heads = []
    for i, line in enumerate(lines):
        if is_md:
            m = MD_HEAD.match(line)
            if m:
                title = m.group(2).strip()
                num = re.match(r"^((?:\d+\.)*\d+)\.?\s", title)
                heads.append((num.group(1) if num else title, title, i))
            continue
        m = HEAD_SAME_LINE.match(line)
        if m and not line.startswith(" "):
            heads.append((m.group(1), m.group(2), i))
            continue
        m = HEAD_NUM_ONLY.match(line)
        if m and not line.startswith((" ", "\t")):
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines):
                heads.append((m.group(1), lines[j].strip(), i))
    secs = []
    for k, (num, title, start) in enumerate(heads):
        end = heads[k + 1][2] if k + 1 < len(heads) else len(lines)
        secs.append({"num": num, "title": title, "start": start, "end": end})
    # 目次の行が見出しに見えても、本文の見出しを後で上書きする（同じ番号は最後のものを使う）
    return secs


def cmd_build(a):
    idx = load(a.index, missing_ok=True)
    for path in a.files:
        raw = open(path, encoding="utf-8-sig", errors="replace").read()
        name = os.path.splitext(os.path.basename(path))[0]
        lines = clean_lines(raw)
        is_md = path.lower().endswith((".md", ".markdown"))
        secs = parse_sections(lines, is_md)
        idx["docs"][name] = {"path": os.path.abspath(path), "sha1": hashlib.sha1(raw.encode("utf-8")).hexdigest(),
                             "built": datetime.date.today().isoformat(), "lines": lines, "sections": secs}
        print(f"{name}：{len(lines)} 行、{len(secs)} 節")
    with open(a.index, "w", encoding="utf-8") as f:
        json.dump(idx, f, ensure_ascii=False)
    print(f"索引：{a.index}（資料の本文を含むので、リポジトリに入れない）")
    return 0


def load(path, missing_ok=False):
    if not os.path.exists(path):
        if missing_ok:
            return {"docs": {}}
        raise SystemExit(f"索引がない：{path}。先に build で作る。")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def find_section(doc, num):
    hits = [s for s in doc["sections"] if s["num"] == num or s["num"].lower() == num.lower()]
    return hits[-1] if hits else None  # 目次ではなく本文の見出し（後に出るもの）


def section_of(doc, line_no):
    best = None
    for s in doc["sections"]:
        if s["start"] <= line_no < s["end"]:
            best = s
    return best


def sentences(doc, start, end):
    """[(行番号, 文)]。段落ごとに空白をまとめてから文に分ける。"""
    out, buf, buf_start = [], [], None
    for i in range(start, end):
        line = doc["lines"][i].strip()
        if not line:
            if buf:
                text = re.sub(r"\s+", " ", " ".join(buf))
                out += [(buf_start, s) for s in SENT_SPLIT.split(text) if s.strip()]
            buf, buf_start = [], None
            continue
        if buf_start is None:
            buf_start = i
        buf.append(line)
    if buf:
        text = re.sub(r"\s+", " ", " ".join(buf))
        out += [(buf_start, s) for s in SENT_SPLIT.split(text) if s.strip()]
    return out


def cmd_list(a):
    idx = load(a.index)
    for name, d in idx["docs"].items():
        print(f"{name}\t{len(d['lines'])} 行\t{len(d['sections'])} 節\t{d['built']}\t{d['path']}")
    return 0


def cmd_section(a):
    idx = load(a.index)
    doc = idx["docs"].get(a.doc)
    if not doc:
        raise SystemExit(f"資料がない：{a.doc}（list で名前を見る）")
    s = find_section(doc, a.num)
    if not s:
        raise SystemExit(f"{a.doc} に節 {a.num} がない")
    print(f"{a.doc} {s['num']} {s['title']}（{s['start'] + 1}〜{s['end']} 行）")
    body = [l for l in doc["lines"][s["start"] + 1:s["end"]]]
    while body and not body[0].strip():
        body.pop(0)
    shown = body[: a.max_lines] if a.max_lines else body
    print("\n".join(l for l in shown))
    if len(body) > len(shown):
        subs = [x for x in doc["sections"] if x["num"].startswith(s["num"] + ".")]
        print(f"…（ほかに {len(body) - len(shown)} 行。--max-lines で増やす"
              + ("か、小節を引く：" + "、".join(f"{x['num']} {x['title']}" for x in subs[:12]) if subs else "") + "）")
    return 0


def cmd_search(a):
    idx = load(a.index)
    terms = [t.lower() for t in a.terms]
    n = 0
    for name, doc in idx["docs"].items():
        if a.doc and name != a.doc:
            continue
        for ln, sent in sentences(doc, 0, len(doc["lines"])):
            low = sent.lower()
            if not all(t in low for t in terms):
                continue
            kws = BCP14.findall(sent)
            if a.req and not kws:
                continue
            sec = section_of(doc, ln)
            where = f"{name} {sec['num']}" if sec else name
            mark = f"［{'、'.join(dict.fromkeys(kws))}］" if kws else ""
            print(f"{where}{mark}: {sent[:a.width]}{'…' if len(sent) > a.width else ''}")
            n += 1
            if a.limit and n >= a.limit:
                print(f"（先頭の {a.limit} 件。語を足して絞るか、--limit を増やす）")
                return 0
    if n == 0:
        print("見つからない。語を減らすか、別の言い方で探す。")
    return 0


def definitions(idx, name, only_doc=None):
    """名前だけの行の後に続く説明（REQUIRED. など）を拾う。RFC のパラメーター、OIDC のクレームとメタデータの形。"""
    out = []
    pat = re.compile(r'^\s*"?' + re.escape(name) + r'"?\s*$')
    for dn, doc in idx["docs"].items():
        if only_doc and dn != only_doc:
            continue
        lines = doc["lines"]
        for i, line in enumerate(lines):
            if not pat.match(line):
                continue
            j, body = i + 1, []
            while j < len(lines) and not lines[j].strip():
                j += 1
            ind0 = len(line) - len(line.lstrip())
            while j < len(lines) and lines[j].strip():
                cur = lines[j]
                if body and (len(cur) - len(cur.lstrip())) <= ind0 and not cur.startswith("\t"):
                    break
                body.append(cur.strip())
                j += 1
            text = re.sub(r"\s+", " ", " ".join(body))
            if not text:
                continue
            first = BCP14.match(text)
            sec = section_of(doc, i)
            out.append((dn, sec["num"] if sec else "", first.group(1) if first else "", text))
    return out


def cmd_define(a):
    idx = load(a.index)
    hits = definitions(idx, a.name, a.doc)
    if not hits:
        print(f"定義の形（名前だけの行と説明）が見つからない：{a.name}。search で探す。")
        return 0
    for dn, sec, req, text in hits:
        print(f"{dn} {sec}{'［' + req + '］' if req else ''}: {text[:a.width]}{'…' if len(text) > a.width else ''}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="一次資料を手元で索引にし、節、文、定義、要件の語を引く")
    ap.add_argument("--index", default=os.environ.get("SOURCE_INDEX", ".source-index.json"),
                    help="索引のファイル（既定 .source-index.json、環境変数 SOURCE_INDEX）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("build", help="資料のファイルから索引を作る（同じ名前の資料は作り直す）"); p.add_argument("files", nargs="+")
    sub.add_parser("list", help="索引にある資料の一覧")
    p = sub.add_parser("section", help="節を引く"); p.add_argument("doc"); p.add_argument("num")
    p.add_argument("--max-lines", type=int, default=120)
    p = sub.add_parser("search", help="語をすべて含む文を、資料と節の番号つきで出す"); p.add_argument("terms", nargs="+")
    p.add_argument("--doc"); p.add_argument("--req", action="store_true", help="要件の語（MUST など）を含む文だけ")
    p.add_argument("--limit", type=int, default=20); p.add_argument("--width", type=int, default=300)
    p = sub.add_parser("define", help="パラメーター、クレーム、メタデータの項目の定義を引く"); p.add_argument("name")
    p.add_argument("--doc"); p.add_argument("--width", type=int, default=400)
    a = ap.parse_args(argv)
    fn = {"build": cmd_build, "list": cmd_list, "section": cmd_section, "search": cmd_search,
          "define": cmd_define}[a.cmd]
    return fn(a)


if __name__ == "__main__":
    sys.exit(main())
