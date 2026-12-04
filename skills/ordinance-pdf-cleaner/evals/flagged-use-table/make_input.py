"""Build the synthetic input PDF for this test (placeholder content only).

A one-page 'Placeholder Town' zoning code excerpt: a running header, a page
footer, two sections with '(Ord. No. ...)' notes, and a use table with grouped
column headers ('Residential' over R1 R2, 'Commercial' over C1 C2), the layout
that deterministic extraction gets wrong.

Usage: python3 make_input.py files/placeholder-town-zoning.pdf
"""

import sys

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

W, H = letter
c = canvas.Canvas(sys.argv[1], pagesize=letter)


def text(x, y_top, s, bold=False, size=10):
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    c.drawString(x, H - y_top, s)


text(72, 40, "PLACEHOLDER TOWN ZONING CODE", size=9)
text(72, 80, "CHAPTER 999", bold=True)
text(72, 92, "PLACEHOLDER ZONING", bold=True)
text(72, 116, "Sec. 999-5. Placeholder use table.", bold=True)
text(72, 128, "Uses are permitted (Y), limited (L) or prohibited (N) in each placeholder district")
text(72, 140, "as shown in table 999-5-1.")

# Table: title row, grouped header row, sub-header row, 5 data rows.
cols = [72, 252, 312, 372, 432, 492]  # x boundaries: Uses | R1 | R2 | C1 | C2
row_h = 16
top = 160
rows = [
    ("title", "Table 999-5-1 PLACEHOLDER USE TABLE"),
    ("group", None),
    ("sub", ["Uses", "R1", "R2", "C1", "C2"]),
    ("data", ["Placeholder dwelling", "Y", "Y", "N", "N"]),
    ("data", ["Placeholder shop", "N", "L", "Y", "Y"]),
    ("data", ["Placeholder office", "N", "N", "Y", "L"]),
    ("data", ["Placeholder garden", "Y", "Y", "L", "N"]),
    ("data", ["Placeholder garage", "L", "L", "Y", "Y"]),
]
c.setLineWidth(0.8)
y = top
for kind, val in rows:
    yb = y + row_h
    c.line(cols[0], H - y, cols[-1], H - y)
    c.line(cols[0], H - y, cols[0], H - yb)
    c.line(cols[-1], H - y, cols[-1], H - yb)
    if kind == "title":
        text(cols[0] + 4, yb - 5, val, bold=True)
    elif kind == "group":
        for x in (cols[1], cols[3]):
            c.line(x, H - y, x, H - yb)
        text(cols[1] + 4, yb - 5, "Residential", bold=True)
        text(cols[3] + 4, yb - 5, "Commercial", bold=True)
    else:
        for x in cols[1:-1]:
            c.line(x, H - y, x, H - yb)
        for i, cell in enumerate(val):
            text(cols[i] + 4, yb - 5, cell, bold=(kind == "sub"))
    y = yb
c.line(cols[0], H - y, cols[-1], H - y)

text(72, y + 24, "(Ord. No. 00-5, § 1, 1-1-2000)")
text(72, y + 48, "Sec. 999-6. Placeholder parking.", bold=True)
text(72, y + 60, "Each placeholder use shall provide placeholder parking as the placeholder board decides.")
text(72, y + 72, "(Ord. No. 00-6, § 2, 2-2-2001)")
text(W / 2 - 20, H - 30, "Page 1", size=9)
c.save()
print("wrote", sys.argv[1])
