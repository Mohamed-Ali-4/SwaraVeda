"""Build the report twice: render the first build to PDF, find the page of every
heading, figure and table, then rebuild with those numbers in the contents,
figure and table lists.

usage: python make_report.py OUT.docx
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOFFICE = "/root/.claude/skills/synced/a7354f77-5f33-4073-b933-24eb27e67cf9_b510fed2-7fa9-4195-8dc6-daab537b082f/docx/scripts/office/soffice.py"
OUT = Path(sys.argv[1]).resolve()
PAGES = OUT.with_suffix(".pages.json")
ROMAN = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii", "xiii", "xiv", "xv", "xvi", "xvii", "xviii", "xix", "xx"]


def build():
    subprocess.run(["node", str(HERE / "build_report.js"), str(OUT), str(PAGES)], check=True)
    subprocess.run(["zip", "-dq", str(OUT), "*/"], check=False)
    subprocess.run([sys.executable, SOFFICE, "--headless", "--convert-to", "pdf", "--outdir", str(OUT.parent), str(OUT)],
                   check=True, capture_output=True)
    pdf = OUT.with_suffix(".pdf")
    n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout).group(1))
    pages = [subprocess.run(["pdftotext", "-f", str(i), "-l", str(i), str(pdf), "-"], capture_output=True, text=True).stdout
             for i in range(1, n + 1)]
    return pages


def norm(s):
    return " ".join(s.split())


def locate(pages):
    keys = json.loads(OUT.with_suffix(".keys.json").read_text())
    lines = [[norm(l) for l in p.splitlines() if l.strip()] for p in pages]
    p0 = next(i for i, ls in enumerate(lines) if "CHAPTER 1" in ls)  # first arabic page (0-based)
    found = {}

    def label(i):
        return str(i - p0 + 1) if i >= p0 else ROMAN[i - 1]

    def first(pred, lo=0, hi=None):
        for i in range(lo, hi if hi is not None else len(lines)):
            if any(pred(l) for l in lines[i]):
                return i
        return None

    for e in keys["toc"]:
        if e["level"] == -1:  # unnumbered heading
            i = first(lambda l, t=norm(e["text"]): l == t or l.startswith(t), 1, p0) if e["key"] in ("abstract",) \
                else first(lambda l, t=norm(e["text"])[:30]: l.startswith(t), p0)
        elif e["level"] == 0:
            i = first(lambda l, n=e["label"]: l == f"CHAPTER {n}", p0)
        else:
            i = first(lambda l, t=norm(f'{e["label"]} {e["text"]}'): l.startswith(t), p0)
        found[e["key"]] = i
    for e in keys["lof"]:
        found[e["key"]] = first(lambda l, n=e["num"]: l.startswith(f"Fig {n}:"), p0)
    for e in keys["lot"]:
        found[e["key"]] = first(lambda l, n=e["num"]: l.startswith(f"Table {n}:"), p0)
    for key, text in (("lof", "LIST OF FIGURES"), ("lot", "LIST OF TABLES"), ("abbr", "LIST OF SYMBOLS, ACRONYMS AND NOMENCLATURE"), ("toc", "TABLE OF CONTENTS")):
        found[key] = first(lambda l, t=text: l.startswith(t), 1, p0)
    missing = [k for k, v in found.items() if v is None]
    if missing:
        raise SystemExit(f"not found in the PDF: {missing}")
    return {k: label(v) for k, v in found.items()}, len(pages)


PAGES.unlink(missing_ok=True)
for attempt in range(3):
    pages = build()
    numbers, total = locate(pages)
    old = json.loads(PAGES.read_text()) if PAGES.exists() else None
    PAGES.write_text(json.dumps(numbers, indent=1))
    if numbers == old:
        break
print(f"{OUT.name}: {total} pages, contents numbers stable after {attempt + 1} builds")
