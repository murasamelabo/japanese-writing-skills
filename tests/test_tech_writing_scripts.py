"""Smoke tests for the tech-writing-ja scripts.

Run from the repository root:  python -m unittest discover -s tests
The Node.js checker is skipped when node is not installed.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / ".github" / "skills" / "tech-writing-ja"
SCRIPTS = SKILL / "scripts"

SAMPLE = """# 第1章 例

**目次**

- [1. 概要：例の仕組み](#ch01-overview)
- [2. 基本：例の流れ](#ch01-basics)

<a id="ch01-overview" name="ch01-overview"></a>
## 1. 概要：例の仕組み

ここでは DNS の仕組みを説明します。この図には矢印を描いていません。

**図1-1** 例の図

![図1-1 例の図](missing.png)

左から右へたどります。

<a id="ch01-basics" name="ch01-basics"></a>
## 2. 基本：例の流れ

### 2.1 例の節

詳しくは[2.2節](#ch01-overview)を見ます[1]。

## 参考資料

- [1] 例の資料。https://example.com/
- [2] 使っていない資料。https://example.com/2
"""


def run(*args):
    return subprocess.run([*args], capture_output=True, text=True, encoding="utf-8", check=True).stdout


class TechWritingScripts(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.doc = self.dir / "01-sample.md"
        self.doc.write_bytes(SAMPLE.replace("\n", "\r\n").encode("utf-8-sig"))

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def py(self, name, *args):
        return run(sys.executable, "-I", str(SCRIPTS / name), *args)

    def test_doc_stats_reports_format_numbers_and_candidates(self):
        out = self.py("doc_stats.py", str(self.doc))
        self.assertRegex(out, r"chars: \d+")  # 文字数（バイト数ではない）
        self.assertIn("BOM: True", out)
        self.assertIn("LF-only lines: 0", out)
        self.assertIn("unused [2]", out)
        self.assertIn("ここでは DNS", out)
        self.assertIn("図には矢印を描いていません", out)

    def test_doc_links_finds_broken_image_and_title_mismatch(self):
        out = self.py("doc_links.py", str(self.doc), "--root", str(self.dir))
        self.assertIn("missing.png", out)
        self.assertIn("[MISMATCH]", out)
        self.assertIn("TOC entries: 2", out)

    def test_split_ranges_keeps_parts_apart(self):
        out = self.py("split_ranges.py", str(self.doc), "--max", "500")
        self.assertIn("part 1", out)
        self.assertIn("part 2", out)

    def test_inventory_diff_reports_loss(self):
        new = self.dir / "new.md"
        new.write_text(SAMPLE.replace("- [2] 使っていない資料。https://example.com/2\n", ""), encoding="utf-8")
        out = self.py("inventory_diff.py", str(self.doc), str(new))
        self.assertIn("old only: 2", out)

    def test_fill_brief_refuses_unfilled_fields(self):
        brief = SKILL / "review-kit" / "briefs" / "viewpoint" / "structure.md"
        result = subprocess.run([sys.executable, "-I", str(SCRIPTS / "fill_brief.py"), str(brief), str(self.dir / "b.md")],
                                capture_output=True, text=True, encoding="utf-8")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unfilled fields", result.stderr)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_checker_finds_preview_disclaimer_meta_figure_and_acronym(self):
        out = run("node", str(SCRIPTS / "check-tech-writing.mjs"), str(self.doc), "--json")
        items = json.loads(out)["files"][0]["items"]
        for key in ("previewOpen", "figDisclaimer", "metaFigure", "unexpandedAcronyms"):
            self.assertIn(key, items)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_checker_strict_exit_code(self):
        result = subprocess.run(["node", str(SCRIPTS / "check-tech-writing.mjs"), str(self.doc), "--strict"], capture_output=True)
        self.assertEqual(result.returncode, 1)

    def test_review_worklist_lists_targets_and_checks_judgements(self):
        doc = self.dir / "guide.md"
        doc.write_text(
            "# ガイド\n\n## 1. はじめに\n\nこのガイドは開発者向けです。次の内容を順に説明します。\n\n"
            "なお、v1 は終了しました。\n\n429 が返ったときは、数秒待ってから実行し直します。\n"
            "Kakeru は、通知を再送します。\n\n`limit` と `data` を使います。\n\n"
            "```json\n{ \"id\": \"spc_example01\", \"wrapper\": [] }\n```\n",
            encoding="utf-8")
        spec = self.dir / "spec.md"
        spec.write_text("limit は 1〜100。id は spc_ で始まる。\n", encoding="utf-8")
        table = self.dir / "worklist.md"
        self.py("review_worklist.py", str(doc), "--source", str(spec), "--out", str(table))
        text = table.read_text(encoding="utf-8")
        self.assertIn("`data`（一次資料に見つからない）", text)
        self.assertIn("`wrapper`（一次資料に見つからない）", text)
        self.assertNotIn("`limit`（", text)
        self.assertIn("数秒待ってから実行し直します。", text)
        self.assertNotIn("通知を再送します。 |", text)
        self.assertIn("次の内容を順に説明します。", text)
        self.assertIn("［段落の頭］なお、", text)
        result = subprocess.run([sys.executable, "-I", str(SCRIPTS / "review_worklist.py"), "--check", str(table)],
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 1)
        table.write_text(text.replace("|  |\n", "| OK |\n"), encoding="utf-8")
        result = subprocess.run([sys.executable, "-I", str(SCRIPTS / "review_worklist.py"), "--check", str(table)],
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 1)
        self.assertIn("種類のない OK", result.stdout)
        table.write_text(text.replace("|  |\n", "| OK：システム |\n"), encoding="utf-8")
        self.assertIn("すべて埋まって", self.py("review_worklist.py", "--check", str(table)))
        bulk = "## 4 回目\n\n| # | 行 | 対象 | 判断 |\n|---|---|---|---|\n" + "".join(
            f"| {n} | {n} | 文 {n} | OK：予告ではない |\n" for n in range(1, 6))
        table.write_text(bulk, encoding="utf-8")
        result = subprocess.run([sys.executable, "-I", str(SCRIPTS / "review_worklist.py"), "--check", str(table)],
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 1)
        self.assertIn("一括で埋めた疑い", result.stdout)
        other = self.dir / "other.md"
        other.write_text("# 別\n", encoding="utf-8")
        result = subprocess.run([sys.executable, "-I", str(SCRIPTS / "review_worklist.py"), str(other), "--out", str(table)],
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 2)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_checker_blog_genre_relaxes_lesson_tone_and_first_preview(self):
        doc = self.dir / "blog.md"
        doc.write_text("# 題\n\nこの記事では、例の使い方を紹介します。\n\n## 1. 使う\n\n一緒に試してみましょう。\n\n## 2. 詳しく\n\nここでは、設定を説明します。\n", encoding="utf-8")
        tech = json.loads(run("node", str(SCRIPTS / "check-tech-writing.mjs"), str(doc), "--json"))["summary"]
        blog = json.loads(run("node", str(SCRIPTS / "check-tech-writing.mjs"), str(doc), "--json", "--genre", "blog"))["summary"]
        self.assertGreaterEqual(tech["lessonTone"], 1)
        self.assertEqual(blog["lessonTone"], 0)
        self.assertEqual(tech["previewOpen"], 2)
        self.assertEqual(blog["previewOpen"], 1)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_checker_finds_navigation_only_sentences(self):
        doc = self.dir / "nav.md"
        doc.write_text("# 題\n\n## 1. 概要\n\n複製は名前付けコンテキストごとに行われます。詳しくは[3.2 節](#a)で説明します。\n\n"
                       "- 衝突の解決は後述します。\n\n[2.1 節](#b)で説明したとおり、通知は既定で 15 秒後に送られます。\n",
                       encoding="utf-8")
        summary = json.loads(run("node", str(SCRIPTS / "check-tech-writing.mjs"), str(doc), "--json"))["summary"]
        self.assertEqual(summary["navOnly"], 2)

    def test_review_worklist_blog_genre_adds_seventh_pass(self):
        doc = self.dir / "blog.md"
        doc.write_text("# これ1本で完全マスター\n\n効果は絶大でした。\n\n## 参考資料\n\n- https://example.com/a?utm_source=x\n", encoding="utf-8")
        table = self.dir / "blog.worklist.md"
        self.py("review_worklist.py", str(doc), "--genre", "blog", "--out", str(table))
        text = table.read_text(encoding="utf-8")
        self.assertIn("7 回目", text)
        self.assertIn("［強い評価］効果は絶大でした。", text)
        self.assertIn("［参考資料］https://example.com/a?utm_source=x", text)

    def test_review_worklist_devdocs_genre_lists_endpoints(self):
        doc = self.dir / "api.md"
        doc.write_text(
            "# API リファレンス\n\n## GET /v1/spaces\n\n施設の一覧を返します。\n\n"
            "## POST /v1/reservations\n\n予約を作ります。\n", encoding="utf-8")
        table = self.dir / "api.worklist.md"
        self.py("review_worklist.py", str(doc), "--genre", "devdocs", "--out", str(table))
        text = table.read_text(encoding="utf-8")
        self.assertIn("7 回目　開発者ドキュメントの観点", text)
        self.assertIn("［エンドポイント］GET /v1/spaces", text)
        self.assertIn("［エンドポイント］POST /v1/reservations", text)
        self.assertIn("片付ける", text)

    def test_review_worklist_report_genre_adds_report_pass(self):
        doc = self.dir / "investigation.md"
        doc.write_text(
            "# 調査\n\n## 1. 要約\n\n表示は 2.1 秒から 4.3 秒に延びました。改善の幅は推定で 1 秒です。\n\n"
            "## 2. 原因\n\n遅さの原因は画像の大きさです。\n\n"
            "## 3. 対策\n\n| 対策 | 担当 | 期限 |\n|---|---|---|\n| 手順を徹底する |  | 12-01 |\n\n"
            "## 4. 判断していただきたいこと\n\n- A/B テストを止めてよいか\n", encoding="utf-8")
        table = self.dir / "investigation.worklist.md"
        self.py("review_worklist.py", str(doc), "--genre", "report", "--out", str(table))
        text = table.read_text(encoding="utf-8")
        self.assertIn("7 回目　調査・分析レポートの観点", text)
        self.assertIn("［要約の数］表示は 2.1 秒から 4.3 秒に延びました。", text)
        self.assertNotIn("［要約の数］改善の幅は推定", text)
        self.assertIn("［原因の言い切り］遅さの原因は画像の大きさです。", text)
        self.assertIn("［人に頼る対策］", text)
        self.assertIn("［対策の表の空欄］", text)
        self.assertIn("［判断事項］", text)
        self.assertIn("原因に見えて違ったもの", text)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_checker_finds_run_in_labels_but_not_sentences(self):
        doc = self.dir / "labels.md"
        doc.write_text("# 題\n\n**結論。** 遅くなっています。\n\n目的。原因を調べます。\n\nレスポンスの例です。枠は 30 分です。\n\n宛先：事業部長\n", encoding="utf-8")
        out = json.loads(run("node", str(SCRIPTS / "check-tech-writing.mjs"), str(doc), "--json"))
        self.assertEqual(out["summary"]["runInLabel"], 2)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_checker_report_genre_allows_humble_forms(self):
        doc = self.dir / "upward.md"
        doc.write_text("# 報告\n\n12 月 1 日に反映いたします。\n", encoding="utf-8")
        tech = json.loads(run("node", str(SCRIPTS / "check-tech-writing.mjs"), str(doc), "--json"))["summary"]
        report = json.loads(run("node", str(SCRIPTS / "check-tech-writing.mjs"), str(doc), "--json", "--genre", "report"))["summary"]
        self.assertEqual(tech["keigo"], 1)
        self.assertEqual(report["keigo"], 0)


if __name__ == "__main__":
    unittest.main()
