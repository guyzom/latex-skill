#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Original project code; scope and terms: ../LICENSING.md.
"""Static API and layer-boundary regressions for the topic navigation shell."""
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent


class TopicRailContractTests(unittest.TestCase):
    def test_example_reserves_page_one_for_numbered_contents(self):
        source = (ROOT / "assets/example_topicrail.tex").read_text(encoding="utf-8")
        # Inserting the two-page TOC shifts the chapters. The example's build
        # instructions must use the fixed-point builder, not two engine passes.
        self.assertIn("bash ../scripts/build.sh example_topicrail.tex", source)
        tex = re.sub(r"%.*", "", source)
        self.assertRegex(tex, r"pdftitle=\{[^}]+\}")
        before, cover = tex.split(r"\begin{titlepage}")
        _, after = cover.split(r"\end{titlepage}")
        front, _ = after.split(r"\tableofcontents", 1)
        self.assertIn(r"\hypersetup{pageanchor=false}", before)
        self.assertIn(r"\hypersetup{pageanchor=true}", front)
        # Chapter openings set plain themselves. Continuation pages need the
        # running style too, otherwise folios go 1, blank, 3.
        self.assertEqual(re.findall(r"\\pagestyle\{([^}]+)\}", front)[-1:], ["plain"])

    def test_default_uses_resolved_document_language(self):
        source = (ROOT / "assets/topicrail.tex").read_text(encoding="utf-8")
        self.assertIn(r"\ifdefstring{\lakitmainlanguage}{english}{\STrtlfalse}{\STrtltrue}", source)
        # Navigation order may not follow the currently selected body locale.
        self.assertNotRegex(source, r"\\(?:if[a-z]*|edef|def)[^\n]*\\languagename")

    def test_labels_use_existing_shell_language_api(self):
        source = (ROOT / "assets/topicrail.tex").read_text(encoding="utf-8")
        self.assertEqual(source.count(r"{\doclang{\STgetname{\i}}}"), 2)
        self.assertNotIn(r"\h{\STgetname", source)
        self.assertIn(r"\newcommand{\STdirRTL}{\STrtltrue}", source)
        self.assertIn(r"\newcommand{\STdirLTR}{\STrtlfalse}", source)

    def test_shell_does_not_fork_direction_or_font_mechanisms(self):
        source = (ROOT / "assets/topicrail.tex").read_text(encoding="utf-8")
        for primitive in ("babelprovide", "babelfont", "setmainfont", "setsansfont", "setmathfont"):
            self.assertNotRegex(source, rf"\\{primitive}\b")
        for public_core in ("doclang", "h", "en", "englishprose", "hebrewprose"):
            self.assertNotRegex(source, rf"\\(?:renewcommand|newcommand|def)\s*\{{?\\{public_core}\b")


if __name__ == "__main__":
    unittest.main(verbosity=2)
