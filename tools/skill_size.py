#!/usr/bin/env python3
"""スキルが文脈に載せる量を、載る時機ごとに数える。

載る時機は 3 つある。
  常に載る：SKILL.md の description。スキルを入れたすべてのセッションに載る
  呼び出したときに載る：SKILL.md の本文
  読んだときだけ載る：references などの資料（1 ファイルずつ）。スクリプトの本体は載らない

数えるのは文字数（Unicode のコード ポイント）。バイト数ではない。トークン数はモデルの
トークナイザーで決まるので、ここでは数えない。

使い方:
  python -I tools/skill_size.py                      # 表で出す
  python -I tools/skill_size.py --json               # JSON で出す
  python -I tools/skill_size.py --check tools/skill-budget.json   # 上限を超えたら終了コード 1
"""
import argparse
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def chars(path):
    with open(path, encoding="utf-8") as f:
        return len(f.read())


def split_front_matter(text):
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end >= 0:
            return text[4:end], text[end + 4:].lstrip("\n")
    return "", text


def description(front):
    for line in front.splitlines():
        if line.startswith("description:"):
            v = line[len("description:"):].strip()
            return v[1:-1] if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'" else v
    return ""


def measure(skills_dir):
    out = {}
    for skill_md in sorted(glob.glob(os.path.join(skills_dir, "*", "SKILL.md"))):
        d = os.path.dirname(skill_md)
        front, body = split_front_matter(open(skill_md, encoding="utf-8").read())
        refs = {}
        for p in sorted(glob.glob(os.path.join(d, "**", "*.md"), recursive=True)):
            if p != skill_md:
                refs[os.path.relpath(p, d)] = chars(p)
        out[os.path.basename(d)] = {
            "description": len(description(front)),
            "skill_md": len(body),
            "references_total": sum(refs.values()),
            "references": refs,
        }
    return out


def show(data, top):
    for name, m in data.items():
        print(f"## {name}")
        print(f"常に載る      description            {m['description']:>7,} 字")
        print(f"呼び出し時    SKILL.md の本文         {m['skill_md']:>7,} 字")
        print(f"読んだときだけ 資料 {len(m['references'])} ファイルの合計  {m['references_total']:>7,} 字")
        for p, n in sorted(m["references"].items(), key=lambda x: -x[1])[:top]:
            print(f"               {n:>7,} 字  {p}")
        print()


def check(data, budget_path):
    budget = json.load(open(budget_path, encoding="utf-8"))
    errors = []
    for name, limits in budget.get("skills", {}).items():
        m = data.get(name)
        if m is None:
            errors.append(f"{name}: スキルが見つからない")
            continue
        for key in ("description", "skill_md", "references_total"):
            if key in limits and m[key] > limits[key]:
                errors.append(f"{name}: {key} が {m[key]:,} 字で、上限 {limits[key]:,} 字を超えた")
        cap = limits.get("reference_file")
        for p, n in m["references"].items():
            if cap and n > limits.get("reference_file_overrides", {}).get(p, cap):
                errors.append(f"{name}: {p} が {n:,} 字で、1 ファイルの上限を超えた")
    for e in errors:
        print(e, file=sys.stderr)
    if errors:
        print("上限を上げるなら、量が増えても質が上がることを評価で確かめ、理由を tools/skill-budget.json の note に書く。",
              file=sys.stderr)
        return 1
    print("すべて上限の内にある。")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="スキルが文脈に載せる量を、載る時機ごとに数える")
    ap.add_argument("--skills", default=os.path.join(ROOT, ".github", "skills"))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--top", type=int, default=5, help="大きい資料をいくつ出すか")
    ap.add_argument("--check", metavar="BUDGET_JSON", help="上限の設定と比べる")
    a = ap.parse_args(argv)
    data = measure(a.skills)
    if a.check:
        return check(data, a.check)
    if a.json:
        json.dump(data, sys.stdout, ensure_ascii=False, indent=2)
        print()
    else:
        show(data, a.top)
    return 0


if __name__ == "__main__":
    sys.exit(main())
