"""Detect gaps in log ingestion -- time windows with missing or reduced log data."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from log_source_monitor.models import LogSource, VolumeRecord


@dataclass
class LogGap:
    source_name: str = ""
    gap_start: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    gap_end: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    expected_events: int = 0
    actual_events: int = 0
    gap_minutes: float = 0.0
    severity: str = "warning"
    description: str = ""


@dataclass
class GapReport:
    total_sources: int = 0
    sources_with_gaps: int = 0
    total_gaps: int = 0
    total_gap_minutes: float = 0.0
    gaps: list[LogGap] = field(default_factory=list)
    coverage_pct: float = 100.0


def detect_gaps(
    source: LogSource,
    records: list[VolumeRecord],
    window_minutes: int = 60,
    min_gap_minutes: int = 5,
) -> list[LogGap]:
    """Find time windows where a source has no or abnormally low log volume."""
    if not records:
        return []

    sorted_records = sorted(records, key=lambda r: r.timestamp)
    gaps: list[LogGap] = []

    for i in range(len(sorted_records) - 1):
        current = sorted_records[i]
        next_rec = sorted_records[i + 1]

        delta_minutes = (next_rec.timestamp - current.timestamp).total_seconds() / 60
        expected_interval = source.expected_interval_minutes

        if delta_minutes > expected_interval * 1.5 and delta_minutes >= min_gap_minutes:
            severity = "critical" if delta_minutes > expected_interval * 3 else "warning"
            gaps.append(LogGap(
                source_name=source.name,
                gap_start=current.timestamp,
                gap_end=next_rec.timestamp,
                expected_events=max(1, int(delta_minutes / expected_interval) * current.event_count),
                actual_events=0,
                gap_minutes=round(delta_minutes, 1),
                severity=severity,
                description=f"No logs for {delta_minutes:.0f} minutes "
                            f"(expected every {expected_interval}min)",
            ))

    for rec in sorted_records:
        avg_events = sum(r.event_count for r in sorted_records) / len(sorted_records)
        if avg_events > 0 and rec.event_count < avg_events * 0.1 and rec.event_count > 0:
            gaps.append(LogGap(
                source_name=source.name,
                gap_start=rec.timestamp,
                gap_end=rec.timestamp + timedelta(minutes=source.expected_interval_minutes),
                expected_events=int(avg_events),
                actual_events=rec.event_count,
                gap_minutes=float(source.expected_interval_minutes),
                severity="warning",
                description=f"Volume drop: {rec.event_count} events vs {avg_events:.0f} average",
            ))

    return gaps


def build_gap_report(
    sources: list[LogSource],
    records_by_source: dict[str, list[VolumeRecord]],
    window_minutes: int = 60,
) -> GapReport:
    """Build a comprehensive gap report across all log sources."""
    all_gaps: list[LogGap] = []
    sources_with_gaps = 0

    for source in sources:
        source_records = records_by_source.get(source.name, [])
        gaps = detect_gaps(source, source_records, window_minutes)
        if gaps:
            sources_with_gaps += 1
            all_gaps.extend(gaps)

    total_gap_minutes = sum(g.gap_minutes for g in all_gaps)

    total_expected_minutes = 0
    for source in sources:
        recs = records_by_source.get(source.name, [])
        if len(recs) >= 2:
            span = (max(r.timestamp for r in recs) - min(r.timestamp for r in recs)).total_seconds() / 60
            total_expected_minutes += span

    coverage = 100.0
    if total_expected_minutes > 0:
        coverage = max(0, (1 - total_gap_minutes / total_expected_minutes) * 100)

    all_gaps.sort(key=lambda g: g.gap_start)

    return GapReport(
        total_sources=len(sources),
        sources_with_gaps=sources_with_gaps,
        total_gaps=len(all_gaps),
        total_gap_minutes=round(total_gap_minutes, 1),
        gaps=all_gaps,
        coverage_pct=round(coverage, 1),
    )


def format_gap_report(report: GapReport) -> str:
    """Format gap report as terminal text."""
    lines = [
        "Log Ingestion Gap Report",
        "=" * 60,
        f"Sources monitored: {report.total_sources}",
        f"Sources with gaps: {report.sources_with_gaps}",
        f"Total gaps found:  {report.total_gaps}",
        f"Total gap time:    {report.total_gap_minutes:.0f} minutes",
        f"Coverage:          {report.coverage_pct}%",
        "",
    ]

    if not report.gaps:
        lines.append("No gaps detected -- all sources reporting within expected intervals.")
        return "\n".join(lines)

    lines.append(f"{'Source':<25s} {'Start':<20s} {'Duration':>10s} {'Severity':<10s}")
    lines.append("-" * 70)

    for gap in report.gaps:
        start = gap.gap_start.strftime("%Y-%m-%d %H:%M")
        duration = f"{gap.gap_minutes:.0f}min"
        lines.append(
            f"{gap.source_name:<25s} {start:<20s} {duration:>10s} {gap.severity:<10s}"
        )
        lines.append(f"  {gap.description}")

    return "\n".join(lines)
