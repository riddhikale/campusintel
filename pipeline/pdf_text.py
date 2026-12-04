import sys
from pathlib import Path

import pdfplumber

PAGE_BREAK = "\n\n=== PAGE BREAK ===\n\n"


def pdf_pages(path) -> list[str]:
    with pdfplumber.open(path) as pdf:
        return [(p.extract_text() or "") for p in pdf.pages]


if __name__ == "__main__":
    src = Path(sys.argv[1])
    pages = pdf_pages(src)
    out = Path("data/samples") / (src.stem + ".txt")
    out.write_text(PAGE_BREAK.join(pages), encoding="utf-8")
    print(f"Saved {len(pages)} page(s) to {out}")