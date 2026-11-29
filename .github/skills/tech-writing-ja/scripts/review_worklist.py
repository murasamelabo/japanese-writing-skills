#!/usr/bin/env python3
"""書き上げた直後のレビュー（SKILL.md の手順 D）の作業表を作る・確かめる。

対象を漏れなく一覧にするだけで、良し悪しは判定しない。判断は人（書き手）が
各行の「判断」の欄に書く。

  作る:     python -I review_worklist.py <文書> [--source <一次資料> ...] [--genre blog|report|devdocs] --out <作業表.md>
  確かめる: python -I review_worklist.py --check <作業表.md>

--check は、判断の欄が空の行が残っていれば件数を出して終了コード 1 を返す。
判断の欄には「OK」「直した：…」「残す：理由」「要確認：…」のどれかを書く。
"""
import argparse
import re
import sys
from pathlib import Path

FENCE = re.compile(r'^\s*(```|~~~)')
HEADING = re.compile(r'^(#{1,6})\s+(.*)')
TABLE = re.compile(r'^\s*\|')
NUMBERED = re.compile(r'^\s*\d+\.\s+')
BULLET = re.compile(r'^\s*[-*+]\s+')
INLINE_CODE = re.compile(r'`([^`\n]+)`')
JSON_KEY = re.compile(r'"([A-Za-z_][A-Za-z0-9_.]*)"\s*:')
STATUS = re.compile(r'(?<![\d.:/-])([1-5]\d\d)(?![\d.:/-])')
ACRONYM = re.compile(r'(?<![A-Za-z0-9_`])([A-Z][A-Z0-9]{1,7})(?![A-Za-z0-9_])')
SENT_END = re.compile(r'(?<=[。！？])')
# 主語のない「〜ます。」の候補（です・ません・ください・ましょう は除く）
MASU_END = re.compile(r'(?<!くださ)(?<!ませ)ます。$')
SUBJECT = re.compile(r'[はがも]')
# 条件・理由の節（「〜ときは、」「〜場合は、」「〜なら、」）は主語の判定から外す
CONDITION = re.compile(r'^.*?(?:ときは|ときに|ときには|場合は|場合に|場合には|たら|なら|ので|ため|ためには|には|では)、')
PREFACE = re.compile(r'^(なお|ちなみに|また|さて|まず)、')

HEADER = '| # | 行 | 対象 | 判断 |\n|---|---|---|---|\n'
# ブログの 7 回目：効果や評価を強く言い切る語（比べたものが添えてあるかを判断する）
STRONG = re.compile(r'絶大|劇的|爆速|爆上|最強|完全|圧倒的|革命|必ず|絶対|全員|すべての|誰でも|ほぼゼロ|一瞬|激減|激変|\d+\s*(?:%|％|倍)')
# 調査・分析レポートの 7 回目
SUMMARY_HEAD = re.compile(r'要約|サマリ|概要|結論|エグゼクティブ')
DECISION_HEAD = re.compile(r'判断|決めて|決定|お願い')
CAUSE_CLAIM = re.compile(r'原因は|が原因|原因です|原因となって|によるもの(?:です|だ)|に起因|のせいで')
HEDGE = re.compile(r'推定|未測定|可能性|見込み|未確認|と見て|と考え|らしい|疑い|候補|わかって|分かって|測って|確かめて')
SOFT_FIX = re.compile(r'注意する|注意を|徹底|確認を強化|ダブル ?チェック|気をつけ|気を付け|意識を高め|周知する')
NUM = re.compile(r'\d[\d,.]*\s*(?:秒|ms|ミリ秒|%|％|件|人|円|倍|MB|GB|KB|本|台|万|行|px)')
LINK = re.compile(r'https?://[^\s)>\]]+')


def cell(text):
    return text.replace('|', '\\|').replace('\n', ' ').strip()


def scan(lines):
    """行ごとに (行番号, 種類, 本文) を返す。種類は code / heading / table / list / prose。"""
    out = []
    in_code = False
    for i, raw in enumerate(lines, 1):
        if FENCE.match(raw):
            in_code = not in_code
            continue
        if in_code:
            out.append((i, 'code', raw))
        elif not raw.strip() or raw.lstrip().startswith('<!--'):
            out.append((i, 'blank', raw))
        elif HEADING.match(raw):
            out.append((i, 'heading', raw))
        elif TABLE.match(raw):
            out.append((i, 'table', raw))
        elif NUMBERED.match(raw):
            out.append((i, 'step', raw))
        elif BULLET.match(raw):
            out.append((i, 'list', raw))
        else:
            out.append((i, 'prose', raw))
    return out


