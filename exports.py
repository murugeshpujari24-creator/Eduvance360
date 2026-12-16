"""CSV and PDF export helpers.

CSV uses the standard library. PDF uses fpdf2 with its built-in Helvetica font,
which only supports the Latin-1 character set, so every string is converted with
:func:`_ascii_safe` before it is written. Values that cannot be represented are
transliterated instead of raising an error.
"""

import csv
import io
import unicodedata

from fpdf import FPDF
from fpdf.enums import XPos, YPos


def _ascii_safe(value):
    """Convert any value into something the PDF core font can print."""
    text = "" if value is None else str(value)
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("latin-1", "replace").decode("latin-1")
    return text


def csv_text(headers, rows):
    """Return CSV content as a string (openable in Excel or Google Sheets)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([str(h) for h in headers])
    for row in rows:
        writer.writerow(["" if cell is None else str(cell) for cell in row])
    return buffer.getvalue()


class _Report(FPDF):
    def __init__(self, title):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.report_title = title
        self.set_auto_page_break(auto=True, margin=15)

    def header(self):
        self.set_font("Helvetica", "B", 14)
        self.set_text_color(11, 36, 71)
        self.cell(0, 10, _ascii_safe(self.report_title), align="C")
        self.ln(12)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 10, _ascii_safe("Page %d" % self.page_no()), align="C")


def _write_table(pdf, headers, rows):
    usable = pdf.w - pdf.l_margin - pdf.r_margin
    columns = max(len(headers), 1)
    width = usable / columns

    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(11, 36, 71)
    pdf.set_text_color(255, 255, 255)
    for header in headers:
        pdf.cell(width, 8, _ascii_safe(header), border=1, fill=True)
    pdf.ln(8)

    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(30, 30, 30)
    fill = False
    for row in rows:
        for cell in row:
            pdf.cell(width, 7, _ascii_safe(cell)[:38], border=1, fill=fill)
        pdf.ln(7)
        fill = not fill
    pdf.ln(3)


def pdf_bytes(title, sections, subtitle=None):
    """Build a PDF report.

    ``sections`` is a list of dictionaries, each with:
        heading (str)             - section title
        lines   (list of str)     - optional free text paragraphs
        headers (list of str)     - optional table header
        rows    (list of list)    - optional table body
    """
    pdf = _Report(title)
    pdf.add_page()

    if subtitle:
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(90, 90, 90)
        pdf.multi_cell(0, 6, _ascii_safe(subtitle), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(4)

    for section in sections:
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(25, 55, 109)
        pdf.cell(0, 8, _ascii_safe(section.get("heading", "")))
        pdf.ln(9)

        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(40, 40, 40)
        for line in section.get("lines", []):
            pdf.multi_cell(0, 6, _ascii_safe(line), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        if section.get("lines"):
            pdf.ln(2)

        if section.get("headers"):
            _write_table(pdf, section["headers"], section.get("rows", []))

    return bytes(pdf.output())
