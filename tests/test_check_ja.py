import importlib.util
import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / ".github"
    / "skills"
    / "japanese-context-writing"
    / "scripts"
    / "check_ja.py"
)
spec = importlib.util.spec_from_file_location("check_ja", SCRIPT)
assert spec is not None and spec.loader is not None
check_ja = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = check_ja
spec.loader.exec_module(check_ja)


class CheckDraftTests(unittest.TestCase):
    def test_double_honorific_candidates(self):
        findings = check_ja.check("部長がお読みになられました。\n先生がおっしゃられたとおりです。")
        self.assertEqual([(f.line, f.text) for f in findings], [(1, "お読みになられ"), (2, "おっしゃられ")])
        self.assertEqual(check_ja.check("お伺いします。先生はお読みになっていらっしゃいます。"), [])

    def test_ending_runs_stop_at_separators(self):
        lines = "資料を作成します。\n明日送付します。\nその後に確認します。"
        findings = check_ja.check(lines)
        self.assertEqual([(f.line, f.category) for f in findings], [(3, "文末")])
        self.assertEqual(check_ja.check(lines.replace("明日", "\n明日")), [])
        self.assertEqual(check_ja.check(lines.replace("その後", "# 見出し\nその後")), [])

    def test_second_sasete_is_only_a_candidate(self):
        findings = check_ja.check("予約させていただきます。\n会議室を利用させていただきます。")
        self.assertEqual([(f.line, f.category) for f in findings], [(2, "敬語の繰り返し")])
        self.assertIn("必要な箇所は残してください", findings[0].advice)
        self.assertEqual(check_ja.check("会議室を利用させていただきます。"), [])

    def test_quoted_and_sample_text(self):
        text = (
            "> お読みになられました。\n"
            "「おっしゃられた」ではなく「おっしゃった」と書きました。\n"
            "~~~~text\n"
            "おっしゃられた。\n"
            "~~~\n"
            "おっしゃられた。\n"
            "~~~~\n"
            "| おっしゃられた | させていただきます |"
        )
        self.assertEqual(check_ja.check(text), [])

    def test_report_line_after_fenced_block(self):
        findings = check_ja.check("```text\nお読みになられました。\n```\nおっしゃられたのですか。")
        self.assertEqual([(f.line, f.text) for f in findings], [(4, "おっしゃられ")])

    def test_stretched_verb_and_repetition_candidates(self):
        single = "単なる通知ではなく、手順の案内です。\n対象を確認する必要があります。"
        self.assertEqual(check_ja.check(single), [])
        repeated = (
            "設定の変更を行います。\n"
            "単なる高速化ではなく、自動化の拡張です。\n"
            "調査にとどまらず、修復も支援します。\n"
            "権限の棚卸しが重要です。\n"
            "監査ログの保持も重要です。\n"
            "解除条件の設計も重要になります。\n"
        )
        findings = check_ja.check(repeated)
        self.assertEqual(
            [(f.line, f.category, f.text) for f in findings],
            [
                (1, "機能動詞の候補", "変更を行い"),
                (3, "定型対比の重なり", "対比の定型表現が2回"),
                (6, "表現の重なり", "「重要」系の結びが3回"),
            ],
        )
        self.assertEqual(check_ja.check("「設定の変更を行います」と表示されます。"), [])

    def test_file_json_and_no_rewrite(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "draft.txt"
            body = "先生がお読みになられました。\n"
            path.write_text(body, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", str(SCRIPT), "--json", str(path)],
                capture_output=True, encoding="utf-8", check=True,
            )
            finding, = json.loads(result.stdout)
            self.assertEqual((finding["line"], finding["category"]), (1, "敬語の形"))
            self.assertEqual(path.read_text(encoding="utf-8"), body)

    def test_invalid_input_fails_without_result(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "not-utf8.txt"
            path.write_bytes(b"\xff")
            result = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", str(SCRIPT), "--json", str(path)],
                capture_output=True, encoding="utf-8",
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("本文を読み込めません", result.stderr)
            self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()



class TermsScriptTest(unittest.TestCase):
    """terms.py のうち、ネットワークを使わない部分。"""

    SCRIPT = Path(__file__).resolve().parents[1] / ".github/skills/japanese-context-writing/scripts/terms.py"

    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.store = self.dir / "store"
        self.doc = self.dir / "doc.md"
        self.doc.write_text("決めた作業窓に収める。作業窓を延ばさない。管理の足場を作る。管理の足場・最小の制限。\n"
                            "```\n作業窓 作業窓 作業窓\n```\n`制御面` `制御面`\nアカウント アカウント\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_terms(self, *args, shared=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith("JAPANESE_WRITING_")}
        extra = ["--shared", str(shared)] if shared else []
        return subprocess.run([sys.executable, "-I", str(self.SCRIPT), "--store", str(self.store), *extra, *args],
                              capture_output=True, text=True, encoding="utf-8", env=env)

    def test_extract_lists_kanji_compounds_outside_code(self):
        rows = dict((w, int(n)) for n, w in (l.split("\t")[:2] for l in self.run_terms("extract", str(self.doc)).stdout.splitlines()))
        self.assertEqual(rows.get("作業窓"), 2)        # コードのブロックの中は数えない
        self.assertEqual(rows.get("管理の足場"), 2)    # 「・」で語をつながない
        self.assertNotIn("制御面", rows)              # インラインのコードは数えない
        self.assertNotIn("アカウント", rows)          # 漢字を含まない語は候補にしない

    def test_dictionary_check_and_extract_skip_decided_terms(self):
        self.run_terms("add", "作業窓", "--decision", "replace", "--prefer", "作業時間", "--evidence", "Qiita 9 対 3,479")
        self.run_terms("add", "管理の足場", "--decision", "keep")
        r = self.run_terms("check", str(self.doc))
        self.assertEqual(r.returncode, 1)              # 置き換える語があれば 1
        self.assertIn("1\t作業窓\t置き換える\t作業時間", r.stdout)
        self.assertNotIn("管理の足場", r.stdout)       # 残すと決めた語は挙げない
        self.assertNotIn("作業窓", self.run_terms("extract", str(self.doc)).stdout)

    def test_count_stops_until_the_genre_is_confirmed_then_uses_cache(self):
        r = self.run_terms("count", "--genre", "tech", "作業窓")
        self.assertEqual(r.returncode, 3)
        self.assertIn("sources --confirm tech", r.stderr)
        self.store.mkdir(exist_ok=True)
        (self.store / "counts.tsv").write_text("語\t参照元\t件数\t日付\n作業窓\tqiita\t9\t2026-12-05\n", encoding="utf-8")
        self.run_terms("sources", "--set", "tech=qiita")
        r = self.run_terms("count", "--genre", "tech", "作業窓")
        self.assertEqual(r.returncode, 0)
        self.assertIn("作業窓\t9", r.stdout)          # キャッシュから返し、外部を引かない
        self.assertIn("確かめ済み", self.run_terms("sources", "--genre", "tech").stdout)

    def test_bccwj_needs_license_confirmation_and_is_gitignored(self):
        r = self.run_terms("count", "--sources", "bccwj", "要望")
        self.assertEqual(r.returncode, 3)
        self.assertIn("CC BY-NC-ND", r.stderr)
        self.run_terms("sources", "--genre", "general")
        self.run_terms("add", "作業窓", "--decision", "replace", "--prefer", "作業時間")
        self.assertIn("bccwj/", (self.store / ".gitignore").read_text(encoding="utf-8"))

    def test_export_prh_writes_replacement_rules(self):
        self.run_terms("add", "作業窓", "--decision", "replace", "--prefer", "作業時間", "--by", "依頼者")
        self.run_terms("add", "追い出し", "--decision", "keep")
        out = self.dir / "prh.yml"
        self.run_terms("export-prh", str(out))
        text = out.read_text(encoding="utf-8")
        self.assertIn('expected: "作業時間"', text)
        self.assertIn('pattern: "作業窓"', text)
        self.assertNotIn("追い出し", text)

    def test_registered_terms_can_be_changed_with_history(self):
        self.run_terms("add", "作業窓", "--decision", "replace", "--prefer", "作業時間")
        r = self.run_terms("add", "作業窓", "--decision", "keep")
        self.assertEqual(r.returncode, 2)              # 登録済みの語は add で上書きしない
        self.run_terms("update", "作業窓", "--prefer", "メンテナンス期間", "--by", "依頼者", "--reason", "保守の枠")
        self.assertIn("作業窓\t置き換える\tメンテナンス期間", self.run_terms("list").stdout)
        r = self.run_terms("update", "作業窓", "--prefer", "")
        self.assertEqual(r.returncode, 2)              # 置き換えるのに推奨の語がない変更は受け付けない
        self.run_terms("update", "作業窓", "--rename", "作業ウィンドウ")
        self.run_terms("remove", "作業ウィンドウ", "--reason", "試し")
        self.assertEqual(self.run_terms("list").stdout, "")
        history = self.run_terms("list", "--history", "作業窓").stdout
        self.assertIn("推奨：作業時間 → メンテナンス期間", history)
        self.assertIn("保守の枠", history)
        self.assertIn("語：作業窓 → 作業ウィンドウ", history)

    def test_pending_lists_ask_terms_one_at_a_time_by_frequency(self):
        self.run_terms("add", "作業窓", "--decision", "ask", "--prefer", "作業時間", "--evidence", "Qiita 9 対 3,479")
        self.run_terms("add", "管理の足場", "--decision", "ask", "--prefer", "管理環境")
        self.run_terms("add", "制御面", "--decision", "ask")      # 本文（コードの外）にない語は聞かない
        out = self.run_terms("pending", str(self.doc)).stdout
        self.assertTrue(out.startswith("語：作業窓") or out.startswith("語：管理の足場"))
        self.assertIn("出現：2 回、1 文書", out)
        self.assertIn("例：", out)
        self.assertIn("ほかに 1 語", out)
        self.assertNotIn("制御面", out)
        self.run_terms("update", "作業窓", "--decision", "replace", "--by", "依頼者")
        self.assertNotIn("ほかに", self.run_terms("pending", str(self.doc)).stdout)

    def test_project_terms_override_shared_terms(self):
        shared = self.dir / "shared"
        t = lambda *a: self.run_terms(*a, shared=shared)
        t("add", "作業窓", "--decision", "replace", "--prefer", "作業時間", "--scope", "shared")
        t("add", "管理の足場", "--decision", "replace", "--prefer", "管理環境", "--scope", "shared")
        r = t("add", "作業窓", "--decision", "keep", "--evidence", "この本では残す")
        self.assertIn("共通の辞書にもある", r.stderr)
        hits = t("check", str(self.doc)).stdout
        self.assertNotIn("作業窓", hits)                      # プロジェクトの「残す」が優先
        self.assertIn("管理の足場", hits)                      # 共通の語はどのプロジェクトにも当たる
        self.assertIn("作業窓\t残す\t\t\tこの本では残す\t\t", t("list").stdout)
        self.assertIn("\tプロジェクト", t("list").stdout)
        # 語のある層を変える。共通にしかない語をプロジェクトの層で変えようとすると、上書きの仕方を示して止まる
        self.assertIn("（共通）", t("update", "管理の足場", "--prefer", "管理用の環境").stdout)
        r = t("update", "管理の足場", "--prefer", "管理基盤", "--scope", "project")
        self.assertEqual(r.returncode, 2)
        self.assertIn("add --scope project", r.stderr)
        # プロジェクトの語を消すと、共通の判断に戻る
        t("remove", "作業窓")
        self.assertIn("作業窓\t置き換える\t作業時間", t("list").stdout)
        # プロジェクトで決めた語を、共通へ移す
        t("add", "筋書き", "--decision", "replace", "--prefer", "シナリオ")
        self.assertIn("共通の辞書へ移した", t("promote", "筋書き").stdout)
        self.assertIn("筋書き", t("list", "--scope", "shared").stdout)
        self.assertNotIn("筋書き", t("list", "--scope", "project").stdout)
        self.assertIn("promote", t("list", "--history", "筋書き").stdout)
        # 共通の場所を決めていなければ、共通の層は使えない
        r = self.run_terms("add", "時間割", "--decision", "keep", "--scope", "shared")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("JAPANESE_WRITING_SHARED", r.stderr)

    def test_counts_cache_is_shared_across_projects(self):
        shared = self.dir / "shared"
        shared.mkdir()
        (shared / "counts.tsv").write_text("語\t参照元\t件数\t日付\n作業窓\tqiita\t9\t2026-12-05\n", encoding="utf-8")
        self.store.mkdir()
        (self.store / "counts.tsv").write_text("語\t参照元\t件数\t日付\n作業窓\tqiita\t5\t2026-01-01\n", encoding="utf-8")
        r = self.run_terms("count", "--sources", "qiita", "作業窓", shared=shared)   # キャッシュから返し、外部を引かない
        self.assertIn("作業窓\t9", r.stdout)
        self.assertIn("\t5\t", (self.store / "counts.tsv").read_text(encoding="utf-8"))   # プロジェクトには書かない
        self.assertIn("\t9\t", (shared / "counts.tsv").read_text(encoding="utf-8"))

    def test_compare_decides_only_clear_differences_and_unconfirmed_terms_are_listed(self):
        self.store.mkdir()
        (self.store / "counts.tsv").write_text(
            "語\t参照元\t件数\t日付\n"
            "作業窓\tqiita\t9\t2026-12-05\n作業窓\tmslearn\t0\t2026-12-05\n"
            "作業時間\tqiita\t3479\t2026-12-05\n作業時間\tmslearn\t1024\t2026-12-05\n"
            "管理の足場\tqiita\t3\t2026-12-05\n管理の足場\tmslearn\t0\t2026-12-05\n"
            "管理環境\tqiita\t560\t2026-12-05\n管理環境\tmslearn\t40\t2026-12-05\n", encoding="utf-8")
        # すべての参照元で 5 倍以上、50 件以上なら、件数だけで直してよい（外部は引かない）
        r = self.run_terms("compare", "--sources", "qiita,mslearn", "作業窓", "作業時間", "--record")
        self.assertEqual(r.returncode, 0)
        self.assertIn("差がはっきりしている → 作業時間", r.stdout)
        self.assertIn("Qiita 9 対 3,479、Microsoft Learn 0 対 1,024（作業時間）", r.stdout)
        # 一つの参照元で 50 件に届かなければ決めず、要確認として書く
        r = self.run_terms("compare", "--sources", "qiita,mslearn", "管理の足場", "管理環境", "--record")
        self.assertEqual(r.returncode, 1)
        self.assertIn("決まらない", r.stdout)
        listed = self.run_terms("list").stdout
        self.assertIn("作業窓\t置き換える\t作業時間", listed)
        self.assertIn("\tコーパス\t", listed)
        self.assertIn("管理の足場\t要確認\t管理環境", listed)
        self.assertIn("語：管理の足場", self.run_terms("pending", str(self.doc)).stdout)
        # 件数で直した語は、依頼者が確かめるまで「未確認」として出る
        self.doc.write_text("決めた作業時間に収める。作業時間を延ばさない。作業窓が一つ残る。\n", encoding="utf-8")
        out = self.run_terms("pending", "--unconfirmed", str(self.doc)).stdout
        self.assertIn("語：作業窓 → 作業時間（件数で直した。依頼者は未確認）", out)
        self.assertIn("直した後の語 2 回、直していない元の語 1 回", out)
        self.assertNotIn("管理の足場", out)
        self.run_terms("update", "作業窓", "--by", "依頼者", "--reason", "件数で直した語を確かめた")
        self.assertIn("未確認の語はない", self.run_terms("pending", "--unconfirmed", str(self.doc)).stdout)

    def test_compare_pairs_judges_all_pairs_in_one_call(self):
        self.store.mkdir()
        (self.store / "counts.tsv").write_text(
            "語\t参照元\t件数\t日付\n"
            "作業窓\tqiita\t9\t2026-12-05\n作業窓\tmslearn\t0\t2026-12-05\n"
            "作業時間\tqiita\t3479\t2026-12-05\n作業時間\tmslearn\t1024\t2026-12-05\n"
            "管理の足場\tqiita\t3\t2026-12-05\n管理の足場\tmslearn\t0\t2026-12-05\n"
            "管理環境\tqiita\t560\t2026-12-05\n管理環境\tmslearn\t40\t2026-12-05\n", encoding="utf-8")
        pairs = self.dir / "pairs.tsv"
        pairs.write_text("作業窓\t作業時間\n# メモの行は飛ばす\n\n管理の足場\t管理環境\n", encoding="utf-8")
        r = self.run_terms("compare", "--sources", "qiita,mslearn", "--pairs", str(pairs), "--record")
        self.assertEqual(r.returncode, 1)                      # 決まらない組がある
        self.assertIn("作業窓\t直してよい\t作業時間", r.stdout)
        self.assertIn("管理の足場\t決まらない\t管理環境", r.stdout)
        self.assertIn("直してよい 1 組、決まらない 1 組", r.stderr)
        listed = self.run_terms("list").stdout
        self.assertIn("作業窓\t置き換える\t作業時間", listed)
        self.assertIn("管理の足場\t要確認\t管理環境", listed)

    def test_import_adds_only_new_terms(self):
        sample = self.dir / "sample.tsv"
        sample.write_text("語\t判断\t推奨\tジャンル\t根拠\t決めた人\t日付\n"
                          "作業窓\treplace\t作業時間\ttech\tQiita 9 対 3,479\t見本の作者\t2026-12-05\n"
                          "陳情\treplace\t要望\ttech\t\t見本の作者\t2026-12-05\n"
                          "壊れた行\treplace\t\t\t\t\t\n", encoding="utf-8")
        self.run_terms("add", "作業窓", "--decision", "keep")
        out = self.run_terms("import", str(sample)).stdout
        self.assertIn("取り込んだ：1 語", out)
        self.assertIn("飛ばした：2 語", out)
        listed = self.run_terms("list").stdout
        self.assertIn("作業窓\t残す", listed)                 # 登録済みの語は変えない
        self.assertIn("陳情\t置き換える\t要望\ttech\t\t見本の作者", listed)
        self.assertIn("sample.tsv から取り込み", self.run_terms("list", "--history", "陳情").stdout)
        counts = self.dir / "counts.tsv"
        counts.write_text("語\t参照元\t件数\t日付\n陳情\tqiita\t40\t2026-12-05\n", encoding="utf-8")
        self.assertIn("1 件取り込んだ", self.run_terms("import", str(counts)).stdout)
        self.assertIn("陳情\t40", self.run_terms("count", "--sources", "qiita", "陳情").stdout)
