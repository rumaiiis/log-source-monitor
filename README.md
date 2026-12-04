# Log Source Monitor

[![CI](https://github.com/rumaiiis/log-source-monitor/actions/workflows/ci.yml/badge.svg)](https://github.com/rumaiiis/log-source-monitor/actions/workflows/ci.yml)

> **Status:** v0.1.0 -- SIEM log source health monitoring with anomaly detection

Monitor SIEM log source health. Detect volume anomalies, ingestion gaps, format drift, and stale sources before they break your detections. Essential for SOC teams that need assurance their detection rules have the data they depend on.

## Overview

Detection rules are only as good as the data feeding them. A firewall that stops sending logs, an EDR agent with a volume spike, or a cloud trail source that silently changes its schema can blind your SOC without triggering a single alert. This tool tracks log source health continuously and surfaces problems early.

1. **Volume anomaly detection** using z-score analysis -- spikes and drops flagged automatically
2. **Ingestion gap detection** -- alerts when a source goes silent beyond its expected interval
3. **Format drift tracking** -- detects when log field schemas change compared to baseline
4. **Stale source alerting** -- flags sources with no recent data
5. **Health dashboard** -- dark-themed HTML report with per-source status, metrics, and alerts

## Architecture

```mermaid
graph TD
    subgraph "Data Collection"
        M[Mock Connector] --> C[Collector]
        S1[SIEM API] -.-> C
    end

    C --> ST[(SQLite Store)]
    ST --> A[Analyzer]
    A --> VC[Volume Check<br/>Z-Score]
    A --> GC[Gap Check]
    A --> FC[Format Drift]
    A --> SC[Stale Check]

    VC --> AL[Alert Engine]
    GC --> AL
    FC --> AL
    SC --> AL

    AL --> RPT[HTML Report]
    AL --> CLI[CLI Output]
```

## Features

### Volume Anomaly Detection
- Z-score based spike and drop detection against historical baselines
- Configurable thresholds (default, strict, relaxed presets)
- Per-source volume tracking with hourly granularity

### Ingestion Gap Detection
- Monitors time between consecutive volume records
- Alerts when gaps exceed configurable multiples of expected interval
- Tracks gap start/end timestamps for investigation

### Format Drift Tracking
- Compares recent log field schemas against expected baseline
- Detects missing fields (data loss) and unexpected new fields (schema change)
- Rolling window analysis over recent records

### Stale Source Detection
- Flags sources with no data beyond configurable timeout
- Separate from gap detection -- catches sources that stop entirely

### Mock Connector
- 8 preconfigured synthetic log sources for demo and testing
- Supports anomaly, gap, and drift injection for scenario testing
- Deterministic output with seed parameter for reproducible tests

### Health Dashboard
- Dark-themed HTML report with per-source health cards
- Status summary: healthy, warning, critical, stale counts
- Alert table sorted by severity
- Volume metrics, z-scores, and last-seen timestamps

## Monitored Sources (Mock Mode)

| Source | Type | Hostname | Interval |
| --- | --- | --- | --- |
| windows-security | windows_event | dc01.corp.test | 60 min |
| firewall-paloalto | syslog | fw-edge-01.corp.test | 15 min |
| proxy-squid | syslog | proxy-01.corp.test | 30 min |
| dns-bind | syslog | dns-01.corp.test | 15 min |
| edr-crowdstrike | api | api.crowdstrike.test | 60 min |
| email-gateway | syslog | mail-gw.corp.test | 60 min |
| linux-auth | syslog | web-srv-01.corp.test | 60 min |
| cloud-trail | api | cloudtrail.aws.test | 30 min |

## Installation

```bash
git clone https://github.com/rumaiiis/log-source-monitor.git
cd log-source-monitor
pip install -e .
```

## Usage

### Collect mock data

```bash
# Generate 24 hours of synthetic log source metrics
log-monitor collect --mock

# Generate with anomaly injection for testing
log-monitor collect --mock --inject-anomaly windows-security

# Generate with ingestion gap
log-monitor collect --mock --inject-gap dns-bind

# Generate with format drift
log-monitor collect --mock --inject-drift firewall-paloalto

# Deterministic output for reproducible tests
log-monitor collect --mock --seed 42
```

### Run health checks

```bash
log-monitor analyze
```

Sample output:

```
  HEALTHY  windows-security  (vol: 15,120, z: +0.42)
  WARNING  firewall-paloalto  (vol: 8,200, z: +1.15)
           [WARNING] Field schema drift detected -- missing: rule_name; new: unexpected_field_x
  CRITICAL dns-bind  (vol: 7,800, z: -0.30)
           [WARNING] Ingestion gap of 360 minutes detected (expected max: 30 min)
  HEALTHY  edr-crowdstrike  (vol: 5,100, z: +0.22)
  HEALTHY  proxy-squid  (vol: 7,900, z: -0.15)
  HEALTHY  email-gateway  (vol: 8,050, z: +0.08)
  HEALTHY  linux-auth  (vol: 7,600, z: -0.55)
  HEALTHY  cloud-trail  (vol: 4,900, z: +0.33)

Summary: 8 sources
  healthy: 6
  warning: 1
  critical: 1

Alerts: 2 total
  format_drift: 1
  ingestion_gap: 1
```

### Generate HTML health report

```bash
log-monitor report -o ./output
```

### View source status

```bash
log-monitor status
```

### Clear stored data

```bash
log-monitor clear
log-monitor clear --source dns-bind
```

## Alert Thresholds

Three built-in presets for different environments:

| Threshold | Default | Strict | Relaxed |
| --- | --- | --- | --- |
| Spike z-score | 3.0 | 2.0 | 4.0 |
| Drop z-score | -2.5 | -2.0 | -3.5 |
| Gap tolerance | 2x interval | 1.5x | 3x |
| Stale timeout | 4x interval | 2x | 8x |

## Extending

Subclass `SIEMConnector` to add real SIEM integrations:

```python
from log_source_monitor.collector import SIEMConnector

class SplunkConnector(SIEMConnector):
    def collect(self, hours=24):
        # Query Splunk REST API for source metrics
        ...
```

## Limitations

1. **No real-time streaming.** The tool collects snapshots. Run `collect` on a schedule for continuous monitoring.
2. **SQLite single-writer.** One instance at a time. Use a proper database for multi-process setups.
3. **Mock only by default.** Real SIEM connectors need to be implemented per environment.
4. **Z-score requires history.** At least 4 data points needed for meaningful anomaly detection.

## See Also

- [sentinel-coverage-dashboard](https://github.com/rumaiiis/sentinel-coverage-dashboard) -- Detection coverage mapping and gap analysis for Microsoft Sentinel
- [soc-metrics-tracker](https://github.com/rumaiiis/soc-metrics-tracker) -- SOC performance metrics dashboard with MTTD, MTTR, and analyst workload tracking

## Tech Stack

Python, SQLite

## Author

**Rumais PP** -- Cyber Threat Detection Engineer -- [rumaiiis.github.io](https://rumaiiis.github.io) -- [LinkedIn](https://www.linkedin.com/in/rumais-pp)

## License

MIT
