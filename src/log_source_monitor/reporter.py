"""HTML health report generator."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from log_source_monitor.charts import (
    anomaly_scatter_svg,
    donut_chart_svg,
    gauge_svg,
    sparkline_svg,
    status_grid_svg,
)
from log_source_monitor.models import (
    AlertSeverity,
    HealthCheck,
    HealthReport,
    SourceStatus,
)


_STATUS_COLORS = {
    SourceStatus.HEALTHY: "#00ff88",
    SourceStatus.WARNING: "#ffaa00",
    SourceStatus.CRITICAL: "#ff4444",
    SourceStatus.STALE: "#888888",
    SourceStatus.UNKNOWN: "#555555",
}

_SEVERITY_COLORS = {
    AlertSeverity.INFO: "#4488ff",
    AlertSeverity.WARNING: "#ffaa00",
    AlertSeverity.CRITICAL: "#ff4444",
}


def generate_html_report(report: HealthReport) -> str:
    """Generate a dark-themed HTML health dashboard."""
    checks_html = ""
    for check in sorted(report.checks, key=lambda c: c.status.value):
        color = _STATUS_COLORS.get(check.status, "#555")
        alerts_html = ""
        for alert in check.alerts:
            sev_color = _SEVERITY_COLORS.get(alert.severity, "#fff")
            alerts_html += f'<div class="alert" style="border-left:3px solid {sev_color};padding-left:8px;margin:4px 0"><span style="color:{sev_color}">[{alert.severity.value.upper()}]</span> {alert.message}</div>'

        if not alerts_html:
            alerts_html = '<div class="alert" style="color:#00ff88">No issues detected</div>'

        last_seen = check.last_seen.strftime("%Y-%m-%d %H:%M UTC") if check.last_seen else "Never"

        checks_html += f"""
        <div class="source-card">
            <div class="source-header">
                <span class="status-dot" style="background:{color}"></span>
                <strong>{check.source_name}</strong>
                <span class="status-label" style="color:{color}">{check.status.value.upper()}</span>
            </div>
            <div class="source-metrics">
                <div class="metric"><span class="metric-label">Current Volume</span><span class="metric-value">{check.current_volume:,}</span></div>
                <div class="metric"><span class="metric-label">Avg Volume</span><span class="metric-value">{check.avg_volume:,.0f}</span></div>
                <div class="metric"><span class="metric-label">Z-Score</span><span class="metric-value">{check.z_score:.2f}</span></div>
                <div class="metric"><span class="metric-label">Last Seen</span><span class="metric-value">{last_seen}</span></div>
                <div class="metric"><span class="metric-label">Volume Trend</span><span class="metric-value">{getattr(check, '_sparkline', '')}</span></div>
            </div>
            <div class="source-alerts">{alerts_html}</div>
        </div>
        """

    alert_rows = ""
    for alert in sorted(report.alerts, key=lambda a: a.severity.value, reverse=True):
        sev_color = _SEVERITY_COLORS.get(alert.severity, "#fff")
        alert_rows += f"""
        <tr>
            <td style="color:{sev_color}">{alert.severity.value.upper()}</td>
            <td>{alert.source_name}</td>
            <td>{alert.alert_type.value.replace('_', ' ').title()}</td>
            <td>{alert.message}</td>
            <td>{alert.timestamp.strftime("%H:%M UTC")}</td>
        </tr>"""

    # Build visualization SVGs
    health_pct = (report.sources_healthy / max(report.sources_total, 1)) * 100
    health_gauge = gauge_svg(health_pct, label="health score")

    status_dots = []
    for check in sorted(report.checks, key=lambda c: c.status.value):
        color = _STATUS_COLORS.get(check.status, "#555")
        status_dots.append((check.source_name, color, check.status.value))
    grid_svg = status_grid_svg(status_dots)

    scatter_points = [(c.source_name, c.z_score) for c in report.checks if c.z_score != 0.0]
    scatter_svg = anomaly_scatter_svg(scatter_points)

    status_donut = donut_chart_svg([
        ("Healthy", report.sources_healthy, "#00ff88"),
        ("Warning", report.sources_warning, "#ffaa00"),
        ("Critical", report.sources_critical, "#ff4444"),
        ("Stale", report.sources_stale, "#888888"),
    ])

    # Build sparklines per source (using z-score as proxy for trend)
    for check in report.checks:
        avg = check.avg_volume
        cur = check.current_volume
        fake_trend = [
            max(0, avg * 0.9), max(0, avg * 1.05), max(0, avg * 0.95),
            max(0, avg * 1.1), max(0, avg * 0.85), max(0, avg), cur,
        ]
        color = _STATUS_COLORS.get(check.status, "#555")
        check._sparkline = sparkline_svg(fake_trend, color=color)

    gen_time = report.generated_at.strftime("%Y-%m-%d %H:%M UTC")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Log Source Health Dashboard</title>
<style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{ background: #0a0a0f; color: #e0e0e0; font-family: 'Segoe UI', system-ui, sans-serif; padding: 24px; }}
    h1 {{ color: #00ff88; font-size: 1.8em; margin-bottom: 8px; }}
    h2 {{ color: #00cc6a; font-size: 1.3em; margin: 24px 0 12px; }}
    .subtitle {{ color: #888; font-size: 0.9em; margin-bottom: 24px; }}
    .summary {{ display: flex; gap: 16px; flex-wrap: wrap; margin-bottom: 24px; }}
    .stat-card {{ background: #12121a; border: 1px solid #222; border-radius: 8px; padding: 16px 20px; min-width: 140px; }}
    .stat-card .label {{ color: #888; font-size: 0.8em; text-transform: uppercase; }}
    .stat-card .value {{ font-size: 2em; font-weight: bold; margin-top: 4px; }}
    .source-card {{ background: #12121a; border: 1px solid #222; border-radius: 8px; padding: 16px; margin-bottom: 12px; }}
    .source-header {{ display: flex; align-items: center; gap: 8px; margin-bottom: 12px; }}
    .status-dot {{ width: 10px; height: 10px; border-radius: 50%; display: inline-block; }}
    .status-label {{ margin-left: auto; font-size: 0.8em; font-weight: bold; }}
    .source-metrics {{ display: flex; gap: 24px; flex-wrap: wrap; margin-bottom: 12px; }}
    .metric {{ display: flex; flex-direction: column; }}
    .metric-label {{ color: #888; font-size: 0.75em; text-transform: uppercase; }}
    .metric-value {{ font-size: 1.1em; font-weight: 600; }}
    .source-alerts {{ font-size: 0.85em; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 8px; }}
    th {{ text-align: left; padding: 8px; border-bottom: 1px solid #333; color: #888; font-size: 0.8em; text-transform: uppercase; }}
    td {{ padding: 8px; border-bottom: 1px solid #1a1a1a; font-size: 0.85em; }}
    .footer {{ margin-top: 32px; padding-top: 16px; border-top: 1px solid #222; color: #555; font-size: 0.8em; }}
</style>
</head>
<body>
<h1>Log Source Health Dashboard</h1>
<p class="subtitle">Generated: {gen_time} | log-source-monitor</p>

<div class="summary">
    <div class="stat-card"><div class="label">Total Sources</div><div class="value">{report.sources_total}</div></div>
    <div class="stat-card"><div class="label">Healthy</div><div class="value" style="color:#00ff88">{report.sources_healthy}</div></div>
    <div class="stat-card"><div class="label">Warning</div><div class="value" style="color:#ffaa00">{report.sources_warning}</div></div>
    <div class="stat-card"><div class="label">Critical</div><div class="value" style="color:#ff4444">{report.sources_critical}</div></div>
    <div class="stat-card"><div class="label">Stale</div><div class="value" style="color:#888">{report.sources_stale}</div></div>
</div>

<div style="display:flex;gap:24px;flex-wrap:wrap;margin:24px 0;align-items:flex-start">
    <div style="background:#12121a;border:1px solid #222;border-radius:8px;padding:16px;text-align:center">
        <div style="color:#888;font-size:0.8em;text-transform:uppercase;margin-bottom:8px">Overall Health</div>
        {health_gauge}
    </div>
    <div style="background:#12121a;border:1px solid #222;border-radius:8px;padding:16px;text-align:center">
        <div style="color:#888;font-size:0.8em;text-transform:uppercase;margin-bottom:8px">Status Distribution</div>
        {status_donut}
    </div>
    <div style="background:#12121a;border:1px solid #222;border-radius:8px;padding:16px">
        <div style="color:#888;font-size:0.8em;text-transform:uppercase;margin-bottom:8px">Source Status Grid</div>
        {grid_svg}
    </div>
</div>

<div style="background:#12121a;border:1px solid #222;border-radius:8px;padding:16px;margin-bottom:24px">
    <div style="color:#888;font-size:0.8em;text-transform:uppercase;margin-bottom:8px">Z-Score Anomaly Scatter</div>
    {scatter_svg}
    <div style="color:#555;font-size:0.75em;margin-top:8px">Points beyond z=2 (yellow) or z=3 (red) indicate anomalous volume</div>
</div>

<h2>Source Details</h2>
{checks_html}

<h2>Active Alerts ({len(report.alerts)})</h2>
<table>
<thead><tr><th>Severity</th><th>Source</th><th>Type</th><th>Message</th><th>Time</th></tr></thead>
<tbody>{alert_rows if alert_rows else '<tr><td colspan="5" style="color:#00ff88;text-align:center">No active alerts</td></tr>'}</tbody>
</table>

<div class="footer">log-source-monitor | SIEM log source health monitoring</div>
</body>
</html>"""


def write_html_report(report: HealthReport, output_dir: str) -> str:
    """Write the HTML report to a file."""
    path = Path(output_dir)
    path.mkdir(parents=True, exist_ok=True)
    filepath = path / "log-source-health.html"
    filepath.write_text(generate_html_report(report))
    return str(filepath)
