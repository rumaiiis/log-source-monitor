"""Data models for log source monitoring."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


class AlertSeverity(Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class AlertType(Enum):
    VOLUME_SPIKE = "volume_spike"
    VOLUME_DROP = "volume_drop"
    INGESTION_GAP = "ingestion_gap"
    STALE_SOURCE = "stale_source"
    FORMAT_DRIFT = "format_drift"


class SourceStatus(Enum):
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"
    STALE = "stale"
    UNKNOWN = "unknown"


@dataclass
class LogSource:
    name: str
    source_type: str
    hostname: str
    expected_interval_minutes: int = 60
    expected_fields: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)


@dataclass
class VolumeRecord:
    source_name: str
    timestamp: datetime
    event_count: int
    byte_count: int = 0
    fields_seen: list[str] = field(default_factory=list)


@dataclass
class HealthCheck:
    source_name: str
    checked_at: datetime
    status: SourceStatus
    last_seen: Optional[datetime] = None
    avg_volume: float = 0.0
    current_volume: int = 0
    z_score: float = 0.0
    gap_minutes: float = 0.0
    missing_fields: list[str] = field(default_factory=list)
    new_fields: list[str] = field(default_factory=list)
    alerts: list[Alert] = field(default_factory=list)


@dataclass
class Alert:
    alert_type: AlertType
    severity: AlertSeverity
    source_name: str
    message: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    details: dict = field(default_factory=dict)


@dataclass
class HealthReport:
    generated_at: datetime
    sources_total: int
    sources_healthy: int
    sources_warning: int
    sources_critical: int
    sources_stale: int
    checks: list[HealthCheck]
    alerts: list[Alert]
