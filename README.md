# Log Source Monitor

[![CI](https://github.com/rumaiiis/log-source-monitor/actions/workflows/ci.yml/badge.svg)](https://github.com/rumaiiis/log-source-monitor/actions/workflows/ci.yml)

![Python](https://img.shields.io/badge/python-3.9%2B-blue?style=flat-square) ![License](https://img.shields.io/badge/license-MIT-green?style=flat-square)
[![CodeQL](https://github.com/rumaiiis/log-source-monitor/actions/workflows/codeql.yml/badge.svg)](https://github.com/rumaiiis/log-source-monitor/actions/workflows/codeql.yml)

Your Sigma rules don't fire if the data stops flowing. A firewall that silently drops off, an EDR agent with a volume spike it shouldn't have, a cloud source that changes its schema overnight -- any of these can blind your SOC without a single alert.

This tool watches your SIEM log sources and tells you when something's wrong.

```
$ log-monitor analyze

  HEALTHY  windows-security   vol: 15,120  z: +0.42
  WARNING  firewall-paloalto  vol: 8,200   z: +1.15
           Field schema drift -- missing: rule_name; new: unexpected_field_x
  CRITICAL dns-bind           vol: 7,800   z: -0.30
           Ingestion gap: 360 min (expected max: 30 min)
  HEALTHY  edr-crowdstrike    vol: 5,100   z: +0.22
  HEALTHY  proxy-squid        vol: 7,900   z: -0.15
  HEALTHY  email-gateway      vol: 8,050   z: +0.08
  HEALTHY  linux-auth         vol: 7,600   z: -0.55
  HEALTHY  cloud-trail        vol: 4,900   z: +0.33

Summary: 6 healthy, 1 warning, 1 critical
```

## What it checks

- **Volume anomalies** -- z-score analysis against historical baselines. Catches both spikes and drops.
- **Ingestion gaps** -- alerts when a source goes silent longer than expected.
- **Format drift** -- compares recent field schemas to baseline. Flags missing and unexpected fields.
- **Stale sources** -- sources with no data beyond a timeout threshold.

## Install

```bash
git clone https://github.com/rumaiiis/log-source-monitor.git
cd log-source-monitor
pip install -e .
```

## Usage

```bash
# collect 24h of synthetic metrics (ships with 8 mock sources)
log-monitor collect --mock

# inject problems for testing
log-monitor collect --mock --inject-anomaly windows-security
log-monitor collect --mock --inject-gap dns-bind
log-monitor collect --mock --inject-drift firewall-paloalto

# run health checks
log-monitor analyze

# HTML health dashboard
log-monitor report -o ./output

# quick status view
log-monitor status

# wipe stored data
log-monitor clear
```


## Docker

```bash
docker build -t rumaiiis/log-source-monitor .
docker run --rm rumaiiis/log-source-monitor --help
```

## Mock sources

Included for demo and testing. All hostnames use `.test` domains.

| Source | Type | Interval |
| --- | --- | --- |
| windows-security | windows_event | 60 min |
| firewall-paloalto | syslog | 15 min |
| proxy-squid | syslog | 30 min |
| dns-bind | syslog | 15 min |
| edr-crowdstrike | api | 60 min |
| email-gateway | syslog | 60 min |
| linux-auth | syslog | 60 min |
| cloud-trail | api | 30 min |

Use `--seed 42` for deterministic output in reproducible tests.

## Thresholds

| Setting | Default | Strict | Relaxed |
| --- | --- | --- | --- |
| Spike z-score | 3.0 | 2.0 | 4.0 |
| Drop z-score | -2.5 | -2.0 | -3.5 |
| Gap tolerance | 2x interval | 1.5x | 3x |
| Stale timeout | 4x interval | 2x | 8x |

## Adding real SIEM connectors

Subclass `SIEMConnector`:

```python
from log_source_monitor.collector import SIEMConnector

class SplunkConnector(SIEMConnector):
    def collect(self, hours=24):
        # query Splunk REST API for source metrics
        ...
```

## Limitations

- Snapshot-based, not real-time. Schedule `collect` via cron for continuous monitoring.
- SQLite single-writer. One instance at a time.
- Mock only by default. Real SIEM connectors need per-environment implementation.
- Z-score needs at least 4 data points to be meaningful.

## See also

- [sentinel-coverage-dashboard](https://github.com/rumaiiis/sentinel-coverage-dashboard) -- detection coverage and gap analysis for Sentinel
- [soc-metrics-tracker](https://github.com/rumaiiis/soc-metrics-tracker) -- SOC performance metrics (MTTD, MTTR, FP rate)
- [honeypot-logger](https://github.com/rumaiiis/honeypot-logger) -- honeypot with SSH, HTTP, SMB listeners

## Author

**Rumais PP** -- Detection Engineer -- [rumaiiis.github.io](https://rumaiiis.github.io) -- [LinkedIn](https://www.linkedin.com/in/rumais-pp)

## License

MIT
