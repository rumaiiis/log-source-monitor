"""Log source data collectors. Mock connector for demo, extensible for real SIEM APIs."""

from __future__ import annotations

import logging
import random
from datetime import datetime, timedelta, timezone
from typing import Optional

from log_source_monitor.models import LogSource, VolumeRecord

logger = logging.getLogger(__name__)


MOCK_SOURCES = [
    LogSource(
        name="windows-security",
        source_type="windows_event",
        hostname="dc01.corp.test",
        expected_interval_minutes=60,
        expected_fields=["EventID", "TimeCreated", "Computer", "UserSid", "LogonType"],
        tags=["windows", "security", "authentication"],
    ),
    LogSource(
        name="firewall-paloalto",
        source_type="syslog",
        hostname="fw-edge-01.corp.test",
        expected_interval_minutes=15,
        expected_fields=["src_ip", "dst_ip", "dst_port", "action", "rule_name"],
        tags=["network", "firewall", "perimeter"],
    ),
    LogSource(
        name="proxy-squid",
        source_type="syslog",
        hostname="proxy-01.corp.test",
        expected_interval_minutes=30,
        expected_fields=["client_ip", "url", "method", "status_code", "user_agent"],
        tags=["network", "proxy", "web"],
    ),
    LogSource(
        name="dns-bind",
        source_type="syslog",
        hostname="dns-01.corp.test",
        expected_interval_minutes=15,
        expected_fields=["query_name", "query_type", "client_ip", "response_code"],
        tags=["network", "dns"],
    ),
    LogSource(
        name="edr-crowdstrike",
        source_type="api",
        hostname="api.crowdstrike.test",
        expected_interval_minutes=60,
        expected_fields=["event_type", "process_name", "file_path", "hostname", "severity"],
        tags=["endpoint", "edr", "detection"],
    ),
    LogSource(
        name="email-gateway",
        source_type="syslog",
        hostname="mail-gw.corp.test",
        expected_interval_minutes=60,
        expected_fields=["sender", "recipient", "subject", "verdict", "attachment_hash"],
        tags=["email", "gateway"],
    ),
    LogSource(
        name="linux-auth",
        source_type="syslog",
        hostname="web-srv-01.corp.test",
        expected_interval_minutes=60,
        expected_fields=["timestamp", "hostname", "process", "user", "message"],
        tags=["linux", "authentication"],
    ),
    LogSource(
        name="cloud-trail",
        source_type="api",
        hostname="cloudtrail.aws.test",
        expected_interval_minutes=30,
        expected_fields=["eventName", "userIdentity", "sourceIPAddress", "eventTime", "awsRegion"],
        tags=["cloud", "aws", "audit"],
    ),
]


class MockCollector:
    """Generate synthetic log source metrics for testing and demo."""

    def __init__(self, seed: Optional[int] = None):
        self._rng = random.Random(seed)
        self.sources = list(MOCK_SOURCES)

    def collect(
        self,
        hours: int = 24,
        anomaly_source: Optional[str] = None,
        gap_source: Optional[str] = None,
        drift_source: Optional[str] = None,
    ) -> tuple[list[LogSource], list[VolumeRecord]]:
        """Generate mock volume records for all sources over the given period."""
        now = datetime.now(timezone.utc)
        records: list[VolumeRecord] = []

        for source in self.sources:
            interval_h = max(1, source.expected_interval_minutes // 60)
            base_volume = self._base_volume(source.source_type)

            for h in range(hours, 0, -1):
                ts = now - timedelta(hours=h)

                if gap_source and source.name == gap_source and 4 <= h <= 10:
                    continue

                volume = int(base_volume * self._rng.uniform(0.8, 1.2))

                if anomaly_source and source.name == anomaly_source and h <= 2:
                    volume = int(base_volume * self._rng.uniform(4.0, 8.0))

                fields = list(source.expected_fields)
                if drift_source and source.name == drift_source and h <= 3:
                    fields = [f for f in fields if f != fields[-1]]
                    fields.append("unexpected_field_x")

                records.append(
                    VolumeRecord(
                        source_name=source.name,
                        timestamp=ts,
                        event_count=volume,
                        byte_count=volume * self._rng.randint(200, 800),
                        fields_seen=fields,
                    )
                )

        return self.sources, records

    def _base_volume(self, source_type: str) -> int:
        volumes = {
            "windows_event": 15000,
            "syslog": 8000,
            "api": 5000,
        }
        return volumes.get(source_type, 3000)


class SIEMConnector:
    """Base class for real SIEM connectors. Subclass and implement collect()."""

    def __init__(self, name: str, base_url: str, api_key: str = ""):
        self.name = name
        self.base_url = base_url
        self.api_key = api_key

    def collect(self, hours: int = 24) -> tuple[list[LogSource], list[VolumeRecord]]:
        raise NotImplementedError("Subclass must implement collect()")
