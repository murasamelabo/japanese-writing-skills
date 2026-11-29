"""Compare what two versions of a Markdown document contain (read-only).

Usage: python -I inventory_diff.py OLD.md NEW.md [--config PATH]

Use it after a restructure to show that nothing was lost. Compares the sets of:
explicit anchors, images, figure/screen captions (without numbers), tables (by header
row), code blocks (by normalized content), reference numbers, ##/### headings
(without numbers). Prints what is only in OLD (possible loss) and only in NEW (added).
Rewritten sentences are not compared; read the diff for those.
"""
import hashlib
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from doclib import ANCH_RE, FENCE_RE, arg_value, load_config, positional, read_lines  # noqa: E402


def inventory(path, cfg):
    lines = read_lines(path)
    inv = {k: set() for k in ("anchors", "images", "captions", "tables", "code", "refs", "headings")}
    cap = re.compile(rf"^\*\*(?:{re.escape(cfg['figurePrefix'])}|{re.escape(cfg['screenPrefix'])})[\d-]+[a-z]?\*\*\s*(.*)$")
    fence, buf, prev = None, [], ""
    for ln in lines:
        m = FENCE_RE.match(ln)
        if m and (fence is None or fence == m.group(1)[0]):
            if fence:
                body = "\n".join(x.strip() for x in buf if x.strip())
                inv["code"].add(hashlib.sha1(body.encode()).hexdigest()[:10] + " " + (buf[0].strip()[:50] if buf else ""))
                buf, fence = [], None
            else:
                fence = m.group(1)[0]
            continue
        if fence:
            buf.append(ln)
            continue
        inv["anchors"].update(ANCH_RE.findall(ln))
        inv["images"].update(re.findall(r"!\[[^\]]*\]\(([^)\s]+)", ln))
        inv["images"].update(re.findall(r'<img\s[^>]*src="([^"]+)"', ln))
        m = cap.match(ln)
        if m:
            inv["captions"].add(m.group(1).strip()[:60])
        if ln.startswith("|") and not prev.startswith("|"):
            inv["tables"].add(re.sub(r"\s+", "", ln)[:80])
        m = re.match(r"^\s*(?:[-*]\s*)?\[(\d+)\]", ln)
        if m:
            inv["refs"].add(int(m.group(1)))
        m = re.match(r"^(##|###)\s+(?:第?\d+(?:\.\d+)*[.．]?\s+)?(.*)$", ln)
        if m:
            inv["headings"].add(m.group(2).strip())
        prev = ln
    return inv


def main():
    argv = sys.argv[1:]
    pos = positional(argv, {"--config"})
    if len(pos) != 2:
        sys.exit(__doc__)
    cfg, _ = load_config(pos[1], arg_value(argv, "--config"))
    a, b = inventory(pos[0], cfg), inventory(pos[1], cfg)
    lost = 0
    for k in a:
        only_a = sorted(a[k] - b[k], key=str)
        only_b = sorted(b[k] - a[k], key=str)
        lost += len(only_a)
        print(f"{k}: old {len(a[k])}  new {len(b[k])}  only in old {len(only_a)}  only in new {len(only_b)}")
        for x in only_a[:30]:
            print(f"   - old only: {x}")
        for x in only_b[:30]:
            print(f"   + new only: {x}")
    print(f"total only in old: {lost}")
    print("Note: headings and captions are compared without their numbers.")


main()
