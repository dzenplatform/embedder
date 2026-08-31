#!/usr/bin/env python3
"""Render connection-capacity benchmark results as an SVG chart."""

from __future__ import annotations

import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "reports" / "capacity"
OUTPUT = ROOT / "docs" / "benchmarks" / "connection-capacity.svg"
HOSTS = (
    ("local-m2-max-mps", "Apple M2 Max (MPS)", "#60a5fa"),
    ("dzen-dev-gtx1080", "dzen.dev GTX 1080", "#f59e0b"),
    ("bear-cpu", "bear.infraforecast.com CPU", "#34d399"),
)
SCENARIOS = ("realtime", "batch", "mixed")


def read_result(host: str, scenario: str) -> dict[str, object]:
    return json.loads((RESULTS / host / f"{scenario}.json").read_text())


def x_position(connections: int, left: int, width: int) -> float:
    return left + (math.log2(connections) / 6) * width


def y_position(value: float, top: int, height: int) -> float:
    # Logarithmic scale keeps CPU batch throughput visible beside MPS realtime.
    low, high = 1.0, 600.0
    clamped = min(max(value, low), high)
    return top + height * (1 - math.log10(clamped / low) / math.log10(high / low))


def main() -> None:
    width, height = 1440, 730
    panel_width, panel_height = 405, 400
    panel_top, start_left = 180, 80
    elements = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#10151f"/>',
        '<text x="80" y="46" fill="#f8fafc" font-family="Arial, sans-serif" font-size="25" font-weight="700">Dzen Embedder connection capacity</text>',
        '<text x="80" y="76" fill="#b8c2d1" font-family="Arial, sans-serif" font-size="15">deepvk/USER-bge-m3 · 4 requests per connection · log scale: requests/s</text>',
    ]
    for index, (host, label, color) in enumerate(HOSTS):
        legend_x = 80 + index * 360
        elements.extend((
            f'<circle cx="{legend_x}" cy="105" r="6" fill="{color}"/>',
            f'<text x="{legend_x + 14}" y="110" fill="#d7deea" font-family="Arial, sans-serif" font-size="14">{label}</text>',
        ))

    for panel_index, scenario in enumerate(SCENARIOS):
        left = start_left + panel_index * 465
        right = left + panel_width
        bottom = panel_top + panel_height
        elements.extend((
            f'<text x="{left}" y="160" fill="#f8fafc" font-family="Arial, sans-serif" font-size="19" font-weight="700">{scenario.title()}</text>',
            f'<rect x="{left}" y="{panel_top}" width="{panel_width}" height="{panel_height}" fill="#151c29" stroke="#334155"/>',
        ))
        for tick in (1, 10, 100, 600):
            y = y_position(tick, panel_top, panel_height)
            elements.extend((
                f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="#334155" stroke-dasharray="3 4"/>',
                f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" fill="#94a3b8" font-family="Arial, sans-serif" font-size="12">{tick:g}</text>',
            ))
        for connections in (1, 2, 4, 8, 16, 32, 64):
            x = x_position(connections, left, panel_width)
            elements.extend((
                f'<line x1="{x:.1f}" y1="{bottom}" x2="{x:.1f}" y2="{bottom + 5}" stroke="#94a3b8"/>',
                f'<text x="{x:.1f}" y="{bottom + 23}" text-anchor="middle" fill="#94a3b8" font-family="Arial, sans-serif" font-size="12">{connections}</text>',
            ))
        elements.append(f'<text x="{left + panel_width / 2:.1f}" y="{bottom + 50}" text-anchor="middle" fill="#b8c2d1" font-family="Arial, sans-serif" font-size="13">concurrent connections</text>')

        for host, _, color in HOSTS:
            result = read_result(host, scenario)
            levels = result["levels"]
            points = " ".join(
                f'{x_position(level["connections"], left, panel_width):.1f},{y_position(level["requests_per_second"], panel_top, panel_height):.1f}'
                for level in levels
            )
            elements.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="3"/>')
            for level in levels:
                x = x_position(level["connections"], left, panel_width)
                y = y_position(level["requests_per_second"], panel_top, panel_height)
                elements.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{color}"/>')
                if level["failed"]:
                    elements.extend((
                        f'<path d="M {x - 6:.1f} {y - 6:.1f} L {x + 6:.1f} {y + 6:.1f} M {x + 6:.1f} {y - 6:.1f} L {x - 6:.1f} {y + 6:.1f}" stroke="#fb7185" stroke-width="3"/>',
                        f'<text x="{x - 4:.1f}" y="{y - 12:.1f}" text-anchor="end" fill="#fda4af" font-family="Arial, sans-serif" font-size="12">failure: {level["status_codes"]}</text>',
                    ))
    elements.extend((
        '<text x="80" y="695" fill="#94a3b8" font-family="Arial, sans-serif" font-size="12">A red cross marks the first level with a non-200 response. No cross means no failure through 64 connections.</text>',
        '</svg>',
    ))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(elements) + "\n")


if __name__ == "__main__":
    main()
