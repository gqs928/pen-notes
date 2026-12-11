"""Command-line entry point; no network or user-profile discovery."""
import argparse
from io import BytesIO
import json
from pathlib import Path
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from .document import Document


def compose(data, template=None, page_number=1):
    overlay = PdfReader(BytesIO(data))
    writer = PdfWriter()
    background = None
    if template:
        pages = PdfReader(template).pages
        if not 1 <= page_number <= len(pages):
            raise ValueError('Template page number is outside the document')
        background = pages[page_number-1]
        if any(abs(float(v)-actual) > 1 for v, actual in zip(
                [background.mediabox.width, background.mediabox.height], A4)):
            raise ValueError('Template must be portrait A4')
    for page in overlay.pages:
        target = writer.add_blank_page(width=A4[0], height=A4[1])
        if background:
            target.merge_page(background)
        target.merge_page(page)
    return writer


def write_pdf(writer, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('wb') as output:
        writer.write(output)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Generate local pen-stroke PDF documents')
    parser.add_argument('--input', required=True, type=Path, help='UTF-8 JSON document')
    parser.add_argument('--output', required=True, type=Path, help='Output PDF')
    parser.add_argument('--font', type=Path, help='User-provided stroke JSON or gfont archive')
    parser.add_argument('--text-font', type=Path, help='Optional TrueType font for Unicode search text')
    parser.add_argument('--template', type=Path, help='Optional portrait A4 PDF background')
    parser.add_argument('--template-page', type=int, default=1, help='Template page, starting from 1')
    parser.add_argument('--proof', type=Path, help='Optional first-page print proof')
    args = parser.parse_args(argv)
    try:
        sources = [p.resolve() for p in [args.input, args.font, args.text_font, args.template] if p]
        targets = [p.resolve() for p in [args.output, args.proof] if p]
        if len(set(targets)) != len(targets) or any(p in sources for p in targets):
            raise ValueError('Output paths must be distinct and cannot overwrite source files')
        data = json.loads(args.input.read_text(encoding='utf-8'))
        document = Document(data, args.font, args.text_font)
        content = document.build(data.get('blocks'))
        writer = compose(content, args.template, args.template_page)
        writer.add_metadata({'/Title': document.title, '/Author': '', '/Creator': 'Pen Notes'})
        proof = None
        if args.proof:
            proof = PdfWriter()
            page = proof.add_blank_page(width=A4[0], height=A4[1])
            page.merge_page(writer.pages[0])
            buf = BytesIO()
            c = canvas.Canvas(buf, pagesize=A4, invariant=1)
            c.setAuthor('')
            c.setFont('Helvetica', 8)
            c.drawString(54, 29, 'Print: A4 / Actual size 100% / Toner saving off')
            c.line(54, 17, 54+50*72/25.4, 17)
            c.drawString(54+50*72/25.4+8, 14, '50 mm')
            c.save()
            page.merge_page(PdfReader(BytesIO(buf.getvalue())).pages[0])
            proof.add_metadata({'/Title': 'Pen Notes print proof', '/Author': '', '/Creator': 'Pen Notes'})
        write_pdf(writer, args.output)
        if proof:
            write_pdf(proof, args.proof)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(str(exc))
    print(f'Created {len(writer.pages)} page(s)')
    return 0
