"""Shared fixtures for log-source-monitor tests."""

from __future__ import annotations

import tempfile
from datetime import datetime, timedelta, timezone

import pytest

from log_source_monitor.models import LogSource, VolumeRecord
from log_source_monitor.storage import MetricStore


@pytest.fixture
def store():
    with tempfile.NamedTemporaryFile(suffix=".db") as f:
        s = MetricStore(db_path=f.name)
        yield s
        s.close()


@pytest.fixture
def sample_source():
    return LogSource(
        name="test-firewall",
        source_type="syslog",
        hostname="fw-01.corp.test",
        expected_interval_minutes=60,
        expected_fields=["src_ip", "dst_ip", "dst_port", "action"],
        tags=["network", "firewall"],
    )


@pytest.fixture
def sample_records():
    """Generate 24 hours of steady volume records."""
    now = datetime.now(timezone.utc)
    records = []
    for h in range(24, 0, -1):
        records.append(
            VolumeRecord(
                source_name="test-firewall",
                timestamp=now - timedelta(hours=h),
                event_count=8000 + (h * 10),
                byte_count=4000000,
                fields_seen=["src_ip", "dst_ip", "dst_port", "action"],
            )
        )
    return records


@pytest.fixture
def spike_records(sample_records):
    """Records with a volume spike in the last entry."""
    records = list(sample_records)
    records[-1] = VolumeRecord(
        source_name="test-firewall",
        timestamp=records[-1].timestamp,
        event_count=80000,
        byte_count=40000000,
        fields_seen=["src_ip", "dst_ip", "dst_port", "action"],
    )
    return records


@pytest.fixture
def gap_records():
    """Records with a 6-hour gap in the middle."""
    now = datetime.now(timezone.utc)
    records = []
    for h in range(24, 10, -1):
        records.append(
            VolumeRecord(
                source_name="test-firewall",
                timestamp=now - timedelta(hours=h),
                event_count=8000,
                byte_count=4000000,
                fields_seen=["src_ip", "dst_ip", "dst_port", "action"],
            )
        )
    for h in range(4, 0, -1):
        records.append(
            VolumeRecord(
                source_name="test-firewall",
                timestamp=now - timedelta(hours=h),
                event_count=8000,
                byte_count=4000000,
                fields_seen=["src_ip", "dst_ip", "dst_port", "action"],
            )
        )
    return records


@pytest.fixture
def drift_records():
    """Records with field schema drift in recent entries."""
    now = datetime.now(timezone.utc)
    records = []
    for h in range(24, 5, -1):
        records.append(
            VolumeRecord(
                source_name="test-firewall",
                timestamp=now - timedelta(hours=h),
                event_count=8000,
                byte_count=4000000,
                fields_seen=["src_ip", "dst_ip", "dst_port", "action"],
            )
        )
    for h in range(5, 0, -1):
        records.append(
            VolumeRecord(
                source_name="test-firewall",
                timestamp=now - timedelta(hours=h),
                event_count=8000,
                byte_count=4000000,
                fields_seen=["src_ip", "dst_ip", "dst_port", "unexpected_field"],
            )
        )
    return records
