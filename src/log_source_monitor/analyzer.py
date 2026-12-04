"""Analysis engine for log source health checks."""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Optional

from log_source_monitor.models import (
    Alert,
    AlertSeverity,
    AlertType,
    HealthCheck,
    LogSource,
    SourceStatus,
    VolumeRecord,
)


def compute_z_score(values: list[int], current: int) -> float:
    """Compute z-score of current value against historical values."""
    if len(values) < 3:
        return 0.0
    mean = sum(values) / len(values)
    variance = sum((v - mean) ** 2 for v in values) / len(values)
    std = math.sqrt(variance)
    if std == 0:
        return 0.0
    return (current - mean) / std


def detect_volume_anomaly(
    records: list[VolumeRecord],
    spike_threshold: float = 3.0,
    drop_threshold: float = -2.5,
) -> Optional[Alert]:
    """Detect volume spikes or drops using z-score analysis."""
    if len(records) < 4:
        return None

    sorted_recs = sorted(records, key=lambda r: r.timestamp)
    historical = [r.event_count for r in sorted_recs[:-1]]
    current = sorted_recs[-1].event_count
    source_name = sorted_recs[-1].source_name

    z = compute_z_score(historical, current)

    if z >= spike_threshold:
        return Alert(
            alert_type=AlertType.VOLUME_SPIKE,
            severity=AlertSeverity.WARNING,
            source_name=source_name,
            message=f"Volume spike detected: {current} events (z-score: {z:.2f}, mean: {sum(historical)/len(historical):.0f})",
            details={"z_score": round(z, 2), "current": current, "mean": round(sum(historical)/len(historical), 1)},
        )
    elif z <= drop_threshold:
        return Alert(
            alert_type=AlertType.VOLUME_DROP,
            severity=AlertSeverity.CRITICAL,
            source_name=source_name,
            message=f"Volume drop detected: {current} events (z-score: {z:.2f}, mean: {sum(historical)/len(historical):.0f})",
            details={"z_score": round(z, 2), "current": current, "mean": round(sum(historical)/len(historical), 1)},
        )
    return None


def detect_ingestion_gap(
    records: list[VolumeRecord],
    expected_interval_minutes: int,
    tolerance_factor: float = 2.0,
) -> Optional[Alert]:
    """Detect gaps in log ingestion exceeding expected interval."""
    if len(records) < 2:
        return None

    sorted_recs = sorted(records, key=lambda r: r.timestamp)
    max_gap_minutes = 0.0
    gap_start = None
    gap_end = None

    for i in range(1, len(sorted_recs)):
        delta = (sorted_recs[i].timestamp - sorted_recs[i - 1].timestamp).total_seconds() / 60
        if delta > max_gap_minutes:
            max_gap_minutes = delta
            gap_start = sorted_recs[i - 1].timestamp
            gap_end = sorted_recs[i].timestamp

    threshold = expected_interval_minutes * tolerance_factor
    if max_gap_minutes > threshold:
        severity = AlertSeverity.CRITICAL if max_gap_minutes > threshold * 2 else AlertSeverity.WARNING
        return Alert(
            alert_type=AlertType.INGESTION_GAP,
            severity=severity,
            source_name=sorted_recs[0].source_name,
            message=f"Ingestion gap of {max_gap_minutes:.0f} minutes detected (expected max: {threshold:.0f} min)",
            details={
                "gap_minutes": round(max_gap_minutes, 1),
                "threshold_minutes": threshold,
                "gap_start": gap_start.isoformat() if gap_start else None,
                "gap_end": gap_end.isoformat() if gap_end else None,
            },
        )
    return None


