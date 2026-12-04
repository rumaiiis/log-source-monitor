# Changelog

## 0.3.0
- HTML health dashboard with sparklines, status grid, anomaly scatter, and gauge charts
- Alert filtering, sorting, and summary aggregation across all monitored sources
- Format drift detection flags missing and unexpected fields against baseline schemas

## 0.2.0
- Z-score volume anomaly detection for spikes and drops against historical baselines
- Ingestion gap detection with configurable tolerance factor per source
- Stale source alerting when no data arrives beyond timeout threshold
- Mock collector with 8 synthetic SIEM sources for testing and demos
- Fault injection flags for anomaly, gap, and drift simulation

## 0.1.0
- Initial release
- SQLite metric store with volume history tracking per source
- Source health check engine with multi-check pipeline
- CLI with collect, analyze, report, status, and clear commands
