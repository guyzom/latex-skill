#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Original project code; scope and terms: ../LICENSING.md.
"""Real PDF geometry tests for English/custom-color caption destinations."""
from __future__ import annotations
import contextlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
sys.dont_write_bytecode = True
import fitz
import check_pdf_render as render
from build_contract import parse_rgb_hex

ROOT = Path(__file__).resolve().parent


def document(label='Table 1.1.', *, color=0x555555, font='hebo', destination='tbl.1.1', x=0, y=100):
    doc = fitz.open()
    page = doc.new_page(width=595.276, height=841.89)
    rgb = tuple(((color >> shift) & 255) / 255 for shift in (16,8,0))
    page.insert_text((180,200), label, fontname=font, fontsize=12, color=rgb)
    if destination:
        doc.xref_set_key(doc.pdf_catalog(), 'Names',
            f'<</Dests<</Names[({destination})[{page.xref} 0 R /XYZ {x} {page.rect.height-y} null]]>>>>')
    return doc


class CaptionStyleTests(unittest.TestCase):
    def test_english_table_figure_and_appendix_numbers(self):
        for label, kind, number in [('Table 1.1.','tbl','1.1'), ('Figure 3.','fig','3'),
                                    ('Table A.2.','tbl','A.2'), ('Figure 0.1.','fig','1')]:
            with self.subTest(label=label), document(label) as doc:
                sites = render.caption_sites(doc[0],0x555555,'bold')
                self.assertEqual([(x[0],x[1]) for x in sites],[(kind,number)])

    def test_regular_body_reference_is_not_caption(self):
        for label, font, color in [('Table 1.1.','helv',0x555555),
                                    ('Table 1.1.','hebo',0),
                                    ('See Table 1.1.','hebo',0x555555),
                                    ('Table 1.1 is discussed','hebo',0x555555)]:
            with self.subTest(label=label,font=font,color=color), document(label,font=font,color=color) as doc:
                self.assertEqual(render.caption_sites(doc[0],0x555555,'bold'),[])

    def test_custom_color_requires_exact_declared_style(self):
        with document(color=0x536570) as doc:
            self.assertEqual(render.caption_sites(doc[0],0x555555,'bold'),[])
            self.assertEqual([(x[0],x[1]) for x in render.caption_sites(doc[0],0x536570,'bold')],
                             [('tbl','1.1')])
            self.assertEqual(render.caption_sites(doc[0],0x536571,'bold'),[])

    def test_correct_english_destination_is_measured(self):
        with document() as doc:
            hard,soft=[],[]
            self.assertEqual(render.dest_landing(doc,hard,soft,caption_color=0x555555,caption_label_weight='bold'),1)
            self.assertEqual(hard,[])
            self.assertEqual(soft,[])

    def test_destination_at_english_caption_is_rejected(self):
        with document(y=195) as doc:
            hard,soft=[],[]
            render.dest_landing(doc,hard,soft,caption_color=0x555555,caption_label_weight='bold')
            self.assertEqual([x[1] for x in hard],['DEST-AT-CAPTION'])
            self.assertEqual(soft,[])

    def test_caption_destinations_use_the_same_physical_points_as_the_text(self):
        # Both the text baseline and the named destination start at (180, 200).
        # Changing the PDF page dictionary must move them together.
        for unit in (1, 2):
            for rotation in (0, 90, 180, 270):
                for crop in (None, '[70 55 510 790]', '[-10 55 510 920]'):
                    with self.subTest(unit=unit, rotation=rotation, crop=crop):
                        with document(x=180, y=200) as source:
                            page = source[0]
                            source.xref_set_key(page.xref, 'MediaBox', '[20 30 620 880]')
                            if crop:
                                source.xref_set_key(page.xref, 'CropBox', crop)
                            source.xref_set_key(page.xref, 'UserUnit', str(unit))
                            page.set_rotation(rotation)
                            pdf = source.tobytes()
                        with fitz.open(stream=pdf, filetype='pdf') as doc:
                            span = doc[0].get_text('dict')['blocks'][0]['lines'][0]['spans'][0]
                            _, x, y = render.caption_dests(doc)['tbl.1.1']
                            self.assertAlmostEqual(x, span['origin'][0], places=3)
                            self.assertAlmostEqual(y, span['origin'][1], places=3)
                            hard, soft = [], []
                            render.dest_landing(doc, hard, soft, 0x555555, 'bold')
                            self.assertEqual([item[1] for item in hard], ['DEST-AT-CAPTION'])
                            self.assertEqual(soft, [])

    def test_custom_caption_destination_is_measured(self):
        with document(color=0x536570) as doc:
            hard,soft=[],[]
            render.dest_landing(doc,hard,soft,caption_color=0x536570,caption_label_weight='bold')
            self.assertEqual((hard,soft),([],[]))

    def test_wrong_caption_number_keeps_ownership_advisory(self):
        with document('Table 2.1.') as doc:
            hard,soft=[],[]
            render.dest_landing(doc,hard,soft,caption_color=0x555555,caption_label_weight='bold')
            self.assertIn('DEST-PAIRED-BY-PROXIMITY',[x[1] for x in soft])

    def test_cli_custom_style_and_bad_values(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'caption.pdf'
            with document(color=0x536570) as doc:
                doc.save(path)
            good=subprocess.run([sys.executable,str(ROOT/'check_pdf_render.py'),
                                 '--caption-color','536570','--caption-label-weight','bold',str(path)],capture_output=True,text=True)
            self.assertEqual(good.returncode,0,good.stdout+good.stderr)
            self.assertNotIn('DEST-CAPTION-NOT-FOUND',good.stdout)
            self.assertIn('the one',good.stdout)
            for value in ('#536570','53657','1234567','gray','12GG34'):
                for script in ('check_pdf_render.py','validate_build_config.py'):
                    args=[sys.executable,str(ROOT/script),'--caption-color',value]
                    if script=='check_pdf_render.py':args.append(str(path))
                    bad=subprocess.run(args,capture_output=True,text=True)
                    self.assertEqual(bad.returncode,2,(value,script,bad.stdout+bad.stderr))

    def test_rgb_contract_and_api_bounds(self):
        self.assertEqual(parse_rgb_hex('aBcD01'),0xABCD01)
        for value in ('555555',-1,0x1000000):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(render.check('missing.pdf',caption_color=value),2)


class StudyHeadingTests(unittest.TestCase):
    def test_native_reference_order_and_destination(self):
        first = 'hllstudyexercise.first'
        second = 'hllstudyexercise.second'
        with fitz.open() as source:
            page = source.new_page()
            links = []

            def annotation(y, printed, dest, *, expected=None, target=first, serial=1, rotate=0):
                page.insert_text((60, y), printed, rotate=rotate)
                rect = fitz.Rect(-1, -10, fitz.get_text_length(printed) + 1, 1) * fitz.Matrix(-rotate)
                rect += (60, y, 60, y)
                attrs = ''
                if expected is not None:
                    attrs = (f'/HLLStudyID ({expected}) /HLLStudyTarget ({target}) '
                             f'/HLLStudyRef {serial}')
                xref = source.get_new_xref()
                source.update_object(xref,
                    f'<</Type/Annot /Subtype/Link /Rect [{rect.x0} {page.rect.height-rect.y1} '
                    f'{rect.x1} {page.rect.height-rect.y0}] /A <</S/GoTo /D ({dest})>> {attrs}>>')
                links.append(f'{xref} 0 R')

            annotation(80, 'A.14-2', first, expected='2-A.14')  # Reordered native ref.
            annotation(110, 'A.14-2', second, expected='A.14-2', target=second, serial=2)
            annotation(140, 'Part of', first, expected='2-A.14', serial=3)  # Wrapped autoref.
            annotation(155, 'exercise 2-A.14', first, expected='2-A.14', serial=3)
            annotation(185, '2-A.14', second, expected='2-A.14', serial=4)  # Swapped target.
            annotation(210, 'A.14-2', first)  # Authored link text with the same destination.
            annotation(240, '12', first, expected='2', serial=5)  # Substrings cannot pass.
            annotation(310, '2-A.14', first, expected='2-A.14', serial=6, rotate=90)
            annotation(390, 'A.14-2', first, expected='2-A.14', serial=7, rotate=90)
            names = ' '.join(f'({dest})[{page.xref} 0 R /XYZ 60 780 null]' for dest in (first, second))
            source.xref_set_key(source.pdf_catalog(), 'Names', '<</Dests<</Names[' + names + ']>>>>')
            source.xref_set_key(page.xref, 'Annots', '[' + ' '.join(links) + ']')
            for unit in (1, 2):
                for rotation in (0, 90, 180, 270):
                    with self.subTest(unit=unit, rotation=rotation):
                        source.xref_set_key(page.xref, 'UserUnit', str(unit))
                        source.xref_set_key(page.xref, 'CropBox', '[25 45 550 815]')
                        page.set_rotation(rotation)
                        with fitz.open(stream=source.tobytes()) as doc:
                            _, study = render._render_destinations(doc)
                            hits = list(render._study_reference_findings(doc, study))
                            self.assertCountEqual([flag for _, flag, _ in hits],
                                                  ['STUDY-REF-ID'] * 3 + ['STUDY-REF-TARGET'])

    def test_cli_reports_only_misordered_native_prefixes_at_study_anchors(self):
        latin = fitz.Font('helv')
        hebrew = fitz.Font(script=fitz.UCDN_SCRIPT_HEBREW)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / 'exercises.pdf'
            for broken in (False, True):
                with self.subTest(broken=broken), fitz.open() as doc:
                    page = doc.new_page()
                    page.insert_font(fontname='StudyHebrew', fontbuffer=hebrew.buffer)
                    names = []

                    def line(text, y, *, name=None, rtl=False):
                        # Draw in physical x order, independently of the PDF's
                        # Unicode extraction order, using regular-weight glyphs.
                        x = 45
                        for char in text:
                            font, face = (hebrew, 'StudyHebrew') if 'א' <= char <= 'ת' else (latin, 'helv')
                            page.insert_text((x, y), char, fontname=face, fontsize=12)
                            x += font.text_length(char, fontsize=12)
                        if name:
                            target_x = x if rtl else 45
                            names.append(f'({name})[{page.xref} 0 R /XYZ {target_x} {page.rect.height-y+15} null]')

                    he_id = '07-1:' if broken else ':07-1'
                    line('Title ' + he_id + ' ' + 'תרגיל'[::-1], 80, name='hllstudyexercise.he', rtl=True)
                    en_id = ':2.1' if broken else '2.1:'
                    line('Solution to exercise ' + en_id + ' Title', 140, name='hllstudysolution.en')
                    line('Exercise:99 in ordinary text', 200, name='section.1')
                    line('Custom:123 Title', 260, name='hllstudyexercise.custom')
                    line('Exercise:99 on the next line', 270)
                    doc.xref_set_key(doc.pdf_catalog(), 'Names', '<</Dests<</Names[' + ' '.join(names) + ']>>>>')
                    path.write_bytes(doc.tobytes())
                    result = subprocess.run([sys.executable, str(ROOT / 'check_pdf_render.py'), str(path)],
                                            capture_output=True, text=True)
                    self.assertEqual(result.returncode, int(broken), result.stdout + result.stderr)
                    findings = [line for line in result.stdout.splitlines() if '[STUDY-HEADING-COLON]' in line]
                    self.assertEqual(len(findings), 2 if broken else 0, result.stdout)
                    if broken:
                        self.assertIn("'hllstudyexercise.he'", result.stdout)
                        self.assertIn("'hllstudysolution.en'", result.stdout)


if __name__=='__main__':unittest.main(verbosity=2)