def sentences(text):
    text = INLINE_CODE.sub(lambda m: m.group(0), text.strip())
    return [s.strip() for s in SENT_END.split(text) if s.strip()]


def values(rows, source_text):
    seen = {}
    for ln, kind, text in rows:
        if kind in ('heading', 'blank'):
            continue
        found = []
        if kind == 'code':
            found += JSON_KEY.findall(text)
        else:
            found += [v for v in INLINE_CODE.findall(text)]
        found += STATUS.findall(INLINE_CODE.sub(' ', text) if kind != 'code' else '')
        for v in found:
            v = v.strip()
            if len(v) < 2 or v in seen:
                continue
            seen[v] = ln
    rows_out = []
    for v, ln in seen.items():
        if source_text is None:
            rows_out.append((ln, f'`{v}`'))
        elif v not in source_text:
            rows_out.append((ln, f'`{v}`（一次資料に見つからない）'))
    return rows_out


def subjectless(rows):
    out = []
    for ln, kind, text in rows:
        if kind not in ('prose', 'list'):
            continue
        body = BULLET.sub('', text)
        for s in sentences(body):
            plain = INLINE_CODE.sub('X', s)
            main = plain
            while CONDITION.match(main):
                main = CONDITION.sub('', main, count=1)
            if MASU_END.search(plain) and not SUBJECT.search(main):
                out.append((ln, s))
    return out


def openings(rows):
    out = []
    pending = 0
    head = ''
    prev_blank = True
    for ln, kind, text in rows:
        if kind == 'heading':
            pending = 2
            head = HEADING.match(text).group(2)
            prev_blank = True
            continue
        if kind == 'prose':
            ss = sentences(text)
            if pending:
                for s in ss[:pending]:
                    out.append((ln, f'［{head}］{s}'))
                pending = max(0, pending - len(ss))
            elif prev_blank and ss and PREFACE.match(ss[0]):
                out.append((ln, f'［段落の頭］{ss[0]}'))
        elif kind in ('table', 'code', 'step', 'list'):
            pending = 0
        prev_blank = kind == 'blank'
    return out


def acronyms(rows):
    seen = {}
    for ln, kind, text in rows:
        if kind in ('code', 'blank'):
            continue
        for a in ACRONYM.findall(INLINE_CODE.sub(' ', text)):
            if a not in seen:
                seen[a] = (ln, text.strip())
    return [(ln, f'{a}：初出「{cell(t)[:60]}」') for a, (ln, t) in seen.items()]


def code_blocks(lines):
    out = []
    in_code = False
    start = 0
    buf = []
    for i, raw in enumerate(lines, 1):
        if FENCE.match(raw):
            if in_code:
                ids = sorted(set(re.findall(r'\b[a-z]{2,5}_[A-Za-z0-9]+\b', '\n'.join(buf))))
                first = next((b.strip() for b in buf if b.strip()), '')
                out.append((start, f'{cell(first)[:60]}／ID：{", ".join(ids[:8]) or "なし"}'))
                buf = []
            else:
                start = i
            in_code = not in_code
        elif in_code:
            buf.append(raw)
    return out


def blog_rows(lines, rows):
    out = []
    title = next((HEADING.match(t).group(2) for _, k, t in rows if k == 'heading'), '')
    out.append((1, f'題「{title}」：本文が支える約束か（「完全版」「マスター」「全員」など）'))
    out.append((0, '冒頭の数文：なぜ書いたか・何が分かるか・時点と範囲。本題の前の寄り道が 2 文を超えないか'))
    out.append((0, '版・時点・環境が、冒頭か手順の前に書かれているか'))
    for ln, kind, text in rows:
        if kind in ('prose', 'list', 'table', 'step'):
            for st in sentences(BULLET.sub('', NUMBERED.sub('', text))):
                if STRONG.search(INLINE_CODE.sub(' ', st)):
                    out.append((ln, f'［強い評価］{st}：比べたもの（件数、時間、前と後、環境）があるか、「感じた」の形か'))
    in_refs = False
    for ln, kind, text in rows:
        if kind == 'heading':
            in_refs = bool(re.search(r'参考|出典|References|関連', text))
            continue
        if in_refs and kind != 'blank':
            for url in LINK.findall(text):
                out.append((ln, f'［参考資料］{url}：実際に開いた資料か。追跡用のパラメーターがないか'))
    out.append((0, '意見と事実：意見に「個人的には」「〜と思います」が付き、1 文に断言と推量が重なっていないか'))
    out.append((0, '宣伝・依頼：本文と区切られ、本題より短いか'))
    out.append((0, '口調：話し言葉・「！」・太字・「〜しましょう」が続きすぎていないか'))
    return out


