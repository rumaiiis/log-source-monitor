"""SLA compliance tracking -- check if sources meet uptime and volume targets."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional

from log_source_monitor.models import HealthCheck, SourceStatus, VolumeRecord


@dataclass
class SLATarget:
    uptime_pct: float = 99.5
    min_events_per_hour: int = 100
    max_gap_minutes: float = 30.0
    max_z_score: float = 3.0


@dataclass
class SLAResult:
    source_name: str
    target: SLATarget
    uptime_pct: float = 100.0
    avg_events_per_hour: float = 0.0
    max_observed_gap: float = 0.0
    volume_breaches: int = 0
    gap_breaches: int = 0
    compliant: bool = True
    breach_details: list[str] = field(default_factory=list)

    @property
    def grade(self) -> str:
        if self.uptime_pct >= 99.9 and self.compliant:
            return "A"
        if self.uptime_pct >= 99.5 and self.volume_breaches <= 1:
            return "B"
        if self.uptime_pct >= 99.0:
            return "C"
        if self.uptime_pct >= 95.0:
            return "D"
        return "F"


def check_sla(
    source_name: str,
    records: list[VolumeRecord],
    target: Optional[SLATarget] = None,
    window_hours: int = 24,
) -> SLAResult:
    if target is None:
        target = SLATarget()

    result = SLAResult(source_name=source_name, target=target)

    if not records:
        result.uptime_pct = 0.0
        result.compliant = False
        result.breach_details.append("No data - source appears offline")
        return result

    sorted_records = sorted(records, key=lambda r: r.timestamp)
    cutoff = datetime.now(timezone.utc) - timedelta(hours=window_hours)
    recent = [r for r in sorted_records if r.timestamp >= cutoff]

    if not recent:
        recent = sorted_records[-window_hours:] if len(sorted_records) > window_hours else sorted_records

    total_events = sum(r.event_count for r in recent)
    hours = max(len(recent), 1)
    result.avg_events_per_hour = total_events / hours

    gap_minutes_list = []
    for i in range(1, len(recent)):
        delta = (recent[i].timestamp - recent[i - 1].timestamp).total_seconds() / 60
        gap_minutes_list.append(delta)
        if delta > target.max_gap_minutes:
            result.gap_breaches += 1

    result.max_observed_gap = max(gap_minutes_list) if gap_minutes_list else 0.0

    for r in recent:
        if r.event_count < target.min_events_per_hour:
            result.volume_breaches += 1

    total_expected = window_hours * 60
    downtime_minutes = sum(g for g in gap_minutes_list if g > target.max_gap_minutes)
    result.uptime_pct = max(0.0, (1 - downtime_minutes / total_expected) * 100)

    if result.uptime_pct < target.uptime_pct:
        result.compliant = False
        result.breach_details.append(
            f"Uptime {result.uptime_pct:.2f}% below target {target.uptime_pct}%"
        )
    if result.volume_breaches > 0:
        result.breach_details.append(
            f"{result.volume_breaches} intervals below min volume ({target.min_events_per_hour}/hr)"
        )
    if result.gap_breaches > 0:
        result.compliant = False
        result.breach_details.append(
            f"{result.gap_breaches} gaps exceeded {target.max_gap_minutes}min threshold"
        )

    return result


def format_sla_report(results: list[SLAResult]) -> str:
    lines = [
        "=" * 70,
        "  SLA COMPLIANCE REPORT",
        "=" * 70,
    ]

    compliant = sum(1 for r in results if r.compliant)
    total = len(results)
    pct = (compliant / total * 100) if total > 0 else 0

    lines.append(f"  Compliant: {compliant}/{total} ({pct:.0f}%)")
    lines.append("")
    lines.append(f"  {'Source':<25} {'Grade':>5} {'Uptime':>8} {'Avg Vol':>10} {'Gaps':>5} {'Status':>10}")
    lines.append("  " + "-" * 65)

    for r in sorted(results, key=lambda x: x.uptime_pct):
        status = "OK" if r.compliant else "BREACH"
        lines.append(
            f"  {r.source_name:<25} {r.grade:>5} {r.uptime_pct:>7.2f}% "
            f"{r.avg_events_per_hour:>9.0f} {r.gap_breaches:>5} {status:>10}"
        )

    breached = [r for r in results if not r.compliant]
    if breached:
        lines.append("")
        lines.append("  SLA Breaches:")
        for r in breached:
            for detail in r.breach_details:
                lines.append(f"    {r.source_name}: {detail}")

    lines.append("=" * 70)
    return "\n".join(lines)
