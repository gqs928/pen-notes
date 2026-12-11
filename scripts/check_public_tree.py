"""Heuristic local privacy check. Reports rule names, never matched contents."""
import argparse
from pathlib import Path
import re
import sys

RULES = {
    'absolute-user-path': re.compile(r'[A-Za-z]:[/\\]+Users[/\\]+[^\s\"\']+|' + '/'.join(('', '(?:home|Users)', r'[A-Za-z0-9_][^/\s]*'))),
    'chat-or-account-id': re.compile('wx' + r'id_[A-Za-z0-9_]+|(?:clipboard|attachment)-[0-9a-f]{8}-[0-9a-f-]{27,}'),
    'email-address': re.compile(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}'),
    'credential': re.compile(r'gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{25,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
    'long-id': re.compile(r'(?<![\w.])(?:19|20)[0-9]{8,10}(?![\w.])'),
}
TEXT = {'.py', '.md', '.json', '.toml', '.txt', '.yml', '.yaml', ''}
SKIP = {'.git', '.venv', 'venv', '__pycache__', 'build', 'dist', '.pytest_cache'}
PRIVATE_DIRS = {'input', 'output', 'private', 'fonts', 'templates', 'tmp'}
BLOCKED_SUFFIXES = {'.gfont', '.ttf', '.otf', '.ttc', '.exe', '.dll', '.pyc', '.zip', '.docx', '.mp4'}


def check(root):
    findings = []
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root)
        if any(part in SKIP or part.endswith('.egg-info') for part in relative.parts):
            continue
        if not path.is_file():
            continue
        if path.is_symlink():
            findings.append((str(relative), 'symbolic-link'))
            continue
        if any(part in PRIVATE_DIRS for part in relative.parts):
            findings.append((str(relative), 'private-directory-content'))
        if path.suffix.lower() in BLOCKED_SUFFIXES or path.name.startswith('.env'):
            findings.append((str(relative), 'private-or-binary-asset'))
        for rule, pattern in RULES.items():
            if pattern.search(str(relative)):
                findings.append((str(relative), 'filename:'+rule))
        contents = []
        if path.suffix.lower() in TEXT or path.name.startswith('.'):
            try:
                contents.append(path.read_text(encoding='utf-8'))
            except (UnicodeError, OSError):
                findings.append((str(relative), 'unreadable-text'))
        elif path.suffix.lower() == '.pdf':
            from pypdf import PdfReader
            try:
                pdf = PdfReader(path)
                contents.append(str(dict(pdf.metadata or {})))
                contents.extend(page.extract_text() or '' for page in pdf.pages)
                if any(page.get('/Annots') for page in pdf.pages):
                    findings.append((str(relative), 'pdf-annotations-need-review'))
                if pdf.attachments:
                    findings.append((str(relative), 'pdf-attachments-need-review'))
            except Exception:
                findings.append((str(relative), 'unreadable-pdf'))
        elif path.suffix.lower() == '.png':
            # tEXt / zTXt / iTXt / eXIf may carry identity even with clean pixels.
            raw = path.read_bytes()
            at = 8
            while at+12 <= len(raw):
                length = int.from_bytes(raw[at:at+4], 'big')
                kind = raw[at+4:at+8]
                if kind in {b'tEXt', b'zTXt', b'iTXt', b'eXIf'}:
                    findings.append((str(relative), 'png-metadata-needs-review'))
                at += length+12
        else:
            findings.append((str(relative), 'unreviewed-file-type'))
        for content in contents:
            for rule, pattern in RULES.items():
                if pattern.search(content):
                    findings.append((str(relative), rule))
    return sorted(set(findings))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', nargs='?', default='.', type=Path)
    args = parser.parse_args()
    findings = check(args.directory.resolve())
    for filename, rule in findings:
        print(f'{filename}: {rule}')
    print(f'{len(findings)} finding(s). Heuristic scan; manual review is still required.')
    return bool(findings)


if __name__ == '__main__':
    sys.exit(main())
