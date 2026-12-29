"""Mechanical facts about one Markdown document, for writers and reviewers (read-only).

Usage: python -I doc_stats.py FILE [--term 語 ...] [--config PATH] [--forbid REGEX ...]

Prints:
  - file format (BOM, line endings), line count, sections (###) per part (##)
  - figure and screen captions (**図N-M** / **画面N-M**): order, gaps, duplicates
  - references: defined "- [n]" under the references heading, cited [n], unused / undefined
  - guide lines per part (configurable, e.g. "さらに詳しく：")
  - candidates for the Japanese principles: preview openings after headings,
    figure disclaimers, paragraphs with 3+ negative endings, long sentences
  - forbidden patterns (lab names etc. from the config or --forbid) in the whole file
  - occurrences of the terms given with --term
Everything under "candidate" is a candidate only. Read each line before changing it.
Settings come from the nearest .tech-writing-ja.json (see templates/tech-writing-ja.json).
"""
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from doclib import (arg_value, arg_values, head_num, iter_prose, load_config, parse,  # noqa: E402
                    positional, references_start, section_of)

NEG = ["ではありません", "わけではありません", "とは限りません", "なりません", "できません"]
PREVIEW = re.compile(r"^(ここでは|この節では|本節では|この章では|本章では|以下では)|(を|について)(説明|整理|紹介|解説)します。|見ていきます|確かめておきます|押さえておくと")
DISCLAIM = re.compile(r"描いていません|描いてい(ない|ません)|省いています|省略しています|図には[^。]*(ありません|いません)|この図は[^。]*だけを(描|示)")
LINK_TEXT = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")


def main():
    argv = sys.argv[1:]
    pos = positional(argv, {"--term", "--config", "--forbid"})
    if not pos:
        sys.exit(__doc__)
    path = os.path.abspath(pos[0])
    if not os.path.exists(path):
        sys.exit(f"not found: {path}")
    cfg, cfg_path = load_config(path, arg_value(argv, "--config"))
    terms = arg_values(argv, "--term")
    forbid = [re.compile(p, re.I) for p in list(cfg.get("forbidden", [])) + arg_values(argv, "--forbid")]
    fig, scr = cfg["figurePrefix"], cfg["screenPrefix"]
    guide_prefix = tuple(cfg["guideLines"]) + ("|", "#", "!", "<", "-", "*", ">", "```", "~~~")
    long_n = int(cfg.get("longSentence", 150))

    raw = open(path, "rb").read()
    crlf = raw.count(b"\r\n")
    lf_only = raw.count(b"\n") - crlf
    bom = raw.startswith(b"\xef\xbb\xbf")
    print(f"file: {os.path.basename(path)}  BOM: {bom}  CRLF lines: {crlf}  LF-only lines: {lf_only}" + ("  MIXED line endings" if crlf and lf_only else ""))
    if cfg_path:
        print(f"config: {cfg_path}")
    lines, anchors, headings = parse(path)
    chars = len(raw.decode("utf-8-sig", errors="replace").replace("\r\n", "\n"))
    # 文字数（Unicode の文字）。wc -m は C ロケールではバイト数を返すので、報告にはこの値を使う
    print(f"lines: {len(lines)}  chars: {chars}  headings: {len(headings)}")
    parts = {}
    for lvl, text, ln in headings:
        n, _ = head_num(text)
        if lvl == 3 and n:
            parts.setdefault(n.split(".")[0], []).append(n)
    for p in sorted(parts, key=lambda x: int(x) if x.isdigit() else 999):
        print(f"  part {p}: {len(parts[p])} sections")

    prose = list(iter_prose(lines))

    for kind in (fig, scr):
        rx = re.compile(rf"^\*\*{re.escape(kind)}(?:\d+-)?(\d+)([a-z]?)\*\*")
        nums = [(int(m.group(1)), m.group(2)) for _, ln in prose for m in [rx.match(ln)] if m]
        base = []
        for b, _ in nums:
            if not base or base[-1] != b:
                base.append(b)
        labels = [f"{b}{s}" for b, s in nums]
        dups = sorted({x for x in labels if labels.count(x) > 1})
        order_ok = base == sorted(set(base))
        top = max(base) if base else 0
        gaps = [k for k in range(1, top + 1) if k not in base]
        print(f"{kind}: {len(nums)} captions, numbers 1..{top}, in order: {order_ok}, gaps: {gaps}, duplicates: {dups}")
        if not order_ok:
            print("   order:", labels)

    ref_start = references_start(headings, cfg)
    defined = set()
    if ref_start:
        for ln in lines[ref_start:]:
            m = re.match(r"^\s*(?:[-*]\s*)?\[(\d+)\]", ln)
            if m:
                defined.add(int(m.group(1)))
    body = "\n".join(ln for i, ln in prose if not ref_start or i < ref_start)
    body = re.sub(r"`[^`]*`", " ", body)
    cited = {int(x) for x in re.findall(r"\[(\d{1,3})\](?!\()", body)}
    if defined or cited:
        print(f"references: defined {len(defined)}  cited {len(cited)}  unused {sorted(defined - cited)}  undefined {sorted(cited - defined)}")
    else:
        print("references: none found")

    for label in cfg["guideLines"]:
        per = {}
        for i, ln in prose:
            if ln.startswith(label):
                k = str(section_of(headings, i)).split(".")[0]
                per[k] = per.get(k, 0) + 1
        if per:
            print(f"'{label}' lines by part: {per}")

    text = "\n".join(ln for _, ln in prose)
    print("negation counts:", {w: text.count(w) for w in NEG})

    print("candidate preview/advice openings (first sentence after a heading):")
    after_head = False
    for i, ln in prose:
        s = ln.strip()
        if s.startswith("#"):
            after_head = True
            continue
        if not s or s.startswith("<a "):
            continue
        if after_head:
            after_head = False
            if s.startswith(guide_prefix):
                continue
            first = re.split(r"(?<=。)", LINK_TEXT.sub(r"\1", s))[0]
            if PREVIEW.search(first):
                print(f"  L{i} ({section_of(headings, i)}): {first[:90]}")

    print("candidate figure disclaimers:")
    for i, ln in prose:
        if DISCLAIM.search(ln):
            print(f"  L{i}: {ln.strip()[:90]}")

    print("candidate paragraphs with 3+ negative endings:")
    for i, ln in prose:
        if ln.strip().startswith(guide_prefix):
            continue
        n = len(re.findall(r"(ません|ない)(。|、|が)", ln))
        if n >= 3:
            print(f"  L{i} ({section_of(headings, i)}): {n} negatives")

    long_s = []
    for i, ln in prose:
        if ln.strip().startswith(guide_prefix):
            continue
        for s in re.split(r"(?<=。)", LINK_TEXT.sub(r"\1", ln)):
            if len(s) > long_n:
                long_s.append((len(s), i, s))
    long_s.sort(reverse=True)
    print(f"candidate long prose sentences (>{long_n} chars, links counted as their text): {len(long_s)}; longest:")
    for n, i, s in long_s[:10]:
        print(f"  L{i}: {n} chars: {s[:60]}…")

    if forbid:
        print("forbidden patterns (whole file, code included):")
        for i, ln in enumerate(lines, 1):
            for rx in forbid:
                if rx.search(ln):
                    print(f"  L{i} [{rx.pattern}]: {ln.strip()[:100]}")
                    break

    for t in terms:
        hits = [i for i, ln in enumerate(lines, 1) if t in ln]
        print(f"term '{t}': {len(hits)} lines {hits[:40]}")


main()
