"""Shared helpers for the tech-writing-ja scripts (read-only, standard library only)."""
import json
import os
import re
import sys
import unicodedata

sys.dont_write_bytecode = True

ANCH_RE = re.compile(r'<a\s+(?:[^>]*?\s)?(?:id|name)="([^"]+)"')
HEAD_RE = re.compile(r'^(#{1,6})\s+(.*?)\s*#*\s*$')
LINK_RE = re.compile(r'(?<!!)\[([^\]]*)\]\(([^)\s]*)(?:\s+"[^"]*")?\)')
FENCE_RE = re.compile(r'^\s*(`{3,}|~{3,})')

DEFAULTS = {
    "figurePrefix": "図",
    "screenPrefix": "画面",
    "referencesHeading": "参考資料|参考文献|References",
    "tocHeading": "目次",
    "guideLines": ["さらに詳しく：", "実機で確かめる：", "前提："],
    "forbidden": [],
    "longSentence": 150,
}


def load_config(target, explicit=None):
    """Return (config dict, path or None). Looks for .tech-writing-ja.json above target, then cwd."""
    path = explicit
    if not path:
        for start in (target, os.getcwd()):
            d = os.path.abspath(start)
            if os.path.isfile(d):
                d = os.path.dirname(d)
            while True:
                p = os.path.join(d, ".tech-writing-ja.json")
                if os.path.exists(p):
                    path = p
                    break
                up = os.path.dirname(d)
                if up == d:
                    break
                d = up
            if path:
                break
    cfg = dict(DEFAULTS)
    if path:
        try:
            with open(path, encoding="utf-8-sig") as f:
                cfg.update(json.load(f))
        except (OSError, ValueError) as e:
            print(f"config ignored ({path}): {e}", file=sys.stderr)
            path = None
    return cfg, path


def arg_value(argv, name, default=None):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default


def arg_values(argv, name):
    return [argv[i + 1] for i, a in enumerate(argv) if a == name and i + 1 < len(argv)]


def positional(argv, flags_with_value):
    out, skip = [], False
    for i, a in enumerate(argv):
        if skip:
            skip = False
            continue
        if a in flags_with_value:
            skip = True
            continue
        if a.startswith("--"):
            continue
        out.append(a)
    return out


def read_lines(path):
    with open(path, encoding="utf-8-sig") as f:
        return f.read().replace("\r\n", "\n").split("\n")


def norm(s):
    s = unicodedata.normalize("NFKC", s).replace("`", "")
    return re.sub(r"\s+", "", s)


def gh_slug(text):
    """Approximate GitHub heading slug (links and HTML removed)."""
    t = re.sub(r"<[^>]+>", "", text)
    t = LINK_RE.sub(r"\1", t)
    t = t.strip().lower().replace("`", "")
    t = re.sub(r"[^\w\- ]", "", t)
    return t.replace(" ", "-")


def iter_prose(lines):
    """Yield (lineno, line) outside fenced code blocks."""
    fence = None
    for i, ln in enumerate(lines, 1):
        m = FENCE_RE.match(ln)
        if m:
            mark = m.group(1)[0]
            if fence is None:
                fence = mark
            elif fence == mark:
                fence = None
            continue
        if fence is None:
            yield i, ln


def parse(path):
    """Return lines, anchors {id: (line, heading)}, headings [(level, text, line)].

    An explicit <a id> belongs to the next heading if only blank lines or other
    anchors come between; otherwise to the next non-empty line (heading may be None).
    GitHub-style heading slugs are registered too (duplicates get -1, -2 ...).
    """
    lines = read_lines(path)
    anchors, pending, headings, seen = {}, [], [], {}
    cur = None
    for i, ln in iter_prose(lines):
        m = HEAD_RE.match(ln)
        if m:
            cur = (len(m.group(1)), m.group(2).strip(), i)
            headings.append(cur)
            for a in pending:
                anchors[a] = (i, cur)
            pending = []
            s = gh_slug(m.group(2))
            n = seen.get(s, 0)
            seen[s] = n + 1
            anchors.setdefault(s if n == 0 else f"{s}-{n}", (i, cur))
            continue
        ids = ANCH_RE.findall(ln)
        pending.extend(ids)
        if ln.strip() and not ids:
            for a in pending:
                anchors[a] = (i, cur)
            pending = []
    for a in pending:
        anchors[a] = (len(lines), cur)
    return lines, anchors, headings


def head_num(htext):
    m = re.match(r'^(?:第)?(\d+(?:\.\d+)*)[.．]?\s+(.*)$', htext)
    return (m.group(1), m.group(2)) if m else (None, htext)


def section_of(headings, lineno):
    """Number (or title) of the deepest numbered heading at or above lineno."""
    best = None
    for lvl, text, ln in headings:
        if ln > lineno:
            break
        n, _ = head_num(text)
        if n:
            best = n
        elif lvl <= 2:
            best = text
    return best


def references_start(headings, cfg):
    rx = re.compile(rf"^(?:{cfg['referencesHeading']})\s*$", re.I)
    return next((ln for lvl, t, ln in headings if lvl == 2 and rx.match(t)), None)
