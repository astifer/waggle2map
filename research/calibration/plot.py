"""Draw the independent German comparison using the precomputed summary."""

import csv
from pathlib import Path

root = Path(__file__).resolve().parent
with (root / "germany_by_distance.csv").open() as f:
    points = list(csv.DictReader(f))

svg = [
    """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 460" role="img" aria-labelledby="title">
<title id="title">Медианная абсолютная ошибка оценки расстояния в Германии. На всех девяти дистанциях обращение формулы снижает ошибку.</title>
<rect width="920" height="460" rx="15" fill="#faf7ef"/>
<g font-family="Arial, sans-serif" fill="#262b27">
<text x="40" y="41" font-size="15" font-weight="bold" letter-spacing="2">ГЕРМАНИЯ    /    56 ПЧЁЛ</text>
<text x="40" y="81" font-size="31" font-family="Georgia, serif">На сколько метров промахнулся прогноз?</text>
<g font-size="16">
<circle cx="48" cy="116" r="6" fill="#ba4e2e"/><text x="64" y="121">wagglefit</text>
<circle cx="189" cy="116" r="6" fill="#087268"/><text x="205" y="121">Обратная формула</text>
<text x="870" y="121" text-anchor="end" fill="#605d55">Медиана абсолютной ошибки, м</text>
</g><g font-size="15" text-anchor="end" fill="#625f58">"""
]
for tick in range(0, 1601, 400):
    y = 372 - tick * 0.133
    svg.append(
        f'<path d="M90 {y}H870" stroke="#d8d5c9"/><text x="77" y="{y + 5}">{tick}</text>'
    )
svg.append('</g><g text-anchor="middle" font-size="15">')
for i, row in enumerate(points):
    x = 118 + i * 90
    y1, y2 = [
        372 - float(row[key + "_median_abs_m"]) * 0.133 for key in ["code", "inverse"]
    ]
    svg.append(f'<path d="M{x} {y1:.2f}V{y2:.2f}" stroke="#c3bbab" stroke-width="2"/>')
    for y, colour, offset in [(y1, "#ba4e2e", -13), (y2, "#087268", -13)]:
        svg.append(f'<circle cx="{x}" cy="{y:.2f}" r="6" fill="{colour}"/>')
        if i in [0, 8]:
            svg.append(
                f'<text x="{x}" y="{y + offset:.2f}" fill="{colour}" font-weight="bold">{round((372 - y) / 0.133)}</text>'
            )
    svg.append(f'<text x="{x}" y="399">{int(float(row["distance_m"]))}</text>')
svg.append(
    '<text x="478" y="436" font-size="16">Расстояние от улья до кормушки, м</text></g></g></svg>'
)
(root / "germany.svg").write_text("\n".join(svg) + "\n")
