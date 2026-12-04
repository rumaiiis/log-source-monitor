"""Tests for alert filtering and threshold configuration."""

from __future__ import annotations

from datetime import datetime, timezone

from log_source_monitor.alerts import (
    AlertThresholds,
    filter_alerts,
    sort_alerts,
    summarize_alerts,
)
from log_source_monitor.models import Alert, AlertSeverity, AlertType


def _make_alert(
    alert_type=AlertType.VOLUME_SPIKE,
    severity=AlertSeverity.WARNING,
    source="test-src",
    msg="test alert",
):
    return Alert(
        alert_type=alert_type,
        severity=severity,
        source_name=source,
        message=msg,
        timestamp=datetime.now(timezone.utc),
    )


class TestAlertThresholds:
    def test_default(self):
        t = AlertThresholds()
        assert t.spike_z_score == 3.0
        assert t.drop_z_score == -2.5

    def test_strict(self):
        t = AlertThresholds.strict()
        assert t.spike_z_score < AlertThresholds().spike_z_score

    def test_relaxed(self):
        t = AlertThresholds.relaxed()
        assert t.spike_z_score > AlertThresholds().spike_z_score


class TestFilterAlerts:
    def test_filter_by_severity(self):
        alerts = [
            _make_alert(severity=AlertSeverity.INFO),
            _make_alert(severity=AlertSeverity.WARNING),
            _make_alert(severity=AlertSeverity.CRITICAL),
        ]
        result = filter_alerts(alerts, min_severity=AlertSeverity.WARNING)
        assert len(result) == 2

    def test_filter_by_type(self):
        alerts = [
            _make_alert(alert_type=AlertType.VOLUME_SPIKE),
            _make_alert(alert_type=AlertType.INGESTION_GAP),
            _make_alert(alert_type=AlertType.STALE_SOURCE),
        ]
        result = filter_alerts(alerts, alert_types=[AlertType.VOLUME_SPIKE])
        assert len(result) == 1

    def test_filter_by_source(self):
        alerts = [
            _make_alert(source="firewall"),
            _make_alert(source="dns"),
            _make_alert(source="firewall"),
        ]
        result = filter_alerts(alerts, source_names=["firewall"])
        assert len(result) == 2

    def test_no_filter(self):
        alerts = [_make_alert(), _make_alert()]
        assert len(filter_alerts(alerts)) == 2


class TestSortAlerts:
    def test_sort_by_severity(self):
        alerts = [
            _make_alert(severity=AlertSeverity.INFO),
            _make_alert(severity=AlertSeverity.CRITICAL),
            _make_alert(severity=AlertSeverity.WARNING),
        ]
        result = sort_alerts(alerts, by="severity")
        assert result[0].severity == AlertSeverity.CRITICAL
        assert result[-1].severity == AlertSeverity.INFO

    def test_sort_by_source(self):
        alerts = [
            _make_alert(source="zebra"),
            _make_alert(source="alpha"),
        ]
        result = sort_alerts(alerts, by="source")
        assert result[0].source_name == "alpha"


class TestSummarizeAlerts:
    def test_summary(self):
        alerts = [
            _make_alert(alert_type=AlertType.VOLUME_SPIKE),
            _make_alert(alert_type=AlertType.VOLUME_SPIKE),
            _make_alert(alert_type=AlertType.INGESTION_GAP),
        ]
        summary = summarize_alerts(alerts)
        assert summary["volume_spike"] == 2
        assert summary["ingestion_gap"] == 1

    def test_empty(self):
        assert summarize_alerts([]) == {}