def report_rows(lines, rows):
    out = []
    head = ''
    in_summary = in_decision = False
    has_summary = has_decision = has_nonroot = False
    decision_items = []
    in_table = fix_table = False
    for ln, kind, text in rows:
        if kind == 'heading':
            head = HEADING.match(text).group(2)
            level = len(HEADING.match(text).group(1))
            if level <= 3:
                in_summary = bool(SUMMARY_HEAD.search(head)) and level <= 2 or (in_summary and level == 3 and not DECISION_HEAD.search(head))
            in_decision = bool(DECISION_HEAD.search(head))
            has_summary |= bool(SUMMARY_HEAD.search(head))
            has_decision |= in_decision
            has_nonroot |= bool(re.search(r'原因(?:に見えて|では)|違った|除外|問題がなかった|選ばない|やらない', head))
            continue
        if kind in ('prose', 'list', 'step', 'table'):
            plain_line = INLINE_CODE.sub('X', text)
            for st in sentences(BULLET.sub('', NUMBERED.sub('', plain_line))):
                if in_summary and kind != 'table' and NUM.search(st) and not HEDGE.search(st):
                    out.append((ln, f'［要約の数］{st}：本文で推定・未測定・可能性と書いた事柄なら、同じ語を付ける'))
                if CAUSE_CLAIM.search(st) and not HEDGE.search(st):
                    out.append((ln, f'［原因の言い切り］{st}：確かさ、寄与を測ったか、確かめ方があるか'))
                if SOFT_FIX.search(st):
                    out.append((ln, f'［人に頼る対策］{st}：仕組みの対策に替えられないか'))
            if in_decision and kind in ('list', 'step', 'table') and not re.match(r'^\s*\|[\s:|-]+\|\s*$', text):
                decision_items.append(ln)
        if kind == 'table':
            if not in_table:
                fix_table = bool(re.search(r'対策', text))
                in_table = True
            elif fix_table and not re.match(r'^\s*\|[\s:|-]+\|\s*$', text):
                cells = [c.strip() for c in re.split(r'(?<!\\)\|', text)[1:-1]]
                if any(c in ('', '-', '—', '－') for c in cells):
                    out.append((ln, f'［対策の表の空欄］{cell(text)[:80]}：担当・期限・状態などが空でないか'))
        else:
            in_table = False
    if not has_summary:
        out.append((0, '要約の節が見つからない：1 ページの要約があるか（investigation-report.md 第 2.2 節）'))
    else:
        out.append((0, '要約に、判断に影響する未確定の事項（確認中、未確認、未調査、推定にとどまる、の区分ごと）と限界（改善の幅は未測定、元の水準に戻るとは言えない、など）がすべてあるか'))
    if not has_decision:
        out.append((0, '判断事項の節が見つからない：判断する人に決めてもらうことがあるか'))
    for ln in decision_items:
        out.append((ln, '［判断事項］決める人・期限と理由・選択肢・決めない場合がそろっているか'))
    if not has_nonroot:
        out.append((0, '原因に見えて違ったもの（変化のなかった指標、選ばない案）の節があるか'))
    out.append((0, '原因と対策の表の前に、並べ方の根拠が 1 文であるか。寄与を測っていない原因は「確かめる順」になっているか'))
    out.append((0, '原因ごとに、悪化の始まりと原因の始まりが前後していないか。事業の指標を技術の指標だけのせいにしていないか'))
    out.append((0, '数：前後の絶対値、分位点と条件があるか。平均と p95 を比べていないか'))
    out.append((0, '判断の期限、対策の期限、日程の順が合っているか。材料にない前提（試験環境、追加の費用がない）を置いていないか'))
    return out


