#!/usr/bin/env python3
"""UTF-8 の本文を読み、機械的に見直せる表現の候補を表示する。

使い方:
    python check_ja.py ファイル                         # 既定の点検
    python check_ja.py --include-lists --long 150 ファイル  # 箇条書きと長い文も見る
    python check_ja.py --summary ファイル               # 候補の種類ごとの件数だけ
    python check_ja.py --medium mail ファイル           # 媒体を指定し、追加の点検も動かす
    python check_ja.py --json ファイル                  # 候補を JSON で出力
    echo "本文" | python check_ja.py -                   # 標準入力から

既定で見るもの：同じ文末の連続、否定の重なり、予告の前置き、機能動詞、敬語の向きと形、
場面しだいの表現、「させていただく」の繰り返し、定型の対比の重なり、評価の結びの重なり、
長い文（--long を指定したとき）。

--medium（mail / chat / doc）を指定すると、既定の点検に次の点検を足す。既定の点検と同じことを
見るものは、既定の点検が拾わなかった箇所だけを足し、同じ箇所を 2 回出さない。
  どの媒体でも：敬語の形と向きの追加分（「ご〜になられる」「拝見させていただく」「伺ってください」
    など）、場面しだいの表現の追加分（「のほう」「こちら〜になります」）、機能動詞の追加分、
    翻訳調の言い回し、ぼかし、読点の多い文、文のつなぎ（「が、」と「の」の連続）、文体の混在、
    中身の薄い語、定型の前置き・結び、語の硬さの混在、ダッシュ、
    長い文（--long を指定しなければ 100 字を超える文）
  mail と chat：本文の中の Markdown の記号（太字、見出し）
  mail と doc：感嘆符の多さ（敬体の文面で）
  doc：太字の多さ

結果は表現の候補であり、正誤や読みやすさの判定ではない。本文は書き換えない。
終了コードは、点検できれば候補の有無にかかわらず 0、本文を読み込めなければ 2。
標準ライブラリだけで動く（Python 3.8 以降）。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional


@dataclass(frozen=True)
class Finding:
    line: int
    category: str
    text: str
    advice: str


MEDIA = ("mail", "chat", "doc")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
NON_PROSE = re.compile(r"^\s*(?:[#>|「『]|[-*+]\s|\d+[.)．]\s)")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]\s|\d+[.)．]\s)")
INLINE_QUOTE = re.compile(r"「[^」]*」|『[^』]*』|`+[^`]+`+")
INLINE_CODE = re.compile(r"`+[^`]+`+")
LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
SENTENCE = re.compile(r"[^。！？!?]+[。！？!?]*")
ENDING = re.compile(r"(と思います|いたします|ございます|ませんでした|ました|でした|ません|ます|です|である|だった|だ)(?:よね|か|よ|ね)?[。！？!?]$")
# 同じ文末とみなす単位：語尾の直前の仮名 2 文字までを含める（「します」「できます」「あります」「ています」を別に数える）
ENDING_KEY = re.compile(r"([ぁ-ゖ]{0,2})(と思います|いたします|ございます|ませんでした|ました|でした|ません|ます|です|である|だった|だ)(?:よね|か|よ|ね)?[。！？!?]$")
NEGATIVE_END = re.compile(r"(?:ません|ない|ないです|なかった|ませんでした|ではない|とは限らない|わけではない)(?:よね|か|よ|ね)?[。！？!?]$")
PREVIEW = re.compile(r"^(?:ここでは|ここからは|この節では|本節では|この章では|本章では|以下では)[^。]*(?:説明|解説|紹介|整理|見て(?:いき|み)|確かめて(?:いき|おき))")
HONORIFIC = re.compile(r"お[一-龠ぁ-ゖ]{1,6}になられ|おっしゃられ|いらっしゃられ|ご覧になられ")
SASETE = re.compile(r"させていただ")
HUMBLE_FOR_OTHERS = re.compile(r"(?:伺っ|拝見し|参っ|申し|存じ)て(?:ください|下さい|いただ)")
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

ADVICE_STRETCHED = "「〜する」などの動詞で直接表せるか確かめてください。制度名や対比の焦点なら残せます。"
ADVICE_HUMBLE = "相手の行為に自分側の行為の形を使っていないか確かめてください。「お尋ねください」「ご覧ください」など相手を立てる形にできるか見てください。"
ADVICE_GO_FOR = "「ご〜できる」「ご〜してください」は自分の行為に使う形です。相手の行為なら「ご利用になれます」「ご確認ください」の形か確かめてください。"
ADVICE_SITUATIONAL = "前に確かめたことの再確認か、目上に向ける語かを確かめてください。場面に合っていれば残せます。"
ADVICE_HONORIFIC = "同じ語に尊敬語を重ねた形か、文脈を確かめてください。"
ADVICE_LONG = "一つの文に話題が二つ以上ないか確かめてください。分けるときは、条件・理由・対比の掛かり先を動かさないでください。"

# ---------------------------------------------------------------- --medium を指定したときに足す点検
# 既定の点検と同じカテゴリのものは、既定の点検が当たった箇所と重なれば出さない。
# 行ごとの点検：（カテゴリ, パターン, 助言）
MEDIUM_LINE_CHECKS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    # 既定の「ご〜できる」「ご〜してください」に、送り仮名のある語（「お待ちして」）と「できない」を足す
    ("敬語の向き", re.compile(
        r"[お御ご][一-龠々]{1,4}(?:[ぁ-ゖ]?[いきぎしちひびみりえけげせてねべめれ]"
        r"(?:でき(?:ます|ません|ない|る)|して(?:ください|下さい))|できない)"
    ), ADVICE_GO_FOR),
    # 既定の謙譲語の点検が拾えていない「伺って」
    ("敬語の向き", re.compile(r"伺って(?:ください|下さい|いただ)"), ADVICE_HUMBLE),
    # 既定の「お〜になられる」に、「ご」「御」で始まる語と、ほかの尊敬語の重ねを足す
    ("敬語の形", re.compile(r"[ご御][一-龠々ぁ-ゖ]{1,6}になられ|召し上がられ|なさられ"), ADVICE_HONORIFIC),
    ("敬語の形", re.compile(r"(?:拝見|拝聴|拝読|拝借)させていただ"),
     "謙譲語に「させていただく」を重ねた形で、くどく読まれることがあります。「拝見します」「拝読しました」で足りるか確かめてください。"),
    ("敬語の形", re.compile(r"ささせて(?:いただ|もら|くだ)"),
     "「話ささせて」のように、さ入れの可能性があります（「話させて」）。文脈と相手の好みを見て確かめてください。"),
    ("場面しだいの表現", re.compile(r"あなたも"), ADVICE_SITUATIONAL),
    ("場面しだいの表現", re.compile(r"(?<![こそあど])のほう(?:は|が|を|に|で|から)"),
     "方向や対比の意味がなければ、「のほう」を外せるか確かめてください。二つを比べる文なら残せます。"),
    ("場面しだいの表現", re.compile(r"(?:こちら|そちら|あちら)が?[^。]{0,12}(?<!こと)(?<!よう)になります"),
     "変化や結果を表すのでなければ、「〜です」「〜でございます」にできるか確かめてください。"),
    # 既定の機能動詞の点検（決まった名詞と「を行う」）に、ほかの漢語と「実施」「行わ」を足す
    ("機能動詞の候補", re.compile(r"[一-龠々]{2,4}を(?:行[いうっわえ]|実施)"), ADVICE_STRETCHED),
    ("翻訳調", re.compile(r"ことが(?:でき|可能)"),
     "「〜することができます」「〜することが可能です」は「〜できます」で足りるか確かめてください。できるかどうかを際立たせる箇所なら残せます。"),
    ("翻訳調", re.compile(r"(?:彼|彼女)(?:は|が|の|に|を)|それら(?:は|が|の|を)"),
     "三人称の代名詞は翻訳調に読まれることがあります。名前や役職で言うか、省けるか確かめてください。"),
    ("翻訳調", re.compile(r"を可能に(?:し|する)|を提供することで"),
     "物を主語にした翻訳調の骨組みかもしれません。「〜を使うと、〜できます」のように、人を主語にして書けるか確かめてください。"),
    ("ぼかし", re.compile(r"かなと思(?:い|う|っ)"),
     "自分の行為や判断を「かなと思います」でぼかしていないか確かめてください。自分で決められることなら言い切れます。"),
    ("ぼかし", re.compile(r"という形(?:に|で|と)"),
     "「という形」が意味を足しているか確かめてください。外して言い切れることがあります。"),
)
NO_CHAIN = re.compile(r"(?:[一-龠々ァ-ヶーA-Za-z0-9]{1,10}の){3,}")
OMOU = re.compile(r"と思います|と思っております")
POLITE_END = re.compile(
    r"(ます|ました|ません|ませんでした|です|でした|でしょう|ましょう|ください|下さい|ございます)(か|ね|よ|よね|が)?$"
)
PLAIN_END = re.compile(r"(である|であった|だ|だった|だろう|ではない|ない|なかった|[うくぐすつぬぶむる]|た)$")
SENTENCE_TAIL = re.compile(r"[。！？!?」』）)\s]+$")
# 中身の薄い語：（語, 何回で候補にするか, 助言）。「重要です」は既定の「重要」系の結びの点検で見る。
FILLER_WORDS: tuple[tuple[str, int, str], ...] = (
    ("大切です", 2, "「大切です」と述べるより、理由や結果を一つ書くほうが伝わるか確かめてください。"),
    ("さまざまな", 2, "中身を具体的に二つほど挙げるか、外せるか確かめてください。"),
    ("様々な", 2, "中身を具体的に二つほど挙げるか、外せるか確かめてください。"),
    ("していきましょう", 1, "呼びかけの念押しになっていないか確かめてください。"),
    ("と言えるでしょう", 1, "根拠があるなら言い切れるか確かめてください。"),
)
BOILERPLATE = re.compile(
    "お役に立てれば幸い|参考になれば幸い|いかがでしたでしょうか|いかがでしたか"
    "|以下にまとめ|以下に示し|まとめると|結論から言うと"
)
FORMAL_WORDS = ("本日", "後ほど", "早急に", "至急", "幸いです", "存じます", "申し上げます", "ございます", "何卒")
# 「ことかと存じます」「精いっぱい」のような改まった言い方には当てない
CASUAL_WORDS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (word, re.compile(pattern)) for word, pattern in (
        ("ちょっと", "ちょっと"), ("すごく", "すごく"), ("めっちゃ", "めっちゃ"), ("やっぱり", "やっぱり"),
        ("ちゃんと", "ちゃんと"), ("じゃあ", "じゃあ"), ("いっぱい", "(?<!精)いっぱい"), ("なので、", "なので、"),
        ("だけど", "だけど"), ("とか", "(?<!こ)とか(?!く)"),
    )
)
BOLD = re.compile(r"\*\*[^*\n]+\*\*")
HEADING = re.compile(r"^#{1,6}\s")
DASH = re.compile(r"—|――")
EXCLAMATION = re.compile(r"[！!]")


def lines_outside_code(text: str) -> Iterator[tuple[int, Optional[str]]]:
    """行番号と行を返す。コードのブロックの行（囲みの記号の行も含む）は None にする。"""
    fence = ""
    for no, raw in enumerate(text.splitlines(), 1):
        marker = FENCE.match(raw)
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = ""
            yield no, None
        elif marker:
            fence = marker[1]
            yield no, None
        else:
            yield no, raw


def prose_lines(text: str, include_lists: bool = False) -> Iterator[tuple[int, str]]:
    for no, raw in lines_outside_code(text):
        if raw is None:
            yield no, ""
        elif include_lists and LIST_ITEM.match(raw):
            yield no, INLINE_QUOTE.sub(" ", LINK.sub(r"\1", LIST_ITEM.sub("", raw, count=1))).strip()
        elif NON_PROSE.match(raw):
            yield no, ""
        else:
            yield no, INLINE_QUOTE.sub(" ", LINK.sub(r"\1", raw)).strip()


def overlaps(taken: list[tuple[str, int, int]], category: str, start: int, end: int) -> bool:
    return any(c == category and start < e and s < end for c, s, e in taken)


def check(
    text: str,
    run_limit: int = 3,
    long_limit: Optional[int] = None,
    include_lists: bool = False,
    medium: Optional[str] = None,
) -> list[Finding]:
    """見直す候補を行番号の順に返す。medium（mail / chat / doc）を渡すと、追加の点検も動かす。"""
    if medium is not None and medium not in MEDIA:
        raise ValueError(f"medium は {' / '.join(MEDIA)} のどれかです: {medium}")
    if long_limit is None:
        long_limit = 100 if medium else 0
    findings: list[Finding] = []
    extra: list[Finding] = []  # --medium で足す候補。同じ行では既定の候補のあとに並べる
    previous = ""
    run = 0
    neg_run, neg_start = 0, 0
    after_break = True
    sasete_lines: list[int] = []
    contrast_lines: list[int] = []
    eval_lines: dict[str, list[int]] = {label: [] for label, _ in EVAL_CLUSTERS}
    prose: list[tuple[int, str]] = []
    styles: list[tuple[int, str]] = []  # （行番号, "polite" か "plain"）
    for no, line in prose_lines(text, include_lists):
        if not line:
            previous, run = "", 0
            neg_run = 0
            after_break = True
            continue
        prose.append((no, line))
        taken: list[tuple[str, int, int]] = []  # この行で候補にした箇所（カテゴリ, 始め, 終わり）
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
        for category, pattern, advice in (
            ("機能動詞の候補", STRETCHED_VERB, ADVICE_STRETCHED),
            ("敬語の向き", HUMBLE_FOR_OTHERS, ADVICE_HUMBLE),
            ("敬語の向き", GO_FOR_OTHERS, ADVICE_GO_FOR),
            ("敬語の形", GO_SARERU,
             "「ご利用される」は尊敬語の重ね、「読まさせて」はさ入れの可能性があります。文脈と相手の好みを見て確かめてください。"),
            ("場面しだいの表現", SITUATIONAL, ADVICE_SITUATIONAL),
            ("敬語の形", HONORIFIC, ADVICE_HONORIFIC),
        ):
            for match in pattern.finditer(line):
                taken.append((category, match.start(), match.end()))
                findings.append(Finding(no, category, match[0], advice))
        if medium:
            for category, pattern, advice in MEDIUM_LINE_CHECKS:
                for match in pattern.finditer(line):
                    if overlaps(taken, category, match.start(), match.end()):
                        continue
                    taken.append((category, match.start(), match.end()))
                    extra.append(Finding(no, category, match[0], advice))
        for sentence in SENTENCE.findall(line):
            s = sentence.strip()
            commas = s.count("、") if medium else 0
            many_commas = commas >= 6 and len(s) > 60
            if long_limit and len(s) > long_limit:
                # 読点の多さは、長い文の候補に添えて 1 件にする
                size = f"{len(s)}字・読点{commas}個" if many_commas else f"{len(s)}字"
                findings.append(Finding(no, "長い文", f"{size}：{s[:30]}…", ADVICE_LONG))
            elif many_commas:
                extra.append(Finding(
                    no, "読点の多い文", f"読点{commas}個：{s[:30]}…",
                    "読点の多い文は、二つに分けられることがあります。項目の列挙なら箇条書きにできるか確かめてください。分けるときは、条件・理由・対比の掛かり先を動かさないでください。",
                ))
            if medium:
                if s.count("が、") >= 2:
                    extra.append(Finding(
                        no, "文のつなぎ", f"「が、」{s.count('が、')}回",
                        "「が、」で文を延ばしていないか確かめてください。逆接でない「が」は、文を切るか「ので」「て」にできます。",
                    ))
                chain = NO_CHAIN.search(s)
                if chain:
                    extra.append(Finding(
                        no, "文のつなぎ", chain[0],
                        "「の」が三つ以上続いています。動詞を使って言い直すか、どれかを省けるか確かめてください。",
                    ))
                tail = SENTENCE_TAIL.sub("", s)
                if s[-1:] in "。！？!?" and POLITE_END.search(tail):
                    styles.append((no, "polite"))
                elif s[-1:] == "。" and PLAIN_END.search(tail):
                    styles.append((no, "plain"))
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
    if medium:
        extra.extend(check_whole(text, medium, prose, styles, findings))
    return sorted(findings + extra, key=lambda finding: finding.line)


def occurrences(prose: list[tuple[int, str]], pattern: re.Pattern[str]) -> list[int]:
    """本文の行で pattern が当たるたびに、その行番号を返す。"""
    return [no for no, line in prose for _ in pattern.finditer(line)]


def check_whole(
    text: str,
    medium: str,
    prose: list[tuple[int, str]],
    styles: list[tuple[int, str]],
    found: list[Finding],
) -> list[Finding]:
    """--medium のときだけ見る、文書全体の数や混ざり方の候補。行は、数が目安に届いた箇所か最初の箇所。"""
    out: list[Finding] = []
    polite = [no for no, kind in styles if kind == "polite"]
    plain = [no for no, kind in styles if kind == "plain"]
    if len(polite) >= 3 and len(plain) >= 2:
        out.append(Finding(
            min(plain if len(plain) <= len(polite) else polite), "文体の混在",
            f"敬体{len(polite)}文・常体{len(plain)}文",
            "「です・ます」と「だ・である」が混ざっている可能性があります。引用や意図した切り替えでなければ、どちらかにそろえられるか確かめてください。",
        ))
    omou = occurrences(prose, OMOU)
    # 同じ行で「〜と思います」の文末の連続を出していれば、回数は重ねて出さない
    if len(omou) >= 3 and not any(
        f.line == omou[2] and f.category == "文末" and "と思います" in f.text for f in found
    ):
        out.append(Finding(
            omou[2], "ぼかし", f"「と思います」{len(omou)}回",
            "自分の行為や確かめた事実まで「と思います」で終えていないか確かめてください。推測や意見の箇所は残してください。",
        ))
    for word, limit, advice in FILLER_WORDS:
        lines = occurrences(prose, re.compile(re.escape(word)))
        if len(lines) >= limit:
            out.append(Finding(lines[limit - 1], "中身の薄い語", f"「{word}」{len(lines)}回", advice))
    seen: set[str] = set()  # 同じ定型句は最初の箇所だけ出す
    for no, line in prose:
        for match in BOILERPLATE.finditer(line):
            if match[0] in seen:
                continue
            seen.add(match[0])
            out.append(Finding(no, "定型の前置き・結び", f"「{match[0]}」", "中身を足していない定型句になっていないか確かめてください。"))
    joined = "\n".join(line for _, line in prose)
    formal = [word for word in FORMAL_WORDS if word in joined]
    casual = [(word, occurrences(prose, pattern)) for word, pattern in CASUAL_WORDS]
    casual = [(word, lines) for word, lines in casual if lines]
    if len(formal) >= 2 and casual:
        out.append(Finding(
            min(lines[0] for _, lines in casual), "語の硬さ", "、".join(word for word, _ in casual),
            f"改まった語（{'、'.join(formal[:3])}）とくだけた語が混ざっています。場面に合わせてどちらかに寄せられるか確かめてください。",
        ))

    # 体裁：コードのブロックの外の行で見る
    layout = [(no, INLINE_CODE.sub(" ", raw)) for no, raw in lines_outside_code(text) if raw is not None]
    bold = [no for no, raw in layout for _ in BOLD.finditer(raw)]
    heading = [no for no, raw in layout if HEADING.match(raw)]
    if medium in ("mail", "chat"):
        if bold or heading:
            out.append(Finding(
                min(bold + heading), "体裁",
                "・".join(part for part, n in ((f"太字{len(bold)}か所", bold), (f"見出し{len(heading)}個", heading)) if n),
                "メールやチャットでは、Markdown の記号がそのまま表示されることがあります。表示される場所を確かめ、記号を外せるか見てください。",
            ))
    elif len(bold) >= 4:
        out.append(Finding(
            bold[3], "体裁", f"太字{len(bold)}か所",
            "太字が多いと、どこも強調されていないのと同じになります。用語の初出など必要な箇所に絞れるか確かめてください。",
        ))
    plain_layout = [(no, INLINE_QUOTE.sub(" ", LINK.sub(r"\1", raw))) for no, raw in layout]
    dash = [no for no, raw in plain_layout if DASH.search(raw)]
    if dash:
        out.append(Finding(
            dash[0], "体裁", "ダッシュ（—）",
            "日本語の実用文ではダッシュをあまり使いません。読点や「。」で切るか、かっこに入れられるか確かめてください。小説や台本なら残せます。",
        ))
    exclamation = [no for no, raw in plain_layout for _ in EXCLAMATION.finditer(raw)]
    if len(exclamation) >= 3 and len(polite) >= 3 and medium != "chat":
        out.append(Finding(
            exclamation[2], "体裁", f"感嘆符{len(exclamation)}個",
            "改まった文面では、感嘆符を控えられるか確かめてください。",
        ))
    return out


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="日本語の文章から、見直す候補を表示します。結果は候補であり、正誤や読みやすさの判定ではありません。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "--medium を指定すると、既定の点検に次の点検を足します。既定の点検と同じ箇所は 2 回出しません。\n"
            "  どの媒体でも：敬語の形と向きの追加分、場面しだいの表現の追加分、機能動詞の追加分、翻訳調、\n"
            "    ぼかし、読点の多い文、文のつなぎ、文体の混在、中身の薄い語、定型の前置き・結び、\n"
            "    語の硬さの混在、ダッシュ、長い文（--long を指定しなければ 100 字を超える文）\n"
            "  mail と chat：本文の中の Markdown の記号（太字、見出し）\n"
            "  mail と doc：感嘆符の多さ（敬体の文面で）\n"
            "  doc：太字の多さ\n"
            "\n"
            "終了コードは、点検できれば候補の有無にかかわらず 0、本文を読み込めなければ 2 です。"
        ),
    )
    parser.add_argument("file", nargs="?", default="-", help="UTF-8 のファイル。省略または - で標準入力")
    parser.add_argument("--json", action="store_true", help="候補を JSON で出力")
    parser.add_argument("--run", type=int, default=3, help="同じ文末が何文続いたら候補にするか（既定 3）")
    parser.add_argument(
        "--long", type=int, default=None,
        help="この字数を超える文を候補にする（既定は見ない。--medium を指定したときは 100。技術文書なら 150 など。0 で見ない）",
    )
    parser.add_argument("--include-lists", action="store_true", help="箇条書きの項目も文として点検する")
    parser.add_argument("--summary", action="store_true", help="候補の種類ごとの件数だけを表示")
    parser.add_argument(
        "--medium", choices=MEDIA, default=None,
        help="媒体。指定すると、追加の点検と媒体ごとの体裁の点検も動かす（既定は指定なしで、追加の点検は動かさない）",
    )
    args = parser.parse_args(argv)
    try:
        text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        parser.exit(2, f"本文を読み込めません: {error}\n")

    long_limit = None if args.long is None else max(0, args.long)
    findings = check(text, max(2, args.run), long_limit, args.include_lists, args.medium)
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
