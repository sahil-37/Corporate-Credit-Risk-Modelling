"""Render docs/REPORT.md to docs/REPORT.pdf (pandoc -> HTML -> WeasyPrint).

    python scripts/build_report.py

Needs pandoc on PATH and `pip install weasyprint` (which needs Pango; on macOS
`brew install pango`).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"

CSS = """
@page { size: Letter; margin: 0.8in 0.75in; @bottom-right { content: counter(page); font-size: 9pt; color: #666; } }
body { font-family: "Helvetica Neue", Helvetica, Arial, sans-serif; font-size: 10.5pt; line-height: 1.45; color: #191919; }
header#title-block-header { border-bottom: 2px solid #257de0; margin-bottom: 18pt; padding-bottom: 8pt; }
h1.title { font-size: 22pt; margin: 0 0 4pt; }
p.subtitle { font-size: 13pt; color: #444; margin: 0 0 6pt; }
p.author, p.date { margin: 0; color: #666; font-size: 9.5pt; }
h2 { font-size: 14pt; margin-top: 20pt; border-bottom: 1px solid #e6e6e6; padding-bottom: 3pt; break-after: avoid; }
h3 { font-size: 11.5pt; margin-top: 14pt; break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 8pt 0 12pt; font-size: 9pt; }
tr { break-inside: avoid; }
figcaption { font-size: 8.5pt; color: #666; text-align: center; margin-top: -2pt; }
th { text-align: left; border-bottom: 1.5px solid #191919; padding: 4pt 6pt; }
td { border-bottom: 1px solid #e6e6e6; padding: 4pt 6pt; vertical-align: top; }
img { max-width: 100%; display: block; margin: 8pt auto; break-inside: avoid; }
code { font-family: Menlo, monospace; font-size: 8.5pt; background: #f4f4f4; padding: 0 2pt; }
pre { background: #f4f4f4; padding: 8pt; font-size: 8.5pt; white-space: pre-wrap; }
a { color: #1757ac; text-decoration: none; }
"""


def main():
    css = DOCS / "_report.css"
    css.write_text(CSS)
    html = DOCS / "_report.html"
    subprocess.run(
        ["pandoc", str(DOCS / "REPORT.md"), "-s", "-o", str(html), "--css", css.name,
         "--resource-path", str(DOCS), "--metadata", "lang=en"],
        check=True, cwd=DOCS,
    )
    from weasyprint import HTML

    HTML(str(html), base_url=str(DOCS)).write_pdf(str(DOCS / "REPORT.pdf"))
    html.unlink()
    css.unlink()
    print("wrote", DOCS / "REPORT.pdf")


if __name__ == "__main__":
    main()
