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

    def test_humble_form_for_the_reader(self):
        findings = check_ja.check("詳しくは受付で伺ってください。")
        self.assertEqual([(f.line, f.category, f.text) for f in findings], [(1, "敬語の向き", "伺ってください")])
        self.assertEqual(check_ja.check("明日、御社に伺います。"), [])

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


NATURAL_MAIL = """株式会社青葉製作所
営業部 森田様

お世話になっております。北斗商事の西村です。

先日お送りいただいたお見積もりを拝見しました。
納期について 1 点、ご相談があります。

当初 3 月 10 日の納品でお願いしていましたが、社内の検収の都合で、
3 月 5 日までに受け取れると助かります。
前倒しが難しい場合は、その旨だけでもお知らせいただけますか。

お手数をおかけしますが、よろしくお願いいたします。
"""


class MediumCheckTests(unittest.TestCase):
    """--medium を指定したときに足す点検。"""

    def found(self, text, medium="doc"):
        return [(f.category, f.text) for f in check_ja.check(text, medium=medium)]

    def has(self, text, category, medium="doc"):
        return any(c == category for c, _ in self.found(text, medium))

    def test_added_checks_do_not_run_without_medium(self):
        text = (
            "この機能を使うと保存することができます。\n"
            "明日までに対応できるかなと思います。\n"
            "詳しくは受付で伺ってください。\n"
            "**重要** ご確認ください。"
        )
        # 「伺ってください」は既定の点検でも拾う。ほかの 3 行は --medium のときだけ。
        self.assertEqual([(f.category, f.text) for f in check_ja.check(text)], [("敬語の向き", "伺ってください")])
        self.assertEqual(
            self.found(text, "mail"),
            [("翻訳調", "ことができ"), ("ぼかし", "かなと思い"), ("敬語の向き", "伺ってください"), ("体裁", "太字1か所")],
        )

    def test_same_place_is_reported_once(self):
        # 既定の点検と同じことを見るものは、既定の点検が拾った箇所では出さない
        self.assertEqual(self.found("部長がお読みになられました。"), [("敬語の形", "お読みになられ")])
        self.assertEqual(self.found("先生がご覧になられました。"), [("敬語の形", "ご覧になられ")])
        self.assertEqual(self.found("担当者が内容の確認を行います。"), [("機能動詞の候補", "確認を行い")])
        self.assertEqual(self.found("設定変更を行います。"), [("機能動詞の候補", "変更を行い")])
        self.assertEqual(
            self.found("ご連絡させていただきます。資料を送付させていただきます。後日お電話させていただきます。"),
            [("文末", "「だきます」が3文連続"), ("敬語の繰り返し", "「させていただく」3回")],
        )
        self.assertEqual(self.found("あると思います。\nあると思います。\nあると思います。"), [("文末", "「あると思います」が3文連続")])

    def test_double_honorific(self):
        self.assertTrue(self.has("先生がご出席になられました。", "敬語の形"))
        self.assertTrue(self.has("料理を召し上がられました。", "敬語の形"))
        self.assertTrue(self.has("資料を拝見させていただきました。", "敬語の形"))
        self.assertFalse(self.has("先生はお読みになっていらっしゃいます。", "敬語の形"))

    def test_humble_form_for_addressee(self):
        self.assertTrue(self.has("こちらの窓口はどなたでもご利用できます。", "敬語の向き"))
        self.assertTrue(self.has("内容をご確認してください。", "敬語の向き"))
        self.assertTrue(self.has("詳しくは受付で伺ってください。", "敬語の向き"))
        self.assertTrue(self.has("受付でお待ちしてください。", "敬語の向き"))
        self.assertTrue(self.has("先生もこの店をよくご利用されますか。", "敬語の形"))
        self.assertFalse(self.has("お茶にしてください。", "敬語の向き"))

    def test_sa_insertion(self):
        self.assertTrue(self.has("資料を読まさせていただきました。", "敬語の形"))
        self.assertTrue(self.has("少し話ささせてください。", "敬語の形"))
        self.assertFalse(self.has("内容を確認させていただきます。", "敬語の形"))
        self.assertFalse(self.has("先に帰らせていただきます。", "敬語の形"))

    def test_sasete_itadaku_repeated(self):
        text = "ご連絡させていただきます。資料を送付させていただきます。後日お電話させていただきます。"
        self.assertTrue(self.has(text, "敬語の繰り返し"))
        self.assertFalse(self.has("本日は休業させていただきます。", "敬語の繰り返し"))

    def test_same_ending_three_times(self):
        self.assertTrue(self.has("資料を作成します。明日送付します。その後に確認します。", "文末"))
        self.assertFalse(self.has("資料を作成しました。明日お送りします。ご確認いただけますか。", "文末"))

    def test_translationese_and_stretched_verb(self):
        self.assertTrue(self.has("この機能を使うと保存することができます。", "翻訳調"))
        self.assertTrue(self.has("彼女は会議に出ました。", "翻訳調"))
        self.assertTrue(self.has("この仕組みが共有を可能にします。", "翻訳調"))
        self.assertEqual(self.found("担当者が調理を行います。"), [("機能動詞の候補", "調理を行い")])

    def test_hedge_on_own_action(self):
        self.assertTrue(self.has("明日までに対応できるかなと思います。", "ぼかし"))
        self.assertTrue(self.has("あると思います。いると思います。できると思います。", "ぼかし"))

    def test_situational_expressions(self):
        self.assertEqual(self.found("書類のほうをお送りします。", "mail"), [("場面しだいの表現", "のほうを")])
        self.assertFalse(self.has("そのほうが早いです。", "場面しだいの表現", "mail"))
        self.assertTrue(self.has("こちらが新しい担当になります。", "場面しだいの表現", "mail"))
        self.assertFalse(self.has("こちらで確認することになります。", "場面しだいの表現", "mail"))

    def test_markdown_in_mail_and_chat(self):
        self.assertTrue(self.has("**重要** ご確認ください。", "体裁", medium="mail"))
        self.assertTrue(self.has("# 件名\nご確認ください。", "体裁", medium="chat"))
        self.assertFalse(self.has("ご確認ください。", "体裁", medium="mail"))
        self.assertFalse(self.has("**重要** ご確認ください。", "体裁", medium="doc"))
        self.assertFalse(self.has("```\n**コードの中**\n```\nご確認ください。", "体裁", medium="mail"))

    def test_layout_by_medium(self):
        bold = "**一**、**二**、**三**、**四**を見ます。"
        self.assertEqual(self.found(bold, "doc"), [("体裁", "太字4か所")])
        excited = "結果は良好でした！\n次も頑張ります！\nよろしくお願いします！"
        self.assertEqual(self.found(excited, "mail"), [("体裁", "感嘆符3個")])
        self.assertEqual(self.found(excited, "chat"), [])
        self.assertTrue(self.has("終わった——と思った。", "体裁"))

    def test_mixed_style(self):
        text = "仕様を変更しました。影響は次のとおりです。確認をお願いします。これは重大だ。対応が必要である。"
        self.assertEqual(self.found(text), [("文体の混在", "敬体3文・常体2文")])

    def test_long_sentence_and_no_chain(self):
        commas = "先日お送りした資料について、" + "内容を確認したところ、" * 6 + "修正が必要でした。"
        self.assertEqual([c for c, _ in self.found(commas)], ["読点の多い文"])
        long = "先日お送りした資料について、" + "内容を確認したところ、" * 9 + "修正が必要でした。"
        (category, text), = self.found(long)
        self.assertEqual((category, text.split("：")[0]), ("長い文", "122字・読点10個"))
        self.assertEqual(self.found(long, "doc"), self.found(long, "mail"))
        self.assertEqual([f.category for f in check_ja.check(long, long_limit=150, medium="doc")], ["読点の多い文"])
        self.assertTrue(self.has("弊社のサービスの利用者の情報の管理を見直します。", "文のつなぎ"))
        self.assertTrue(self.has("確認しましたが、問題はありませんが、念のため再起動します。", "文のつなぎ"))

    def test_register_mix(self):
        self.assertTrue(self.has("本日はご多忙のところ誠にありがとうございます。何卒ちょっとだけお時間をください。", "語の硬さ"))
        self.assertFalse(self.has("そのことかと存じます。本日は何卒精いっぱい努めます。", "語の硬さ", "mail"))

    def test_filler_and_boilerplate(self):
        self.assertEqual(
            self.found("以下にまとめると、いかがでしたか。"),
            [("定型の前置き・結び", "「以下にまとめ」"), ("定型の前置き・結び", "「いかがでしたか」")],
        )
        self.assertTrue(self.has("さまざまな方法があります。\nさまざまな場面で使えます。", "中身の薄い語"))
        self.assertFalse(self.has("さまざまな方法があります。", "中身の薄い語"))

    def test_natural_mail_has_no_findings(self):
        for medium in (None, "mail", "chat", "doc"):
            self.assertEqual(check_ja.check(NATURAL_MAIL, medium=medium), [], medium)

    def test_own_action_humble_is_reported_as_candidate_only(self):
        # 「ご案内できます」は自分の行為なら正しい。候補としては出るが、助言がその旨を述べる。
        findings = check_ja.check("明日の午後であればご案内できます。", medium="mail")
        self.assertTrue(findings and "自分の行為" in findings[0].advice)

    def test_cli_medium_json_and_summary(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "mail.txt"
            path.write_text("**重要** ご確認ください。\n詳しくは受付で伺ってください。\n", encoding="utf-8")
            run = lambda *args: subprocess.run(
                [sys.executable, "-X", "utf8", "-B", str(SCRIPT), *args, str(path)],
                capture_output=True, encoding="utf-8", check=True,
            ).stdout
            self.assertEqual([(f["line"], f["category"]) for f in json.loads(run("--json"))], [(2, "敬語の向き")])
            found = json.loads(run("--json", "--medium", "mail"))
            self.assertEqual([(f["line"], f["category"]) for f in found], [(1, "体裁"), (2, "敬語の向き")])
            self.assertIn("- 体裁: 1件", run("--summary", "--medium", "mail"))
            bad = subprocess.run(
                [sys.executable, "-X", "utf8", "-B", str(SCRIPT), "--medium", "fax", str(path)],
                capture_output=True, encoding="utf-8",
            )
            self.assertEqual(bad.returncode, 2)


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
