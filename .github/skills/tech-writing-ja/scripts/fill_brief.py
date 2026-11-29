"""Fill the {...} fields of a review brief and write the result (writes only OUT).

Usage:
  python -I fill_brief.py BRIEF OUT KEY=VALUE [KEY=VALUE ...]

Example:
  python -I fill_brief.py <skill>/review-kit/briefs/viewpoint/technical.md /tmp/brief-K-R1.md \
      文書の名前=第26章 スキル=<skill> プロファイル=docs/tech-writing-profile.md \
      文書=docs/26-kerberos.md 行数=4355 日時=2026-11-29 R=R1 開始行=1 終了行=480 \
      節の範囲=冒頭〜2.3 点検の出力=/tmp/stats-26.txt 結果のパス=/tmp/K-R1.md 作業フォルダー=/tmp

Each KEY replaces the field {KEY}. {行数} is the line count of the whole document,
not of the range. The script stops with an error if any {field} is left unfilled,
so the brief sent to a reviewer never contains a placeholder. Write OUT outside the
document repository (a temporary or scratch folder).
"""
import re
import sys

sys.dont_write_bytecode = True


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    src, out = sys.argv[1], sys.argv[2]
    pairs = {}
    for a in sys.argv[3:]:
        if "=" not in a:
            sys.exit(f"not KEY=VALUE: {a}")
        k, v = a.split("=", 1)
        pairs[k] = v
    with open(src, encoding="utf-8-sig") as f:
        text = f.read().replace("\r\n", "\n")
    for k in sorted(pairs, key=len, reverse=True):
        text = text.replace("{" + k + "}", pairs[k])
    left = sorted(set(re.findall(r"\{([^{}\n`]{1,60})\}", text)))
    if left:
        sys.exit("unfilled fields: " + ", ".join(left))
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("wrote", out)


main()