ENDPOINT = re.compile(r'\b(GET|POST|PUT|PATCH|DELETE)\s+/')


def devdocs_rows(lines, rows):
    out = []
    endpoints = []
    for ln, kind, text in rows:
        if kind == 'heading' and ENDPOINT.search(HEADING.match(text).group(2)):
            endpoints.append((ln, HEADING.match(text).group(2)))
    for ln, name in endpoints:
        out.append((ln, f'［エンドポイント］{name}：何をするか・権限・パラメーター・リクエストの例・レスポンスの例・エラーの並びが、ほかのエンドポイントと同じか。項目がない所に「なし」があるか'))
    if not endpoints:
        out.append((0, 'API リファレンスの見出し（GET /… など）が見つからない：リファレンスがあるなら、エンドポイントごとの並びがそろっているか'))
    out.append((0, 'エラーの欄が、仕様にあるエラーだけか。共通のエラー（認証、権限、レート制限）をエンドポイントごとにくり返していないか'))
    out.append((0, 'クイックスタートが、作る・確かめる・片付けるまで一巡するか'))
    out.append((0, '例の値が手順をまたいで同じか。前の手順の出力が、次の手順の入力になっているか'))
    out.append((0, 'クイックスタートで使う操作の権限が、最初の手順でそろっているか'))
    out.append((0, 'ガイドとリファレンスで、値・上限・エラー コード・例の ID・用語が同じか。詳しく書く側が 1 つに決まり、もう一方からリンクしているか'))
    return out


def section(title, note, items):
    s = f'## {title}\n\n{note}\n\n'
    if not items:
        return s + '対象なし（0 件）。\n\n'
    s += HEADER
    for n, (ln, target) in enumerate(items, 1):
        s += f'| {n} | {ln} | {cell(target)} |  |\n'
    return s + '\n'


def build(doc, sources, related, genre=None):
    lines = Path(doc).read_text(encoding='utf-8-sig').splitlines()
    rows = scan(lines)
    src = None
    if sources:
        src = '\n'.join(Path(p).read_text(encoding='utf-8-sig') for p in sources)
    out = [f'# 書き上げ直後のレビューの作業表：{doc}\n',
           '各行の「判断」に、OK／直した：…／残す：理由／要確認：… のどれかを書く。'
           '空の行が残っている間は、レビューを終えたことにしない（`--check` で確かめる）。'
           '回の進め方と判断の基準は review-kit/self-review.md。\n']
    p1note = ('文書に出る名前と値（インライン コード、例の JSON のキー、ステータス コード）。'
              + ('一次資料に文字列として見つからないものだけを挙げる。仕様から導けるか、推定かを判断する。'
                 if src is not None else '一次資料を --source で渡していないので、すべてを挙げる。'))
    out.append(section('1 回目　一次資料との突き合わせ', p1note, values(rows, src)))
    out.append(section('2 回目　手順をなぞる', 'コード ブロックを掲載順に並べる。前のブロックの出力（ID）が次のブロックで使われているか、権限が足りるか、一巡するかを判断する。', code_blocks(lines)))
    out.append(section('3 回目　だれの行為か', '「は」「が」「も」のない「〜ます。」の文。システムの動作、読者の行為、文書の案内のどれかを決め、OK でも「OK：システム」のように種類を書く。', subjectless(rows)))
    out.append(section('4 回目　書き出しと前置き', '各見出しの直後の 2 文と、「なお、」などで始まる段落の頭。予告、目次のくり返し、前置きでないかを判断する。', openings(rows)))
    out.append(section('5 回目　読者に合った語', '本文に出る略語と、その初出。読者が知っている語か、展開が要るかを判断する。読者の呼び方（あなた、〜する方）と教材の語り口もこの回で見る。', acronyms(rows)))
    rel = [(0, f'{p}：同じ事実の値（上限、コード、例の値、用語）が一致するか') for p in related] or [(0, '同じ事実を書いた節どうし（共通の仕様の節と各節）で、値と用語が一致するか')]
    out.append(section('6 回目　文書どうしの一致', '突き合わせる相手ごとに 1 行。食い違いがあれば判断の欄に書く。', rel))
    if genre == 'report':
        out.append(section('7 回目　調査・分析レポートの観点', '調査・分析レポートで見ること（references/genres/investigation-report.md の第 8 節）。要約の数、原因を言い切る文、人に頼る対策、判断事項の項、対策の表の空欄は 1 行ずつ挙げる。', report_rows(lines, rows)))
    if genre == 'blog':
        out.append(section('7 回目　ブログの観点', '技術ブログの記事で見ること（references/genres/blog.md の第 8 節）。強い評価の文と参考資料のリンクは 1 行ずつ挙げる。', blog_rows(lines, rows)))
    if genre == 'devdocs':
        out.append(section('7 回目　開発者ドキュメントの観点', '開発者ドキュメントで見ること（references/genres/dev-docs.md の第 8 節）。API リファレンスのエンドポイントは 1 行ずつ挙げる。', devdocs_rows(lines, rows)))
    return '\n'.join(out)


