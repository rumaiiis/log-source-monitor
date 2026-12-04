"""Tests for SQLite metric storage."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from log_source_monitor.models import LogSource, VolumeRecord


class TestMetricStore:
    def test_upsert_and_get_source(self, store, sample_source):
        store.upsert_source(sample_source)
        sources = store.get_sources()
        assert len(sources) == 1
        assert sources[0].name == "test-firewall"
        assert sources[0].hostname == "fw-01.corp.test"

    def test_get_source_by_name(self, store, sample_source):
        store.upsert_source(sample_source)
        source = store.get_source("test-firewall")
        assert source is not None
        assert source.expected_interval_minutes == 60

    def test_get_source_not_found(self, store):
        assert store.get_source("nonexistent") is None

    def test_upsert_updates_existing(self, store, sample_source):
        store.upsert_source(sample_source)
        updated = LogSource(
            name="test-firewall",
            source_type="api",
            hostname="fw-02.corp.test",
            expected_interval_minutes=30,
        )
        store.upsert_source(updated)
        source = store.get_source("test-firewall")
        assert source.hostname == "fw-02.corp.test"
        assert source.expected_interval_minutes == 30

    def test_add_and_get_volume_records(self, store, sample_source):
        store.upsert_source(sample_source)
        now = datetime.now(timezone.utc)
        store.add_volume_record(
            VolumeRecord("test-firewall", now, 5000, 2500000, ["src_ip", "dst_ip"])
        )
        records = store.get_volume_history("test-firewall")
        assert len(records) == 1
        assert records[0].event_count == 5000

    def test_volume_history_ordering(self, store, sample_source):
        store.upsert_source(sample_source)
        now = datetime.now(timezone.utc)
        for i in range(5):
            store.add_volume_record(
                VolumeRecord("test-firewall", now - timedelta(hours=i), 1000 * (i + 1), fields_seen=[])
            )
        records = store.get_volume_history("test-firewall")
        assert records[0].timestamp > records[-1].timestamp

    def test_volume_history_since_filter(self, store, sample_source):
        store.upsert_source(sample_source)
        now = datetime.now(timezone.utc)
        for i in range(10):
            store.add_volume_record(
                VolumeRecord("test-firewall", now - timedelta(hours=i), 1000, fields_seen=[])
            )
        records = store.get_volume_history("test-firewall", since=now - timedelta(hours=3))
        assert len(records) <= 4

    def test_get_latest_record(self, store, sample_source):
        store.upsert_source(sample_source)
        now = datetime.now(timezone.utc)
        store.add_volume_record(VolumeRecord("test-firewall", now - timedelta(hours=2), 100, fields_seen=[]))
        store.add_volume_record(VolumeRecord("test-firewall", now - timedelta(hours=1), 200, fields_seen=[]))
        latest = store.get_latest_record("test-firewall")
        assert latest is not None
        assert latest.event_count == 200

    def test_count_sources(self, store):
        assert store.count_sources() == 0
        store.upsert_source(LogSource("a", "syslog", "a.test"))
        store.upsert_source(LogSource("b", "api", "b.test"))
        assert store.count_sources() == 2

    def test_count_records(self, store, sample_source):
        store.upsert_source(sample_source)
        now = datetime.now(timezone.utc)
        store.add_volume_record(VolumeRecord("test-firewall", now, 100, fields_seen=[]))
        assert store.count_records() == 1
        assert store.count_records("test-firewall") == 1
        assert store.count_records("other") == 0

    def test_clear_source(self, store, sample_source):
        store.upsert_source(sample_source)
        now = datetime.now(timezone.utc)
        store.add_volume_record(VolumeRecord("test-firewall", now, 100, fields_seen=[]))
        store.clear_source("test-firewall")
        assert store.count_sources() == 0
        assert store.count_records() == 0

    def test_clear_all(self, store):
        store.upsert_source(LogSource("a", "syslog", "a.test"))
        store.upsert_source(LogSource("b", "api", "b.test"))
        now = datetime.now(timezone.utc)
        store.add_volume_record(VolumeRecord("a", now, 100, fields_seen=[]))
        store.clear_all()
        assert store.count_sources() == 0
        assert store.count_records() == 0
