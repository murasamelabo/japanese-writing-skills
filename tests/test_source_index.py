import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".github" / "skills" / "tech-writing-ja" / "scripts" / "source_index.py"

RFC = """Internet Engineering Task Force (IETF)                         A. Author
Table of Contents

   1.  Introduction  . . . . . . . . . . . . . . . . . . . . . . . . 2
   4.  Protocol  . . . . . . . . . . . . . . . . . . . . . . . . . . 3

1.  Introduction

   This document defines a token example.

Author                       Standards Track                    [Page 2]
\f
RFC 9999                      Token Example                 January 2026

4.  Protocol

4.1.  Request

   code_verifier
      REQUIRED.  Code verifier for the request.

   token_hint
      OPTIONAL.  A hint about the token.

   Clients SHOULD rotate refresh tokens.  The server MUST reject reused
   codes.  Clients may log the request.

4.2.  Response

   The server MAY include a nonce.
"""

class SourceIndexTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.src = d / "rfc9999.txt"
        self.src.write_text(RFC, encoding="utf-8")
        self.index = d / "index.json"
        self.run_si("build", str(self.src))

    def tearDown(self):
        self.tmp.cleanup()

    def run_si(self, *args):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), "--index", str(self.index), *args],
                              capture_output=True, text=True, encoding="utf-8")

    def test_section_skips_toc_and_page_breaks(self):
        out = self.run_si("section", "rfc9999", "4.1").stdout
        self.assertIn("rfc9999 4.1 Request", out)
        self.assertIn("REQUIRED.  Code verifier", out)
        self.assertNotIn("[Page 2]", self.run_si("section", "rfc9999", "1").stdout)
        self.assertNotIn(". . .", out)                            # 目次の行ではなく本文の節

    def test_search_marks_requirement_keywords_only_in_capitals(self):
        out = self.run_si("search", "rotate", "--req").stdout
        self.assertIn("rfc9999 4.1［SHOULD］: Clients SHOULD rotate refresh tokens.", out)
        self.assertNotIn("log the request", self.run_si("search", "log", "--req").stdout)  # 小文字の may は要件ではない

    def test_define_returns_requirement_of_parameter(self):
        out = self.run_si("define", "code_verifier").stdout
        self.assertIn("rfc9999 4.1［REQUIRED］: REQUIRED. Code verifier for the request.", out)
        self.assertIn("［OPTIONAL］", self.run_si("define", "token_hint").stdout)


if __name__ == "__main__":
    unittest.main()
