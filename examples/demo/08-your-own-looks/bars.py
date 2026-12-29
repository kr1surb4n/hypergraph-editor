"""Draws the numbers of a table as bars. The table comes in, and a picture goes out."""

import csv
import sys

rows = list(csv.reader(sys.stdin))[1:]
most = max(float(number) for _name, number in rows)
print(f'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="{len(rows) * 50 + 20}" font-family="sans-serif" font-size="18">')
print('<rect width="100%" height="100%" fill="#1e293b"/>')
for at, (name, number) in enumerate(rows):
    top, wide = 15 + at * 50, float(number) / most * 420
    print(f'<text x="15" y="{top + 24}" fill="white">{name}</text><rect x="125" y="{top}" width="{wide:.0f}" height="36" rx="6" fill="#38bdf8"/>')
    print(f'<text x="{wide + 135:.0f}" y="{top + 24}" fill="#cbd5e1">{number}</text>')
print("</svg>")
