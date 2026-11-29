#!/usr/bin/env python3
"""UTF-8 の本文を読み、機械的に見直せる表現の候補を表示する。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class Finding:
    line: int
    category: str
    text: str
    advice: str


FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
NON_PROSE = re.compile(r"^\s*(?:[#>|「『]|[-*+]\s|\d+[.)．]\s)")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]\s|\d+[.)．]\s)")
INLINE_QUOTE = re.compile(r"「[^」]*」|『[^』]*』|`+[^`]+`+")
LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
SENTENCE = re.compile(r"[^。！？!?]+[。！？!?]*")
ENDING = re.compile(r"(と思います|いたします|ございます|ませんでした|ました|でした|ません|ます|です|である|だった|だ)(?:よね|か|よ|ね)?[。！？!?]$")
# 同じ文末とみなす単位：語尾の直前の仮名 2 文字までを含める（「します」「できます」「あります」「ています」を別に数える）
ENDING_KEY = re.compile(r"([ぁ-ゖ]{0,2})(と思います|いたします|ございます|ませんでした|ました|でした|ません|ます|です|である|だった|だ)(?:よね|か|よ|ね)?[。！？!?]$")
NEGATIVE_END = re.compile(r"(?:ません|ない|ないです|なかった|ませんでした|ではない|とは限らない|わけではない)(?:よね|か|よ|ね)?[。！？!?]$")
PREVIEW = re.compile(r"^(?:ここでは|ここからは|この節では|本節では|この章では|本章では|以下では)[^。]*(?:説明|解説|紹介|整理|見て(?:いき|み)|確かめて(?:いき|おき))")
HONORIFIC = re.compile(r"お[一-龠ぁ-ゖ]{1,6}になられ|おっしゃられ|いらっしゃられ|ご覧になられ")
SASETE = re.compile(r"させていただ")
HUMBLE_FOR_OTHERS = re.compile(r"(?:伺|拝見し|参っ|申し|存じ)て(?:ください|下さい|いただ)")
GO_FOR_OTHERS = re.compile(r"[お御ご][一-龠]{1,4}(?:でき(?:ます|ません|る)|して(?:ください|下さい))")
GO_SARERU = re.compile(r"ご[一-龠]{2,4}され(?:る|ます|ました|て)|[かがたなばまらわ]させて(?:いただ|もら|くだ)")
SITUATIONAL = re.compile(r"よろしかったでしょうか|ご苦労(?:さま|様)|あなた(?:は|が|の|に|を)")
STRETCHED_VERB = re.compile(
    r"(?:確認|検討|説明|入力|設定|変更|修正|訂正|削除|選択|送信|提出|共有|調整|検証|評価|分析|調査|把握|整理|管理|制御|保護|制限)"
    r"を行(?:う|い|った|います|いました|えば)"
)
CONTRAST_TEMPLATE = re.compile(r"単なる[^。！？!?]{1,30}ではなく|にとどまらず")
EVAL_CLUSTERS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("重要", re.compile(r"重要(?:です|になります|となります)")),
    ("注目", re.compile(r"注目(?:です|されます|したい(?:点|ところ|更新)?です)")),
    ("確認が必要", re.compile(r"確認(?:する必要があります|が必要です)")),
)


def prose_lines(text: str, include_lists: bool = False) -> Iterator[tuple[int, str]]:
    fence = ""
    for no, raw in enumerate(text.splitlines(), 1):
        marker = FENCE.match(raw)
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = ""
            yield no, ""
        elif marker:
            fence = marker[1]
            yield no, ""
        elif include_lists and LIST_ITEM.match(raw):
            yield no, INLINE_QUOTE.sub(" ", LINK.sub(r"\1", LIST_ITEM.sub("", raw, count=1))).strip()
        elif NON_PROSE.match(raw):
            yield no, ""
        else:
            yield no, INLINE_QUOTE.sub(" ", LINK.sub(r"\1", raw)).strip()


def check(text: str, run_limit: int = 3, long_limit: int = 0, include_lists: bool = False) -> list[Finding]:
    findings: list[Finding] = []
    previous = ""
    run = 0
    neg_run, neg_start = 0, 0
    after_break = True
    sasete_lines: list[int] = []
    contrast_lines: list[int] = []
    eval_lines: dict[str, list[int]] = {label: [] for label, _ in EVAL_CLUSTERS}
    for no, line in prose_lines(text, include_lists):
        if not line:
            previous, run = "", 0
            neg_run = 0
            after_break = True
            continue
        if after_break and PREVIEW.search(line):
            findings.append(Finding(
                no, "予告の前置き", PREVIEW.search(line)[0],
                "見出しや目次で構造が伝わるなら、予告を省いて要点から書けるか確かめてください。AI 自身の返答で自分の行為を述べる場合は残せます。",
            ))
        after_break = False
        sasete_lines.extend(no for _ in SASETE.finditer(line))
        contrast_lines.extend(no for _ in CONTRAST_TEMPLATE.finditer(line))
        for label, pattern in EVAL_CLUSTERS:
            eval_lines[label].extend(no for _ in pattern.finditer(line))
        for match in STRETCHED_VERB.finditer(line):
            findings.append(Finding(
                no, "機能動詞の候補", match[0],
                "「〜する」などの動詞で直接表せるか確かめてください。制度名や対比の焦点なら残せます。",
            ))
        for match in HUMBLE_FOR_OTHERS.finditer(line):
            findings.append(Finding(
                no, "敬語の向き", match[0],
                "相手の行為に自分側の行為の形を使っていないか確かめてください。「お尋ねください」「ご覧ください」など相手を立てる形にできるか見てください。",
            ))
        for match in GO_FOR_OTHERS.finditer(line):
            findings.append(Finding(
                no, "敬語の向き", match[0],
                "「ご〜できる」「ご〜してください」は自分の行為に使う形です。相手の行為なら「ご利用になれます」「ご確認ください」の形か確かめてください。",
            ))
        for match in GO_SARERU.finditer(line):
            findings.append(Finding(
                no, "敬語の形", match[0],
                "「ご利用される」は尊敬語の重ね、「読まさせて」はさ入れの可能性があります。文脈と相手の好みを見て確かめてください。",
            ))
        for match in SITUATIONAL.finditer(line):
            findings.append(Finding(
                no, "場面しだいの表現", match[0],
                "前に確かめたことの再確認か、目上に向ける語かを確かめてください。場面に合っていれば残せます。",
            ))
        for match in HONORIFIC.finditer(line):
            findings.append(Finding(
                no, "敬語の形", match[0],
                "同じ語に尊敬語を重ねた形か、文脈を確かめてください。",
            ))
        for sentence in SENTENCE.findall(line):
            s = sentence.strip()
            if long_limit and len(s) > long_limit:
                findings.append(Finding(
                    no, "長い文", f"{len(s)}字：{s[:30]}…",
                    "一つの文に話題が二つ以上ないか確かめてください。分けるときは、条件・理由・対比の掛かり先を動かさないでください。",
                ))
            if NEGATIVE_END.search(s):
                if neg_run == 0:
                    neg_start = no
                neg_run += 1
                if neg_run == 3:
                    findings.append(Finding(
                        neg_start, "否定の重なり", "否定で終わる文が3文連続",
                        "言いたいことを肯定の形で先に書けるか確かめてください。誤解を退ける否定と、部分否定・全部否定の区別は残してください。",
                    ))
            elif ENDING.search(s):
                neg_run = 0
            key_match = ENDING_KEY.search(s)
            if key_match is None:
                previous, run = "", 0
                continue
            key = key_match[1] + key_match[2]
            run = run + 1 if key == previous else 1
            previous = key
            if run == run_limit:
                findings.append(Finding(
                    no, "文末", f"「{key}」が{run_limit}文連続",
                    "読みにくいかを確認してください。文末を散らすためだけに意味を変えないでください。",
                ))
    if len(sasete_lines) >= 2:
        findings.append(Finding(
            sasete_lines[1], "敬語の繰り返し", f"「させていただく」{len(sasete_lines)}回",
            "一つずつ許可や恩恵の意味を確認し、必要な箇所は残してください。",
        ))
    if len(contrast_lines) >= 2:
        findings.append(Finding(
            contrast_lines[1], "定型対比の重なり", f"対比の定型表現が{len(contrast_lines)}回",
            "誤認を退ける箇所を残し、ほかは具体的な内容で書けないか確かめてください。",
        ))
    for label, lines in eval_lines.items():
        if len(lines) >= 3:
            findings.append(Finding(
                lines[2], "表現の重なり", f"「{label}」系の結びが{len(lines)}回",
                "対象に合う具体的な動詞や影響の記述に言い分けられるか確かめてください。規程などで揃える箇所は残してください。",
            ))
    return sorted(findings, key=lambda finding: finding.line)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="日本語の文章から、見直す候補を表示します。")
    parser.add_argument("file", nargs="?", default="-", help="UTF-8 のファイル。省略または - で標準入力")
    parser.add_argument("--json", action="store_true", help="候補を JSON で出力")
    parser.add_argument("--run", type=int, default=3, help="同じ文末が何文続いたら候補にするか（既定 3）")
    parser.add_argument("--long", type=int, default=0, help="この字数を超える文を候補にする（既定 0 は見ない。技術文書なら 150 など）")
    parser.add_argument("--include-lists", action="store_true", help="箇条書きの項目も文として点検する")
    parser.add_argument("--summary", action="store_true", help="候補の種類ごとの件数だけを表示")
    args = parser.parse_args(argv)
    try:
        text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        parser.exit(2, f"本文を読み込めません: {error}\n")

    findings = check(text, max(2, args.run), max(0, args.long), args.include_lists)
    if args.json:
        print(json.dumps([asdict(finding) for finding in findings], ensure_ascii=False))
    elif args.summary:
        counts: dict[str, int] = {}
        for finding in findings:
            counts[finding.category] = counts.get(finding.category, 0) + 1
        print(f"見直す候補: {len(findings)}件（正誤や読みやすさの判定ではありません）")
        for category, count in counts.items():
            print(f"- {category}: {count}件")
    else:
        print(f"見直す候補: {len(findings)}件（正誤や読みやすさの判定ではありません）")
        for finding in findings:
            print(f"- {finding.line}行目 [{finding.category}] {finding.text}：{finding.advice}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
