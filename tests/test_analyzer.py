"""Tests for the analysis engine."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from log_source_monitor.analyzer import (
    compute_z_score,
    detect_format_drift,
    detect_ingestion_gap,
    detect_stale_source,
    detect_volume_anomaly,
    run_health_check,
)
from log_source_monitor.models import (
    AlertType,
    LogSource,
    SourceStatus,
    VolumeRecord,
)


class TestComputeZScore:
    def test_normal_value(self):
        values = [100, 100, 100, 100]
        assert compute_z_score(values, 100) == 0.0

    def test_spike(self):
        values = [98, 102, 97, 103, 100]
        z = compute_z_score(values, 500)
        assert z > 3.0

    def test_drop(self):
        values = [98, 102, 97, 103, 100]
        z = compute_z_score(values, 10)
        assert z < -2.0

    def test_insufficient_data(self):
        assert compute_z_score([100, 200], 150) == 0.0

    def test_zero_std(self):
        assert compute_z_score([50, 50, 50], 50) == 0.0


class TestDetectVolumeAnomaly:
    def test_spike_detected(self, spike_records):
        alert = detect_volume_anomaly(spike_records)
        assert alert is not None
        assert alert.alert_type == AlertType.VOLUME_SPIKE

    def test_no_anomaly(self, sample_records):
        alert = detect_volume_anomaly(sample_records)
        assert alert is None

    def test_too_few_records(self):
        now = datetime.now(timezone.utc)
        records = [
            VolumeRecord("test", now - timedelta(hours=2), 100, fields_seen=[]),
            VolumeRecord("test", now - timedelta(hours=1), 100, fields_seen=[]),
        ]
        assert detect_volume_anomaly(records) is None

    def test_drop_detected(self, sample_records):
        records = list(sample_records)
        records[-1] = VolumeRecord(
            "test-firewall", records[-1].timestamp, 10, fields_seen=[]
        )
        alert = detect_volume_anomaly(records, drop_threshold=-2.0)
        assert alert is not None
        assert alert.alert_type == AlertType.VOLUME_DROP


class TestDetectIngestionGap:
    def test_gap_detected(self, gap_records):
        alert = detect_ingestion_gap(gap_records, expected_interval_minutes=60)
        assert alert is not None
        assert alert.alert_type == AlertType.INGESTION_GAP

    def test_no_gap(self, sample_records):
        alert = detect_ingestion_gap(sample_records, expected_interval_minutes=60)
        assert alert is None

    def test_single_record(self):
        now = datetime.now(timezone.utc)
        records = [VolumeRecord("test", now, 100, fields_seen=[])]
        assert detect_ingestion_gap(records, 60) is None


class TestDetectStaleSource:
    def test_stale_detected(self, sample_source):
        now = datetime.now(timezone.utc)
        old_record = VolumeRecord(
            "test-firewall", now - timedelta(hours=10), 100, fields_seen=[]
        )
        alert = detect_stale_source(sample_source, old_record, now)
        assert alert is not None
        assert alert.alert_type == AlertType.STALE_SOURCE

    def test_not_stale(self, sample_source):
        now = datetime.now(timezone.utc)
        recent = VolumeRecord(
            "test-firewall", now - timedelta(minutes=30), 100, fields_seen=[]
        )
        alert = detect_stale_source(sample_source, recent, now)
        assert alert is None

    def test_no_records(self, sample_source):
        alert = detect_stale_source(sample_source, None)
        assert alert is not None
        assert alert.alert_type == AlertType.STALE_SOURCE


class TestDetectFormatDrift:
    def test_drift_detected(self, sample_source, drift_records):
        alert = detect_format_drift(sample_source, drift_records)
        assert alert is not None
        assert alert.alert_type == AlertType.FORMAT_DRIFT
        assert "action" in alert.details["missing_fields"]
        assert "unexpected_field" in alert.details["new_fields"]

    def test_no_drift(self, sample_source, sample_records):
        alert = detect_format_drift(sample_source, sample_records)
        assert alert is None

    def test_no_expected_fields(self, sample_records):
        source = LogSource("test", "syslog", "host.test", expected_fields=[])
        assert detect_format_drift(source, sample_records) is None


class TestRunHealthCheck:
    def test_healthy_source(self, sample_source, sample_records):
        check = run_health_check(sample_source, sample_records)
        assert check.status == SourceStatus.HEALTHY
        assert len(check.alerts) == 0

    def test_spike_generates_warning(self, sample_source, spike_records):
        check = run_health_check(sample_source, spike_records)
        assert check.status in (SourceStatus.WARNING, SourceStatus.CRITICAL)
        assert len(check.alerts) > 0

    def test_empty_records(self, sample_source):
        check = run_health_check(sample_source, [])
        assert check.status == SourceStatus.STALE
