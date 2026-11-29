"""Check links inside, out of and into one Markdown document (read-only).

Usage: python -I doc_links.py FILE [--root DIR] [--config PATH]

Reports:
  - duplicate explicit anchors (<a id="...">)
  - broken in-document links (#anchor), and link text whose section number or
    title differs from the target heading ("2.3節" / "2.3 題" style link text)
  - table of contents (list of links under the TOC heading) vs ## / ### headings
  - links to other .md files (relative): missing file or missing anchor
  - links from other .md files under --root (default: the parent of FILE's folder)
A clean run prints "broken: []" everywhere and no numbering issues.
Issues marked PARENT / CHILD are soft: the link text names a parent or child section.
"""
import glob
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from doclib import (ANCH_RE, LINK_RE, arg_value, head_num, iter_prose, load_config,  # noqa: E402
                    norm, parse, positional, read_lines)


IMG_RE = re.compile(r'!\[[^\]]*\]\(([^)\s]+)')


def links_outside_code(ln):
    """(text, href) of links whose start is not inside an inline code span."""
    spans = [m.span() for m in re.finditer(r"`[^`]*`", ln)]
    return [(m.group(1), m.group(2)) for m in LINK_RE.finditer(ln)
            if not any(s <= m.start() < e for s, e in spans)]


def check_text(text, heading, ctx):
    if heading is None:
        return []
    hn, ht = head_num(heading[1])
    t = LINK_RE.sub(r"\1", text).replace("`", "").strip()
    m = re.search(r'(\d+(?:\.\d+)+)\s*節', t)
    m2 = re.match(r'^(?:第\d+章\s*)?(\d+(?:\.\d+)+)\.?\s+(.+)$', t)
    num = title = None
    if m:
        num = m.group(1)
        mt = re.search(r'節\s*(.+)$', t)
        if mt and mt.group(1).strip():
            title = mt.group(1).strip()
    elif m2:
        num, title = m2.group(1), m2.group(2)
    if num is None:
        return []
    if hn is None:
        return [f"{ctx}: text '{t}' -> heading without number '{heading[1]}'"]
    if num != hn:
        kind = "PARENT" if hn.startswith(num + ".") else ("CHILD" if num.startswith(hn + ".") else "MISMATCH")
        return [f"{ctx}: [{kind}] text '{t}' -> {hn} '{ht}'"]
    if title and norm(title) != norm(ht):
        return [f"{ctx}: [TITLE] text '{t}' -> '{heading[1]}'"]
    return []


def main():
    argv = sys.argv[1:]
    pos = positional(argv, {"--root", "--config"})
    if not pos:
        sys.exit(__doc__)
    path = os.path.abspath(pos[0])
    if not os.path.exists(path):
        sys.exit(f"not found: {path}")
    cfg, _ = load_config(path, arg_value(argv, "--config"))
    root = os.path.abspath(arg_value(argv, "--root") or os.path.dirname(os.path.dirname(path)))
    base = os.path.basename(path)
    here = os.path.dirname(path)
    lines, anchors, headings = parse(path)
    ids = ANCH_RE.findall("\n".join(lines))
    dup = sorted({x for x in ids if ids.count(x) > 1})
    print(f"file: {base}  lines: {len(lines)}  explicit anchors: {len(ids)}  duplicate: {dup}")

    nint, broken, issues, ext, imgs = 0, [], [], [], []
    for i, ln in iter_prose(lines):
        for src in IMG_RE.findall(ln):
            if not re.match(r"^[a-z][a-z0-9+.-]*:", src, re.I):
                imgs.append((i, src))
        for text, href in links_outside_code(ln):
            if href.startswith("#"):
                nint += 1
                a = href[1:]
                if a not in anchors:
                    broken.append((i, text, href))
                else:
                    issues += check_text(text, anchors[a][1], f"L{i}")
            elif not re.match(r"^[a-z][a-z0-9+.-]*:", href, re.I) and href:
                ext.append((i, text, href))
    print(f"in-document links: {nint}  broken: {broken}")
    print("in-document numbering/title issues:")
    for x in issues:
        print("  ", x)

    toc_rx = re.compile(rf"^(?:\*\*)?(?:{cfg['tocHeading']})(?:\*\*)?$|^#{{2,3}}\s+(?:{cfg['tocHeading']})\s*$")
    toc, in_toc = [], False
    for i, ln in enumerate(lines, 1):
        if toc_rx.match(ln.strip()):
            in_toc = True
            continue
        if in_toc:
            if ln.startswith("<a ") or re.match(r"^#{1,3}\s", ln):
                break
            m = re.match(r'^\s*[-*] \[([^\]]+)\]\(#([^)]+)\)', ln)
            if m:
                toc.append((m.group(1), m.group(2)))
    if toc:
        h23 = [h for h in headings if h[0] in (2, 3) and not toc_rx.match(h[1])]
        print(f"TOC entries: {len(toc)}  ##/### headings: {len(h23)}")
        for text, a in toc:
            if a not in anchors:
                print("  TOC broken:", text, a)
            elif anchors[a][1] and norm(anchors[a][1][1]) != norm(text):
                print("  TOC text differs:", text, "|", anchors[a][1][1])
        tocset = {norm(t) for t, _ in toc}
        for h in h23:
            if norm(h[1]) not in tocset:
                print("  heading not in TOC:", h[1])
    else:
        print("TOC: none found")

    cache, nout, ob, oi = {}, 0, [], []
    for i, text, href in ext:
        f, _, frag = href.partition("#")
        p = os.path.normpath(os.path.join(here, f))
        if not os.path.exists(p):
            ob.append((i, href, "nofile"))
            continue
        nout += 1
        if frag and p.lower().endswith(".md"):
            if p not in cache:
                cache[p] = parse(p)
            if frag not in cache[p][1]:
                ob.append((i, href, "noanchor"))
            else:
                oi += check_text(text, cache[p][1][frag][1], f"L{i} {href}")
    print(f"outgoing relative links: {len(ext)}  broken: {ob}")
    missing = [(i, s) for i, s in imgs if not os.path.exists(os.path.normpath(os.path.join(here, s)))]
    print(f"images: {len(imgs)}  missing: {missing[:20]}")
    print("outgoing numbering issues:")
    for x in oi:
        print("  ", x)

    nin, ib, ii = 0, [], []
    for t in glob.glob(os.path.join(root, "**", "*.md"), recursive=True):
        t = os.path.abspath(t)
        if t == path or os.sep + "node_modules" + os.sep in t or os.sep + "." in t[len(root):]:
            continue
        tdir = os.path.dirname(t)
        for i, ln in iter_prose(read_lines(t)):
            for text, href in LINK_RE.findall(ln):
                f, _, frag = href.partition("#")
                if not f or os.path.normpath(os.path.join(tdir, f)) != path:
                    continue
                nin += 1
                rel = os.path.relpath(t, root)
                if frag and frag not in anchors:
                    ib.append((rel, i, href))
                elif frag:
                    ii += check_text(text, anchors[frag][1], f"{rel}:L{i}")
    print(f"incoming links (under {root}): {nin}  broken: {ib}")
    print("incoming numbering issues:")
    for x in ii:
        print("  ", x)


main()
