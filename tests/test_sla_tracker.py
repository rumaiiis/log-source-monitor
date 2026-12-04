"""Tests for SLA compliance tracking."""

from datetime import datetime, timedelta, timezone

from log_source_monitor.models import VolumeRecord
from log_source_monitor.sla_tracker import (
    SLAResult,
    SLATarget,
    check_sla,
    format_sla_report,
)


def _make_records(count=24, events_per=500, gap_minutes=60, start=None):
    if start is None:
        start = datetime.now(timezone.utc) - timedelta(hours=count)
    records = []
    for i in range(count):
        records.append(VolumeRecord(
            source_name="test-source",
            timestamp=start + timedelta(minutes=i * gap_minutes),
            event_count=events_per,
        ))
    return records


def test_check_sla_healthy():
    records = _make_records(count=96, events_per=500, gap_minutes=15)
    result = check_sla("firewall-logs", records)
    assert result.compliant
    assert result.grade in ("A", "B")
    assert result.uptime_pct > 99.0


def test_check_sla_no_data():
    result = check_sla("dead-source", [])
    assert not result.compliant
    assert result.uptime_pct == 0.0
    assert any("offline" in d for d in result.breach_details)


def test_check_sla_volume_breach():
    records = _make_records(count=24, events_per=10)
    target = SLATarget(min_events_per_hour=100)
    result = check_sla("low-volume", records, target=target)
    assert result.volume_breaches > 0
    assert any("below min volume" in d for d in result.breach_details)


def test_check_sla_gap_breach():
    now = datetime.now(timezone.utc)
    records = [
        VolumeRecord(source_name="gappy", timestamp=now - timedelta(hours=10), event_count=500),
        VolumeRecord(source_name="gappy", timestamp=now - timedelta(hours=8), event_count=500),
        VolumeRecord(source_name="gappy", timestamp=now, event_count=500),
    ]
    target = SLATarget(max_gap_minutes=60)
    result = check_sla("gappy-source", records, target=target)
    assert result.gap_breaches > 0
    assert not result.compliant


def test_check_sla_custom_window():
    records = _make_records(count=48, events_per=300)
    result = check_sla("extended", records, window_hours=48)
    assert result.avg_events_per_hour > 0


def test_sla_result_grade_a():
    r = SLAResult(source_name="x", target=SLATarget(), uptime_pct=99.95, compliant=True)
    assert r.grade == "A"


def test_sla_result_grade_f():
    r = SLAResult(source_name="x", target=SLATarget(), uptime_pct=90.0)
    assert r.grade == "F"


def test_format_sla_report():
    results = [
        SLAResult(source_name="good-src", target=SLATarget(),
                  uptime_pct=99.9, compliant=True, avg_events_per_hour=500),
        SLAResult(source_name="bad-src", target=SLATarget(),
                  uptime_pct=94.0, compliant=False, gap_breaches=3,
                  breach_details=["3 gaps exceeded 30min"]),
    ]
    text = format_sla_report(results)
    assert "SLA COMPLIANCE" in text
    assert "good-src" in text
    assert "bad-src" in text
    assert "BREACH" in text


def test_format_sla_report_all_compliant():
    results = [
        SLAResult(source_name="src", target=SLATarget(),
                  uptime_pct=99.9, compliant=True),
    ]
    text = format_sla_report(results)
    assert "100%" in text