def detect_stale_source(
    source: LogSource,
    latest_record: Optional[VolumeRecord],
    now: Optional[datetime] = None,
    stale_factor: float = 4.0,
) -> Optional[Alert]:
    """Detect sources that have gone silent beyond their expected interval."""
    if not latest_record:
        return Alert(
            alert_type=AlertType.STALE_SOURCE,
            severity=AlertSeverity.CRITICAL,
            source_name=source.name,
            message="No volume records found for this source",
        )

    now = now or datetime.now(timezone.utc)
    minutes_since = (now - latest_record.timestamp).total_seconds() / 60
    threshold = source.expected_interval_minutes * stale_factor

    if minutes_since > threshold:
        return Alert(
            alert_type=AlertType.STALE_SOURCE,
            severity=AlertSeverity.CRITICAL,
            source_name=source.name,
            message=f"Source stale for {minutes_since:.0f} minutes (threshold: {threshold:.0f} min)",
            details={
                "minutes_since_last": round(minutes_since, 1),
                "threshold_minutes": threshold,
                "last_seen": latest_record.timestamp.isoformat(),
            },
        )
    return None


def detect_format_drift(
    source: LogSource,
    records: list[VolumeRecord],
    window: int = 5,
) -> Optional[Alert]:
    """Detect when log field schemas change compared to expected fields."""
    if not source.expected_fields or len(records) < window:
        return None

    sorted_recs = sorted(records, key=lambda r: r.timestamp, reverse=True)
    recent = sorted_recs[:window]

    expected = set(source.expected_fields)
    missing: set[str] = set()
    new_fields: set[str] = set()

    for rec in recent:
        seen = set(rec.fields_seen)
        missing.update(expected - seen)
        new_fields.update(seen - expected)

    if missing or new_fields:
        parts = []
        if missing:
            parts.append(f"missing: {', '.join(sorted(missing))}")
        if new_fields:
            parts.append(f"new: {', '.join(sorted(new_fields))}")
        return Alert(
            alert_type=AlertType.FORMAT_DRIFT,
            severity=AlertSeverity.WARNING,
            source_name=source.name,
            message=f"Field schema drift detected -- {'; '.join(parts)}",
            details={
                "missing_fields": sorted(missing),
                "new_fields": sorted(new_fields),
                "expected_fields": sorted(expected),
            },
        )
    return None


def run_health_check(
    source: LogSource,
    records: list[VolumeRecord],
    now: Optional[datetime] = None,
) -> HealthCheck:
    """Run all health checks for a single log source."""
    now = now or datetime.now(timezone.utc)
    alerts: list[Alert] = []

    latest = sorted(records, key=lambda r: r.timestamp)[-1] if records else None
    volumes = [r.event_count for r in records]
    avg_vol = sum(volumes) / len(volumes) if volumes else 0.0
    current_vol = latest.event_count if latest else 0
    z = compute_z_score(volumes[:-1], current_vol) if len(volumes) > 1 else 0.0

    gap_minutes = 0.0
    if latest:
        gap_minutes = (now - latest.timestamp).total_seconds() / 60

    vol_alert = detect_volume_anomaly(records)
    if vol_alert:
        alerts.append(vol_alert)

    gap_alert = detect_ingestion_gap(records, source.expected_interval_minutes)
    if gap_alert:
        alerts.append(gap_alert)

    stale_alert = detect_stale_source(source, latest, now)
    if stale_alert:
        alerts.append(stale_alert)

    drift_alert = detect_format_drift(source, records)
    if drift_alert:
        alerts.append(drift_alert)

    missing_fields: list[str] = []
    new_fields: list[str] = []
    if drift_alert and drift_alert.details:
        missing_fields = drift_alert.details.get("missing_fields", [])
        new_fields = drift_alert.details.get("new_fields", [])

    status = _derive_status(alerts)

    return HealthCheck(
        source_name=source.name,
        checked_at=now,
        status=status,
        last_seen=latest.timestamp if latest else None,
        avg_volume=avg_vol,
        current_volume=current_vol,
        z_score=round(z, 2),
        gap_minutes=round(gap_minutes, 1),
        missing_fields=missing_fields,
        new_fields=new_fields,
        alerts=alerts,
    )


def _derive_status(alerts: list[Alert]) -> SourceStatus:
    if not alerts:
        return SourceStatus.HEALTHY
    severities = {a.severity for a in alerts}
    types = {a.alert_type for a in alerts}
    if AlertType.STALE_SOURCE in types:
        return SourceStatus.STALE
    if AlertSeverity.CRITICAL in severities:
        return SourceStatus.CRITICAL
    if AlertSeverity.WARNING in severities:
        return SourceStatus.WARNING
    return SourceStatus.HEALTHY
