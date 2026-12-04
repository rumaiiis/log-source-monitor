"""Alert threshold configuration and filtering."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from log_source_monitor.models import Alert, AlertSeverity, AlertType


@dataclass
class AlertThresholds:
    """Configurable thresholds for alert generation."""
    spike_z_score: float = 3.0
    drop_z_score: float = -2.5
    gap_tolerance_factor: float = 2.0
    stale_factor: float = 4.0
    min_history_records: int = 4

    @classmethod
    def strict(cls) -> AlertThresholds:
        return cls(
            spike_z_score=2.0,
            drop_z_score=-2.0,
            gap_tolerance_factor=1.5,
            stale_factor=2.0,
        )

    @classmethod
    def relaxed(cls) -> AlertThresholds:
        return cls(
            spike_z_score=4.0,
            drop_z_score=-3.5,
            gap_tolerance_factor=3.0,
            stale_factor=8.0,
        )


def filter_alerts(
    alerts: list[Alert],
    min_severity: Optional[AlertSeverity] = None,
    alert_types: Optional[list[AlertType]] = None,
    source_names: Optional[list[str]] = None,
) -> list[Alert]:
    """Filter alerts by severity, type, or source."""
    severity_order = {
        AlertSeverity.INFO: 0,
        AlertSeverity.WARNING: 1,
        AlertSeverity.CRITICAL: 2,
    }

    result = list(alerts)

    if min_severity is not None:
        min_level = severity_order.get(min_severity, 0)
        result = [a for a in result if severity_order.get(a.severity, 0) >= min_level]

    if alert_types:
        type_set = set(alert_types)
        result = [a for a in result if a.alert_type in type_set]

    if source_names:
        name_set = set(source_names)
        result = [a for a in result if a.source_name in name_set]

    return result


def sort_alerts(alerts: list[Alert], by: str = "severity") -> list[Alert]:
    """Sort alerts. Options: severity (default), time, source."""
    severity_order = {
        AlertSeverity.CRITICAL: 0,
        AlertSeverity.WARNING: 1,
        AlertSeverity.INFO: 2,
    }

    if by == "severity":
        return sorted(alerts, key=lambda a: severity_order.get(a.severity, 3))
    elif by == "time":
        return sorted(alerts, key=lambda a: a.timestamp, reverse=True)
    elif by == "source":
        return sorted(alerts, key=lambda a: a.source_name)
    return alerts


def summarize_alerts(alerts: list[Alert]) -> dict[str, int]:
    """Count alerts by type."""
    counts: dict[str, int] = {}
    for a in alerts:
        key = a.alert_type.value
        counts[key] = counts.get(key, 0) + 1
    return counts
