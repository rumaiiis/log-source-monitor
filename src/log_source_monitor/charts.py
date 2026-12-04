"""Inline SVG chart generators for HTML reports."""

from __future__ import annotations

import math


def sparkline_svg(
    values: list[float],
    width: int = 180,
    height: int = 36,
    color: str = "#00ff88",
) -> str:
    """Small inline sparkline chart for volume trends."""
    if not values or max(values) == 0:
        return f'<svg width="{width}" height="{height}"></svg>'

    n = len(values)
    max_v = max(values) or 1
    padding = 2
    usable_w = width - padding * 2
    usable_h = height - padding * 2

    points = []
    for i, v in enumerate(values):
        x = padding + (i / max(n - 1, 1)) * usable_w
        y = padding + usable_h - (v / max_v) * usable_h
        points.append(f"{x:.1f},{y:.1f}")

    polyline = " ".join(points)
    fill_points = f"{padding},{padding + usable_h} {polyline} {padding + usable_w},{padding + usable_h}"

    return (
        f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">'
        f'<polygon points="{fill_points}" fill="{color}" fill-opacity="0.15" />'
        f'<polyline points="{polyline}" fill="none" stroke="{color}" stroke-width="1.5" />'
        f'<circle cx="{points[-1].split(",")[0]}" cy="{points[-1].split(",")[1]}" '
        f'r="2.5" fill="{color}" />'
        f"</svg>"
    )


def status_grid_svg(
    statuses: list[tuple[str, str, str]],
    cell_size: int = 14,
    cols: int = 8,
) -> str:
    """Grid of colored dots representing source health.

    statuses: list of (name, status_color, label)
    """
    if not statuses:
        return ""

    rows = math.ceil(len(statuses) / cols)
    gap = 4
    w = cols * (cell_size + gap) + gap
    h = rows * (cell_size + gap) + gap

    rects = []
    for i, (name, color, label) in enumerate(statuses):
        col = i % cols
        row = i // cols
        x = gap + col * (cell_size + gap)
        y = gap + row * (cell_size + gap)
        rects.append(
            f'<rect x="{x}" y="{y}" width="{cell_size}" height="{cell_size}" '
            f'rx="3" fill="{color}" opacity="0.9">'
            f"<title>{name}: {label}</title></rect>"
        )

    return (
        f'<svg width="{w}" height="{h}" xmlns="http://www.w3.org/2000/svg">'
        + "".join(rects)
        + "</svg>"
    )


def anomaly_scatter_svg(
    points: list[tuple[str, float]],
    width: int = 600,
    height: int = 180,
) -> str:
    """Scatter plot of z-scores over time.

    points: list of (source_name, z_score)
    """
    if not points:
        return ""

    margin = {"top": 20, "right": 20, "bottom": 30, "left": 50}
    plot_w = width - margin["left"] - margin["right"]
    plot_h = height - margin["top"] - margin["bottom"]

    max_z = max(abs(p[1]) for p in points) or 1
    max_z = max(max_z, 3.0)

    lines = [
        f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">',
        f'<rect width="{width}" height="{height}" fill="#0a0f0a" rx="6" />',
    ]

    gx = margin["left"]
    gy = margin["top"]

    # threshold lines
    for threshold, label, color in [(2.0, "z=2", "#ffaa00"), (3.0, "z=3", "#ff4444")]:
        if threshold <= max_z:
            y_pos = gy + plot_h / 2 - (threshold / max_z) * (plot_h / 2)
            y_neg = gy + plot_h / 2 + (threshold / max_z) * (plot_h / 2)
            lines.append(
                f'<line x1="{gx}" y1="{y_pos}" x2="{gx + plot_w}" y2="{y_pos}" '
                f'stroke="{color}" stroke-dasharray="4,3" stroke-opacity="0.5" />'
            )
            lines.append(
                f'<line x1="{gx}" y1="{y_neg}" x2="{gx + plot_w}" y2="{y_neg}" '
                f'stroke="{color}" stroke-dasharray="4,3" stroke-opacity="0.5" />'
            )
            lines.append(
                f'<text x="{gx - 4}" y="{y_pos + 4}" text-anchor="end" '
                f'fill="{color}" font-size="10">{label}</text>'
            )

    # zero line
    zero_y = gy + plot_h / 2
    lines.append(
        f'<line x1="{gx}" y1="{zero_y}" x2="{gx + plot_w}" y2="{zero_y}" '
        f'stroke="#333" stroke-width="1" />'
    )

    # dots
    n = len(points)
    for i, (name, z) in enumerate(points):
        x = gx + (i / max(n - 1, 1)) * plot_w
        y = zero_y - (z / max_z) * (plot_h / 2)
        if abs(z) >= 3:
            dot_color = "#ff4444"
        elif abs(z) >= 2:
            dot_color = "#ffaa00"
        else:
            dot_color = "#00ff88"
        lines.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{dot_color}" opacity="0.8">'
            f"<title>{name}: z={z:.2f}</title></circle>"
        )

    # axis labels
    lines.append(
        f'<text x="{gx - 4}" y="{zero_y + 4}" text-anchor="end" fill="#666" font-size="10">0</text>'
    )
    lines.append(
        f'<text x="{width / 2}" y="{height - 4}" text-anchor="middle" fill="#666" font-size="10">Log Sources</text>'
    )

    lines.append("</svg>")
    return "\n".join(lines)


