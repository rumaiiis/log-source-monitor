"""Tests for the mock collector."""

from __future__ import annotations

from log_source_monitor.collector import MockCollector, MOCK_SOURCES


class TestMockCollector:
    def test_collect_returns_sources_and_records(self):
        collector = MockCollector(seed=42)
        sources, records = collector.collect(hours=24)
        assert len(sources) == len(MOCK_SOURCES)
        assert len(records) > 0

    def test_deterministic_with_seed(self):
        c1 = MockCollector(seed=99)
        c2 = MockCollector(seed=99)
        _, r1 = c1.collect(hours=12)
        _, r2 = c2.collect(hours=12)
        assert len(r1) == len(r2)
        for a, b in zip(r1, r2):
            assert a.event_count == b.event_count

    def test_anomaly_injection(self):
        collector = MockCollector(seed=42)
        _, records = collector.collect(hours=24, anomaly_source="windows-security")
        ws_records = [r for r in records if r.source_name == "windows-security"]
        volumes = sorted(ws_records, key=lambda r: r.timestamp)
        last_two = volumes[-2:]
        assert any(r.event_count > 30000 for r in last_two)

    def test_gap_injection(self):
        collector = MockCollector(seed=42)
        _, records = collector.collect(hours=24, gap_source="dns-bind")
        dns_records = sorted(
            [r for r in records if r.source_name == "dns-bind"],
            key=lambda r: r.timestamp,
        )
        gaps = []
        for i in range(1, len(dns_records)):
            delta = (dns_records[i].timestamp - dns_records[i - 1].timestamp).total_seconds() / 3600
            gaps.append(delta)
        assert max(gaps) > 4

    def test_drift_injection(self):
        collector = MockCollector(seed=42)
        _, records = collector.collect(hours=24, drift_source="firewall-paloalto")
        fw_records = sorted(
            [r for r in records if r.source_name == "firewall-paloalto"],
            key=lambda r: r.timestamp,
        )
        recent = fw_records[-3:]
        assert any("unexpected_field_x" in r.fields_seen for r in recent)

    def test_sources_have_required_fields(self):
        for source in MOCK_SOURCES:
            assert source.name
            assert source.source_type
            assert source.hostname.endswith(".test")
            assert source.expected_interval_minutes > 0

    def test_short_collection(self):
        collector = MockCollector(seed=1)
        _, records = collector.collect(hours=1)
        assert len(records) == len(MOCK_SOURCES)
