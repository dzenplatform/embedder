#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Render benchmark JSON files as an SVG chart.")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("inputs", nargs="+", type=Path)
    args = parser.parse_args()
    results = [(path.stem, json.loads(path.read_text())) for path in args.inputs]
    width, height, margin, chart_height = 960, 480, 80, 280
    values = [item[1]["priorities"][priority]["requests_per_second"] for item in results for priority in ("realtime", "batch")]
    maximum = max(values, default=1) * 1.15
    bar_width = 48
    group_width = (width - 2 * margin) / max(len(results), 1)
    elements = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#12151b"/>',
        '<text x="80" y="42" fill="#edf1f8" font-family="Arial" font-size="24">Dzen Embedder throughput — deepvk/USER-bge-m3</text>',
        f'<line x1="{margin}" y1="{margin + chart_height}" x2="{width - margin}" y2="{margin + chart_height}" stroke="#9cadc5"/>',
        '<text x="80" y="390" fill="#9cadc5" font-family="Arial" font-size="13">orange: realtime requests/s · blue: batch requests/s</text>',
    ]
    for index, (name, result) in enumerate(results):
        x = margin + index * group_width + group_width / 2 - bar_width
        blocked = result.get("status") == "blocked"
        for offset, (priority, color) in enumerate((("realtime", "#f18b58"), ("batch", "#5fa8ed"))):
            value = result["priorities"][priority]["requests_per_second"]
            bar_height = chart_height * value / maximum
            bar_x = x + offset * (bar_width + 12)
            bar_y = margin + chart_height - bar_height
            elements.extend((
                f'<rect x="{bar_x:.1f}" y="{bar_y:.1f}" width="{bar_width}" height="{bar_height:.1f}" fill="{color}" rx="4"/>',
                f'<text x="{bar_x + bar_width / 2:.1f}" y="{bar_y - 8:.1f}" text-anchor="middle" fill="#edf1f8" font-family="Arial" font-size="13">{value:.1f}</text>',
            ))
        elements.append(f'<text x="{x + bar_width + 6:.1f}" y="{margin + chart_height + 26}" text-anchor="middle" fill="#edf1f8" font-family="Arial" font-size="14">{name}</text>')
        if blocked:
            elements.append(f'<text x="{x + bar_width + 6:.1f}" y="{margin + chart_height - 12}" text-anchor="middle" fill="#f18b58" font-family="Arial" font-size="13">blocked</text>')
    elements.append("</svg>")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(elements) + "\n")


if __name__ == "__main__":
    main()
