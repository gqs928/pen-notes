"""Numerical geometry, archive handling and standalone document checks."""
from io import BytesIO
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zipfile
from pypdf import PdfReader
from pen_notes.document import Document
from pen_notes.drawing import map_point
from pen_notes.font import StrokeFont
from pen_notes.cli import compose, main


class CoreTests(unittest.TestCase):
    def test_signed_points_map_to_correct_quadrants(self):
        xr, yr, box = (-2, 2), (-4, 4), (10, 20, 200, 400)
        self.assertEqual(map_point(0, 0, xr, yr, box), (110, 220))
        self.assertEqual(map_point(-1, -2, xr, yr, box), (60, 120))
        self.assertEqual(map_point(1, 2, xr, yr, box), (160, 320))

    def test_external_archive_has_no_extraction_side_effect(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'font.gfont'
            raw = struct.pack('>HI4fI2B', ord('A'), 4, 10, 10, 90, 90, 2, 0, 1)
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr(str(ord('A')), raw)
                archive.writestr('../unrelated', b'not a glyph')
            font = StrokeFont(path)
            self.assertEqual(font.glyph('A'), [[(10., 10.), (90., 90.)]])
            self.assertFalse((Path(temp).parent/'unrelated').exists())
            font.archive.close()

    def test_empty_and_invalid_fonts_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'font.json'
            path.write_text('{"glyphs": {"A": [[[0, 0], [1, null]]]}}', encoding='utf-8')
            with self.assertRaises(ValueError):
                StrokeFont(path)

    def test_standalone_text_and_blank_author(self):
        data = {'title': 'Demo', 'blocks': [{'type': 'paragraph', 'text': 'Sample 123.'}]}
        content = Document(data).build(data['blocks'])
        pdf = PdfReader(BytesIO(content))
        self.assertEqual(len(pdf.pages), 1)
        self.assertEqual(pdf.metadata.author, '')
        self.assertIn('Sample', pdf.pages[0].extract_text())

    def test_seed_reproducibility(self):
        data = {'title': 'Demo', 'settings': {'seed': 7},
                'blocks': [{'type': 'paragraph', 'text': 'Repeat 123 repeat.'}]}
        first = Document(data).build(data['blocks'])
        second = Document(data).build(data['blocks'])
        self.assertEqual(first, second)

    def test_invalid_plot_does_not_silently_drop_data(self):
        for bad in [float('nan'), float('inf')]:
            doc = Document({'title': 'Demo'})
            with self.assertRaises(ValueError):
                doc.plot({'series': [{'points': [[0, bad]]}]})
        doc = Document({'title': 'Demo'})
        with self.assertRaises(ValueError):
            doc.plot({'x_range': [0, 1], 'series': [{'points': [[2, 3]]}]})

    def test_template_is_repeated_without_duplicate_overlay_pages(self):
        data = {'title': 'Template', 'blocks': [{'type': 'paragraph', 'text': 'Background'}]}
        template = Document(data).build(data['blocks'])
        data = {'title': 'Demo', 'blocks': [{'type': 'paragraph', 'text': 'First'},
                {'type': 'page_break'}, {'type': 'paragraph', 'text': 'Second'}]}
        overlay = Document(data).build(data['blocks'])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'template.pdf'
            path.write_bytes(template)
            writer = compose(overlay, path)
            texts = [page.extract_text() for page in writer.pages]
            self.assertIn('Background', texts[0])
            self.assertIn('First', texts[0])
            self.assertNotIn('Second', texts[0])
            self.assertIn('Second', texts[1])
            self.assertNotIn('First', texts[1])

    def test_cli_proof_and_source_preservation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = {'title': 'Demo', 'blocks': [{'type': 'paragraph', 'text': 'Fictional example'}]}
            source = root/'demo.json'
            original = json.dumps(data)
            source.write_text(original, encoding='utf-8')
            self.assertEqual(main(['--input', str(source), '--output', str(root/'result.pdf'),
                                   '--proof', str(root/'proof.pdf')]), 0)
            self.assertEqual(source.read_text(encoding='utf-8'), original)
            proof = PdfReader(root/'proof.pdf')
            self.assertIn('50 mm', proof.pages[0].extract_text())
            self.assertEqual(proof.metadata.author, '')
            with self.assertRaises(SystemExit):
                main(['--input', str(source), '--output', str(source)])


if __name__ == '__main__':
    unittest.main()
