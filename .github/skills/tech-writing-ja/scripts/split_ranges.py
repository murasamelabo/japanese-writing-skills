"""Split a Markdown document into review ranges at section (###) boundaries (read-only).

Usage: python -I split_ranges.py FILE [--max 500]

Ranges never cross a part (##) boundary, so each reviewer reads sections of one part.
The front matter (title to the first ##) is attached to the first range. Unnumbered
## headings after the numbered parts (まとめ, 参考資料 ...) form the last range. A part without ###
sections is one unit. Default --max is 500 lines, which suits a smaller model;
use 700 for a larger one. A single section longer than --max stays whole.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from doclib import arg_value, head_num, parse, positional  # noqa: E402


def main():
    argv = sys.argv[1:]
    pos = positional(argv, {"--max"})
    if not pos:
        sys.exit(__doc__)
    path = os.path.abspath(pos[0])
    mx = int(arg_value(argv, "--max", 500))
    lines, _, headings = parse(path)
    total = len(lines)
    units, part, numbered = [], "front", False
    for lvl, text, ln in headings:
        n, _ = head_num(text)
        if lvl == 2:
            numbered = numbered or bool(n)
            part = n or ("end" if numbered else text)
            units.append((ln, n or text, part))
        elif lvl == 3:
            units.append((ln, n or text, part))
    if not units:
        sys.exit("no ## or ### headings found")
    units[0] = (1, units[0][1], units[0][2])
    bounds = [(u[0], (units[k + 1][0] - 1) if k + 1 < len(units) else total, u[1], u[2]) for k, u in enumerate(units)]
    ranges, cur = [], None
    for s, e, label, prt in bounds:
        size = e - s + 1
        if cur and cur["part"] == prt and (cur["end"] - cur["start"] + 1) + size <= mx:
            cur["end"] = e
            cur["labels"].append(label)
        else:
            if cur:
                ranges.append(cur)
            cur = {"start": s, "end": e, "part": prt, "labels": [label]}
    ranges.append(cur)
    print(f"{os.path.basename(path)}: {total} lines -> {len(ranges)} ranges (max {mx} lines)")
    for k, r in enumerate(ranges, 1):
        labs = r["labels"]
        name = labs[0] if len(labs) == 1 else f"{labs[0]}〜{labs[-1]}"
        print(f"  R{k}: lines {r['start']}-{r['end']} ({r['end'] - r['start'] + 1} lines)  part {r['part']}  sections {name}")


main()