# 種類だけを書く判断（3 回目）。これは行ごとに同じでよい
TYPE_ONLY = re.compile(r'^OK[：:]\s*(システム|読者|案内)$')
BULK_MIN = 5       # 同じ判断がこの行数以上で
BULK_SHARE = 0.6   # かつ、その回の行のこの割合以上を占めると、一括で埋めた疑いとする


def check(path):
    empty = []
    bare = []
    head = ''
    seen = {}
    rows_in = {}
    for i, line in enumerate(Path(path).read_text(encoding='utf-8-sig').splitlines(), 1):
        if line.startswith('## '):
            head = line
        if not line.startswith('| ') or line.startswith('| #'):
            continue
        cells = [c.strip() for c in re.split(r'(?<!\\)\|', line)[1:-1]]
        if len(cells) == 4 and cells[0].isdigit():
            if not cells[3]:
                empty.append(i)
            elif '3 回目' in head and cells[3].upper() == 'OK':
                bare.append(i)
            else:
                rows_in[head] = rows_in.get(head, 0) + 1
                if not TYPE_ONLY.match(cells[3]):
                    seen.setdefault((head, cells[3]), []).append(i)
    bulk = [(h, j, ls) for (h, j), ls in seen.items()
            if len(ls) >= BULK_MIN and len(ls) >= BULK_SHARE * rows_in[h]]
    for h, j, ls in bulk:
        print(f'同じ判断が {len(ls)} 行に並んでいる（{h.lstrip("# ")}、作業表の {ls[0]} 行目ほか）：「{j[:40]}」。'
              '一括で埋めた疑いがある。行ごとに対象を読み、その行に固有の理由を書く')
    if bulk:
        return 1
    if empty or bare:
        if empty:
            print(f'判断の欄が空の行: {len(empty)} 件（作業表の {empty[0]} 行目ほか）')
        if bare:
            print(f'3 回目で種類のない OK: {len(bare)} 件（作業表の {bare[0]} 行目ほか）。「OK：システム」「OK：案内」のように書く')
        return 1
    print('判断の欄はすべて埋まっています。')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('doc', nargs='?')
    ap.add_argument('--source', action='append', default=[], help='一次資料（仕様書など）。複数可')
    ap.add_argument('--related', action='append', default=[], help='同じ事実を書いたほかの文書。複数可')
    ap.add_argument('--out', help='作業表の出力先')
    ap.add_argument('--genre', choices=['blog', 'report', 'devdocs'], help='blog：技術ブログ、report：調査・分析レポート、devdocs：開発者ドキュメントの観点（7 回目）を足す')
    ap.add_argument('--check', metavar='作業表', help='判断の欄が埋まっているかを確かめる')
    a = ap.parse_args()
    if a.check:
        return check(a.check)
    if not a.doc or not a.out:
        ap.error('文書と --out が要ります（確かめるときは --check）')
    out = Path(a.out)
    if out.exists():
        first = out.read_text(encoding='utf-8-sig').split('\n', 1)[0]
        if not first.endswith('：' + a.doc):
            print(f'{out} は別の文書の作業表です（{first}）。文書ごとに別のファイル名にしてください。', file=sys.stderr)
            return 2
    out.write_text(build(a.doc, a.source, a.related, a.genre), encoding='utf-8')
    print(f'作業表を書きました: {a.out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