def donut_chart_svg(
    segments: list[tuple[str, int, str]],
    size: int = 160,
    thickness: int = 24,
) -> str:
    """Donut chart with labeled segments.

    segments: list of (label, value, color)
    """
    total = sum(v for _, v, _ in segments)
    if total == 0:
        return ""

    cx = cy = size / 2
    r = (size - thickness) / 2 - 4
    circumference = 2 * math.pi * r

    lines = [
        f'<svg width="{size}" height="{size}" xmlns="http://www.w3.org/2000/svg">',
    ]

    offset = 0
    for label, value, color in segments:
        if value == 0:
            continue
        pct = value / total
        dash = pct * circumference
        gap = circumference - dash
        lines.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" '
            f'stroke="{color}" stroke-width="{thickness}" '
            f'stroke-dasharray="{dash:.2f} {gap:.2f}" '
            f'stroke-dashoffset="{-offset:.2f}" '
            f'transform="rotate(-90 {cx} {cy})">'
            f"<title>{label}: {value} ({pct:.0%})</title></circle>"
        )
        offset += dash

    # center text
    lines.append(
        f'<text x="{cx}" y="{cy - 4}" text-anchor="middle" fill="#c8e6c9" '
        f'font-size="20" font-weight="bold">{total}</text>'
    )
    lines.append(
        f'<text x="{cx}" y="{cy + 14}" text-anchor="middle" fill="#666" '
        f'font-size="10">total</text>'
    )

    lines.append("</svg>")
    return "\n".join(lines)


def bar_chart_svg(
    data: list[tuple[str, int, str]],
    width: int = 400,
    bar_height: int = 24,
    gap: int = 6,
) -> str:
    """Horizontal bar chart.

    data: list of (label, value, color)
    """
    if not data:
        return ""

    max_val = max(v for _, v, _ in data) or 1
    label_w = 120
    value_w = 50
    chart_w = width - label_w - value_w
    total_h = len(data) * (bar_height + gap) + gap

    lines = [
        f'<svg width="{width}" height="{total_h}" xmlns="http://www.w3.org/2000/svg">',
    ]

    y = gap
    for label, value, color in data:
        bar_w = max((value / max_val) * chart_w, 2)
        lines.append(
            f'<text x="{label_w - 8}" y="{y + bar_height / 2 + 4}" '
            f'text-anchor="end" fill="#c8e6c9" font-size="11">{label}</text>'
        )
        lines.append(
            f'<rect x="{label_w}" y="{y}" width="{bar_w:.1f}" height="{bar_height}" '
            f'rx="3" fill="{color}" opacity="0.85" />'
        )
        lines.append(
            f'<text x="{label_w + bar_w + 6}" y="{y + bar_height / 2 + 4}" '
            f'fill="#888" font-size="11">{value}</text>'
        )
        y += bar_height + gap

    lines.append("</svg>")
    return "\n".join(lines)


def gauge_svg(
    value: float,
    max_value: float = 100,
    size: int = 140,
    label: str = "",
) -> str:
    """Semi-circular gauge chart."""
    pct = min(value / max_value, 1.0) if max_value > 0 else 0
    cx = size / 2
    cy = size * 0.6
    r = size * 0.38

    if pct >= 0.9:
        color = "#00ff88"
    elif pct >= 0.7:
        color = "#f1c40f"
    elif pct >= 0.5:
        color = "#e67e22"
    else:
        color = "#e74c3c"

    arc_length = math.pi * r
    filled = pct * arc_length
    empty = arc_length - filled

    lines = [
        f'<svg width="{size}" height="{int(size * 0.7)}" xmlns="http://www.w3.org/2000/svg">',
        f'<path d="M {cx - r} {cy} A {r} {r} 0 1 1 {cx + r} {cy}" '
        f'fill="none" stroke="#1a2a1a" stroke-width="12" stroke-linecap="round" />',
        f'<path d="M {cx - r} {cy} A {r} {r} 0 1 1 {cx + r} {cy}" '
        f'fill="none" stroke="{color}" stroke-width="12" stroke-linecap="round" '
        f'stroke-dasharray="{filled:.1f} {empty:.1f}" />',
        f'<text x="{cx}" y="{cy - 6}" text-anchor="middle" fill="{color}" '
        f'font-size="22" font-weight="bold">{value:.0f}%</text>',
    ]
    if label:
        lines.append(
            f'<text x="{cx}" y="{cy + 12}" text-anchor="middle" fill="#888" '
            f'font-size="10">{label}</text>'
        )
    lines.append("</svg>")
    return "\n".join(lines)


def pie_chart_svg(
    segments: list[tuple[str, int, str]],
    size: int = 160,
) -> str:
    """Simple pie chart."""
    total = sum(v for _, v, _ in segments)
    if total == 0:
        return ""

    cx = cy = size / 2
    r = size / 2 - 8
    lines = [f'<svg width="{size}" height="{size}" xmlns="http://www.w3.org/2000/svg">']

    start_angle = -math.pi / 2
    for label, value, color in segments:
        if value == 0:
            continue
        pct = value / total
        end_angle = start_angle + 2 * math.pi * pct
        large_arc = 1 if pct > 0.5 else 0

        x1 = cx + r * math.cos(start_angle)
        y1 = cy + r * math.sin(start_angle)
        x2 = cx + r * math.cos(end_angle)
        y2 = cy + r * math.sin(end_angle)

        lines.append(
            f'<path d="M {cx} {cy} L {x1:.2f} {y1:.2f} '
            f'A {r} {r} 0 {large_arc} 1 {x2:.2f} {y2:.2f} Z" '
            f'fill="{color}" opacity="0.85">'
            f"<title>{label}: {value} ({pct:.0%})</title></path>"
        )
        start_angle = end_angle

    lines.append("</svg>")
    return "\n".join(lines)
